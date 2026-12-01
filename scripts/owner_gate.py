"""Owner-asserted annotations and decided omissions for the summary gate (stdlib only).

review_summaries.py only calls apply(); everything else lives here. Behaviour follows story 3.1:
  1. annotation ledger bound to exact summary text and to the summary/transcript SHA-256
  2. owner_asserted claims (no contradiction in the WHOLE transcript) and the qualified verdict
  3. one segment per transcript caption (ID and content hash independent of review chunks), a claim-to-caption
     mapping (a caption is covered only when verified quotes, matched on whole words, cover ALL its words; the
     uncovered rest is a blocking gap) and reproducible computed gaps
  4. omissions-decided.json reconciled to gaps by time overlap
  5. delta planning with reuse rules, provisional marking, and full confirmation
  6. criterion-2 amendment check

All ranges are half-open: start inclusive, end exclusive, in whole seconds.

What the contradiction check cannot prove (D4, owner decision 2026-11-28): a model that was shown the whole
transcript answered "no contradiction". A cited contradiction is verified verbatim, but its ABSENCE is the model's
word: the tool cannot verify that the model read every caption, noticed every conflict, or was not truncated
silently. It therefore refuses to qualify when the prompt would exceed the configured size limit of the model
(PROMPT_LIMITS / DEFAULT_PROMPT_LIMIT), because a limited check is not a whole-transcript check. Material outside the
transcript (what the speaker showed, audio the captions mis-transcribed) is uncheckable too: the owner's
`audio-confirmed` basis is the only record of it.
"""

import copy
import hashlib
import json
import re
import subprocess
import unicodedata
from datetime import date, datetime
from pathlib import Path

from fidelity import (RANGE, TIMESTAMP_LINE, evidence_timestamp_matches, in_section_window,
                      resolve_quote, squash, stamp, to_seconds)

LEDGER_NAME = "annotations.json"
DECISIONS_NAME = "omissions-decided.json"
AMENDMENT_NAME = "criterion2-amendment.json"
SEGMENT_RULE = "per-caption"
RULES_VERSION = "owner-gate-3"
# Contradiction prompt size limit in characters, per model (D4). The whole transcript must fit; an unlisted model
# gets the conservative default. The owner sets these from the model's real context window.
# The contradiction model is pinned by its exact ID, never an alias (an alias can move without changing the rules
# fingerprint); 400_000 is the owner-confirmed limit for it (E1, 2026-11-30).
CONTRADICTION_MODEL = "claude-sonnet-5-5"
PROMPT_LIMITS = {"gpt-6.1-sol": 400_000, "sonnet": 400_000, CONTRADICTION_MODEL: 400_000}
DEFAULT_PROMPT_LIMIT = 150_000
BASES = {"audio-confirmed", "approved-paraphrase"}
DISPOSITIONS = {"covered", "accepted-omitted", "to-add"}
PROVISIONAL = "provisional "
UNRESOLVED = "unresolved"
UNCONFIRMED = "unconfirmed"
INPUT_KEYS = ("summary_sha256", "transcript_sha256", "ledger_sha256", "decisions_sha256")
PROVISIONAL_LIMIT_NOTE = ("not built: a provisional run does not limit its work to changed claims and touched "
                          "segments; every claim is reviewed and every caption is mapped again")
KNOWN_COVERAGE_EVIDENCE = {"omissions-decided.json", "segment-mapping", "model-coverage-audit"}


class OwnerGateError(Exception):
    """Blocking error. `errors` is a list of {"ref": <entry id | "ledger" | "decisions">, "error": text}."""

    def __init__(self, errors):
        self.errors = errors
        super().__init__("; ".join(f"{e['ref']}: {e['error']}" for e in errors))


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def sha256_json(obj):
    return sha256_bytes(json.dumps(obj, ensure_ascii=False, sort_keys=True).encode("utf-8"))


def norm(text):
    """NFC, without a leading byte-order mark (it would hide the first caption). Hashes stay on the raw bytes."""
    text = unicodedata.normalize("NFC", text)
    return text[1:] if text.startswith("\ufeff") else text


def git_commit(cwd):
    try:
        done = subprocess.run(["git", "rev-parse", "HEAD"], cwd=cwd, capture_output=True, text=True)
    except OSError:
        return None
    return done.stdout.strip() or None if done.returncode == 0 else None


# ---------------------------------------------------------------- ranges (half-open)

def merge(ranges):
    out = []
    for a, b in sorted(r for r in ranges if r[1] > r[0]):
        if out and a <= out[-1][1]:
            out[-1] = (out[-1][0], max(out[-1][1], b))
        else:
            out.append((a, b))
    return out


def intersect(ranges, other):
    out = []
    for a, b in ranges:
        for c, d in other:
            lo, hi = max(a, c), min(b, d)
            if lo < hi:
                out.append((lo, hi))
    return merge(out)


def subtract(ranges, other):
    out = []
    for a, b in merge(ranges):
        cur = a
        for c, d in merge(other):
            if d <= cur or c >= b:
                continue
            if c > cur:
                out.append((cur, c))
            cur = max(cur, d)
        if cur < b:
            out.append((cur, b))
    return out


def fmt(ranges):
    return [f"{stamp(a)}-{stamp(b)}" for a, b in ranges]


def parse_range(value):
    """'HH:MM:SS-HH:MM:SS' -> (start, end) end-exclusive; a single stamp covers one second."""
    match = RANGE.fullmatch(value.strip()) if isinstance(value, str) else None
    if not match:
        return None
    lo = to_seconds(match.group(1))
    hi = to_seconds(match.group(2)) if match.group(2) else lo + 1
    return (lo, hi) if hi > lo else None


def _evidence_interval(timestamp):
    """Fidelity evidence ranges are CLOSED ("HH:MM:SS-HH:MM:SS" ends at the last caption's own second), unlike
    the half-open ranges of decisions; convert so a quote ending exactly on a segment edge touches that segment."""
    match = RANGE.fullmatch(timestamp.strip()) if isinstance(timestamp, str) else None
    if not match:
        return None
    lo = to_seconds(match.group(1))
    hi = to_seconds(match.group(2)) if match.group(2) else lo
    return (lo, hi + 1) if hi >= lo else None


def captions_in(transcript, lo, hi):
    """Caption lines (NFC) whose second lies in [lo, hi); lets a reader see what a gap contains."""
    out = []
    for line in norm(transcript).splitlines():
        parsed = TIMESTAMP_LINE.match(line.strip())
        if parsed:
            at = int(parsed.group(1)) * 3600 + int(parsed.group(2)) * 60 + int(parsed.group(3))
            if lo <= at < hi:
                out.append(f"[{stamp(at)}] {parsed.group(4).strip()}")
    return out


# ---------------------------------------------------------------- transcript segments (one per caption)

def caption_lines(transcript):
    """[(second, squashed NFC words)] of every timestamped caption that holds words, in transcript order."""
    out = []
    for line in norm(transcript).splitlines():
        parsed = TIMESTAMP_LINE.match(line.strip())
        if parsed:
            at = int(parsed.group(1)) * 3600 + int(parsed.group(2)) * 60 + int(parsed.group(3))
            text = squash(parsed.group(4))
            if text:  # a caption without words (silence marker, punctuation) has nothing to cover
                out.append((at, text))
    return out


def segment_inventory(transcript):
    """One segment per caption, independent of review chunks: id `cap-<second>` (`cap-<second>-<n>` for the
    n-th caption sharing a second) and a content hash of the second plus the caption words.
    Returns {id: {"id","start","end","index","sha256"}} in transcript order; end is exclusive."""
    out, seen = {}, {}
    for index, (at, text) in enumerate(caption_lines(transcript)):
        seen[at] = seen.get(at, 0) + 1
        seg_id = f"cap-{at:06d}" + (f"-{seen[at]}" if seen[at] > 1 else "")
        out[seg_id] = {"id": seg_id, "start": at, "end": at + 1, "index": index, "words": len(text.split()),
                       "sha256": sha256_bytes(f"{at} {text}".encode("utf-8"))}
    return out


