"""Story 3.3: reachable strict confirmation, paraphrase coverage, the owner-release path. Synthetic text only."""
import copy
import json
import os
import re
import shutil
import sys
import tempfile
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
import review_summaries  # noqa: E402
import test_owner_gate as tog  # noqa: E402

T = ("[00:00:10] một hai ba\n[00:00:20] bốn năm sáu\n[00:00:30] bảy tám chín\n"
     "[00:02:00] mười một\n[00:03:00] mười hai\n")
S = "## [00:00:00] Một\n- Câu đầu.\n- Câu hai.\n## [00:05:00] Hai\n- Câu ba.\n"
GOOD = dict(supported=True, attributed=True, qualifications_preserved=True)


def sha(text):
    return og.sha256_bytes(text.encode("utf-8"))


def rows(claims, spec):
    """spec: claim id -> (status, [(timestamp, quote)]); others fail with no evidence."""
    out = []
    for c in claims:
        status, ev = spec.get(c["id"], ("fail", []))
        out.append({"id": c["id"], "claim": c["claim"], "section": c["section"], "status": status,
                    "evidence": [{"chunk": 1, "timestamp": t, "quote": q} for t, q in ev],
                    "issues": [] if status == "pass" else [{"finding": "no match"}], **GOOD})
    return out


class Base(tog.Case):
    def padding_decisions(self, segs):
        """Decisions for captions of the release fixture beyond those of `T`: none (`LongVideoRelease` adds them)."""
        return []

    def run_gate(self, spec, summary=S, transcript=T, final=True, **kw):
        claims = fidelity.extract_claims(summary)
        (self.dir / "summary.md").write_text(summary, encoding="utf-8")
        (self.dir / "transcript.md").write_text(transcript, encoding="utf-8")
        return og.evaluate(self.dir, summary.encode(), transcript, claims, rows(claims, spec), kw.pop("concerns", []),
                           kw.pop("audit", tog.AUDIT), tog.verdict, kw.pop("checker", None) or tog.Checker(),
                           kw.pop("baseline", None), kw.pop("rules", "rules-1"), ROOT, None, final, transcript.encode())


class TimeWindowCoverage(Base):
    """Req 3."""

    def test_a_passed_claims_span_covers_the_captions_inside_it_and_says_how(self):
        g = self.run_gate({"c001": ("pass", [("00:00:10-00:00:40", "một hai ba")])})
        self.assertEqual(g["coverage_basis"], {"cap-000010": "quote", "cap-000020": "time-window",
                                               "cap-000030": "time-window"})
        self.assertEqual(g["captions_covered"], ["cap-000010", "cap-000020", "cap-000030"])
        self.assertEqual(g["gaps"]["pending"], ["00:02:00-00:02:01", "00:03:00-00:03:01"])

    def test_a_span_longer_than_the_limit_does_not_cover_beyond_it(self):
        g = self.run_gate({"c001": ("pass", [("00:00:10-00:03:10", "một hai ba")])})
        self.assertEqual(sorted(g["coverage_basis"]), ["cap-000010", "cap-000020", "cap-000030"])  # 10 s .. 70 s
        self.assertIn("00:02:00-00:02:01", g["gaps"]["pending"])
        self.assertIn("00:03:00-00:03:01", g["gaps"]["pending"])

    def test_the_limit_is_per_evidence_item(self):
        t2 = T.replace("[00:03:00]", "[00:02:40] mười ba\n[00:03:00]")
        g = self.run_gate({"c001": ("pass", [("00:00:10-00:03:10", "một hai ba"),
                                             ("00:02:00-00:03:10", "mười một")])}, transcript=t2)
        self.assertEqual(g["coverage_basis"]["cap-000160"], "time-window")  # the second item's own 60 s window
        self.assertNotIn("cap-000180", g["coverage_basis"])  # ...ends at 00:03:00

    def test_a_failing_claim_and_an_owner_asserted_claim_cover_nothing_by_window(self):
        g = self.run_gate({"c001": ("fail", [("00:00:10-00:00:40", "một hai ba")])})
        self.assertNotIn("cap-000020", g["coverage_basis"])
        self.assertNotIn("cap-000030", g["coverage_basis"])
        self.dir.joinpath("annotations.json").unlink(missing_ok=True)
        asserted = {"c001": ("pass", [])}
        g = self.run_gate(asserted)
        self.assertEqual(g["coverage_basis"], {})

    def test_evidence_outside_the_section_window_covers_nothing(self):
        g = self.run_gate({"c003": ("pass", [("00:00:10-00:00:40", "một hai ba")])})  # section 2 starts at 00:05:00
        self.assertEqual(g["coverage_basis"], {})

    def test_a_quote_matching_no_whole_word_gives_no_window(self):
        g = self.run_gate({"c001": ("pass", [("00:00:10-00:00:40", "ột hai")])})
        self.assertEqual(g["coverage_basis"], {})

    def test_the_window_never_rescues_a_caption_a_quote_holds_only_in_part(self):
        g = self.run_gate({"c001": ("pass", [("00:00:10-00:00:40", "một hai ba")]),
                           "c002": ("pass", [("00:00:20", "bốn năm")])})
        self.assertEqual(g["coverage_basis"]["cap-000010"], "quote")
        self.assertNotIn("cap-000020", g["coverage_basis"])  # touched in part by c002's quote
        self.assertEqual(g["gaps"]["partly_covered"][0]["segment"], "cap-000020")

    def test_a_delta_reuses_nothing_when_the_window_differs(self):
        first = self.run_gate({"c001": ("pass", [("00:00:10-00:00:40", "một hai ba")])})
        g = self.run_gate({"c001": ("pass", [("00:00:10-00:00:40", "một hai ba")])}, final=False,
                          baseline=first["record"])
        self.assertIn("c001", g["delta"]["mapping"]["reused"])
        self.assertEqual(g["coverage_basis"], first["coverage_basis"])
        stale = copy.deepcopy(first["record"])
        stale["claims"][0]["mapping"]["window"] = []
        stale["claims"][0]["window"] = []
        g = self.run_gate({"c001": ("pass", [("00:00:10-00:00:40", "một hai ba")])}, final=False, baseline=stale)
        self.assertNotIn("c001", g["delta"]["mapping"]["reused"])  # the stored window no longer matches
        self.assertEqual([r["at"] for r in g["delta"]["remapped"]], [["[00:00:00] Một", 1]])
        self.assertIn("cap-000020", g["delta"]["touched_segments"])


