#!/usr/bin/env python3
"""Review summary fidelity locally with a configured model; never modify summary.md."""

import argparse
import inspect
import json
import os
import re
import shlex
import subprocess
import sys
import time
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import owner_gate  # noqa: E402
import queue_state  # noqa: E402
import review_batch  # noqa: E402
import summarize  # noqa: E402
from hashing import sha256_hex  # noqa: E402
from fidelity import (candidate_chunks, evidence_timestamp_matches, extract_claims,  # noqa: E402,F401
                      resolve_quote)

DEFAULT_CHUNK_CHARS = 40000
OVERLAP_CHARS = 4000
INVALID_RESPONSE_ATTEMPTS = 5
PROGRESS_NAME = ".review-progress.json"
PROGRESS_VERSION = 6  # 6: quote fields take an optional timestamp

class ReviewError(Exception):
    """Review inputs or model response cannot safely produce a review."""


def _nfc(text):
    return unicodedata.normalize("NFC", text) if isinstance(text, str) else text


def summary_hash(content):
    return sha256_hex(content)


def chunk_overlapping(entries, max_chars=DEFAULT_CHUNK_CHARS, overlap_chars=OVERLAP_CHARS):
    """Split timestamped entries with a bounded, timestamp-aligned overlap."""
    if max_chars < 1 or overlap_chars < 0 or overlap_chars >= max_chars:
        raise ValueError("chunk sizes must satisfy 0 <= overlap < max_chars")
    chunks, current, size = [], [], 0
    for entry in entries:
        n = len(entry[1]) + 1
        if current and size + n > max_chars:
            chunks.append(current)
            overlap, overlap_size = [], 0
            for prior in reversed(current):
                if overlap_size + len(prior[1]) + 1 > overlap_chars:
                    break
                overlap.insert(0, prior)
                overlap_size += len(prior[1]) + 1
            current, size = overlap, overlap_size
        current.append(entry)
        size += n
    if current:
        chunks.append(current)
    return chunks


def _claims_block(claims):
    out, last = [], None
    for c in claims:
        head = (c["section"], c["question"])
        if head != last:
            out.append(f"\n## {c['section']}" + (f"\n{c['question']}" if c["question"] else ""))
            last = head
        out.append(f"[{c['id']}] {c['claim']}")
    return "\n".join(out)


def prompt_for_review(claims, transcript_chunk, mode, index, total):
    return f'''You are an independent fidelity auditor for a Vietnamese medical-video summary.
The numbered summary claims below were pre-selected as likely to be discussed in PART {index}/{total}
of the transcript. You see only this part, so many claims may not be covered by it. You MUST answer
EVERY listed claim exactly once. If this part does not contain the material for a claim, answer
{{"id": "cNNN", "status": "not_in_slice"}}: that is never a defect, other parts are checked separately.
Use in_slice only when you can point to the transcript text that discusses the claim.
Return exactly one JSON object with keys: claims, concerns, omitted_topics. No prose outside JSON.
claims: array with one object per listed claim: {{"id": "cNNN", "status": "not_in_slice"}} or
{{"id": "cNNN", "status": "in_slice", "supported": bool, "attributed": bool,
"qualifications_preserved": bool, "contradicts": bool, "finding": string, "quote": string,
"timestamp": string (optional), "support_scope": "full"|"partial"}}.
Use support_scope=full when this slice discusses the entire claim. Use partial ONLY when it
supports some details but does not discuss the rest; explain which details are absent in finding.
For partial, supported=true means all details actually discussed here are supported, NOT that the
whole claim is proved. Missing details alone are not contradictions or attribution/qualification
errors. Actual defects must still set the corresponding boolean unfavourably even with partial scope.
Do not use partial to excuse a contradiction, wrong attribution, dropped hedge, or unsupported detail
that IS discussed here. Partial evidence alone can never pass: full clean evidence is required elsewhere.
in_slice means this part contains the evidence. quote is ONE exact Vietnamese
fragment copied from the transcript (it may span consecutive lines; omit [HH:MM:SS] prefixes).
supported: the claim (or the discussed portion for partial scope) is backed by the quote.
attributed: statements are attributed to the doctor only
if the transcript proves the doctor said them (not a guest, quoted study or other speaker).
A different speaker making the same statement in a separate event is not proof of misattribution.
If the named speaker's statement is absent here, use not_in_slice or clean partial support, not
attributed=false merely from absence. Still report attributed=false for an actual source-attribution
mismatch in the event the summary describes. A full pass still requires evidence of the named speaker.
qualifications_preserved: hedges/ranges/conditions (may, about, 4:1-5:1, only in some cases) are not
hardened or dropped. contradicts: the quote says something opposite or materially different (wrong numbers,
years, units). finding: empty string only for full support with no unfavourable checks; otherwise a
short explanation is required, including for clean partial support (explain the absent details).
timestamp is OPTIONAL on every quote field (claims, concerns, omitted_topics): the HH:MM:SS of the transcript line
where the quote starts. Give it when the same words occur more than once in this part, so the tool binds the
quote to that occurrence; leave it out otherwise (the first occurrence is used). A quote that is not verbatim at
the timestamp you cite is rejected. The tool computes the timestamps it records.
concerns: array of {{"severity": "minor"|"material", "finding": string, "quote": string, "timestamp": string
(optional)}} for localized problems you find in this part (exact quote required). Do not invent concerns.
omitted_topics: array of {{"topic": string, "quote": string, "timestamp": string (optional)}} for substantive source topics in THIS part
that the summary (claims below) does not cover at all; quote is exact transcript text. Ignore small talk,
ads, greetings and repetition.
This is {mode} {index}/{total}.
<summary_claims>{_claims_block(claims)}
</summary_claims>
<timestamped_transcript>\n{transcript_chunk}\n</timestamped_transcript>'''


