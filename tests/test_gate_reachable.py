"""Story 3.3: reachable strict confirmation, paraphrase coverage, the owner-release path. Synthetic text only."""
import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path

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
    def run_gate(self, spec, summary=S, transcript=T, final=True, **kw):
        claims = fidelity.extract_claims(summary)
        (self.dir / "summary.md").write_text(summary, encoding="utf-8")
        (self.dir / "transcript.md").write_text(transcript, encoding="utf-8")
        return og.evaluate(self.dir, summary.encode(), transcript, claims, rows(claims, spec), kw.pop("concerns", []),
                           kw.pop("audit", tog.AUDIT), tog.verdict, tog.Checker(), kw.pop("baseline", None), "rules-1",
                           ROOT, None, final, transcript.encode())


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

    def test_same_outcomes_with_different_quote_choices_confirm_and_are_reported(self):
        first = {"c001": ("pass", [("00:00:10", "một hai ba")]),
                 "c002": ("pass", [("00:00:20-00:00:30", "bốn năm sáu bảy tám chín")]),
                 "c003": ("pass", [("00:03:00", "mười hai")])}
        second = {"c001": ("pass", [("00:00:10-00:00:40", "một hai ba")]),
                  "c002": ("pass", [("00:00:20", "bốn năm sáu")]),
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
        delta, full = self.pair(self.ALL, self.ALL)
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
        delta, full = self.pair(self.ALL, self.ALL)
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
        args = (self.dir, S.encode(), T, claims, rows(claims, self.ALL), [], tog.AUDIT, tog.verdict, tog.Checker(),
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
            review_summaries.keep_record(self.dir, Path(out) / "gate-run9")
            self.assertEqual((Path(out) / "gate-run9" / "record.md").read_text(encoding="utf-8").count(digest), 2)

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

    def build(self, basis="audio-confirmed", decisions=True):
        """A real provisional + final pair through the gate, stored the way review_video stores it."""
        d = self.dir
        (d / "summary.md").write_text(self.SUM, encoding="utf-8")
        (d / "transcript.md").write_text(self.TR, encoding="utf-8")
        e = tog.entry(anchor="Câu hai chủ sở hữu.", occurrence=None, rationale={"basis": basis, "text": "owner"},
                      transcript_ref="00:00:10-00:00:20",
                      approval={"approved_by": "owner", "approved_at": tog.NOW, "summary_sha256": sha(self.SUM),
                                "transcript_sha256": sha(self.TR)})
        (d / "annotations.json").write_text(json.dumps(
            {"summary_sha256": sha(self.SUM), "transcript_sha256": sha(self.TR), "entries": [e]}), encoding="utf-8")
        segs = {k: v["sha256"] for k, v in og.segment_inventory(self.TR).items()}
        dec = {"id": "d1", "range": "00:02:00-00:03:01", "disposition": "accepted-omitted", "source": "owner",
               "rationale": "off topic", "date": "2026-12-09",
               "evidence": {"segments": {k: segs[k] for k in ("cap-000120", "cap-000180")}}}
        (d / "omissions-decided.json").write_text(json.dumps({"decisions": [dec]}), encoding="utf-8")
        claims = fidelity.extract_claims(self.SUM)
        spec = {"c001": ("pass", [("00:00:10-00:00:40", "một hai ba")]),
                "c003": ("pass", [("00:00:30", "bảy tám chín")])}
        agg = rows(claims, spec)
        agg[1].update(status="fail", evidence=[], issues=[{"finding": "not in transcript"}])

        def run(final, baseline=None):
            return og.evaluate(d, self.SUM.encode(), self.TR, claims, agg, [], tog.AUDIT, tog.verdict, tog.Checker(),
                               baseline, "rules-1", ROOT, None, final, self.TR.encode())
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
        self.assertEqual(final["verdict"], "pass with 1 owner-asserted claims and 2 accepted omissions")
        self.assertFalse(queue_state.publishable(self.dir))  # no release record yet
        self.release(final)
        self.assertTrue(queue_state.release_publishable(self.dir))
        self.assertTrue(queue_state.publishable(self.dir))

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


if __name__ == "__main__":
    unittest.main()
