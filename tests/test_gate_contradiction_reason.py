"""Story 3.19: a finding of the whole-transcript contradiction check carries the model's stated reason. Synthetic text only,
no model calls: runs go through og.evaluate / og.finalize with stubbed or canned replies, and every release through
queue_state.release_publishable. The stored pair of story 3.17 is covered in test_gate_decide_pair.py."""
import copy
import json
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))
import owner_gate as og  # noqa: E402
import queue_state  # noqa: E402
import test_gate_contradiction_review as tcr  # noqa: E402
from test_gate_contradiction_review import CAP_X, ON_X, OTHER, QUALIFIED, T, WIDE_X, released, review, spoken  # noqa: E402
from test_owner_gate import NFD, sha  # noqa: E402

SPELLING = "phụ đề ghi GSGS, không phải GSSG"  # the objection the owner reviewed
NEW = "người nói phủ nhận vai trò của men khử"  # another objection, quoted around the same caption
ABSENT = object()
# Every kind of line break str.splitlines knows, each also at the end of the text.
BREAKS = ("\n", "\r", "\r\n", "\v", "\f", "\x1c", "\x1d", "\x1e", "\x85", "\u2028", "\u2029")
UNUSABLE = {"missing": ABSENT, "null": None, "empty": "", "blank": " \t ", "wordless": " ?! — … ", "number": 5,
            "true": True, "list": [SPELLING], "object": {"text": SPELLING},
            **{f"break {b!r} inside": f"một{b}hai" for b in BREAKS}, **{f"break {b!r} at the end": f"một{b}" for b in BREAKS},
            "break at the start": f"\n{SPELLING}"}


def cite(found, reason=SPELLING):
    """One evidence item of the contradiction check, as the model states it."""
    item = {"quote": found[0], "timestamp": found[1], "reason": reason}
    return {k: v for k, v in item.items() if v is not ABSENT}


class Replies(og.ContradictionChecker):
    """Answers entry a1 with the given evidence items, and every other entry with no contradiction."""

    def __init__(self, *items, contradicts=True):
        self.items, self.contradicts, self.calls = items, contradicts, []

    def check(self, claim_text, transcript_text, entry):
        self.calls.append(entry["id"])
        mine = entry["id"] == "a1" and self.items
        return {"contradicts": bool(mine) and self.contradicts, "evidence": copy.deepcopy(list(self.items)) if mine else [],
                "scope": "whole-transcript", "transcript_sha256": sha(transcript_text)}


class Case(tcr.Case):
    def setUp(self):
        super().setUp()
        self.setup_video(review())

    def run_items(self, *items, **kw):
        return self.run_gate(checker=Replies(*items), **kw)

    def pair_items(self, first, second, second_ordinary=None):
        """A provisional and a final run whose contradiction checks give these evidence items; stored like a real one."""
        provisional = self.run_items(*first)
        final = self.run_items(*second, final=True, previous=provisional, ordinary=second_ordinary)
        self.store(final)
        return provisional, final

    def errors(self, checker, **kw):
        with self.assertRaises(og.OwnerGateError) as ctx:
            self.run_gate(checker=checker, **kw)
        return ctx.exception.errors

    def assert_confirmed(self, final):
        self.assertTrue(final["confirmation"]["confirmed"], final["confirmation"])
        self.assertEqual((final["confirmation"]["unresolved"], final["verdict"]), ([], QUALIFIED))


class Asked(Case):
    """R1: the prompt."""

    def model(self, reply):
        prompts = []
        return og.ModelContradictionChecker(lambda p: prompts.append(p) or json.dumps(reply), 100_000, "m"), prompts

    def test_r1_the_prompt_asks_for_a_one_line_reason_with_each_piece_of_evidence(self):
        checker, prompts = self.model({"contradicts": False, "evidence": []})
        for claim in ("GSSG do chủ sở hữu duyệt.", "Câu khác."):
            checker.check(claim, T, {"id": "a1"})
        for prompt in prompts:
            asked = prompt.split(T)[1]  # after the transcript, so the words cannot come from it
            shape = asked[asked.index('{"contradicts"'):].replace("bool", "true")
            item, = json.loads(shape)["evidence"]
            self.assertEqual(set(item), {"quote", "timestamp", "reason"})
            for words in ("every evidence item", "one line", "what in the quote contradicts the claim"):
                self.assertIn(words, asked)
        self.assertEqual(len(prompts), 2)

    def test_r2_r3_a_model_reply_goes_through_the_same_rules(self):
        checker, _ = self.model({"contradicts": True, "evidence": [cite(ON_X)]})
        self.assertEqual(self.run_gate(checker=checker)["overrides"][0]["evidence"][0]["reason"], SPELLING)
        checker, _ = self.model({"contradicts": True, "evidence": [cite(ON_X, ABSENT)]})
        self.assertIn("reason", self.errors(checker)[0]["error"])