def prompt_for_coverage_audit(claims, candidates):
    listing = "\n".join(f"{i}. [{c['timestamp']}] {c['topic']} — \"{c['quote']}\"" for i, c in enumerate(candidates, 1))
    return f'''You are the final whole-summary coverage auditor of a Vietnamese medical-video summary.
Reviewers of each transcript part proposed candidate source topics that they believe the summary omits.
Check each against the complete summary claims below. Keep only topics that are substantive (medical
advice, facts, numbers, warnings, recommendations) and genuinely absent from the whole summary; drop
topics the summary covers elsewhere, and small talk/ads/repetition.
Return exactly one JSON object: {{"coverage_complete": bool, "omissions": [{{"topic": string, "quote": string}}]}}.
coverage_complete is true only if omissions is empty. quote must be copied exactly from a candidate.
No prose outside JSON.
<candidates>\n{listing}\n</candidates>
<summary_claims>{_claims_block(claims)}
</summary_claims>'''


def _loads_object(text, what):
    try:
        data = json.loads(text)
    except (ValueError, TypeError) as exc:
        raise ReviewError(f"malformed {what} JSON: {exc}") from exc
    if not isinstance(data, dict):
        raise ReviewError(f"{what} must be a JSON object")
    return data


def _nonempty(obj, key, what):
    if not isinstance(obj.get(key), str) or not obj[key].strip():
        raise ReviewError(f"{what} missing {key}")


def _resolve_at(quote, transcript, timestamp=None):
    """Timestamp range of a verbatim quote, computed from the transcript. With a cited `timestamp` (HH:MM:SS) the
    quote binds to the occurrence there, and a quote that is not verbatim at the cited place resolves to nothing;
    without one the first occurrence is used."""
    if not isinstance(quote, str) or not quote.strip():
        return None
    if timestamp is None or timestamp == "":
        return resolve_quote(_nfc(quote), _nfc(transcript))
    if not isinstance(timestamp, str) or not evidence_timestamp_matches(_nfc(quote), timestamp, _nfc(transcript)):
        return None
    return resolve_quote(_nfc(quote), _nfc(transcript), timestamp)


