"""Story 3.16: an owner's contradiction review is tied to the disputed caption, not to one exact quote. Synthetic text
only, no model calls: every run goes through og.evaluate / og.finalize with stubbed contradiction findings, and every
release through queue_state.release_publishable."""
import copy
import json
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))
import fidelity  # noqa: E402
import owner_gate as og  # noqa: E402
import queue_state  # noqa: E402
import review_summaries  # noqa: E402
import test_owner_gate as tog  # noqa: E402
from test_owner_gate import NFD, sha  # noqa: E402

X, Y, LEAD = "men khử là gsgs ở đây", "rồi gsgs được tái tạo", "lời dẫn trước"
T = (f"[00:00:10] câu đầu có chứng cứ\n[00:01:00] {LEAD}\n[00:01:20] {X}\n[00:01:30] {Y}\n"
     f"[00:02:00] lời dẫn sau\n[00:02:01] hết phần này\n[00:05:00] {X}\n")
S = ("## [00:00:00] Một\n- Câu đầu có chứng cứ.\n- GSSG do chủ sở hữu duyệt.\n- Câu khác do chủ sở hữu duyệt.\n")
QUALIFIED = "pass with 2 owner-asserted claims and 1 accepted omission"
CAP_X, CAP_Y = "cap-000080", "cap-000090"

ON_X = (X, "00:01:20")
WIDE_X = (f"{LEAD} {X}", "00:01:00-00:01:20")
ON_Y = (Y, "00:01:30")
ON_BOTH = (f"{X} {Y}", "00:01:20-00:01:30")
SIXTY = (f"{LEAD} {X} {Y} lời dẫn sau", "00:01:00-00:02:00")
SIXTY_ONE = (f"{LEAD} {X} {Y} lời dẫn sau hết", "00:01:00-00:02:01")
OTHER = ("lời dẫn sau", "00:02:00")  # a contradiction the owner never reviewed
REASON = "phụ đề ghi GSGS, không phải GSSG"  # what the contradiction check says of every finding here (story 3.19)


def approval(summary=S, transcript=T, **over):
    return {"approved_by": "owner", "approved_at": tog.NOW, "summary_sha256": sha(summary),
            "transcript_sha256": sha(transcript), **over}


def caption(timestamp="00:01:20", text=X):
    return {"timestamp": timestamp, "text": text}


def review(*captions, term="GSGS", transcript=T, **over):
    return {"term": term, "captions": list(captions or (caption(),)), "approval": approval(transcript=transcript), **over}


def old_review(quote, timestamp):
    return {"evidence": [{"quote": quote, "timestamp": timestamp}], "approval": approval()}


def spoken(quote, timestamp, finding="nói GSGS, không phải GSSG"):
    """A contradiction as the ordinary review reports it."""
    return {"chunk": 1, "contradicts": True, "supported": False, "attributed": True, "qualifications_preserved": True,
            "quote": quote, "timestamp": timestamp, "finding": finding}


class Stub(og.ContradictionChecker):
    """Answers with the findings given per ledger entry: {ledger id: [(quote, timestamp)]}."""

    def __init__(self, found=None):
        self.found, self.calls = found or {}, []

    def check(self, claim_text, transcript_text, entry):
        self.calls.append(entry["id"])
        cited = [{"quote": q, "timestamp": t, "reason": REASON, "contradicts_claim": True} for q, t in self.found.get(entry["id"], [])]
        return {"contradicts": bool(cited), "evidence": cited, "scope": "whole-transcript",
                "transcript_sha256": sha(transcript_text)}


def released(gate):
    """What the owner copies into owner-release.json after reading each finding."""
    keys = ("claim_id", "ledger_ref", "quote", "timestamp", "finding", "reason")
    return [{k: r[k] for k in keys if k in r} for r in gate["confirmation"].get("overridden_findings", [])]


