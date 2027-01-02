"""Owner-asserted annotations and decided omissions for the summary gate (stdlib only).

review_summaries.py only calls apply() and decide_pair(); everything else lives here. Behaviour follows story 3.1:
  1. annotation ledger bound to exact summary text and to the summary/transcript SHA-256
  2. owner_asserted claims (no contradiction in the WHOLE transcript) and the qualified verdict
  3. one segment per transcript caption (ID and content hash independent of review chunks), a claim-to-caption
     mapping (a caption is covered only when verified quotes, matched on whole words, cover ALL its words; the
     uncovered rest is a blocking gap) and reproducible computed gaps
  4. omissions-decided.json reconciled to gaps by time overlap
  5. delta planning with reuse rules, provisional marking, and full confirmation
  6. criterion-2 amendment check
  7. decide_pair: new model-omission acceptances applied to a stored pair, offline (story 3.17)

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

from fidelity import extract_claims as fidelity_claims  # noqa: F401  (used by draft_omissions)
from fidelity import (RANGE, TIMESTAMP_LINE, evidence_timestamp_matches, in_section_window,
                      resolve_quote, squash, stamp, to_seconds)

LEDGER_NAME = "annotations.json"
DECISIONS_NAME = "omissions-decided.json"
AMENDMENT_NAME = "criterion2-amendment.json"
PROVISIONAL_NAME = "review-provisional.md"  # the provisional result a stored final result was compared with (story 3.17)
SEGMENT_RULE = "per-caption"
RULES_VERSION = "owner-gate-10"
# Contradiction prompt size limit in characters, per model (D4). The whole transcript must fit; an unlisted model
# gets the conservative default. The owner sets these from the model's real context window.
# The contradiction model is pinned by its exact ID, never an alias (an alias can move without changing the rules
# fingerprint); 400_000 is the owner-confirmed limit for it (E1, 2026-11-30).
CONTRADICTION_MODEL = "claude-sonnet-5-5"
PROMPT_LIMITS = {"gpt-6.1-sol": 400_000, "sonnet": 400_000, CONTRADICTION_MODEL: 400_000}
DEFAULT_PROMPT_LIMIT = 150_000
BASES = {"audio-confirmed", "approved-paraphrase"}
DISPOSITIONS = {"covered", "accepted-omitted", "to-add", "summarised-by", "reviewed"}
# Decisions that accept how the summary treats their captions: they count in `N accepted omission(s)` (story 3.5).
ACCEPTING = ("accepted-omitted", "reviewed")
# An entry with `kind: model-omission` decides an omission the model coverage audit reports (story 3.4); an entry
# without `kind` decides computed caption gaps. Neither kind ever decides what the other one is for.
MODEL_KIND = "model-omission"
MODEL_DISPOSITIONS = {"accepted-omitted", "to-add"}
# Limits confirmed by the owner (2026-12-08). A passed claim's verified evidence covers the captions inside its time
# span, but no more than WINDOW_LIMIT_SECONDS per evidence item; a decided range is at most MAX_DECIDED_SECONDS long.
WINDOW_LIMIT_SECONDS = 60
MAX_DECIDED_SECONDS = 300
# Longest quote an owner's contradiction review can cover, from the start of the first caption the quote touches to the
# start of the last (owner decision 2026-12-26). A wider quote could hold a different contradiction the owner never saw.
REVIEW_QUOTE_LIMIT_SECONDS = 60
# A claim holding one of these markers says the owner or a reviewer corrected it, so it needs a ledger entry. The
# list is configurable: apply()/preflight() take `owner_markers`.
OWNER_MARKERS = ("theo chủ sở hữu", "xác nhận của người duyệt", "người duyệt xác nhận")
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
        return next(iter(self.occurrences(quote, timestamp)), {})

    def occurrences(self, quote, timestamp):
        """One map like `match` returns for every whole-word occurrence of the quote at the cited range (anywhere when
        no range is cited), in transcript order."""
        needle = squash(norm(quote)).split()
        if not needle:
            return []
        n = len(needle)
        found = [pos for pos in range(len(self.tokens) - n + 1)
                 if self.tokens[pos] == needle[0] and self.tokens[pos:pos + n] == needle]
        cited = RANGE.fullmatch(timestamp or "")
        if cited:
            lo, hi = to_seconds(cited.group(1)), to_seconds(cited.group(2) or cited.group(1))
            found = [p for p in found if self.lines[self.owner[p][0]][0] <= hi
                     and lo <= self.lines[self.owner[p + n - 1][0]][0]]
        out = []
        for pos in found:
            words = {}
            for ci, wi in self.owner[pos:pos + n]:
                words.setdefault(self.ids[ci], []).append(wi)
            out.append(words)
        return out


def _row_words(evidence, segments):
    """Union over a claim's evidence of the caption words its verified quotes cover: {caption id: [word index]}."""
    words = {}
    for ev in evidence:
        for sid, idx in (ev.get("covered_words") or {}).items():
            words.setdefault(sid, set()).update(idx)
    return {sid: sorted(words[sid]) for sid in segments if sid in words}


def window_segments(evidence, segments, passed, limit=None):
    """Ids of the captions that lie wholly inside the time span of a PASSED claim's verified, in-window evidence.
    Each evidence item spans at most `limit` seconds from its start (the rest stays a gap); the spans of one claim
    are merged. A claim that did not pass, and an owner-asserted claim (no evidence rows), cover nothing this way."""
    if not passed:
        return []
    limit = WINDOW_LIMIT_SECONDS if limit is None else limit
    spans = []
    for ev in evidence:
        interval = _evidence_interval(ev.get("timestamp")) if ev.get("counted") and ev.get("segments") else None  # a quote matching no whole word is no evidence
        if interval:
            spans.append((interval[0], min(interval[1], interval[0] + limit)))
    spans = merge(spans)
    return [sid for sid, seg in segments.items()
            if any(a <= seg["start"] and seg["end"] <= b for a, b in spans)]


def coverage_basis(segments, mapping):
    """{caption id: "quote" | "time-window"} for every covered caption: "quote" when the union of verified quotes
    holds all its words, otherwise "time-window" when a passed claim's evidence span holds it and no verified quote
    touches the caption in part."""
    words, windowed = {}, set()
    for row in mapping:
        for sid, idx in (row.get("covered_words") or {}).items():
            words.setdefault(sid, set()).update(idx)
        windowed.update(row.get("window") or [])
    out = {}
    for sid, seg in segments.items():
        if seg["words"] and words.get(sid, set()) >= set(range(seg["words"])):
            out[sid] = "quote"
        elif sid in windowed and not words.get(sid):
            out[sid] = "time-window"  # never rescues a caption a verified quote holds only in part (story 3.2, E4)
    return out


def covered_captions(segments, mapping):
    """Ids of captions covered by the union of verified quotes (all its words) or by a passed claim's time window."""
    return list(coverage_basis(segments, mapping))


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


def _reusable_row(base, claim, tn, index, asserted, fresh, segments=None, passed=False):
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
            and _row_words(again, index.size) == base.get("covered_words")
            and (segments is None or window_segments(again, segments, passed) == base.get("window", [])))


def claim_mapping(claims, aggregated, transcript, segments, asserted_ids=(), reusable=None, failed_ids=()):
    """Auditable claim-to-caption mapping from summary section timestamps and verified quote ranges.
    Only verbatim, in-window evidence counts and only for the captions it matches; a section timestamp alone
    and an owner annotation never do. `reusable` maps claim id -> baseline row (delta runs); a row is reused
    only when it re-verifies and agrees with this run's evidence. A claim in `failed_ids` (the contradiction check
    fails it) keeps its evidence rows on record but covers no caption, by quote or by time window."""
    tn = norm(transcript)
    index = CaptionIndex(tn, segments)
    by_id = {c["id"]: c for c in aggregated}
    rows = []
    for claim in claims:
        fresh = (by_id.get(claim["id"]) or {}).get("evidence", [])
        base = (reusable or {}).get(claim["id"])
        failed = claim["id"] in failed_ids
        passed = (by_id.get(claim["id"]) or {}).get("status") == "pass" and not failed
        if base is not None and not failed and _reusable_row(base, claim, tn, index, claim["id"] in asserted_ids, fresh, segments, passed):
            rows.append({**copy.deepcopy(base), "claim_id": claim["id"], "reused": True})
            continue
        row = {"claim_id": claim["id"], "claim_hash": claim_hash(claim), "section": claim["section"],
               "section_start": claim.get("section_start"), "evidence": [], "segments": []}
        if base is not None and not failed:
            row["baseline_rejected"] = "baseline mapping disagrees with this run's evidence or no longer verifies"
        if claim["id"] in asserted_ids:
            row["note"] = "owner-asserted: annotation is not transcript evidence"
        else:
            for ev in fresh:
                one = _evidence_row(claim, ev, tn, index)
                row["evidence"].append(one)
                row["segments"] += one["segments"]
        row["segments"] = [sid for sid in segments if sid in set(row["segments"])]
        row["covered_words"] = {} if failed else _row_words(row["evidence"], segments)
        row["window"] = window_segments(row["evidence"], segments, passed)
        if failed:
            row["coverage_excluded"] = "the contradiction check fails this claim: its evidence covers no caption"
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


def is_partial(anchor, claim_text):
    """True when a ledger anchor covers only part of its claim; the whole claim still becomes owner-asserted."""
    return norm(anchor).replace("**", "").strip() != norm(claim_text).replace("**", "").strip()


def _named_captions(review, captions):
    """(segment ids of the captions a contradiction review names, problems). `captions` is [(id, second, words)]. Each
    named caption is identified by its start time AND its whole text, so a shifted time is an error, and it must hold
    the disputed term as consecutive whole words."""
    term, listed = review.get("term"), review.get("captions")
    words, problems, named = squash(norm(term)).split() if isinstance(term, str) else [], [], []
    if not words:
        problems.append("contradiction_review needs term: the disputed words, as text")
    if not isinstance(listed, list) or not listed:
        problems.append("contradiction_review needs captions: a list of {timestamp, text}")
        listed = []
    for n, item in enumerate(listed, 1):
        what = f"contradiction_review caption {n}"
        at, text = (item.get("timestamp"), item.get("text")) if isinstance(item, dict) else (None, None)
        if not isinstance(at, str) or not re.fullmatch(r"\d{2}:\d{2}:\d{2}", at) or stamp(to_seconds(at)) != at:
            problems.append(f"{what} needs a timestamp HH:MM:SS (the caption's own start, not a range)")
            continue
        here = [(sid, held) for sid, second, held in captions if second == to_seconds(at)]
        if not here:
            problems.append(f"{what}: the transcript has no caption at {at}")
            continue
        wanted = squash(norm(text)) if isinstance(text, str) else ""
        same = [sid for sid, held in here if held == wanted]
        held = wanted.split()
        if not same:
            problems.append(f"{what}: text is not the whole caption at {at}")
        elif words and not any(held[i:i + len(words)] == words for i in range(len(held))):
            problems.append(f"{what}: the caption at {at} does not hold the term as whole words")
        else:
            named += same
    return sorted(set(named)), problems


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
    captions = [(sid, at, text) for sid, (at, text) in zip(segment_inventory(transcript), caption_lines(transcript))]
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
        named, review_format, review_approval = [], None, None
        review = entry.get("contradiction_review")
        if review is not None:
            # A review with neither field predates story 3.16: it stays valid, but it covers no finding.
            new = isinstance(review, dict) and ("term" in review or "captions" in review)
            review_format = "captions" if new else "old"
            if new:
                named, more = _named_captions(review, captions)
                problems += more
            if not new or "evidence" in review:
                evidence = review.get("evidence") if isinstance(review, dict) else None
                if not isinstance(evidence, list) or not evidence:
                    problems.append("contradiction_review needs term and captions (evidence, when present, is a "
                                    "non-empty list of {quote, timestamp})")
                elif any(not isinstance(ev, dict) or evidence_key(ev.get("quote"), ev.get("timestamp"), tn) is None
                         for ev in evidence):
                    problems.append("contradiction_review evidence is not verbatim transcript text at its timestamp")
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
            partial = is_partial(anchor, claim["claim"])
            entries.append({"id": ref, "entry": entry, "claim": claim, "sha256": sha256_json(entry),
                            "partial": partial, "named_captions": named, "review_format": review_format,
                            "review_approval": review_approval})
    return entries, errors


# ---------------------------------------------------------------- 2. contradiction interface

