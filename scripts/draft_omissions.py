#!/usr/bin/env python3
"""Draft omissions-decided.json for the owner from a stored gate review (stdlib only).

Usage: draft_omissions.py <video-dir>

Reads the owner_gate block of <video-dir>/review.md and writes a DRAFT <video-dir>/omissions-decided.json with one
entry per uncovered (pending) range: its caption IDs, their content hashes and their text. The entry's source,
disposition, rationale and date are left EMPTY, so the gate keeps blocking on every drafted entry until the owner
fills it in. The helper never decides, infers or overwrites a decision: when omissions-decided.json already exists
it exits non-zero and writes nothing.
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import owner_gate  # noqa: E402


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
    for number, text in enumerate(pending, 1):
        interval = owner_gate.parse_range(text)
        if interval is None:
            return 1, f"cannot read the pending range {text!r}"
        inside = [s for s in segments.values() if s["start"] < interval[1] and interval[0] < s["end"]]
        entries.append({
            "id": f"draft-{number:03d}", "range": text, "disposition": "", "source": "", "rationale": "", "date": "",
            "evidence": {"segments": {s["id"]: s["sha256"] for s in inside}},
            "captions": owner_gate.captions_in(transcript, *interval),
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


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 1:
        print(__doc__, file=sys.stderr)
        return 2
    code, message = draft(argv[0])
    print(message, file=sys.stderr if code else sys.stdout)
    return code


if __name__ == "__main__":
    sys.exit(main())