class CaptionIndex:
    """Where each caption word sits in the joined, squashed transcript, so a verified quote can be mapped to the
    caption words it actually matches (same joining and occurrence choice as fidelity.resolve_quote, but matched on
    whole words: a mid-word fragment matches nothing)."""

    def __init__(self, transcript, segments):
        self.ids = list(segments)
        self.lines = caption_lines(transcript)
        self.tokens, self.owner = [], []  # every word of the transcript, and (caption index, word index) of it
        for ci, (_, text) in enumerate(self.lines):
            for wi, word in enumerate(text.split()):
                self.tokens.append(word)
                self.owner.append((ci, wi))
        self.size = {self.ids[ci]: len(text.split()) for ci, (_, text) in enumerate(self.lines)}

    def match(self, quote, timestamp):
        """({caption id: [indices of the caption's words the quote holds]}) for the occurrence of the quote at the
        cited range (the first occurrence when no range is cited). Empty when the quote is not found on whole words,
        or when a range is cited and no whole-word occurrence lies in it (a quote never covers a caption it does not
        cite)."""
        needle = squash(norm(quote)).split()
        if not needle:
            return {}
        n = len(needle)
        found = [pos for pos in range(len(self.tokens) - n + 1)
                 if self.tokens[pos] == needle[0] and self.tokens[pos:pos + n] == needle]
        if not found:
            return {}
        chosen = found[0]
        cited = RANGE.fullmatch(timestamp or "")
        if cited:
            lo, hi = to_seconds(cited.group(1)), to_seconds(cited.group(2) or cited.group(1))
            chosen = next((p for p in found if self.lines[self.owner[p][0]][0] <= hi
                           and lo <= self.lines[self.owner[p + n - 1][0]][0]), None)
            if chosen is None:
                return {}
        out = {}
        for ci, wi in self.owner[chosen:chosen + n]:
            out.setdefault(self.ids[ci], []).append(wi)
        return out


def _row_words(evidence, segments):
    """Union over a claim's evidence of the caption words its verified quotes cover: {caption id: [word index]}."""
    words = {}
    for ev in evidence:
        for sid, idx in (ev.get("covered_words") or {}).items():
            words.setdefault(sid, set()).update(idx)
    return {sid: sorted(words[sid]) for sid in segments if sid in words}


def covered_captions(segments, mapping):
    """Ids of captions whose words are ALL covered by the union of verified quotes (across quotes and claims)."""
    words = {}
    for row in mapping:
        for sid, idx in (row.get("covered_words") or {}).items():
            words.setdefault(sid, set()).update(idx)
    return [sid for sid, seg in segments.items() if seg["words"] and words.get(sid, set()) >= set(range(seg["words"]))]


def partly_covered(segments, mapping, transcript):
    """Captions a quote covers only in part: the uncovered rest is a blocking gap and is shown here as text."""
    words, texts = {}, dict(zip(segments, (text for _, text in caption_lines(transcript))))
    for row in mapping:
        for sid, idx in (row.get("covered_words") or {}).items():
            words.setdefault(sid, set()).update(idx)
    out = []
    for sid, seg in segments.items():
        done = words.get(sid, set())
        if done and len(done) < seg["words"]:
            rest = [w for i, w in enumerate(texts[sid].split()) if i not in done]
            out.append({"segment": sid, "range": fmt([(seg["start"], seg["end"])])[0], "covered_words": len(done),
                        "of": seg["words"], "uncovered_words": " ".join(rest)})
    return out


def claim_hash(claim):
    return sha256_bytes(norm(claim["claim"]).encode("utf-8"))


def claim_rows(claims):
    """Stable identity of each claim: content hash plus (section, ordinal within the section)."""
    ordinal, rows = {}, []
    for c in claims:
        ordinal[c["section"]] = ordinal.get(c["section"], 0) + 1
        rows.append({"hash": claim_hash(c), "section": c["section"], "ordinal": ordinal[c["section"]]})
    return rows


def _evidence_row(claim, ev, tn, index):
    """One piece of evidence. It counts only when the quote is verbatim, cited inside the claim's section
    window, and then covers only the caption words the quote matches (never the range it was cited with)."""
    quote, interval = ev.get("quote"), _evidence_interval(ev.get("timestamp"))
    counted = bool(interval and isinstance(quote, str)
                   and evidence_timestamp_matches(norm(quote), ev.get("timestamp"), tn)
                   and in_section_window(claim, ev.get("timestamp")))
    hit = index.match(quote, ev.get("timestamp")) if counted else {}
    return {"timestamp": ev.get("timestamp"), "quote": quote, "counted": counted, "segments": list(hit),
            "covered_words": hit, "partial": [sid for sid, idx in hit.items() if len(idx) < index.size[sid]]}


def _pairs(evidence):
    return sorted((str(e.get("timestamp")), str(e.get("quote"))) for e in evidence if isinstance(e, dict))


def _reusable_row(base, claim, tn, index, asserted, fresh):
    """A baseline mapping row is reused only when it re-verifies against the current transcript AND agrees with
    the fresh ordinary evidence of this run (a cached mapping never overrules what the review found now)."""
    if not isinstance(base, dict) or base.get("claim_hash") != claim_hash(claim) or bool(base.get("note")) != asserted:
        return False
    evidence = base.get("evidence")
    if not isinstance(evidence, list):
        return False
    if not asserted and _pairs(evidence) != _pairs(fresh):
        return False
    try:
        again = [_evidence_row(claim, ev, tn, index) for ev in evidence]
    except AttributeError:
        return False
    return (again == evidence and sorted({sid for ev in again for sid in ev["segments"]}) == sorted(base.get("segments", []))
            and _row_words(again, index.size) == base.get("covered_words"))


def claim_mapping(claims, aggregated, transcript, segments, asserted_ids=(), reusable=None):
    """Auditable claim-to-caption mapping from summary section timestamps and verified quote ranges.
    Only verbatim, in-window evidence counts and only for the captions it matches; a section timestamp alone
    and an owner annotation never do. `reusable` maps claim id -> baseline row (delta runs); a row is reused
    only when it re-verifies and agrees with this run's evidence."""
    tn = norm(transcript)
    index = CaptionIndex(tn, segments)
    by_id = {c["id"]: c for c in aggregated}
    rows = []
    for claim in claims:
        fresh = (by_id.get(claim["id"]) or {}).get("evidence", [])
        base = (reusable or {}).get(claim["id"])
        if base is not None and _reusable_row(base, claim, tn, index, claim["id"] in asserted_ids, fresh):
            rows.append({**copy.deepcopy(base), "claim_id": claim["id"], "reused": True})
            continue
        row = {"claim_id": claim["id"], "claim_hash": claim_hash(claim), "section": claim["section"],
               "section_start": claim.get("section_start"), "evidence": [], "segments": []}
        if base is not None:
            row["baseline_rejected"] = "baseline mapping disagrees with this run's evidence or no longer verifies"
        if claim["id"] in asserted_ids:
            row["note"] = "owner-asserted: annotation is not transcript evidence"
        else:
            for ev in fresh:
                one = _evidence_row(claim, ev, tn, index)
                row["evidence"].append(one)
                row["segments"] += one["segments"]
        row["segments"] = [sid for sid in segments if sid in set(row["segments"])]
        row["covered_words"] = _row_words(row["evidence"], segments)
        rows.append(row)
    return rows


def uncovered_segments(segments, mapping):
    """Ids of captions whose words verified claim quotes do not all cover (before owner decisions)."""
    covered = set(covered_captions(segments, mapping))
    return [sid for sid in segments if sid not in covered]


def computed_gaps(segments, mapping):
    """Uncovered time ranges derived only from the caption inventory and the mapping (deterministic)."""
    return merge([(segments[sid]["start"], segments[sid]["end"]) for sid in uncovered_segments(segments, mapping)])


# ---------------------------------------------------------------- 1. annotation ledger

def _parse_time(value):
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")) if isinstance(value, str) and "T" in value else None
    except ValueError:
        return None


def _anchor_claims(claims, needle):
    """Claim index of every occurrence of `needle`, counted ONLY over the claim text extract_claims keeps.
    Skipped regions (quotes, tables, Q: lines, headings, disclaimer) never count and so can never shift an
    occurrence number or rebind an anchor; an anchor spanning two claims matches nothing."""
    out = []
    for index, claim in enumerate(claims):
        text = norm(claim["claim"]).replace("**", "")
        pos = text.find(needle)
        while pos != -1:
            out.append(index)
            pos = text.find(needle, pos + 1)
    return out


