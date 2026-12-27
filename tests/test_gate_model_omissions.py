"""Story 3.4: owner decisions on model-coverage omissions, stable across provisional and final runs. Synthetic text
only, no model calls."""
import contextlib
import copy
import io
import json
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))
import draft_omissions  # noqa: E402
import fidelity  # noqa: E402
import owner_gate as og  # noqa: E402
import queue_state  # noqa: E402
import test_gate_decide_pair as tgd  # noqa: E402
import test_gate_reachable as tgr  # noqa: E402
import test_owner_gate as tog  # noqa: E402

T = ("[00:00:10] một hai ba\n[00:00:20] bốn năm sáu\n[00:02:00] mười một\n[00:02:05] mười hai\n"
     "[00:05:10] bảy tám chín\n")
S = tgr.S
ALL = {"c001": ("pass", [("00:00:10", "một hai ba")]), "c002": ("pass", [("00:00:20", "bốn năm sáu")]),
       "c003": ("pass", [("00:05:10", "bảy tám chín")])}
QUALIFIED_ONE = "pass with 1 accepted omission"
# Story 3.5: a to-add is released to the coverage rule only after the summary changed, so the to-adds of the coverage
# tests below are recorded against another summary.
EARLIER = "0" * 64


def evidence(rng, transcript=T):
    lo, hi = og.parse_range(rng)
    return {"segments": {k: v["sha256"] for k, v in og.segment_inventory(transcript).items()
                         if v["start"] < hi and lo <= v["start"]}}


def gap(rng="00:02:00-00:02:06", **over):
    return {"id": "g1", "range": rng, "disposition": "accepted-omitted", "source": "owner",
            "rationale": "captions off topic", "date": "2026-12-16", "evidence": evidence(rng), **over}


def model(rng="00:02:00-00:02:06", disposition="accepted-omitted", **over):
    return {"id": "m1", "kind": "model-omission", "range": rng, "disposition": disposition, "source": "owner",
            "rationale": "a side story", "date": "2026-12-16", "evidence": evidence(rng), **over}


# The words actually spoken at each timestamp: an omission is located by where its quote occurs.
QUOTES = {"00:00:20": "bốn năm sáu", "00:02:05": "mười hai", "00:02:00-00:02:05": "mười một mười hai",
          "00:00:10-00:00:20": "một hai ba bốn năm sáu",
          "00:00:10-00:05:10": "một hai ba bốn năm sáu mười một mười hai bảy tám chín"}


def omission(timestamp="00:02:00", topic="chuyện bên lề"):
    return {"topic": topic, "quote": QUOTES.get(timestamp, "mười một"), "timestamp": timestamp}


def audit(*omissions):
    return {"coverage_complete": not omissions, "omissions": list(omissions), "candidates_seen": len(omissions)}


class Case(tog.Case):
    T = T

    def decide(self, *entries):
        (self.dir / "omissions-decided.json").write_text(json.dumps({"decisions": list(entries)}), encoding="utf-8")

    def run_gate(self, *omissions, final=True, spec=ALL, previous=None, new_pair=False):
        """One run through the real entry point, with the files the gate binds to on disk."""
        (self.dir / "summary.md").write_text(S, encoding="utf-8")
        (self.dir / "transcript.md").write_text(self.T, encoding="utf-8")
        claims = fidelity.extract_claims(S)
        return og.apply(self.dir, S.encode(), self.T, claims, tgr.rows(claims, spec), [], audit(*omissions), tog.verdict,
                        tog.Checker(), previous, "rules-1", ROOT, None, final, self.T.encode(), new_pair)

    def pair(self, provisional=(), final=(), spec=ALL):
        first = self.run_gate(*provisional, final=False, spec=spec)
        return first, self.run_gate(*final, spec=spec, previous=first)


class NoDecision(Case):
    def test_a_model_omission_fails_as_before(self):
        self.decide(gap())
        g = self.run_gate(omission(), final=False)
        self.assertEqual(g["verdict"], "provisional fail")
        self.assertFalse(g["coverage_complete"])
        self.assertIn("model-coverage-omission", [c["kind"] for c in g["caveats"]])

    def test_an_incomplete_audit_naming_nothing_is_never_cleared_by_decisions(self):
        self.decide(gap(), model())
        claims = fidelity.extract_claims(S)
        (self.dir / "summary.md").write_text(S, encoding="utf-8")
        g = og.evaluate(self.dir, S.encode(), T, claims, tgr.rows(claims, ALL), [],
                        {"coverage_complete": False, "omissions": []}, tog.verdict, tog.Checker(), None, "rules-1",
                        ROOT, None, True, T.encode())
        self.assertFalse(g["coverage_complete"])