class Confirmation(Base):
    """Reqs 1 and 2."""

    def pair(self, delta_spec, full_spec, **kw):
        delta = self.run_gate(delta_spec, final=False, baseline=self.run_gate(delta_spec)["record"], **kw)
        return delta, self.run_gate(full_spec, **kw)

    ALL = {"c001": ("pass", [("00:00:10", "một hai ba")]), "c002": ("pass", [("00:00:20", "bốn năm sáu")]),
           "c003": ("pass", [("00:03:00", "mười hai")])}
    # Story 3.6: ALL leaves 00:00:30 and 00:02:00 pending in both runs, which no longer confirms. COVERED quotes every
    # caption, for the tests whose subject is agreement and not pending captions.
    COVERED = {"c001": ("pass", [("00:00:10", "một hai ba")]),
               "c002": ("pass", [("00:00:20-00:00:30", "bốn năm sáu bảy tám chín"), ("00:02:00", "mười một")]),
               "c003": ("pass", [("00:03:00", "mười hai")])}

    def test_same_outcomes_with_different_quote_choices_confirm_and_are_reported(self):
        first = {"c001": ("pass", [("00:00:10", "một hai ba")]),
                 "c002": ("pass", [("00:00:20-00:00:30", "bốn năm sáu bảy tám chín"), ("00:02:00", "mười một")]),
                 "c003": ("pass", [("00:03:00", "mười hai")])}
        second = {"c001": ("pass", [("00:00:10-00:00:40", "một hai ba")]),
                  "c002": ("pass", [("00:00:20", "bốn năm sáu"), ("00:02:00", "mười một")]),
                  "c003": ("pass", [("00:03:00", "mười hai")])}
        delta, full = self.pair(first, second)
        self.assertEqual(delta["coverage_basis"]["cap-000030"], "quote")
        self.assertEqual(full["coverage_basis"]["cap-000030"], "time-window")
        out = og.confirm_full(delta, full)
        self.assertEqual(out["unresolved"], [])
        self.assertTrue(out["confirmed"], out)
        self.assertEqual([i["field"] for i in out["informational_differences"]], ["evidence_wording"])
        self.assertEqual(out["informational_differences"][0]["claims"], ["c001", "c002"])

    def test_every_outcome_field_makes_a_disagreement_unresolved(self):
        delta, full = self.pair(self.COVERED, self.COVERED)
        self.assertTrue(og.confirm_full(delta, full)["confirmed"])

        def omission(g):
            g["model_coverage"]["omissions"] = [{"topic": "x", "quote": "q", "timestamp": "00:00:10-00:00:12"}]

        cases = {
            "verdict": lambda g: g.update(verdict="provisional flag"),
            "coverage_complete": lambda g: g.update(coverage_complete=not g["coverage_complete"]),
            "claim_statuses": lambda g: g["claims"][0].update(status="flag"),
            "owner_asserted": lambda g: g.update(owner_asserted=[{"claim_id": "c001", "ledger_ref": "a1"}]),
            "overrides": lambda g: g.update(overrides=[{"claim_id": "c001", "ledger_ref": "a1", "evidence": []}]),
            "material_concerns": lambda g: g.update(concerns=[{"severity": "material", "timestamp": "00:00:10-00:00:11"}]),
            "model_omissions": omission,
            "undecided_ranges": lambda g: g["gaps"].update(pending=["00:09:00-00:09:01"]),
        }
        for field, change in cases.items():
            changed = copy.deepcopy(delta)
            change(changed)
            with self.subTest(field):
                out = og.confirm_full(changed, full)
                self.assertIn(field, [u["field"] for u in out["unresolved"]])
                self.assertFalse(out["confirmed"])

    def test_a_minor_concern_difference_is_not_an_outcome_difference(self):
        delta, full = self.pair(self.COVERED, self.COVERED)
        delta["concerns"] = [{"severity": "minor", "timestamp": "00:00:10-00:00:11"}]
        self.assertTrue(og.confirm_full(delta, full)["confirmed"])

    def test_model_omissions_match_by_time_overlap_not_by_wording(self):
        delta, full = self.pair(self.ALL, self.ALL)
        delta["model_coverage"]["omissions"] = [{"topic": "a", "timestamp": "00:00:10-00:00:20"}]
        full["model_coverage"]["omissions"] = [{"topic": "b", "timestamp": "00:00:15-00:00:25"}]
        self.assertNotIn("model_omissions", [u["field"] for u in og.confirm_full(delta, full)["unresolved"]])
        full["model_coverage"]["omissions"] = [{"topic": "b", "timestamp": "00:01:00-00:01:05"}]
        self.assertIn("model_omissions", [u["field"] for u in og.confirm_full(delta, full)["unresolved"]])

    def test_a_failing_claim_goes_on_the_owner_list_and_the_result_does_not_confirm(self):
        spec = dict(self.ALL, c002=("fail", []))
        delta, full = self.pair(spec, spec)
        out = og.confirm_full(delta, full)
        self.assertEqual(out["unresolved"], [])  # the runs agree...
        self.assertFalse(out["confirmed"])  # ...but a claim the transcript does not match needs the owner
        item = out["owner_decisions_needed"][0]
        self.assertEqual((item["claim_id"], item["claim_hash"]), ("c002", og.claim_hash({"claim": "Câu hai."})))
        self.assertEqual(item["choices"], ["fix", "annotate", "accept"])
        self.assertEqual(item["statuses"], {"provisional": "fail", "final": "fail"})

    def test_a_claim_the_runs_disagree_on_is_listed_with_both_statuses(self):
        delta, full = self.pair(dict(self.ALL, c002=("fail", [])), self.ALL)
        out = og.confirm_full(delta, full)
        self.assertEqual([i["claim_id"] for i in out["owner_decisions_needed"]], ["c002"])
        self.assertEqual(out["owner_decisions_needed"][0]["statuses"], {"provisional": "fail", "final": "pass"})

    def test_a_claim_that_passes_in_one_run_and_is_asserted_in_the_other_is_listed_as_a_disagreement(self):
        a = {"claims": [{"id": "c001", "claim": "x", "status": "pass"}]}
        b = {"claims": [{"id": "c001", "claim": "x", "status": "owner_asserted", "ledger_ref": "a1"}]}
        item = og.owner_decisions_needed(("provisional", a), ("final", b))[0]
        self.assertEqual(item["reason"], "the runs disagree on this claim")

    def test_owner_asserted_claims_are_not_listed_for_a_transcript_mismatch(self):
        gate = {"claims": [{"id": "c001", "claim": "x", "status": "owner_asserted", "ledger_ref": "a1"}]}
        self.assertEqual(og.owner_decisions_needed(("provisional", gate), ("final", gate)), [])

    def test_finalize_lists_the_claims_and_never_confirms_with_a_non_empty_list(self):
        spec = dict(self.ALL, c002=("fail", []))
        delta, full = self.pair(spec, spec)
        done = og.finalize(full, {**delta, "provisional": True})
        self.assertFalse(done["confirmation"]["confirmed"])
        self.assertEqual([i["claim_id"] for i in done["owner_decisions_needed"]], ["c002"])

    def test_a_fresh_pair_clears_unresolved_and_keeps_the_old_result_on_record(self):
        (self.dir / "annotations.json").write_text(json.dumps(
            {"summary_sha256": sha(S), "transcript_sha256": sha(T), "entries": []}), encoding="utf-8")
        claims = fidelity.extract_claims(S)
        old = {"verdict": og.UNRESOLVED, "unresolved": [{"field": "verdict"}], "final": True, "provisional": False,
               "binding": og.input_hashes(self.dir, S.encode(), T.encode()), "record": {"version": 1}}
        (self.dir / "review.md").write_text(json.dumps({"verdict": "unresolved", "owner_gate": old}), encoding="utf-8")
        args = (self.dir, S.encode(), T, claims, rows(claims, self.COVERED), [], tog.AUDIT, tog.verdict, tog.Checker(),
                old, "rules-1", ROOT, None)
        plain = og.apply(*args, final=False, transcript_bytes=T.encode())
        self.assertIn("record", old)
        fresh = og.apply(*args, final=False, transcript_bytes=T.encode(), new_pair=True)
        self.assertTrue(fresh["provisional"])
        self.assertEqual(fresh["supersedes"]["verdict"], og.UNRESOLVED)
        self.assertEqual(fresh["supersedes"]["review_sha256"], og.sha256_bytes((self.dir / "review.md").read_bytes()))
        self.assertIsNone(fresh["delta"])  # nothing reused from the unresolved result
        final = og.apply(*args[:9], fresh, "rules-1", ROOT, None, final=True, transcript_bytes=T.encode())
        self.assertTrue(final["confirmation"]["confirmed"], final["confirmation"])
        self.assertEqual(final["supersedes"]["verdict"], og.UNRESOLVED)
        self.assertNotEqual(final["verdict"], og.UNRESOLVED)
        self.assertEqual(plain["delta"] is None, False)  # without the flag the old record stays the baseline

    def test_a_final_run_alone_still_cannot_clear_unresolved(self):
        binding = og.input_hashes(self.dir, S.encode(), T.encode())
        full = self.run_gate(self.ALL)
        old = {"verdict": og.UNRESOLVED, "unresolved": [{"field": "verdict"}], "binding": full["binding"]}
        self.assertEqual(og.finalize(full, old)["verdict"], og.UNRESOLVED)
        self.assertIn("--new-pair", full["confirmation_note"])
        self.assertTrue(binding)

    def test_new_pair_cannot_be_combined_with_final(self):
        (self.dir / "annotations.json").write_text(json.dumps(
            {"summary_sha256": sha(S), "transcript_sha256": sha(T), "entries": []}), encoding="utf-8")
        claims = fidelity.extract_claims(S)
        with self.assertRaises(og.OwnerGateError) as ctx:
            og.apply(self.dir, S.encode(), T, claims, rows(claims, self.ALL), [], tog.AUDIT, tog.verdict, final=True, new_pair=True)
        self.assertIn("--new-pair", ctx.exception.errors[0]["error"])
        with self.assertRaises(og.OwnerGateError):
            og.apply(self.dir, S.encode(), T, [], [], [], tog.AUDIT, tog.verdict, final=True, new_pair=True)

    def test_new_pair_is_not_skipped_as_current(self):
        full = self.run_gate(self.ALL)
        (self.dir / "annotations.json").write_text("{}", encoding="utf-8")
        gate = {**full, "verdict": og.UNRESOLVED, "provisional": False, "final": True,
                "binding": og.input_hashes(self.dir, S.encode(), T.encode())}
        gate["record"] = {**gate["record"], "rules_hash": og.rules_hash("rules-1", og.checker_fingerprint(tog.Checker()))}
        (self.dir / "review.md").write_text(json.dumps(
            {"verdict": og.UNRESOLVED, "summary_sha256": sha(S), "owner_gate": gate}), encoding="utf-8")
        self.assertIsNotNone(og.current_review(self.dir, "rules-1", tog.Checker()))  # skipped without the flag
        self.assertIsNone(og.current_review(self.dir, "rules-1", tog.Checker(), new_pair=True))


class SummarisedBy(Base):
    """Req 4."""

    def decisions(self, **over):
        c = fidelity.extract_claims(S)
        d = {"id": "s1", "range": "00:02:00-00:02:01", "disposition": "summarised-by", "source": "owner",
             "rationale": "covered by the second claim", "date": "2026-12-09", "claims": ["c002"],
             "claim_hashes": {"c002": og.claim_hash(c[1])},
             "evidence": {"segments": {"cap-000120": og.segment_inventory(T)["cap-000120"]["sha256"]}}}
        d.update(over)
        return d

    SPEC = {"c001": ("pass", [("00:00:10-00:00:40", "một hai ba")]), "c002": ("pass", [("00:00:20", "bốn năm sáu")]),
            "c003": ("pass", [("00:03:00", "mười hai")])}  # leaves only 00:02:00 pending

    def put_d(self, *ds):
        (self.dir / "omissions-decided.json").write_text(json.dumps({"decisions": list(ds)}), encoding="utf-8")

    def gate_with(self, *ds, spec=None):
        self.put_d(*ds)
        return self.run_gate(spec or self.SPEC)

    def test_a_valid_summarised_by_covers_the_range_and_is_shown_apart_from_accepted(self):
        self.assertEqual(self.run_gate(self.SPEC)["gaps"]["pending"], ["00:02:00-00:02:01"])
        g = self.gate_with(self.decisions())
        self.assertEqual(g["gaps"]["pending"], [])
        self.assertEqual(g["gaps"]["accepted_ranges"], [])
        self.assertEqual(g["gaps"]["summarised_ranges"], ["00:02:00-00:02:01"])
        self.assertEqual(g["gaps"]["summarised"][0]["claims"], ["c002"])
        self.assertTrue(g["coverage_complete"])

    def test_summarised_by_does_not_make_the_verdict_qualified_but_accepted_omitted_does(self):
        self.assertEqual(self.gate_with(self.decisions())["verdict"], "pass")
        accepted = self.decisions(disposition="accepted-omitted")
        accepted.pop("claims"), accepted.pop("claim_hashes")
        self.assertEqual(self.gate_with(accepted)["verdict"], "pass with 1 accepted omission")

    def blocked_by(self, *ds, spec=None):
        self.put_d(*ds)
        with self.assertRaises(og.OwnerGateError) as ctx:
            self.run_gate(spec or self.SPEC)
        return " ".join(e["error"] for e in ctx.exception.errors)

    def test_an_unknown_claim_blocks(self):
        self.assertIn("does not exist", self.blocked_by(self.decisions(
            claims=["c099"], claim_hashes={"c099": "0" * 64})))

    def test_a_changed_claim_text_blocks(self):
        self.assertIn("text changed", self.blocked_by(self.decisions(claim_hashes={"c002": "0" * 64})))

    def test_a_failing_claim_blocks(self):
        self.assertIn("is failing", self.blocked_by(self.decisions(), spec=dict(self.SPEC, c002=("fail", []))))

    def test_the_decision_must_name_claims_and_their_hashes(self):
        for over in ({"claims": []}, {"claims": None}, {"claim_hashes": {}}, {"claim_hashes": {"c002": "zz"}},
                     {"claims": ["c002", "c002"]}):
            with self.subTest(over):
                self.assertIn("summarised-by needs", self.blocked_by(self.decisions(**over)))

    def test_a_stale_summarised_by_never_covers_the_range(self):
        stale = self.decisions(evidence={"segments": {"cap-000120": "0" * 64}})
        g = self.gate_with(stale)
        self.assertEqual(g["gaps"]["summarised_ranges"], [])
        self.assertIn("00:02:00-00:02:01", g["gaps"]["pending"])

    def test_it_counts_as_coverage_evidence_for_criterion_2(self):
        g = self.gate_with(self.decisions())
        self.assertTrue(og._has_coverage_evidence("omissions-decided.json", g))