class Case(tog.Case):
    AUDIT = {"coverage_complete": True, "omissions": []}

    def setup_video(self, contradiction_review=None, transcript=T, decisions=None):
        self.transcript = transcript
        first = {} if contradiction_review is None else {"contradiction_review": contradiction_review}
        entries = [tog.entry(id="a1", anchor="GSSG do chủ sở hữu duyệt.", occurrence=None,
                             approval=approval(transcript=transcript), **first),
                   tog.entry(id="a2", anchor="Câu khác do chủ sở hữu duyệt.", occurrence=None,
                             approval=approval(transcript=transcript))]
        if decisions is None:
            decisions = [self.decision("d1", "00:01:00-00:05:01")]
        self.put(S, transcript, entries=entries, decisions=decisions)

    def decision(self, did, rng, disposition="accepted-omitted", **over):
        lo, hi = og.parse_range(rng)
        segs = {k: v["sha256"] for k, v in og.segment_inventory(self.transcript).items() if lo <= v["start"] < hi}
        return tog.decision(did, rng, disposition, segs=segs, **over)

    def run_gate(self, found=None, ordinary=None, final=False, previous=None, audit=None, checker=None):
        """`found`: {ledger id: [(quote, timestamp)]} of the contradiction check, or a list for entry a1.
        `ordinary`: {claim id: [raw review item]}."""
        claims = fidelity.extract_claims(S)
        raw = {"c001": [{**spoken("câu đầu có chứng cứ", "00:00:10", ""), "contradicts": False, "supported": True}]}
        for cid, items in (ordinary or {}).items():
            raw[cid] = raw.get(cid, []) + items
        aggregated = [review_summaries.aggregate_claim(c, raw.get(c["id"], [])) for c in claims]
        found = {"a1": found} if isinstance(found, list) else found
        gate = og.evaluate(self.dir, S.encode(), self.transcript, claims, aggregated, [], audit or self.AUDIT, tog.verdict,
                           checker or Stub(found), (previous or {}).get("record"), "rules-1", ROOT, raw, final,
                           self.transcript.encode(), previous)
        return og.finalize(gate, previous) if final else gate

    def pair(self, first=None, second=None, first_ordinary=None, second_ordinary=None, audit=None):
        provisional = self.run_gate(first, first_ordinary, audit=audit)
        final = self.run_gate(second, second_ordinary, final=True, previous=provisional, audit=audit)
        self.store(final)
        return provisional, final

    def store(self, gate):
        (self.dir / "review.md").write_text(json.dumps({
            "video_id": "v", "summary_sha256": sha(S), "verdict": gate["verdict"], "chunks": 1, "claims": gate["claims"],
            "concerns": gate["concerns"], "coverage_complete": gate["coverage_complete"], "omissions": [],
            "owner_gate": gate}, ensure_ascii=False), encoding="utf-8")

    def release(self, gate, findings=None, **over):
        """Write a release record that fits `gate` in every other respect, and say whether it releases the video."""
        record = {"recorded_by": "owner", "recorded_at": "2026-12-26", "verdict": gate["verdict"],
                  **og.input_hashes(self.dir, (self.dir / "summary.md").read_bytes(),
                                    (self.dir / "transcript.md").read_bytes()),
                  "owner_asserted": [{"claim_id": r["claim_id"], "ledger_ref": r["ledger_ref"]}
                                     for r in gate["owner_asserted"]],
                  "overridden_findings": findings if findings is not None else
                  released(gate) if gate.get("confirmation") else [], **over}
        (self.dir / "owner-release.json").write_text(
            json.dumps({k: v for k, v in record.items() if v != "ABSENT"}), encoding="utf-8")
        result = queue_state.release_publishable(self.dir)
        self.assertEqual(queue_state.publishable(self.dir), result)  # the only path to publication here
        return result

    def status(self, gate, claim="c002"):
        return {c["id"]: c["status"] for c in gate["claims"]}[claim]

    def assert_reviewed(self, gate, *captions):
        self.assertEqual(self.status(gate), "owner_asserted", gate["contradictions"])
        self.assertEqual(gate["contradictions"], [])
        self.assertEqual([e.get("named_captions") for e in gate["overrides"][0]["evidence"]], [list(captions)])

    def assert_unreviewed(self, gate, reason, claim="c002"):
        self.assertEqual(self.status(gate, claim), "fail")
        self.assertEqual(gate["overrides"], [])
        self.assertIn("fail", gate["verdict"])
        item = gate["contradictions"][0]["evidence"][0]
        self.assertIn(reason, item["unreviewed"])
        self.assertNotIn("named_captions", item)

    def assert_blocked_everywhere(self, found, reason):
        """The finding fails its claim, stops a pair that agrees on it from confirming, and stops the release."""
        self.assert_unreviewed(self.run_gate(found), reason)
        _, final = self.pair(found, found)
        self.assertFalse(final["confirmation"]["confirmed"])
        self.assertFalse(self.release(final))