class ContradictionChecker:
    """Interface. check(claim_text, transcript_text, entry) -> dict with
    contradicts (bool), evidence ([{quote, timestamp, reason, contradicts_claim}]), scope == "whole-transcript",
    transcript_sha256 (of the full transcript searched). `reason` is one line saying what in the quote contradicts the
    claim, or why it does not; `contradicts_claim` is the quote's own yes/no verdict (story 3.20). A quote is a
    finding only when its own verdict is true; a quote whose verdict is false is a dismissed quote, listed in the
    report. An item that lacks a verbatim quote, a usable reason or a boolean verdict is blocked (stories 3.19 and
    3.20). Implementations must be given the whole transcript, and any second question to a model happens inside
    check: the gate calls it once per entry."""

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
    model: a prompt the model cannot take whole would be a limited check, which cannot qualify (D4).
    When the reply is truncated or malformed (text after the JSON object included), or a verbatim quote lacks a usable
    reason, the model is asked exactly once more (D-358). A missing or non-boolean verdict, and a top answer of no
    contradiction beside a quote whose verdict is yes, are not asked again: check_asserted blocks them. The second reply
    is used alone, never merged with the first, and only when it repeats every quote of the first that said yes or showed
    no verdict with a yes, and every quote that said no (with either verdict); a first reply that cannot be read in full
    blocks (_repeats_findings). check_asserted then validates the second like any other reply."""

    def __init__(self, ask, max_prompt_chars=DEFAULT_PROMPT_LIMIT, model=None):
        self.ask, self.max_prompt_chars, self.model = ask, max_prompt_chars, model

    def fingerprint(self):
        return f"{super().fingerprint()}:{self.model}:{self.max_prompt_chars}"

    def check(self, claim_text, transcript_text, entry):
        prompt = ("The owner has approved this summary claim without transcript support. Decide ONLY whether the "
                  "transcript below contradicts it. Not being mentioned is not a contradiction.\n"
                  f"Claim: {claim_text}\n\nTranscript (complete):\n{transcript_text}\n\n"
                  "Give every evidence item its own reason: one line, with no line break, saying what in the quote "
                  "contradicts the claim, or why it does not. Then give it its own verdict, contradicts_claim: true when "
                  "that quote contradicts the claim, false when it does not. Set contradicts to true only when at least "
                  "one item has contradicts_claim true.\n"
                  'Answer JSON only: {"contradicts": bool, "evidence": [{"quote": "<verbatim>", "timestamp": "HH:MM:SS", '
                  '"reason": "<one line>", "contradicts_claim": bool}]}')
        ref = entry.get("id", "entry")
        if len(prompt) > self.max_prompt_chars:
            raise OwnerGateError([{"ref": ref, "error": (
                f"contradiction prompt is {len(prompt)} characters, over the {self.max_prompt_chars} limit configured "
                f"for model {self.model!r}; the whole transcript cannot be checked, so the claim cannot qualify")}])
        tn, raw = norm(transcript_text), self.ask(prompt)
        data = _read_reply(raw)
        why = _why_ask_again(data, tn)
        if why:
            again = (f"{prompt}\n\nYour previous answer was rejected: {why}. Answer again in full. Repeat every "
                     f"evidence item it listed, contradicting or not, with the same quote and timestamp. Previous answer:\n{raw}")
            second = _read_reply(self.ask(again if len(again) <= self.max_prompt_chars else prompt))
            if _well_formed(second) and not _repeats_findings(raw, second, transcript_text):
                raise OwnerGateError([{"ref": ref, "error": (
                    f"the first contradiction reply was unusable ({why}) and the second does not repeat every "
                    "contradiction the first reported or may have reported; the entry is blocked")}])
            data = second
        if data is None:
            raise OwnerGateError([{"ref": ref, "error": "contradiction check returned no complete JSON object "
                                   "(truncated or malformed reply)"}])
        data["scope"] = "whole-transcript"
        data["transcript_sha256"] = sha256_bytes(transcript_text.encode("utf-8"))
        return data


def _usable_reason(reason):
    """True for the model's stated reason as the gate accepts it: one line of text that holds at least one word. A line
    break anywhere, a trailing one included, makes it unusable; outer spaces do not."""
    return isinstance(reason, str) and bool(squash(norm(reason))) and reason.splitlines() == [reason]


def _unique_keys(pairs):
    if len(dict(pairs)) != len(pairs):
        raise ValueError("repeated field")  # json would keep only the last one
    return dict(pairs)


def _read_reply(raw):
    """The JSON object in a contradiction reply, or None when it holds no complete one, repeats a field, or has any text
    after the object (a closing code fence is not text): a reply that says more after its answer may have corrected it."""
    try:
        keys = re.findall(r'"(contradicts|evidence)"\s*:', raw)
        if len(keys) != len(set(keys)):
            return None
        data, end = json.JSONDecoder(object_pairs_hook=_unique_keys).raw_decode(raw, raw.index("{"))
        return data if raw[end:].strip() in ("", "```") else None
    except (ValueError, TypeError, RecursionError):
        return None


def _well_formed(data):
    """True when a reply says whether it found a contradiction and, if it did, lists its evidence. Evidence given with
    no contradiction must be a list or null, so that no dismissed quote goes unread."""
    return (isinstance(data, dict) and isinstance(data.get("contradicts"), bool)
            and (not data["contradicts"] or isinstance(data.get("evidence"), list))
            and isinstance(data.get("evidence", []), (list, type(None))))


def _why_ask_again(data, tn):
    """Why a contradiction reply is asked for once more, or None. Not asked again, because check_asserted blocks it at
    once: a quote that is not verbatim, a quote without a boolean verdict, an answer of no contradiction beside a quote
    whose verdict is yes, and a contradiction with an empty evidence list."""
    if not _well_formed(data):
        return "it was not one complete JSON object in the requested format"
    items = data.get("evidence") or []
    if (any(not isinstance(e, dict) or evidence_key(e.get("quote"), e.get("timestamp"), tn) is None for e in items)
            or any(not isinstance(e.get("contradicts_claim"), bool) for e in items)
            or (not data["contradicts"] and any(e["contradicts_claim"] for e in items))):
        return None
    if all(_usable_reason(e.get("reason")) for e in items):
        return None
    return ("an evidence item has no usable reason (one line of text saying what in the quote contradicts the claim, "
            "or why it does not)")


# An unusable first reply is compared with the second only when its WHOLE text is the requested format, complete or cut
# off at the end, in a code fence or not; nothing is guessed from other text (D-361). The one exception is a reply of
# plain words only (letters, spaces and PLAIN_WORDS punctuation), such as a refusal.
STRING_BODY = r'(?:[^"\\]|\\[^u]|\\u[0-9a-fA-F]{4})*'
STRING_CUT = r"(?:\\(?:u[0-9a-fA-F]{0,3})?)?\Z"
CUT_QUOTE = re.compile(rf'\{{\s*"quote"\s*:\s*"({STRING_BODY})(?:{STRING_CUT}|"(.*)\Z)', re.DOTALL)
CUT_TIMESTAMP = re.compile(r'\s*,\s*"timestamp"\s*:\s*"([^"\\]*)"(.*)\Z', re.DOTALL)
CUT_REASON = re.compile(rf'\s*,\s*"reason"\s*:\s*"(?P<text>{STRING_BODY})(?:{STRING_CUT}|"(?P<rest>.*)\Z)', re.DOTALL)
VERDICT_TAILS = ('"contradicts_claim":true}', '"contradicts_claim":false}')  # what may follow a whole reason, cut anywhere
LEAVES_REASON = re.compile(r"""[{}\[\]]|["'”’»]\s*:""")  # a bracket, or the name of another field
REPLY_LIST = re.compile(r'\{\s*"contradicts"\s*:\s*(true|false)\s*,\s*"evidence"\s*:\s*\[\s*')
REPLY_COMMA = re.compile(r"\s*,\s*")
PLAIN_WORDS = re.compile(r"(?:[^\W\d_]|[\s.,;:!?…-])*")


def _is_cut(text, expected):
    """True when `text`, white space aside, is `expected` cut off at any point, or whole."""
    return expected.startswith(re.sub(r"\s", "", text))


def _known_item(item):
    """`item` when it holds only the requested fields. A list, an object, or an unusable text with a digit in it given
    as the reason, or as a verdict that is not true or false, may cite another place."""
    if not isinstance(item, dict) or not set(item) <= {"quote", "timestamp", "reason", "contradicts_claim"}:
        raise ValueError("unknown evidence item")
    reason, verdict = item.get("reason"), item.get("contradicts_claim")
    if isinstance(reason, (list, dict)) or (
            isinstance(reason, str) and not _usable_reason(reason) and re.search(r"\d", reason)):
        raise ValueError("unreadable reason")
    if isinstance(verdict, (list, dict)) or (isinstance(verdict, str) and re.search(r"\d", verdict)):
        raise ValueError("unreadable verdict")
    return item


def _read_begun(text):
    """What the last, cut-off evidence item shows: the item, when its quote and timestamp are whole (with its verdict,
    when that is whole too), else (its words so far, whether the quote is whole)."""
    if _is_cut(text, '{"quote":"'):
        return "", False
    quote = CUT_QUOTE.match(text)
    if not quote:
        raise ValueError("unknown evidence item")
    said, rest = json.loads(f'"{quote.group(1)}"', strict=False), quote.group(2)
    if rest is None:
        return squash(norm(said)), False
    timestamp = CUT_TIMESTAMP.match(rest)
    if not timestamp:
        if not squash(norm(said)) or not _is_cut(rest.rstrip("0123456789:-– "), ',"timestamp":"'):
            raise ValueError("unknown evidence item")
        return squash(norm(said)), True
    rest, item = timestamp.group(2), {"quote": said, "timestamp": timestamp.group(1)}
    if _is_cut(rest, ',"reason":"'):
        return item
    reason = CUT_REASON.fullmatch(rest)
    if not reason or LEAVES_REASON.search(reason["text"]):
        raise ValueError("unknown evidence item")
    after = re.sub(r"\s", "", reason["rest"] or "")
    if not after or any(_is_cut(after, ',' + tail) for tail in VERDICT_TAILS):
        if after in (',"contradicts_claim":true', ',"contradicts_claim":false'):
            item["contradicts_claim"] = after.endswith("true")
        return item
    raise ValueError("unknown evidence item")


def _read_first(raw):
    """(whether the reply may report a contradiction, its evidence items, what an item that was begun shows or None).
    Raises ValueError when any part of the text is neither the requested format nor a reply of plain words only."""
    decoder = json.JSONDecoder(object_pairs_hook=_unique_keys, strict=False)  # a raw line break stays readable
    text = re.sub(r"```(?:json\b)?", " ", raw, flags=re.IGNORECASE).strip("\ufeff \t\r\n")
    if PLAIN_WORDS.fullmatch(text):
        return True, [], ("", False)
    if not text.startswith("{"):
        raise ValueError("unknown text")
    try:
        data, end = decoder.raw_decode(text)
    except ValueError:
        data = None
    if data is not None:
        evidence = data.get("evidence", [])
        answer = data.get("contradicts", True)  # evidence without an answer counts as a contradiction
        evidence = [evidence] if isinstance(evidence, dict) else evidence
        if (not set(data) <= {"contradicts", "evidence"} or not isinstance(evidence, list)
                or text[end:].strip("]} \t\r\n") or not (isinstance(answer, bool) or answer == "true")):
            raise ValueError("unknown text")
        return bool(answer), [_known_item(item) for item in evidence], None
    if _is_cut(text, '{"contradicts":true,"evidence":[') or _is_cut(text, '{"contradicts":fals'):
        return True, [], ("", False)
    if _is_cut(text, '{"contradicts":false,"evidence":['):
        return False, [], None
    head = REPLY_LIST.match(text)
    if not head:
        raise ValueError("unknown text")
    items, begun, at = [], None, head.end()
    while text[at:].strip() != "]":
        try:
            item, at = decoder.raw_decode(text, at)
        except ValueError:
            begun = _read_begun(text[at:])
            if isinstance(begun, dict):
                items, begun = [*items, begun], None
            break
        items.append(_known_item(item))
        comma = REPLY_COMMA.match(text, at)
        if comma:
            at = comma.end()
        elif not text[at:].strip():
            break
        elif text[at:].strip() != "]":
            raise ValueError("unknown text")
    return head.group(1) == "true", items, begun


def _repeats_findings(raw, second, transcript):
    """True when the well-formed reply `second` holds every quote of the unusable reply `raw` that matters: the same words
    at the same places, each matched to an evidence item of its own. A quote of `raw` that says yes, or shows no verdict
    while the reply answers yes, must come back with a yes. A quote that says no must come back too, with either verdict,
    so that it stays listed. A `yes` quote counts also when the reply answers no, and a quote with no verdict does not
    when it does. False when `raw` cannot be read in full, and when `second` finds none although `raw` does not clearly
    answer the same. An item that was begun but shows no word yet, and a reply of plain words without three words in a
    row from the transcript, only ask for one more item with a yes. Reasons are not compared, and text inside a reason
    is not searched for other contradictions."""
    if not raw.strip():
        return True
    try:
        found, items, begun = _read_first(raw)
    except (ValueError, RecursionError):
        return False
    said = lambda item: item.get("contradicts_claim")  # noqa: E731
    must_find = [i for i in items if said(i) is True or (found and said(i) is not False)]
    must_list = [i for i in items if said(i) is False]
    unknown = found and begun is not None  # an item was begun, and its verdict is not shown
    asks_yes = bool(must_find) or unknown or (found and not must_list)
    if not asks_yes and not must_list:
        return True
    tn, index = norm(transcript), CaptionIndex(transcript, segment_inventory(transcript))

    def place(item):
        """An item's words and every place they occur in its cited range; None when they are not verbatim there."""
        key = evidence_key(item.get("quote"), item.get("timestamp"), tn) if isinstance(item, dict) else None
        places = index.occurrences(item["quote"], item["timestamp"]) if key else []
        return (key, places) if places else None

    left = [(where, said(e)) for e in second.get("evidence") or [] if (where := place(e))]
    for wanted, group in ((True, must_find), (None, must_list)):
        for item in group:
            where = place(item)
            hit = next((n for n, (w, v) in enumerate(left) if w == where and (wanted is None or v is True)), None)
            if where is None or hit is None:
                return False
            del left[hit]
    if not unknown:
        return not (asks_yes and not must_find) or any(v is True for _, v in left)
    (words, whole), spoken = begun, " ".join(index.tokens)
    if not words:
        plain = [] if "{" in raw else squash(norm(raw)).split()  # plain words may still repeat a caption
        return (any(v is True for _, v in left)
                and not any(" ".join(plain[n:n + 3]) in spoken for n in range(len(plain) - 2)))
    if whole:  # its time is not known, so the words must occur only once
        return len(index.occurrences(words, None)) == 1 and any(key[0] == words and v is True for (key, _), v in left)
    return spoken.count(words) == 1 and any(key[0].startswith(words) and v is True for (key, _), v in left)