class Accepted(Case):
    def test_one_accepted_omission_makes_a_final_run_qualified(self):
        self.decide(gap(), model())
        _, final = self.pair([omission()], [omission()])
        self.assertEqual(final["verdict"], QUALIFIED_ONE)
        self.assertTrue(final["coverage_complete"])
        self.assertFalse(final["model_coverage_complete"])  # the audit's own answer is kept

    def test_the_raw_omissions_stay_unmodified(self):
        self.decide(gap(), model())
        g = self.run_gate(omission(), final=False)
        self.assertEqual(g["model_coverage"]["omissions"], [omission()])

    def test_an_accepted_omission_qualifies_even_without_an_accepted_gap(self):
        self.decide(gap(), model("00:00:20-00:00:21"))
        g = self.run_gate(omission("00:00:20"), final=False)
        self.assertEqual(g["verdict"], "provisional pass with 2 accepted omissions")  # the gap decision's range + the model decision

    def test_re_reported_with_a_shifted_range_inside_the_decision_confirms(self):
        self.decide(gap(), model())
        _, final = self.pair([omission("00:02:00", "một chuyện")], [omission("00:02:05", "chuyện khác hẳn")])
        self.assertTrue(final["confirmation"]["confirmed"], final["confirmation"])
        self.assertEqual(final["verdict"], QUALIFIED_ONE)
        self.assertEqual(final["confirmation"]["model_omissions_needed"], [])

    def test_not_re_reported_is_no_disagreement(self):
        self.decide(gap(), model())
        _, final = self.pair([omission()], [])
        self.assertTrue(final["confirmation"]["confirmed"], final["confirmation"])
        self.assertEqual(final["verdict"], QUALIFIED_ONE)
        row, = final["confirmation"]["model_omission_decisions"]
        self.assertEqual(row["reported_in"], ["provisional"])

    def test_two_different_subsets_of_the_same_accepted_omissions_confirm(self):
        self.decide(gap(), model("00:02:00-00:02:01"), model("00:02:05-00:02:06", id="m2"))
        _, final = self.pair([omission("00:02:00")], [omission("00:02:05")])
        self.assertTrue(final["confirmation"]["confirmed"], final["confirmation"])
        self.assertIn("accepted omission", final["verdict"])
        seen = {r["decision"]: r["reported_in"] for r in final["confirmation"]["model_omission_decisions"]}
        self.assertEqual(seen, {"m1": ["provisional"], "m2": ["final"]})

    def test_the_report_shows_disposition_reason_date_and_reporting_runs(self):
        self.decide(gap(), model())
        first, final = self.pair([], [omission()])
        row, = first["model_decisions"]["decisions"]
        self.assertEqual(row["reported_in"], [])
        row, = final["confirmation"]["model_omission_decisions"]
        self.assertEqual((row["disposition"], row["reason"], row["date"], row["reported_in"]),
                         ("accepted-omitted", "a side story", "2026-12-16", ["final"]))
        caveat, = [c for c in final["caveats"] if c["kind"] == "model-omission-decision"]
        self.assertEqual((caveat["disposition"], caveat["reason"], caveat["date"], caveat["reported_in"]),
                         ("accepted-omitted", "a side story", "2026-12-16", ["final"]))
        self.assertNotIn("model-coverage-omission", [c["kind"] for c in final["caveats"]])

    def test_a_closed_omission_range_ending_on_the_decisions_exclusive_end_is_not_contained(self):
        self.decide(gap(), model("00:02:00-00:02:05"))
        g = self.run_gate(omission("00:02:00-00:02:05"), final=False)
        self.assertFalse(g["coverage_complete"])


class GapDecisionsStayApart(Case):
    def test_a_gap_decision_never_accepts_a_model_omission(self):
        self.decide(gap())
        _, final = self.pair([omission()], [omission()])
        self.assertFalse(final["coverage_complete"])
        self.assertFalse(final["confirmation"]["confirmed"])
        self.assertEqual({i["status"] for i in final["confirmation"]["model_omissions_needed"]}, {"undecided"})

    def test_a_model_omission_decision_never_accepts_a_computed_gap(self):
        self.decide(model())
        g = self.run_gate(omission(), final=False)
        self.assertEqual(g["gaps"]["accepted_ranges"], [])
        self.assertTrue(g["gaps"]["pending"])
        self.assertFalse(g["segment_coverage_complete"])
        self.assertFalse(g["coverage_complete"])