class LedgerFields(Case):
    """R1 and R2: what a contradiction review must hold."""

    def assert_rejected(self, bad, text):
        self.setup_video(bad)
        with self.assertRaises(og.OwnerGateError) as ctx:
            self.run_gate()
        self.assertEqual({e["ref"] for e in ctx.exception.errors}, {"a1"})
        self.assertIn(text, "; ".join(e["error"] for e in ctx.exception.errors))

    def test_r1_a_review_with_term_captions_and_approval_is_valid(self):
        for name, good in {"one caption": review(), "two captions": review(caption(), caption("00:01:30", Y)),
                           "term of several words": review(term="là GSGS"),
                           "punctuation and case": review(caption(text=f">> {X.upper()}."), term="“GSGS”"),
                           "NFD": review(caption(text=NFD(X)), term=NFD("khử"))}.items():
            with self.subTest(name):
                self.setup_video(good)
                self.assertEqual(self.run_gate()["verdict"], f"provisional {QUALIFIED}")

    def test_r1_an_incomplete_review_is_rejected_and_names_the_entry(self):
        without = lambda key: {k: v for k, v in review().items() if k != key}  # noqa: E731
        for name, (bad, text) in {
                "only captions": (without("term"), "needs term"),
                "only term": (without("captions"), "needs captions"),
                "empty term": (review(term=""), "needs term"),
                "wordless term": (review(term=" ?! "), "needs term"),
                "null term": (review(term=None), "needs term"),
                "number term": (review(term=5), "needs term"),
                "empty list": (review(captions=[]), "needs captions"),
                "null captions": (review(captions=None), "needs captions"),
                "captions not a list": (review(captions=caption()), "needs captions"),
                "no approval": (without("approval"), "owner approval"),
                "reviewer approval": (review(approval=approval(approved_by="reviewer")), "owner approval"),
                "approval without a time": (review(approval=approval(approved_at="2026-12-26")), "owner approval"),
                "approval of another summary": (review(approval=approval(summary_sha256="0" * 64)), "not bound"),
                "approval of another transcript": (review(approval=approval(transcript_sha256="0" * 64)), "not bound"),
                "neither field nor evidence": ({"approval": approval()}, "needs term and captions"),
                "not an object": ("GSGS", "needs term and captions")}.items():
            with self.subTest(name):
                self.assert_rejected(bad, text)

    def test_r2_a_caption_that_is_not_there_or_does_not_hold_the_term_is_rejected(self):
        for name, (bad, text) in {
                "no caption at that time": (caption("00:01:21"), "no caption at 00:01:21"),
                "another caption at that time": (caption("00:01:30"), "not the whole caption"),
                "part of the caption": (caption(text="là gsgs"), "not the whole caption"),
                "more than the caption": (caption(text=f"{X} rồi"), "not the whole caption"),
                "no text": ({"timestamp": "00:01:20"}, "not the whole caption"),
                "caption without the term": (caption("00:01:00", LEAD), "does not hold the term"),
                "a range": (caption("00:01:20-00:01:30"), "needs a timestamp"),
                "seconds over 59": (caption("00:00:80"), "needs a timestamp"),
                "no timestamp": ({"text": X}, "needs a timestamp"),
                "not an object": (X, "needs a timestamp")}.items():
            with self.subTest(name):
                self.assert_rejected(review(bad), text)
                self.assert_rejected(review(caption(), bad), text)  # one good caption does not carry a bad one

    def test_r2_the_term_must_be_whole_consecutive_words_of_the_caption(self):
        for term in ("GSG", "gsgs là", "men gsgs", f"{X} rồi"):
            with self.subTest(term):
                self.assert_rejected(review(term=term), "does not hold the term")

    def test_captions_that_share_a_second_are_told_apart_by_their_text(self):
        t = T.replace("[00:01:30]", "[00:01:20]")
        self.setup_video(review(caption(text=Y), transcript=t), transcript=t)
        self.assert_reviewed(self.run_gate([(Y, "00:01:20")]), f"{CAP_X}-2")
        self.assert_unreviewed(self.run_gate([ON_X]), "does not hold a caption")

    def test_captions_that_share_second_and_text_are_both_named(self):
        t = T.replace(f"[00:01:30] {Y}", f"[00:01:20] {X}")
        self.setup_video(review(transcript=t), transcript=t)
        self.assert_reviewed(self.run_gate([ON_X]), CAP_X, f"{CAP_X}-2")

    def test_evidence_in_a_new_review_is_still_validated_but_never_covers_a_finding(self):
        self.assert_rejected(review(evidence=[{"quote": "câu bịa", "timestamp": "00:01:20"}]), "not verbatim")
        self.assert_rejected(review(evidence=[]), "evidence")
        self.setup_video(review(evidence=[{"quote": OTHER[0], "timestamp": OTHER[1]}]))
        self.assert_unreviewed(self.run_gate([OTHER]), "does not hold a caption")

    def test_r8_an_old_review_keeps_its_old_validation(self):
        for name, (bad, text) in {
                "invented evidence": (old_review("câu bịa", "00:01:20"), "not verbatim"),
                "evidence at another time": (old_review(X, "00:02:00"), "not verbatim"),
                "reviewer approval": ({**old_review(*ON_X), "approval": approval(approved_by="reviewer")}, "owner approval"),
                "approval of another transcript": (
                    {**old_review(*ON_X), "approval": approval(transcript_sha256="0" * 64)}, "not bound")}.items():
            with self.subTest(name):
                self.assert_rejected(bad, text)


