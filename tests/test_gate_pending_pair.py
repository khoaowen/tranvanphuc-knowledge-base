"""Story 3.6: a pending caption in either run blocks pair confirmation. Synthetic text only, no model calls. Pair cases
evaluate one summary, transcript and decisions file twice (provisional, then final) with stubbed quotes."""
import json
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))
import owner_gate as og  # noqa: E402
import test_gate_quote_drift as tqd  # noqa: E402
import test_owner_gate as tog  # noqa: E402
from test_gate_quote_drift import MIDDLE_GAPS, NARROW, PART, WIDE  # noqa: E402

LAST = "00:02:10-00:02:11"  # the one middle caption a PART quote leaves uncovered
FIRST_TWO = "00:02:00-00:02:06"  # a decision over the other two middle captions
ELSEWHERE = "00:00:10-00:00:11"  # a decision over a caption every quote covers; no middle caption is decided


def fields(confirmation):
    return [u["field"] for u in confirmation["unresolved"]]


def reverted(*runs):
    """The pending-caption check switched off: what the pair reads without story 3.6."""
    return []


class Case(tqd.Case):
    def assert_pending(self, final, expected):
        self.assertEqual(final["confirmation"]["pending_captions_needed"], expected)
        self.assertEqual(final["pending_captions_needed"], expected)  # copied to the final result for the owner (R3)


class SharedPending(Case):
    def test_r1_r3_the_same_never_decided_caption_uncovered_in_both_runs_does_not_confirm(self):
        self.decide(tqd.entry(rng=FIRST_TWO))
        for first, second in ((NARROW, NARROW), (NARROW, PART), (PART, NARROW)):
            with self.subTest(first=first["c002"], second=second["c002"]):
                provisional, final = self.pair(first, second)
                self.assertEqual(provisional["gaps"]["pending"], [LAST])
                self.assertEqual(final["gaps"]["pending"], [LAST])
                self.assertFalse(final["confirmation"]["confirmed"], final["confirmation"])
                self.assertEqual(final["confirmation"]["unresolved"], [])
                self.assert_pending(final, [{"range": LAST, "pending_in": ["provisional", "final"]}])
                self.assertEqual((provisional["verdict"], final["verdict"]), ("provisional fail", "fail"))

    def test_r1_r3_with_no_middle_caption_decided_every_shared_pending_range_is_listed(self):
        self.decide(tqd.entry(rng=ELSEWHERE))
        _, final = self.pair(NARROW, NARROW)
        self.assertFalse(final["confirmation"]["confirmed"])
        self.assertEqual(final["confirmation"]["unresolved"], [])
        self.assert_pending(final, [{"range": r, "pending_in": ["provisional", "final"]} for r in MIDDLE_GAPS])


def undecided_without_pending(gate, real=og._undecided):
    """The 3.3 undecided-ranges rule with its `pending` part switched off, so a pair that differs only in what one run
    leaves pending reads no `unresolved` field and only the story 3.6 check can stop it confirming."""
    return {k: v for k, v in real(gate).items() if k != "pending"}