class Kept(Case):
    """R2 and R4: the finding and the report."""

    def test_r2_the_finding_holds_the_exact_string_the_model_gave(self):
        for name, reason in {"plain": SPELLING, "outer spaces": f"  {SPELLING}\t ", "NFD": NFD(SPELLING), "one word": "sai",
                             "a number as text": "5", "markup": '>> **"GSGS"** \\n {x}'}.items():
            with self.subTest(name):
                gate = self.run_items(cite(ON_X, reason))
                self.assertEqual(gate["overrides"][0]["evidence"], [
                    {"source": "contradiction-check", "quote": ON_X[0], "timestamp": ON_X[1], "reason": reason,
                     "named_captions": [CAP_X]}])
                self.assertEqual(json.loads(json.dumps(gate))["overrides"][0]["evidence"][0]["reason"], reason)

    def test_r4_a_reviewed_finding_shows_its_reason_everywhere_it_is_reported(self):
        gate = self.run_items(cite(ON_X))
        self.assert_reviewed(gate, CAP_X)
        places = {
            "overrides": gate["overrides"][0]["evidence"],
            "owner_asserted": next(r for r in gate["owner_asserted"] if r["claim_id"] == "c002")["overridden_contradictions"],
            "claim": next(c for c in gate["claims"] if c["id"] == "c002")["overridden_contradictions"],
            "caveat": next(c for c in gate["caveats"] if c["kind"] == "overridden-contradiction")["evidence"]}
        for name, evidence in places.items():
            with self.subTest(name):
                self.assertEqual([(e["quote"], e["timestamp"], e["reason"]) for e in evidence], [(*ON_X, SPELLING)])

    def test_r4_an_unreviewed_finding_shows_its_reason_in_the_report_and_the_claims_issues(self):
        gate = self.run_items(cite(OTHER, NEW))
        self.assert_unreviewed(gate, "does not hold a caption")
        issues = next(c for c in gate["claims"] if c["id"] == "c002")["issues"]
        for name, item in (("contradictions", gate["contradictions"][0]["evidence"][0]), ("issues", issues[0])):
            with self.subTest(name):
                self.assertEqual((item["quote"], item["timestamp"], item["reason"]), (*OTHER, NEW))

    def test_the_owner_decision_list_gives_the_objection_of_either_source(self):
        raw = spoken(*OTHER)
        for name, gate, expected in (("contradiction check", self.run_items(cite(OTHER, NEW)), NEW),
                                     ("ordinary review", self.run_gate(ordinary={"c002": [raw]}), raw["finding"])):
            with self.subTest(name):
                needed, = gate["owner_decisions_needed"]
                self.assertEqual((needed["claim_id"], needed["findings"][0]), ("c002", expected))

    def test_an_ordinary_finding_is_never_given_or_asked_for_a_reason(self):
        raw = {**spoken(*ON_X), "reason": "không ai hỏi"}
        item, = self.run_gate(ordinary={"c002": [raw]})["overrides"][0]["evidence"]
        self.assertEqual((item["finding"], "reason" in item), (raw["finding"], False))