class Matching(Case):
    """R3 to R8: which findings a review covers."""

    def test_r3_any_quote_that_holds_a_named_caption_in_full_is_reviewed(self):
        self.setup_video(review())
        for found in (ON_X, WIDE_X, ON_BOTH, (f"trước {X.upper()}, rồi", "00:01:20"), (NFD(X), "00:01:20")):
            with self.subTest(found):
                self.assert_reviewed(self.run_gate([found]), CAP_X)
                ordinary = self.run_gate(ordinary={"c002": [spoken(*found)]})
                self.assert_reviewed(ordinary, CAP_X)
                self.assertEqual(ordinary["overrides"][0]["evidence"][0]["source"], "ordinary-review")

    def test_r3_a_reviewed_finding_carries_every_named_caption_it_holds(self):
        self.setup_video(review(caption(), caption("00:01:30", Y)))
        gate = self.run_gate([ON_BOTH])
        self.assert_reviewed(gate, CAP_X, CAP_Y)
        claim = next(c for c in gate["claims"] if c["id"] == "c002")
        self.assertEqual(claim["overridden_contradictions"][0]["named_captions"], [CAP_X, CAP_Y])

    def test_r4_a_finding_on_a_claim_bound_to_another_entry_is_not_covered(self):
        self.setup_video(review())
        gate = self.run_gate({"a2": [ON_X]})
        self.assert_unreviewed(gate, "no owner review", "c003")
        self.assertEqual(self.status(gate), "owner_asserted")  # the claim the review is on is not touched
        self.assertEqual(self.status(self.run_gate(ordinary={"c003": [spoken(*ON_X)]}), "c003"), "fail")
        _, final = self.pair({"a2": [ON_X]}, {"a2": [ON_X]})
        self.assertFalse(final["confirmation"]["confirmed"])
        self.assertFalse(self.release(final))

    def test_r4_a_finding_on_a_claim_bound_to_no_entry_is_not_covered(self):
        self.setup_video(review())
        found = {"c001": [spoken(*ON_X)]}
        gate = self.run_gate(ordinary=found)
        self.assertEqual((self.status(gate, "c001"), gate["overrides"]), ("fail", []))
        _, final = self.pair(first_ordinary=found, second_ordinary=found)
        self.assertFalse(final["confirmation"]["confirmed"])
        self.assertFalse(self.release(final))

    def test_r5_a_quote_without_a_whole_named_caption_is_unreviewed(self):
        self.setup_video(review())
        for name, found in {"the term alone": ("gsgs", "00:01:20"),
                            "all but the first word": ("khử là gsgs ở đây rồi gsgs", "00:01:20-00:01:30"),
                            "all but the last word": (f"{LEAD} men khử là gsgs ở", "00:01:00-00:01:20"),
                            "a caption with the term that is not named": ON_Y,
                            "elsewhere": OTHER}.items():
            with self.subTest(name):
                self.assert_blocked_everywhere([found], "does not hold a caption")

    def test_r5_the_same_words_at_another_time_are_unreviewed(self):
        self.setup_video(review())
        self.assert_blocked_everywhere([(X, "00:05:00")], "does not hold a caption")
        self.setup_video(review(caption("00:05:00")))
        self.assert_reviewed(self.run_gate([(X, "00:05:00")]), "cap-000300")
        self.assert_blocked_everywhere([ON_X], "does not hold a caption")

    def test_r5_an_ambiguous_place_is_unreviewed_until_every_place_is_named(self):
        both = (X, "00:01:00-00:05:00")  # the words occur at 00:01:20 and at 00:05:00
        for only in ("00:01:20", "00:05:00"):
            with self.subTest(only):
                self.setup_video(review(caption(only)))
                self.assert_blocked_everywhere([both], "every place")
        self.setup_video(review(caption("00:01:20"), caption("00:05:00")))
        self.assert_reviewed(self.run_gate([both]), CAP_X, "cap-000300")

    def test_r5_a_quote_that_is_not_whole_words_or_not_verbatim_is_unreviewed(self):
        self.setup_video(review())
        self.assert_unreviewed(self.run_gate([(f"ước {X}", "00:01:00-00:01:20")]), "whole words")
        for name, found in {"invented": ("câu bịa", "00:01:20"), "no time": (X, None),
                            "wrong time": (X, "00:02:00")}.items():
            with self.subTest(name):
                self.assert_unreviewed(self.run_gate(ordinary={"c002": [spoken(*found)]}), "not verbatim")

    def test_r6_sixty_seconds_count_and_sixty_one_do_not(self):
        self.setup_video(review())
        self.assertEqual(og.REVIEW_QUOTE_LIMIT_SECONDS, 60)
        self.assert_reviewed(self.run_gate([SIXTY]), CAP_X)
        self.assert_blocked_everywhere([SIXTY_ONE], "61 s")

    def test_r7_one_unreviewed_finding_fails_the_claim_whatever_the_others_are(self):
        self.setup_video(review())
        for found in ([ON_X, OTHER], [OTHER, ON_X]):
            with self.subTest(found):
                gate = self.run_gate(found)
                self.assertEqual((self.status(gate), gate["overrides"]), ("fail", []))
                items = {e["quote"]: e for e in gate["contradictions"][0]["evidence"]}
                self.assertEqual(items[X]["named_captions"], [CAP_X])
                self.assertIn("unreviewed", items[OTHER[0]])
                self.assertIn("new or different", gate["contradictions"][0]["note"])
                _, final = self.pair(found, found)
                self.assertFalse(final["confirmation"]["confirmed"])
                self.assertFalse(self.release(final))
        mixed = self.run_gate([ON_X], ordinary={"c002": [spoken(*OTHER)]})  # one from each source
        self.assertEqual(self.status(mixed), "fail")

    def test_r7_a_new_contradiction_in_either_run_blocks_confirmation_and_release(self):
        self.setup_video(review())
        for first, second in (([ON_X], [ON_X, OTHER]), ([ON_X, OTHER], [ON_X])):
            with self.subTest(second):
                _, final = self.pair(first, second)
                self.assertFalse(final["confirmation"]["confirmed"])
                self.assertEqual(final["verdict"], og.UNRESOLVED)
                self.assertFalse(self.release(final))
                # Both runs reported the reviewed contradiction, so it is not listed as one run's only.
                self.assertNotIn("reviewed_contradictions",
                                 [i["field"] for i in final["confirmation"]["informational_differences"]])

    def test_r8_an_old_review_is_accepted_but_covers_nothing(self):
        self.setup_video(old_review(*ON_X))
        self.assertEqual(self.run_gate()["verdict"], f"provisional {QUALIFIED}")  # the ledger itself is valid
        gate = self.run_gate([ON_X])  # the exact quote and time the owner reviewed
        self.assert_unreviewed(gate, "lacks the fields term and captions")
        self.assertIn("lacks the fields term and captions", gate["contradictions"][0]["note"])
        self.assert_blocked_everywhere([ON_X], "lacks the fields")


