"""Owner-asserted annotations and decided omissions for the summary gate (stdlib only).

review_summaries.py only calls apply(); everything else lives here. Behaviour follows story 3.1:
  1. annotation ledger bound to exact summary text and to the summary/transcript SHA-256
  2. owner_asserted claims (no contradiction in the WHOLE transcript) and the qualified verdict
  3. fixed timestamped segments with claim-to-segment mapping and reproducible computed gaps
  4. omissions-decided.json reconciled to gaps by time overlap
  5. delta planning with reuse rules, provisional marking, and full confirmation
  6. criterion-2 amendment check

All ranges are half-open: start inclusive, end exclusive, in whole seconds.
"""

import hashlib
import json
import re
import subprocess
import unicodedata
from datetime import datetime
from pathlib import Path

from fidelity import (RANGE, TIMESTAMP_LINE, evidence_timestamp_matches, in_section_window,
                      squash, stamp, to_seconds)

LEDGER_NAME = "annotations.json"
DECISIONS_NAME = "omissions-decided.json"
AMENDMENT_NAME = "criterion2-amendment.json"
SEGMENT_SECONDS = 60
RULES_VERSION = "owner-gate-1"
BASES = {"audio-confirmed", "approved-paraphrase"}
DISPOSITIONS = {"covered", "accepted-omitted", "to-add"}
QUALIFIED = "pass with {n} owner-asserted claims"
OMISSIONS_QUALIFIED = "pass with {n} accepted omissions"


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
    return unicodedata.normalize("NFC", text)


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
    return parse_range(timestamp)


# ---------------------------------------------------------------- transcript segments