class ToAdd(Case):
    def test_reported_to_add_fails_closed_and_is_listed(self):
        self.decide(gap(), model(disposition="to-add"))
        _, final = self.pair([omission()], [omission()])
        self.assertFalse(final["coverage_complete"])
        self.assertEqual(final["verdict"], "fail")
        self.assertFalse(final["confirmation"]["confirmed"])
        self.assertIn("to-add", {i["status"] for i in final["confirmation"]["model_omissions_needed"]})
        self.assertIn("to-add", [c.get("state") for c in final["caveats"] if c["kind"] == "model-omission-decision"])

    def test_to_add_blocks_when_both_runs_are_silent(self):
        self.decide(gap(), model(disposition="to-add"))
        _, final = self.pair([], [])
        self.assertFalse(final["coverage_complete"])
        self.assertFalse(final["confirmation"]["confirmed"])
        item = final["confirmation"]["model_omissions_needed"][0]
        self.assertEqual((item["status"], item["decision"], item["range"]), ("to-add", "m1", "00:02:00-00:02:06"))

    def test_to_add_covered_by_passing_claims_no_longer_blocks(self):
        self.decide(gap(), model("00:00:10-00:00:21", "to-add", summary_sha256=EARLIER))
        _, final = self.pair()
        self.assertTrue(final["coverage_complete"])
        self.assertTrue(final["confirmation"]["confirmed"], final["confirmation"])
        row, = final["model_decisions"]["decisions"]
        self.assertEqual(row["state"], "resolved")

    def test_a_resolved_to_add_is_not_an_accepted_omission(self):
        self.decide(gap(), model("00:00:10-00:00:21", "to-add", summary_sha256=EARLIER))
        g = self.run_gate(final=False)
        self.assertEqual(g["verdict"], "provisional pass with 1 accepted omission")  # the gap decision's range only

    def test_partly_covered_range_still_blocks(self):
        spec = dict(ALL, c002=("pass", [("00:00:20", "bốn năm")]))
        self.decide(gap(), model("00:00:10-00:00:21", "to-add", summary_sha256=EARLIER))
        g = self.run_gate(spec=spec)
        self.assertEqual(g["model_decisions"]["decisions"][0]["state"], "to-add")

    def test_quotes_of_a_claim_that_did_not_pass_do_not_resolve_a_to_add(self):
        spec = dict(ALL, c002=("flag", [("00:00:20", "bốn năm sáu")]))
        self.decide(gap(), model("00:00:10-00:00:21", "to-add", summary_sha256=EARLIER))
        g = self.run_gate(spec=spec)
        self.assertTrue(g["segment_coverage_complete"])  # existing gap coverage is unchanged
        self.assertEqual(g["model_decisions"]["decisions"][0]["state"], "to-add")
        self.assertFalse(g["coverage_complete"])

    def test_the_time_window_of_a_passing_claim_resolves_a_to_add(self):
        spec = dict(ALL, c001=("pass", [("00:00:10-00:00:21", "một hai ba")]))
        spec.pop("c002")
        self.decide(gap(), model("00:00:10-00:00:21", "to-add", summary_sha256=EARLIER))
        g = self.run_gate(spec=spec)
        self.assertEqual(g["model_decisions"]["decisions"][0]["state"], "resolved")

    def test_an_omission_reported_again_inside_a_resolved_to_add_is_not_accepted(self):
        self.decide(gap(), model("00:00:10-00:00:21", "to-add", summary_sha256=EARLIER))
        g = self.run_gate(omission("00:00:20"), final=False)
        self.assertFalse(g["coverage_complete"])
        self.assertEqual(g["model_omissions_needed"][0]["status"], "reported-after-to-add")

    def test_replacing_a_to_add_with_accepted_omitted_unblocks(self):
        self.decide(gap(), model(date="2026-12-17"))
        _, final = self.pair()
        self.assertTrue(final["confirmation"]["confirmed"], final["confirmation"])

    def test_to_add_and_accepted_over_the_same_omission_conflict(self):
        self.decide(gap(), model("00:00:10-00:00:21"), model("00:00:10-00:00:21", "to-add", id="m2", summary_sha256=EARLIER))
        g = self.run_gate(omission("00:00:20"), final=False)
        self.assertFalse(g["coverage_complete"])
        self.assertEqual(g["model_omissions_needed"][0]["status"], "conflicting-decisions")


    def test_a_to_add_placed_over_a_covered_range_does_not_drop_an_undecided_omission(self):
        self.decide(gap())
        first = self.run_gate(omission("00:00:20"), final=False)
        self.assertEqual([n["status"] for n in first["model_omissions_needed"]], ["undecided"])
        self.decide(gap(), model("00:00:10-00:00:21", "to-add", summary_sha256=EARLIER))
        later = self.run_gate(final=False, previous=first)
        again = self.run_gate(final=False, previous=later)
        for gate in (later, again):
            self.assertFalse(gate["coverage_complete"])
            self.assertEqual([n["status"] for n in gate["model_omissions_needed"]], ["reported-after-to-add"])

    def test_reported_after_resolution_survives_a_run_where_the_to_add_is_unresolved(self):
        partial = dict(ALL, c002=("pass", [("00:00:20", "bốn năm")]))
        y = omission("00:00:20")
        for name, reported in (("silent", ()), ("re-reported", (y,))):
            with self.subTest(name):
                self.decide(gap(), model("00:00:10-00:00:21", "to-add", summary_sha256=EARLIER))
                resolved = self.run_gate(y, final=False)
                unresolved = self.run_gate(*reported, final=False, spec=partial, previous=resolved)
                self.assertIn("to-add", [n["status"] for n in unresolved["model_omissions_needed"]])
                back = self.run_gate(final=False, previous=unresolved)
                self.assertFalse(back["coverage_complete"])
                self.assertEqual([n["status"] for n in back["model_omissions_needed"]], ["reported-after-to-add"])
                self.decide(gap(), model("00:00:10-00:00:21"))
                self.assertEqual(self.run_gate(final=False, previous=back)["model_omissions_open"], [])