class PairComparison(Case):
    """R9 and R10."""

    def info(self, final):
        return [i for i in final["confirmation"]["informational_differences"] if i["field"] == "reviewed_contradictions"]

    def test_r3_r9_two_runs_that_quote_different_spans_of_one_caption_confirm(self):
        self.setup_video(review())
        for first, second in ((ON_X, WIDE_X), (WIDE_X, ON_X), (ON_BOTH, SIXTY)):
            with self.subTest(second):
                provisional, final = self.pair([first], [second])
                self.assert_reviewed(provisional, CAP_X)
                self.assert_reviewed(final, CAP_X)
                self.assertEqual(final["confirmation"]["unresolved"], [])
                self.assertTrue(final["confirmation"]["confirmed"], final["confirmation"])
                self.assertEqual(final["verdict"], QUALIFIED)
                self.assertEqual(self.info(final), [])  # the same named caption: not even a difference
                self.assertTrue(self.release(final))

    def test_r9_different_named_captions_of_one_review_confirm_and_are_listed(self):
        self.setup_video(review(caption(), caption("00:01:30", Y)))
        _, final = self.pair([ON_X], [ON_Y])
        self.assertTrue(final["confirmation"]["confirmed"], final["confirmation"])
        row = {"claim_id": "c002", "ledger_ref": "a1"}
        self.assertEqual(self.info(final), [{"field": "reviewed_contradictions",
                                             "only_in_provisional": [{**row, "named_caption": CAP_X}],
                                             "only_in_final": [{**row, "named_caption": CAP_Y}]}])

    def test_r10_a_reviewed_contradiction_in_one_run_only_is_information(self):
        self.setup_video(review())
        row = [{"claim_id": "c002", "ledger_ref": "a1", "named_caption": CAP_X}]
        for name, first, second, expected in (("provisional", [ON_X], [], (row, [])), ("final", [], [ON_X], ([], row))):
            with self.subTest(name):
                _, final = self.pair(first, second)
                self.assertEqual(final["confirmation"]["unresolved"], [])
                self.assertTrue(final["confirmation"]["confirmed"], final["confirmation"])
                self.assertEqual(self.info(final), [{"field": "reviewed_contradictions",
                                                     "only_in_provisional": expected[0], "only_in_final": expected[1]}])
                self.assertEqual([r["reported_in"] for r in final["confirmation"]["overridden_findings"]], [[name]])

    def test_an_override_that_names_no_caption_never_confirms(self):
        self.setup_video(review())
        provisional, final = self.pair([ON_X], [ON_X])
        self.assertTrue(og.confirm_full(provisional, final)["confirmed"])
        for name, change in {"no evidence": lambda r: r.update(evidence=[]),
                             "an item without a caption": lambda r: r["evidence"].append(
                                 {"quote": OTHER[0], "timestamp": OTHER[1]})}.items():
            a, b = copy.deepcopy(provisional), copy.deepcopy(final)
            change(a["overrides"][0]), change(b["overrides"][0])
            for first, second in ((a, final), (provisional, b), (a, b)):  # also when both runs carry the same one
                with self.subTest(name):
                    out = og.confirm_full(first, second)
                    self.assertFalse(out["confirmed"])
                    self.assertEqual([u["field"] for u in out["unresolved"]], ["overrides"])