def _valid_outcome(outcome, tn, transcript_sha):
    """A cached contradiction outcome is trusted only if it is well formed, covers this exact transcript and
    its cited evidence is still verbatim transcript text with a usable reason and a boolean verdict, and its answer is
    yes exactly when one quote says yes. An outcome stored without verdicts is never reused (story 3.20)."""
    if not isinstance(outcome, dict) or not isinstance(outcome.get("contradicts"), bool):
        return False
    if outcome.get("scope") != "whole-transcript" or outcome.get("transcript_sha256") != transcript_sha:
        return False
    evidence = outcome.get("evidence")
    if not isinstance(evidence, list) or any(
            not isinstance(e, dict) or evidence_key(e.get("quote"), e.get("timestamp"), tn) is None
            or not _usable_reason(e.get("reason")) or not isinstance(e.get("contradicts_claim"), bool)
            for e in evidence):
        return False
    return outcome["contradicts"] == any(e["contradicts_claim"] for e in evidence)


def _evidence_problem(says_contradiction, listed, tn):
    """Why a checker's answer for one entry blocks it, or None. Every cited quote must be verbatim at its time, carry a
    boolean verdict and a usable reason, and the answer must agree with the verdicts: it says no contradiction only when
    no quote says yes. Nothing is narrowed: one bad quote blocks the entry, whatever the others say or the answer is."""
    lead = "contradiction reported and " if says_contradiction else "no contradiction reported, but "
    cited = [e for e in listed if isinstance(e, dict) and evidence_key(e.get("quote"), e.get("timestamp"), tn) is not None]
    if says_contradiction and not cited:
        return "contradiction reported without verbatim transcript evidence"
    if len(cited) != len(listed):
        return (f"{lead}{len(listed) - len(cited)} of {len(listed)} cited items are not verbatim transcript text at "
                "their timestamp; the entry is blocked, not narrowed")
    bad = [e for e in cited if not isinstance(e.get("contradicts_claim"), bool)]
    if bad:
        return (f"{lead}{len(bad)} of {len(cited)} cited items lack a verdict contradicts_claim that is true or false; "
                "the entry is blocked, not narrowed")
    said_yes = [e for e in cited if e["contradicts_claim"]]
    if said_yes and not says_contradiction:
        return (f"the reply says there is no contradiction, but {len(said_yes)} of {len(cited)} cited items say the "
                "quote contradicts the claim; the entry is blocked")
    bad = [e for e in cited if not _usable_reason(e.get("reason"))]
    if bad:
        return (f"{lead}{len(bad)} of {len(cited)} cited items lack a usable reason (one line of text saying what in the "
                "quote contradicts the claim, or why it does not); the entry is blocked, not narrowed")
    return None


def _found(source, quote, timestamp, finding=None, reason=None):
    """One contradiction finding. The ordinary review words its objection in `finding`, the contradiction check in
    `reason`; each is kept exactly as the model stated it."""
    item = {"source": source, "quote": quote, "timestamp": timestamp}
    if finding:
        item["finding"] = finding
    if reason:
        item["reason"] = reason
    return item


REVIEW_NOTES = {  # why a claim still fails, by the format of the contradiction review in its ledger entry
    None: "no owner review of this contradiction is recorded in the ledger entry",
    "old": ("the owner review in the ledger entry lacks the fields term and captions, so it covers no finding; it needs "
            "a new review"),
    "captions": ("a contradiction here is new or different from the one the owner reviewed, or its quote cannot be matched; "
                 "`unreviewed` on each finding says why")}


def _match_review(found, entry, index, segments, tn):
    """`found` with `named_captions` (the reviewed captions its quote holds) when the entry's contradiction review covers
    it, else with the reason it is `unreviewed`. A quote that occurs more than once in its cited range is covered only
    when EVERY occurrence is: nobody knows which one the model meant, so one place never borrows another's review."""
    def no(reason):
        return {**found, "unreviewed": reason}
    if entry["review_format"] != "captions":
        return no(REVIEW_NOTES[entry["review_format"]])
    if evidence_key(found["quote"], found["timestamp"], tn) is None:
        return no("the quote is not verbatim transcript text at its timestamp")
    places = index.occurrences(found["quote"], found["timestamp"])
    if not places:
        return no("the quote does not match whole words at its timestamp")
    held = set()
    for words in places:
        named = {sid for sid in entry["named_captions"] if len(words.get(sid, [])) == index.size[sid]}
        if not named:
            return no("the quote does not hold a caption the owner named in full"
                      + (" at every place it occurs in the cited range" if len(places) > 1 else ""))
        starts = [segments[sid]["start"] for sid in words]
        span = max(starts) - min(starts)
        if span > REVIEW_QUOTE_LIMIT_SECONDS:
            return no(f"the quote spans {span} s, over the {REVIEW_QUOTE_LIMIT_SECONDS} s limit")
        held |= named
    return {**found, "named_captions": sorted(held)}


def check_asserted(entries, transcript, checker, rules_hash, baseline=None, ordinary=None):
    """Run (or verifiably reuse) the contradiction check for each valid entry and merge it with any
    contradiction the ordinary review reported for that claim (`ordinary`: claim id -> raw review items).
    A contradiction blocks and cites its quote and timestamp. The claim becomes owner_asserted only when the
    contradiction review in its own ledger entry, approved by the owner, covers every finding (`_match_review`).
    Each quote carries its own verdict (story 3.20): only a quote whose verdict is yes is a finding, and every quote whose
    verdict is no is returned as a dismissed quote {claim_id, ledger_ref, quote, timestamp, reason}, last in the result."""
    tn = norm(transcript)
    segments = segment_inventory(transcript)
    index = CaptionIndex(transcript, segments)
    transcript_sha = sha256_bytes(transcript.encode("utf-8"))
    old = (baseline or {}).get("contradiction", {})
    old = old if isinstance(old, dict) else {}
    asserted, contradictions, overrides, dismissed, cache = [], [], [], [], {}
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
            if data.get("evidence") is not None and not isinstance(data.get("evidence"), list):
                errors.append({"ref": ref, "error": "contradiction evidence is not a list; cannot qualify"})
                continue
            listed = data.get("evidence") or []
            problem = _evidence_problem(data["contradicts"], listed, tn)
            if problem:
                errors.append({"ref": ref, "error": problem})
                continue
            outcome = {"contradicts": any(e["contradicts_claim"] for e in listed), "evidence": list(listed),
                       "scope": "whole-transcript", "transcript_sha256": transcript_sha}
            was_reused = False
        cache[key] = outcome
        (reused if was_reused else checked).append(ref)
        found = [_found("contradiction-check", e["quote"], e["timestamp"], reason=e["reason"])
                 for e in outcome["evidence"] if e["contradicts_claim"]]
        dismissed += [{"claim_id": claim["id"], "ledger_ref": ref, "quote": e["quote"], "timestamp": e["timestamp"],
                       "reason": e["reason"]} for e in outcome["evidence"] if not e["contradicts_claim"]]
        for raw in (ordinary or {}).get(claim["id"], []):
            if raw.get("contradicts"):
                found.append(_found("ordinary-review", raw.get("quote"), raw.get("timestamp"), raw.get("finding")))
        row = {"claim_id": claim["id"], "claim": claim["claim"], "ledger_ref": ref,
               "basis": entry["rationale"]["basis"], "anchor": entry["anchor"],
               "rationale": entry["rationale"]["text"], "approved_at": entry["approval"]["approved_at"],
               "transcript_ref": entry["transcript_ref"], "partial": item["partial"]}
        if not found:
            asserted.append(row)
            continue
        evidence = [_match_review(f, item, index, segments, tn) for f in found]
        if all(e.get("named_captions") for e in evidence):
            record = {**row, "evidence": evidence, "review_approved_at": item["review_approval"]["approved_at"]}
            overrides.append(record)
            asserted.append({**row, "overridden_contradictions": evidence})
        else:
            contradictions.append({**row, "evidence": evidence, "note": REVIEW_NOTES[item["review_format"]]})
    if errors:
        raise OwnerGateError(errors)
    return (asserted, contradictions, overrides, {"checked": checked, "reused": reused, "invalidated": invalidated}, cache,
            dismissed)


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
        elif rng[1] - rng[0] > MAX_DECIDED_SECONDS:
            problems.append(f"range is {rng[1] - rng[0]} s long, over the {MAX_DECIDED_SECONDS} s maximum; "
                            "split it into shorter ranges")
        allowed = DISPOSITIONS
        if "kind" in d:
            allowed = MODEL_DISPOSITIONS
            if d["kind"] != MODEL_KIND:
                problems.append(f"kind must be {MODEL_KIND!r} or be absent (got {d['kind']!r})")
        if not isinstance(d.get("disposition"), str) or d["disposition"] not in allowed:
            problems.append(f"disposition must be one of {sorted(allowed)}")
        for key in ("source", "rationale"):
            if not is_text(d.get(key)):
                problems.append(f"missing {key} (a non-empty string)")
        if not is_calendar_date(d.get("date")):
            problems.append("missing or invalid date (a calendar date, YYYY-MM-DD)")
        # `reviewed` needs the summary it was made against. A `to-add` may lack one (it then blocks until replaced),
        # but a hash that is present must be readable, or it would silently release the `to-add`.
        if d.get("disposition") == "reviewed" or (d.get("disposition") == "to-add" and "summary_sha256" in d):
            bound = d.get("summary_sha256")
            if not isinstance(bound, str) or not re.fullmatch(r"[0-9a-f]{64}", bound):
                problems.append("summary_sha256 must be the SHA-256 of the summary.md the decision was made against "
                                "(64 lowercase hex characters)")
        if d.get("disposition") == "summarised-by":
            names, hashes = d.get("claims"), d.get("claim_hashes")
            if (not isinstance(names, list) or not names
                    or any(not isinstance(n, str) or not n.strip() for n in names) or len(set(names)) != len(names)):
                problems.append("summarised-by needs claims (a non-empty list of distinct claim IDs)")
            elif (not isinstance(hashes, dict) or set(hashes) != set(names)
                  or any(not re.fullmatch(r"[0-9a-f]{64}", str(h)) for h in hashes.values())):
                problems.append("summarised-by needs claim_hashes: the SHA-256 of the text of every named claim")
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


def decisions_snapshot(data):
    """What a decisions file held, so a later step can tell new entries from changed ones: the id and hash of every raw
    entry in order, and one hash over the other top-level keys. No file is the same as `{}`."""
    return {"entries": [{"id": d["id"], "sha256": sha256_json(d)} for d in data.get("decisions") or []],
            "rest_sha256": sha256_json({k: v for k, v in data.items() if k != "decisions"})}


def check_summarised_by(decisions, gate_claims):
    """A `summarised-by` decision stands only while every claim it names exists, its text hash is unchanged and it is
    not failing. Otherwise the gate blocks and names the decision (the owner re-decides; nothing is dropped)."""
    by_id = {c["id"]: c for c in gate_claims}
    errors = []
    for d in decisions:
        if d["disposition"] != "summarised-by":
            continue
        for cid in d["claims"]:
            claim = by_id.get(cid)
            if claim is None:
                errors.append({"ref": d["id"], "error": f"summarised-by names claim {cid}, which does not exist"})
            elif claim_hash(claim) != d["claim_hashes"][cid]:
                errors.append({"ref": d["id"], "error": f"summarised-by names claim {cid}, whose text changed since "
                                                        "the decision (its text hash differs)"})
            elif claim["status"] not in ("pass", "owner_asserted"):
                errors.append({"ref": d["id"], "error": f"summarised-by names claim {cid}, which is failing "
                                                        f"(status {claim['status']})"})
    if errors:
        raise OwnerGateError(errors)


def _to_add_binds(decision, summary_sha):
    """A `to-add` blocks by itself while the summary is the one it was recorded against: nothing can have been added
    to a summary that did not change. One that records no summary hash (or a caller that knows none) always binds."""
    recorded = decision.get("summary_sha256")
    return recorded is None or summary_sha is None or recorded == summary_sha


