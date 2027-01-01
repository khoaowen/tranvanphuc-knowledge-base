"""Story 3.5: owner caption-gap decisions hold when a run maps evidence quotes differently. Synthetic text only, no
model calls. Pair cases evaluate one summary, transcript and decisions file twice, with different stubbed quotes."""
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
import test_gate_reachable as tgr  # noqa: E402
import test_owner_gate as tog  # noqa: E402

T = ("[00:00:10] một hai ba\n[00:00:20] bốn năm sáu\n[00:02:00] mười một\n[00:02:05] mười hai\n"
     "[00:02:10] mười ba\n[00:05:10] bảy tám chín\n")
S = tgr.S
EDITED = S + "- Câu thêm.\n"
HASH, OTHER = tgr.sha(S), "0" * 64
MIDDLE = "00:02:00-00:02:11"  # the three captions only a wide quote covers
MIDDLE_GAPS = ["00:02:00-00:02:01", "00:02:05-00:02:06", "00:02:10-00:02:11"]


def spec(timestamp, quote):
    return {"c001": ("pass", [("00:00:10", "một hai ba")]), "c002": ("pass", [(timestamp, quote)]),
            "c003": ("pass", [("00:05:10", "bảy tám chín")])}


NARROW = spec("00:00:20", "bốn năm sáu")  # leaves all three middle captions uncovered
PART = spec("00:00:20-00:02:05", "bốn năm sáu mười một mười hai")  # leaves only 00:02:10 uncovered
WIDE = spec("00:00:20-00:02:10", "bốn năm sáu mười một mười hai mười ba")  # covers every caption
QUOTES = (NARROW, PART, WIDE)


def evidence(rng):
    lo, hi = og.parse_range(rng)
    return {"segments": {k: v["sha256"] for k, v in og.segment_inventory(T).items() if lo <= v["start"] < hi}}


def entry(disposition="reviewed", rng=MIDDLE, did="d1", sha=HASH, **over):
    """A gap decision; `sha=None` records no summary_sha256."""
    out = {"id": did, "range": rng, "disposition": disposition, "source": "owner", "rationale": "read against it",
           "date": "2026-12-16", "evidence": evidence(rng)}
    if sha is not None and disposition in ("reviewed", "to-add"):
        out["summary_sha256"] = sha
    return {**out, **over}


def accepted(rng=MIDDLE, did="d1", **over):
    return entry("accepted-omitted", rng, did, **over)


def stale(e):
    return {**e, "evidence": {"segments": {k: "f" * 64 for k in e["evidence"]["segments"]}}}


def model(disposition="to-add", sha=HASH, rng=MIDDLE, did="m1"):
    return entry(disposition, rng, did, sha, kind="model-omission")


class Case(tog.Case):
    def decide(self, *entries):
        (self.dir / "omissions-decided.json").write_text(json.dumps({"decisions": list(entries)}), encoding="utf-8")

    def run_gate(self, quotes, final=False, previous=None, summary=S, omissions=()):
        (self.dir / "summary.md").write_text(summary, encoding="utf-8")
        (self.dir / "transcript.md").write_text(T, encoding="utf-8")
        claims = fidelity.extract_claims(summary)
        rows = tgr.rows(claims, quotes)
        for row in rows[3:]:  # a claim an edit added: it passes on the first caption
            row.update(status="pass", issues=[],
                       evidence=[{"chunk": 1, "timestamp": "00:05:10", "quote": "bảy tám chín"}])
        audit = {"coverage_complete": not omissions, "omissions": list(omissions), "candidates_seen": len(omissions)}
        return og.apply(self.dir, summary.encode(), T, claims, rows, [], audit, tog.verdict, tog.Checker(), previous,
                        "rules-1", ROOT, None, final, T.encode())

    def pair(self, first, second):
        provisional = self.run_gate(first, final=False)
        return provisional, self.run_gate(second, final=True, previous=provisional)