class ToAddCoverageBasis(Case):
    def test_a_caption_a_flagged_claim_quotes_in_part_is_not_covered_by_a_passing_claims_window(self):
        spec = dict(ALL, c001=("pass", [("00:00:10-00:00:21", "một hai ba")]), c002=("flag", [("00:00:20", "bốn năm")]))
        self.decide(gap(), model("00:00:10-00:00:21", "to-add", summary_sha256=EARLIER))
        g = self.run_gate(spec=spec)
        self.assertNotIn("cap-000020", g["captions_covered"])
        self.assertEqual(g["model_decisions"]["decisions"][0]["state"], "to-add")
        self.assertFalse(g["coverage_complete"])


class RepeatedQuote(Case):
    T = T.replace("[00:05:10]", "[00:02:30] mười một\n[00:05:10]")

    def entry(self, rng="00:02:00-00:02:06", **over):
        return model(rng, evidence=evidence(rng, self.T), **over)

    def gap(self):
        return gap("00:02:00-00:02:31", evidence=evidence("00:02:00-00:02:31", self.T))

    def test_a_second_occurrence_outside_the_decision_is_not_accepted(self):
        self.decide(self.gap(), self.entry())
        _, final = self.pair([omission()], [omission()])
        self.assertFalse(final["coverage_complete"])
        self.assertFalse(final["confirmation"]["confirmed"])
        item, = final["model_omissions_needed"]
        self.assertEqual((item["status"], item["other_locations"]), ("ambiguous-location", ["00:02:30"]))
        self.assertEqual({tuple(i["other_locations"]) for i in final["confirmation"]["model_omissions_needed"]},
                         {("00:02:30",)})

    def test_every_occurrence_inside_an_accepted_decision_is_accepted(self):
        self.decide(self.gap(), self.entry(), self.entry("00:02:30-00:02:31", id="m2"))
        _, final = self.pair([omission()], [omission()])
        self.assertTrue(final["confirmation"]["confirmed"], final["confirmation"])

    def test_a_second_occurrence_inside_a_to_add_is_not_accepted(self):
        self.decide(self.gap(), self.entry(), self.entry("00:02:30-00:02:31", id="m2", disposition="to-add"))
        g = self.run_gate(omission(), final=False)
        self.assertIn("ambiguous-location", [n["status"] for n in g["model_omissions_needed"]])

    def test_the_normalisation_is_that_of_resolve_quote(self):
        for quote in ("mười một", "Mười, MỘT!", "ười mộ", "hai mười một", "không có", ""):
            with self.subTest(quote):
                found = og.quote_locations(quote, self.T)
                self.assertEqual(found[0] if found else None, fidelity.resolve_quote(quote, self.T))
                for loc in found:
                    self.assertEqual(loc, fidelity.resolve_quote(quote, self.T, loc.split("-")[-1]))
        self.assertEqual(og.quote_locations("mười một", self.T), ["00:02:00", "00:02:30"])

    def test_a_quote_that_is_not_in_the_transcript_is_not_accepted(self):
        self.decide(self.gap(), self.entry())
        g = self.run_gate({"topic": "x", "quote": "không có", "timestamp": "00:02:00"}, final=False)
        self.assertEqual([n["status"] for n in g["model_omissions_needed"]], ["undecided"])

    def test_the_draft_offers_an_entry_for_the_other_location(self):
        self.decide(self.gap(), self.entry())
        gate = self.run_gate(omission(), final=False)
        (self.dir / "review.md").write_text(json.dumps({"owner_gate": gate}), encoding="utf-8")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(draft_omissions.main(["--model-omissions", str(self.dir)]), 0)
        self.assertEqual([e["range"] for e in json.loads(out.getvalue())], ["00:02:30-00:02:31"])