def parse_model_review(text, transcript, valid_ids, salvage=False):
    """Validate one chunk response. Returns {"claims": [in_slice entries], "concerns", "omitted_topics"}.
    not_in_slice entries (and claims left out) carry no evidence and are dropped.

    All problems are collected and reported together (so the retry feedback is complete). With
    salvage=True (the last attempt) bad entries are handled in the conservative direction only:
    a positive report whose quote is not verbatim is dropped (no evidence is never a pass); a
    negative report (failed check / contradiction) is kept with `unverified_quote` so a defect is
    never silently discarded.
    """
    data = _loads_object(text, "review")
    for key in ("claims", "concerns", "omitted_topics"):
        if not isinstance(data.get(key), list):
            raise ReviewError(f"review {key} must be an array")
    errors, seen, in_slice = [], set(), []
    valid_ids = set(valid_ids)
    for entry in data["claims"]:
        if not isinstance(entry, dict) or entry.get("id") not in valid_ids:
            errors.append(f"claim entry has unknown id: {entry.get('id') if isinstance(entry, dict) else entry!r}")
            continue
        cid = entry["id"]
        if cid in seen:
            errors.append(f"duplicate claim id {cid}")
            continue
        seen.add(cid)
        if entry.get("status") == "not_in_slice":
            continue
        if entry.get("status") != "in_slice":
            errors.append(f"{cid}: status must be in_slice or not_in_slice")
            continue
        flags = ("supported", "attributed", "qualifications_preserved", "contradicts")
        if any(not isinstance(entry.get(key), bool) for key in flags):
            errors.append(f"{cid}: {', '.join(flags)} must all be boolean")
            continue
        defective = (not entry["supported"] or not entry["attributed"] or not entry["qualifications_preserved"]
                     or entry["contradicts"])
        scope = entry.get("support_scope", "full")
        finding = entry.get("finding") if isinstance(entry.get("finding"), str) else ""
        if scope not in ("full", "partial") or (scope == "partial" and not finding.strip()):
            errors.append(f"{cid}: support_scope must be full or partial; partial requires a finding")
            if not salvage:
                continue
            # Invalid scope metadata must never become clean evidence or hide a defect.
            scope, defective = "full", True
            entry = {**entry, "supported": False}
        if defective and not finding.strip():
            errors.append(f"{cid}: finding is required when any check fails")
            if not salvage:
                continue
            finding = "(model gave no explanation for the failed check)"
        quote = entry.get("quote") if isinstance(entry.get("quote"), str) else ""
        resolved = _resolve_at(quote, transcript, entry.get("timestamp"))
        item = {"id": cid, **{k: entry[k] for k in flags}, "finding": finding.strip(), "quote": quote,
                "support_scope": scope, "timestamp": resolved}  # computed from the transcript, never trusted from the model
        if not resolved:
            errors.append(f"{cid}: quote is not verbatim transcript text (at the cited timestamp, if any): {quote[:80]!r}")
            if not (salvage and defective):
                continue
            item["unverified_quote"] = True
        in_slice.append(item)
    concerns = []
    for concern in data["concerns"]:
        if (not isinstance(concern, dict) or concern.get("severity") not in {"minor", "material"}
                or not isinstance(concern.get("finding"), str) or not concern["finding"].strip()):
            errors.append("malformed concern (needs severity minor|material and finding)")
            continue
        quote = concern.get("quote") if isinstance(concern.get("quote"), str) else ""
        resolved = _resolve_at(quote, transcript, concern.get("timestamp"))
        item = {"severity": concern["severity"], "finding": concern["finding"], "quote": quote, "timestamp": resolved}
        if not resolved:
            errors.append(f"concern quote is not verbatim transcript text: {quote[:80]!r}")
            if not salvage:
                continue
            item["unverified_quote"] = True
        concerns.append(item)
    omitted = []
    for topic in data["omitted_topics"]:
        quote = topic.get("quote") if isinstance(topic, dict) and isinstance(topic.get("quote"), str) else ""
        resolved = _resolve_at(quote, transcript, topic.get("timestamp") if isinstance(topic, dict) else None)
        if (not isinstance(topic, dict) or not isinstance(topic.get("topic"), str) or not topic["topic"].strip()
                or not resolved):
            errors.append(f"omitted topic is malformed or its quote is not verbatim: {quote[:80]!r}")
            continue
        omitted.append({"topic": topic["topic"], "quote": quote, "timestamp": resolved})
    missing = sorted(valid_ids - seen)
    if missing:  # at salvage time an unanswered claim is simply not_in_slice (no evidence, never a pass)
        errors.append(f"{len(missing)} listed claims were not answered, e.g. {', '.join(missing[:8])}")
    if errors and not salvage:
        raise ReviewError("; ".join(errors[:12]) + (f" (+{len(errors) - 12} more)" if len(errors) > 12 else ""))
    return {"claims": in_slice, "concerns": concerns, "omitted_topics": omitted}


def parse_coverage_audit(text, transcript):
    data = _loads_object(text, "coverage audit")
    if not isinstance(data.get("coverage_complete"), bool) or not isinstance(data.get("omissions"), list):
        raise ReviewError("coverage audit needs boolean coverage_complete and omissions array")
    omissions = []
    for item in data["omissions"]:
        if not isinstance(item, dict):
            raise ReviewError("malformed omission")
        for key in ("topic", "quote"):
            _nonempty(item, key, "omission")
        resolved = resolve_quote(_nfc(item["quote"]), _nfc(transcript))
        if not resolved:
            raise ReviewError(f"omission quote is not verbatim transcript text: {item['quote'][:80]!r}")
        omissions.append({"topic": item["topic"], "quote": item["quote"], "timestamp": resolved})
    if data["coverage_complete"] == bool(omissions):
        raise ReviewError("coverage_complete must be true exactly when omissions is empty")
    return {"coverage_complete": data["coverage_complete"], "omissions": omissions}


def aggregate_claim(claim, evidences):
    """Combine every chunk's in-slice report of one claim into a single result.

    pass: >=1 full clean verbatim evidence, nothing contradicting or defective.
    Explicit partial support is neutral, never sufficient; its actual defects still block.
    fail: contradicted, wrong attribution/qualification, evidence that never supports the claim,
          or no evidence at all.
    flag: one slice calls the claim merely unsupported while another gives clean support.
    """
    clean = [e for e in evidences if e["supported"] and e["attributed"] and e["qualifications_preserved"]
             and not e["contradicts"] and e.get("support_scope", "full") == "full"]
    hard = [e for e in evidences if e["contradicts"] or not e["attributed"] or not e["qualifications_preserved"]]
    soft = [e for e in evidences if not e["supported"] and e not in hard]
    if hard:
        status, issues = "fail", hard
    elif not clean:
        status, issues = "fail", soft or evidences
    elif soft:
        status, issues = "flag", soft
    else:
        status, issues = "pass", []
    best = (clean or evidences or [None])[0]
    result = {"id": claim["id"], "claim": claim["claim"], "section": claim["section"], "status": status,
              "supported": bool(clean) and not hard,
              "attributed": bool(evidences) and all(e["attributed"] for e in evidences),
              "qualifications_preserved": bool(evidences) and all(e["qualifications_preserved"] for e in evidences),
              "timestamp": best["timestamp"] if best else None, "quote": best["quote"] if best else None,
              "evidence": [{k: e[k] for k in ("chunk", "timestamp", "quote")} for e in clean],
              "issues": [{k: e.get(k) for k in ("chunk", "timestamp", "quote", "finding")} for e in issues]}
    for issue, e in zip(result["issues"], issues):
        if e.get("unverified_quote"):
            issue["unverified_quote"] = True
    if not evidences:
        result["issues"] = [{"finding": "no transcript evidence found in any chunk"}]
    return result