def segment_inventory(transcript):
    """Fixed windows of SEGMENT_SECONDS aligned to 0, over captions; independent of review chunks.
    Returns {id: {"id","start","end","sha256"}} for windows that hold at least one caption."""
    windows = {}
    for line in transcript.splitlines():
        parsed = TIMESTAMP_LINE.match(line.strip())
        if not parsed:
            continue
        at = int(parsed.group(1)) * 3600 + int(parsed.group(2)) * 60 + int(parsed.group(3))
        windows.setdefault(at // SEGMENT_SECONDS * SEGMENT_SECONDS, []).append(f"{at} {squash(norm(parsed.group(4)))}")
    out = {}
    for start in sorted(windows):
        seg_id = f"seg-{start:06d}"
        out[seg_id] = {"id": seg_id, "start": start, "end": start + SEGMENT_SECONDS,
                       "sha256": sha256_bytes("\n".join(windows[start]).encode("utf-8"))}
    return out


def claim_hash(claim):
    return sha256_bytes(norm(claim["claim"]).encode("utf-8"))


def claim_mapping(claims, aggregated, transcript, segments, asserted_ids=()):
    """Auditable claim-to-segment mapping from summary section timestamps and verified quote ranges.
    Only verbatim, in-window evidence counts; a section timestamp alone and an owner annotation never do."""
    by_id = {c["id"]: c for c in aggregated}
    rows = []
    for claim in claims:
        row = {"claim_id": claim["id"], "claim_hash": claim_hash(claim), "section": claim["section"],
               "section_start": claim.get("section_start"), "evidence": [], "segments": []}
        if claim["id"] in asserted_ids:
            row["note"] = "owner-asserted: annotation is not transcript evidence"
        else:
            for ev in (by_id.get(claim["id"]) or {}).get("evidence", []):
                interval = _evidence_interval(ev.get("timestamp"))
                counted = bool(interval and evidence_timestamp_matches(ev.get("quote"), ev.get("timestamp"), transcript)
                               and in_section_window(claim, ev.get("timestamp")))
                hit = [s["id"] for s in segments.values()
                       if interval and counted and s["start"] < interval[1] and interval[0] < s["end"]]
                row["evidence"].append({"timestamp": ev.get("timestamp"), "counted": counted, "segments": hit})
                row["segments"] += hit
        row["segments"] = sorted(set(row["segments"]))
        rows.append(row)
    return rows


def computed_gaps(segments, mapping):
    """Uncovered ranges derived only from the segment inventory and the mapping (deterministic)."""
    covered = {sid for row in mapping for sid in row["segments"]}
    return merge([(s["start"], s["end"]) for s in segments.values() if s["id"] not in covered])


# ---------------------------------------------------------------- 1. annotation ledger

def _occurrences(text, needle):
    out, pos = [], text.find(needle)
    while pos != -1:
        out.append(pos)
        pos = text.find(needle, pos + 1)
    return out


def _parse_time(value):
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")) if isinstance(value, str) and "T" in value else None
    except ValueError:
        return None


def _claim_spans(claims, text):
    spans, cursor = [], 0
    for claim in claims:
        needle = norm(claim["claim"]).replace("**", "")
        pos = text.find(needle, cursor)
        if pos == -1:
            spans.append(None)
            continue
        spans.append((pos, pos + len(needle)))
        cursor = pos + len(needle)
    return spans


def load_json(path, ref):
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise OwnerGateError([{"ref": ref, "error": f"cannot read {Path(path).name}: {exc}"}]) from exc
    if not isinstance(data, dict):
        raise OwnerGateError([{"ref": ref, "error": f"{Path(path).name} must be a JSON object"}])
    return data


def validate_ledger(ledger, summary_bytes, transcript_bytes, claims):
    """Return (entries, errors). Entries are never dropped or rebound: every defect is an error
    naming the entry or the ledger. entries holds the valid ones with their bound claim."""
    errors, entries = [], []
    if ledger.get("summary_sha256") != sha256_bytes(summary_bytes):
        errors.append({"ref": "ledger", "error": "summary SHA-256 changed since the ledger was bound"})
    if ledger.get("transcript_sha256") != sha256_bytes(transcript_bytes):
        errors.append({"ref": "ledger", "error": "transcript SHA-256 changed since the ledger was bound"})
    raw = ledger.get("entries")
    if not isinstance(raw, list):
        return [], errors + [{"ref": "ledger", "error": "entries must be a list"}]
    text = norm(summary_bytes.decode("utf-8")).replace("**", "")
    spans = _claim_spans(claims, text)
    transcript = transcript_bytes.decode("utf-8")
    seen, bound = set(), {}
    for index, entry in enumerate(raw):
        ref = entry.get("id") if isinstance(entry, dict) and entry.get("id") else f"entries[{index}]"
        problems = []
        if not isinstance(entry, dict):
            errors.append({"ref": ref, "error": "entry must be an object"})
            continue
        if ref in seen:
            problems.append("duplicate entry id")
        seen.add(ref)
        anchor = entry.get("anchor")
        approval, rationale = entry.get("approval"), entry.get("rationale")
        if not isinstance(anchor, str) or not anchor.strip():
            problems.append("missing anchor text")
        if not isinstance(rationale, dict) or rationale.get("basis") not in BASES or not str(rationale.get("text", "")).strip():
            problems.append(f"rationale needs text and basis {sorted(BASES)}")
        if (not isinstance(approval, dict) or approval.get("approved_by") != "owner"
                or _parse_time(approval.get("approved_at")) is None):
            problems.append("missing dated and timestamped owner approval (historical IDs, class overrides "
                            "and reviewer confirmations are provenance, not approval)")
        window = parse_range(entry.get("transcript_ref"))
        if window is None:
            problems.append("missing transcript timestamp or range")
        elif not any(window[0] <= int(m.group(1)) * 3600 + int(m.group(2)) * 60 + int(m.group(3)) < window[1]
                     for m in map(TIMESTAMP_LINE.match, map(str.strip, transcript.splitlines())) if m):
            problems.append("transcript_ref holds no transcript caption")
        position = None
        if isinstance(anchor, str) and anchor.strip():
            needle = norm(anchor).replace("**", "")
            found = _occurrences(text, needle)
            location = entry.get("occurrence")
            if not found:
                problems.append("anchor does not match the summary text")
            elif len(found) > 1 and location is None:
                problems.append(f"ambiguous anchor: {len(found)} occurrences and no location")
            elif location is None and len(found) == 1:
                position = found[0]
            elif not isinstance(location, int) or isinstance(location, bool) or not 1 <= location <= len(found):
                problems.append(f"occurrence {location!r} does not exist ({len(found)} found)")
            else:
                position = found[location - 1]
            if position is not None:
                owners = [i for i, span in enumerate(spans) if span and span[0] <= position and position + len(needle) <= span[1]]
                if len(owners) != 1:
                    problems.append("anchor does not sit inside exactly one claim")
                    position = None
                elif owners[0] in bound:
                    problems.append(f"anchor binds the same claim as {bound[owners[0]]}")
                    position = None
                else:
                    bound[owners[0]] = ref
                    entry_claim = claims[owners[0]]
        if problems:
            errors += [{"ref": ref, "error": p} for p in problems]
        elif position is not None:
            entries.append({"id": ref, "entry": entry, "claim": entry_claim, "sha256": sha256_json(entry)})
    return entries, errors


# ---------------------------------------------------------------- 2. contradiction interface

class ContradictionChecker:
    """Interface. check(claim_text, transcript_text, entry) -> dict with
    contradicts (bool), evidence ([{quote, timestamp}]), scope == "whole-transcript",
    transcript_sha256 (of the full transcript searched). Implementations must be given the whole transcript."""

    def check(self, claim_text, transcript_text, entry):  # pragma: no cover - interface
        raise NotImplementedError


class ModelContradictionChecker(ContradictionChecker):
    """Production adapter: ask(prompt) -> raw model text. The prompt carries the entire transcript."""

    def __init__(self, ask):
        self.ask = ask

    def check(self, claim_text, transcript_text, entry):
        prompt = ("The owner has approved this summary claim without transcript support. Decide ONLY whether the "
                  "transcript below contradicts it. Not being mentioned is not a contradiction.\n"
                  f"Claim: {claim_text}\n\nTranscript (complete):\n{transcript_text}\n\n"
                  'Answer JSON only: {"contradicts": bool, "evidence": [{"quote": "<verbatim>", "timestamp": "HH:MM:SS"}]}')
        raw = self.ask(prompt)
        try:
            data = json.loads(raw[raw.index("{"):raw.rindex("}") + 1])
        except ValueError as exc:
            raise OwnerGateError([{"ref": entry.get("id", "entry"), "error": "contradiction check returned no JSON"}]) from exc
        data["scope"] = "whole-transcript"
        data["transcript_sha256"] = sha256_bytes(transcript_text.encode("utf-8"))
        return data


def check_asserted(entries, transcript, checker, rules_hash, baseline=None):
    """Run (or verifiably reuse) the contradiction check for each valid entry."""
    transcript_sha = sha256_bytes(transcript.encode("utf-8"))
    old = (baseline or {}).get("contradiction", {})
    asserted, contradictions, cache, reused, checked, errors = [], [], {}, [], [], []
    for item in entries:
        claim, ref = item["claim"], item["id"]
        key = sha256_json([claim_hash(claim), claim["section"], item["sha256"], transcript_sha, rules_hash])
        if key in old:
            outcome, was_reused = old[key], True
        else:
            if checker is None:
                errors.append({"ref": ref, "error": "no contradiction checker supplied; the claim cannot qualify"})
                continue
            data = checker.check(claim["claim"], transcript, item["entry"])
            ok = (isinstance(data, dict) and data.get("scope") == "whole-transcript"
                  and data.get("transcript_sha256") == transcript_sha and isinstance(data.get("contradicts"), bool))
            if not ok:
                errors.append({"ref": ref, "error": "check did not search the whole transcript; cannot qualify"})
                continue
            cited = [e for e in data.get("evidence") or []
                     if isinstance(e, dict) and evidence_timestamp_matches(e.get("quote"), e.get("timestamp"), transcript)]
            if data["contradicts"] and not cited:
                errors.append({"ref": ref, "error": "contradiction reported without verbatim transcript evidence"})
                continue
            outcome = {"contradicts": data["contradicts"], "evidence": cited}
            was_reused = False
        cache[key] = outcome
        (reused if was_reused else checked).append(ref)
        row = {"claim_id": claim["id"], "claim": claim["claim"], "ledger_ref": ref,
               "basis": item["entry"]["rationale"]["basis"]}
        if outcome["contradicts"]:
            contradictions.append({**row, "evidence": outcome["evidence"]})
        else:
            asserted.append(row)
    if errors:
        raise OwnerGateError(errors)
    return asserted, contradictions, {"checked": checked, "reused": reused}, cache


# ---------------------------------------------------------------- 4. omission decisions

def validate_decisions(data, segments):
    errors, decisions, seen = [], [], set()
    raw = data.get("decisions")
    if not isinstance(raw, list):
        raise OwnerGateError([{"ref": "decisions", "error": "decisions must be a list"}])
    for index, d in enumerate(raw):
        ref = d.get("id") if isinstance(d, dict) and d.get("id") else f"decisions[{index}]"
        problems = []
        if not isinstance(d, dict):
            errors.append({"ref": ref, "error": "decision must be an object"})
            continue
        if ref in seen:
            problems.append("duplicate decision id")
        seen.add(ref)
        rng = parse_range(d.get("range"))
        if rng is None or "-" not in str(d.get("range")):
            problems.append("range must be HH:MM:SS-HH:MM:SS")
        if d.get("disposition") not in DISPOSITIONS:
            problems.append(f"disposition must be one of {sorted(DISPOSITIONS)}")
        for key in ("source", "rationale"):
            if not str(d.get(key, "")).strip():
                problems.append(f"missing {key}")
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(d.get("date", ""))):
            problems.append("missing date (YYYY-MM-DD)")
        ev = d.get("evidence")
        if not isinstance(ev, dict) or not isinstance(ev.get("segments"), dict) or not ev["segments"]:
            problems.append("missing transcript evidence (evidence.segments: {segment id: sha256})")
        if problems:
            errors += [{"ref": ref, "error": p} for p in problems]
            continue
        current = all(segments.get(sid, {}).get("sha256") == h for sid, h in ev["segments"].items())
        decisions.append({**d, "id": ref, "interval": rng, "evidence_current": current})
    if errors:
        raise OwnerGateError(errors)
    return decisions