class Undecided(Case):
    def test_partial_overlap_is_undecided(self):
        self.decide(gap(), model("00:02:00-00:02:03"))
        g = self.run_gate(omission("00:02:00-00:02:05"), final=False)
        self.assertFalse(g["coverage_complete"])
        self.assertEqual(g["model_omissions_needed"][0]["status"], "undecided")

    def test_two_decisions_that_only_contain_it_together_do_not_accept_it(self):
        self.decide(gap(), model("00:02:00-00:02:03"), model("00:02:03-00:02:06", id="m2"))
        g = self.run_gate(omission("00:02:00-00:02:05"), final=False)
        self.assertFalse(g["coverage_complete"])

    def test_an_omission_without_a_timestamp_is_undecided(self):
        self.decide(gap(), model())
        g = self.run_gate(omission(None), final=False)
        self.assertFalse(g["coverage_complete"])

    def test_one_undecided_among_accepted_ones_blocks(self):
        self.decide(gap(), model())
        g = self.run_gate(omission(), omission("00:00:20"), final=False)
        self.assertFalse(g["coverage_complete"])
        self.assertEqual([i["range"] for i in g["model_omissions_needed"]], ["00:00:20"])

    def test_new_in_the_final_run_is_not_confirmed_and_is_listed(self):
        self.decide(gap(), model())
        _, final = self.pair([omission()], [omission("00:00:20", "chủ đề mới")])
        self.assertFalse(final["confirmation"]["confirmed"])
        self.assertEqual(final["verdict"], og.UNRESOLVED)
        self.assertIn("model_omissions", [u["field"] for u in final["unresolved"]])
        item, = final["confirmation"]["model_omissions_needed"]
        self.assertEqual((item["run"], item["range"], item["topic"], item["status"]),
                         ("final", "00:00:20", "chủ đề mới", "undecided"))

    def test_undecided_in_the_provisional_run_only_is_not_confirmed_and_is_listed(self):
        self.decide(gap())
        _, final = self.pair([omission("00:00:20", "chủ đề mới")], [])
        self.assertFalse(final["confirmation"]["confirmed"])
        item, = final["confirmation"]["model_omissions_needed"]
        self.assertEqual((item["run"], item["range"], item["topic"]), ("provisional", "00:00:20", "chủ đề mới"))

    def test_the_same_undecided_omission_in_both_runs_is_not_confirmed(self):
        self.decide(gap())
        _, final = self.pair([omission()], [omission()])
        self.assertFalse(final["confirmation"]["confirmed"])
        self.assertEqual(sorted(i["run"] for i in final["confirmation"]["model_omissions_needed"]),
                         ["final", "provisional"])

    def test_confirm_full_compares_the_decided_state_not_the_raw_sets(self):
        self.decide(gap(), model())
        first, final = self.pair([omission()], [])
        self.assertEqual(og.confirm_full(first, {**final, "final": True})["unresolved"], [])
        changed = copy.deepcopy(first)
        changed["model_coverage"]["omissions"].append(omission("00:00:20"))
        self.assertIn("model_omissions", [u["field"] for u in og.confirm_full(changed, final)["unresolved"]])


class DecisionClearsIt(Case):
    """Owner decision 3: only a decision clears a reported omission, through a changed hash and a fresh pair."""

    def test_the_decision_changes_the_hash_and_a_fresh_pair_confirms(self):
        self.decide(gap())
        _, blocked = self.pair([], [omission()])
        self.assertEqual(blocked["verdict"], og.UNRESOLVED)
        self.decide(gap(), model())
        alone = self.run_gate(previous=blocked)
        self.assertNotEqual(alone["binding"]["decisions_sha256"], blocked["binding"]["decisions_sha256"])
        self.assertEqual(alone["verdict"], og.UNCONFIRMED)  # a final run alone is not enough
        _, final = self.pair([], [omission()])
        self.assertTrue(final["confirmation"]["confirmed"], final["confirmation"])
        self.assertEqual(final["verdict"], QUALIFIED_ONE)

    def assert_still_open(self, gate, topic="chuyện bên lề"):
        self.assertFalse(gate["coverage_complete"])
        self.assertEqual(og.plain_verdict(gate["verdict"]), "fail")
        self.assertIn(topic, [n["topic"] for n in gate["model_omissions_needed"]])

    def test_a_new_pair_on_unchanged_decisions_does_not_clear_it_by_staying_silent(self):
        self.decide(gap())
        _, blocked = self.pair([], [omission()])
        fresh = self.run_gate(final=False, previous=blocked, new_pair=True)
        self.assert_still_open(fresh)
        final = self.run_gate(previous=fresh)
        self.assert_still_open(final)
        self.assertFalse(final["confirmation"]["confirmed"])
        self.assertEqual([i["run"] for i in final["confirmation"]["model_omissions_needed"]], ["earlier"])
        again = self.run_gate(final=False, previous=final, new_pair=True)
        self.assertFalse(self.run_gate(previous=again)["confirmation"]["confirmed"])  # nor does a second one

    def test_an_unconfirmed_final_runs_omission_is_not_dropped_by_a_later_silent_pair(self):
        self.decide(gap())
        alone = self.run_gate(omission())
        first = self.run_gate(final=False, previous=alone)
        final = self.run_gate(previous=first)
        self.assertFalse(final["confirmation"]["confirmed"])
        self.assert_still_open(final)