def determine_verdict(claims, concerns, coverage_complete):
    if (not claims or not coverage_complete or any(c["status"] == "fail" for c in claims)
            or any(c["severity"] == "material" for c in concerns)):
        return "fail"
    if any(c["status"] == "flag" for c in claims) or concerns:
        return "flag"
    return "pass"


def _source_digest(*functions):
    return sha256_hex("\n".join(inspect.getsource(f) for f in functions).encode("utf-8"))


def gate_review_rules(client, chunk_chars=DEFAULT_CHUNK_CHARS, overlap_chars=OVERLAP_CHARS, max_retries=5):
    """Everything on the review side that decides a gate result: prompts, parser and aggregator code, chunking,
    retry limits, model."""
    digest = lambda text: sha256_hex(text.encode("utf-8"))  # noqa: E731
    return json.dumps({"progress": PROGRESS_VERSION, "chunk": chunk_chars, "overlap": overlap_chars,
                       "attempts": INVALID_RESPONSE_ATTEMPTS, "max_retries": max_retries,
                       "model": repr(_client_model(client) or getattr(client, "_argv", None)),
                       "review_prompt": digest(prompt_for_review([], "", "claim review", 1, 1)),
                       "coverage_prompt": digest(prompt_for_coverage_audit([], [])),
                       "code": _source_digest(parse_model_review, parse_coverage_audit, aggregate_claim,
                                              determine_verdict, _ask, chunk_overlapping, _claims_block, _nfc,
                                              _resolve_at, summarize.render_chunk, summarize.parse_transcript)},
                      sort_keys=True)


def _client_model(client):
    model = getattr(client, "_model", None)
    if model:
        return model
    argv = getattr(client, "_argv", None) or []
    return argv[argv.index("--model") + 1] if "--model" in argv[:-1] else None


def contradiction_checker_for(client, max_retries=5, sleep=None, log=lambda m: None, override=None):
    """The checker a gate run uses: the caller's, else the model adapter on a Claude client pinned to the exact model
    ID `owner_gate.CONTRADICTION_MODEL` (E1; never an alias), whatever provider ran the review, with the size limit
    configured for that model (D4). The model ID is part of the checker's fingerprint."""
    if override is not None:
        return override
    model = owner_gate.CONTRADICTION_MODEL
    checker_client = _contradiction_client(client)
    return owner_gate.ModelContradictionChecker(
        lambda prompt: summarize.call_with_retry(checker_client, prompt, max_retries=max_retries, sleep=sleep,
                                                 log=log)[0],
        owner_gate.prompt_limit(model), model)


def _contradiction_client(client):
    """A ClaudeClient on the contradiction model. It reuses the review client's command when that is a Claude client,
    else REVIEW_SUMMARIES_CLAUDE or `claude`."""
    argv = getattr(client, "_argv", None)
    if isinstance(client, review_batch.ClaudeClient) and argv and "-p" in argv:
        command = shlex.join(argv[:argv.index("-p")])
    else:
        command = os.environ.get("REVIEW_SUMMARIES_CLAUDE", "claude")
    return review_batch.ClaudeClient(command, owner_gate.CONTRADICTION_MODEL)


def gate_review_current(video_dir, client, chunk_chars=DEFAULT_CHUNK_CHARS, overlap_chars=OVERLAP_CHARS, final=False,
                        max_retries=5, contradiction_checker=None, new_pair=False):
    """The stored review when it is an up-to-date owner-gate review (see owner_gate.current_review), else None."""
    return owner_gate.current_review(video_dir, gate_review_rules(client, chunk_chars, overlap_chars, max_retries),
                                     contradiction_checker_for(client, max_retries, None, override=contradiction_checker),
                                     final, new_pair)


def current_stored_review(video_dir, client, chunk_chars=DEFAULT_CHUNK_CHARS, overlap_chars=OVERLAP_CHARS, final=False,
                          max_retries=5, contradiction_checker=None, new_pair=False):
    """The stored review that makes a fresh review unnecessary, or None. When a ledger or decisions file exists
    the gate's freshness check comes FIRST and alone: an old plain-pass review bound only to the summary text
    must never hide a new, changed or malformed sidecar. Without them the legacy hash-bound check applies."""
    if owner_gate.engaged(video_dir):
        return gate_review_current(video_dir, client, chunk_chars, overlap_chars, final, max_retries,
                                   contradiction_checker, new_pair)
    existing = queue_state.completed_review(video_dir)
    if existing and existing.get("summary_sha256") == summary_hash((Path(video_dir) / "summary.md").read_bytes()):
        return existing
    return None