def reconcile(gaps, decisions):
    """Match computed gaps to decisions by time overlap only (never topic or claim ID)."""
    report = {"pending": [], "decided": [], "unmatched": [], "conflicts": [], "to_add": [],
              "covered_without_mapping": [], "changed_evidence": [], "unused_decisions": []}
    used = set()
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
            if d["disposition"] == "accepted-omitted" and intersect(part, accepted):
                report["decided"].append({"decision": d["id"], "range": fmt(intersect(part, accepted)),
                                          "source": d["source"], "rationale": d["rationale"], "date": d["date"]})
    report["unused_decisions"] = sorted(d["id"] for d in decisions if d["id"] not in used)
    report["blocking"] = bool(report["pending"])
    return report


# ---------------------------------------------------------------- 5. delta planning / confirmation

def rules_hash(review_rules=""):
    return sha256_json([RULES_VERSION, SEGMENT_SECONDS, review_rules])


def build_record(claims, mapping, segments, entries, cache, summary_sha, transcript_sha, ledger_sha, rules):
    seg_by_claim = {row["claim_id"]: row["segments"] for row in mapping}
    ordinal = {}
    rows = []
    for c in claims:
        ordinal[c["section"]] = ordinal.get(c["section"], 0) + 1
        rows.append({"hash": claim_hash(c), "section": c["section"], "ordinal": ordinal[c["section"]],
                     "segments": seg_by_claim.get(c["id"], [])})
    return {"version": 1, "rules_hash": rules, "summary_sha256": summary_sha, "transcript_sha256": transcript_sha,
            "ledger_sha256": ledger_sha, "claims": rows, "segments": {k: v["sha256"] for k, v in segments.items()},
            "approvals": {e["id"]: e["sha256"] for e in entries}, "contradiction": cache}