class PendingInOneRun(Case):
    """Runs that disagree on what is pending also differ in `undecided_ranges` (3.3, unchanged), so these pairs read
    unresolved as before; the new check adds the owner list and never adds an `unresolved` field. Because 3.3 already
    blocks them, each test also runs `assert_pending_alone_blocks`, which isolates the new check: it fails when only the
    pending term of `confirmed` is removed."""

    def assert_pending_alone_blocks(self, pending_in):
        provisional = self.run_gate(NARROW)
        final = self.run_gate(PART, final=True, previous=provisional)
        runs = {"provisional": provisional, "final": final}
        for name, gate in runs.items():
            self.assertEqual(gate["gaps"]["pending"], [LAST])
            if name != pending_in:
                gate["gaps"]["pending"] = []  # the only difference between the runs: one leaves LAST pending
        with mock.patch.object(og, "_undecided", undecided_without_pending):
            result = og.confirm_full(provisional, final)
            self.assertEqual(result["unresolved"], [], result)
            self.assertEqual(result["owner_decisions_needed"], [])
            self.assertEqual(result["model_omissions_needed"], [])
            self.assertEqual(result["pending_captions_needed"], [{"range": LAST, "pending_in": [pending_in]}])
            self.assertFalse(result["confirmed"], result)
            runs[pending_in]["gaps"]["pending"] = []  # control: with nothing pending the same pair confirms
            self.assertTrue(og.confirm_full(provisional, final)["confirmed"])

    def test_r2_r3_pending_in_the_provisional_run_only_does_not_confirm(self):
        self.decide(tqd.entry(rng=FIRST_TWO))
        for first in (NARROW, PART):
            with self.subTest(first=first["c002"]):
                _, final = self.pair(first, WIDE)
                self.assertFalse(final["confirmation"]["confirmed"])
                self.assert_pending(final, [{"range": LAST, "pending_in": ["provisional"]}])
                self.assertEqual(fields(final["confirmation"]), ["verdict", "coverage_complete", "undecided_ranges"])
        with self.subTest("pending check alone"):
            self.assert_pending_alone_blocks("provisional")

    def test_r2_r3_pending_in_the_final_run_only_does_not_confirm(self):
        self.decide(tqd.entry(rng=FIRST_TWO))
        for second in (NARROW, PART):
            with self.subTest(second=second["c002"]):
                _, final = self.pair(WIDE, second)
                self.assertFalse(final["confirmation"]["confirmed"])
                self.assert_pending(final, [{"range": LAST, "pending_in": ["final"]}])
                self.assertEqual(fields(final["confirmation"]), ["verdict", "coverage_complete", "undecided_ranges"])
        with self.subTest("pending check alone"):
            self.assert_pending_alone_blocks("final")


class AllSettled(Case):
    def test_r4_every_caption_settled_or_covered_in_both_runs_confirms(self):
        self.decide(tqd.entry())
        for first, second in ((NARROW, PART), (PART, WIDE), (WIDE, NARROW)):
            with self.subTest(first=first["c002"], second=second["c002"]):
                _, final = self.pair(first, second)
                self.assertTrue(final["confirmation"]["confirmed"], final["confirmation"])
                self.assert_pending(final, [])
                self.assertEqual(final["verdict"], "pass with 1 accepted omission")

    def test_r4_every_caption_covered_by_the_quotes_of_both_runs_confirms(self):
        self.decide(tqd.entry(rng=ELSEWHERE))
        _, final = self.pair(WIDE, WIDE)
        self.assertTrue(final["confirmation"]["confirmed"], final["confirmation"])
        self.assert_pending(final, [])
        self.assertEqual(final["gaps"]["computed"], [])


class Verdicts(Case):
    CASES = {"R1 shared": (FIRST_TWO, NARROW, PART), "R2 provisional only": (FIRST_TWO, NARROW, WIDE),
             "R2 final only": (FIRST_TWO, WIDE, PART), "R4 settled": (tqd.MIDDLE, NARROW, WIDE)}

    def test_r5_each_run_verdict_equals_the_verdict_with_the_check_reverted(self):
        for name, (rng, first, second) in self.CASES.items():
            with self.subTest(name):
                self.decide(tqd.entry(rng=rng))
                with mock.patch.object(og, "pending_captions_needed", reverted):
                    old_provisional, old_final = self.pair(first, second)
                provisional, final = self.pair(first, second)
                self.assertEqual(provisional["verdict"], old_provisional["verdict"])
                self.assertEqual(final["verdict"], old_final["verdict"])
                self.assertEqual(final["confirmation"]["unresolved"], old_final["confirmation"]["unresolved"])
                self.assertEqual(final.get("unresolved"), old_final.get("unresolved"))
                if name == "R1 shared":  # the switch took effect: only the pending check stops this pair confirming
                    self.assertIs(old_final["confirmation"]["confirmed"], True, old_final["confirmation"])
                    self.assertIs(final["confirmation"]["confirmed"], False, final["confirmation"])

    def test_r5_a_shared_pending_caption_never_makes_the_final_verdict_unresolved(self):
        self.decide(tqd.entry(rng=FIRST_TWO))
        _, final = self.pair(NARROW, PART)
        self.assertNotEqual(final["verdict"], og.UNRESOLVED)
        self.assertNotIn("unresolved", final)
        self.assertNotIn("pending_captions_needed", fields(final["confirmation"]))