class Fixture(Case):
    def test_the_three_quote_choices_leave_different_gaps(self):
        self.decide(accepted("00:00:10-00:00:11"))
        self.assertEqual([self.run_gate(q)["gaps"]["computed"] for q in QUOTES],
                         [MIDDLE_GAPS, MIDDLE_GAPS[2:], []])


class Reviewed(Case):
    def test_r1_r12_r15_all_settled_same_verdict_and_count_and_the_pair_confirms(self):
        self.decide(entry())
        for first, second in ((NARROW, PART), (PART, NARROW), (NARROW, WIDE), (WIDE, PART)):
            with self.subTest(first=first["c002"], second=second["c002"]):
                provisional, final = self.pair(first, second)
                self.assertEqual(provisional["verdict"], "provisional pass with 1 accepted omission")
                self.assertEqual(final["verdict"], "pass with 1 accepted omission")
                self.assertTrue(final["confirmation"]["confirmed"], final["confirmation"])
                self.assertEqual(provisional["gaps"]["accepted_ranges"], final["gaps"]["accepted_ranges"])

    def test_r12_the_count_of_an_accepted_omitted_decision_does_not_follow_the_gaps(self):
        self.decide(accepted())
        for quotes in QUOTES:
            g = self.run_gate(quotes)
            self.assertEqual(g["gaps"]["accepted_ranges"], [MIDDLE])
            self.assertEqual(g["verdict"], "provisional pass with 1 accepted omission")

    def test_a_reviewed_decision_is_reported_as_reviewed(self):
        self.decide(entry())
        g = self.run_gate(NARROW)
        decided, = g["gaps"]["decided"]
        self.assertEqual((decided["decision"], decided["disposition"], decided["range"]), ("d1", "reviewed", [MIDDLE]))
        self.assertIn({"kind": "reviewed-captions", "decision": "d1", "range": [MIDDLE]}, g["caveats"])

    def test_r2_a_review_of_another_summary_is_not_applied(self):
        self.decide(entry(sha=OTHER))
        g = self.run_gate(NARROW)
        self.assertEqual(g["gaps"]["pending"], MIDDLE_GAPS)
        self.assertFalse(g["coverage_complete"])
        self.assertEqual(g["verdict"], "provisional fail")
        self.assertEqual(g["gaps"]["accepted_ranges"], [])
        self.assertEqual(g["gaps"]["decided"], [])
        self.assertEqual([r["decision"] for r in g["gaps"]["not_applied"]], ["d1"])
        self.assertIn("review-not-applied", [c["kind"] for c in g["caveats"]])

    def test_r2_editing_the_summary_ends_a_review(self):
        self.decide(entry())
        self.assertTrue(self.run_gate(NARROW)["coverage_complete"])
        g = self.run_gate(NARROW, summary=EDITED)
        self.assertEqual(g["gaps"]["pending"], MIDDLE_GAPS)

    def test_r3_a_changed_caption_blocks_whatever_the_disposition_and_the_quotes(self):
        for disposition in ("reviewed", "accepted-omitted", "to-add", "covered"):
            for sha in (HASH, OTHER):
                for quotes in QUOTES:
                    with self.subTest(disposition=disposition, sha=sha, quotes=quotes["c002"]):
                        self.decide(stale(entry(disposition, sha=sha)))
                        g = self.run_gate(quotes)
                        self.assertEqual([(c["decision"], c["range"]) for c in g["gaps"]["changed_evidence"]],
                                         [("d1", [MIDDLE])])
                        self.assertFalse(g["coverage_complete"])
                        self.assertEqual(g["verdict"], "provisional fail")

    def test_r4_a_never_decided_caption_uncovered_in_a_run_is_pending(self):
        self.decide(entry(rng="00:02:00-00:02:06"))
        for quotes in (NARROW, PART):
            g = self.run_gate(quotes)
            self.assertEqual(g["gaps"]["pending"], ["00:02:10-00:02:11"])
            self.assertFalse(g["coverage_complete"])
            self.assertEqual(g["verdict"], "provisional fail")

    def test_r4_the_pair_does_not_confirm_when_either_run_leaves_it_uncovered(self):
        self.decide(entry(rng="00:02:00-00:02:06"))
        for first, second in ((NARROW, WIDE), (WIDE, NARROW), (PART, WIDE), (WIDE, PART)):
            with self.subTest(first=first["c002"], second=second["c002"]):
                _, final = self.pair(first, second)
                self.assertFalse(final["confirmation"]["confirmed"])
                self.assertIn("undecided_ranges", [u["field"] for u in final["confirmation"]["unresolved"]])
                self.assertNotIn(final["verdict"], ("pass", "pass with 1 accepted omission"))

    def test_r5_a_review_over_a_live_to_add_is_a_conflict_even_when_fully_covered(self):
        self.decide(entry(), entry("to-add", "00:02:05-00:02:06", "d2"))
        g = self.run_gate(WIDE)
        self.assertEqual(g["gaps"]["conflicts"], [{"range": ["00:02:05-00:02:06"], "decisions": ["d1", "d2"],
                                                   "dispositions": ["reviewed", "to-add"]}])
        self.assertFalse(g["coverage_complete"])

    def test_r5_a_conflict_blocks_by_itself_and_a_released_to_add_still_conflicts(self):
        for accepting in (entry(), accepted()):
            with self.subTest(accepting["disposition"]):
                self.decide(accepting, entry("to-add", "00:02:05-00:02:06", "d2", OTHER))
                g = self.run_gate(WIDE)
                self.assertEqual(g["gaps"]["to_add"], [])
                self.assertEqual(g["gaps"]["pending"], [])
                self.assertEqual(len(g["gaps"]["conflicts"]), 1)
                self.assertFalse(g["coverage_complete"])
                self.assertEqual(g["verdict"], "provisional fail")

    def test_r5_the_conflicting_captions_are_not_settled(self):
        self.decide(entry(), accepted("00:02:05-00:02:06", "d2"))
        g = self.run_gate(NARROW)
        self.assertEqual(g["gaps"]["pending"], ["00:02:05-00:02:06"])
        self.assertEqual(g["gaps"]["accepted_ranges"], ["00:02:00-00:02:05", "00:02:06-00:02:11"])

    def test_a_review_not_applied_does_not_conflict(self):
        self.decide(entry(sha=OTHER), accepted(did="d2"))
        self.assertEqual(self.run_gate(NARROW)["gaps"]["conflicts"], [])

    def test_r6_a_malformed_review_is_an_error_naming_the_entry(self):
        bad = {"missing": entry(sha=None), "empty": entry(sha=""), "short": entry(sha="abc"),
               "not hex": entry(sha="z" * 64), "not text": entry(sha=12), "upper": entry(sha="A" * 64),
               "trailing newline": entry(sha=HASH + "\n"),
               "malformed to-add hash": entry("to-add", sha="nope"),
               "null to-add hash": entry("to-add", sha=None, summary_sha256=None),
               "malformed model to-add hash": model(sha="nope") | {"id": "d1"}}
        for name, e in bad.items():
            with self.subTest(name):
                self.decide(e)
                with self.assertRaises(og.OwnerGateError) as ctx:
                    self.run_gate(WIDE)
                self.assertEqual([x["ref"] for x in ctx.exception.errors], ["d1"])
                self.assertIn("summary_sha256", ctx.exception.errors[0]["error"])

    def test_reviewed_is_not_a_model_disposition(self):
        self.decide(model("reviewed"))
        with self.assertRaises(og.OwnerGateError) as ctx:
            self.run_gate(WIDE)
        self.assertIn("disposition must be one of", str(ctx.exception))