def plan_delta(baseline, current):
    """Compare a reviewed baseline record with the current one. Returns what to re-check and what may
    be reused. Reuse is refused when the transcript hash or review rules differ."""
    plan = {"provisional": True, "reuse_blocked": None, "changed": [], "moved": [], "removed": [],
            "touched_segments": [], "reused_claims": 0, "reused_segments": 0}
    if baseline.get("transcript_sha256") != current["transcript_sha256"]:
        plan["reuse_blocked"] = "stale transcript hash"
    elif baseline.get("rules_hash") != current["rules_hash"]:
        plan["reuse_blocked"] = "review rules changed"
    old = {}
    for row in baseline.get("claims", []):
        old.setdefault(row["hash"], []).append(row)
    touched = set()
    for row in current["claims"]:
        previous = old.get(row["hash"])
        if not previous:
            plan["changed"].append({"hash": row["hash"], "at": [row["section"], row["ordinal"]]})
            touched.update(row["segments"])
        elif (row["section"], row["ordinal"]) not in {(p["section"], p["ordinal"]) for p in previous}:
            plan["moved"].append({"hash": row["hash"], "from": [[p["section"], p["ordinal"]] for p in previous],
                                  "to": [row["section"], row["ordinal"]]})
            touched.update(row["segments"])
            for p in previous:
                touched.update(p["segments"])
        else:
            plan["reused_claims"] += 1
    now = {row["hash"] for row in current["claims"]}
    for h, rows in old.items():
        if h not in now:
            for p in rows:
                plan["removed"].append({"hash": h, "was": [p["section"], p["ordinal"]]})
                touched.update(p["segments"])
    for sid, h in {**baseline.get("segments", {}), **current["segments"]}.items():
        if baseline.get("segments", {}).get(sid) != current["segments"].get(sid):
            touched.add(sid)
    plan["touched_segments"] = sorted(touched)
    plan["reused_segments"] = len(set(current["segments"]) - touched)
    if plan["reuse_blocked"]:
        plan["reused_claims"] = plan["reused_segments"] = 0
        plan["touched_segments"] = sorted(current["segments"])
    return plan