def evidence_key(quote, timestamp, tn):
    """Identity of one piece of transcript evidence: its words and the canonical range it sits at; None
    when the quote is not verbatim transcript text at that timestamp."""
    if not isinstance(quote, str) or not quote.strip() or not isinstance(timestamp, str):
        return None
    nq = norm(quote)
    if not evidence_timestamp_matches(nq, timestamp, tn):
        return None
    return (squash(nq), resolve_quote(nq, tn, timestamp))


def load_json(path, ref):
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise OwnerGateError([{"ref": ref, "error": f"cannot read {Path(path).name}: {exc}"}]) from exc
    if not isinstance(data, dict):
        raise OwnerGateError([{"ref": ref, "error": f"{Path(path).name} must be a JSON object"}])
    return data


ID_PATTERN = re.compile(r"[\w.\-]{1,64}")


def is_calendar_date(value):
    """YYYY-MM-DD that is a real calendar date."""
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        return False
    try:
        date.fromisoformat(value)
    except ValueError:
        return False
    return True


def is_text(value):
    return isinstance(value, str) and bool(value.strip())


def ref_for(item, index, prefix):
    """Name to report for a ledger entry or decision: its id when well formed, else its position."""
    ident = item.get("id") if isinstance(item, dict) else None
    return ident if isinstance(ident, str) and ID_PATTERN.fullmatch(ident) else f"{prefix}[{index}]"


def _owner_approval_problems(approval, what, summary_sha, transcript_sha):
    """An owner approval is dated and timestamped and bound to BOTH the summary and the transcript it approved."""
    if (not isinstance(approval, dict) or approval.get("approved_by") != "owner"
            or _parse_time(approval.get("approved_at")) is None):
        return [f"missing dated and timestamped owner approval for {what} (historical IDs, class overrides "
                "and reviewer confirmations are provenance, not approval)"]
    if approval.get("summary_sha256") != summary_sha or approval.get("transcript_sha256") != transcript_sha:
        return [f"approval for {what} is not bound to this summary and transcript "
                "(approval.summary_sha256 and transcript_sha256 must match)"]
    return []


def validate_ledger(ledger, summary_bytes, transcript_bytes, claims):
    """Return (entries, errors). Entries are never dropped or rebound: every defect is an error
    naming the entry or the ledger. entries holds the valid ones with their bound claim."""
    errors, entries = [], []
    summary_sha, transcript_sha = sha256_bytes(summary_bytes), sha256_bytes(transcript_bytes)
    if ledger.get("summary_sha256") != summary_sha:
        errors.append({"ref": "ledger", "error": "summary SHA-256 changed since the ledger was bound"})
    if ledger.get("transcript_sha256") != transcript_sha:
        errors.append({"ref": "ledger", "error": "transcript SHA-256 changed since the ledger was bound"})
    raw = ledger.get("entries")
    if not isinstance(raw, list):
        return [], errors + [{"ref": "ledger", "error": "entries must be a list"}]
    transcript = transcript_bytes.decode("utf-8")
    tn = norm(transcript)
    seen, bound = set(), {}
    for index, entry in enumerate(raw):
        ref = ref_for(entry, index, "entries")
        problems = []
        if not isinstance(entry, dict):
            errors.append({"ref": ref, "error": "entry must be an object"})
            continue
        if ref != entry.get("id"):
            problems.append(f"id must be a string of letters, digits, '.', '_' or '-' (got {entry.get('id')!r})")
        if ref in seen:
            problems.append("duplicate entry id")
        seen.add(ref)
        anchor = entry.get("anchor")
        rationale = entry.get("rationale")
        if not isinstance(anchor, str) or not anchor.strip():
            problems.append("missing anchor text")
        if not isinstance(rationale, dict) or rationale.get("basis") not in BASES or not is_text(rationale.get("text")):
            problems.append(f"rationale needs text (a non-empty string) and basis {sorted(BASES)}")
        problems += _owner_approval_problems(entry.get("approval"), "the annotation", summary_sha, transcript_sha)
        window = parse_range(entry.get("transcript_ref"))
        if window is None:
            problems.append("missing transcript timestamp or range")
        elif not any(window[0] <= int(m.group(1)) * 3600 + int(m.group(2)) * 60 + int(m.group(3)) < window[1]
                     for m in map(TIMESTAMP_LINE.match, map(str.strip, tn.splitlines())) if m):
            problems.append("transcript_ref holds no transcript caption")
        reviewed, review_approval = [], None
        review = entry.get("contradiction_review")
        if review is not None:
            evidence = review.get("evidence") if isinstance(review, dict) else None
            if not isinstance(evidence, list) or not evidence:
                problems.append("contradiction_review needs evidence [{quote, timestamp}]")
            else:
                for ev in evidence:
                    key = evidence_key(ev.get("quote"), ev.get("timestamp"), tn) if isinstance(ev, dict) else None
                    if key is None:
                        problems.append("contradiction_review evidence is not verbatim transcript text at its timestamp")
                    else:
                        reviewed.append(key)
            more = _owner_approval_problems(review.get("approval") if isinstance(review, dict) else None,
                                            "the reviewed contradiction", summary_sha, transcript_sha)
            problems += more
            if not more:
                review_approval = review["approval"]
        owner_index = None
        if isinstance(anchor, str) and anchor.strip():
            needle = norm(anchor).replace("**", "")
            found = _anchor_claims(claims, needle)
            location = entry.get("occurrence")
            if not found:
                problems.append("anchor does not match the text of any reviewed claim (it may span two claims or "
                                "sit only in skipped text: a quote, table, Q: line or heading)")
            elif len(found) > 1 and location is None:
                problems.append(f"ambiguous anchor: {len(found)} occurrences and no location")
            elif location is None and len(found) == 1:
                owner_index = found[0]
            elif not isinstance(location, int) or isinstance(location, bool) or not 1 <= location <= len(found):
                problems.append(f"occurrence {location!r} does not exist ({len(found)} found)")
            else:
                owner_index = found[location - 1]
            if owner_index is not None:
                if owner_index in bound:
                    problems.append(f"anchor binds the same claim as {bound[owner_index]}")
                    owner_index = None
                else:
                    bound[owner_index] = ref
        if problems:
            errors += [{"ref": ref, "error": p} for p in problems]
        elif owner_index is not None:
            claim = claims[owner_index]
            partial = needle.strip() != norm(claim["claim"]).replace("**", "").strip()
            entries.append({"id": ref, "entry": entry, "claim": claim, "sha256": sha256_json(entry),
                            "partial": partial, "reviewed": reviewed, "review_approval": review_approval})
    return entries, errors


# ---------------------------------------------------------------- 2. contradiction interface

class ContradictionChecker:
    """Interface. check(claim_text, transcript_text, entry) -> dict with
    contradicts (bool), evidence ([{quote, timestamp}]), scope == "whole-transcript",
    transcript_sha256 (of the full transcript searched). Implementations must be given the whole transcript."""

    def check(self, claim_text, transcript_text, entry):  # pragma: no cover - interface
        raise NotImplementedError

    def fingerprint(self):
        """What identifies this checker in the rules fingerprint (a different checker invalidates reuse)."""
        return f"{type(self).__module__}.{type(self).__qualname__}"


def prompt_limit(model):
    """Configured contradiction-prompt size limit, in characters, for `model` (the conservative default for an
    unlisted model)."""
    return PROMPT_LIMITS.get(model, DEFAULT_PROMPT_LIMIT)