class DecidedAfterThePair(Case):
    """Story 3.17: the decision applies to the stored pair itself (the command is tested in test_gate_decide_pair.py)."""

    def store(self, provisional, final):
        for name, gate in ((og.PROVISIONAL_NAME, provisional), ("review.md", final)):
            data = json.dumps({"summary_sha256": tgr.sha(S), "verdict": gate["verdict"], "claims": gate["claims"],
                               "concerns": gate["concerns"], "coverage_complete": gate["coverage_complete"],
                               "omissions": gate["model_coverage"]["omissions"], "owner_gate": gate})
            (self.dir / name).write_text(data, encoding="utf-8")
            final["provisional_sha256"] = final.get("provisional_sha256") or tgr.sha(data)
        tgd.git(self.dir, "init", "-q")
        tgd.commit(self.dir)

    def step(self):
        return og.decide_pair(self.dir, "rules-1", tog.Checker(), tog.verdict)["owner_gate"]

    def test_the_decision_confirms_the_blocked_pair_without_a_fresh_one(self):
        self.decide(gap())
        first, blocked = self.pair([], [omission()])
        self.assertEqual(blocked["verdict"], og.UNRESOLVED)
        self.store(first, blocked)
        self.decide(gap(), model())
        done = self.step()
        self.assertTrue(done["confirmation"]["confirmed"], done["confirmation"])
        self.assertEqual(done["verdict"], QUALIFIED_ONE)

    def test_an_omission_reported_after_a_resolved_to_add_is_not_cleared_by_an_entry_beside_it(self):
        old = model("00:00:10-00:00:21", "to-add", summary_sha256=EARLIER)
        self.decide(gap(), old)
        self.store(*self.pair([omission("00:00:20")], []))
        self.decide(gap(), old, model("00:00:20-00:00:21", id="m2"))
        with self.assertRaises(og.OwnerGateError) as ctx:
            self.step()
        self.assertIn("conflicting-decisions", str(ctx.exception))

    def test_a_flagged_claim_still_blocks_although_the_verdict_is_not_a_fail(self):
        self.decide(gap())
        self.store(*self.pair([omission()], [omission()], dict(ALL, c002=("flag", [("00:00:20", "bốn năm sáu")]))))
        self.decide(gap(), model())
        with self.assertRaises(og.OwnerGateError) as ctx:
            self.step()
        self.assertEqual([e["error"] for e in ctx.exception.errors],
                         ["claim c002: transcript match fails (provisional: flag, final: flag)"])

    def test_an_audit_that_names_no_omission_is_never_cleared(self):
        self.decide(gap())
        silent = {"coverage_complete": False, "omissions": [], "candidates_seen": 0}
        with mock.patch.object(sys.modules[__name__], "audit", side_effect=[audit(omission()), silent]):
            pair = self.pair()
        self.store(*pair)
        self.decide(gap(), model())
        with self.assertRaises(og.OwnerGateError) as ctx:
            self.step()
        self.assertIn("names no omission to decide", str(ctx.exception))


class OpenOmissionsPersist(Case):
    """Loop 1: an open omission is carried and re-evaluated against the current decisions."""

    def test_an_unrelated_decision_does_not_drop_an_undecided_omission(self):
        self.decide(gap())
        y = omission("00:00:20", "chủ đề Y")
        _, blocked = self.pair([], [omission(), y])
        self.decide(gap(), model())  # decides X only
        first, final = self.pair_after(blocked)
        for gate in (first, final):
            self.assertEqual([n["topic"] for n in gate["model_omissions_needed"]], ["chủ đề Y"])
        self.assertFalse(final["confirmation"]["confirmed"])
        self.decide(gap(), model(), model("00:00:20-00:00:21", id="m2"))
        _, done = self.pair_after(final)
        self.assertTrue(done["confirmation"]["confirmed"], done["confirmation"])
        self.assertEqual(done["model_omissions_open"], [])

    def pair_after(self, previous, spec=ALL):
        first = self.run_gate(final=False, previous=previous, spec=spec)
        return first, self.run_gate(previous=first, spec=spec)

    def test_a_ledger_change_does_not_drop_it(self):
        self.decide(gap())
        first = self.run_gate(omission(), final=False)
        (self.dir / "annotations.json").write_text(json.dumps(
            {"summary_sha256": tgr.sha(S), "transcript_sha256": tgr.sha(T), "entries": []}), encoding="utf-8")
        second = self.run_gate(final=False, previous=first)
        self.assertNotEqual(first["binding"]["ledger_sha256"], second["binding"]["ledger_sha256"])
        self.assertEqual([n["status"] for n in second["model_omissions_needed"]], ["undecided"])

    def test_it_is_not_carried_to_another_summary_or_transcript(self):
        self.decide(gap())
        first = self.run_gate(omission(), final=False)
        for key in ("summary_sha256", "transcript_sha256"):
            with self.subTest(key):
                other = copy.deepcopy(first)
                other["binding"][key] = "0" * 64
                self.assertEqual(self.run_gate(final=False, previous=other)["model_omissions_open"], [])

    def test_an_omission_of_a_review_stored_before_this_story_is_carried(self):
        self.decide(gap())
        old = self.run_gate(omission(), final=False)
        for key in ("model_omissions_open", "model_omissions_needed", "model_decisions"):
            del old[key]
        self.assertEqual(len(self.run_gate(final=False, previous=old)["model_omissions_needed"]), 1)

    def test_a_provisional_runs_own_result_holds_the_carried_omission(self):
        self.decide(gap())
        first = self.run_gate(omission(), final=False)
        second = self.run_gate(final=False, previous=first)
        self.assertEqual(second["verdict"], "provisional fail")
        self.assertFalse(second["coverage_complete"])
        item, = second["model_omissions_needed"]
        self.assertEqual((item["range"], item["status"], item["carried"]), ("00:02:00", "undecided", True))
        self.assertIn("model-coverage-omission", [c["kind"] for c in second["caveats"]])
        self.assertEqual(second["model_coverage"]["omissions"], [])  # the raw report of this run stays as it was

    def test_a_carried_to_add_stops_blocking_once_its_range_is_covered(self):
        partial = dict(ALL, c002=("pass", [("00:00:20", "bốn năm")]))
        self.decide(gap(), model("00:00:10-00:00:21", "to-add", summary_sha256=EARLIER))
        first = self.run_gate(omission("00:00:20"), final=False, spec=partial)
        self.assertEqual([n["status"] for n in first["model_omissions_needed"]], ["to-add"])
        waiting = self.run_gate(final=False, spec=partial, previous=first)
        self.assertFalse(waiting["coverage_complete"])
        first, final = self.pair_after(waiting)
        self.assertEqual(final["model_omissions_open"], [])
        self.assertTrue(final["coverage_complete"])
        self.assertTrue(final["confirmation"]["confirmed"], final["confirmation"])
        self.assertEqual(final["model_decisions"]["decisions"][0]["state"], "resolved")

    def test_an_omission_reported_after_the_to_add_was_resolved_stays_open(self):
        self.decide(gap(), model("00:00:10-00:00:21", "to-add", summary_sha256=EARLIER))
        first = self.run_gate(omission("00:00:20"), final=False)
        later = self.run_gate(final=False, previous=first, new_pair=True)
        self.assertEqual([n["status"] for n in later["model_omissions_needed"]], ["reported-after-to-add"])