def confirm_full(delta_gate, full_gate):
    """Compare a provisional delta result with a full run (no reuse) over the same snapshot.
    Disagreement is reported as unresolved, never overwritten."""
    if full_gate.get("delta") is not None:
        raise ValueError("full confirmation must run without delta reuse")
    diffs = []
    for key in ("verdict", "coverage_complete"):
        if delta_gate.get(key) != full_gate.get(key):
            diffs.append({"field": key, "delta": delta_gate.get(key), "full": full_gate.get(key)})
    a = [(r["claim_id"], r["ledger_ref"]) for r in delta_gate.get("owner_asserted", [])]
    b = [(r["claim_id"], r["ledger_ref"]) for r in full_gate.get("owner_asserted", [])]
    if a != b:
        diffs.append({"field": "owner_asserted", "delta": a, "full": b})
    if delta_gate.get("gaps", {}).get("computed") != full_gate.get("gaps", {}).get("computed"):
        diffs.append({"field": "gaps", "delta": delta_gate["gaps"]["computed"], "full": full_gate["gaps"]["computed"]})
    binding = full_gate["binding"]
    same = all(delta_gate.get("binding", {}).get(k) == binding[k] for k in binding)
    if not same:
        diffs.append({"field": "binding", "delta": delta_gate.get("binding"), "full": binding})
    return {"mode": "full-confirmation", "confirmed": not diffs, "unresolved": diffs, "binding": binding}


# ---------------------------------------------------------------- 6. criterion 2 amendment