def reconcile(gaps, decisions, content=None, summary_sha=None):
    """Match computed gaps to decisions by time overlap only (never topic or claim ID).
    `content(lo, hi)` returns the caption lines of a range so decided gaps can be read. `summary_sha` is the SHA-256 of
    the summary under review: a `reviewed` decision applies only to it and a `to-add` blocks while it is unchanged.
    Every decided, to-add, conflict and changed-evidence range comes from the decision ranges alone, so two runs that
    pick different quotes report the same ones; only `pending`, `unmatched`, `unused_decisions` and
    `covered_without_mapping` depend on the gaps."""
    content = content or (lambda lo, hi: [])
    report = {"pending": [], "decided": [], "unmatched": [], "conflicts": [], "to_add": [], "to_add_released": [],
              "covered_without_mapping": [], "changed_evidence": [], "not_applied": [], "unused_decisions": [],
              "accepted_ranges": [], "summarised": [], "summarised_ranges": []}
    live = []
    for d in decisions:
        span = fmt([d["interval"]])
        if not d["evidence_current"]:
            report["changed_evidence"].append({"decision": d["id"], "range": span,
                                               "note": "transcript evidence changed since the decision; not applied"})
        elif d["disposition"] == "reviewed" and d["summary_sha256"] != summary_sha:
            report["not_applied"].append({"decision": d["id"], "range": span,
                                          "note": "reviewed against another summary; not applied"})
        else:
            live.append(d)
    conflict = []
    for i, d1 in enumerate(live):
        for d2 in live[i + 1:]:
            both = intersect([d1["interval"]], [d2["interval"]])
            if d1["disposition"] != d2["disposition"] and both:
                conflict = merge(conflict + both)
                report["conflicts"].append({"range": fmt(both), "decisions": [d1["id"], d2["id"]],
                                            "dispositions": [d1["disposition"], d2["disposition"]]})

    def standing(*dispositions):
        return subtract([d["interval"] for d in live if d["disposition"] in dispositions], conflict)

    accepted, summarised = standing(*ACCEPTING), standing("summarised-by")
    settled = merge(accepted + summarised)
    touched = merge([d["interval"] for d in decisions
                     if not d["evidence_current"]] + [d["interval"] for d in live])
    covered_mark = merge([d["interval"] for d in live if d["disposition"] == "covered"])
    for gap in gaps:
        g = [gap]
        if marked := intersect(g, covered_mark):
            report["covered_without_mapping"].append({"range": fmt(marked),
                                                      "note": "no valid coverage mapping; covered is not accepted"})
        report["unmatched"] += fmt(subtract(g, touched))
        report["pending"] += fmt(subtract(g, settled))
    for d in live:
        kind, shown = d["disposition"], subtract([d["interval"]], conflict)
        if kind == "to-add":
            row = {"decision": d["id"], "range": fmt([d["interval"]])}
            if _to_add_binds(d, summary_sha):
                row["note"] = ("records no summary_sha256; blocks until the owner replaces the entry"
                               if d.get("summary_sha256") is None else "blocks while the summary is unchanged")
                report["to_add"].append(row)
            else:
                row["note"] = "the summary changed since the decision; coverage decides its captions"
                report["to_add_released"].append(row)
        elif kind in ACCEPTING and shown:
            report["decided"].append({"decision": d["id"], "disposition": kind, "range": fmt(shown),
                                      "source": d["source"], "rationale": d["rationale"], "date": d["date"],
                                      "content": [line for a, b in shown for line in content(a, b)]})
        elif kind == "summarised-by" and shown:
            report["summarised"].append({"decision": d["id"], "range": fmt(shown), "claims": d["claims"],
                                         "claim_hashes": d["claim_hashes"], "source": d["source"],
                                         "rationale": d["rationale"], "date": d["date"],
                                         "content": [line for a, b in shown for line in content(a, b)]})
    report["unused_decisions"] = sorted(d["id"] for d in decisions if d["evidence_current"]
                                        and not intersect(gaps, [d["interval"]]))
    report["accepted_ranges"] = fmt(accepted)  # merged decision ranges, whatever this run's gaps are
    report["summarised_ranges"] = fmt(summarised)  # covered by named claims; never an accepted omission
    # Unused current decisions are listed, not blocking (owner, 2026-11-28); conflicts and binding to-adds block even
    # when this run's quotes cover their captions (story 3.5).
    report["blocking"] = bool(report["pending"] or report["changed_evidence"] or report["conflicts"]
                              or report["to_add"])
    return report


# ---------------------------------------------------------------- 4b. model-omission decisions

def _contains(interval, timestamp):
    """True when the half-open decided `interval` wholly contains an omission's closed timestamp."""
    found = _evidence_interval(timestamp)
    return found is not None and interval[0] <= found[0] and found[1] <= interval[1]


def quote_locations(quote, transcript):
    """Every place `quote` occurs, as the closed timestamps fidelity.resolve_quote returns (same joined captions, same
    squashed substring match), in transcript order and without repeats. resolve_quote itself gives only one of them."""
    needle = squash(norm(quote)) if isinstance(quote, str) else ""
    if not needle:
        return []
    joined, spans = "", []
    for line in norm(transcript).splitlines():
        parsed = TIMESTAMP_LINE.match(line.strip())
        if parsed:
            at = int(parsed.group(1)) * 3600 + int(parsed.group(2)) * 60 + int(parsed.group(3))
            text = squash(parsed.group(4))
            if joined:
                joined += " "
            spans.append((len(joined), len(joined) + len(text), at))
            joined += text
    out, pos = [], joined.find(needle)
    while pos != -1:
        times = [at for lo, hi, at in spans if lo < pos + len(needle) and hi > pos]
        if times:
            first, last = min(times), max(times)
            where = stamp(first) if first == last else f"{stamp(first)}-{stamp(last)}"
            if where not in out:
                out.append(where)
        pos = joined.find(needle, pos + 1)
    return out


def _location_status(rows, decisions, timestamp):
    """What the decisions say about one place in the transcript: `accepted`, or the status of an open omission there."""
    states = [row["state"] for row, d in zip(rows, decisions) if _contains(d["interval"], timestamp)]
    live = set(states) - {"changed-evidence"}
    if not states:
        return "undecided"
    if not live:
        return "changed-evidence"
    if len(live) > 1:
        return "conflicting-decisions"
    return {"accepted": "accepted", "to-add": "to-add", "resolved": "reported-after-to-add"}[live.pop()]


def _omission_status(rows, decisions, omission, transcript):
    """(status, other locations the owner must see) of one reported or carried omission. The reported timestamp is only
    the first place the quote occurs, so an omission is accepted only when every occurrence is accepted too."""
    reported = omission.get("timestamp")
    own = _location_status(rows, decisions, reported)
    found = quote_locations(omission.get("quote"), transcript)
    if not found:  # nowhere to be found: no decision can be known to contain it
        return ("undecided" if own in ("accepted", "reported-after-to-add") else own), []
    states = {where: _location_status(rows, decisions, where) for where in found}
    not_accepted = [where for where in found if states[where] != "accepted"]
    if own == "accepted":
        return ("ambiguous-location", not_accepted) if not_accepted else ("accepted", [])
    if own == "reported-after-to-add":
        bad = [where for where in not_accepted if states[where] != "reported-after-to-add"]
        return ("ambiguous-location", bad) if bad else (own, [])
    return own, [where for where in not_accepted if where != reported]


def reconcile_model_omissions(omissions, decisions, segments, covered, run, transcript, carried=(), summary_sha=None):
    """Match the audit's raw omissions, and the open omissions `carried` from earlier runs, to the owner's
    model-omission decisions by time containment only (never topic or quote wording). `covered` holds the captions that
    count as covered for a to-add; `run` names this run in the report.
    An omission is accepted only when every place its quote occurs lies inside current decisions that all say
    accepted-omitted. A to-add blocks, reported or not, while `summary_sha` is the summary it was recorded against (and
    always when it records none); after the summary changed, until all captions in its range are in `covered`. A
    decision whose evidence changed blocks. A carried omission is re-evaluated the same way and dropped when the decisions now
    accept it, or when it was stored as `to-add` and that to-add is now resolved (never once it was reported after a
    resolution: `after_resolution` keeps that fact across runs in which the to-add is unresolved again)."""
    rows = []
    for d in decisions:
        lo, hi = d["interval"]
        if not d["evidence_current"]:
            state = "changed-evidence"
        elif d["disposition"] == "accepted-omitted":
            state = "accepted"
        elif _to_add_binds(d, summary_sha):
            state = "to-add"
        else:
            inside = [sid for sid, s in segments.items() if s["start"] < hi and lo < s["end"]]
            state = "resolved" if inside and all(sid in covered for sid in inside) else "to-add"
        rows.append({"decision": d["id"], "range": fmt([(lo, hi)])[0], "disposition": d["disposition"], "state": state,
                     "source": d["source"], "reason": d["rationale"], "date": d["date"],
                     "reported": [], "reported_in": []})
    accepted, open_, needed = [], [], []
    identity = lambda o: (o.get("topic"), o.get("quote"), o.get("timestamp"))  # noqa: E731
    after = {identity(o) for o in carried if o.get("after_resolution") or o.get("status") == "reported-after-to-add"}

    def keep(o, status, others, was_carried):
        item = {"topic": o.get("topic"), "quote": o.get("quote"), "timestamp": o.get("timestamp"), "status": status}
        extra = {"other_locations": others} if others else {}
        if was_carried:
            extra["carried"] = True
        sticky = {"after_resolution": True} if status == "reported-after-to-add" or identity(o) in after else {}
        open_.append({**item, **extra, **sticky})
        needed.append({"range": o.get("timestamp"), "topic": o.get("topic"), "quote": o.get("quote"), "status": status,
                       **extra})

    for o in omissions:
        for row, d in zip(rows, decisions):
            if _contains(d["interval"], o.get("timestamp")):
                row["reported"].append({"topic": o.get("topic"), "timestamp": o.get("timestamp")})
                row["reported_in"] = [run]
        status, others = _omission_status(rows, decisions, o, transcript)
        if status == "accepted":
            accepted.append(dict(o))
        else:
            keep(o, status, others, False)
    seen = {identity(o) for o in omissions}
    for o in carried:
        if identity(o) in seen:
            continue
        seen.add(identity(o))
        status, others = _omission_status(rows, decisions, o, transcript)
        resolved_since = (status == "reported-after-to-add" and o.get("status") == "to-add"
                          and identity(o) not in after)
        if status != "accepted" and not resolved_since:
            keep(o, status, others, True)
    for row in rows:
        unreported = not any(n["status"] == row["state"] for n in needed for r in row["reported"]
                             if (n["range"], n["topic"]) == (r["timestamp"], r["topic"]))
        if row["state"] in ("to-add", "changed-evidence") and unreported:
            needed.append({"range": row["range"], "topic": None, "status": row["state"], "decision": row["decision"]})
    return {"decisions": rows, "accepted_omissions": accepted, "open": open_, "needed": needed,
            "accepted_ranges": [row["range"] for row in rows if row["state"] == "accepted"],
            "to_add": [row["range"] for row in rows if row["state"] == "to-add"],
            "changed_evidence": [row["range"] for row in rows if row["state"] == "changed-evidence"]}


def _open_omissions(gate):
    """The omissions still open in a gate result: every reported one that was not accepted, with its recorded status,
    plus the carried ones. In a result stored before story 3.4 every reported omission is open."""
    accepted = (gate.get("model_decisions") or {}).get("accepted_omissions") or []
    listed = gate.get("model_omissions_open") or []
    fresh = [o for o in listed if not o.get("carried")]
    out = []
    for raw in (gate.get("model_coverage") or {}).get("omissions") or []:
        if raw in accepted:
            continue
        out.append(next((o for o in fresh if all(o.get(k) == raw.get(k) for k in ("topic", "quote", "timestamp"))), raw))
    return out + [o for o in listed if o.get("carried")]


def _carried_omissions(previous, summary_sha, transcript_sha):
    """Omissions an earlier run on the same summary and transcript left open, whatever the decisions or ledger were.
    The caller re-evaluates them against the current decisions."""
    if not isinstance(previous, dict):
        return []
    was = _inputs(previous)
    if (was["summary_sha256"], was["transcript_sha256"]) != (summary_sha, transcript_sha):
        return []
    return [o for o in _open_omissions(previous) if isinstance(o, dict)]


def _model_pair_report(delta_gate, full_gate):
    """(what the owner must decide over both runs, every model-omission decision with the runs that reported it). An
    omission a run only carries is listed once, as run `earlier`, unless a run of the pair reported it itself."""
    needed, carried = [], []
    for name, gate in (("provisional", delta_gate), ("final", full_gate)):
        for item in gate.get("model_omissions_needed") or []:
            (carried if item.get("carried") else needed).append({**item, "run": name})
    listed = {(n.get("range"), n.get("topic")) for n in needed}
    for item in carried:
        if (item.get("range"), item.get("topic")) not in listed:
            listed.add((item.get("range"), item.get("topic")))
            needed.append({**item, "run": "earlier"})
    decisions = {}
    for name, gate in (("provisional", delta_gate), ("final", full_gate)):
        for row in (gate.get("model_decisions") or {}).get("decisions") or []:
            merged = decisions.setdefault(row["decision"], {**row, "state": {}, "reported": [], "reported_in": []})
            merged["state"][name] = row["state"]
            merged["reported"] += [{**r, "run": name} for r in row["reported"]]
            if row["reported"]:
                merged["reported_in"].append(name)
    return needed, list(decisions.values())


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
                        sorted(MODEL_DISPOSITIONS), _source_hash(), review_rules, checker_fp])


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
                     "window": row.get("window", []),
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
            if (same.get("segments") != row["segments"] or same.get("covered_words") != row.get("covered_words")
                    or same.get("window", []) != row.get("window", [])):
                plan["remapped"].append({"hash": h, "at": [row["section"], row["ordinal"]],
                                         "from": same.get("segments"), "to": row["segments"]})
                touched.update(same.get("segments") or [])
                touched.update(same.get("window") or [])
                touched.update(row["segments"])
                touched.update(row.get("window") or [])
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
    """An override shown in full: the claim, its ledger entry and the exact evidence the owner overrode."""
    return (row["claim_id"], row["ledger_ref"],
            sorted((str(e.get("quote")), str(e.get("timestamp"))) for e in row.get("evidence", [])))