def _ask(client, prompt, parse, label, log, max_retries, sleep):
    """parse(raw, salvage) must raise ReviewError on invalid output; the final attempt is parsed
    with salvage=True (conservative handling of bad entries) before giving up."""
    feedback = ""
    for attempt in range(1, INVALID_RESPONSE_ATTEMPTS + 1):
        raw, _ = summarize.call_with_retry(client, prompt + feedback, max_retries=max_retries, sleep=sleep, log=log)
        last = attempt == INVALID_RESPONSE_ATTEMPTS
        try:
            return parse(raw, last)
        except ReviewError as exc:
            if last:
                raise
            log(f"{label} invalid response ({exc}); retrying")
            feedback = f"\n\nYour previous answer was rejected: {exc}. Re-do it; every quote must be copied exactly from the transcript above."


def review_video(video_dir, client, chunk_chars=DEFAULT_CHUNK_CHARS, overlap_chars=OVERLAP_CHARS, sleep=None, log=lambda m: None, max_retries=5, contradiction_checker=None, final=False,
                 new_pair=False):
    video_dir = Path(video_dir)
    try:
        summary_bytes = (video_dir / "summary.md").read_bytes()
        transcript_bytes = (video_dir / "transcript.md").read_bytes()
        transcript = (video_dir / "transcript.md").read_text(encoding="utf-8")
    except OSError as exc:
        raise ReviewError(f"cannot read summary/transcript: {exc}") from exc
    digest = summary_hash(summary_bytes)
    checker = contradiction_checker_for(client, max_retries, sleep, log, contradiction_checker)
    up_to_date = current_stored_review(video_dir, client, chunk_chars, overlap_chars, final, max_retries, checker,
                                       new_pair)
    if up_to_date:
        log(f"{video_dir.name}: current {'gate' if 'owner_gate' in up_to_date else 'hash-bound'} review; skipping")
        return up_to_date
    entries = summarize.parse_transcript(transcript)
    if not entries:
        raise ReviewError("transcript has no timestamped lines")
    summary = summary_bytes.decode("utf-8")
    claims = extract_claims(summary)
    if not claims:
        raise ReviewError("summary has no reviewable claims")
    try:
        owner_gate.preflight(video_dir, summary_bytes, transcript_bytes, claims)  # before any model call
    except owner_gate.OwnerGateError as exc:
        raise ReviewError(f"owner gate blocked before any model call: {exc}") from exc
    chunks = chunk_overlapping(entries, chunk_chars, overlap_chars)
    rendered_chunks = [summarize.render_chunk(chunk) for chunk in chunks]
    chosen = candidate_chunks(claims, rendered_chunks)
    reviews = []
    # Validated chunk results are cached (keyed by summary + chunk content) so a rerun after a
    # failure only redoes the failed chunks. Deleted once the review is written.
    progress_path = video_dir / PROGRESS_NAME
    try:
        progress = json.loads(progress_path.read_text(encoding="utf-8"))
        if progress.get("summary_sha256") != digest or progress.get("version") != PROGRESS_VERSION:
            progress = {}
    except (OSError, ValueError, AttributeError):
        progress = {}
    cached = progress.get("chunks", {}) if isinstance(progress, dict) else {}
    if final:
        cached = {}  # D3: a final run reuses no progress cache (chunk reviews and coverage audit are redone)
    def save():
        summarize.write_atomic(progress_path, json.dumps(
            {"summary_sha256": digest, "version": PROGRESS_VERSION, "chunks": cached}, ensure_ascii=False))
    for i, chunk in enumerate(chunks, 1):
        rendered = rendered_chunks[i - 1]
        chunk_claims = [c for c in claims if (i - 1) in chosen[c["id"]]]
        valid_ids = {c["id"] for c in chunk_claims}
        listed = ",".join(sorted(valid_ids))
        key = sha256_hex(f"{i}/{len(chunks)}\n{listed}\n{rendered}".encode("utf-8"))
        if key in cached:
            reviews.append(cached[key])
            log(f"{video_dir.name}: chunk {i}/{len(chunks)} restored from progress cache")
            continue
        prompt = prompt_for_review(chunk_claims, rendered, "claim review", i, len(chunks))
        data = _ask(client, prompt, lambda raw, salvage: parse_model_review(raw, rendered, valid_ids, salvage),
                    f"{video_dir.name}: chunk {i}/{len(chunks)}", log, max_retries, sleep)
        for item in data["claims"]:
            item["chunk"] = i
        for item in data["concerns"] + data["omitted_topics"]:
            item["chunk"] = i
        reviews.append(data)
        cached[key] = data
        save()
        log(f"{video_dir.name}: reviewed chunk {i}/{len(chunks)}")
    # Final whole-summary coverage audit over the omissions the chunk reviewers proposed.
    # With a ledger or decisions file the audit ALWAYS runs, even when the chunks nominated no omissions: it is the
    # model's check of the whole summary and segment coverage is added on top, never in its place.
    candidates = [t for r in reviews for t in r["omitted_topics"]]
    if candidates or owner_gate.engaged(video_dir):
        key = "coverage:" + sha256_hex(json.dumps(candidates, ensure_ascii=False, sort_keys=True).encode())
        if key in cached:
            audit = cached[key]
        else:
            audit = _ask(client, prompt_for_coverage_audit(claims, candidates),
                         lambda raw, salvage: parse_coverage_audit(raw, transcript),
                         f"{video_dir.name}: coverage audit", log, max_retries, sleep)
            cached[key] = audit
            save()
        log(f"{video_dir.name}: coverage audit done")
    else:
        audit = {"coverage_complete": True, "omissions": []}
    by_claim = {}
    for r in reviews:
        for item in r["claims"]:
            by_claim.setdefault(item["id"], []).append(item)
    aggregated = [aggregate_claim(c, by_claim.get(c["id"], [])) for c in claims]
    concerns = [c for r in reviews for c in r["concerns"]]
    result = {
        "video_id": json.loads((video_dir / "metadata.json").read_text(encoding="utf-8"))["video_id"],
        "summary_sha256": digest,
        "verdict": determine_verdict(aggregated, concerns, audit["coverage_complete"]),
        "chunks": len(chunks),
        "claims": aggregated,
        "concerns": concerns,
        "coverage_complete": audit["coverage_complete"],
        "omissions": audit["omissions"],
    }
    try:
        previous_bytes = (video_dir / "review.md").read_bytes()
    except OSError:
        previous_bytes = b""
    try:
        # Every run without --final is provisional and works from the stored review; the final run reuses nothing
        # and is compared with it. The gate hashes the raw transcript bytes (owner_gate.apply).
        gate = owner_gate.apply(video_dir, summary_bytes, transcript, claims, aggregated, concerns,
                                {"coverage_complete": audit["coverage_complete"], "omissions": audit["omissions"],
                                 "candidates_seen": len(candidates)},
                                determine_verdict, checker, owner_gate.gate_in(previous_bytes),
                                gate_review_rules(client, chunk_chars, overlap_chars, max_retries),
                                Path(__file__).resolve().parent.parent, by_claim, final, transcript_bytes, new_pair)
    except owner_gate.OwnerGateError as exc:
        raise ReviewError(f"owner gate blocked: {exc}") from exc
    compared = bool(gate and gate.get("confirmation"))
    if compared:
        gate["provisional_sha256"] = sha256_hex(previous_bytes)
    if gate:
        result.update({"verdict": gate["verdict"], "claims": gate["claims"],
                       "coverage_complete": gate["coverage_complete"], "omissions": audit["omissions"],
                       "owner_gate": gate})
    # Re-check before writing to avoid binding a review to a concurrent summary edit.
    if summary_hash((video_dir / "summary.md").read_bytes()) != digest:
        raise ReviewError("summary changed during review; result not recorded")
    if compared:  # the final result replaces review.md: keep the provisional one it was compared with (story 3.17)
        summarize.write_atomic(video_dir / owner_gate.PROVISIONAL_NAME, previous_bytes.decode("utf-8"))
    summarize.write_atomic(video_dir / "review.md", json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    progress_path.unlink(missing_ok=True)
    return result


def decide_pair(video_dir, client, max_retries=5):
    """Apply the owner's new accepted-omitted model-omission entries to the stored pair and store the final result when
    the pair now confirms (owner_gate.decide_pair). No model is called: `client` only names the review rules of the pair.
    Raises owner_gate.OwnerGateError or ReviewError, with nothing written, in every other case."""
    video_dir = Path(video_dir)
    result = owner_gate.decide_pair(video_dir, gate_review_rules(client, max_retries=max_retries),
                                    contradiction_checker_for(client, max_retries), determine_verdict)
    gate = result["owner_gate"]
    content = json.dumps(result, ensure_ascii=False, indent=2) + "\n"
    try:
        # Re-check before writing, so the result never binds to a file that changed meanwhile.
        now = owner_gate.input_hashes(video_dir, (video_dir / "summary.md").read_bytes(),
                                      (video_dir / "transcript.md").read_bytes())
        if (any(gate["binding"][key] != value for key, value in now.items())
                or sha256_hex((video_dir / "review.md").read_bytes()) != gate["decided_after_pair"]["final_review_sha256"]
                or sha256_hex((video_dir / owner_gate.PROVISIONAL_NAME).read_bytes()) != gate["provisional_sha256"]):
            raise ReviewError("a file of the pair changed while the step ran; run it again")
        summarize.write_atomic(video_dir / "review.md", content)
    except (OSError, UnicodeError) as exc:
        raise ReviewError(f"cannot store the result: {exc}") from exc
    return result


def commit_review(video_dir, video_id, repo_root):
    rel = os.path.relpath(video_dir, repo_root)
    paths = [f"{rel}/review.md"]
    if (owner_gate.previous_gate(video_dir) or {}).get("provisional_sha256"):
        paths.append(f"{rel}/{owner_gate.PROVISIONAL_NAME}")  # the other half of the pair this result belongs to
    added = subprocess.run(["git", "add", "--", *paths], cwd=repo_root, capture_output=True, text=True)
    if added.returncode:
        raise ReviewError(f"git add failed: {added.stderr.strip()}")
    done = subprocess.run(["git", "commit", "-m", f"content: fidelity review for {video_id} (review-summaries)", "--", *paths], cwd=repo_root, capture_output=True, text=True)
    if done.returncode:
        raise ReviewError(f"git commit failed: {(done.stderr or done.stdout).strip()}")


RECORD_LINE = re.compile(r"^- video `([^`]*)`", re.M)


def check_record_dir(record_dir, video_id):
    """Raise ReviewError, before any model call, when the record folder cannot take this run's record: the path
    exists and is not a directory; record.md is unreadable or not UTF-8; record.md already names a video other than
    `video_id` (the folder holds one video's record); the folder already holds a review.md (one folder per run);
    the folder cannot be inspected (e.g. a permission error) or written to (the folder, or its nearest existing
    parent, or record.md); or the video id has a backtick or a newline (it would break the record line)."""
    video_id = str(video_id)
    if "`" in video_id or "\n" in video_id or "\r" in video_id:
        raise ReviewError("video id with a backtick or a newline cannot be written into record.md")
    try:
        folder = Path(record_dir)
        if folder.exists() and not folder.is_dir():
            raise ReviewError(f"--record-dir {record_dir} exists and is not a directory")
        record = folder / "record.md"
        try:
            named = set(RECORD_LINE.findall(record.read_text(encoding="utf-8")))
        except FileNotFoundError:
            named = set()
        except (OSError, UnicodeError) as exc:
            raise ReviewError(f"--record-dir {record_dir}: record.md is unreadable ({exc})") from exc
        other = sorted(named - {video_id})
        if other:
            raise ReviewError(f"--record-dir {record_dir} already holds the record of video {', '.join(other)}; "
                              f"use a new folder for {video_id}")
        if (folder / "review.md").exists() or (folder / "review.md").is_symlink():
            raise ReviewError(f"--record-dir {record_dir} already holds a review.md; each run needs a new folder")
        target = folder
        while not target.exists():
            target = target.parent  # keep_record creates the missing folders here
        if (not target.is_dir() or not os.access(target, os.W_OK | os.X_OK)
                or (record.exists() and not os.access(record, os.W_OK))):
            raise ReviewError(f"--record-dir {record_dir} is not writable")
    except OSError as exc:
        raise ReviewError(f"--record-dir {record_dir} cannot be checked ({exc})") from exc


def keep_record(video_dir, record_dir, video_id=None):
    """Keep the review.md this run produced in the run's record folder and write the video id, the verdict and its
    SHA-256 into record.md (a run's review was once lost). Each run needs a new folder: a folder that already holds
    a review.md, or the record of another video, is refused. Any failure is a ReviewError (never an OSError or a
    UnicodeError), so the batch never crashes."""
    video_dir, record_dir = Path(video_dir), Path(record_dir)
    try:
        data = (video_dir / "review.md").read_bytes()
        try:
            review = json.loads(data.decode("utf-8"))
        except ValueError:
            review = {}
        review = review if isinstance(review, dict) else {}
        video_id = video_id or review.get("video_id") or video_dir.name
        check_record_dir(record_dir, video_id)
        record_dir.mkdir(parents=True, exist_ok=True)
        summarize.write_atomic(record_dir / "review.md", data.decode("utf-8"))
        digest = sha256_hex(data)
        record = record_dir / "record.md"
        head = "" if record.exists() else "# Gate run record\n\n"
        with open(record, "a", encoding="utf-8") as handle:
            handle.write(f"{head}- video `{video_id}`, verdict `{review.get('verdict')}`: review.md SHA-256 "
                         f"`{digest}` ({len(data)} bytes), kept as `review.md` in this folder.\n")
    except (OSError, UnicodeError) as exc:
        raise ReviewError(f"cannot keep the record in {record_dir}: {exc}") from exc
    return digest


def run_batch(videos_dir, client, repo_root, limit=None, max_retries=5, commit=True, log=summarize.log_stderr,
              final=False, new_pair=False, record_dir=None):
    result = {"done": [], "skipped": [], "failed": [], "stopped_reset": None}
    newly_completed = 0
    entries = [e for e in queue_state.list_videos(videos_dir) if e["state"] == queue_state.SUMMARIZED]
    for entry in entries:
        if limit is not None and newly_completed >= limit:
            break
        try:
            stored = current_stored_review(entry["dir"], client, final=final, max_retries=max_retries,
                                           new_pair=new_pair)
            if stored:
                log(f"{entry['dir'].name}: current {'gate' if 'owner_gate' in stored else 'hash-bound'} review; skipping")
                result["skipped"].append(entry["video_id"])
                continue  # no review happened in this run: nothing is recorded
            if record_dir:
                check_record_dir(record_dir, entry["video_id"])  # before any model call
            review_video(entry["dir"], client, log=log, max_retries=max_retries, final=final, new_pair=new_pair)
            if record_dir:
                try:
                    keep_record(entry["dir"], record_dir, entry["video_id"])
                except (ReviewError, OSError, UnicodeError) as exc:
                    log(f"{entry['video_id']}: review.md written but NOT recorded or committed ({exc}); "
                        f"record and commit it by hand; keep {entry['dir'] / 'review.md'} in place (later runs "
                        f"compare with it); batch stopped")
                    if final:
                        log(f"{entry['video_id']}: if this run wrote {owner_gate.PROVISIONAL_NAME}, commit and keep it "
                            "together with review.md")
                    result["failed"].append(entry["video_id"])
                    break  # the record folder is not usable: no further paid review in this batch
            if commit:
                commit_review(entry["dir"], entry["video_id"], repo_root)
            result["done"].append(entry["video_id"])
            newly_completed += 1
        except review_batch.UsageLimitReached as exc:
            result["stopped_reset"] = exc.reset_text
            log(f"usage limit reached; stopping. Reset: {exc.reset_text}")
            break
        except (ReviewError, summarize.SummarizeError) as exc:
            log(f"warning: skipping {entry['video_id']}: {exc}")
            result["failed"].append(entry["video_id"])
    return result


def run_decide_pair(video_dir, client, repo_root, max_retries=5, commit=True):
    """The --decide-pair command. Exit code 0 when the pair confirms, 1 with the reasons on stderr when it is refused."""
    try:
        result = decide_pair(video_dir, client, max_retries)
    except (owner_gate.OwnerGateError, ReviewError) as exc:
        reasons = [f"{e['ref']}: {e['error']}" for e in getattr(exc, "errors", [])] or [str(exc)]
        print("\n- ".join([f"{video_dir}: refused, nothing written", *reasons]), file=sys.stderr)
        return 1
    gate = result["owner_gate"]
    print(f"{video_dir}: the pair confirms; new entries: {len(gate['decided_after_pair']['added'])}; "
          f"verdict: {gate['verdict']}")
    if commit:
        try:
            commit_review(video_dir, result.get("video_id") or Path(video_dir).name, repo_root)
        except ReviewError as exc:
            print(f"review.md was written but NOT committed ({exc}); commit it by hand, with "
                  f"{owner_gate.PROVISIONAL_NAME}", file=sys.stderr)
            return 1
    return 0


def main(argv=None, client=None):
    parser = argparse.ArgumentParser(description="Review video summaries with a local model client.")
    parser.add_argument("--videos-dir", default="videos")
    parser.add_argument("--provider", choices=["codex", "claude"], default="codex")
    parser.add_argument("--model", default="gpt-6.1-sol")
    parser.add_argument("--command", help="provider command; defaults to codex or claude")
    parser.add_argument("--claude-cmd", help=argparse.SUPPRESS)  # backward-compatible alias
    parser.add_argument("--limit", type=int)
    parser.add_argument("--max-retries", type=int, default=5)
    parser.add_argument("--no-commit", action="store_true")
    parser.add_argument("--final", action="store_true",
                        help="final full gate run with no delta reuse, compared with the last delta result")
    parser.add_argument("--new-pair", action="store_true",
                        help="owner-authorised fresh provisional run over an unresolved result on unchanged inputs; "
                             "follow it with a --final run; the old result stays on record")
    parser.add_argument("--record-dir", help="keep the review.md this run produced here and write the video id, "
                                             "verdict and SHA-256 into record.md; a skipped, already current video "
                                             "is not recorded (needs --limit 1: the folder holds one video's "
                                             "record; each run needs a new folder, one that already holds a "
                                             "review.md is refused)")
    parser.add_argument("--decide-pair", metavar="VIDEO_DIR",
                        help="no model call: apply the new accepted-omitted model-omission entries of "
                             "omissions-decided.json to the stored pair of this video, and store the final result only "
                             "when the pair confirms; review.md must match the version committed in git; pass the same "
                             "--model and --max-retries as the two runs")
    args = parser.parse_args(argv)
    if args.decide_pair is not None:
        for name, given in (("--final", args.final), ("--new-pair", args.new_pair), ("--limit", args.limit is not None),
                            ("--record-dir", args.record_dir is not None)):
            if given:
                parser.error(f"--decide-pair cannot be combined with {name}")
    if args.record_dir and args.limit != 1:
        parser.error("--record-dir needs --limit 1")
    if args.new_pair and args.final:
        parser.error("--new-pair starts with a provisional run; it cannot be combined with --final")
    if client is None:
        command = args.command or args.claude_cmd
        if args.provider == "codex":
            client = review_batch.CodexClient(command or os.environ.get("REVIEW_SUMMARIES_CODEX", "codex"),
                                              args.model)
        else:
            client = review_batch.ClaudeClient(command or os.environ.get("REVIEW_SUMMARIES_CLAUDE", "claude"),
                                               args.model)
    if args.decide_pair is not None:
        return run_decide_pair(args.decide_pair, client, Path(__file__).resolve().parent.parent, args.max_retries,
                               not args.no_commit)
    result = run_batch(args.videos_dir, client, Path(__file__).resolve().parent.parent,
                       args.limit, args.max_retries, not args.no_commit, final=args.final, new_pair=args.new_pair,
                       record_dir=args.record_dir)
    print(f"reviewed {len(result['done'])}, failed {len(result['failed'])}")
    if result["stopped_reset"]:
        print(f"stopped at usage limit; resets: {result['stopped_reset']}")
        return 0
    return 1 if result["failed"] and not result["done"] else 0

if __name__ == "__main__":
    sys.exit(main())