class Release(Case):
    """R11: the owner has read every overridden finding of either run."""

    def confirmed(self):
        """Three findings: one only the provisional run reported, one only the final run did, one worded two ways."""
        self.setup_video(review())
        _, final = self.pair([WIDE_X, ON_X], [ON_BOTH, ON_X], second_ordinary={"c002": [spoken(*ON_X)]})
        self.assertTrue(final["confirmation"]["confirmed"], final["confirmation"])
        return final

    def test_r11_the_confirmation_lists_each_distinct_finding_of_either_run(self):
        rows = self.confirmed()["confirmation"]["overridden_findings"]
        base = {"claim_id": "c002", "ledger_ref": "a1", "named_captions": [CAP_X]}
        listed = lambda found, runs, **over: {**base, "quote": found[0], "timestamp": found[1],  # noqa: E731
                                              "reported_in": runs, **over}
        self.assertEqual(rows, [listed(WIDE_X, ["provisional"], reason=REASON),
                                listed(ON_X, ["provisional", "final"], reason=REASON),
                                listed(ON_BOTH, ["final"], reason=REASON),
                                listed(ON_X, ["final"], finding="nói GSGS, không phải GSSG")])

    def test_r11_a_release_that_misses_one_finding_does_not_publish(self):
        final = self.confirmed()
        full = released(final)
        self.assertEqual(len(full), 4)
        self.assertTrue(self.release(final, full))
        self.assertTrue(self.release(final, full[::-1]))  # the order does not matter
        self.assertTrue(self.release(final, final["confirmation"]["overridden_findings"]))  # copied with every field
        for n, row in enumerate(full):
            with self.subTest(missing=row):
                self.assertFalse(self.release(final, full[:n] + full[n + 1:]))
        self.assertFalse(self.release(final, []))
        self.assertFalse(self.release(final, overridden_findings="ABSENT"))

    def test_r11_the_listed_findings_must_match_exactly(self):
        final = self.confirmed()
        full = released(final)
        extra = {**full[0], "quote": OTHER[0], "timestamp": OTHER[1]}
        for name, bad in {"extra": full + [extra], "twice": full + [full[0]], "twice in place of one": full[:3] + [full[0]],
                          "other claim": [{**full[0], "claim_id": "c003"}] + full[1:],
                          "other entry": [{**full[0], "ledger_ref": "a2"}] + full[1:],
                          "other quote": [{**full[0], "quote": "x"}] + full[1:],
                          "other time": [{**full[0], "timestamp": "00:01:20"}] + full[1:],
                          "other finding text": full[:3] + [{**full[3], "finding": "x"}],
                          "finding text left out": full[:3] + [{k: v for k, v in full[3].items() if k != "finding"}],
                          "no quote": [{k: v for k, v in full[0].items() if k != "quote"}] + full[1:],
                          "not objects": [r["quote"] for r in full], "not a list": {"0": full[0]}}.items():
            with self.subTest(name):
                self.assertFalse(self.release(final, bad))

    def test_r11_without_overridden_findings_the_key_may_be_absent(self):
        self.setup_video(review())
        _, final = self.pair()
        self.assertEqual(final["confirmation"]["overridden_findings"], [])
        self.assertTrue(self.release(final, []))
        self.assertTrue(self.release(final, overridden_findings="ABSENT"))
        self.assertFalse(self.release(final, overridden_findings=None))

    def test_r11_an_edited_stored_list_does_not_publish(self):
        final = self.confirmed()
        gate = copy.deepcopy(final)
        del gate["confirmation"]["overridden_findings"]
        self.store(gate)
        self.assertFalse(self.release(gate, released(final)))
        self.assertFalse(self.release(gate, []))
        self.assertFalse(self.release(gate, overridden_findings="ABSENT"))
        # A finding of the final run, dropped from the stored list and from the release. A JSON copy, as in review.md:
        # a deep copy would keep the three places below sharing one list.
        clean = json.dumps(final)

        def drop(g):
            g["confirmation"]["overridden_findings"] = [
                r for r in g["confirmation"]["overridden_findings"] if r["quote"] != ON_BOTH[0]]
            return g
        places = {
            "gate overrides": lambda g: g["overrides"][0]["evidence"],
            "gate caveats": lambda g: next(c for c in g["caveats"]
                                           if c["kind"] == "overridden-contradiction")["evidence"],
            "owner-asserted rows": lambda g: next(r for r in g["owner_asserted"]
                                                  if r["claim_id"] == "c002")["overridden_contradictions"],
            "claims": lambda g: next(c for c in g["claims"] if c["id"] == "c002")["overridden_contradictions"]}
        for name in places:
            with self.subTest(carried_in=name):
                gate = drop(json.loads(clean))
                for other, where in places.items():
                    if other != name:
                        where(gate)[:] = [e for e in where(gate) if e["quote"] != ON_BOTH[0]]
                self.store(gate)
                self.assertFalse(self.release(gate, released(gate)))
                where = places[name](gate)  # control: with the finding gone from here too, nothing shows it was there
                where[:] = [e for e in where if e["quote"] != ON_BOTH[0]]
                self.store(gate)
                self.assertTrue(self.release(gate, released(gate)))

    def test_r11_a_twice_stored_finding_does_not_publish(self):
        gate = self.confirmed()
        gate["confirmation"]["overridden_findings"].append(gate["confirmation"]["overridden_findings"][0])
        self.store(gate)
        self.assertFalse(self.release(gate))
        self.assertFalse(self.release(gate, released(gate)[:-1]))