class ModelContradictionChecker(ContradictionChecker):
    """Production adapter: ask(prompt) -> raw model text. The prompt carries the entire transcript.
    The check refuses (fails closed) when the prompt exceeds `max_prompt_chars`, the configured limit for the
    model: a prompt the model cannot take whole would be a limited check, which cannot qualify (D4)."""

    def __init__(self, ask, max_prompt_chars=DEFAULT_PROMPT_LIMIT, model=None):
        self.ask, self.max_prompt_chars, self.model = ask, max_prompt_chars, model

    def fingerprint(self):
        return f"{super().fingerprint()}:{self.model}:{self.max_prompt_chars}"

    def check(self, claim_text, transcript_text, entry):
        prompt = ("The owner has approved this summary claim without transcript support. Decide ONLY whether the "
                  "transcript below contradicts it. Not being mentioned is not a contradiction.\n"
                  f"Claim: {claim_text}\n\nTranscript (complete):\n{transcript_text}\n\n"
                  'Answer JSON only: {"contradicts": bool, "evidence": [{"quote": "<verbatim>", "timestamp": "HH:MM:SS"}]}')
        ref = entry.get("id", "entry")
        if len(prompt) > self.max_prompt_chars:
            raise OwnerGateError([{"ref": ref, "error": (
                f"contradiction prompt is {len(prompt)} characters, over the {self.max_prompt_chars} limit configured "
                f"for model {self.model!r}; the whole transcript cannot be checked, so the claim cannot qualify")}])
        raw = self.ask(prompt)
        try:
            data = json.loads(raw[raw.index("{"):raw.rindex("}") + 1])
        except (ValueError, TypeError) as exc:
            raise OwnerGateError([{"ref": ref, "error": "contradiction check returned no complete JSON object "
                                   "(truncated or malformed reply)"}]) from exc
        if not isinstance(data, dict):
            raise OwnerGateError([{"ref": ref, "error": "contradiction check did not return a JSON object"}])
        data["scope"] = "whole-transcript"
        data["transcript_sha256"] = sha256_bytes(transcript_text.encode("utf-8"))
        return data


def _valid_outcome(outcome, tn, transcript_sha):
    """A cached contradiction outcome is trusted only if it is well formed, covers this exact transcript and
    its cited evidence is still verbatim transcript text."""
    if not isinstance(outcome, dict) or not isinstance(outcome.get("contradicts"), bool):
        return False
    if outcome.get("scope") != "whole-transcript" or outcome.get("transcript_sha256") != transcript_sha:
        return False
    evidence = outcome.get("evidence")
    if not isinstance(evidence, list) or any(
            not isinstance(e, dict) or evidence_key(e.get("quote"), e.get("timestamp"), tn) is None for e in evidence):
        return False
    return bool(evidence) if outcome["contradicts"] else True


def _found(source, quote, timestamp, tn, finding=None):
    key = evidence_key(quote, timestamp, tn)
    item = {"source": source, "quote": quote, "timestamp": timestamp}
    if finding:
        item["finding"] = finding
    return item, key


def check_asserted(entries, transcript, checker, rules_hash, baseline=None, ordinary=None):
    """Run (or verifiably reuse) the contradiction check for each valid entry and merge it with any
    contradiction the ordinary review reported for that claim (`ordinary`: claim id -> raw review items).
    A contradiction blocks and cites its quote and timestamp. The claim becomes owner_asserted only when
    its ledger entry records exactly that contradiction, reviewed and approved by the owner."""
    tn = norm(transcript)
    transcript_sha = sha256_bytes(transcript.encode("utf-8"))
    old = (baseline or {}).get("contradiction", {})
    old = old if isinstance(old, dict) else {}
    asserted, contradictions, overrides, cache = [], [], [], {}
    reused, checked, invalidated, errors = [], [], [], []
    for item in entries:
        claim, ref, entry = item["claim"], item["id"], item["entry"]
        key = sha256_json([claim_hash(claim), claim["section"], item["sha256"], transcript_sha, rules_hash])
        prior = old.get(key)
        if prior is not None and _valid_outcome(prior, tn, transcript_sha):
            outcome, was_reused = prior, True
        else:
            if prior is not None:
                invalidated.append(ref)
            if checker is None:
                errors.append({"ref": ref, "error": "no contradiction checker supplied; the claim cannot qualify"})
                continue
            data = checker.check(claim["claim"], transcript, entry)
            ok = (isinstance(data, dict) and data.get("scope") == "whole-transcript"
                  and data.get("transcript_sha256") == transcript_sha and isinstance(data.get("contradicts"), bool))
            if not ok:
                errors.append({"ref": ref, "error": "check did not search the whole transcript; cannot qualify"})
                continue
            listed = data.get("evidence") if isinstance(data.get("evidence"), list) else []
            cited = [e for e in listed
                     if isinstance(e, dict) and evidence_key(e.get("quote"), e.get("timestamp"), tn) is not None]
            if data["contradicts"] and not cited:
                errors.append({"ref": ref, "error": "contradiction reported without verbatim transcript evidence"})
                continue
            if data["contradicts"] and len(cited) != len(listed):
                # A contradiction is never silently narrowed: an item that fails verification blocks the entry.
                errors.append({"ref": ref, "error": (
                    f"contradiction reported and {len(listed) - len(cited)} of {len(listed)} cited items are not "
                    "verbatim transcript text at their timestamp; the entry is blocked, not narrowed")})
                continue
            outcome = {"contradicts": data["contradicts"], "evidence": cited, "scope": "whole-transcript",
                       "transcript_sha256": transcript_sha}
            was_reused = False
        cache[key] = outcome
        (reused if was_reused else checked).append(ref)
        found = []  # [(public item, key)]
        if outcome["contradicts"]:
            found += [_found("contradiction-check", e["quote"], e["timestamp"], tn) for e in outcome["evidence"]]
        for raw in (ordinary or {}).get(claim["id"], []):
            if raw.get("contradicts"):
                found.append(_found("ordinary-review", raw.get("quote"), raw.get("timestamp"), tn, raw.get("finding")))
        row = {"claim_id": claim["id"], "claim": claim["claim"], "ledger_ref": ref,
               "basis": entry["rationale"]["basis"], "anchor": entry["anchor"],
               "rationale": entry["rationale"]["text"], "approved_at": entry["approval"]["approved_at"],
               "transcript_ref": entry["transcript_ref"], "partial": item["partial"]}
        if not found:
            asserted.append(row)
            continue
        evidence = [f for f, _ in found]
        covered = all(k is not None and k in item["reviewed"] for _, k in found)
        if covered:
            record = {**row, "evidence": evidence, "review_approved_at": item["review_approval"]["approved_at"]}
            overrides.append(record)
            asserted.append({**row, "overridden_contradictions": evidence})
        else:
            note = ("a contradiction here is new or different from the one the owner reviewed; it needs a new review"
                    if item["reviewed"] else "no owner review of this contradiction is recorded in the ledger entry")
            contradictions.append({**row, "evidence": evidence, "note": note})
    if errors:
        raise OwnerGateError(errors)
    return asserted, contradictions, overrides, {"checked": checked, "reused": reused, "invalidated": invalidated}, cache


# ---------------------------------------------------------------- 4. omission decisions

def validate_decisions(data, segments):
    errors, decisions, seen = [], [], set()
    raw = data.get("decisions")
    if not isinstance(raw, list):
        raise OwnerGateError([{"ref": "decisions", "error": "decisions must be a list"}])
    for index, d in enumerate(raw):
        ref = ref_for(d, index, "decisions")
        problems = []
        if not isinstance(d, dict):
            errors.append({"ref": ref, "error": "decision must be an object"})
            continue
        if ref != d.get("id"):
            problems.append(f"id must be a string of letters, digits, '.', '_' or '-' (got {d.get('id')!r})")
        if ref in seen:
            problems.append("duplicate decision id")
        seen.add(ref)
        rng = parse_range(d.get("range"))
        if rng is None or "-" not in str(d.get("range")):
            problems.append("range must be HH:MM:SS-HH:MM:SS")
        if d.get("disposition") not in DISPOSITIONS:
            problems.append(f"disposition must be one of {sorted(DISPOSITIONS)}")
        for key in ("source", "rationale"):
            if not is_text(d.get(key)):
                problems.append(f"missing {key} (a non-empty string)")
        if not is_calendar_date(d.get("date")):
            problems.append("missing or invalid date (a calendar date, YYYY-MM-DD)")
        ev = d.get("evidence")
        if not isinstance(ev, dict) or not isinstance(ev.get("segments"), dict) or not ev["segments"]:
            problems.append("missing transcript evidence (evidence.segments: {segment id: sha256})")
        elif rng is not None:
            # The evidence must be the transcript of the decided range itself, no more and no less.
            inside = {sid for sid, s in segments.items() if s["start"] < rng[1] and rng[0] < s["end"]}
            cited = set(ev["segments"])
            if not inside:
                problems.append("range holds no transcript segment")
            else:
                outside = sorted(sid for sid in cited if sid in segments and sid not in inside)
                lacking = sorted(inside - cited)
                if outside:
                    problems.append(f"evidence cites segments outside the decided range: {outside}")
                if lacking:
                    problems.append(f"evidence omits segments inside the decided range: {lacking}")
        if problems:
            errors += [{"ref": ref, "error": p} for p in problems]
            continue
        current = all(segments.get(sid, {}).get("sha256") == h for sid, h in ev["segments"].items())
        decisions.append({**d, "id": ref, "interval": rng, "evidence_current": current})
    if errors:
        raise OwnerGateError(errors)
    return decisions