class BoundedRanges(Base):
    """Req 5."""

    def test_a_range_over_the_maximum_is_rejected_naming_the_entry(self):
        segs = og.segment_inventory(T)
        d = {"id": "long1", "range": "00:00:00-00:05:01", "disposition": "accepted-omitted", "source": "o",
             "rationale": "r", "date": "2026-12-09", "evidence": {"segments": {k: v["sha256"] for k, v in segs.items()}}}
        with self.assertRaises(og.OwnerGateError) as ctx:
            og.validate_decisions({"decisions": [d]}, segs)
        self.assertEqual(ctx.exception.errors[0]["ref"], "long1")
        self.assertIn("300", ctx.exception.errors[0]["error"])
        d["range"] = "00:00:00-00:05:00"
        self.assertEqual(og.validate_decisions({"decisions": [d]}, segs)[0]["id"], "long1")

    def test_the_helper_groups_adjacent_ranges_up_to_the_maximum_and_cuts_longer_ones(self):
        segs = {f"c{i}": {"id": f"c{i}", "start": i * 100, "end": i * 100 + 1} for i in range(8)}
        groups = draft_omissions.group_ranges(
            ["00:00:00-00:00:01", "00:01:40-00:01:41", "00:03:20-00:03:21", "00:05:00-00:05:01"], segs)
        self.assertEqual(groups, [(0, 201), (300, 301)])
        self.assertTrue(all(b - a <= 300 for a, b in groups))
        many = {f"c{i}": {"id": f"c{i}", "start": i * 100, "end": i * 100 + 1} for i in range(8)}
        self.assertEqual(draft_omissions.group_ranges(["00:00:00-00:11:41"], many), [(0, 201), (300, 501), (600, 701)])

    def test_the_helper_adds_summarised_by_candidates_and_leaves_the_disposition_empty(self):
        gate = {"binding": {"transcript_sha256": sha(T)}, "gaps": {"pending": ["00:02:00-00:02:01", "00:03:00-00:03:01"]}}
        claims = [{"id": "c001", "status": "pass"}, {"id": "c002", "status": "fail"}, {"id": "c003", "status": "pass"}]
        (self.dir / "review.md").write_text(json.dumps({"owner_gate": gate, "claims": claims}), encoding="utf-8")
        (self.dir / "transcript.md").write_text(T, encoding="utf-8")
        (self.dir / "summary.md").write_text(S, encoding="utf-8")
        code, message = draft_omissions.draft(self.dir)
        self.assertEqual(code, 0, message)
        entry = json.loads((self.dir / "omissions-decided.json").read_text(encoding="utf-8"))["decisions"][0]
        self.assertEqual(entry["range"], "00:02:00-00:03:01")
        self.assertEqual(entry["disposition"], "")
        self.assertEqual([c["claim_id"] for c in entry["summarised_by_candidates"]], ["c001"])  # c002 fails; c003 is later
        self.assertEqual(entry["summarised_by_candidates"][0]["claim_hash"], og.claim_hash({"claim": "Câu đầu."}))


class UnledgeredNotes(Base):
    """Req 6."""

    SUM = "## [00:00:00] Một\n- Theo chủ sở hữu, câu này đúng.\n- Câu thường.\n"

    def setUp(self):
        super().setUp()
        (self.dir / "annotations.json").write_text(json.dumps(
            {"summary_sha256": sha(self.SUM), "transcript_sha256": sha(T), "entries": []}), encoding="utf-8")

    def check(self, markers=None, summary=None):
        summary = summary or self.SUM
        claims = fidelity.extract_claims(summary)
        og.preflight(self.dir, summary.encode(), T.encode(), claims, markers)

    def test_a_marked_claim_without_a_ledger_entry_stops_naming_claim_and_marker(self):
        with self.assertRaises(og.OwnerGateError) as ctx:
            self.check()
        error = ctx.exception.errors[0]
        self.assertEqual(error["ref"], "c001")
        self.assertIn("theo chủ sở hữu", error["error"])

    def test_the_other_markers_and_a_configurable_list(self):
        for text in ("Xác nhận của người duyệt: ok.", "Người duyệt xác nhận như vậy."):
            with self.subTest(text):
                summary = f"## [00:00:00] Một\n- {text}\n"
                (self.dir / "annotations.json").write_text(json.dumps(
                    {"summary_sha256": sha(summary), "transcript_sha256": sha(T), "entries": []}), encoding="utf-8")
                with self.assertRaises(og.OwnerGateError) as ctx:
                    self.check(summary=summary)
                self.assertIn("owner marker", ctx.exception.errors[0]["error"])
        (self.dir / "annotations.json").write_text(json.dumps(
            {"summary_sha256": sha(self.SUM), "transcript_sha256": sha(T), "entries": []}), encoding="utf-8")
        self.check(markers=("điều khác",))  # the list is configurable
        with self.assertRaises(og.OwnerGateError):
            self.check(markers=("câu thường",))

    def test_nothing_happens_when_the_gate_is_not_engaged(self):
        (self.dir / "annotations.json").unlink()
        self.check()

    def test_a_ledgered_claim_passes(self):
        entry = tog.entry(anchor="câu này đúng", occurrence=None)
        entry["approval"] = {**entry["approval"], "summary_sha256": sha(self.SUM), "transcript_sha256": sha(T)}
        entry["transcript_ref"] = "00:00:10-00:00:20"
        (self.dir / "annotations.json").write_text(json.dumps(
            {"summary_sha256": sha(self.SUM), "transcript_sha256": sha(T), "entries": [entry]}), encoding="utf-8")
        self.check()

    def test_review_video_stops_before_any_model_call(self):
        calls = []
        (self.dir / "summary.md").write_text(self.SUM, encoding="utf-8")
        (self.dir / "transcript.md").write_text(T, encoding="utf-8")
        (self.dir / "metadata.json").write_text('{"video_id": "v"}', encoding="utf-8")
        with self.assertRaises(review_summaries.ReviewError) as ctx:
            review_summaries.review_video(self.dir, lambda p: calls.append(p) or "{}", sleep=lambda s: None)
        self.assertEqual(calls, [])
        self.assertIn("before any model call", str(ctx.exception))
        self.assertIn("c001", str(ctx.exception))


class KeptRecord(Base):
    """Req 7."""

    def test_review_md_is_kept_and_its_hash_written_into_record_md(self):
        (self.dir / "review.md").write_text('{"verdict": "pass"}\n', encoding="utf-8")
        with tempfile.TemporaryDirectory() as out:
            digest = review_summaries.keep_record(self.dir, Path(out) / "gate-run9")
            kept = (Path(out) / "gate-run9" / "review.md").read_bytes()
            self.assertEqual(kept, b'{"verdict": "pass"}\n')
            self.assertEqual(digest, og.sha256_bytes(kept))
            self.assertIn(digest, (Path(out) / "gate-run9" / "record.md").read_text(encoding="utf-8"))
            with self.assertRaises(review_summaries.ReviewError):  # one folder per run (owner decision Q4)
                review_summaries.keep_record(self.dir, Path(out) / "gate-run9")
            self.assertEqual((Path(out) / "gate-run9" / "record.md").read_text(encoding="utf-8").count(digest), 1)

    def test_run_batch_keeps_the_record_of_each_run(self):
        videos = self.dir / "videos" / "2026-12-09-x"
        videos.mkdir(parents=True)
        (videos / "summary.md").write_text("## [00:00:01] P\n- Một hai.\n", encoding="utf-8")
        (videos / "transcript.md").write_text("[00:00:01] Một hai.\n", encoding="utf-8")
        (videos / "metadata.json").write_text('{"video_id": "v"}', encoding="utf-8")
        reply = json.dumps({"claims": [{"id": "c001", "status": "in_slice", "supported": True, "attributed": True,
                                        "qualifications_preserved": True, "contradicts": False, "finding": "",
                                        "quote": "Một hai."}], "concerns": [], "omitted_topics": []})
        out = self.dir / "rec"
        result = review_summaries.run_batch(self.dir / "videos", lambda p: reply, ROOT, commit=False,
                                            log=lambda m: None, record_dir=out)
        self.assertEqual(result["failed"], [])
        digest = og.sha256_bytes((videos / "review.md").read_bytes())
        self.assertIn(digest, (out / "record.md").read_text(encoding="utf-8"))
        self.assertEqual((out / "review.md").read_bytes(), (videos / "review.md").read_bytes())

    def test_the_record_dir_needs_limit_one(self):
        with self.assertRaises(SystemExit):
            review_summaries.main(["--record-dir", "x", "--videos-dir", str(self.dir)], client=lambda p: "{}")