class RulesVersion(Case):
    def test_r12_a_result_stored_under_owner_gate_7_is_not_current_not_reused_and_not_released(self):
        self.setup_video(review())
        current = lambda: og.current_review(self.dir, "rules-1", Stub(), final=True)  # noqa: E731
        with mock.patch.object(og, "RULES_VERSION", "owner-gate-7"):
            _, old = self.pair([ON_X], [WIDE_X])
            self.assertIsNotNone(current())
            self.assertTrue(self.release(old))  # everything else about it is in order
        self.assertEqual(old["rules_version"], "owner-gate-7")
        self.assertIsNone(current())
        self.assertFalse(queue_state.release_publishable(self.dir))
        checker = Stub()
        again = self.run_gate(previous=old, checker=checker)
        self.assertEqual(again["rules_version"], "owner-gate-10")
        self.assertTrue(again["delta"]["reuse_blocked"])
        self.assertEqual(again["delta"]["mapping"]["reused"], [])
        self.assertEqual(again["delta"]["contradiction_checks"]["reused"], [])
        self.assertEqual(checker.calls, ["a1", "a2"])

    def test_a_reused_contradiction_outcome_is_matched_again(self):
        self.setup_video(review())
        first, checker = self.run_gate([ON_X]), Stub()
        again = self.run_gate(previous=first, checker=checker)
        self.assertEqual(checker.calls, [])
        self.assert_reviewed(again, CAP_X)