def reconcile(gaps, decisions, content=None):
    """Match computed gaps to decisions by time overlap only (never topic or claim ID).
    `content(lo, hi)` returns the caption lines of a range so decided gaps can be read."""
    content = content or (lambda lo, hi: [])
    report = {"pending": [], "decided": [], "unmatched": [], "conflicts": [], "to_add": [],
              "covered_without_mapping": [], "changed_evidence": [], "unused_decisions": [],
              "accepted_ranges": []}
    used, stale_reported, accepted_all = set(), set(), []
    for gap in gaps:
        g = [gap]
        live, stale = [], []
        for d in decisions:
            part = intersect(g, [d["interval"]])
            if not part:
                continue
            used.add(d["id"])
            (live if d["evidence_current"] else stale).append((d, part))
        for d, part in stale:
            stale_reported.add(d["id"])
            report["changed_evidence"].append({"decision": d["id"], "range": fmt(part),
                                                "note": "transcript evidence changed since the decision; not applied"})
        by = {k: merge([r for d, p in live if d["disposition"] == k for r in p]) for k in DISPOSITIONS}
        conflict = []
        for i, (d1, p1) in enumerate(live):
            for d2, p2 in live[i + 1:]:
                if d1["disposition"] != d2["disposition"] and (both := intersect(p1, p2)):
                    conflict = merge(conflict + both)
                    report["conflicts"].append({"range": fmt(both), "decisions": [d1["id"], d2["id"]],
                                                "dispositions": [d1["disposition"], d2["disposition"]]})
        accepted = subtract(by["accepted-omitted"], conflict)
        accepted_all += accepted
        touched = merge([r for _, p in live for r in p])
        unmatched = subtract(g, touched + merge([r for _, p in stale for r in p]))
        pending = subtract(g, accepted)
        if by["to-add"]:
            report["to_add"].append({"range": fmt(by["to-add"]), "note": "blocks until coverage is verified"})
        if by["covered"]:
            report["covered_without_mapping"].append({"range": fmt(by["covered"]),
                                                      "note": "no valid coverage mapping; covered is not accepted"})
        if unmatched:
            report["unmatched"] += fmt(unmatched)
        if pending:
            report["pending"] += fmt(pending)
        for d, part in live:
            if d["disposition"] == "accepted-omitted" and (shown := intersect(part, accepted)):
                report["decided"].append({"decision": d["id"], "range": fmt(shown),
                                          "source": d["source"], "rationale": d["rationale"], "date": d["date"],
                                          "content": [line for a, b in shown for line in content(a, b)]})
    for d in decisions:
        if not d["evidence_current"] and d["id"] not in stale_reported:
            report["changed_evidence"].append({"decision": d["id"], "range": fmt([d["interval"]]),
                                                "note": "transcript evidence changed since the decision; not applied"})
    report["unused_decisions"] = sorted(d["id"] for d in decisions if d["id"] not in used and d["evidence_current"])
    report["accepted_ranges"] = fmt(merge(accepted_all))  # distinct omitted ranges, not decision-gap pairs
    report["blocking"] = bool(report["pending"] or report["changed_evidence"])  # unused current decisions are listed, not blocking (owner, 2026-11-28)
    return report


# ---------------------------------------------------------------- 5. delta planning / confirmation

def _source_hash():
    here = Path(__file__).resolve().parent
    return sha256_bytes(b"".join((here / name).read_bytes() for name in ("owner_gate.py", "fidelity.py")))


def checker_fingerprint(checker):
    if checker is None:
        return "no-checker"
    fingerprint = getattr(checker, "fingerprint", None)
    return fingerprint() if callable(fingerprint) else f"{type(checker).__module__}.{type(checker).__qualname__}"


def rules_hash(review_rules="", checker_fp=""):
    """Everything that decides a result: this module's and fidelity's code, the segmentation rule, the section
    tolerance, the allowed bases and dispositions, the contradiction checker in use, plus the caller's review
    rules (prompts, parser and aggregator code, chunking, retry limits, model)."""
    from fidelity import TOLERANCE
    return sha256_json([RULES_VERSION, SEGMENT_RULE, TOLERANCE, sorted(BASES), sorted(DISPOSITIONS),
                        _source_hash(), review_rules, checker_fp])


def reuse_blocked_reason(baseline, transcript_sha, rules):
    if baseline.get("transcript_sha256") != transcript_sha:
        return "stale transcript hash"
    if baseline.get("rules_hash") != rules:
        return "review rules changed"
    return None


def reusable_rows(baseline, rows, claims, transcript_sha, rules):
    """Baseline mapping rows of claims whose identity (hash, section, ordinal) is unchanged; nothing when
    the transcript or the review rules differ."""
    if not baseline or reuse_blocked_reason(baseline, transcript_sha, rules):
        return {}
    old = {}
    for row in baseline.get("claims", []):
        if isinstance(row, dict) and isinstance(row.get("mapping"), dict):
            old[(row.get("hash"), row.get("section"), row.get("ordinal"))] = row["mapping"]
    return {c["id"]: old[(r["hash"], r["section"], r["ordinal"])]
            for c, r in zip(claims, rows) if (r["hash"], r["section"], r["ordinal"]) in old}


def build_record(claims, mapping, segments, entries, cache, summary_sha, transcript_sha, ledger_sha, rules):
    by_claim = {row["claim_id"]: row for row in mapping}
    rows = []
    for c, ident in zip(claims, claim_rows(claims)):
        row = by_claim[c["id"]]
        rows.append({**ident, "segments": row["segments"], "covered_words": row["covered_words"],
                     "mapping": {k: v for k, v in row.items() if k != "reused"}})
    return {"version": 1, "rules_hash": rules, "summary_sha256": summary_sha, "transcript_sha256": transcript_sha,
            "ledger_sha256": ledger_sha, "claims": rows, "segments": {k: v["sha256"] for k, v in segments.items()},
            "approvals": {e["id"]: e["sha256"] for e in entries}, "contradiction": cache}


def plan_delta(baseline, current):
    """Compare a reviewed baseline record with the current one. Returns what to re-check and what may
    be reused. Reuse is refused when the transcript hash or review rules differ. Identical claims are paired
    one-to-one (same place first, then by order), so removing one of two identical claims is a removal; a claim
    whose place is unchanged but whose caption mapping changed is `remapped` and touches old and new captions."""
    plan = {"provisional": True, "reuse_blocked": None, "changed": [], "moved": [], "removed": [], "remapped": [],
            "touched_segments": [], "reused_claims": 0, "reused_segments": 0}
    plan["reuse_blocked"] = reuse_blocked_reason(baseline, current["transcript_sha256"], current["rules_hash"])
    old, new = {}, {}
    for row in baseline.get("claims", []):
        old.setdefault(row["hash"], []).append(row)
    for row in current["claims"]:
        new.setdefault(row["hash"], []).append(row)
    touched = set()
    for h, rows in new.items():
        previous, left = list(old.get(h, [])), []
        for row in rows:
            same = next((p for p in previous if (p["section"], p["ordinal"]) == (row["section"], row["ordinal"])), None)
            if same is None:
                left.append(row)
                continue
            previous.remove(same)
            if same.get("segments") != row["segments"] or same.get("covered_words") != row.get("covered_words"):
                plan["remapped"].append({"hash": h, "at": [row["section"], row["ordinal"]],
                                         "from": same.get("segments"), "to": row["segments"]})
                touched.update(same.get("segments") or [])
                touched.update(row["segments"])
            else:
                plan["reused_claims"] += 1
        for row in left:
            if previous:
                p = previous.pop(0)
                plan["moved"].append({"hash": h, "from": [[p["section"], p["ordinal"]]],
                                      "to": [row["section"], row["ordinal"]]})
                touched.update(p.get("segments") or [])
            else:
                plan["changed"].append({"hash": h, "at": [row["section"], row["ordinal"]]})
            touched.update(row["segments"])
        for p in previous:
            plan["removed"].append({"hash": h, "was": [p["section"], p["ordinal"]]})
            touched.update(p.get("segments") or [])
    for h, rows in old.items():
        if h not in new:
            for p in rows:
                plan["removed"].append({"hash": h, "was": [p["section"], p["ordinal"]]})
                touched.update(p.get("segments") or [])
    for sid in {**baseline.get("segments", {}), **current["segments"]}:
        if baseline.get("segments", {}).get(sid) != current["segments"].get(sid):
            touched.add(sid)
    plan["touched_segments"] = sorted(touched)
    plan["reused_segments"] = len(set(current["segments"]) - touched)
    if plan["reuse_blocked"]:
        plan["reused_claims"] = plan["reused_segments"] = 0
        plan["touched_segments"] = sorted(current["segments"])
    return plan