class GapToAdd(Case):
    def test_r9_blocks_with_a_narrow_and_with_a_wide_quote(self):
        self.decide(entry("to-add"))
        for quotes in QUOTES:
            with self.subTest(quotes["c002"]):
                g = self.run_gate(quotes)
                self.assertEqual([(c["decision"], c["range"]) for c in g["gaps"]["to_add"]], [("d1", [MIDDLE])])
                self.assertFalse(g["coverage_complete"])
                self.assertEqual(g["verdict"], "provisional fail")

    def test_r10_after_an_edit_uncovered_captions_are_pending(self):
        self.decide(entry("to-add", sha=OTHER))
        g = self.run_gate(NARROW)
        self.assertEqual(g["gaps"]["to_add"], [])
        self.assertEqual(g["gaps"]["pending"], MIDDLE_GAPS)
        self.assertFalse(g["coverage_complete"])

    def test_r10_after_an_edit_full_coverage_does_not_block(self):
        self.decide(entry("to-add"))
        self.assertFalse(self.run_gate(WIDE)["coverage_complete"])
        g = self.run_gate(WIDE, summary=EDITED)
        self.assertTrue(g["coverage_complete"], g["gaps"])
        self.assertEqual(g["verdict"], "provisional pass")  # a to-add is not an accepting decision
        self.assertEqual([(r["decision"], r["range"]) for r in g["gaps"]["to_add_released"]], [("d1", [MIDDLE])])
        self.assertIn("to-add-released", [c["kind"] for c in g["caveats"]])

    def test_r11_without_a_summary_hash_blocks_at_full_coverage(self):
        self.decide(entry("to-add", sha=None))
        for summary in (S, EDITED):
            g = self.run_gate(WIDE, summary=summary)
            self.assertEqual([c["decision"] for c in g["gaps"]["to_add"]], ["d1"])
            self.assertIn("replace", g["gaps"]["to_add"][0]["note"])
            self.assertFalse(g["coverage_complete"])