class StillBlocks(Case):
    """What a reviewed contradiction in both runs must not loosen."""

    def test_an_undecided_model_omission_blocks_confirmation_and_release(self):
        self.setup_video(review())
        omission = {"topic": "x", "quote": OTHER[0], "timestamp": OTHER[1]}
        _, final = self.pair([ON_X], [WIDE_X], audit={"coverage_complete": False, "omissions": [omission]})
        self.assertEqual(len(final["overrides"]), 1)
        self.assertFalse(final["confirmation"]["confirmed"])
        self.assertEqual({n["status"] for n in final["confirmation"]["model_omissions_needed"]}, {"undecided"})
        self.assertFalse(self.release(final))
        self.assertFalse(self.release(final, verdict=QUALIFIED))

    def test_a_to_add_blocks_confirmation_and_release(self):
        self.transcript = T
        for name, over in {"caption gap": {}, "model omission": {"kind": og.MODEL_KIND}}.items():
            with self.subTest(name):
                self.setup_video(review(), decisions=[
                    self.decision("d1", "00:01:00-00:05:01" if over else "00:01:00-00:02:02"),
                    self.decision("d2", "00:05:00-00:05:01", "to-add", summary_sha256=sha(S), **over)])
                _, final = self.pair([ON_X], [WIDE_X])
                self.assertEqual(len(final["overrides"]), 1)
                self.assertFalse(final["confirmation"]["confirmed"])
                self.assertFalse(self.release(final))

    def test_an_input_edited_after_the_pair_blocks_release(self):
        for name in ("summary.md", "transcript.md", og.LEDGER_NAME, og.DECISIONS_NAME):
            with self.subTest(name):
                self.setup_video(review())
                _, final = self.pair([ON_X], [WIDE_X])
                self.assertTrue(self.release(final))
                path = self.dir / name
                path.write_bytes(path.read_bytes() + b"\n")
                self.assertFalse(queue_state.release_publishable(self.dir))
                self.assertFalse(self.release(final))  # nor when the owner's record names the edited file's hash


if __name__ == "__main__":
    unittest.main()