def counts_under_criterion_2(result, amendment_path):
    """A qualified result counts under 2.9 criterion 2 only with a dated owner amendment record that
    names its scope and which verdicts and coverage evidence count. No amendment is presumed."""
    try:
        record = json.loads(Path(amendment_path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False, "no owner amendment record; criterion 2 is unchanged"
    counts = record.get("counts") if isinstance(record, dict) else None
    if (not isinstance(record, dict) or record.get("recorded_by") != "owner"
            or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(record.get("recorded_at", "")))
            or not str(record.get("scope", "")).strip() or not isinstance(counts, dict)
            or not counts.get("verdicts") or not counts.get("coverage_evidence")):
        return False, "amendment record lacks owner, date, scope, counted verdicts or coverage evidence"
    verdict = re.sub(r"\d+", "N", str(result.get("verdict", "")))
    if verdict not in counts["verdicts"]:
        return False, f"verdict {result.get('verdict')!r} is not named by the amendment"
    return True, "counted under the owner's dated amendment"


# ---------------------------------------------------------------- orchestration

def engaged(video_dir):
    video_dir = Path(video_dir)
    return (video_dir / LEDGER_NAME).is_file() or (video_dir / DECISIONS_NAME).is_file()


def evaluate(video_dir, summary_bytes, transcript, claims, aggregated, concerns, ordinary_verdict_fn,
             checker=None, baseline=None, review_rules="", repo_root=None):
    """Return the gate report (see keys below). Raises OwnerGateError on any blocking input defect.
    baseline=None means a full run with no reuse."""
    video_dir = Path(video_dir)
    transcript_bytes = transcript.encode("utf-8")
    summary_sha, transcript_sha = sha256_bytes(summary_bytes), sha256_bytes(transcript_bytes)
    rules = rules_hash(review_rules)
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
        decisions_sha = sha256_bytes(decisions_path.read_bytes())
        decisions = validate_decisions(load_json(decisions_path, "decisions"), segments)
    if baseline is not None and baseline.get("version") != 1:
        baseline = None
    asserted, contradictions, run, cache = check_asserted(
        entries, transcript, checker, rules, baseline) if entries else ([], [], {"checked": [], "reused": []}, {})
    asserted_ids = {r["claim_id"] for r in asserted}
    failed_ids = {r["claim_id"] for r in contradictions}
    mapping = claim_mapping(claims, aggregated, transcript, segments, asserted_ids)
    gaps = computed_gaps(segments, mapping)
    recon = reconcile(gaps, decisions)
    # Claims: owner-asserted are labelled, never transcript-supported pass; contradictions fail with evidence.
    gate_claims = []
    for c in aggregated:
        if c["id"] in asserted_ids:
            ref = next(r["ledger_ref"] for r in asserted if r["claim_id"] == c["id"])
            c = {**c, "status": "owner_asserted", "ledger_ref": ref}
        elif c["id"] in failed_ids:
            hit = next(r for r in contradictions if r["claim_id"] == c["id"])
            c = {**c, "status": "fail", "ledger_ref": hit["ledger_ref"],
                 "issues": [{"finding": "contradicted by the transcript", **e} for e in hit["evidence"]]}
        gate_claims.append(c)
    coverage_complete = not recon["blocking"]
    ordinary = [c for c in gate_claims if c["status"] != "owner_asserted"]
    base = ordinary_verdict_fn(ordinary, concerns, coverage_complete)
    accepted = len(recon["decided"])
    verdict = base
    if base == "pass" and asserted:
        verdict = QUALIFIED.format(n=len(asserted))
    elif base == "pass" and accepted:
        verdict = OMISSIONS_QUALIFIED.format(n=accepted)
    record = build_record(claims, mapping, segments, entries, cache, summary_sha, transcript_sha, ledger_sha, rules)
    delta = None
    if baseline is not None:
        delta = plan_delta(baseline, record)
        delta["contradiction_checks"] = run
        if delta["reuse_blocked"]:
            delta["contradiction_checks"] = {"checked": run["checked"] + run["reused"], "reused": []}
        verdict = f"provisional {verdict}"  # a delta result is never a plain verdict the queue could publish
    return {
        "ledger_sha256": ledger_sha, "git_commit": git_commit(repo_root or video_dir),
        "decisions_sha256": decisions_sha,
        "transcript_searched": {"sha256": transcript_sha, "scope": "whole-transcript"} if entries else None,
        "verdict": verdict, "coverage_complete": coverage_complete, "claims": gate_claims,
        "owner_asserted": asserted, "contradictions": contradictions,
        "segments": list(segments.values()), "mapping": mapping,
        "gaps": {"computed": fmt(gaps), **recon},
        "delta": delta, "provisional": bool(delta), "record": record,
        "binding": {"summary_sha256": summary_sha, "transcript_sha256": transcript_sha,
                    "ledger_sha256": ledger_sha, "decisions_sha256": decisions_sha,
                    "review_inputs_sha256": sha256_json([[c["id"], c["status"], c.get("evidence")] for c in aggregated]
                                                        + [rules])},
    }


def apply(video_dir, summary_bytes, transcript, claims, aggregated, concerns, ordinary_verdict_fn,
          checker=None, baseline=None, review_rules="", repo_root=None):
    """Single entry point for review_summaries.py. Returns None when the video has no ledger and no
    decisions (the existing path stays untouched)."""
    if not engaged(video_dir):
        return None
    return evaluate(video_dir, summary_bytes, transcript, claims, aggregated, concerns, ordinary_verdict_fn,
                    checker, baseline, review_rules, repo_root)