def _unnamed_overrides(gate):
    """Overrides that are not reviewed contradictions: no evidence, or an evidence item that names no caption."""
    return [_override_key(r) for r in gate.get("overrides", [])
            if not r.get("evidence") or not all(e.get("named_captions") for e in r["evidence"])]


def _reviewed_contradictions(gate):
    """What two runs compare instead of quotes: {(claim id, ledger ref, named caption)}. A reviewed finding counts as
    reported also on a claim that another, unreviewed finding fails."""
    return {(r["claim_id"], r["ledger_ref"], sid) for r in [*gate.get("overrides", []), *gate.get("contradictions", [])]
            for e in r.get("evidence", []) for sid in e.get("named_captions") or []}


FINDING_KEYS = ("claim_id", "ledger_ref", "quote", "timestamp")


def finding_key(row):
    """Identity of one overridden finding, in `confirmation.overridden_findings` and in the owner's release record.
    `finding` is None when no ordinary review worded it, and `reason` when the contradiction check did not report it;
    every other field must be present. Both texts are compared as stored: this tells findings apart for the owner to
    read, and never decides whether a finding is reviewed."""
    return (*(row[k] for k in FINDING_KEYS), row.get("finding"), row.get("reason"))


def overridden_findings(*runs):
    """Every distinct finding the owner's reviews overrode in the named runs [(name, gate)], with the runs that reported
    it. The owner's release record is checked against this list, so it holds the findings of both runs."""
    out = []
    for name, gate in runs:
        for r in gate.get("overrides", []):
            for e in r.get("evidence", []):
                row = {"claim_id": r["claim_id"], "ledger_ref": r["ledger_ref"], "quote": e.get("quote"),
                       "timestamp": e.get("timestamp"), **{k: e[k] for k in ("finding", "reason") if e.get(k)}}
                known = next((o for o in out if finding_key(o) == finding_key(row)), None)
                if known is None:
                    out.append({**row, "named_captions": e.get("named_captions") or [], "reported_in": [name]})
                elif name not in known["reported_in"]:
                    known["reported_in"].append(name)
    return out


DISMISSED_KEYS = ("claim_id", "ledger_ref", "quote", "timestamp", "reason")


def dismissed_key(row):
    """Identity of one dismissed quote, in `confirmation.dismissed_quotes` and in the owner's release record: the claim,
    the ledger entry, the quote, its time and the model's reason, as stored."""
    return tuple(row[k] for k in DISMISSED_KEYS)


def dismissed_quotes(*runs):
    """Every distinct quote the contradiction check dismissed in the named runs [(name, gate)], with the runs that
    reported it. It is listed for the owner to read and is never compared between runs. The owner's release record is
    checked against this list, so it holds the dismissed quotes of both runs."""
    out = []
    for name, gate in runs:
        for row in gate.get("dismissed_quotes") or []:
            known = next((o for o in out if dismissed_key(o) == dismissed_key(row)), None)
            if known is None:
                out.append({**{k: row[k] for k in DISMISSED_KEYS}, "reported_in": [name]})
            elif name not in known["reported_in"]:
                known["reported_in"].append(name)
    return out


def _inputs(gate):
    """The four input hashes a gate result binds to (never the model's wording)."""
    binding = gate.get("binding") or {}
    return {k: binding.get(k) for k in INPUT_KEYS}


def _overlap_equal(xs, ys):
    """True when two lists of time ranges ("HH:MM:SS-HH:MM:SS", or None) match by time overlap in both directions:
    every range of each list overlaps some range of the other. Only the place in the transcript is compared."""
    def hit(a, b):
        ra, rb = parse_range(a) if isinstance(a, str) else None, parse_range(b) if isinstance(b, str) else None
        if ra is None or rb is None:
            return a == b
        return ra[0] < rb[1] and rb[0] < ra[1]
    return (all(any(hit(x, y) for y in ys) for x in xs) and all(any(hit(y, x) for x in xs) for y in ys))


def _undecided(gate):
    """What is still undecided after the owner's decisions: pending, conflicting, to-add and changed-evidence ranges."""
    gaps, model = gate.get("gaps") or {}, gate.get("model_decisions") or {}
    return {"pending": gaps.get("pending"),
            "conflicts": [c.get("range") for c in gaps.get("conflicts") or []],
            "to_add": [c.get("range") for c in gaps.get("to_add") or []],
            "changed_evidence": [c.get("range") for c in gaps.get("changed_evidence") or []],
            "model_to_add": model.get("to_add") or [], "model_changed_evidence": model.get("changed_evidence") or []}


def _claim_by_id(gate):
    return {c.get("id"): c for c in gate.get("claims", []) if isinstance(c, dict)}


OWNER_CHOICES = ("fix", "annotate", "accept")


def owner_decisions_needed(*runs):
    """The owner-decision list over one or two named runs [(name, gate)]: every claim that is not owner-asserted and
    whose transcript match fails in any run, or on whose status the runs disagree, and every owner-asserted claim
    whose contradiction the owner has not reviewed. The choices: fix (change the summary), annotate (a dated ledger
    entry) or accept (a dated ledger entry; owner decision 2026-12-08)."""
    maps = [(name, _claim_by_id(g)) for name, g in runs]
    out = []
    for cid in sorted({cid for _, m in maps for cid in m}):
        rows = [(name, m[cid]) for name, m in maps if cid in m]
        statuses = {name: row.get("status") for name, row in rows}
        failing = [n for n, row in rows if row.get("status") not in ("pass", "owner_asserted")]
        disagree = len(set(statuses.values())) > 1 or len(rows) != len(maps)
        if not failing and not disagree:
            continue
        shown = next(row for name, row in rows if name in failing) if failing else rows[0][1]
        contradicted = any(row.get("ledger_ref") and row.get("status") == "fail" for _, row in rows)
        out.append({"claim_id": cid, "claim_hash": claim_hash(shown), "claim": shown.get("claim"),
                    "statuses": statuses,
                    "reason": ("owner-asserted claim contradicted by the transcript and not reviewed in the ledger"
                               if contradicted else "the runs disagree on this claim" if disagree
                               else "transcript match fails"),
                    # The contradiction check words its objection in `reason`, the ordinary review in `finding`.
                    "findings": [i.get("reason") or i.get("finding") for i in (shown.get("issues") or [])[:3]
                                 if isinstance(i, dict)],
                    "choices": list(OWNER_CHOICES)})
    return out


def _informational(delta_gate, full_gate):
    """What differs only because the model chose other quotes, or because only one run reported a contradiction the
    owner has reviewed: reported, never compared."""
    out = []
    a, b = _claim_by_id(delta_gate), _claim_by_id(full_gate)
    wording = sorted(cid for cid in a.keys() & b.keys()
                     if _pairs(a[cid].get("evidence") or []) != _pairs(b[cid].get("evidence") or []))
    if wording:
        out.append({"field": "evidence_wording", "claims": wording})
    ca, cb = delta_gate.get("captions_covered") or [], full_gate.get("captions_covered") or []
    if ca != cb:
        out.append({"field": "captions_covered", "only_in_provisional": sorted(set(ca) - set(cb)),
                    "only_in_final": sorted(set(cb) - set(ca))})
    ga, gb = (delta_gate.get("gaps") or {}).get("computed"), (full_gate.get("gaps") or {}).get("computed")
    if ga != gb:
        out.append({"field": "computed_gaps", "provisional_ranges": len(ga or []), "final_ranges": len(gb or [])})
    ra, rb = _reviewed_contradictions(delta_gate), _reviewed_contradictions(full_gate)
    if ra != rb:
        shown = lambda keys: [dict(zip(("claim_id", "ledger_ref", "named_caption"), k)) for k in sorted(keys)]  # noqa: E731
        out.append({"field": "reviewed_contradictions", "only_in_provisional": shown(ra - rb),
                    "only_in_final": shown(rb - ra)})
    return out


def pending_captions_needed(*runs):
    """Every pending caption range of one or two named runs [(name, gate)], each with the runs that leave it pending
    (story 3.6, owner decision 2026-12-19). A caption is pending when no live decision settles it and the run's quotes
    do not cover it (`gaps.pending`). Two runs that agree on a pending caption still leave it pending, so any entry
    here stops a pair from confirming; it never changes a run's verdict.

    Rows are split at every range boundary of either run (decision inbox D-009, option a), so each row is a maximal
    range whose `pending_in` is exact for every caption in it: runs that merge touching captions (1 s apart) into
    differently shaped gaps never list one caption in two rows that each name one run. A range that does not parse
    keeps an exact-string row, so it is never dropped."""
    order = list(dict.fromkeys(name for name, _ in runs))
    spans, out = {}, {}
    for name, gate in runs:
        for r in (gate.get("gaps") or {}).get("pending") or []:
            interval = parse_range(r)
            if interval:
                spans.setdefault(name, []).append(interval)
            elif name not in out.setdefault(r, []):
                out[r].append(name)
    bounds = sorted({x for intervals in spans.values() for interval in intervals for x in interval})
    rows = []
    for lo, hi in zip(bounds, bounds[1:]):
        names = [n for n in order if any(a <= lo and hi <= b for a, b in spans.get(n, []))]
        if not names:
            continue
        if rows and rows[-1][1] == lo and rows[-1][2] == names:
            rows[-1][1] = hi
        else:
            rows.append([lo, hi, names])
    for lo, hi, names in rows:
        key = fmt([(lo, hi)])[0]
        out[key] = [n for n in order if n in names or n in out.get(key, [])]
    return [{"range": r, "pending_in": names} for r, names in sorted(out.items())]


def confirm_full(delta_gate, full_gate):
    """Compare the last provisional result with a full run (no reuse) over the same snapshot (owner decision
    2026-12-08). The runs are bound to the same summary, transcript, ledger and decisions SHA-256 and the same review
    rules hash (record.rules_hash; a mismatch reads unresolved under `rules_hash`), and every claim was
    compared with the transcript in both. These must agree exactly: plain verdict, coverage_complete, each claim's
    status, owner-asserted claims, material concerns, the model omissions the owner has not accepted (by time overlap),
    and the ranges still undecided. Contradictions the owner reviewed are compared by claim, ledger entry and named
    caption (story 3.16): one that only one run reported is an informational difference, because the owner has already
    settled it, and `overridden_findings` lists every one of either run for the release record. An override that names
    no caption was not reviewed that way and always reads unresolved under `overrides`. What depends only on the model's
    choice of quotes (evidence wording, caption IDs inside ranges both runs cover) is reported as
    informational_differences and never compared, and neither is which of the accepted model omissions a run happened
    to report. A disagreement reads unresolved; the claims that
    fail or on which the runs disagree are listed for the owner, as is every open model omission of either run (including
    one carried from an earlier run on the same summary and transcript), as is every caption either run leaves pending
    (story 3.6, `pending_captions_needed`), and the result confirms only when all three lists are empty. The full run stays
    bound to its own review inputs."""
    if full_gate.get("delta") is not None:
        raise ValueError("full confirmation must run without delta reuse")
    diffs = []

    def differ(field, a, b):
        diffs.append({"field": field, "delta": a, "full": b})

    # The delta's verdict carries a "provisional " label by design; compare the verdicts themselves.
    if plain_verdict(delta_gate.get("verdict")) != plain_verdict(full_gate.get("verdict")):
        differ("verdict", delta_gate.get("verdict"), full_gate.get("verdict"))
    if delta_gate.get("coverage_complete") != full_gate.get("coverage_complete"):
        differ("coverage_complete", delta_gate.get("coverage_complete"), full_gate.get("coverage_complete"))
    asserted = lambda g: [(r["claim_id"], r["ledger_ref"]) for r in g.get("owner_asserted", [])]  # noqa: E731
    if asserted(delta_gate) != asserted(full_gate):
        differ("owner_asserted", asserted(delta_gate), asserted(full_gate))
    if _unnamed_overrides(delta_gate) or _unnamed_overrides(full_gate):
        differ("overrides", _unnamed_overrides(delta_gate), _unnamed_overrides(full_gate))
    material = lambda g: [c.get("timestamp") for c in g.get("concerns") or [] if c.get("severity") == "material"]  # noqa: E731
    if not _overlap_equal(material(delta_gate), material(full_gate)):
        differ("material_concerns", material(delta_gate), material(full_gate))
    omissions = lambda g: [o.get("timestamp") for o in _open_omissions(g)]  # noqa: E731
    if not _overlap_equal(omissions(delta_gate), omissions(full_gate)):
        differ("model_omissions", omissions(delta_gate), omissions(full_gate))
    model_needed, model_decisions = _model_pair_report(delta_gate, full_gate)
    if _undecided(delta_gate) != _undecided(full_gate):
        differ("undecided_ranges", _undecided(delta_gate), _undecided(full_gate))
    statuses = lambda g: {cid: c.get("status") for cid, c in _claim_by_id(g).items()}  # noqa: E731
    if statuses(delta_gate) != statuses(full_gate):
        differ("claim_statuses", statuses(delta_gate), statuses(full_gate))
    binding = full_gate["binding"]
    if _inputs(delta_gate) != _inputs(full_gate):
        differ("binding", _inputs(delta_gate), _inputs(full_gate))
    # Requirement 1: the same review rules. A missing rules hash on either side is a difference, never skipped.
    rules = lambda g: (g.get("record") or {}).get("rules_hash")  # noqa: E731
    if not isinstance(rules(full_gate), str) or rules(delta_gate) != rules(full_gate):
        differ("rules_hash", rules(delta_gate), rules(full_gate))
    needed = owner_decisions_needed(("provisional", delta_gate), ("final", full_gate))
    pending = pending_captions_needed(("provisional", delta_gate), ("final", full_gate))
    return {"mode": "full-confirmation",
            "confirmed": not diffs and not needed and not model_needed and not pending, "unresolved": diffs,
            "informational_differences": _informational(delta_gate, full_gate),
            "overridden_findings": overridden_findings(("provisional", delta_gate), ("final", full_gate)),
            "dismissed_quotes": dismissed_quotes(("provisional", delta_gate), ("final", full_gate)),
            "owner_decisions_needed": needed, "model_omissions_needed": model_needed,
            "pending_captions_needed": pending,
            "model_omission_decisions": model_decisions, "binding": binding, "rules_hash": rules(full_gate)}