class OwnerRelease(Base):
    """Req 8."""

    SUM = ("## [00:00:00] Một\n- Câu đầu.\n- Câu hai chủ sở hữu.\n## [00:05:00] Hai\n- Câu ba.\n")
    TR = T

    def build(self, basis="audio-confirmed", decisions=True, anchor="Câu hai chủ sở hữu.", more_anchors=(),
              checker=None, audit=None, extra_decisions=()):
        """A real provisional + final pair through the gate, stored the way review_video stores it."""
        d = self.dir
        (d / "summary.md").write_text(self.SUM, encoding="utf-8")
        (d / "transcript.md").write_text(self.TR, encoding="utf-8")
        entries = [tog.entry(id=f"a{n}", anchor=a, occurrence=None, rationale={"basis": basis, "text": "owner"},
                             transcript_ref="00:00:10-00:00:20",
                             approval={"approved_by": "owner", "approved_at": tog.NOW,
                                       "summary_sha256": sha(self.SUM), "transcript_sha256": sha(self.TR)})
                   for n, a in enumerate((anchor, *more_anchors), 1)]
        (d / "annotations.json").write_text(json.dumps(
            {"summary_sha256": sha(self.SUM), "transcript_sha256": sha(self.TR), "entries": entries}),
            encoding="utf-8")
        segs = {k: v["sha256"] for k, v in og.segment_inventory(self.TR).items()}
        dec = {"id": "d1", "range": "00:02:00-00:03:01", "disposition": "accepted-omitted", "source": "owner",
               "rationale": "off topic", "date": "2026-12-09",
               "evidence": {"segments": {k: segs[k] for k in ("cap-000120", "cap-000180")}}}
        (d / "omissions-decided.json").write_text(json.dumps({"decisions": [dec, *self.padding_decisions(segs),
                                                                            *extra_decisions]}), encoding="utf-8")
        claims = fidelity.extract_claims(self.SUM)
        spec = {"c001": ("pass", [("00:00:10-00:00:40", "một hai ba")]),
                "c003": ("pass", [("00:00:30", "bảy tám chín")])}
        agg = rows(claims, spec)
        agg[1].update(status="fail", evidence=[], issues=[{"finding": "not in transcript"}])

        def run(final, baseline=None):
            return og.evaluate(d, self.SUM.encode(), self.TR, claims, agg, [], audit or tog.AUDIT, tog.verdict,
                               checker or tog.Checker(), baseline, "rules-1", ROOT, None, final, self.TR.encode())
        full = run(True)
        provisional = run(False, baseline=full["record"])
        final = og.finalize(full, provisional)
        self.store(final)
        return final

    def store(self, gate):
        (self.dir / "review.md").write_text(json.dumps({
            "video_id": "v", "summary_sha256": sha(self.SUM), "verdict": gate["verdict"], "chunks": 1,
            "claims": gate["claims"], "concerns": gate["concerns"], "coverage_complete": gate["coverage_complete"],
            "omissions": [], "owner_gate": gate}, ensure_ascii=False), encoding="utf-8")

    def release(self, gate, **over):
        record = {"recorded_by": "owner", "recorded_at": "2026-12-09", "verdict": gate["verdict"],
                  **og.input_hashes(self.dir, self.SUM.encode(), self.TR.encode()),
                  "owner_asserted": [{"claim_id": r["claim_id"], "ledger_ref": r["ledger_ref"]}
                                     for r in gate["owner_asserted"]]}
        record.update(over)
        (self.dir / "owner-release.json").write_text(json.dumps(record), encoding="utf-8")

    def test_a_confirmed_qualified_result_with_a_matching_release_is_publishable(self):
        final = self.build()
        self.assertEqual(final["verdict"], "pass with 1 owner-asserted claims and 1 accepted omission")  # one decision range
        self.assertFalse(queue_state.publishable(self.dir))  # no release record yet
        self.release(final)
        self.assertTrue(queue_state.release_publishable(self.dir))
        self.assertTrue(queue_state.publishable(self.dir))

    def test_a_partial_claim_must_be_marked_as_seen(self):
        final = self.build(anchor="Câu hai")
        self.assertTrue(final["owner_asserted"][0]["partial"])
        self.release(final)
        self.assertFalse(queue_state.release_publishable(self.dir))
        item = {k: final["owner_asserted"][0][k] for k in ("claim_id", "ledger_ref")}
        for bad in (False, "true", 1, None):
            with self.subTest(bad):
                self.release(final, owner_asserted=[{**item, "partial_seen": bad}])
                self.assertFalse(queue_state.release_publishable(self.dir))
        self.release(final, owner_asserted=[{**item, "partial_seen": True}])
        self.assertTrue(queue_state.release_publishable(self.dir))

    def test_every_partial_claim_must_be_marked_as_seen(self):
        final = self.build(anchor="Câu hai", more_anchors=("ba.",))
        self.assertEqual([r["partial"] for r in final["owner_asserted"]], [True, True])
        items = [{k: r[k] for k in ("claim_id", "ledger_ref")} for r in final["owner_asserted"]]
        for marked in ((0,), (1,), (0, 1)):
            with self.subTest(marked):
                self.release(final, owner_asserted=[{**item, "partial_seen": True} if n in marked else item
                                                    for n, item in enumerate(items)])
                self.assertEqual(queue_state.release_publishable(self.dir), marked == (0, 1))

    def test_a_stored_partial_flag_cannot_waive_the_acknowledgement(self):
        final = self.build(anchor="Câu hai")
        gate = copy.deepcopy(final)
        for row in gate["owner_asserted"] + [c for c in gate["claims"] if c["status"] == "owner_asserted"]:
            row["partial"] = False
        self.store(gate)
        self.release(gate)
        self.assertFalse(queue_state.release_publishable(self.dir))

    def test_an_omitted_decisions_hash_is_refused_also_without_a_decisions_file(self):
        final = self.build()
        (self.dir / "omissions-decided.json").unlink()
        gate = copy.deepcopy(final)
        gate["binding"]["decisions_sha256"] = None
        self.store(gate)
        self.release(gate)  # writes "decisions_sha256": null
        self.assertTrue(queue_state.release_publishable(self.dir))
        record = json.loads((self.dir / "owner-release.json").read_text(encoding="utf-8"))
        del record["decisions_sha256"]
        (self.dir / "owner-release.json").write_text(json.dumps(record), encoding="utf-8")
        self.assertFalse(queue_state.release_publishable(self.dir))

    def test_both_bases_count_on_the_owners_word(self):
        for basis in ("audio-confirmed", "approved-paraphrase"):
            with self.subTest(basis):
                final = self.build(basis)
                self.release(final)
                self.assertTrue(queue_state.release_publishable(self.dir))

    def test_every_binding_must_match(self):
        final = self.build()
        for key in ("summary_sha256", "transcript_sha256", "ledger_sha256", "decisions_sha256", "verdict"):
            with self.subTest(key):
                self.release(final, **{key: "0" * 64 if key != "verdict" else "pass"})
                self.assertFalse(queue_state.release_publishable(self.dir))

    def test_the_stored_review_must_carry_the_same_hashes_and_verdict(self):
        final = self.build()
        self.release(final)
        for name, change in {"binding": lambda r: r["owner_gate"]["binding"].update(ledger_sha256="0" * 64),
                             "review summary hash": lambda r: r.update(summary_sha256="0" * 64),
                             "review verdict": lambda r: r.update(verdict="pass")}.items():
            review = json.loads((self.dir / "review.md").read_text(encoding="utf-8"))
            change(review)
            (self.dir / "review.md").write_text(json.dumps(review, ensure_ascii=False), encoding="utf-8")
            with self.subTest(name):
                self.assertFalse(queue_state.release_publishable(self.dir))
            self.store(final)
            self.assertTrue(queue_state.release_publishable(self.dir))

    def test_the_release_must_list_every_owner_asserted_claim_with_its_ledger_ref(self):
        final = self.build()
        for bad in ([], [{"claim_id": "c002", "ledger_ref": "other"}],
                    [{"claim_id": "c002", "ledger_ref": "a1"}, {"claim_id": "c001", "ledger_ref": "a1"}]):
            with self.subTest(bad):
                self.release(final, owner_asserted=bad)
                self.assertFalse(queue_state.release_publishable(self.dir))

    def test_the_release_must_be_dated_and_by_the_owner(self):
        final = self.build()
        for over in ({"recorded_by": "builder"}, {"recorded_at": "2026-13-40"}, {"recorded_at": None}):
            with self.subTest(over):
                self.release(final, **over)
                self.assertFalse(queue_state.release_publishable(self.dir))

    def test_changed_files_after_the_release_make_it_false(self):
        final = self.build()
        self.release(final)
        (self.dir / "transcript.md").write_text(self.TR + "[00:04:00] thêm\n", encoding="utf-8")
        self.assertFalse(queue_state.release_publishable(self.dir))

    def test_provisional_unconfirmed_unresolved_never_release(self):
        final = self.build()
        for name, change in {
                "provisional": lambda g: g.update(provisional=True, final=False),
                "unconfirmed": lambda g: g.update(verdict="unconfirmed"),
                "unresolved": lambda g: g.update(verdict="unresolved"),
                "not confirmed": lambda g: g["confirmation"].update(confirmed=False),
                "owner list": lambda g: g.update(owner_decisions_needed=[{"claim_id": "c001"}]),
                "no coverage": lambda g: g.update(coverage_complete=False),
                "unresolved list": lambda g: g.update(unresolved=[{"field": "verdict"}]),
        }.items():
            gate = copy.deepcopy(final)
            change(gate)
            self.store(gate)
            self.release(final, verdict=gate["verdict"])
            with self.subTest(name):
                self.assertFalse(queue_state.release_publishable(self.dir))

    def test_a_failing_claim_or_a_material_concern_blocks(self):
        final = self.build()
        gate = copy.deepcopy(final)
        gate["claims"][2].update(status="fail", issues=[{"finding": "x"}])
        self.store(gate)
        self.release(final)
        self.assertFalse(queue_state.release_publishable(self.dir))
        gate = copy.deepcopy(final)
        gate["claims"][2]["status"] = "flag"  # nothing else wrong with it: the status alone blocks
        self.store(gate)
        self.assertFalse(queue_state.release_publishable(self.dir))
        gate = copy.deepcopy(final)
        gate["concerns"] = [{"severity": "material", "finding": "x"}]
        self.store(gate)
        self.assertFalse(queue_state.release_publishable(self.dir))

    def test_an_ordinary_claim_still_needs_verbatim_evidence_but_an_asserted_one_does_not(self):
        final = self.build()
        gate = copy.deepcopy(final)
        gate["claims"][2]["evidence"] = [{"timestamp": "00:00:30", "quote": "không có trong bản ghi"}]
        self.store(gate)
        self.release(final)
        self.assertFalse(queue_state.release_publishable(self.dir))
        self.assertEqual(final["claims"][1]["status"], "owner_asserted")  # no transcript support, yet it counts

    def test_the_verdict_must_be_the_qualified_shape(self):
        final = self.build()
        gate = copy.deepcopy(final)
        gate["verdict"] = "pass"
        self.store(gate)
        self.release(final, verdict="pass")
        self.assertFalse(queue_state.release_publishable(self.dir))

    def test_the_plain_pass_rule_is_unchanged_and_a_release_does_not_pass_it(self):
        final = self.build()
        self.release(final)
        self.assertIsNone(queue_state.current_review(self.dir))
        self.assertIsNone(queue_state.completed_review(self.dir))