def plain_verdict(verdict):
    return verdict[len(PROVISIONAL):] if isinstance(verdict, str) and verdict.startswith(PROVISIONAL) else verdict


def _override_key(row):
    """An override is the claim, its ledger entry and the exact evidence the owner overrode."""
    return (row["claim_id"], row["ledger_ref"],
            sorted((str(e.get("quote")), str(e.get("timestamp"))) for e in row.get("evidence", [])))


def _inputs(gate):
    """The four input hashes a gate result binds to (never the model's wording)."""
    binding = gate.get("binding") or {}
    return {k: binding.get(k) for k in INPUT_KEYS}


def confirm_full(delta_gate, full_gate):
    """Compare the last provisional result with a full run (no reuse) over the same snapshot. What is compared is
    the RESULT (verdict, coverage, gaps, each claim's status, captions covered, owner-asserted claims, overrides),
    never the model's wording of its evidence. Disagreement is reported as unresolved, never overwritten. The full
    run stays bound to its own review inputs; only the four input hashes must match."""
    if full_gate.get("delta") is not None:
        raise ValueError("full confirmation must run without delta reuse")
    diffs = []
    # The delta's verdict carries a "provisional " label by design; compare the verdicts themselves.
    if plain_verdict(delta_gate.get("verdict")) != plain_verdict(full_gate.get("verdict")):
        diffs.append({"field": "verdict", "delta": delta_gate.get("verdict"), "full": full_gate.get("verdict")})
    if delta_gate.get("coverage_complete") != full_gate.get("coverage_complete"):
        diffs.append({"field": "coverage_complete", "delta": delta_gate.get("coverage_complete"),
                      "full": full_gate.get("coverage_complete")})
    asserted = lambda g: [(r["claim_id"], r["ledger_ref"]) for r in g.get("owner_asserted", [])]  # noqa: E731
    if asserted(delta_gate) != asserted(full_gate):
        diffs.append({"field": "owner_asserted", "delta": asserted(delta_gate), "full": asserted(full_gate)})
    overrides = lambda g: [_override_key(r) for r in g.get("overrides", [])]  # noqa: E731
    if overrides(delta_gate) != overrides(full_gate):
        diffs.append({"field": "overrides", "delta": overrides(delta_gate), "full": overrides(full_gate)})
    gaps = lambda g: {k: (g.get("gaps") or {}).get(k) for k in ("computed", "pending")}  # noqa: E731
    if gaps(delta_gate) != gaps(full_gate):
        diffs.append({"field": "gaps", "delta": gaps(delta_gate), "full": gaps(full_gate)})
    statuses = lambda g: {c.get("id"): c.get("status") for c in g.get("claims", [])}  # noqa: E731
    if statuses(delta_gate) != statuses(full_gate):
        diffs.append({"field": "claim_statuses", "delta": statuses(delta_gate), "full": statuses(full_gate)})
    if delta_gate.get("captions_covered") != full_gate.get("captions_covered"):
        diffs.append({"field": "captions_covered", "delta": delta_gate.get("captions_covered"),
                      "full": full_gate.get("captions_covered")})
    binding = full_gate["binding"]
    if _inputs(delta_gate) != _inputs(full_gate):
        diffs.append({"field": "binding", "delta": _inputs(delta_gate), "full": _inputs(full_gate)})
    return {"mode": "full-confirmation", "confirmed": not diffs, "unresolved": diffs, "binding": binding}


def finalize(full_gate, previous_gate):
    """Mark a full run as the final one and compare it with the last provisional result (E5). A final run stands only
    when a provisional run bound to the same four input hashes agrees with it. With no such provisional run it reads
    `unconfirmed` (not publishable); when the two disagree it reads `unresolved`; and a final run can never clear an
    `unresolved` result bound to the same inputs."""
    full_gate["final"] = True
    full_gate["confirmation"] = None
    prior = previous_gate if isinstance(previous_gate, dict) else None
    bound = prior is not None and _inputs(prior) == _inputs(full_gate)
    if bound and prior.get("provisional"):
        full_gate["confirmation"] = confirm_full(prior, full_gate)
        if not full_gate["confirmation"]["confirmed"]:
            full_gate["verdict"] = UNRESOLVED
            full_gate["unresolved"] = full_gate["confirmation"]["unresolved"]
    elif bound and prior.get("verdict") == UNRESOLVED:
        full_gate["verdict"] = UNRESOLVED
        full_gate["unresolved"] = prior.get("unresolved") or []
        full_gate["confirmation_note"] = ("an unresolved result is not cleared by another final run, and a provisional "
                                          "run is skipped while it stands; only a change to an input (summary, "
                                          "transcript, ledger or decisions) or to the review rules clears it")
    else:
        full_gate["unconfirmed_verdict"] = full_gate["verdict"]
        full_gate["verdict"] = UNCONFIRMED
        full_gate["confirmation_note"] = "no provisional run bound to the same inputs to compare with"
    return full_gate


# ---------------------------------------------------------------- 6. criterion 2 amendment

def verdict_shape(verdict):
    """'pass with 2 owner-asserted claims and 1 accepted omission' -> 'pass with N owner-asserted claims and N accepted omissions'."""
    return re.sub(r"accepted omission\b", "accepted omissions", re.sub(r"\d+", "N", str(verdict)))


def _has_coverage_evidence(name, result):
    gaps = result.get("gaps") or {}
    if name == "omissions-decided.json":
        # A bare file hash proves nothing: the decisions must have been applied to gaps that now all stand decided.
        return (bool(result.get("decisions_sha256")) and bool(gaps.get("decided"))
                and not any(gaps.get(k) for k in ("pending", "unmatched", "conflicts", "changed_evidence")))
    if name == "segment-mapping":
        return bool(result.get("mapping")) and result.get("segment_coverage_complete") is True
    if name == "model-coverage-audit":
        # The audit sees only the candidates and the summary, never the transcript: with no candidates it checked
        # nothing, so it is not evidence.
        seen = (result.get("model_coverage") or {}).get("candidates_seen")
        return result.get("model_coverage_complete") is True and isinstance(seen, int) and seen > 0
    return False