class Direct(Case):
    def test_pending_captions_needed_merges_ranges_across_runs_sorted_by_range(self):
        provisional = {"gaps": {"pending": ["00:03:00-00:03:01", "00:01:00-00:01:01"]}}
        final = {"gaps": {"pending": ["00:01:00-00:01:01", "00:02:00-00:02:01"]}}
        self.assertEqual(og.pending_captions_needed(("provisional", provisional), ("final", final)),
                         [{"range": "00:01:00-00:01:01", "pending_in": ["provisional", "final"]},
                          {"range": "00:02:00-00:02:01", "pending_in": ["final"]},
                          {"range": "00:03:00-00:03:01", "pending_in": ["provisional"]}])
        self.assertEqual(og.pending_captions_needed(("provisional", {}), ("final", {"gaps": {"pending": None}})), [])

    def test_touching_captions_merged_differently_are_split_so_each_row_names_every_run_that_leaves_it_pending(self):
        """Decision inbox D-009: captions 00:02:10 and 00:02:11 sit exactly one second apart. The provisional run leaves
        both uncovered, so its gaps merge into one range; the final run leaves only 00:02:10. Caption 00:02:10 is
        pending in both runs and must appear in one row naming both, never in two rows that each name one run."""
        provisional = {"gaps": og.reconcile(og.merge([(130, 131), (131, 132)]), [])}
        final = {"gaps": og.reconcile(og.merge([(130, 131)]), [])}
        self.assertEqual(provisional["gaps"]["pending"], ["00:02:10-00:02:12"])
        self.assertEqual(final["gaps"]["pending"], ["00:02:10-00:02:11"])
        rows = og.pending_captions_needed(("provisional", provisional), ("final", final))
        self.assertEqual(rows, [{"range": "00:02:10-00:02:11", "pending_in": ["provisional", "final"]},
                                {"range": "00:02:11-00:02:12", "pending_in": ["provisional"]}])
        spans = [og.parse_range(row["range"]) for row in rows]
        self.assertEqual(og.merge(spans), [(130, 132)])
        self.assertEqual(sum(b - a for a, b in spans), 2)  # no caption is listed twice
        # the same split holds the other way round and with a third, unrelated range in one run only
        final["gaps"]["pending"] = ["00:02:11-00:02:12", "00:03:00-00:03:01"]
        self.assertEqual(og.pending_captions_needed(("provisional", provisional), ("final", final)),
                         [{"range": "00:02:10-00:02:11", "pending_in": ["provisional"]},
                          {"range": "00:02:11-00:02:12", "pending_in": ["provisional", "final"]},
                          {"range": "00:03:00-00:03:01", "pending_in": ["final"]}])

    def test_confirm_full_confirms_the_same_pair_once_nothing_is_pending(self):
        self.decide(tqd.entry(rng=FIRST_TWO))
        provisional = self.run_gate(NARROW)
        final = self.run_gate(PART, final=True, previous=provisional)
        self.assertFalse(og.confirm_full(provisional, final)["confirmed"])
        for gate in (provisional, final):  # the only difference: neither run leaves a caption pending
            gate["gaps"]["pending"] = []
        result = og.confirm_full(provisional, final)
        self.assertTrue(result["confirmed"], result)
        self.assertEqual(result["pending_captions_needed"], [])

    def test_a_failing_claim_still_stops_confirmation_when_nothing_is_pending(self):
        """The owner-decision term stands on its own: the existing failing-claim pair tests build on a quote spec that
        also leaves captions pending, so since story 3.6 they would pass without it; this pair has nothing pending."""
        self.decide(tqd.entry(rng=FIRST_TWO))
        provisional = self.run_gate(NARROW)
        final = self.run_gate(PART, final=True, previous=provisional)
        for gate in (provisional, final):  # the runs agree; one claim fails the transcript match in both
            gate["gaps"]["pending"] = []
            gate["claims"][0]["status"] = "fail"
        result = og.confirm_full(provisional, final)
        self.assertEqual(result["unresolved"], [])
        self.assertEqual(result["pending_captions_needed"], [])
        self.assertEqual(result["model_omissions_needed"], [])
        self.assertEqual([i["claim_id"] for i in result["owner_decisions_needed"]], [final["claims"][0]["id"]])
        self.assertFalse(result["confirmed"], result)