class NoReason(Case):
    """R3: a contradiction without a usable reason blocks its entry."""

    def test_r3_a_reason_that_is_not_one_line_of_text_blocks_and_names_the_entry(self):
        for name, reason in UNUSABLE.items():
            with self.subTest(name):
                error, = self.errors(Replies(cite(ON_X, reason)))
                self.assertEqual(error["ref"], "a1")
                self.assertIn("1 of 1 cited items lack a usable reason", error["error"])

    def test_r3_one_item_without_a_reason_blocks_the_whole_entry(self):
        good, bad = cite(ON_X), cite(OTHER, ABSENT)
        for items in ([good, bad], [bad, good]):
            for final in (False, True):
                error, = self.errors(Replies(*items), final=final)
                self.assertEqual(error["ref"], "a1")
                self.assertIn("1 of 2 cited items lack a usable reason", error["error"])
                self.assertIn("not narrowed", error["error"])

    def test_an_unverifiable_quote_is_still_reported_as_that(self):
        invented = ("câu bịa", "00:01:20")
        error, = self.errors(Replies(cite(invented, ABSENT)))
        self.assertIn("without verbatim transcript evidence", error["error"])
        error, = self.errors(Replies(cite(ON_X, ABSENT), cite(invented)))
        self.assertIn("1 of 2 cited items are not verbatim", error["error"])

    def test_r3_without_a_contradiction_nothing_blocks_and_that_evidence_is_not_stored(self):
        checker = Replies(cite(ON_X, ABSENT), cite(OTHER, "một\nhai"), cite(WIDE_X), contradicts=False)
        gate = self.run_gate(checker=checker)
        self.assertEqual(gate["verdict"], f"provisional {QUALIFIED}")
        self.assertEqual((gate["overrides"], gate["contradictions"]), ([], []))
        stored = [e for outcome in gate["record"]["contradiction"].values() for e in outcome["evidence"]]
        self.assertEqual(stored, [cite(WIDE_X)])
        again = Replies()  # so the stored outcome can always be reused
        self.run_gate(checker=again, previous=gate)
        self.assertEqual(again.calls, [])


class Pair(Case):
    """R5 to R7, and the case D-343 describes."""

    def test_r5_the_release_record_must_hold_each_reason_as_stored(self):
        _, final = self.pair_items([cite(ON_X)], [cite(ON_X)], {"c002": [spoken(*ON_X)]})
        self.assert_confirmed(final)
        checked, ordinary = released(final)
        self.assertEqual((checked["reason"], "reason" in ordinary), (SPELLING, False))
        self.assertTrue(self.release(final, [checked, ordinary]))
        without = {k: v for k, v in checked.items() if k != "reason"}
        for name, bad in {"dropped": [without, ordinary], "null": [{**without, "reason": None}, ordinary],
                          "blank": [{**without, "reason": ""}, ordinary], "reworded": [{**without, "reason": NEW}, ordinary],
                          "one more space": [{**without, "reason": f"{SPELLING} "}, ordinary],
                          "other Unicode form": [{**without, "reason": NFD(SPELLING)}, ordinary],
                          "a list": [{**without, "reason": [SPELLING]}, ordinary],
                          "moved to finding": [{**without, "finding": SPELLING}, ordinary],
                          "added to an ordinary finding": [checked, {**ordinary, "reason": SPELLING}],
                          "blank on an ordinary finding": [checked, {**ordinary, "reason": ""}]}.items():
            with self.subTest(name):
                self.assertFalse(self.release(final, bad))

    def test_r5_a_reason_dropped_from_the_stored_list_does_not_publish(self):
        _, final = self.pair_items([cite(ON_X)], [cite(ON_X)])
        self.assertTrue(self.release(final))
        gate = json.loads(json.dumps(final))
        del gate["confirmation"]["overridden_findings"][0]["reason"]
        self.store(gate)
        self.assertFalse(self.release(gate, released(gate)))  # the result itself still carries the reason

    def test_r6_every_distinct_reason_is_listed_and_the_release_needs_each(self):
        for name, first, second, expected in (
                ("two runs", [cite(ON_X)], [cite(ON_X, NEW)], [(SPELLING, ["provisional"]), (NEW, ["final"])]),
                ("one run twice", [cite(ON_X), cite(ON_X, NEW)], [cite(ON_X)],
                 [(SPELLING, ["provisional", "final"]), (NEW, ["provisional"])]),
                ("the same reason", [cite(ON_X)], [cite(ON_X)], [(SPELLING, ["provisional", "final"])])):
            with self.subTest(name):
                _, final = self.pair_items(first, second)
                self.assert_confirmed(final)
                rows = final["confirmation"]["overridden_findings"]
                self.assertEqual([(r["reason"], r["reported_in"]) for r in rows], expected)
                self.assertEqual({(r["quote"], r["timestamp"]) for r in rows}, {ON_X})
                full = released(final)
                self.assertTrue(self.release(final, full))
                for n in range(len(full)):
                    self.assertFalse(self.release(final, full[:n] + full[n + 1:]))

    def test_r7_runs_that_differ_only_in_reason_wording_confirm_with_no_difference_listed(self):
        _, final = self.pair_items([cite(ON_X)], [cite(ON_X, NEW)])
        self.assert_confirmed(final)
        self.assertEqual(final["confirmation"]["informational_differences"], [])

    def test_r8_a_reason_copied_from_the_reviewed_finding_covers_nothing(self):
        items = [cite(ON_X), cite(OTHER, SPELLING)]
        gate = self.run_items(*items)
        self.assertEqual((self.status(gate), gate["overrides"]), ("fail", []))
        reviewed, copied = gate["contradictions"][0]["evidence"]
        self.assertEqual((reviewed["named_captions"], copied["reason"]), ([CAP_X], SPELLING))
        self.assertIn("does not hold a caption", copied["unreviewed"])
        self.assertNotIn("named_captions", copied)
        _, final = self.pair_items(items, items)
        self.assertFalse(final["confirmation"]["confirmed"])
        self.assertFalse(self.release(final))

    def test_d343_two_objections_around_one_caption_are_both_reviewed_and_told_apart(self):
        items = [cite(ON_X), cite(WIDE_X, NEW)]
        provisional, final = self.pair_items(items, items)
        for gate in (provisional, final):
            self.assertEqual(self.status(gate), "owner_asserted")
            self.assertEqual([(e["reason"], e["named_captions"]) for e in gate["overrides"][0]["evidence"]],
                             [(SPELLING, [CAP_X]), (NEW, [CAP_X])])
        self.assert_confirmed(final)
        self.assertEqual([r["reason"] for r in final["confirmation"]["overridden_findings"]], [SPELLING, NEW])
        self.assertTrue(self.release(final))