class StaleEvidence(Case):
    def stale(self, **over):
        entry = model(**over)
        entry["evidence"] = {"segments": {k: "0" * 64 for k in entry["evidence"]["segments"]}}
        return entry

    def test_changed_evidence_is_not_applied_and_is_listed(self):
        self.decide(gap(), self.stale())
        g = self.run_gate(omission(), final=False)
        self.assertFalse(g["coverage_complete"])
        self.assertEqual(g["model_omissions_needed"][0]["status"], "changed-evidence")
        self.assertEqual(g["model_decisions"]["decisions"][0]["state"], "changed-evidence")

    def test_it_blocks_when_both_runs_are_silent(self):
        self.decide(gap(), self.stale())
        _, final = self.pair()
        self.assertFalse(final["coverage_complete"])
        self.assertFalse(final["confirmation"]["confirmed"])

    def test_a_stale_to_add_is_never_resolved(self):
        self.decide(gap(), self.stale(rng="00:00:10-00:00:21", disposition="to-add", summary_sha256=EARLIER))
        g = self.run_gate()
        self.assertEqual(g["model_decisions"]["decisions"][0]["state"], "changed-evidence")
        self.assertFalse(g["coverage_complete"])


class Malformed(Case):
    def test_each_defect_is_an_error_naming_the_entry_and_nothing_is_applied(self):
        cases = {"missing reason": {"rationale": ""}, "bad date": {"date": "2026-13-40"},
                 "no date": {"date": None}, "covered": {"disposition": "covered"},
                 "summarised-by": {"disposition": "summarised-by", "claims": ["c001"], "claim_hashes": {"c001": "0" * 64}},
                 "blank disposition": {"disposition": ""}, "unhashable disposition": {"disposition": ["to-add"]},
                 "unknown kind": {"kind": "model-omision"}, "null kind": {"kind": None}}
        for name, over in cases.items():
            with self.subTest(name):
                self.decide(gap(), model(**over))
                with self.assertRaises(og.OwnerGateError) as ctx:
                    self.run_gate(omission())
                self.assertEqual({e["ref"] for e in ctx.exception.errors}, {"m1"})


class Publication(Case):
    def store(self, gate):
        (self.dir / "review.md").write_text(json.dumps({
            "video_id": "v", "summary_sha256": tgr.sha(S), "verdict": gate["verdict"], "chunks": 1,
            "claims": gate["claims"], "concerns": [], "coverage_complete": gate["coverage_complete"],
            "omissions": gate["model_coverage"]["omissions"], "owner_gate": gate}), encoding="utf-8")

    def test_an_accepted_model_omission_is_not_publishable_without_a_release_record(self):
        for name, reported in (("reported", (omission(),)), ("silent", ())):
            with self.subTest(name):
                self.decide(gap(), model())
                _, final = self.pair(reported, reported)
                self.assertTrue(og.plain_verdict(final["verdict"]).startswith("pass with"))
                self.store(final)
                self.assertIsNone(queue_state.current_review(self.dir))
                self.assertFalse(queue_state.publishable(self.dir))