class FinalWithoutPair(Case):
    """Code review F2 (owner-approved option a): a final result that is not compared with a bound provisional run
    still carries `pending_captions_needed`, like `owner_decisions_needed`, so an absent key never stands for "none"."""

    def test_an_unconfirmed_final_result_lists_its_own_pending_captions(self):
        self.decide(tqd.entry(rng=FIRST_TWO))
        final = self.run_gate(NARROW, final=True, previous=None)
        self.assertEqual(final["verdict"], og.UNCONFIRMED)
        self.assertIsNone(final["confirmation"])
        self.assertIn("owner_decisions_needed", final)
        self.assertEqual(final["pending_captions_needed"], [{"range": LAST, "pending_in": ["final"]}])
        self.decide(tqd.entry())  # control: with every caption settled the key is still there, and empty
        self.assertEqual(self.run_gate(NARROW, final=True, previous=None)["pending_captions_needed"], [])

    def test_a_final_result_carrying_an_earlier_unresolved_lists_its_own_pending_captions(self):
        self.decide(tqd.entry(rng=FIRST_TWO))
        _, unresolved = self.pair(WIDE, NARROW)
        self.assertEqual(unresolved["verdict"], og.UNRESOLVED)
        again = self.run_gate(NARROW, final=True, previous=unresolved)
        self.assertEqual(again["verdict"], og.UNRESOLVED)
        self.assertIsNone(again["confirmation"])
        self.assertEqual(again["unresolved"], unresolved["unresolved"])
        self.assertIn("owner_decisions_needed", again)
        self.assertEqual(again["pending_captions_needed"], [{"range": LAST, "pending_in": ["final"]}])
        again = self.run_gate(WIDE, final=True, previous=unresolved)  # nothing pending in this run: key present, empty
        self.assertEqual(again["verdict"], og.UNRESOLVED)
        self.assertEqual(again["pending_captions_needed"], [])


class Supersedes(Case):
    """Code review F3 (owner-approved option a): the record of what a `--new-pair` run replaces keeps the old result's
    `pending_captions_needed` next to its `owner_decisions_needed`."""

    def new_pair(self, quotes, previous):
        """`run_gate` for a provisional run started with --new-pair (same summary, transcript and stubbed quotes)."""
        real_apply = og.apply
        with mock.patch.object(og, "apply", lambda *a, **k: real_apply(*a, **k, new_pair=True)):
            return self.run_gate(quotes, final=False, previous=previous)

    def test_the_supersedes_record_keeps_the_old_pending_captions(self):
        self.decide(tqd.entry(rng=FIRST_TWO))
        _, unresolved = self.pair(WIDE, NARROW)
        self.assertEqual(unresolved["verdict"], og.UNRESOLVED)
        self.assertEqual(unresolved["pending_captions_needed"], [{"range": LAST, "pending_in": ["final"]}])
        fresh = self.new_pair(WIDE, unresolved)
        self.assertEqual(fresh["supersedes"]["pending_captions_needed"], unresolved["pending_captions_needed"])
        self.assertEqual(fresh["supersedes"]["owner_decisions_needed"], unresolved["owner_decisions_needed"])
        final = self.run_gate(WIDE, final=True, previous=fresh)  # the fresh pair's final result keeps the record
        self.assertEqual(final["supersedes"], fresh["supersedes"])
        older = {k: v for k, v in unresolved.items() if k != "pending_captions_needed"}  # stored before story 3.6
        self.assertEqual(self.new_pair(WIDE, older)["supersedes"]["pending_captions_needed"], [])


class RulesVersion(Case):
    def test_r6_a_result_stored_under_owner_gate_6_is_not_reused(self):
        self.decide(tqd.entry())
        with mock.patch.object(og, "RULES_VERSION", "owner-gate-6"):
            old = self.run_gate(NARROW)
        self.assertEqual(old["rules_version"], "owner-gate-6")
        (self.dir / "review.md").write_text(
            json.dumps({"verdict": old["verdict"], "summary_sha256": tqd.HASH, "owner_gate": old}), encoding="utf-8")
        with mock.patch.object(og, "RULES_VERSION", "owner-gate-6"):
            self.assertIsNotNone(og.current_review(self.dir, "rules-1", tog.Checker()))
        self.assertIsNone(og.current_review(self.dir, "rules-1", tog.Checker()))
        again = self.run_gate(NARROW, final=False, previous=old)
        self.assertTrue(again["delta"]["reuse_blocked"])
        self.assertEqual(again["delta"]["mapping"]["reused"], [])
        self.assertEqual(again["rules_version"], "owner-gate-10")


if __name__ == "__main__":
    unittest.main()