class Cached(Case):
    """R9 and R10."""

    def test_r9_a_cached_outcome_without_a_usable_reason_is_not_reused(self):
        first = self.run_items(cite(ON_X))
        for contradicts in (True, False):
            for name, reason in UNUSABLE.items():
                with self.subTest(name, contradicts=contradicts):
                    old = copy.deepcopy(first)
                    outcome = next(o for o in old["record"]["contradiction"].values() if o["contradicts"])
                    outcome.update(contradicts=contradicts, evidence=[cite(ON_X, reason)])
                    checker = Replies(cite(ON_X, NEW))
                    gate = self.run_gate(checker=checker, previous=old)
                    self.assertEqual(checker.calls, ["a1"])
                    self.assertIsNone(gate["delta"]["reuse_blocked"])  # the rules are the same; only this outcome is bad
                    self.assertEqual(gate["delta"]["contradiction_checks"],
                                     {"checked": ["a1"], "reused": ["a2"], "invalidated": ["a1"]})
                    self.assertIn({"kind": "cached-outcome-rejected", "ledger_refs": ["a1"]}, gate["caveats"])
                    self.assertEqual(gate["overrides"][0]["evidence"][0]["reason"], NEW)

    def test_r9_a_cached_outcome_with_a_reason_is_reused_with_that_reason(self):
        first, checker = self.run_items(cite(ON_X, f" {SPELLING}")), Replies(cite(ON_X, NEW))
        gate = self.run_gate(checker=checker, previous=json.loads(json.dumps(first)))
        self.assertEqual((checker.calls, gate["delta"]["contradiction_checks"]["reused"]), ([], ["a1", "a2"]))
        self.assertEqual(gate["overrides"], first["overrides"])
        self.assertEqual(gate["overrides"][0]["evidence"][0]["reason"], f" {SPELLING}")

    def test_r10_a_result_stored_under_owner_gate_8_is_not_current_not_reused_and_not_released(self):
        current = lambda: og.current_review(self.dir, "rules-1", Replies(), final=True)  # noqa: E731
        with mock.patch.object(og, "RULES_VERSION", "owner-gate-8"):
            _, old = self.pair_items([cite(ON_X)], [cite(ON_X)])
            self.assertIsNotNone(current())
            self.assertTrue(self.release(old))  # everything else about it is in order
        self.assertEqual(old["rules_version"], "owner-gate-8")
        self.assertIsNone(current())
        self.assertFalse(queue_state.publishable(self.dir))
        checker = Replies(cite(ON_X))
        again = self.run_gate(checker=checker, previous=old)
        self.assertEqual((again["rules_version"], again["delta"]["reuse_blocked"]), ("owner-gate-9", "review rules changed"))
        self.assertEqual(again["delta"]["mapping"]["reused"], [])
        self.assertEqual(checker.calls, ["a1", "a2"])


if __name__ == "__main__":
    unittest.main()