# ------------------------------------------------------------------ fix round 2 (review of dcd2c22..2cb6cdb)

class RulesHashConfirmation(Base):
    """M1: a pair confirms only under the same review rules."""

    ALL = Confirmation.ALL

    def test_a_pair_under_different_review_rules_does_not_confirm(self):
        delta = self.run_gate(self.ALL, final=False, rules="rules-A")
        full = self.run_gate(self.ALL, rules="rules-B")
        out = og.confirm_full(delta, full)
        self.assertFalse(out["confirmed"])
        self.assertEqual([u["field"] for u in out["unresolved"]], ["rules_hash"])
        self.assertEqual(out["unresolved"][0]["delta"], delta["record"]["rules_hash"])
        self.assertEqual(out["unresolved"][0]["full"], full["record"]["rules_hash"])

    def test_a_pair_under_equal_rules_still_confirms(self):
        covered = Confirmation.COVERED
        out = og.confirm_full(self.run_gate(covered, final=False, rules="rules-A"), self.run_gate(covered, rules="rules-A"))
        self.assertTrue(out["confirmed"], out)
        self.assertEqual(out["rules_hash"], og.rules_hash("rules-A", og.checker_fingerprint(tog.Checker())))

    def test_a_missing_rules_hash_is_a_difference(self):
        delta, full = self.run_gate(self.ALL, final=False), self.run_gate(self.ALL)
        for gate in (delta, full):
            changed = copy.deepcopy(gate)
            del changed["record"]["rules_hash"]
            a, b = (changed, full) if gate is delta else (delta, changed)
            with self.subTest("provisional" if gate is delta else "final"):
                self.assertIn("rules_hash", [u["field"] for u in og.confirm_full(a, b)["unresolved"]])

    def test_a_rules_hash_missing_on_both_sides_is_a_difference(self):
        delta, full = self.run_gate(self.ALL, final=False), self.run_gate(self.ALL)
        del delta["record"]["rules_hash"], full["record"]["rules_hash"]
        out = og.confirm_full(delta, full)
        self.assertFalse(out["confirmed"])
        self.assertEqual([u["field"] for u in out["unresolved"]], ["rules_hash"])

    def test_finalize_with_a_stale_rules_provisional_run_reads_unresolved(self):
        delta = self.run_gate(self.ALL, final=False, rules="rules-old")
        done = og.finalize(self.run_gate(self.ALL, rules="rules-new"), delta)
        self.assertEqual(done["verdict"], og.UNRESOLVED)
        self.assertFalse(done["confirmation"]["confirmed"])
        self.assertEqual([u["field"] for u in done["unresolved"]], ["rules_hash"])


class ContradictedClaimCoverage(Base):
    """L1: a claim the contradiction check fails covers no caption."""

    class Contradicts(tog.Checker):
        def check(self, claim_text, transcript_text, entry):
            out = super().check(claim_text, transcript_text, entry)
            out.update(contradicts=True, evidence=[{"quote": "mười một", "timestamp": "00:02:00", "reason": "nói khác", "contradicts_claim": True}])
            return out

    def ledger(self):
        e = tog.entry(anchor="Câu đầu.", occurrence=None, transcript_ref="00:00:10-00:00:20",
                      approval={"approved_by": "owner", "approved_at": tog.NOW, "summary_sha256": sha(S),
                                "transcript_sha256": sha(T)})
        (self.dir / "annotations.json").write_text(json.dumps(
            {"summary_sha256": sha(S), "transcript_sha256": sha(T), "entries": [e]}), encoding="utf-8")

    def test_a_contradicted_ledgered_claim_covers_nothing_by_quote_or_window(self):
        spec = {"c001": ("pass", [("00:00:10-00:00:40", "một hai ba")])}
        clean = self.run_gate(spec)  # the same claim without a ledger entry covers by quote and by window
        self.assertEqual(sorted(clean["coverage_basis"]), ["cap-000010", "cap-000020", "cap-000030"])
        self.ledger()
        g = self.run_gate(spec, checker=self.Contradicts())
        self.assertEqual(g["claims"][0]["status"], "fail")
        self.assertEqual(g["coverage_basis"], {})
        self.assertEqual(g["captions_covered"], [])
        pending = [og.parse_range(r) for r in g["gaps"]["pending"]]
        for seg in g["segments"]:
            if seg["id"] in ("cap-000010", "cap-000020", "cap-000030"):
                with self.subTest(seg["id"]):
                    self.assertTrue(any(a <= seg["start"] and seg["end"] <= b for a, b in pending))
        row = g["mapping"][0]
        self.assertEqual((row["covered_words"], row["window"]), ({}, []))
        self.assertTrue(row["evidence"])  # the evidence stays on record
        self.assertIn("contradiction check", row["coverage_excluded"])

    def test_a_contradicted_claim_is_not_reused_from_a_baseline_that_did_not_contradict_it(self):
        """M-1: the `and not failed` reuse guard. Same checker class in both runs, so the rules hash is equal."""
        spec = {"c001": ("flag", [("00:00:10", "một hai ba")])}
        first = self.run_gate(spec, checker=self.Contradicts())  # no ledger entry: nothing to contradict yet
        self.assertEqual(sorted(first["coverage_basis"]), ["cap-000010"])
        self.ledger()
        g = self.run_gate(spec, final=False, baseline=first["record"], checker=self.Contradicts())
        self.assertIsNone(g["delta"]["reuse_blocked"])
        self.assertNotIn("c001", g["delta"]["mapping"]["reused"])
        self.assertEqual(g["coverage_basis"], {})
        self.assertIn("00:00:10-00:00:11", g["gaps"]["pending"])  # cap-000010 is pending