class DecisionDerivedOutputs(Case):
    def test_r13_different_gap_boundaries_give_identical_decision_ranges(self):
        entries = [accepted("00:02:00-00:02:11", "d1"), entry("to-add", "00:02:05-00:02:11", "d2"),
                   stale(accepted("00:05:10-00:05:11", "d3")), entry(rng="00:00:10-00:00:11", did="d4")]
        self.decide(*entries)
        runs = [self.run_gate(q)["gaps"] for q in QUOTES]
        for key in ("decided", "summarised", "to_add", "to_add_released", "conflicts", "changed_evidence",
                    "accepted_ranges", "summarised_ranges", "not_applied"):
            with self.subTest(key):
                self.assertEqual(runs[0][key], runs[1][key])
                self.assertEqual(runs[0][key], runs[2][key])
        self.assertEqual(runs[2]["conflicts"][0]["range"], ["00:02:05-00:02:11"])
        self.assertEqual(runs[2]["accepted_ranges"], ["00:00:10-00:00:11", "00:02:00-00:02:05"])
        self.assertNotEqual(runs[0]["computed"], runs[2]["computed"])

    def test_r14_full_coverage_with_an_accepting_decision_is_qualified(self):
        for e in (accepted(), entry()):
            with self.subTest(e["disposition"]):
                self.decide(e)
                g = self.run_gate(WIDE)
                self.assertEqual(g["gaps"]["computed"], [])
                self.assertEqual(g["verdict"], "provisional pass with 1 accepted omission")

    def test_a_decision_no_gap_used_is_not_coverage_evidence_for_criterion_2(self):
        self.decide(accepted())
        self.assertFalse(og._has_coverage_evidence("omissions-decided.json", self.run_gate(WIDE)))
        self.assertTrue(og._has_coverage_evidence("omissions-decided.json", self.run_gate(NARROW)))