class OwnerReleaseWithModelOmission(tgr.Base):
    """The existing release path takes the qualified verdict as it is, with queue_state unchanged."""

    SUM, TR = tgr.OwnerRelease.SUM, tgr.OwnerRelease.TR
    store, release = tgr.OwnerRelease.store, tgr.OwnerRelease.release

    def test_it_is_publishable_only_with_the_release_record(self):
        final = tgr.OwnerRelease.build(self)
        path = self.dir / "omissions-decided.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        data["decisions"].append(model(evidence=evidence("00:02:00-00:02:06", self.TR)))
        path.write_text(json.dumps(data), encoding="utf-8")
        claims = fidelity.extract_claims(self.SUM)
        agg = tgr.rows(claims, {"c001": ("pass", [("00:00:10-00:00:40", "một hai ba")]),
                                "c003": ("pass", [("00:00:30", "bảy tám chín")])})
        agg[1].update(status="fail", evidence=[], issues=[{"finding": "not in transcript"}])

        def run(final_run, previous):
            return og.apply(self.dir, self.SUM.encode(), self.TR, claims, agg, [], audit(omission()), tog.verdict,
                            tog.Checker(), previous, "rules-1", ROOT, None, final_run, self.TR.encode())
        final = run(True, run(False, None))
        self.assertTrue(final["confirmation"]["confirmed"], final["confirmation"])
        self.store(final)
        self.assertFalse(queue_state.publishable(self.dir))
        self.release(final)
        self.assertTrue(queue_state.publishable(self.dir))


class Draft(Case):
    def draft(self):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = draft_omissions.main(["--model-omissions", str(self.dir)])
        return code, out.getvalue(), err.getvalue()

    def store(self, gate):
        (self.dir / "review.md").write_text(json.dumps({"owner_gate": gate}), encoding="utf-8")

    def test_it_prints_a_blank_entry_for_each_undecided_omission_and_writes_nothing(self):
        self.decide(gap(), model())
        self.store(self.run_gate(omission(), omission("00:00:10-00:00:20", "chủ đề mới"), final=False))
        before = {p.name: p.read_bytes() for p in self.dir.iterdir()}
        code, out, _ = self.draft()
        self.assertEqual(code, 0)
        entry, = json.loads(out)
        self.assertEqual((entry["kind"], entry["range"], entry["topic"]),
                         ("model-omission", "00:00:10-00:00:21", "chủ đề mới"))
        self.assertEqual([entry[k] for k in ("disposition", "source", "rationale", "date")], [""] * 4)
        self.assertEqual(entry["evidence"], evidence("00:00:10-00:00:21"))
        self.assertEqual(before, {p.name: p.read_bytes() for p in self.dir.iterdir()})

    def test_a_pasted_entry_blocks_until_the_owner_fills_it_in(self):
        self.decide(gap())
        self.store(self.run_gate(omission(), final=False))
        entry, = json.loads(self.draft()[1])
        self.decide(gap(), entry)
        with self.assertRaises(og.OwnerGateError):
            self.run_gate(omission())
        self.decide(gap(), {**entry, "disposition": "accepted-omitted", "source": "owner", "rationale": "aside",
                            "date": "2026-12-16"})
        self.assertTrue(self.run_gate(omission())["coverage_complete"])

    def test_it_includes_an_omission_only_the_provisional_run_reported(self):
        self.decide(gap())
        _, final = self.pair([omission("00:00:20", "chủ đề mới")], [])
        self.store(final)
        entry, = json.loads(self.draft()[1])
        self.assertEqual(entry["range"], "00:00:20-00:00:21")

    def test_it_works_without_a_decisions_file_and_does_not_create_one(self):
        (self.dir / "annotations.json").write_text(json.dumps(
            {"summary_sha256": tgr.sha(S), "transcript_sha256": tgr.sha(T), "entries": []}), encoding="utf-8")
        self.store(self.run_gate(omission(), final=False))
        code, out, _ = self.draft()
        self.assertEqual((code, len(json.loads(out))), (0, 1))
        self.assertFalse((self.dir / "omissions-decided.json").exists())

    def test_an_id_already_in_the_decisions_file_is_not_reused(self):
        self.decide(gap(id="model-001"))
        self.store(self.run_gate(omission(), final=False))
        entry, = json.loads(self.draft()[1])
        self.assertEqual(entry["id"], "model-002")

    def test_an_omission_over_the_maximum_range_is_reported_not_drafted(self):
        self.decide(gap())
        self.store(self.run_gate(omission("00:00:10-00:05:10"), final=False))
        code, out, err = self.draft()
        self.assertEqual((code, json.loads(out)), (1, []))
        self.assertIn("300", err)

    def test_a_review_of_another_transcript_is_refused(self):
        self.decide(gap())
        self.store(self.run_gate(omission(), final=False))
        (self.dir / "transcript.md").write_text(T + "[00:06:00] thêm\n", encoding="utf-8")
        code, out, err = self.draft()
        self.assertEqual((code, out), (1, ""))
        self.assertIn("another transcript", err)


if __name__ == "__main__":
    unittest.main()