class KeptRecordOnlyForAReview(Base):
    """M2: --record-dir keeps only the record of a review that happened in this run."""

    REPLY = json.dumps({"claims": [{"id": "c001", "status": "in_slice", "supported": True, "attributed": True,
                                    "qualifications_preserved": True, "contradicts": False, "finding": "",
                                    "quote": "Một hai."}], "concerns": [], "omitted_topics": []})

    def video(self, name, vid):
        d = self.dir / "videos" / name
        d.mkdir(parents=True)
        (d / "summary.md").write_text("## [00:00:01] P\n- Một hai.\n", encoding="utf-8")
        (d / "transcript.md").write_text("[00:00:01] Một hai.\n", encoding="utf-8")
        (d / "metadata.json").write_text(json.dumps({"video_id": vid}), encoding="utf-8")
        return d

    def batch(self, **kw):
        return review_summaries.run_batch(self.dir / "videos", lambda p: self.REPLY, ROOT, commit=False,
                                          log=lambda m: None, **kw)

    def test_a_skipped_current_video_is_not_recorded(self):
        self.video("2026-12-10-b", "vb")
        older = self.video("2026-12-09-a", "va")
        self.assertEqual(self.batch(limit=1)["done"], ["vb"])  # newest first: vb is now current
        out = self.dir / "rec"
        result = self.batch(limit=1, record_dir=out)
        self.assertEqual((result["skipped"], result["done"]), (["vb"], ["va"]))
        lines = [line for line in (out / "record.md").read_text(encoding="utf-8").splitlines() if line.startswith("- ")]
        self.assertEqual(len(lines), 1, lines)
        digest = og.sha256_bytes((older / "review.md").read_bytes())
        self.assertIn("video `va`", lines[0])
        self.assertIn("verdict `pass`", lines[0])
        self.assertIn(digest, lines[0])
        self.assertEqual((out / "review.md").read_bytes(), (older / "review.md").read_bytes())

    def test_a_record_dir_naming_another_video_fails_before_any_model_call(self):
        self.video("2026-12-09-a", "va")
        out = self.dir / "rec"
        out.mkdir()
        (out / "record.md").write_text("# Gate run record\n\n- video `other`, verdict `pass`: review.md SHA-256 `x`\n",
                                       encoding="utf-8")
        calls = []
        result = review_summaries.run_batch(self.dir / "videos", lambda p: calls.append(p) or self.REPLY, ROOT,
                                            limit=1, commit=False, log=lambda m: None, record_dir=out)
        self.assertEqual((result["failed"], result["done"], calls), (["va"], [], []))
        self.assertFalse((out / "review.md").exists())

    def test_keep_record_refuses_a_folder_of_another_video(self):
        (self.dir / "review.md").write_text('{"video_id": "v1", "verdict": "pass"}\n', encoding="utf-8")
        out = self.dir / "rec"
        review_summaries.keep_record(self.dir, out)
        self.assertIn("- video `v1`, verdict `pass`:", (out / "record.md").read_text(encoding="utf-8"))
        with self.assertRaises(review_summaries.ReviewError) as ctx:
            review_summaries.keep_record(self.dir, out, "v2")
        self.assertIn("v1", str(ctx.exception))

    def failing_batch(self, out, **kw):
        self.video("2026-12-09-a", "va")
        calls = []
        result = review_summaries.run_batch(self.dir / "videos", lambda p: calls.append(p) or self.REPLY, ROOT,
                                            limit=1, commit=False, log=lambda m: None, record_dir=out, **kw)
        return result, calls

    def test_an_unusable_record_dir_fails_before_any_model_call(self):
        file_path = self.dir / "afile"
        file_path.write_text("x", encoding="utf-8")
        bad_text = self.dir / "badtext"
        bad_text.mkdir()
        (bad_text / "record.md").write_bytes(b"\xff\xfe\x00bad")
        unreadable = self.dir / "unreadable"
        (unreadable / "record.md").mkdir(parents=True)  # reading it raises an OSError
        held = self.dir / "held"
        held.mkdir()
        (held / "review.md").write_text("{}", encoding="utf-8")
        for name, path in (("a file", file_path), ("not UTF-8", bad_text), ("unreadable record.md", unreadable),
                           ("holds a review.md", held)):
            with self.subTest(name):
                shutil.rmtree(self.dir / "videos", ignore_errors=True)
                result, calls = self.failing_batch(path)
                self.assertEqual((result["failed"], result["done"], calls), (["va"], [], []))
        with self.assertRaisesRegex(review_summaries.ReviewError, "not a directory"):
            review_summaries.check_record_dir(file_path, "va")

    def test_a_keep_record_failure_is_failed_uncommitted_and_logged(self):
        self.video("2026-12-09-a", "va")
        logs = []
        for exc in (review_summaries.ReviewError("disk full"), OSError("disk full")):
            with self.subTest(type(exc).__name__), mock.patch.object(review_summaries, "keep_record", side_effect=exc), \
                    mock.patch.object(review_summaries, "commit_review") as commit:
                logs.clear()
                result = review_summaries.run_batch(self.dir / "videos", lambda p: self.REPLY, ROOT, limit=1,
                                                    log=logs.append, record_dir=self.dir / "rec")
                self.assertEqual((result["failed"], result["done"]), (["va"], []))
                commit.assert_not_called()
                kept = self.dir / "videos" / "2026-12-09-a" / "review.md"
                self.assertIn("va: review.md written but NOT recorded or committed (disk full); record and commit "
                              f"it by hand; keep {kept} in place (later runs compare with it); batch stopped", logs)
                self.assertTrue((self.dir / "videos" / "2026-12-09-a" / "review.md").exists())
                (self.dir / "videos" / "2026-12-09-a" / "review.md").unlink()

    def test_a_failed_record_write_stops_the_batch(self):
        self.video("2026-12-10-b", "vb")
        older = self.video("2026-12-09-a", "va")
        calls = []
        with mock.patch.object(review_summaries, "keep_record", side_effect=review_summaries.ReviewError("full")):
            result = review_summaries.run_batch(self.dir / "videos", lambda p: calls.append(p) or self.REPLY, ROOT,
                                                limit=1, commit=False, log=lambda m: None,
                                                record_dir=self.dir / "rec")
        self.assertEqual((result["failed"], result["done"], len(calls)), (["vb"], [], 1))
        self.assertFalse((older / "review.md").exists())

    @unittest.skipIf(not hasattr(os, "geteuid") or os.geteuid() == 0, "needs a user that permissions apply to")
    def test_a_permission_error_on_the_record_dir_is_a_review_error_before_any_model_call(self):
        locked = self.dir / "locked"
        locked.mkdir()
        locked.chmod(0)
        self.addCleanup(locked.chmod, 0o700)
        for name, path in (("the folder", locked), ("its parent", locked / "rec")):
            with self.subTest(name):
                shutil.rmtree(self.dir / "videos", ignore_errors=True)
                result, calls = self.failing_batch(path)
                self.assertEqual((result["failed"], result["done"], calls), (["va"], [], []))
                with self.assertRaises(review_summaries.ReviewError):
                    review_summaries.check_record_dir(path, "va")

    @unittest.skipIf(not hasattr(os, "geteuid") or os.geteuid() == 0, "needs a user that permissions apply to")
    def test_an_unwritable_record_dir_fails_before_any_model_call(self):
        read_only = self.dir / "readonly"
        read_only.mkdir()
        read_only.chmod(0o500)
        self.addCleanup(read_only.chmod, 0o700)
        locked_record = self.dir / "lockedrecord"
        locked_record.mkdir()
        (locked_record / "record.md").write_text("# Gate run record\n\n", encoding="utf-8")
        (locked_record / "record.md").chmod(0o400)
        for name, path in (("the folder", read_only), ("a missing folder under it", read_only / "a" / "rec"),
                           ("record.md", locked_record)):
            with self.subTest(name):
                shutil.rmtree(self.dir / "videos", ignore_errors=True)
                result, calls = self.failing_batch(path)
                self.assertEqual((result["failed"], result["done"], calls), (["va"], [], []))
                with self.assertRaisesRegex(review_summaries.ReviewError, "not writable"):
                    review_summaries.check_record_dir(path, "va")

    def test_a_dangling_symlink_review_md_is_refused(self):
        out = self.dir / "rec"
        out.mkdir()
        (out / "review.md").symlink_to(self.dir / "nowhere")
        result, calls = self.failing_batch(out)
        self.assertEqual((result["failed"], result["done"], calls), (["va"], [], []))
        with self.assertRaisesRegex(review_summaries.ReviewError, "already holds a review.md"):
            review_summaries.check_record_dir(out, "va")
        self.assertFalse((self.dir / "nowhere").exists())

    def test_keep_record_turns_an_os_error_into_a_review_error(self):
        (self.dir / "review.md").write_text('{"video_id": "v1"}\n', encoding="utf-8")
        out = self.dir / "rec"
        out.mkdir()
        (out / "record.md").mkdir()  # appending to it fails after review.md was copied
        with mock.patch.object(review_summaries, "check_record_dir"), \
                self.assertRaises(review_summaries.ReviewError):
            review_summaries.keep_record(self.dir, out)

    def test_a_video_id_with_a_backtick_or_a_newline_is_refused(self):
        (self.dir / "review.md").write_text('{"verdict": "pass"}\n', encoding="utf-8")
        for vid in ("a`b", "a\nb", "a\rb"):
            with self.subTest(repr(vid)), self.assertRaises(review_summaries.ReviewError):
                review_summaries.keep_record(self.dir, self.dir / "rec", vid)
        self.assertFalse((self.dir / "rec").exists())


SV = "## [00:00:01] P\n- Một hai ba.\n- Bốn năm sáu.\n"
TV = "[00:00:01] Một hai ba.\n[00:00:05] Bốn năm sáu.\n"


class Wiring(Base):
    """M3: the new-pair, final, record-dir paths through review_video, run_batch and main with a fake client."""

    def setUp(self):
        super().setUp()
        self.vdir = self.dir / "videos" / "2026-12-09-v"
        self.vdir.mkdir(parents=True)
        (self.vdir / "summary.md").write_text(SV, encoding="utf-8")
        (self.vdir / "transcript.md").write_text(TV, encoding="utf-8")
        (self.vdir / "metadata.json").write_text('{"video_id": "v"}', encoding="utf-8")
        (self.vdir / "annotations.json").write_text(json.dumps(
            {"summary_sha256": sha(SV), "transcript_sha256": sha(TV), "entries": []}), encoding="utf-8")
        self.calls = []
        self.good = tog.model_client(self.calls)
        # No model call: the contradiction checker every path builds is the synthetic one.
        patcher = mock.patch.object(review_summaries.owner_gate, "ModelContradictionChecker",
                                    lambda ask, *a, **k: tog.Checker())
        patcher.start()
        self.addCleanup(patcher.stop)

    def bad(self, prompt):
        """Like the good client, but never finds the second claim (its status differs)."""
        raw = self.good(prompt)
        if "<candidates>" in prompt:
            return raw
        data = json.loads(raw)
        data["claims"] = [c if c["id"] != "c002" else {"id": "c002", "status": "not_in_slice"} for c in data["claims"]]
        return json.dumps(data, ensure_ascii=False)

    def review(self, client, **kw):
        return review_summaries.review_video(self.vdir, client, sleep=lambda s: None, log=lambda m: None, **kw)

    def main(self, *argv, client=None):
        return review_summaries.main(["--videos-dir", str(self.dir / "videos"), "--no-commit", *argv],
                                     client=client or self.good)

    def stored(self):
        return json.loads((self.vdir / "review.md").read_text(encoding="utf-8"))["owner_gate"]

    def unresolved(self):
        self.assertTrue(self.review(self.good)["owner_gate"]["provisional"])
        result = self.review(self.bad, final=True)
        self.assertEqual(result["verdict"], og.UNRESOLVED)
        self.assertIn("claim_statuses", [u["field"] for u in result["owner_gate"]["unresolved"]])
        return (self.vdir / "review.md").read_bytes()

    def test_an_unresolved_result_is_skipped_without_new_pair(self):
        before = self.unresolved()
        n = len(self.calls)
        self.assertEqual(self.review(self.good)["verdict"], og.UNRESOLVED)
        done = review_summaries.run_batch(self.dir / "videos", self.good, ROOT, commit=False, log=lambda m: None)
        self.assertEqual((done["skipped"], done["done"]), (["v"], []))
        self.assertEqual(self.main(), 0)
        self.assertEqual(len(self.calls), n)  # no model call
        self.assertEqual((self.vdir / "review.md").read_bytes(), before)

    def test_new_pair_then_final_clears_unresolved_and_keeps_the_old_result_on_record(self):
        before = self.unresolved()
        self.assertEqual(self.main("--new-pair"), 0)
        fresh = self.stored()
        self.assertTrue(fresh["provisional"])
        self.assertIsNone(fresh["delta"])  # nothing reused from the unresolved result
        self.assertEqual(fresh["supersedes"]["verdict"], og.UNRESOLVED)
        self.assertEqual(fresh["supersedes"]["review_sha256"], og.sha256_bytes(before))
        self.assertEqual(self.main("--final"), 0)
        final = self.stored()
        self.assertTrue(final["confirmation"]["confirmed"], final["confirmation"])
        self.assertEqual(final["verdict"], "pass")
        self.assertEqual(final["supersedes"], fresh["supersedes"])

    def test_each_final_run_keeps_the_provisional_result_of_its_own_pair(self):
        self.unresolved()
        first = (self.vdir / og.PROVISIONAL_NAME).read_bytes()
        self.assertEqual(self.main("--new-pair"), 0)
        self.assertNotIn("provisional_sha256", self.stored())
        second = (self.vdir / "review.md").read_bytes()
        self.assertEqual((self.vdir / og.PROVISIONAL_NAME).read_bytes(), first)  # left over until the next final run
        self.assertEqual(self.main("--final"), 0)
        self.assertEqual((self.vdir / og.PROVISIONAL_NAME).read_bytes(), second)
        self.assertEqual(self.stored()["provisional_sha256"], og.sha256_bytes(second))

    def test_new_pair_on_a_confirmed_result_changes_nothing(self):
        self.review(self.good)
        self.assertTrue(self.review(self.good, final=True)["owner_gate"]["confirmation"]["confirmed"])
        before, n = (self.vdir / "review.md").read_bytes(), len(self.calls)
        self.review(self.good, new_pair=True)
        self.assertEqual(self.main("--new-pair"), 0)
        self.assertEqual(len(self.calls), n)
        self.assertEqual((self.vdir / "review.md").read_bytes(), before)

    def test_new_pair_with_final_is_rejected_by_the_cli(self):
        with self.assertRaises(SystemExit):
            self.main("--new-pair", "--final")
        self.assertEqual(self.calls, [])

    def test_record_dir_without_limit_one_is_rejected(self):
        for extra in ((), ("--limit", "2")):
            with self.subTest(extra), self.assertRaises(SystemExit):
                self.main("--record-dir", str(self.dir / "rec"), *extra)
        self.assertEqual(self.calls, [])

    def test_record_dir_is_passed_through_main_and_run_batch(self):
        out = self.dir / "rec"
        self.assertEqual(self.main("--limit", "1", "--record-dir", str(out)), 0)
        text = (out / "record.md").read_text(encoding="utf-8")
        self.assertIn("- video `v`, verdict `provisional pass`:", text)
        self.assertIn(og.sha256_bytes((self.vdir / "review.md").read_bytes()), text)


