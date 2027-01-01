#!/usr/bin/env python3
"""Draft omission decisions for the owner from a stored gate review (stdlib only).

Usage: draft_omissions.py <video-dir>
       draft_omissions.py --model-omissions <video-dir> [--earlier <review.md> ...]
       draft_omissions.py --reviewed <video-dir>
       draft_omissions.py --sample <video-dir>

Reads the owner_gate block of <video-dir>/review.md and writes a DRAFT <video-dir>/omissions-decided.json with one
entry per uncovered (pending) range: its caption IDs, their content hashes and their text. The entry's source,
disposition, rationale and date are left EMPTY, so the gate keeps blocking on every drafted entry until the owner
fills it in. The helper never decides, infers or overwrites a decision: when omissions-decided.json already exists
it exits non-zero and writes nothing.

With --model-omissions it writes no file at all. It prints a JSON list of blank `kind: model-omission` entries, one per
range of a model-coverage omission the stored review reports (in either run of a pair) and that no entry in
omissions-decided.json contains yet, for the owner to paste into the `decisions` list and fill in. For a final result it
also reads the provisional result kept beside it (review-provisional.md), and prints no list when that file is missing or
altered. --earlier names the stored review.md of one or more earlier candidates: their omissions are listed on stderr for
information only and never become an entry.

With --reviewed it writes no file either. It prints a JSON list of blank entries over every caption of transcript.md
that no caption-gap entry in omissions-decided.json covers yet, whether or not a run quotes it, for the owner to read
against summary.md and record as `reviewed`. It needs no review.md.

With --sample it writes no file either. For a video over 2 hours it prints the coverage sample of story 3.18 as a blank
`sample-review.json`: the 60 computed 60-second windows of the current summary.md and transcript.md, each with its
captions, and the owner's name, date and every window's result left EMPTY for the owner to fill in. It needs no
review.md. For a video of 2 hours or less it prints nothing and exits 1: no sample review is needed.

Every drafted entry carries `summary_sha256`, the SHA-256 of the current summary.md: a `reviewed` entry applies only to
that summary, and a `to-add` is bound to it.
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import owner_gate  # noqa: E402


def group_ranges(pending, segments, limit=None):
    """Group adjacent pending ranges into ranges of at most `limit` seconds (owner_gate.MAX_DECIDED_SECONDS). A group
    spans from its first start to its last end; a single range over the limit is cut at caption boundaries.
    Returns [(start, end)] half-open, in order."""
    limit = owner_gate.MAX_DECIDED_SECONDS if limit is None else limit
    pieces = []
    for text in pending:
        interval = owner_gate.parse_range(text)
        if interval is None:
            raise ValueError(f"cannot read the pending range {text!r}")
        inside = sorted((s["start"], s["end"]) for s in segments.values()
                        if s["start"] < interval[1] and interval[0] < s["end"])
        if interval[1] - interval[0] <= limit or not inside:
            pieces.append(interval)
            continue
        lo = hi = None
        for a, b in inside:
            if lo is not None and b - lo > limit:
                pieces.append((lo, hi))
                lo = None
            lo = a if lo is None else lo
            hi = b
        pieces.append((lo, hi))
    groups = []
    for a, b in sorted(pieces):
        if groups and b - groups[-1][0] <= limit:
            groups[-1] = (groups[-1][0], max(groups[-1][1], b))
        else:
            groups.append((a, b))
    return groups


def candidates(video_dir, interval, review):
    """`summarised-by` candidates: claims whose section holds the range and that did not fail in the stored review.
    Only a suggestion; the disposition stays empty and the owner decides."""
    try:
        claims = owner_gate.fidelity_claims((Path(video_dir) / "summary.md").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    status = {c.get("id"): c.get("status") for c in review.get("claims", []) if isinstance(c, dict)}
    out = []
    for c in claims:
        start, end = c.get("section_start"), c.get("section_end")
        if (start is not None and start <= interval[0] and (end is None or interval[1] <= end)
                and status.get(c["id"]) in ("pass", "owner_asserted")):
            out.append({"claim_id": c["id"], "claim_hash": owner_gate.claim_hash(c), "section": c["section"]})
    return out


def summary_binding(video_dir):
    """{"summary_sha256": hash of the current summary.md}, or {} when there is none to bind to (a `to-add` drafted
    without it blocks until the owner replaces the entry)."""
    try:
        return {"summary_sha256": owner_gate.sha256_bytes((Path(video_dir) / "summary.md").read_bytes())}
    except OSError:
        return {}


def draft(video_dir):
    """Return (exit code, message). Writes the draft only when the decisions file does not exist yet."""
    video_dir = Path(video_dir)
    target = video_dir / owner_gate.DECISIONS_NAME
    if target.exists():
        return 1, f"{target.name} already exists; nothing written (this helper never overwrites a decision)"
    try:
        review = json.loads((video_dir / "review.md").read_text(encoding="utf-8"))
        transcript_bytes = (video_dir / "transcript.md").read_bytes()
    except (OSError, ValueError) as exc:
        return 1, f"cannot read review.md or transcript.md: {exc}"
    gate = review.get("owner_gate") if isinstance(review, dict) else None
    gaps = gate.get("gaps") if isinstance(gate, dict) else None
    pending = gaps.get("pending") if isinstance(gaps, dict) else None
    if not isinstance(pending, list):
        return 1, "review.md has no owner_gate block with gaps.pending; run the review with a ledger or decisions first"
    if (gate.get("binding") or {}).get("transcript_sha256") != owner_gate.sha256_bytes(transcript_bytes):
        return 1, "review.md was made for another transcript; run the review again first"
    transcript = transcript_bytes.decode("utf-8")
    segments = owner_gate.segment_inventory(transcript)
    entries = []
    try:
        groups = group_ranges(pending, segments)
    except ValueError as exc:
        return 1, str(exc)
    for number, interval in enumerate(groups, 1):
        text = owner_gate.fmt([interval])[0]
        inside = [s for s in segments.values() if s["start"] < interval[1] and interval[0] < s["end"]]
        entries.append({
            "id": f"draft-{number:03d}", "range": text, **summary_binding(video_dir),
            "disposition": "", "source": "", "rationale": "", "date": "",
            "evidence": {"segments": {s["id"]: s["sha256"] for s in inside}},
            "captions": owner_gate.captions_in(transcript, *interval),
            "summarised_by_candidates": candidates(video_dir, interval, review),
        })
    if not entries:
        return 0, "no uncovered range; nothing written"
    try:
        with open(target, "x", encoding="utf-8") as handle:  # exclusive: never overwrites
            handle.write(json.dumps({"decisions": entries}, ensure_ascii=False, indent=2) + "\n")
    except FileExistsError:
        return 1, f"{target.name} already exists; nothing written (this helper never overwrites a decision)"
    return 0, (f"wrote {len(entries)} draft entries to {target}; the gate blocks on each until the owner fills in "
               "source, disposition, rationale and date")


def _reported_omissions(gate):
    """Every model omission a stored result reports: this run's, the undecided ones its comparison with the other run
    lists, and the ones carried from earlier runs on the same inputs. As [(timestamp, topic, quote)]."""
    found = [(o.get("timestamp"), o.get("topic"), o.get("quote"))
             for o in (gate.get("model_coverage") or {}).get("omissions") or []]
    listed = [n for block in (gate, gate.get("confirmation") or {}) for n in block.get("model_omissions_needed") or []
              if not n.get("decision")]
    for n in listed:
        # An ambiguous omission needs an entry at every other place its quote occurs, too.
        found += [(where, n.get("topic"), n.get("quote")) for where in [n.get("range")] + (n.get("other_locations") or [])]
    return found


def draft_model(video_dir):
    """Return (exit code, entries or None, messages). Writes nothing. Entries is None when nothing could be read; an
    omission that cannot fit one entry is a message and exit code 1."""
    video_dir = Path(video_dir)
    try:
        review = json.loads((video_dir / "review.md").read_text(encoding="utf-8"))
        transcript_bytes = (video_dir / "transcript.md").read_bytes()
    except (OSError, ValueError) as exc:
        return 1, None, [f"cannot read review.md or transcript.md: {exc}"]
    gate = review.get("owner_gate") if isinstance(review, dict) else None
    if not isinstance(gate, dict):
        return 1, None, ["review.md has no owner_gate block; run the review with a ledger or decisions first"]
    if (gate.get("binding") or {}).get("transcript_sha256") != owner_gate.sha256_bytes(transcript_bytes):
        return 1, None, ["review.md was made for another transcript; run the review again first"]
    reported = _reported_omissions(gate)
    if gate.get("provisional_sha256"):  # a pair: the provisional run's own omissions are in the file kept beside it
        try:
            reported += _reported_omissions(owner_gate.kept_provisional(video_dir, gate)["owner_gate"])
        except owner_gate.OwnerGateError as exc:
            return 1, None, [f"cannot draft from the pair: {exc}"]
    transcript = transcript_bytes.decode("utf-8")
    segments = owner_gate.segment_inventory(transcript)
    decisions = []
    path = video_dir / owner_gate.DECISIONS_NAME
    if path.exists():
        try:
            decisions = owner_gate.validate_decisions(owner_gate.load_json(path, "decisions"), segments)
        except owner_gate.OwnerGateError as exc:
            return 1, None, [f"fix {path.name} first: {exc}"]
    taken = {d["id"] for d in decisions}
    decided = [d["interval"] for d in decisions if d.get("kind") == owner_gate.MODEL_KIND]
    ranges, messages = {}, []
    for timestamp, topic, quote in reported:
        match = owner_gate.RANGE.fullmatch(timestamp.strip()) if isinstance(timestamp, str) else None
        if not match:
            messages.append(f"cannot draft {topic!r}: the review gives it no usable timestamp ({timestamp!r})")
            continue
        # An omission's timestamp is closed (it ends on its last caption's own second); a decided range is half-open.
        interval = (owner_gate.to_seconds(match.group(1)), owner_gate.to_seconds(match.group(2) or match.group(1)) + 1)
        if any(lo <= interval[0] and interval[1] <= hi for lo, hi in decided):
            continue
        seen = ranges.setdefault(interval, [])
        if (topic, quote) not in seen:
            seen.append((topic, quote))
    entries, number = [], 0
    for interval, seen in sorted(ranges.items()):
        text = owner_gate.fmt([interval])[0]
        if interval[1] - interval[0] > owner_gate.MAX_DECIDED_SECONDS:
            messages.append(f"cannot draft {text}: it is {interval[1] - interval[0]} s long, over the "
                            f"{owner_gate.MAX_DECIDED_SECONDS} s maximum of one decision")
            continue
        number += 1
        while f"model-{number:03d}" in taken:
            number += 1
        inside = [s for s in segments.values() if s["start"] < interval[1] and interval[0] < s["end"]]
        entries.append({
            "id": f"model-{number:03d}", "kind": owner_gate.MODEL_KIND, "range": text, **summary_binding(video_dir),
            "disposition": "", "source": "", "rationale": "", "date": "",
            "evidence": {"segments": {s["id"]: s["sha256"] for s in inside}},
            "topic": " | ".join(dict.fromkeys(str(t) for t, _ in seen)),
            "quote": " | ".join(dict.fromkeys(str(q) for _, q in seen)),
            "captions": owner_gate.captions_in(transcript, *interval),
        })
    return (1 if messages else 0), entries, list(dict.fromkeys(messages))


def earlier_omissions(video_dir, paths):
    """(exit code, messages): the omissions that the stored reviews `paths` of earlier candidates report, for information
    only. A review that cannot be read, or that was made for another transcript, is named and gives exit code 1."""
    code, messages = 0, []
    transcript_sha = owner_gate.sha256_bytes((Path(video_dir) / "transcript.md").read_bytes())
    for path in paths:
        try:
            gate = owner_gate.gate_in(Path(path).read_bytes())
            if gate is None:
                raise ValueError("it holds no owner_gate result")
            if (gate.get("binding") or {}).get("transcript_sha256") != transcript_sha:
                raise ValueError("it was made for another transcript")
            found, note = _reported_omissions(gate), ""
            if gate.get("provisional_sha256"):
                try:
                    found += _reported_omissions(owner_gate.kept_provisional(Path(path).parent, gate)["owner_gate"])
                except owner_gate.OwnerGateError:
                    note = " (incomplete: the provisional result of this pair is missing or altered)"
            found = list(dict.fromkeys(found))
        except (OSError, ValueError, TypeError, AttributeError) as exc:
            code = 1
            messages.append(f"cannot list the omissions of {path}: {exc}")
            continue
        messages.append(f"earlier review {path}, for information only: {len(found)} omissions{note}")
        messages += [f"  {timestamp} {topic}: {quote!r}" for timestamp, topic, quote in found]
    return code, messages


def draft_reviewed(video_dir):
    """Return (exit code, entries or None, messages). Writes nothing. Entries is None when nothing could be read. Every
    caption inside an existing caption-gap entry is left out, applied or not; a range breaks at each of them and at
    owner_gate.MAX_DECIDED_SECONDS. Model-omission entries never settle a gap, so they exclude nothing."""
    video_dir = Path(video_dir)
    try:
        transcript_bytes = (video_dir / "transcript.md").read_bytes()
        summary_sha = owner_gate.sha256_bytes((video_dir / "summary.md").read_bytes())
    except OSError as exc:
        return 1, None, [f"cannot read summary.md or transcript.md: {exc}"]
    transcript = transcript_bytes.decode("utf-8")
    segments = owner_gate.segment_inventory(transcript)
    decisions = []
    path = video_dir / owner_gate.DECISIONS_NAME
    if path.exists():
        try:
            decisions = owner_gate.validate_decisions(owner_gate.load_json(path, "decisions"), segments)
        except owner_gate.OwnerGateError as exc:
            return 1, None, [f"fix {path.name} first: {exc}"]
    messages = []
    gap_decisions = [d for d in decisions if "kind" not in d]
    for d in gap_decisions:
        if not d["evidence_current"]:
            messages.append(f"{d['id']}: its captions changed since the decision, so it blocks; no draft covers its "
                            "range until you delete it and rerun this command")
        elif d["disposition"] == "reviewed" and d["summary_sha256"] != summary_sha:
            messages.append(f"{d['id']}: reviewed against another summary, so it is not applied; no draft covers its "
                            "range until you delete it and rerun this command")
        elif d["disposition"] == "to-add" and d.get("summary_sha256") not in (None, summary_sha):
            messages.append(f"{d['id']}: to-add recorded against another summary, so it settles nothing; no draft "
                            "covers its range until you delete it and rerun this command")
        elif d["disposition"] == "covered":
            messages.append(f"{d['id']}: covered is a note and settles nothing; no draft covers its range until you "
                            "delete it and rerun this command")
    runs, current = [], []
    for seg in sorted(segments.values(), key=lambda s: (s["start"], s["index"])):
        if any(seg["start"] < d["interval"][1] and d["interval"][0] < seg["end"] for d in gap_decisions):
            if current:
                runs.append(current)
            current = []
            continue
        # captions sharing a second always stay in one range
        if current and seg["start"] != current[-1]["start"] and seg["end"] - current[0]["start"] > owner_gate.MAX_DECIDED_SECONDS:
            runs.append(current)
            current = []
        current.append(seg)
    if current:
        runs.append(current)
    taken = {d["id"] for d in decisions}
    entries, number = [], 0
    for run in runs:
        interval = (run[0]["start"], run[-1]["end"])
        number += 1
        while f"reviewed-{number:03d}" in taken:
            number += 1
        entries.append({
            "id": f"reviewed-{number:03d}", "range": owner_gate.fmt([interval])[0], "summary_sha256": summary_sha,
            "disposition": "", "source": "", "rationale": "", "date": "",
            "evidence": {"segments": {s["id"]: s["sha256"] for s in run}},
            "captions": owner_gate.captions_in(transcript, *interval),
        })
    return 0, entries, messages


def draft_sample(video_dir):
    """Return (exit code, blank sample review or None, messages). Writes nothing. Every owner field is empty: no tool
    records the owner's name, date or a window's result."""
    video_dir = Path(video_dir)
    try:
        summary_bytes = (video_dir / "summary.md").read_bytes()
        transcript_bytes = (video_dir / "transcript.md").read_bytes()
        long_video = owner_gate.is_long_video(transcript_bytes)
    except (OSError, ValueError) as exc:
        return 1, None, [f"cannot read summary.md or transcript.md: {exc}"]
    if not long_video:
        return 1, None, [f"the video is {owner_gate.LONG_VIDEO_SECONDS // 3600} hours or less; no sample review is needed"]
    windows = [{"window": w["window"], "range": w["range"], "result": "", "captions": w["captions"]}
               for w in owner_gate.sample_windows(summary_bytes, transcript_bytes)]
    return 0, {"summary_sha256": owner_gate.sha256_bytes(summary_bytes),
               "transcript_sha256": owner_gate.sha256_bytes(transcript_bytes),
               "recorded_by": "", "recorded_at": "", "windows": windows}, []


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    modes = {"--model-omissions": draft_model, "--reviewed": draft_reviewed, "--sample": draft_sample}
    earlier = []
    if argv[:1] == ["--model-omissions"] and argv[2:3] == ["--earlier"]:
        earlier = [arg for arg in argv[3:] if arg != "--earlier"]
        if earlier and not any(arg.startswith("--") for arg in earlier):
            argv = argv[:2]  # otherwise the usage text below
    if len(argv) == 2 and argv[0] in modes:
        code, entries, messages = modes[argv[0]](argv[1])
        if entries is not None:
            print(json.dumps(entries, ensure_ascii=False, indent=2))
            if earlier:
                earlier_code, listed = earlier_omissions(argv[1], earlier)
                code, messages = max(code, earlier_code), messages + listed
        for message in messages:
            print(message, file=sys.stderr)
        return code
    if len(argv) != 1 or argv[0].startswith("--"):
        print(__doc__, file=sys.stderr)
        return 2
    code, message = draft(argv[0])
    print(message, file=sys.stderr if code else sys.stdout)
    return code


if __name__ == "__main__":
    sys.exit(main())