def finalize(full_gate, previous_gate):
    """Mark a full run as the final one and compare it with the last provisional result (E5). A final run stands only
    when a provisional run bound to the same four input hashes agrees with it. With no such provisional run it reads
    `unconfirmed` (not publishable); when the two disagree it reads `unresolved`; and a final run can never clear an
    `unresolved` result bound to the same inputs (a new pair, authorised by the owner, does; see apply). Claims that
    fail the transcript match, or on which the runs disagree, are listed in `owner_decisions_needed`, every caption
    either run leaves pending in `pending_captions_needed` (story 3.6), and the result does not confirm until both
    lists (and the model omissions the owner has not decided) are empty. A final result that is not compared with a
    bound provisional run (`unconfirmed`, or carrying an earlier `unresolved`) still lists its own pending captions in
    `pending_captions_needed`, with `pending_in` naming only `final`, so an absent key never stands for "none" (code
    review F2, owner-approved option a)."""
    full_gate["final"] = True
    full_gate["confirmation"] = None
    prior = previous_gate if isinstance(previous_gate, dict) else None
    bound = prior is not None and _inputs(prior) == _inputs(full_gate)
    if bound and prior.get("provisional"):
        full_gate["confirmation"] = confirm_full(prior, full_gate)
        full_gate["owner_decisions_needed"] = full_gate["confirmation"]["owner_decisions_needed"]
        full_gate["pending_captions_needed"] = full_gate["confirmation"]["pending_captions_needed"]
        for caveat in full_gate.get("caveats") or []:  # the final report names every run that reported a decision
            if caveat.get("kind") == "model-omission-decision":
                caveat["reported_in"] = next(row["reported_in"] for row in
                                             full_gate["confirmation"]["model_omission_decisions"]
                                             if row["decision"] == caveat["decision"])
        if prior.get("supersedes"):
            full_gate["supersedes"] = prior["supersedes"]  # the fresh pair keeps what it replaced on record
        if full_gate["confirmation"]["unresolved"]:
            full_gate["verdict"] = UNRESOLVED
            full_gate["unresolved"] = full_gate["confirmation"]["unresolved"]
    elif bound and prior.get("verdict") == UNRESOLVED:
        full_gate["verdict"] = UNRESOLVED
        full_gate["unresolved"] = prior.get("unresolved") or []
        full_gate["pending_captions_needed"] = pending_captions_needed(("final", full_gate))
        full_gate["confirmation_note"] = ("an unresolved result is not cleared by another final run, and a provisional "
                                          "run is skipped while it stands; only a change to an input (summary, "
                                          "transcript, ledger or decisions), a change to the review rules, or a new "
                                          "pair the owner authorises (--new-pair on the provisional run) clears it")
    else:
        full_gate["unconfirmed_verdict"] = full_gate["verdict"]
        full_gate["verdict"] = UNCONFIRMED
        full_gate["pending_captions_needed"] = pending_captions_needed(("final", full_gate))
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
        unused = set(gaps.get("unused_decisions") or [])  # decided ranges are listed whether or not a gap used them
        applied = [d for d in (gaps.get("decided") or []) + (gaps.get("summarised") or []) if d.get("decision") not in unused]
        return (bool(result.get("decisions_sha256")) and bool(applied)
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


def _caveats(recon, partial, overrides, model_audit, model, delta, transcript="", partly=(), defects=(), dismissed=()):
    """Everything a reader of the report should see next to the verdict, carried model omissions included."""
    out = [{"kind": "partial-annotation", "ledger_ref": r["ledger_ref"], "anchor": r["anchor"], "claim": r["claim"]}
           for r in partial]
    out += [{"kind": "overridden-contradiction", "ledger_ref": o["ledger_ref"], "claim_id": o["claim_id"],
             "evidence": o["evidence"]} for o in overrides]
    out += [{"kind": "dismissed-quote", **row} for row in dismissed]
    out += [{"kind": "model-coverage-omission", **o} for o in model["open"]]
    if not model_audit["coverage_complete"] and not model_audit["omissions"]:
        out.append({"kind": "model-coverage-omission", "note": "model coverage audit did not pass"})
    out += [{"kind": "model-omission-decision", **row} for row in model["decisions"]]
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
    out += [{"kind": "to-add-released", **c} for c in recon["to_add_released"]]
    out += [{"kind": "covered-without-mapping", **c} for c in recon["covered_without_mapping"]]
    out += [{"kind": "changed-evidence", **c} for c in recon["changed_evidence"]]
    out += [{"kind": "review-not-applied", **c} for c in recon["not_applied"]]
    out += [{"kind": "unused-decision", "decision": d} for d in recon["unused_decisions"]]
    out += list(defects)
    out += [{"kind": "reviewed-captions" if d["disposition"] == "reviewed" else "accepted-omission",
             "decision": d["decision"], "range": d["range"]} for d in recon["decided"]]
    if delta and delta["contradiction_checks"].get("invalidated"):
        out.append({"kind": "cached-outcome-rejected", "ledger_refs": delta["contradiction_checks"]["invalidated"]})
    return out


def _apply_decisions(facts, decisions, decisions_sha, snapshot, segments, transcript, summary_sha, carried, defects,
                     ordinary_verdict_fn):
    """The report keys that depend on the owner's decisions, computed from `facts`: the report keys that do not
    (`mapping`, `claims`, `concerns`, `model_coverage`, `owner_asserted`, `overrides`, `contradictions`, `delta`,
    `final`). `evaluate` calls it for a run and `_replay` for a stored result, so both follow the same rules."""
    mapping, gate_claims, concerns = facts["mapping"], facts["claims"], facts["concerns"]
    model_audit, asserted, final = facts["model_coverage"], facts["owner_asserted"], facts["final"]
    check_summarised_by(decisions, gate_claims)
    gaps = computed_gaps(segments, mapping)
    partly = partly_covered(segments, mapping, transcript)
    gap_decisions = [d for d in decisions if "kind" not in d]
    recon = reconcile(gaps, gap_decisions, lambda lo, hi: captions_in(transcript, lo, hi), summary_sha)
    recon["content"] = {r: captions_in(transcript, *parse_range(r)) for r in fmt(gaps)}
    basis = coverage_basis(segments, mapping)
    # A to-add caption counts as covered only when the full mapping covers it (there, a partial quote of any claim
    # refuses time-window coverage) AND the passing claims cover it on their own.
    passed_ids = {c["id"] for c in gate_claims if c["status"] == "pass"}
    passing = coverage_basis(segments, [row for row in mapping if row["claim_id"] in passed_ids])
    model = reconcile_model_omissions(model_audit["omissions"], [d for d in decisions if d.get("kind") == MODEL_KIND],
                                      segments, set(basis) & set(passing), "final" if final else "provisional",
                                      transcript, carried, summary_sha)
    segment_complete = not recon["blocking"]
    # An audit that did not pass is cleared only by deciding the omissions it names; one that names none stays open.
    model_decided = not model["needed"] and bool(model_audit["coverage_complete"] or model_audit["omissions"])
    coverage_complete = model_decided and segment_complete  # both must agree
    ordinary = [c for c in gate_claims if c["status"] != "owner_asserted"]
    base = _base_verdict(ordinary, len(asserted), concerns, coverage_complete, ordinary_verdict_fn)
    # The count comes from the decisions, not from what this run's audit reported, so both runs of a pair agree on it.
    accepted = len(merge([parse_range(r) for r in recon["accepted_ranges"] + model["accepted_ranges"]]))
    verdict = qualified_verdict(len(asserted), accepted) if base == "pass" and (asserted or accepted) else base
    if not final:
        verdict = PROVISIONAL + verdict  # only the final full run gives a verdict the queue could publish
    partial = [r for r in asserted + facts["contradictions"] if r["partial"]]  # also when the claim is blocked
    return {
        "decisions_sha256": decisions_sha, "decisions_snapshot": snapshot,
        "verdict": verdict, "coverage_complete": coverage_complete,
        "model_coverage_complete": model_audit["coverage_complete"], "segment_coverage_complete": segment_complete,
        "model_decisions": {k: v for k, v in model.items() if k not in ("needed", "open")},
        "model_omissions_open": model["open"], "model_omissions_needed": model["needed"],
        "gaps": {"computed": fmt(gaps), "partly_covered": partly, **recon},
        "captions_covered": list(basis), "coverage_basis": basis,
        "owner_decisions_needed": owner_decisions_needed(("run", {"claims": gate_claims})),
        "caveats": _caveats(recon, partial, facts["overrides"], model_audit, model, facts["delta"], transcript, partly,
                            defects, facts["dismissed_quotes"]),
    }


def evaluate(video_dir, summary_bytes, transcript, claims, aggregated, concerns, model_audit, ordinary_verdict_fn,
             checker=None, baseline=None, review_rules="", repo_root=None, ordinary_findings=None, final=False,
             transcript_bytes=None, previous=None):
    """Return the gate report (see keys below). Raises OwnerGateError on any blocking input defect.
    Every run without `final` is provisional (D2); a final run reuses nothing, whatever `baseline` says (D3).
    `model_audit` is the model coverage audit ({"coverage_complete", "omissions"}); it always applies, segment
    coverage is added on top. `ordinary_findings` maps claim id -> raw ordinary-review items (to see their
    contradictions). `transcript_bytes` are the raw file bytes (hashes bind them, CRLF included). `previous` is the
    stored owner_gate block: only its still-open model omissions are read from it, on a final run too."""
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
    decisions, decisions_sha, data = [], None, {}
    if decisions_path.is_file():
        data = load_json(decisions_path, "decisions")
        if data.get("decisions") != []:  # an empty decisions file changes nothing
            decisions_sha = sha256_bytes(decisions_path.read_bytes())
            decisions = validate_decisions(data, segments)
    if baseline is not None and (not isinstance(baseline, dict) or baseline.get("version") != 1):
        baseline = None
    asserted, contradictions, overrides, run, cache, dismissed = check_asserted(
        entries, transcript, checker, rules, baseline, ordinary_findings) if entries else (
        [], [], [], {"checked": [], "reused": [], "invalidated": []}, {}, [])
    asserted_ids = {r["claim_id"] for r in asserted}
    failed_ids = {r["claim_id"] for r in contradictions}
    ident = claim_rows(claims)
    reusable = reusable_rows(baseline, ident, claims, transcript_sha, rules)
    mapping = claim_mapping(claims, aggregated, transcript, segments, asserted_ids, reusable, failed_ids)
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
    facts = {
        "transcript_searched": {"sha256": transcript_sha, "scope": "whole-transcript"} if entries else None,
        "model_coverage": model_audit, "claims": gate_claims,
        "owner_asserted": asserted, "overrides": overrides, "contradictions": contradictions,
        "dismissed_quotes": dismissed, "segments": list(segments.values()), "mapping": mapping, "concerns": concerns,
        "limit_note": None if final else PROVISIONAL_LIMIT_NOTE,
        "delta": delta, "provisional": not final, "final": final, "record": record,
        "checker": checker_fingerprint(checker), "rules_version": RULES_VERSION,
        "binding": {"summary_sha256": summary_sha, "transcript_sha256": transcript_sha,
                    "ledger_sha256": ledger_sha, "decisions_sha256": decisions_sha,
                    "review_inputs_sha256": sha256_json([[c["id"], c["status"], c.get("evidence")] for c in aggregated]
                                                        + [rules, model_audit])},
    }
    decided = _apply_decisions(facts, decisions, decisions_sha, decisions_snapshot(data), segments, transcript,
                               summary_sha, _carried_omissions(previous, summary_sha, transcript_sha),
                               _asserted_defects(asserted, ordinary_findings), ordinary_verdict_fn)
    return {"ledger_sha256": ledger_sha, "git_commit": git_commit(repo_root or video_dir), **decided, **facts}


def preflight(video_dir, summary_bytes, transcript_bytes, claims, owner_markers=None):
    """Catch, before any paid model call, a claim that says the owner or a reviewer corrected it but has no ledger
    entry (an unledgered note fails run after run). Does nothing when the owner gate is not engaged. Raises
    OwnerGateError naming each such claim and its marker, and any defect of the ledger itself."""
    video_dir = Path(video_dir)
    if not engaged(video_dir):
        return
    markers = OWNER_MARKERS if owner_markers is None else owner_markers
    entries, errors = [], []
    ledger = video_dir / LEDGER_NAME
    if ledger.is_file():
        entries, errors = validate_ledger(load_json(ledger, "ledger"), summary_bytes, transcript_bytes, claims)
    ledgered = {item["claim"]["id"] for item in entries}
    for claim in claims:
        text = norm(claim["claim"]).casefold()
        marker = next((m for m in markers if norm(m).casefold() in text), None)
        if marker is not None and claim["id"] not in ledgered:
            errors.append({"ref": claim["id"], "error": (
                f"the claim holds the owner marker {marker!r} but has no ledger entry; add an annotations.json entry "
                "for it, or reword the claim, before any model call")})
    if errors:
        raise OwnerGateError(errors)


def apply(video_dir, summary_bytes, transcript, claims, aggregated, concerns, model_audit, ordinary_verdict_fn,
          checker=None, previous_gate=None, review_rules="", repo_root=None, ordinary_findings=None, final=False,
          transcript_bytes=None, new_pair=False):
    """Single entry point for review_summaries.py. Returns None when the video has no ledger and no
    decisions (the existing path stays untouched). `previous_gate` is the owner_gate block of the stored review:
    its record is the baseline of a provisional run (D3: trusted as committed; git history records edits); a final
    run reuses nothing and is compared with it, disagreement reading `unresolved`. `new_pair` is the owner's
    authority to start a fresh pair over an `unresolved` result on unchanged inputs: the provisional run reuses
    nothing, and its gate records what it supersedes (the old verdict, its `unresolved`, `owner_decisions_needed` and
    `pending_captions_needed` lists, and the SHA-256 of the old review.md)."""
    if new_pair and final:
        raise OwnerGateError([{"ref": "run", "error": "a new pair starts with a provisional run; --new-pair cannot "
                                                      "be combined with --final"}])
    if not engaged(video_dir):
        return None
    superseded = new_pair and isinstance(previous_gate, dict) and previous_gate.get("verdict") == UNRESOLVED
    baseline = (None if final or superseded or not isinstance(previous_gate, dict)
                else previous_gate.get("record"))
    gate = evaluate(video_dir, summary_bytes, transcript, claims, aggregated, concerns, model_audit,
                    ordinary_verdict_fn, checker, baseline, review_rules, repo_root, ordinary_findings, final,
                    transcript_bytes, previous_gate)
    if superseded and _inputs(previous_gate) == _inputs(gate):
        try:
            old_review = sha256_bytes((Path(video_dir) / "review.md").read_bytes())
        except OSError:
            old_review = None
        gate["supersedes"] = {"verdict": UNRESOLVED, "unresolved": previous_gate.get("unresolved") or [],
                              "owner_decisions_needed": previous_gate.get("owner_decisions_needed") or [],
                              "pending_captions_needed": previous_gate.get("pending_captions_needed") or [],
                              "review_sha256": old_review, "binding": _inputs(previous_gate)}
    return finalize(gate, previous_gate) if final else gate


def gate_in(review_bytes):
    """The owner_gate block of a stored review given as its file's bytes, or None."""
    try:
        gate = json.loads(review_bytes.decode("utf-8")).get("owner_gate")
    except (ValueError, AttributeError):
        return None
    return gate if isinstance(gate, dict) else None


def previous_gate(video_dir):
    """The owner_gate block of the stored review.md, or None."""
    try:
        return gate_in((Path(video_dir) / "review.md").read_bytes())
    except OSError:
        return None


def kept_provisional(video_dir, final_gate):
    """The provisional review that the stored final result `final_gate` was compared with, from the file kept beside it.
    Raises OwnerGateError unless that file is byte for byte the one whose SHA-256 the final result recorded."""
    def no(reason):
        return OwnerGateError([{"ref": PROVISIONAL_NAME, "error": reason}])
    try:
        data = (Path(video_dir) / PROVISIONAL_NAME).read_bytes()
    except OSError as exc:
        raise no(f"the provisional result of the pair cannot be read: {exc}") from exc
    if sha256_bytes(data) != final_gate.get("provisional_sha256"):
        raise no("the file is not the provisional result the final run was compared with (its SHA-256 differs)")
    if gate_in(data) is None:
        raise no("the file holds no owner_gate result")
    return json.loads(data.decode("utf-8"))


def current_review(video_dir, review_rules, checker, final=False, new_pair=False):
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
        if new_pair and not final and gate.get("verdict") == UNRESOLVED:
            return None  # the owner authorised a fresh pair: the unresolved result is not skipped
        return data
    except (OSError, ValueError, AttributeError, TypeError):
        return None


# ---------------------------------------------------------------- 7. decisions made after a pair (story 3.17)

# What `finalize` writes into a final result; taken out before a stored one is finalized again.
FINALIZED_KEYS = ("confirmation", "unresolved", "pending_captions_needed", "supersedes", "unconfirmed_verdict",
                  "confirmation_note")
INPUT_FILES = {"summary_sha256": "summary.md", "transcript_sha256": "transcript.md", "ledger_sha256": LEDGER_NAME}


def _replay(gate, decisions, decisions_sha, snapshot, segments, transcript, ordinary_verdict_fn, provisional=None):
    """A stored result recomputed under `decisions`, with no model call. With `provisional` (the other run's result under
    the same decisions) `gate` is a final result and is compared with it again. Under the decisions it was made with, a
    result reproduces itself exactly: its own open omissions stand in for the ones it carried, so `after_resolution`
    survives."""
    out = {k: v for k, v in gate.items() if provisional is None or k not in FINALIZED_KEYS}
    defects = [c for c in gate["caveats"] if c["kind"] == "asserted-claim-defect"]
    out.update(_apply_decisions(gate, decisions, decisions_sha, snapshot, segments, transcript,
                                gate["binding"]["summary_sha256"], gate["model_omissions_open"], defects,
                                ordinary_verdict_fn))
    out["segments"] = list(segments.values())
    out["binding"] = {**gate["binding"], "decisions_sha256": decisions_sha}
    return out if provisional is None else finalize(out, provisional)


def _differing_keys(a, b):
    """Top-level keys on which two results differ once written as JSON (so 1 is not true, and a tuple is a list)."""
    return sorted(k for k in a.keys() | b.keys() if k not in a or k not in b or sha256_json(a[k]) != sha256_json(b[k]))


def _stored_pair(video_dir):
    """(SHA-256 of review.md, final review, provisional review) of a stored pair that did not confirm."""
    def no(reason):
        return OwnerGateError([{"ref": "review.md", "error": reason}])
    try:
        data = (video_dir / "review.md").read_bytes()
    except OSError as exc:
        raise no(f"cannot read the stored final result: {exc}") from exc
    gate = gate_in(data)
    if gate is None:
        raise no("it holds no owner_gate result")
    if gate.get("provisional") or gate.get("final") is not True:
        raise no("it holds a provisional result; run the --final run first")
    confirmation = gate.get("confirmation")
    if not isinstance(confirmation, dict):
        raise no(f"the final result (verdict {gate.get('verdict')!r}) was not compared with a provisional run, so there "
                 "is no pair to decide; run a fresh pair")
    if confirmation.get("confirmed") is True:
        raise no(f"the pair is already confirmed (verdict {gate.get('verdict')!r}); there is nothing to decide")
    if not isinstance(gate.get("provisional_sha256"), str) or not isinstance(gate.get("decisions_snapshot"), dict):
        raise no("the pair was stored without its provisional result (before this step existed); run a fresh pair")
    return sha256_bytes(data), json.loads(data.decode("utf-8")), kept_provisional(video_dir, gate)


def _check_committed(video_dir, review_sha):
    """Raise unless the stored review.md (SHA-256 `review_sha`) is, byte for byte, the version committed at HEAD of the
    repository that holds the video folder (D-356): an edit that a replay cannot see must at least be in git history."""
    def no(reason):
        return OwnerGateError([{"ref": "review.md", "error": reason}])
    try:
        done = subprocess.run(["git", "cat-file", "blob", "HEAD:./review.md"], cwd=video_dir, capture_output=True)
    except OSError as exc:
        raise no(f"git cannot be run to compare it with the committed version: {exc}") from exc
    if done.returncode:
        said = " ".join(done.stderr.decode("utf-8", "replace").split())
        raise no(f"it has no version committed in git at HEAD ({said}); if it is the unedited result of the --final run, "
                 f"commit it with {PROVISIONAL_NAME}")
    if sha256_bytes(done.stdout) != review_sha:
        raise no("it differs from the version committed in git at HEAD; restore that version, or, if this is the unedited "
                 f"result of a newer --final run, commit it with {PROVISIONAL_NAME}")


def _new_entries(data, snapshot):
    """The raw entries of the decisions file `data` that the pair's file did not hold. Raises, naming the entry, unless
    every old entry is still there unchanged and in the same order and nothing else in the file changed."""
    raw, errors = data.get("decisions", []), []
    if not isinstance(raw, list):
        raise OwnerGateError([{"ref": "decisions", "error": "decisions must be a list"}])
    old = {e["id"]: e["sha256"] for e in snapshot["entries"]}
    added, kept = [], []
    for index, entry in enumerate(raw):
        ref = ref_for(entry, index, "decisions")
        if ref not in old:
            added.append(entry)
        elif ref in kept:
            errors.append({"ref": ref, "error": "duplicate decision id"})
        else:
            kept.append(ref)
            if sha256_json(entry) != old[ref]:
                errors.append({"ref": ref, "error": "this entry was edited since the pair"})
    errors += [{"ref": ref, "error": "this entry was removed since the pair"} for ref in old if ref not in kept]
    errors += [{"ref": was, "error": "this entry was moved: the old entries must keep their order"}
               for was, now in zip([ref for ref in old if ref in kept], kept) if was != now]
    if decisions_snapshot({**data, "decisions": []})["rest_sha256"] != snapshot["rest_sha256"]:
        others = sorted(k for k in data if k != "decisions")
        errors.append({"ref": "decisions", "error": "a top-level key other than `decisions` was added, removed or changed "
                                                    f"since the pair (the file now has: {', '.join(others) or 'none'})"})
    if errors:
        errors.append({"ref": "decisions", "error": "this step takes only new accepted-omitted model-omission entries; "
                                                    "restore the rest of the file, or run a fresh pair"})
        raise OwnerGateError(errors)
    if not added:
        raise OwnerGateError([{"ref": "decisions", "error": f"{DECISIONS_NAME} holds no new entry since the pair"}])
    return added


def _check_new_entries(added, gates, transcript):
    """Raise, naming the entry, unless every new (validated) decision accepts a model omission of the pair: it must
    contain, for some omission a run reported or carried, its timestamp or another place where its quote occurs."""
    errors = []
    for d in added:
        if d.get("kind") != MODEL_KIND:
            errors.append({"ref": d["id"], "error": "a new caption-gap entry cannot be applied to a stored pair; run a "
                                                    "fresh pair"})
        elif d["disposition"] != "accepted-omitted":
            errors.append({"ref": d["id"], "error": f"{d['disposition']} changes the summary, so it needs a new "
                                                    "candidate and a new pair"})
    if errors:
        raise OwnerGateError(errors)
    omissions = [o for gate in gates for o in gate["model_coverage"]["omissions"] + gate["model_omissions_open"]]
    places = {place for o in omissions for place in [o.get("timestamp"), *quote_locations(o.get("quote"), transcript)]}
    for d in added:
        if not any(_contains(d["interval"], place) for place in places):
            errors.append({"ref": d["id"], "error": f"range {d['range']} does not wholly contain any omission that the "
                                                    "pair reported or carried"})
    if errors:
        raise OwnerGateError(errors)


def _pair_blockers(provisional, final):
    """Why a pair does not confirm, one readable line per blocker."""
    confirmation, out = final["confirmation"], []
    for n in confirmation["model_omissions_needed"]:
        others = f"; also decide {', '.join(n['other_locations'])}" if n.get("other_locations") else ""
        out.append(f"omission {n['range']} ({n.get('topic') or n.get('decision')}), {n['run']} run: {n['status']}{others}")
    for n in confirmation["owner_decisions_needed"]:
        statuses = ", ".join(f"{run}: {status}" for run, status in n["statuses"].items())
        out.append(f"claim {n['claim_id']}: {n['reason']} ({statuses})")
    for n in confirmation["pending_captions_needed"]:
        out.append(f"pending captions {n['range']} ({' and '.join(n['pending_in'])} run)")
    for name, gate in (("provisional", provisional), ("final", final)):
        out += [f"material concern at {c.get('timestamp')}, {name} run: {c.get('finding')}"
                for c in gate["concerns"] if c.get("severity") == "material"]
        for kind in ("conflicts", "to_add", "changed_evidence"):
            out += [f"caption-gap decisions, {name} run: {kind.replace('_', '-')} at {', '.join(row['range'])}"
                    for row in gate["gaps"][kind]]
        audit = gate["model_coverage"]
        if not audit["coverage_complete"] and not audit["omissions"]:
            out.append(f"the coverage audit of the {name} run did not pass and names no omission to decide")
    if confirmation["unresolved"]:
        out.append("the runs disagree on " + ", ".join(d["field"] for d in confirmation["unresolved"]))
    return out or [f"the final verdict is {final['verdict']!r}"]


def decide_pair(video_dir, review_rules, checker, ordinary_verdict_fn):
    """Apply the owner's new `accepted-omitted` model-omission entries to the stored pair and compare it again. Returns
    the new content of review.md. It calls no model (`checker` is only fingerprinted) and never writes; any doubt raises
    OwnerGateError. The final result must be the one committed in git at HEAD. The pair must be stored under the same
    review rules and inputs, reproduce exactly from the decisions it was made with, and confirm with a verdict that is
    not `fail` once the new entries are applied."""
    try:
        return _decide_pair(Path(video_dir), review_rules, checker, ordinary_verdict_fn)
    except (OSError, ValueError, KeyError, TypeError, AttributeError, IndexError, StopIteration) as exc:
        raise OwnerGateError([{"ref": "pair", "error": "the stored pair or one of its inputs cannot be read "
                                                       f"({type(exc).__name__}: {exc})"}]) from exc


def _decide_pair(video_dir, review_rules, checker, ordinary_verdict_fn):
    review_sha, review, kept = _stored_pair(video_dir)
    _check_committed(video_dir, review_sha)
    final, provisional = review["owner_gate"], kept["owner_gate"]
    runs = ((PROVISIONAL_NAME, kept, provisional), ("review.md", review, final))

    rules = rules_hash(review_rules, checker_fingerprint(checker))
    if any(gate["record"]["rules_hash"] != rules for _, _, gate in runs):
        raise OwnerGateError([{"ref": "rules", "error": (
            "the review rules, the model or the gate code differ from the pair's. Pass the same --model and "
            "--max-retries as the two runs (they are part of the rules hash); if those match, run a fresh pair")}])
    summary_bytes, transcript_bytes = (video_dir / "summary.md").read_bytes(), (video_dir / "transcript.md").read_bytes()
    now = input_hashes(video_dir, summary_bytes, transcript_bytes)
    changed = [name for key, name in INPUT_FILES.items() if any(gate["binding"][key] != now[key] for _, _, gate in runs)]
    if changed:
        raise OwnerGateError([{"ref": name, "error": "it changed since the pair; run a fresh pair"} for name in changed])

    path = video_dir / DECISIONS_NAME
    data = load_json(path, "decisions") if path.is_file() else {}
    snapshot = final["decisions_snapshot"]
    if provisional["decisions_snapshot"] != snapshot:
        raise OwnerGateError([{"ref": "decisions", "error": "the two runs did not record the same decisions file; run a "
                                                            "fresh pair"}])
    added = _new_entries(data, snapshot)
    transcript = transcript_bytes.decode("utf-8")
    segments = segment_inventory(transcript)
    decisions = validate_decisions(data, segments)
    new_ids = {entry["id"] for entry in added}
    old_data = {**data, "decisions": [entry for entry in data["decisions"] if entry["id"] not in new_ids]}

    def replay(entries, sha, held):
        first = _replay(provisional, entries, sha, held, segments, transcript, ordinary_verdict_fn)
        return first, _replay(final, entries, sha, held, segments, transcript, ordinary_verdict_fn, first)

    before = final["binding"]["decisions_sha256"]
    again = replay([d for d in decisions if d["id"] not in new_ids], before, decisions_snapshot(old_data))
    for (name, stored, gate), result in zip(runs, again):
        # The top level of a review repeats these keys of its gate.
        shown = {"verdict": gate["verdict"], "claims": gate["claims"], "coverage_complete": gate["coverage_complete"],
                 "omissions": gate["model_coverage"]["omissions"], "concerns": gate["concerns"],
                 "summary_sha256": gate["binding"]["summary_sha256"]}
        differing = ([f"owner_gate.{key}" for key in _differing_keys(result, gate)]
                     + _differing_keys(shown, {key: stored[key] for key in shown}))
        if differing:
            raise OwnerGateError([{"ref": name, "error": (
                f"the stored result cannot be reproduced (it differs in {', '.join(differing)}), so it is not trusted; "
                "restore the file, or run a fresh pair")}])

    _check_new_entries([d for d in decisions if d["id"] in new_ids], (provisional, final), transcript)
    first, result = replay(decisions, now["decisions_sha256"], decisions_snapshot(data))
    # Two runs can agree on a `fail` (the same material concern), so `confirmed` alone is not enough here.
    if (result["confirmation"]["confirmed"] is not True or result["coverage_complete"] is not True
            or result["verdict"] in ("fail", UNRESOLVED)):
        raise OwnerGateError([{"ref": "still blocked", "error": line} for line in _pair_blockers(first, result)])
    result["decided_after_pair"] = {"decisions_sha256_before": before, "decisions_sha256_after": now["decisions_sha256"],
                                    "added": added, "final_review_sha256": review_sha}
    return {**review, "verdict": result["verdict"], "coverage_complete": result["coverage_complete"], "owner_gate": result}


# ---------------------------------------------------------------- 8. coverage sample of a long video (story 3.18)

SAMPLE_NAME = "sample-review.json"
LONG_VIDEO_SECONDS = 2 * 3600  # a video is long when its last caption starts after this second
SAMPLE_WINDOW_SECONDS = 60
SAMPLE_SIZE = 60
SAMPLE_NONE_MISSING = "no-important-omission"
SAMPLE_MISSED = "important-omission"
SAMPLE_RESULTS = (SAMPLE_NONE_MISSING, SAMPLE_MISSED)


def video_length(transcript):
    """Seconds from the start of the transcript to the start of its last caption that holds words (story 3.18,
    assumption accepted in D-312). The transcript hash binds it."""
    return max((at for at, _ in caption_lines(transcript)), default=0)


def is_long_video(transcript_bytes):
    """True for a video over 2 hours: exactly 2 hours is not long."""
    return video_length(transcript_bytes.decode("utf-8")) > LONG_VIDEO_SECONDS


def _window_order_key(transcript_sha, summary_sha, number):
    """The hash that orders the windows: SHA-256 of the text `<transcript sha256>:<summary sha256>:<window number>`
    (lower-case hex digests, decimal number, UTF-8), read as lower-case hex. Anyone can recompute it."""
    return sha256_bytes(f"{transcript_sha}:{summary_sha}:{number}".encode("utf-8"))


def sample_windows(summary_bytes, transcript_bytes):
    """The owner's coverage sample: the first SAMPLE_SIZE 60-second windows that hold at least one caption, ordered by
    `_window_order_key`. Window n spans second 60n (inclusive) to 60n+60 (exclusive) of the transcript. The same inputs
    always give the same list; another summary or transcript gives another order. Each window is {window, range,
    captions}; a transcript with fewer captioned windows gives all of them."""
    transcript = transcript_bytes.decode("utf-8")
    transcript_sha, summary_sha = sha256_bytes(transcript_bytes), sha256_bytes(summary_bytes)
    numbers = {at // SAMPLE_WINDOW_SECONDS for at, _ in caption_lines(transcript)}
    ordered = sorted(numbers, key=lambda n: _window_order_key(transcript_sha, summary_sha, n))[:SAMPLE_SIZE]
    return [{"window": n, "range": fmt([(n * SAMPLE_WINDOW_SECONDS, (n + 1) * SAMPLE_WINDOW_SECONDS)])[0],
             "captions": captions_in(transcript, n * SAMPLE_WINDOW_SECONDS, (n + 1) * SAMPLE_WINDOW_SECONDS)}
            for n in ordered]


def sample_review_problems(video_dir, summary_bytes, transcript_bytes):
    """Why the owner's signed sample review of a long video does not count; an empty list means it does. The review is
    `sample-review.json`: {summary_sha256, transcript_sha256, recorded_by: "owner", recorded_at: YYYY-MM-DD, windows:
    [{window, range, result}, ...]} where each result is SAMPLE_NONE_MISSING or SAMPLE_MISSED. It counts only when it is
    bound to the current summary and transcript hashes, lists exactly the computed windows in the computed order, is
    signed and dated by the owner, gives every window a result, and records no important omission. Fields other than
    these (captions, notes) are not compared."""
    try:
        review = json.loads((Path(video_dir) / SAMPLE_NAME).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return [f"no readable {SAMPLE_NAME}"]
    if not isinstance(review, dict):
        return [f"{SAMPLE_NAME} must be a JSON object"]
    problems = []
    if (review.get("summary_sha256") != sha256_bytes(summary_bytes)
            or review.get("transcript_sha256") != sha256_bytes(transcript_bytes)):
        problems.append("the sample review is bound to another summary or transcript")
    if review.get("recorded_by") != "owner" or not is_calendar_date(review.get("recorded_at")):
        problems.append("the sample review is not signed and dated by the owner")
    listed = review.get("windows")
    expected = [(w["window"], w["range"]) for w in sample_windows(summary_bytes, transcript_bytes)]
    rows = listed if isinstance(listed, list) else []
    if (not isinstance(listed, list) or any(not isinstance(w, dict) for w in rows)
            or [(w.get("window"), w.get("range")) for w in rows] != expected
            or any(type(w.get("window")) is not int for w in rows)):
        problems.append("the window list differs from the computed sample")
    else:
        if any(w.get("result") not in SAMPLE_RESULTS for w in rows):
            problems.append("a window has no result")
        if any(w.get("result") == SAMPLE_MISSED for w in rows):
            problems.append("the owner recorded an important omission; a new candidate needs its own sample review")
    return problems


def sample_satisfied(video_dir, summary_bytes, transcript_bytes):
    """True when the video is 2 hours or less (no sample review is needed), or its sample review counts. Raises
    ValueError when the transcript is not UTF-8."""
    return not is_long_video(transcript_bytes) or not sample_review_problems(video_dir, summary_bytes, transcript_bytes)


# ---------------------------------------------------------------- 9. open items of a provisional result (story 3.21)

def accepted_omission_key(row):
    """Identity of one accepted omission in `open_items` and in the owner's release record. The whole row is compared as
    the owner copies it, so a missing, extra, repeated or reworded row tells them apart."""
    keys = {"captions": ("decision", "disposition", "range", "rationale"),
            "model-decision": ("decision", "disposition", "range", "rationale"),
            "reported-omission": ("topic", "quote", "timestamp")}[row["kind"]]
    return json.dumps([row["kind"], *(row[k] for k in keys)], ensure_ascii=False)


def open_items(gate, review_claims=()):
    """Every item the owner must name to release a long video on a provisional result (story 3.21), computed from the
    stored result `gate` alone and never filled into a record by a tool: {"owner_asserted", "overridden_findings",
    "dismissed_quotes", "accepted_omissions"}. `review_claims` are the claims of the stored review.md.

    - owner_asserted: {claim_id, ledger_ref} of each owner-asserted claim.
    - overridden_findings: every distinct finding the owner's contradiction reviews overrode (`finding_key`), with its
      claim, ledger entry, quote, time and the finding or reason as stored, wherever the result carries it.
    - dismissed_quotes: every quote the contradiction check dismissed (`dismissed_key`).
    - accepted_omissions: each accepted caption decision {kind: "captions", decision, disposition, range (as stored, a
      list), rationale}; each accepted model-omission decision {kind: "model-decision", decision, disposition, range,
      rationale}; and each omission the audit reported that a decision accepted {kind: "reported-omission", topic,
      quote, timestamp}. Raises KeyError or TypeError on a malformed result."""
    finding_row = lambda r: {k: r[k] for k in (*FINDING_KEYS, "finding", "reason") if k in r}  # noqa: E731
    found = [finding_row(r) for r in overridden_findings(("provisional", gate))]
    present = {finding_key(r) for r in found}
    carried = [(r["claim_id"], r["ledger_ref"], r["overridden_contradictions"]) for r in gate["owner_asserted"]
               if "overridden_contradictions" in r]
    carried += [(c["id"], c["ledger_ref"], c["overridden_contradictions"]) for c in [*review_claims, *gate["claims"]]
                if "overridden_contradictions" in c]
    carried += [(c["claim_id"], c["ledger_ref"], c["evidence"]) for c in gate["caveats"]
                if c["kind"] == "overridden-contradiction"]
    for claim, ref, evidence in carried:
        for e in evidence:
            row = {"claim_id": claim, "ledger_ref": ref, "quote": e.get("quote"), "timestamp": e.get("timestamp"),
                   **{k: e[k] for k in ("finding", "reason") if e.get(k)}}
            if finding_key(row) not in present:
                present.add(finding_key(row))
                found.append(row)
    dismissed = [{k: r[k] for k in DISMISSED_KEYS} for r in dismissed_quotes(("provisional", gate))]
    shown = {dismissed_key(r) for r in dismissed}
    for c in gate["caveats"]:
        if c["kind"] == "dismissed-quote" and dismissed_key(c) not in shown:
            shown.add(dismissed_key(c))
            dismissed.append({k: c[k] for k in DISMISSED_KEYS})
    accepted = [{"kind": "captions", "decision": d["decision"], "disposition": d["disposition"], "range": d["range"],
                 "rationale": d["rationale"]} for d in gate["gaps"]["decided"]]
    accepted += [{"kind": "model-decision", "decision": d["decision"], "disposition": d["disposition"],
                  "range": d["range"], "rationale": d["reason"]}
                 for d in gate["model_decisions"]["decisions"] if d["state"] == "accepted"]
    accepted += [{"kind": "reported-omission", "topic": o.get("topic"), "quote": o.get("quote"),
                  "timestamp": o.get("timestamp")} for o in gate["model_decisions"]["accepted_omissions"]]
    return {"owner_asserted": [{"claim_id": r["claim_id"], "ledger_ref": r["ledger_ref"]}
                               for r in gate["owner_asserted"]],
            "overridden_findings": found, "dismissed_quotes": dismissed, "accepted_omissions": accepted}