class MutationGaps(Base):
    """Direct unit tests for code paths the mutation check of 3.3 showed nothing was catching."""

    def test_claim_mapping_gives_no_time_window_to_a_flag_claim(self):
        g = self.run_gate({"c001": ("flag", [("00:00:10-00:00:40", "một hai ba")])})
        self.assertEqual(g["mapping"][0]["window"], [])
        self.assertEqual(g["coverage_basis"], {"cap-000010": "quote"})

    def test_summarised_by_with_an_empty_claims_list_is_rejected(self):
        segs = og.segment_inventory(T)
        d = SummarisedBy.decisions(self, claims=[], claim_hashes={})
        with self.assertRaises(og.OwnerGateError) as ctx:
            og.validate_decisions({"decisions": [d]}, segs)
        self.assertIn("needs claims", ctx.exception.errors[0]["error"])

    def test_summarised_by_ranges_are_not_applied_where_decisions_conflict(self):
        segs = og.segment_inventory(T)
        by = SummarisedBy.decisions(self)
        acc = {**SummarisedBy.decisions(self, id="a1", disposition="accepted-omitted")}
        acc.pop("claims"), acc.pop("claim_hashes")
        decisions = og.validate_decisions({"decisions": [by, acc]}, segs)
        out = og.reconcile([(120, 121)], decisions)
        self.assertEqual(out["summarised_ranges"], [])
        self.assertEqual(out["accepted_ranges"], [])
        self.assertEqual(out["conflicts"][0]["decisions"], ["s1", "a1"])
        self.assertEqual(out["pending"], ["00:02:00-00:02:01"])

    def test_group_ranges_allows_exactly_300_seconds_and_cuts_301(self):
        segs = {"a": {"start": 0, "end": 1}, "b": {"start": 150, "end": 151}, "c": {"start": 299, "end": 300},
                "d": {"start": 300, "end": 301}}
        g = draft_omissions.group_ranges
        self.assertEqual(g(["00:00:00-00:00:01", "00:04:59-00:05:00"], segs), [(0, 300)])
        self.assertEqual(g(["00:00:00-00:00:01", "00:05:00-00:05:01"], segs), [(0, 1), (300, 301)])
        self.assertEqual(g(["00:00:00-00:05:00"], segs), [(0, 300)])
        # a 300 s range is never cut, even when a caption runs past its end
        self.assertEqual(g(["00:00:00-00:05:00"], {"a": {"start": 0, "end": 1}, "c": {"start": 295, "end": 302}}),
                         [(0, 300)])
        self.assertEqual(g(["00:00:00-00:05:01"], segs), [(0, 300), (300, 301)])

    def test_candidates_honour_the_section_end(self):
        (self.dir / "summary.md").write_text(S, encoding="utf-8")
        review = {"claims": [{"id": c, "status": "pass"} for c in ("c001", "c002", "c003")]}
        ids = lambda iv: [c["claim_id"] for c in draft_omissions.candidates(self.dir, iv, review)]  # noqa: E731
        self.assertEqual(ids((120, 121)), ["c001", "c002"])
        self.assertEqual(ids((290, 310)), [])  # crosses the end of section 1 (00:05:00) and starts before section 2
        self.assertEqual(ids((300, 310)), ["c003"])

    def test_preflight_is_case_insensitive_and_raises_on_ledger_errors(self):
        summary = "## [00:00:00] Một\n- THEO CHỦ SỞ HỮU, câu này đúng.\n"
        claims = fidelity.extract_claims(summary)
        ledger = self.dir / "annotations.json"
        ledger.write_text(json.dumps({"summary_sha256": sha(summary), "transcript_sha256": sha(T), "entries": []}),
                          encoding="utf-8")
        with self.assertRaises(og.OwnerGateError) as ctx:
            og.preflight(self.dir, summary.encode(), T.encode(), claims)
        self.assertEqual(ctx.exception.errors[0]["ref"], "c001")
        plain = "## [00:00:00] Một\n- Câu thường.\n"
        ledger.write_text(json.dumps({"summary_sha256": "0" * 64, "transcript_sha256": sha(T), "entries": []}),
                          encoding="utf-8")  # bound to another summary: a ledger error, no marker involved
        with self.assertRaises(og.OwnerGateError):
            og.preflight(self.dir, plain.encode(), T.encode(), fidelity.extract_claims(plain))

    def apply_over(self, previous, new_pair=True):
        claims = fidelity.extract_claims(S)
        return og.apply(self.dir, S.encode(), T, claims, rows(claims, Confirmation.ALL), [], tog.AUDIT, tog.verdict,
                        tog.Checker(), previous, "rules-1", ROOT, None, final=False, transcript_bytes=T.encode(),
                        new_pair=new_pair)

    def test_supersedes_only_over_an_unresolved_result_on_the_same_inputs(self):
        (self.dir / "summary.md").write_text(S, encoding="utf-8")
        (self.dir / "transcript.md").write_text(T, encoding="utf-8")
        (self.dir / "annotations.json").write_text(json.dumps(
            {"summary_sha256": sha(S), "transcript_sha256": sha(T), "entries": []}), encoding="utf-8")
        binding = og.input_hashes(self.dir, S.encode(), T.encode())
        old = {"verdict": og.UNRESOLVED, "unresolved": [{"field": "verdict"}], "binding": binding}
        self.assertEqual(self.apply_over(old)["supersedes"]["verdict"], og.UNRESOLVED)
        for name, previous in {"not unresolved": {**old, "verdict": "pass"},
                               "other inputs": {**old, "binding": {**binding, "ledger_sha256": "0" * 64}}}.items():
            with self.subTest(name):
                self.assertNotIn("supersedes", self.apply_over(previous))
        self.assertNotIn("supersedes", self.apply_over(old, new_pair=False))

    def test_current_review_with_new_pair_bypasses_only_unresolved(self):
        full = self.run_gate(Confirmation.ALL)
        (self.dir / "annotations.json").write_text("{}", encoding="utf-8")
        rules = og.rules_hash("rules-1", og.checker_fingerprint(tog.Checker()))
        for verdict, skipped in ((og.UNRESOLVED, False), ("pass", True), ("provisional pass", True)):
            gate = {**full, "verdict": verdict, "binding": og.input_hashes(self.dir, S.encode(), T.encode()),
                    "record": {**full["record"], "rules_hash": rules}}
            (self.dir / "review.md").write_text(json.dumps(
                {"verdict": verdict, "summary_sha256": sha(S), "owner_gate": gate}), encoding="utf-8")
            with self.subTest(verdict):
                self.assertEqual(og.current_review(self.dir, "rules-1", tog.Checker(), new_pair=True) is not None,
                                 skipped)

    def test_the_rules_version_is_pinned(self):
        self.assertEqual(og.RULES_VERSION, "owner-gate-10")
        self.assertEqual(self.run_gate(Confirmation.ALL)["rules_version"], "owner-gate-10")

    def test_conflicts_to_add_and_changed_evidence_ranges_are_undecided(self):
        delta = self.run_gate(Confirmation.COVERED, final=False)
        full = self.run_gate(Confirmation.COVERED)
        self.assertTrue(og.confirm_full(delta, full)["confirmed"])
        for key in ("conflicts", "to_add", "changed_evidence"):
            changed = copy.deepcopy(delta)
            changed["gaps"][key] = [{"range": ["00:00:10-00:00:11"]}]
            with self.subTest(key):
                out = og.confirm_full(changed, full)
                self.assertEqual([u["field"] for u in out["unresolved"]], ["undecided_ranges"])
                self.assertEqual(out["unresolved"][0]["delta"][key], [["00:00:10-00:00:11"]])

    def test_a_single_run_carries_the_owner_list_and_finalize_replaces_it_with_the_pairs(self):
        spec = dict(Confirmation.ALL, c002=("fail", []))
        single = self.run_gate(spec)
        self.assertEqual([(i["claim_id"], i["statuses"]) for i in single["owner_decisions_needed"]],
                         [("c002", {"run": "fail"})])
        done = og.finalize(single, self.run_gate(spec, final=False))
        self.assertEqual(done["owner_decisions_needed"], done["confirmation"]["owner_decisions_needed"])
        self.assertEqual(done["owner_decisions_needed"][0]["statuses"], {"provisional": "fail", "final": "fail"})