class ModelToAdd(Case):
    def test_r20_blocks_with_a_narrow_and_with_a_wide_quote(self):
        self.decide(accepted(), model())
        for quotes in QUOTES:
            with self.subTest(quotes["c002"]):
                g = self.run_gate(quotes)
                self.assertTrue(g["segment_coverage_complete"])
                self.assertEqual(g["model_decisions"]["decisions"][0]["state"], "to-add")
                self.assertFalse(g["coverage_complete"])
                self.assertEqual(g["verdict"], "provisional fail")

    def test_r20_the_pair_does_not_confirm(self):
        self.decide(accepted(), model())
        _, final = self.pair(NARROW, WIDE)
        self.assertFalse(final["confirmation"]["confirmed"])

    def test_r21_after_an_edit_passing_claims_coverage_decides(self):
        self.decide(accepted(), model(sha=OTHER))
        for quotes, state in ((NARROW, "to-add"), (PART, "to-add"), (WIDE, "resolved")):
            with self.subTest(quotes["c002"]):
                g = self.run_gate(quotes)
                self.assertEqual(g["model_decisions"]["decisions"][0]["state"], state)
                self.assertEqual(g["coverage_complete"], state == "resolved")

    def test_r21_coverage_by_a_claim_that_did_not_pass_does_not_resolve_it(self):
        self.decide(accepted(), model(sha=OTHER))
        g = self.run_gate(dict(WIDE, c002=("flag", WIDE["c002"][1])))
        self.assertEqual(g["model_decisions"]["decisions"][0]["state"], "to-add")

    def test_r22_without_a_summary_hash_blocks_at_full_coverage(self):
        self.decide(accepted(), model(sha=None))
        for summary in (S, EDITED):
            g = self.run_gate(WIDE, summary=summary)
            self.assertEqual(g["model_decisions"]["decisions"][0]["state"], "to-add")
            self.assertFalse(g["coverage_complete"])


class KindsStayApart(Case):
    OMISSION = {"topic": "chuyện", "quote": "mười một", "timestamp": "00:02:00"}

    def test_a_reviewed_entry_never_settles_a_model_omission(self):
        self.decide(entry())
        g = self.run_gate(NARROW, omissions=[self.OMISSION])
        self.assertTrue(g["segment_coverage_complete"])
        self.assertEqual([n["status"] for n in g["model_omissions_needed"]], ["undecided"])
        self.assertFalse(g["coverage_complete"])

    def test_a_model_entry_never_settles_a_gap(self):
        self.decide(model("accepted-omitted"))
        g = self.run_gate(NARROW, omissions=[self.OMISSION])
        self.assertEqual(g["model_omissions_needed"], [])
        self.assertEqual(g["gaps"]["pending"], MIDDLE_GAPS)
        self.assertFalse(g["coverage_complete"])


class Compatibility(Case):
    def test_r16_an_existing_shape_file_loads_unedited_as_accepted_omitted(self):
        self.decide(accepted())
        path = self.dir / "omissions-decided.json"
        before = path.read_bytes()
        self.assertNotIn(b"summary_sha256", before)
        g = self.run_gate(NARROW)
        self.assertEqual(g["gaps"]["decided"][0]["disposition"], "accepted-omitted")
        self.assertTrue(g["coverage_complete"])
        self.assertEqual(path.read_bytes(), before)

    def test_r17_accepted_omitted_is_never_treated_as_reviewed(self):
        # Even with a summary hash that does not match, it stays applied: the binding is for `reviewed` alone.
        self.decide(accepted(summary_sha256=OTHER))
        g = self.run_gate(NARROW)
        self.assertEqual(g["gaps"]["decided"][0]["disposition"], "accepted-omitted")
        self.assertEqual(g["gaps"]["not_applied"], [])
        self.assertIn({"kind": "accepted-omission", "decision": "d1", "range": [MIDDLE]}, g["caveats"])

    def test_r18_a_result_stored_under_the_previous_rules_version_is_not_reused(self):
        self.decide(entry())
        with mock.patch.object(og, "RULES_VERSION", "owner-gate-5"):
            old = self.run_gate(NARROW)
        review = self.dir / "review.md"
        review.write_text(json.dumps({"verdict": old["verdict"], "summary_sha256": HASH, "owner_gate": old}),
                          encoding="utf-8")
        with mock.patch.object(og, "RULES_VERSION", "owner-gate-5"):
            self.assertIsNotNone(og.current_review(self.dir, "rules-1", tog.Checker()))
        self.assertIsNone(og.current_review(self.dir, "rules-1", tog.Checker()))
        again = self.run_gate(NARROW, final=False, previous=old)
        self.assertTrue(again["delta"]["reuse_blocked"])
        self.assertEqual(again["delta"]["mapping"]["reused"], [])
        self.assertEqual(again["rules_version"], "owner-gate-10")


if __name__ == "__main__":
    unittest.main()