def counts_under_criterion_2(result, amendment_path):
    """A qualified result counts under 2.9 criterion 2 only with a dated owner amendment record that
    names its scope (a description and the SHA-256 of the exact summary it covers, optionally the transcript's)
    and which verdicts and coverage evidence count, and only when the result is the CONFIRMED final run of that
    scope and actually carries that verdict and that evidence. No amendment is presumed."""
    try:
        record = json.loads(Path(amendment_path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False, "no owner amendment record; criterion 2 is unchanged"
    counts = record.get("counts") if isinstance(record, dict) else None
    scope = record.get("scope") if isinstance(record, dict) else None
    if (not isinstance(record, dict) or record.get("recorded_by") != "owner"
            or not is_calendar_date(record.get("recorded_at"))
            or not isinstance(scope, dict) or not is_text(scope.get("description"))
            or not re.fullmatch(r"[0-9a-f]{64}", str(scope.get("summary_sha256", ""))) or not isinstance(counts, dict)
            or not isinstance(counts.get("verdicts"), list) or not counts["verdicts"]
            or not isinstance(counts.get("coverage_evidence"), list) or not counts["coverage_evidence"]):
        return False, ("amendment record lacks owner, calendar date, scope {description, summary_sha256}, "
                       "counted verdicts or coverage evidence")
    binding = result.get("binding") or {}
    if binding.get("summary_sha256") != scope["summary_sha256"] or (
            scope.get("transcript_sha256") not in (None, binding.get("transcript_sha256"))):
        return False, "result is outside the scope the amendment names (summary or transcript differs)"
    if verdict_shape(result.get("verdict", "")) not in {verdict_shape(v) for v in counts["verdicts"]}:
        return False, f"verdict {result.get('verdict')!r} is not named by the amendment"
    if result.get("provisional") or result.get("coverage_complete") is not True:
        return False, "result is provisional or its coverage is incomplete"
    confirmation = result.get("confirmation")
    if result.get("final") is not True or not isinstance(confirmation, dict) or confirmation.get("confirmed") is not True:
        return False, "result is not a confirmed final run (a full run compared with, and agreeing with, the last delta)"
    for name in counts["coverage_evidence"]:
        if name not in KNOWN_COVERAGE_EVIDENCE:
            return False, f"amendment names unknown coverage evidence {name!r}; known: {sorted(KNOWN_COVERAGE_EVIDENCE)}"
        if not _has_coverage_evidence(name, result):
            return False, f"result lacks the coverage evidence {name!r} that the amendment counts"
    return True, "counted under the owner's dated amendment"


# ---------------------------------------------------------------- orchestration

def engaged(video_dir):
    """True when the video has a ledger or a non-empty decisions file. An empty decisions file changes
    nothing (it is the same as none); a malformed one engages the gate so it blocks instead of vanishing."""
    video_dir = Path(video_dir)
    if (video_dir / LEDGER_NAME).is_file():
        return True
    path = video_dir / DECISIONS_NAME
    if not path.is_file():
        return False
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return True
    return not (isinstance(data, dict) and data.get("decisions") == [])


def input_hashes(video_dir, summary_bytes, transcript_bytes):
    """The SHA-256 of every input a gate result binds to; None for a file that is absent (or an empty
    decisions file, which changes nothing)."""
    video_dir = Path(video_dir)
    ledger, decisions = video_dir / LEDGER_NAME, video_dir / DECISIONS_NAME
    decided = None
    if decisions.is_file():
        try:
            empty = json.loads(decisions.read_text(encoding="utf-8")).get("decisions") == []
        except (OSError, ValueError, AttributeError):
            empty = False
        decided = None if empty else sha256_bytes(decisions.read_bytes())
    return {"summary_sha256": sha256_bytes(summary_bytes), "transcript_sha256": sha256_bytes(transcript_bytes),
            "ledger_sha256": sha256_bytes(ledger.read_bytes()) if ledger.is_file() else None,
            "decisions_sha256": decided}


def _base_verdict(ordinary, asserted_count, concerns, coverage_complete, ordinary_verdict_fn):
    """Verdict over the claims that need ordinary support. When every claim is owner-asserted there are
    none, and the verdict rests on concerns and coverage alone (never an empty-claims fail)."""
    if ordinary or not asserted_count:
        return ordinary_verdict_fn(ordinary, concerns, coverage_complete)
    if not coverage_complete or any(c["severity"] == "material" for c in concerns):
        return "fail"
    return "flag" if concerns else "pass"


def qualified_verdict(asserted, accepted_ranges):
    parts = []
    if asserted:
        parts.append(f"{asserted} owner-asserted claims")
    if accepted_ranges:
        parts.append(f"{accepted_ranges} accepted omission{'' if accepted_ranges == 1 else 's'}")
    return "pass with " + " and ".join(parts)


def _asserted_defects(asserted, ordinary):
    """Other defects the ordinary review found on an owner-asserted claim (a wrong attribution, a dropped hedge).
    Lacking transcript support is what an owner assertion is, and contradictions are handled by the check; neither
    is listed here. The verdict is not changed by these: they are caveats."""
    out = []
    for row in asserted:
        found = []
        for raw in (ordinary or {}).get(row["claim_id"], []):
            failed = [k for k in ("attributed", "qualifications_preserved") if raw.get(k) is False]
            if failed and not raw.get("contradicts"):
                found.append({"failed": failed, "finding": raw.get("finding"), "quote": raw.get("quote"),
                              "timestamp": raw.get("timestamp")})
        if found:
            out.append({"kind": "asserted-claim-defect", "ledger_ref": row["ledger_ref"], "claim_id": row["claim_id"],
                        "defects": found})
    return out


def _caveats(recon, partial, overrides, model_audit, delta, transcript="", partly=(), defects=()):
    out = [{"kind": "partial-annotation", "ledger_ref": r["ledger_ref"], "anchor": r["anchor"], "claim": r["claim"]}
           for r in partial]
    out += [{"kind": "overridden-contradiction", "ledger_ref": o["ledger_ref"], "claim_id": o["claim_id"],
             "evidence": o["evidence"]} for o in overrides]
    if not model_audit["coverage_complete"] or model_audit["omissions"]:
        out += [{"kind": "model-coverage-omission", **o} for o in model_audit["omissions"]] or [
            {"kind": "model-coverage-omission", "note": "model coverage audit did not pass"}]
    shown = lambda r: captions_in(transcript, *parse_range(r))  # noqa: E731  the captions nobody covered or decided
    # One caveat per undecided range (`gaps.unmatched` is a subset of `pending`; it stays in the gaps block only).
    for r in recon["pending"]:
        item = {"kind": "uncovered-pending", "range": r, "captions": shown(r)}
        lo, hi = parse_range(r)
        rest = [p for p in partly if lo <= parse_range(p["range"])[0] < hi]
        if rest:
            item["partly_covered"] = rest
        out.append(item)
    out += [{"kind": "conflicting-decisions", **c} for c in recon["conflicts"]]
    out += [{"kind": "to-add", **c} for c in recon["to_add"]]
    out += [{"kind": "covered-without-mapping", **c} for c in recon["covered_without_mapping"]]
    out += [{"kind": "changed-evidence", **c} for c in recon["changed_evidence"]]
    out += [{"kind": "unused-decision", "decision": d} for d in recon["unused_decisions"]]
    out += list(defects)
    out += [{"kind": "accepted-omission", "decision": d["decision"], "range": d["range"]} for d in recon["decided"]]
    if delta and delta["contradiction_checks"].get("invalidated"):
        out.append({"kind": "cached-outcome-rejected", "ledger_refs": delta["contradiction_checks"]["invalidated"]})
    return out


def evaluate(video_dir, summary_bytes, transcript, claims, aggregated, concerns, model_audit, ordinary_verdict_fn,
             checker=None, baseline=None, review_rules="", repo_root=None, ordinary_findings=None, final=False,
             transcript_bytes=None):
    """Return the gate report (see keys below). Raises OwnerGateError on any blocking input defect.
    Every run without `final` is provisional (D2); a final run reuses nothing, whatever `baseline` says (D3).
    `model_audit` is the model coverage audit ({"coverage_complete", "omissions"}); it always applies, segment
    coverage is added on top. `ordinary_findings` maps claim id -> raw ordinary-review items (to see their
    contradictions). `transcript_bytes` are the raw file bytes (hashes bind them, CRLF included)."""
    video_dir = Path(video_dir)
    if transcript_bytes is None:
        transcript_bytes = transcript.encode("utf-8")
    else:
        transcript = transcript_bytes.decode("utf-8")
    if final:
        baseline = None
    summary_sha, transcript_sha = sha256_bytes(summary_bytes), sha256_bytes(transcript_bytes)
    rules = rules_hash(review_rules, checker_fingerprint(checker))
    segments = segment_inventory(transcript)
    ledger_path, decisions_path = video_dir / LEDGER_NAME, video_dir / DECISIONS_NAME
    entries, ledger_sha = [], None
    if ledger_path.is_file():
        ledger_sha = sha256_bytes(ledger_path.read_bytes())
        entries, errors = validate_ledger(load_json(ledger_path, "ledger"), summary_bytes, transcript_bytes, claims)
        if errors:
            raise OwnerGateError(errors)
    decisions, decisions_sha = [], None
    if decisions_path.is_file():
        data = load_json(decisions_path, "decisions")
        if data.get("decisions") != []:  # an empty decisions file changes nothing
            decisions_sha = sha256_bytes(decisions_path.read_bytes())
            decisions = validate_decisions(data, segments)
    if baseline is not None and (not isinstance(baseline, dict) or baseline.get("version") != 1):
        baseline = None
    asserted, contradictions, overrides, run, cache = check_asserted(
        entries, transcript, checker, rules, baseline, ordinary_findings) if entries else (
        [], [], [], {"checked": [], "reused": [], "invalidated": []}, {})
    asserted_ids = {r["claim_id"] for r in asserted}
    failed_ids = {r["claim_id"] for r in contradictions}
    ident = claim_rows(claims)
    reusable = reusable_rows(baseline, ident, claims, transcript_sha, rules)
    mapping = claim_mapping(claims, aggregated, transcript, segments, asserted_ids, reusable)
    gaps = computed_gaps(segments, mapping)
    partly = partly_covered(segments, mapping, transcript)
    recon = reconcile(gaps, decisions, lambda lo, hi: captions_in(transcript, lo, hi))
    recon["content"] = {r: captions_in(transcript, *parse_range(r)) for r in fmt(gaps)}
    # Claims: owner-asserted are labelled, never transcript-supported pass; contradictions fail with evidence.
    gate_claims = []
    for c in aggregated:
        if c["id"] in asserted_ids:
            r = next(r for r in asserted if r["claim_id"] == c["id"])
            c = {**c, "status": "owner_asserted", "ledger_ref": r["ledger_ref"], "anchor": r["anchor"],
                 "rationale": r["rationale"], "partial": r["partial"]}
            if "overridden_contradictions" in r:
                c["overridden_contradictions"] = r["overridden_contradictions"]
        elif c["id"] in failed_ids:
            hit = next(r for r in contradictions if r["claim_id"] == c["id"])
            c = {**c, "status": "fail", "ledger_ref": hit["ledger_ref"],
                 "issues": [{"finding": "contradicted by the transcript", **e} for e in hit["evidence"]]
                 + [{"finding": hit["note"]}]}
        gate_claims.append(c)
    seen = model_audit.get("candidates_seen")
    model_audit = {"coverage_complete": bool(model_audit["coverage_complete"]),
                   "omissions": list(model_audit.get("omissions", [])),
                   "candidates_seen": seen if isinstance(seen, int) and not isinstance(seen, bool) else 0}
    segment_complete = not recon["blocking"]
    coverage_complete = model_audit["coverage_complete"] and segment_complete  # both must agree
    ordinary = [c for c in gate_claims if c["status"] != "owner_asserted"]
    base = _base_verdict(ordinary, len(asserted), concerns, coverage_complete, ordinary_verdict_fn)
    accepted = len(recon["accepted_ranges"])
    verdict = qualified_verdict(len(asserted), accepted) if base == "pass" and (asserted or accepted) else base
    record = build_record(claims, mapping, segments, entries, cache, summary_sha, transcript_sha, ledger_sha, rules)
    delta = None
    if baseline is not None:
        delta = plan_delta(baseline, record)
        delta["contradiction_checks"] = run
        reused_ids = [row["claim_id"] for row in mapping if row.get("reused")]
        if delta["reuse_blocked"]:
            delta["contradiction_checks"] = {"checked": run["checked"] + run["reused"], "reused": [],
                                             "invalidated": run["invalidated"]}
        else:
            delta["reused_claims"] = len(reused_ids)  # what was actually reused, not what was merely eligible
        delta["mapping"] = {"reused": reused_ids,
                            "recomputed": [row["claim_id"] for row in mapping if not row.get("reused")]}
        delta["mapping"]["disagreed"] = [row["claim_id"] for row in mapping if row.get("baseline_rejected")]
    if not final:
        verdict = PROVISIONAL + verdict  # only the final full run gives a verdict the queue could publish
    partial = [r for r in asserted + contradictions if r["partial"]]  # also when the claim is blocked
    return {
        "ledger_sha256": ledger_sha, "git_commit": git_commit(repo_root or video_dir),
        "decisions_sha256": decisions_sha,
        "transcript_searched": {"sha256": transcript_sha, "scope": "whole-transcript"} if entries else None,
        "verdict": verdict, "coverage_complete": coverage_complete,
        "model_coverage_complete": model_audit["coverage_complete"], "segment_coverage_complete": segment_complete,
        "model_coverage": model_audit, "claims": gate_claims,
        "owner_asserted": asserted, "overrides": overrides, "contradictions": contradictions,
        "segments": list(segments.values()), "mapping": mapping,
        "gaps": {"computed": fmt(gaps), "partly_covered": partly, **recon},
        "captions_covered": covered_captions(segments, mapping),
        "caveats": _caveats(recon, partial, overrides, model_audit, delta, transcript, partly,
                            _asserted_defects(asserted, ordinary_findings)),
        "limit_note": None if final else PROVISIONAL_LIMIT_NOTE,
        "delta": delta, "provisional": not final, "final": final, "record": record,
        "checker": checker_fingerprint(checker),
        "binding": {"summary_sha256": summary_sha, "transcript_sha256": transcript_sha,
                    "ledger_sha256": ledger_sha, "decisions_sha256": decisions_sha,
                    "review_inputs_sha256": sha256_json([[c["id"], c["status"], c.get("evidence")] for c in aggregated]
                                                        + [rules, model_audit])},
    }


def apply(video_dir, summary_bytes, transcript, claims, aggregated, concerns, model_audit, ordinary_verdict_fn,
          checker=None, previous_gate=None, review_rules="", repo_root=None, ordinary_findings=None, final=False,
          transcript_bytes=None):
    """Single entry point for review_summaries.py. Returns None when the video has no ledger and no
    decisions (the existing path stays untouched). `previous_gate` is the owner_gate block of the stored review:
    its record is the baseline of a provisional run (D3: trusted as committed; git history records edits); a final
    run reuses nothing and is compared with it, disagreement reading `unresolved`."""
    if not engaged(video_dir):
        return None
    baseline = None if final or not isinstance(previous_gate, dict) else previous_gate.get("record")
    gate = evaluate(video_dir, summary_bytes, transcript, claims, aggregated, concerns, model_audit,
                    ordinary_verdict_fn, checker, baseline, review_rules, repo_root, ordinary_findings, final,
                    transcript_bytes)
    return finalize(gate, previous_gate) if final else gate


def previous_gate(video_dir):
    """The owner_gate block of the stored review.md, or None."""
    try:
        gate = json.loads((Path(video_dir) / "review.md").read_text(encoding="utf-8")).get("owner_gate")
    except (OSError, ValueError, AttributeError):
        return None
    return gate if isinstance(gate, dict) else None


def current_review(video_dir, review_rules, checker, final=False):
    """Return the stored review when it is an owner-gate review bound to the current summary, transcript, ledger,
    decisions and review rules, else None. Checked BEFORE any plain-pass shortcut whenever a ledger or decisions
    file exists, so a new, changed or malformed sidecar is never skipped. queue_state does not count a qualified
    verdict as a completed review, so the batch runner uses this to skip up-to-date work. A final run is current
    only when a final run already produced it."""
    video_dir = Path(video_dir)
    try:
        data = json.loads((video_dir / "review.md").read_text(encoding="utf-8"))
        gate = data.get("owner_gate")
        summary, transcript = (video_dir / "summary.md").read_bytes(), (video_dir / "transcript.md").read_bytes()
        if not isinstance(gate, dict) or data.get("verdict") != gate.get("verdict"):
            return None
        if data.get("summary_sha256") != sha256_bytes(summary) or not engaged(video_dir):
            return None
        binding = gate.get("binding") or {}
        if any(binding.get(k) != v for k, v in input_hashes(video_dir, summary, transcript).items()):
            return None
        if (gate.get("record") or {}).get("rules_hash") != rules_hash(review_rules, checker_fingerprint(checker)):
            return None
        if final and (gate.get("provisional") or gate.get("final") is not True):
            return None
        if not final and gate.get("verdict") == UNCONFIRMED:
            return None  # an unconfirmed final run waits for a provisional run to compare with
        return data
    except (OSError, ValueError, AttributeError, TypeError):
        return None