class ReleaseForgery(Base):
    """L2: release_publishable rejects a review edited to dodge its checks."""

    SUM, TR = OwnerRelease.SUM, OwnerRelease.TR
    build, store, release = OwnerRelease.build, OwnerRelease.store, OwnerRelease.release

    def edit(self, change):
        review = json.loads((self.dir / "review.md").read_text(encoding="utf-8"))
        change(review)
        (self.dir / "review.md").write_text(json.dumps(review, ensure_ascii=False), encoding="utf-8")

    def forged(self, change):
        final = self.build()
        self.release(final)
        self.assertTrue(queue_state.release_publishable(self.dir))
        self.edit(change)
        return queue_state.release_publishable(self.dir)

    def test_concerns_must_be_a_list(self):
        for bad in ("material", {"severity": "material"}, None):
            with self.subTest(bad):
                self.assertFalse(self.forged(lambda r: r.update(concerns=bad)))

    def test_the_owner_lists_must_be_present_in_gate_and_confirmation(self):
        self.assertFalse(self.forged(lambda r: r["owner_gate"].pop("owner_decisions_needed")))
        self.assertFalse(self.forged(lambda r: r["owner_gate"]["confirmation"].pop("owner_decisions_needed")))

    def test_the_rules_version_and_the_rules_hash_must_match(self):
        cases = {"old rules version": lambda r: r["owner_gate"].update(rules_version="owner-gate-3"),
                 "no rules version": lambda r: r["owner_gate"].pop("rules_version"),
                 "no record rules hash": lambda r: r["owner_gate"]["record"].pop("rules_hash"),
                 "no rules hash anywhere": lambda r: (r["owner_gate"]["record"].pop("rules_hash"),
                                                      r["owner_gate"]["confirmation"].pop("rules_hash")),
                 "confirmation under other rules":
                     lambda r: r["owner_gate"]["confirmation"].update(rules_hash="0" * 64)}
        for name, change in cases.items():
            with self.subTest(name):
                self.assertFalse(self.forged(change))

    def test_a_non_dict_concern_is_rejected(self):
        for bad in ("material", 1, None, ["material"]):
            with self.subTest(bad):
                self.assertFalse(self.forged(lambda r: r.update(concerns=[bad])))

    def test_a_non_empty_or_missing_confirmation_unresolved_is_rejected(self):
        self.assertFalse(self.forged(lambda r: r["owner_gate"]["confirmation"].pop("unresolved")))
        self.assertFalse(self.forged(lambda r: r["owner_gate"]["confirmation"].update(unresolved=None)))
        self.assertFalse(self.forged(lambda r: r["owner_gate"]["confirmation"].update(
            unresolved=[{"field": "verdict", "delta": "a", "full": "b"}])))

    def test_a_material_concern_in_the_gate_alone_is_rejected(self):
        self.assertFalse(self.forged(lambda r: r["owner_gate"].update(concerns=[{"severity": "material"}])))
        self.assertFalse(self.forged(lambda r: r["owner_gate"].pop("concerns")))

    def test_a_missing_confirmation_rules_hash_alone_is_rejected(self):
        self.assertFalse(self.forged(lambda r: r["owner_gate"]["confirmation"].pop("rules_hash")))


# ------------------------------------------------------------------ story 3.18: a long video needs the signed sample

class ContradictingChecker(tog.Checker):
    """Reports a contradiction of every owner-asserted claim that no review in the ledger covers."""

    def check(self, claim_text, transcript_text, entry):
        outcome = super().check(claim_text, transcript_text, entry)
        return {**outcome, "contradicts": True, "evidence": [
            {"quote": "bốn năm sáu", "timestamp": "00:00:20", "reason": "nói ngược lại", "contradicts_claim": True}]}


class LongVideoRelease(Base):
    """Story 3.18: the owner release of a video over 2 hours also needs the owner's signed coverage sample (R4-R8,
    R10, R11). The fixture is `OwnerRelease`'s with 70 more captions, each decided, the last one at 02:00:01."""

    SUM = OwnerRelease.SUM
    PAD = [*range(400, 7200, 100), 7201]
    TR = T + "".join(tog.caption_at(s) for s in PAD)
    build, store, release = OwnerRelease.build, OwnerRelease.store, OwnerRelease.release

    def padding_decisions(self, segs):
        return [{"id": f"pad-{s}", "range": og.fmt([(s, s + 1)])[0], "disposition": "accepted-omitted",
                 "source": "owner", "rationale": "off topic", "date": "2026-12-09",
                 "evidence": {"segments": {f"cap-{s:06d}": segs[f"cap-{s:06d}"]}}} for s in self.PAD]

    def sign(self, **over):
        (self.dir / og.SAMPLE_NAME).write_text(json.dumps(tog.sample_review_for(self.SUM, self.TR, **over)),
                                               encoding="utf-8")

    def released(self, **kw):
        final = self.build(**kw)
        self.release(final)
        return final

    def test_a_long_video_is_released_only_with_the_signed_sample(self):
        self.released()
        self.assertTrue(og.is_long_video(self.TR.encode()))
        self.assertFalse(queue_state.release_publishable(self.dir))  # R4
        self.assertFalse(queue_state.publishable(self.dir))
        self.sign()
        self.assertTrue(queue_state.release_publishable(self.dir))
        self.assertTrue(queue_state.publishable(self.dir))

    def test_a_sample_that_is_stale_unsigned_partial_or_missed_blocks_the_release(self):
        self.released()
        partial = tog.sample_review_for(self.SUM, self.TR)
        partial["windows"][3]["result"] = ""
        missed = tog.sample_review_for(self.SUM, self.TR)
        missed["windows"][0]["result"] = og.SAMPLE_MISSED
        cases = {"another summary": {"summary_sha256": "0" * 64}, "another transcript": {"transcript_sha256": "0" * 64},
                 "no name": {"recorded_by": ""}, "no date": {"recorded_at": None}, "partial": partial, "missed": missed}
        for name, review in cases.items():
            with self.subTest(name):
                (self.dir / og.SAMPLE_NAME).write_text(json.dumps(review if "windows" in review else
                                                                  tog.sample_review_for(self.SUM, self.TR, **review)),
                                                       encoding="utf-8")
                self.assertFalse(queue_state.release_publishable(self.dir))
                self.assertFalse(queue_state.publishable(self.dir))
        self.sign()
        self.assertTrue(queue_state.release_publishable(self.dir))

    def test_an_edited_sample_blocks_the_release(self):
        self.released()
        review = tog.sample_review_for(self.SUM, self.TR)
        windows = review["windows"]
        cases = {"swapped": lambda: windows.insert(0, windows.pop(1)), "removed": lambda: windows.pop(7),
                 "repeated": lambda: windows.append(dict(windows[2])),
                 "replaced by one outside the sample": lambda: windows.__setitem__(
                     0, {"window": 1, "range": "00:01:00-00:02:00", "result": og.SAMPLE_NONE_MISSING})}
        for name, edit in cases.items():
            with self.subTest(name):
                review = tog.sample_review_for(self.SUM, self.TR)
                windows = review["windows"]
                edit()
                (self.dir / og.SAMPLE_NAME).write_text(json.dumps(review), encoding="utf-8")  # R6
                self.assertFalse(queue_state.release_publishable(self.dir))
        self.sign()
        self.assertTrue(queue_state.release_publishable(self.dir))

    def test_changed_input_after_signing_blocks_the_release(self):
        self.released()
        self.sign()
        self.assertTrue(queue_state.release_publishable(self.dir))
        (self.dir / "transcript.md").write_text(self.TR + tog.caption_at(7202), encoding="utf-8")
        self.assertFalse(queue_state.release_publishable(self.dir))
        (self.dir / "transcript.md").write_text(self.TR, encoding="utf-8")
        self.assertTrue(queue_state.release_publishable(self.dir))
        (self.dir / "summary.md").write_text(self.SUM + "- Câu bốn.\n", encoding="utf-8")
        self.assertFalse(queue_state.release_publishable(self.dir))

    def test_a_valid_sample_loosens_nothing_else(self):
        # R11: the same valid sample beside each failure of an existing release condition.
        omission = {"topic": "chuyện bên lề", "quote": "mười một", "timestamp": "00:02:00"}
        audit = {"coverage_complete": False, "omissions": [omission], "candidates_seen": 1}
        segs = {k: v["sha256"] for k, v in og.segment_inventory(self.TR).items() if k in ("cap-000120", "cap-000180")}
        to_add = {"id": "m-add", "kind": og.MODEL_KIND, "range": "00:02:00-00:02:06", "disposition": "to-add",
                  "source": "owner", "rationale": "add it", "date": "2026-12-09", "summary_sha256": sha(self.SUM),
                  "evidence": {"segments": {"cap-000120": segs["cap-000120"]}}}
        cases = {"a new, unreviewed contradiction": dict(checker=ContradictingChecker()),
                 "an undecided omission": dict(audit=audit),
                 "a to-add": dict(audit=audit, extra_decisions=[to_add])}
        for name, kw in cases.items():
            with self.subTest(name):
                final = self.build(**kw)
                self.release(final)
                self.sign()
                self.assertFalse(queue_state.release_publishable(self.dir))
                self.assertFalse(queue_state.publishable(self.dir))
                self.assertEqual(og.sample_review_problems(self.dir, self.SUM.encode(), self.TR.encode()), [])
        self.build()  # the same fixture without the failure is released
        self.release(json.loads((self.dir / "review.md").read_text(encoding="utf-8"))["owner_gate"])
        self.sign()
        self.assertTrue(queue_state.release_publishable(self.dir))

    def test_a_release_record_cannot_stand_in_for_the_sample_file(self):
        final = self.build()
        review = tog.sample_review_for(self.SUM, self.TR)
        self.release(final, sample_review=review, sample_reviewed=True, **review)
        self.assertFalse(queue_state.release_publishable(self.dir))
        self.sign()
        self.assertTrue(queue_state.release_publishable(self.dir))

    def test_a_video_of_exactly_two_hours_needs_no_sample(self):
        self.PAD = [*self.PAD[:-1], 7200]
        self.TR = T + "".join(tog.caption_at(s) for s in self.PAD)
        self.released()
        self.assertFalse(og.is_long_video(self.TR.encode()))
        self.assertTrue(queue_state.release_publishable(self.dir))  # R10: no sample-review.json at all
        self.assertTrue(queue_state.publishable(self.dir))


if __name__ == "__main__":
    unittest.main()
