"""Shared queue/state helper: derive each video's state from files.

States (derived, never stored):
  pending      metadata.json exists, transcript.md does not
  transcribed  transcript.md exists, summary.md does not
  summarized   summary.md exists

Used by review_batch.py (entry 9) and the validator (entry 10).
Stdlib only.
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fidelity  # noqa: E402
import owner_gate  # noqa: E402
from hashing import sha256_file  # noqa: E402

PENDING = "pending"
TRANSCRIBED = "transcribed"
SUMMARIZED = "summarized"
REVIEW_PASS = "pass"
RELEASE_NAME = "owner-release.json"
PROVISIONAL_ROUTE = "long-video-provisional"  # the `route` of an owner release of a long video on a provisional pass
BASIS_PASS = "pass"
BASIS_CONFIRMED_RELEASE = "released by owner on a confirmed pair"
BASIS_PROVISIONAL_RELEASE = "released by owner on a provisional pass"
QUALIFIED = __import__("re").compile(r"pass with (\d+ owner-asserted claims( and \d+ accepted omissions?)?|\d+ accepted omissions?)")


def completed_review(video_dir):
    """Return a structurally valid review bound to the current summary, whatever its verdict."""
    video_dir = Path(video_dir)
    try:
        data = json.loads((video_dir / "review.md").read_text(encoding="utf-8"))
        if not isinstance(data, dict) or data.get("verdict") not in {"pass", "flag", "fail"}:
            return None
        digest = sha256_file(video_dir / "summary.md")
        if data.get("summary_sha256") != digest:
            return None
        claims, concerns = data.get("claims"), data.get("concerns")
        if not isinstance(claims, list) or not claims or not isinstance(concerns, list):
            return None
        if not isinstance(data.get("coverage_complete"), bool) or not isinstance(data.get("omissions"), list):
            return None
        transcript = (video_dir / "transcript.md").read_text(encoding="utf-8")
        expected = fidelity.extract_claims((video_dir / "summary.md").read_text(encoding="utf-8"))
        if [(c.get("id"), c.get("claim")) for c in claims if isinstance(c, dict)] != \
                [(c["id"], c["claim"]) for c in expected] or len(claims) != len(expected):
            return None  # every summary claim must be reviewed, no more and no fewer
        for claim in claims:
            if (claim.get("status") not in {"pass", "flag", "fail"}
                    or not isinstance(claim.get("supported"), bool)
                    or not isinstance(claim.get("attributed"), bool)
                    or not isinstance(claim.get("qualifications_preserved"), bool)
                    or not isinstance(claim.get("evidence"), list)
                    or not isinstance(claim.get("issues"), list)):
                return None
            for ev in claim["evidence"]:
                if (not isinstance(ev, dict)
                        or not fidelity.evidence_timestamp_matches(ev.get("quote"), ev.get("timestamp"), transcript)):
                    return None
        if any(not isinstance(c, dict) for c in concerns):
            return None
        return data
    except (OSError, ValueError, TypeError, AttributeError, KeyError):
        return None


def current_review(video_dir):
    """Return a strictly publication-eligible pass, or None."""
    video_dir = Path(video_dir)
    data = completed_review(video_dir)
    if not data or data.get("verdict") != REVIEW_PASS or data.get("coverage_complete") is not True or data.get("omissions") != []:
        return None
    try:
        transcript = (video_dir / "transcript.md").read_text(encoding="utf-8")
        expected = fidelity.extract_claims((video_dir / "summary.md").read_text(encoding="utf-8"))
        claims = data["claims"]
        if [(c.get("id"), c.get("claim")) for c in claims] != [(c["id"], c["claim"]) for c in expected]:
            return None
        if data.get("concerns") or any(c["status"] != "pass" or c.get("issues") for c in claims):
            return None
        for claim in claims:
            if (any(claim.get(k) is not True for k in ("supported", "attributed", "qualifications_preserved"))
                    or not claim["evidence"]):
                return None
            for ev in claim["evidence"]:
                if not fidelity.evidence_timestamp_matches(ev.get("quote"), ev.get("timestamp"), transcript):
                    return None
        return data
    except (OSError, ValueError, TypeError, AttributeError, KeyError):
        return None


def _overridden_findings_listed(release, review, gate, confirmation):
    """True when the release record lists exactly the overridden findings of the confirmed pair, and that stored list
    holds every one the final result itself still carries. Raises KeyError or TypeError on malformed rows."""
    stored, listed = confirmation.get("overridden_findings"), release.get("overridden_findings", [])
    if not isinstance(stored, list) or not isinstance(listed, list):
        return False  # a confirmation without the list never releases (an absent key is not an empty list)
    carried = [(r["claim_id"], r["ledger_ref"], r["evidence"]) for r in gate["overrides"]]
    carried += [(r["claim_id"], r["ledger_ref"], r["overridden_contradictions"]) for r in gate["owner_asserted"]
                if "overridden_contradictions" in r]
    carried += [(c["id"], c["ledger_ref"], c["overridden_contradictions"]) for c in review["claims"] + gate["claims"]
                if "overridden_contradictions" in c]
    carried += [(c["claim_id"], c["ledger_ref"], c["evidence"]) for c in gate["caveats"]
                if c["kind"] == "overridden-contradiction"]
    present = {owner_gate.finding_key({**e, "claim_id": claim, "ledger_ref": ref})
               for claim, ref, evidence in carried for e in evidence}
    # Sets, not sorted lists: `finding` can be None, which does not sort against text.
    known, named = {owner_gate.finding_key(r) for r in stored}, {owner_gate.finding_key(r) for r in listed}
    return present <= known and named == known and len(stored) == len(known) and len(listed) == len(named)


def _dismissed_quotes_listed(release, gate, confirmation):
    """True when the release record lists exactly the quotes the contradiction check dismissed in the confirmed pair
    (claim, ledger ref, quote, time, reason), none missing, extra, repeated or reworded, and that stored list holds
    every one the final result itself carries. The record may leave the key out only when the list is empty. Raises
    KeyError or TypeError on malformed rows."""
    stored, listed = confirmation.get("dismissed_quotes"), release.get("dismissed_quotes", [])
    if not isinstance(stored, list) or not isinstance(listed, list):
        return False  # a confirmation without the list never releases (an absent key is not an empty list)
    present = {owner_gate.dismissed_key(r) for r in [*gate["dismissed_quotes"],
                                                     *(c for c in gate["caveats"] if c["kind"] == "dismissed-quote")]}
    known, named = {owner_gate.dismissed_key(r) for r in stored}, {owner_gate.dismissed_key(r) for r in listed}
    return present <= known and named == known and len(stored) == len(known) and len(listed) == len(named)


def release_publishable(video_dir):
    """The owner-release path (story 3.3, req 8). True only for a final, confirmed qualified result ("pass with N
    owner-asserted claims and M accepted omissions") that the owner released in a dated `owner-release.json`
    naming the summary, transcript, ledger and decisions SHA-256, the exact verdict and every owner-asserted claim
    (ID and ledger ref). Every hash must match the current files and the stored review, and `decisions_sha256` must be
    written in the record (null when there is no decisions file, or its `decisions` list is empty). A claim whose
    ledger anchor covers only part of it also needs `"partial_seen": true` in its `owner_asserted` item. An
    owner-asserted claim counts
    on the owner's word whatever its basis, and its transcript support is not checked again (owner decision
    2026-12-06); every other claim still needs verbatim transcript evidence. A provisional, unconfirmed or
    unresolved result, a non-empty owner-decision list, a failing claim or a material concern is never released.
    When the pair overrode contradictions the owner had reviewed, the record's `overridden_findings` must list each one
    that either run reported (claim, ledger ref, quote, timestamp, finding text and the contradiction check's stated
    reason), none missing, extra or repeated, so the owner has read what was overridden (stories 3.16 and 3.19). It may
    be left out only when there are none. The same holds for its `dismissed_quotes`: the quotes whose own verdict said
    they do not contradict the claim (claim, ledger ref, quote, time and reason), none missing, extra, repeated or
    reworded (story 3.20).
    A video over 2 hours also needs the owner's signed sample review (owner_gate.sample_satisfied, story 3.18).
    The gate must carry the current owner_gate.RULES_VERSION, and its confirmation the same rules hash as its record.
    The plain-pass rule (current_review) is not touched by this function."""
    video_dir = Path(video_dir)
    try:
        release = json.loads((video_dir / RELEASE_NAME).read_text(encoding="utf-8"))
        review = json.loads((video_dir / "review.md").read_text(encoding="utf-8"))
        summary, transcript_bytes = (video_dir / "summary.md").read_bytes(), (video_dir / "transcript.md").read_bytes()
        if not isinstance(release, dict) or not isinstance(review, dict):
            return False
        if not owner_gate.sample_satisfied(video_dir, summary, transcript_bytes):
            return False  # a video over 2 hours also needs the owner's signed coverage sample (story 3.18)
        gate = review.get("owner_gate")
        if not isinstance(gate, dict) or not owner_gate.engaged(video_dir):
            return False
        verdict = gate.get("verdict")
        if (not isinstance(verdict, str) or verdict != review.get("verdict") or not QUALIFIED.fullmatch(verdict)
                or release.get("verdict") != verdict):
            return False
        if (release.get("recorded_by") != "owner" or not owner_gate.is_calendar_date(release.get("recorded_at"))):
            return False
        if "decisions_sha256" not in release:
            return False  # an omitted hash is not the same as "no decisions file" (null)
        current = owner_gate.input_hashes(video_dir, summary, transcript_bytes)
        binding = gate.get("binding") or {}
        for key, value in current.items():
            if release.get(key) != value or binding.get(key) != value:
                return False
        if review.get("summary_sha256") != current["summary_sha256"]:
            return False
        confirmation = gate.get("confirmation")
        gate_concerns = gate.get("concerns")
        if (not isinstance(confirmation, dict) or not isinstance(review.get("concerns"), list)
                or not isinstance(gate_concerns, list)
                or not all(isinstance(c, dict) for c in review["concerns"] + gate_concerns)
                or confirmation.get("unresolved") != []
                or not isinstance(gate.get("owner_decisions_needed"), list)
                or not isinstance(confirmation.get("owner_decisions_needed"), list)):
            return False  # the lists must be present (an absent key is not an empty list)
        rules = (gate.get("record") or {}).get("rules_hash")
        if (gate.get("rules_version") != owner_gate.RULES_VERSION or not isinstance(rules, str)
                or confirmation.get("rules_hash") != rules):
            return False  # produced and confirmed under the current gate rules version and one rules hash
        if (gate.get("final") is not True or gate.get("provisional") or not isinstance(confirmation, dict)
                or confirmation.get("confirmed") is not True or gate.get("unresolved")
                or gate.get("owner_decisions_needed") or confirmation.get("owner_decisions_needed")
                or gate.get("coverage_complete") is not True or review.get("coverage_complete") is not True):
            return False
        if any(c.get("severity") == "material" for c in review["concerns"] + gate_concerns):
            return False
        expected = fidelity.extract_claims(summary.decode("utf-8"))
        claims = review.get("claims")
        if (not isinstance(claims, list) or len(claims) != len(expected)
                or [(c.get("id"), c.get("claim")) for c in claims] != [(c["id"], c["claim"]) for c in expected]):
            return False
        asserted = sorted((c["id"], c.get("ledger_ref")) for c in claims if c.get("status") == "owner_asserted")
        stored = sorted((r.get("claim_id"), r.get("ledger_ref")) for r in gate.get("owner_asserted") or [])
        listed = release.get("owner_asserted")
        if (not isinstance(listed, list) or not asserted or asserted != stored
                or asserted != sorted((r.get("claim_id"), r.get("ledger_ref")) for r in listed if isinstance(r, dict))
                or len(listed) != len(asserted)):
            return False
        if not _overridden_findings_listed(release, review, gate, confirmation):
            return False
        if not _dismissed_quotes_listed(release, gate, confirmation):
            return False
        # Partial claims are read from the hash-bound ledger, not from a flag stored in review.md.
        ledger = json.loads((video_dir / owner_gate.LEDGER_NAME).read_text(encoding="utf-8"))
        anchors = {e["id"]: e["anchor"] for e in ledger["entries"]}
        seen = {r.get("claim_id") for r in listed if r.get("partial_seen") is True}
        if any(c["id"] not in seen and owner_gate.is_partial(anchors[c.get("ledger_ref")], c["claim"])
               for c in claims if c.get("status") == "owner_asserted"):
            return False
        text = transcript_bytes.decode("utf-8")
        for claim in claims:
            if claim.get("status") == "owner_asserted":
                continue  # rests on the owner's word; the contradiction check already ran in the gate
            if (claim.get("status") != "pass" or claim.get("issues") or not claim.get("evidence")
                    or any(claim.get(k) is not True for k in ("supported", "attributed", "qualifications_preserved"))):
                return False
            for ev in claim["evidence"]:
                if not fidelity.evidence_timestamp_matches(ev.get("quote"), ev.get("timestamp"), text):
                    return False
        return True
    except (OSError, ValueError, TypeError, AttributeError, KeyError):
        return False


def _listed_exactly(listed, expected, key):
    """True when the rows the owner's record lists match the rows the stored result carries, by `key`: none missing,
    none extra, none repeated. `listed` must be a list; a row that lacks a field raises KeyError or TypeError."""
    if not isinstance(listed, list):
        return False
    named, wanted = [key(r) for r in listed], [key(r) for r in expected]
    return len(set(named)) == len(named) and set(named) == set(wanted)


def _empty_list(container, name):
    """True when `container[name]` is present and is an empty list (an absent key never stands for none)."""
    return isinstance(container, dict) and isinstance(container.get(name), list) and not container[name]


def provisional_release_publishable(video_dir):
    """The owner's release of a video over 2 hours on a provisional pass (story 3.21), with no confirmed final pair.
    It is a route of `owner-release.json`: `route` is PROVISIONAL_ROUTE, and the record is dated and by the owner
    (`recorded_by: "owner"`, `recorded_at`), names the result's exact verdict ("provisional pass ...") and binds the
    summary, transcript, ledger and decisions SHA-256 (`decisions_sha256` written, null when there is none). The stored
    result must be provisional and bound to those same hashes, produced under the current owner_gate.RULES_VERSION,
    with no failing or unreviewed claim, no concern, no open or undecided omission and no pending caption. The video
    must be over 2 hours and have a valid sample review (owner_gate.sample_review_problems): the route never
    replaces it. The record must list every open item of the result (owner_gate.open_items), none missing, extra,
    repeated or reworded: `owner_asserted` (claim and ledger ref, plus `"partial_seen": true` for a partial claim),
    `overridden_findings`, `dismissed_quotes` and `accepted_omissions`. Each may be left out only when the result has
    none, except `owner_asserted`, which must be a list. An owner-asserted claim counts on the owner's word; every
    other claim needs verbatim transcript evidence. No model is called. A plain `pass`, a confirmed pair and an
    existing release are not touched by this function."""
    video_dir = Path(video_dir)
    try:
        release = json.loads((video_dir / RELEASE_NAME).read_text(encoding="utf-8"))
        review = json.loads((video_dir / "review.md").read_text(encoding="utf-8"))
        summary, transcript_bytes = (video_dir / "summary.md").read_bytes(), (video_dir / "transcript.md").read_bytes()
        if not isinstance(release, dict) or not isinstance(review, dict) or release.get("route") != PROVISIONAL_ROUTE:
            return False
        if not owner_gate.is_long_video(transcript_bytes) or owner_gate.sample_review_problems(
                video_dir, summary, transcript_bytes):
            return False
        gate = review.get("owner_gate")
        if not isinstance(gate, dict) or not owner_gate.engaged(video_dir):
            return False
        verdict = gate.get("verdict")
        if (not isinstance(verdict, str) or verdict != review.get("verdict") or release.get("verdict") != verdict
                or not verdict.startswith(owner_gate.PROVISIONAL + REVIEW_PASS)
                or not (owner_gate.plain_verdict(verdict) == REVIEW_PASS
                        or QUALIFIED.fullmatch(owner_gate.plain_verdict(verdict)))):
            return False
        if gate.get("provisional") is not True or gate.get("final") is True:
            return False
        if release.get("recorded_by") != "owner" or not owner_gate.is_calendar_date(release.get("recorded_at")):
            return False
        if "decisions_sha256" not in release:
            return False  # an omitted hash is not the same as "no decisions file" (null)
        current = owner_gate.input_hashes(video_dir, summary, transcript_bytes)
        binding = gate.get("binding") or {}
        for key, value in current.items():
            if release.get(key) != value or binding.get(key) != value:
                return False
        if review.get("summary_sha256") != current["summary_sha256"]:
            return False
        rules = (gate.get("record") or {}).get("rules_hash")
        if gate.get("rules_version") != owner_gate.RULES_VERSION or not isinstance(rules, str):
            return False
        concerns = [review.get("concerns"), gate.get("concerns")]
        if (any(not isinstance(c, list) or c for c in concerns) or gate.get("coverage_complete") is not True
                or review.get("coverage_complete") is not True or gate.get("unresolved")
                or not _empty_list(gate, "owner_decisions_needed") or not _empty_list(gate, "model_omissions_needed")
                or not _empty_list(gate, "model_omissions_open") or not _empty_list(gate, "contradictions")
                or not all(_empty_list(gate.get("gaps"), k) for k in ("pending", "changed_evidence", "conflicts", "to_add"))
                or not all(_empty_list(gate.get("model_decisions"), k) for k in ("to_add", "changed_evidence"))):
            return False  # a failing claim, a concern or an undecided omission is never released on this route
        expected = fidelity.extract_claims(summary.decode("utf-8"))
        claims = review.get("claims")
        if (not isinstance(claims, list) or len(claims) != len(expected)
                or [(c.get("id"), c.get("claim")) for c in claims] != [(c["id"], c["claim"]) for c in expected]
                or [(c.get("id"), c.get("status")) for c in gate.get("claims") or []]
                != [(c["id"], c.get("status")) for c in claims]):
            return False
        asserted = sorted((c["id"], c.get("ledger_ref")) for c in claims if c.get("status") == "owner_asserted")
        stored = sorted((r.get("claim_id"), r.get("ledger_ref")) for r in gate.get("owner_asserted") or [])
        listed = release.get("owner_asserted")
        if (not isinstance(listed, list) or asserted != stored
                or asserted != sorted((r.get("claim_id"), r.get("ledger_ref")) for r in listed if isinstance(r, dict))
                or len(listed) != len(asserted)):
            return False
        items = owner_gate.open_items(gate, claims)
        if (not _listed_exactly(release.get("overridden_findings", []), items["overridden_findings"],
                                owner_gate.finding_key)
                or not _listed_exactly(release.get("dismissed_quotes", []), items["dismissed_quotes"],
                                       owner_gate.dismissed_key)
                or not _listed_exactly(release.get("accepted_omissions", []), items["accepted_omissions"],
                                       owner_gate.accepted_omission_key)):
            return False
        if asserted:  # partial claims are read from the hash-bound ledger, as in release_publishable
            ledger = json.loads((video_dir / owner_gate.LEDGER_NAME).read_text(encoding="utf-8"))
            anchors = {e["id"]: e["anchor"] for e in ledger["entries"]}
            seen = {r.get("claim_id") for r in listed if r.get("partial_seen") is True}
            if any(c["id"] not in seen and owner_gate.is_partial(anchors[c.get("ledger_ref")], c["claim"])
                   for c in claims if c.get("status") == "owner_asserted"):
                return False
        text = transcript_bytes.decode("utf-8")
        for claim in claims:
            if claim.get("status") == "owner_asserted":
                continue  # rests on the owner's word; the contradiction check already ran in the gate
            if (claim.get("status") != "pass" or claim.get("issues") or not claim.get("evidence")
                    or any(claim.get(k) is not True for k in ("supported", "attributed", "qualifications_preserved"))):
                return False
            for ev in claim["evidence"]:
                if not fidelity.evidence_timestamp_matches(ev.get("quote"), ev.get("timestamp"), text):
                    return False
        return True
    except (OSError, ValueError, TypeError, AttributeError, KeyError):
        return False


def publication_basis(video_dir):
    """Why a video is publishable, or None: BASIS_PASS (a plain pass), BASIS_CONFIRMED_RELEASE (an owner release of a
    confirmed pair) or BASIS_PROVISIONAL_RELEASE ("released by owner on a provisional pass", never "confirmed" or
    "pass"). A video over 2 hours also needs the owner's signed coverage sample on every basis (story 3.18); the
    provisional route needs it too and is checked by `provisional_release_publishable`."""
    video_dir = Path(video_dir)
    try:
        summary_hash = sha256_file(video_dir / "summary.md")
    except OSError:
        return None
    review = current_review(video_dir)
    if review and review.get("summary_sha256") == summary_hash and review.get("verdict") == REVIEW_PASS:
        try:
            if owner_gate.sample_satisfied(video_dir, (video_dir / "summary.md").read_bytes(),
                                           (video_dir / "transcript.md").read_bytes()):
                return BASIS_PASS
        except (OSError, ValueError):
            pass
    if release_publishable(video_dir):
        return BASIS_CONFIRMED_RELEASE
    if provisional_release_publishable(video_dir):
        return BASIS_PROVISIONAL_RELEASE
    return None


def publishable(video_dir):
    """Publication requires a passing review of the exact current summary bytes, an owner release of a confirmed
    qualified result (release_publishable), or, for a video over 2 hours, an owner release on a provisional pass
    (provisional_release_publishable). A video over 2 hours also needs the owner's signed coverage sample bound to the
    current summary and transcript, on every route (story 3.18)."""
    return publication_basis(video_dir) is not None


def video_state(video_dir):
    video_dir = Path(video_dir)
    if (video_dir / "summary.md").is_file():
        return SUMMARIZED
    if (video_dir / "transcript.md").is_file():
        return TRANSCRIBED
    return PENDING


def list_videos(videos_dir):
    """Return [{dir, video_id, state}] for every videos/*/metadata.json, newest first.

    Directory names start with YYYY-MM-DD, so a reverse name sort is newest first.
    Unreadable metadata is skipped.
    """
    videos_dir = Path(videos_dir)
    if not videos_dir.is_dir():
        return []
    entries = []
    for metadata_path in videos_dir.glob("*/metadata.json"):
        try:
            video_id = json.loads(metadata_path.read_text(encoding="utf-8"))["video_id"]
        except (OSError, ValueError, KeyError, TypeError):
            continue
        video_dir = metadata_path.parent
        entries.append({"dir": video_dir, "video_id": video_id, "state": video_state(video_dir)})
    entries.sort(key=lambda e: e["dir"].name, reverse=True)
    return entries


def todo(videos_dir):
    """Videos without a summary (pending or transcribed), newest first."""
    return [e for e in list_videos(videos_dir) if e["state"] != SUMMARIZED]
