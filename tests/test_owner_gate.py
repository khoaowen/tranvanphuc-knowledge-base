import copy
import hashlib
import json
import os
import re
import sys
import tempfile
import unicodedata
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import fidelity  # noqa: E402
import owner_gate as og  # noqa: E402
import queue_state  # noqa: E402
import review_summaries  # noqa: E402

NFD = lambda s: unicodedata.normalize("NFD", s)  # noqa: E731
ASSERTED = "Câu B do chủ sở hữu duyệt."
TRANSCRIPT = ("[00:00:10] Câu A có chứng cứ\n[00:01:10] Câu C có chứng cứ\n"
              "[00:02:10] đoạn bị bỏ sót\n[00:02:11] đoạn khác bị bỏ sót\n")
SUMMARY = (f"## [00:00:00] Một\n- Câu A có chứng cứ.\n- {ASSERTED}\n- {ASSERTED}\n"
           "## [00:01:10] Hai\n- Câu C có chứng cứ.\n")


def agg(claims, transcript=TRANSCRIPT):
    rows = []
    for c in claims:
        row = {"id": c["id"], "claim": c["claim"], "section": c["section"], "status": "fail", "evidence": [], "issues": []}
        for text, ts in (("Câu A có chứng cứ", "00:00:10"), ("Câu C có chứng cứ", "00:01:10")):
            if text in c["claim"]:
                row.update(status="pass", evidence=[{"chunk": 1, "timestamp": ts, "quote": text}])
        rows.append(row)
    return rows


class Checker(og.ContradictionChecker):
    def __init__(self, contradicts=False, scope="whole-transcript"):
        """contradicts: bool, or a set of ledger entry ids the transcript contradicts."""
        self.calls, self.contradicts, self.scope = [], contradicts, scope

    def check(self, claim_text, transcript_text, entry):
        self.calls.append((claim_text, transcript_text))
        hit = entry.get("id") in self.contradicts if isinstance(self.contradicts, set) else self.contradicts
        return {"contradicts": hit, "scope": self.scope,
                "evidence": [{"quote": "đoạn bị bỏ sót", "timestamp": "00:02:10", "reason": "nói ngược lại",
                              "contradicts_claim": True}] if hit else [],
                "transcript_sha256": og.sha256_bytes(transcript_text.encode())}


AUDIT = {"coverage_complete": True, "omissions": []}
NOW = "2026-11-27T09:30:00Z"


def verdict(claims, concerns, complete):
    return review_summaries.determine_verdict(claims, concerns, complete)


def sha(text):
    return og.sha256_bytes(text.encode("utf-8"))


def entry(**over):
    base = {"id": "a1", "anchor": NFD(ASSERTED), "occurrence": 2,
            "rationale": {"basis": "audio-confirmed", "text": "owner listened"},
            "approval": {"approved_by": "owner", "approved_at": NOW, "summary_sha256": sha(SUMMARY),
                         "transcript_sha256": sha(TRANSCRIPT)},
            "transcript_ref": "00:00:00-00:00:20"}
    base.update(over)
    return base


def decision(did, rng, disposition="accepted-omitted", segs=None, **over):
    segs = segs or {"cap-000130": og.segment_inventory(TRANSCRIPT)["cap-000130"]["sha256"]}
    return {"id": did, "range": rng, "disposition": disposition, "source": "owner chat", "rationale": "off topic",
            "date": "2026-11-27", "evidence": {"segments": segs}, **over}


def seg_hashes(*ids):
    inv = og.segment_inventory(TRANSCRIPT)
    return {i: inv[i]["sha256"] for i in ids}


FULL_DECISION = decision("d1", "00:02:00-00:04:00", segs=seg_hashes("cap-000130", "cap-000131"))


class Case(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)

    def put(self, summary=SUMMARY, transcript=TRANSCRIPT, entries=None, decisions=None, ledger_over=None):
        (self.dir / "summary.md").write_text(summary, encoding="utf-8")
        (self.dir / "transcript.md").write_text(transcript, encoding="utf-8")
        if entries is not None:
            ledger = {"summary_sha256": sha(summary), "transcript_sha256": sha(transcript), "entries": entries}
            ledger.update(ledger_over or {})
            (self.dir / og.LEDGER_NAME).write_text(json.dumps(ledger), encoding="utf-8")
        if decisions is not None:
            (self.dir / og.DECISIONS_NAME).write_text(json.dumps({"decisions": decisions}), encoding="utf-8")

    def gate(self, checker=None, baseline=None, summary=SUMMARY, transcript=TRANSCRIPT, audit=AUDIT, ordinary=None,
             aggregated=None, final=None):
        """A run with a baseline is a delta (provisional); one without is a final full run unless final=False."""
        claims = fidelity.extract_claims(summary)
        final = baseline is None if final is None else final
        return og.evaluate(self.dir, summary.encode(), transcript, claims, aggregated or agg(claims), [], audit,
                           verdict, checker or Checker(), baseline, "rules-1", ROOT, ordinary, final,
                           transcript.encode())

    def blocked(self, **kw):
        with self.assertRaises(og.OwnerGateError) as ctx:
            self.gate(**kw)
        return ctx.exception.errors


class LedgerAndAssertion(Case):
    def test_valid_annotation_is_owner_asserted_and_qualified(self):
        self.put(entries=[entry(), entry(id="a0", occurrence=1)], decisions=[FULL_DECISION])
        g = self.gate(Checker())
        self.assertEqual(g["verdict"], "pass with 2 owner-asserted claims and 1 accepted omission")
        self.assertEqual(sorted(r["ledger_ref"] for r in g["owner_asserted"]), ["a0", "a1"])
        self.assertEqual({c["id"]: c["status"] for c in g["claims"]}["c003"], "owner_asserted")
        self.put(entries=[entry()], decisions=[FULL_DECISION])
        g = self.gate(Checker())
        self.assertEqual({c["id"]: c["status"] for c in g["claims"]}["c002"], "fail")  # un-annotated twin keeps ordinary check
        self.assertEqual(g["verdict"], "fail")
        self.assertEqual(g["ledger_sha256"], og.sha256_bytes((self.dir / og.LEDGER_NAME).read_bytes()))
        self.assertTrue(g["git_commit"])

    def test_check_receives_whole_transcript(self):
        self.put(entries=[entry()], decisions=[FULL_DECISION])
        checker = Checker()
        g = self.gate(checker)
        self.assertEqual(checker.calls[0][1], TRANSCRIPT)
        self.assertEqual(g["transcript_searched"]["sha256"], sha(TRANSCRIPT))

    def test_limited_scope_cannot_qualify(self):
        self.put(entries=[entry()], decisions=[FULL_DECISION])
        errs = self.blocked(checker=Checker(scope="snippets"))
        self.assertEqual(errs[0]["ref"], "a1")

    def test_contradiction_fails_with_cited_evidence(self):
        self.put(entries=[entry()], decisions=[FULL_DECISION])
        g = self.gate(Checker(contradicts=True))
        self.assertEqual(g["verdict"], "fail")
        claim = {c["id"]: c for c in g["claims"]}["c003"]
        self.assertEqual(claim["status"], "fail")
        self.assertEqual(claim["issues"][0]["quote"], "đoạn bị bỏ sót")

    def test_nfd_anchor_matches_nfc_summary(self):
        self.put(entries=[entry()], decisions=[FULL_DECISION])
        self.assertNotEqual(NFD(ASSERTED), ASSERTED)
        self.assertEqual(len(self.gate()["owner_asserted"]), 1)

    def test_bad_ledgers_block_and_name_the_entry(self):
        cases = {
            "missing approval": entry(approval={"historical_id": "x", "reviewer_confirmation": "yes"}),
            "repeated sentence without location": entry(occurrence=None),
            "unmatched anchor": entry(anchor="Không có câu này."),
            "bad basis": entry(rationale={"basis": "vibes", "text": "t"}),
            "no transcript ref": entry(transcript_ref=""),
            "occurrence out of range": entry(occurrence=3),
        }
        for name, bad in cases.items():
            with self.subTest(name):
                self.put(entries=[bad], decisions=[FULL_DECISION])
                errs = self.blocked()
                self.assertEqual(errs[0]["ref"], "a1", name)

    def test_changed_hash_blocks_ledger(self):
        self.put(entries=[entry()], decisions=[FULL_DECISION], ledger_over={"summary_sha256": "0" * 64})
        self.assertEqual(self.blocked()[0]["ref"], "ledger")
        self.put(entries=[entry()], decisions=[FULL_DECISION], ledger_over={"transcript_sha256": "0" * 64})
        self.assertEqual(self.blocked()[0]["ref"], "ledger")

    def test_entries_are_never_dropped_or_rebound(self):
        good, bad = entry(), entry(id="a2", anchor="không có")
        self.put(entries=[good, bad], decisions=[FULL_DECISION])
        self.assertEqual([e["ref"] for e in self.blocked()], ["a2"])

    def test_queue_rejects_qualified_verdict(self):
        self.put(entries=[entry()], decisions=[FULL_DECISION])
        g = self.gate()
        (self.dir / "metadata.json").write_text(json.dumps({"video_id": "v"}))
        claims = fidelity.extract_claims(SUMMARY)
        review = {"video_id": "v", "summary_sha256": sha(SUMMARY), "verdict": g["verdict"], "claims": g["claims"],
                  "concerns": [], "coverage_complete": True, "omissions": []}
        (self.dir / "review.md").write_text(json.dumps(review), encoding="utf-8")
        self.assertIsNone(queue_state.completed_review(self.dir))
        self.assertIsNone(queue_state.current_review(self.dir))
        self.assertFalse(queue_state.publishable(self.dir))
        self.assertEqual(len(claims), len(g["claims"]))


class Coverage(Case):
    def test_gaps_reproducible_and_independent_of_chunks(self):
        self.put(entries=[entry()])
        first, second = self.gate()["gaps"]["computed"], self.gate()["gaps"]["computed"]
        self.assertEqual(first, second)
        self.assertEqual(first, ["00:02:10-00:02:12"])
        inv = og.segment_inventory(TRANSCRIPT)
        self.assertEqual(inv, og.segment_inventory(TRANSCRIPT))
        self.assertEqual(list(inv), ["cap-000010", "cap-000070", "cap-000130", "cap-000131"])  # one per caption

    def test_section_timestamp_alone_and_annotation_do_not_cover(self):
        self.put(entries=[entry()])
        claims = fidelity.extract_claims(SUMMARY)
        bare = [{**a, "status": "pass", "evidence": []} for a in agg(claims)]
        g = og.evaluate(self.dir, SUMMARY.encode(), TRANSCRIPT, claims, bare, [], AUDIT, verdict, Checker(), None, "r", ROOT, final=True)
        self.assertEqual(g["gaps"]["computed"], ["00:00:10-00:00:11", "00:01:10-00:01:11", "00:02:10-00:02:12"])
        self.assertTrue(all(row["segments"] == [] for row in g["mapping"]))

    def test_unmatched_gap_blocks(self):
        self.put(entries=[entry()])
        g = self.gate()
        self.assertEqual(g["verdict"], "fail")
        self.assertFalse(g["coverage_complete"])
        self.assertEqual(g["gaps"]["unmatched"], ["00:02:10-00:02:12"])

    def test_decision_matches_by_time_not_claim(self):
        self.put(entries=[entry()], decisions=[FULL_DECISION])
        g = self.gate()
        self.assertTrue(g["coverage_complete"])
        self.assertEqual(g["gaps"]["decided"][0]["decision"], "d1")
        self.assertEqual(g["gaps"]["pending"], [])

    def test_partial_overlap_accounts_only_the_overlap(self):
        part = decision("d1", "00:02:10-00:02:11", segs=seg_hashes("cap-000130"))
        self.put(entries=[entry()], decisions=[part])
        g = self.gate()
        self.assertEqual(g["gaps"]["decided"][0]["range"], ["00:02:10-00:02:11"])
        self.assertEqual(g["gaps"]["pending"], ["00:02:11-00:02:12"])
        self.assertEqual(g["gaps"]["unmatched"], ["00:02:11-00:02:12"])
        self.assertFalse(g["coverage_complete"])

    def test_edge_touching_ranges_do_not_overlap(self):
        self.assertEqual(og.intersect([(120, 180)], [(180, 240)]), [])
        self.assertEqual(og.intersect([(120, 180)], [(60, 120)]), [])
        self.assertEqual(og.intersect([(120, 181)], [(180, 240)]), [(180, 181)])
        a = decision("d1", "00:02:10-00:02:11", segs=seg_hashes("cap-000130"))
        b = decision("d2", "00:02:11-00:02:12", segs=seg_hashes("cap-000131"))
        self.put(entries=[entry()], decisions=[b, a])
        g = self.gate()
        self.assertTrue(g["coverage_complete"])
        self.assertEqual(g["gaps"]["conflicts"], [])

    def test_conflicting_dispositions_are_surfaced(self):
        a = decision("d1", "00:02:00-00:04:00", segs=seg_hashes("cap-000130", "cap-000131"))
        b = decision("d2", "00:02:11-00:02:12", "to-add", segs=seg_hashes("cap-000131"))
        self.put(entries=[entry()], decisions=[a, b])
        g = self.gate()
        self.assertEqual(g["gaps"]["conflicts"][0]["range"], ["00:02:11-00:02:12"])
        self.assertEqual(g["gaps"]["pending"], ["00:02:11-00:02:12"])
        self.assertTrue(g["gaps"]["to_add"])

    def test_covered_and_to_add_block(self):
        for disposition in ("covered", "to-add"):
            self.put(entries=[entry()], decisions=[decision("d1", "00:02:00-00:04:00", disposition,
                                                            segs=seg_hashes("cap-000130", "cap-000131"))])
            g = self.gate()
            self.assertFalse(g["coverage_complete"], disposition)

    def test_changed_evidence_is_surfaced_not_applied(self):
        stale = decision("d1", "00:02:00-00:04:00", segs={"cap-000130": "0" * 64, "cap-000131": "1" * 64})
        self.put(entries=[entry()], decisions=[stale])
        g = self.gate()
        self.assertEqual(g["gaps"]["changed_evidence"][0]["decision"], "d1")
        self.assertFalse(g["coverage_complete"])

    def test_decision_requires_provenance(self):
        bad = decision("d1", "00:02:00-00:04:00")
        del bad["rationale"]
        self.put(entries=[entry()], decisions=[bad])
        self.assertEqual(self.blocked()[0]["ref"], "d1")

    def test_omissions_only_is_qualified(self):
        self.put(decisions=[FULL_DECISION])
        self.assertEqual(self.gate()["verdict"], "fail")  # ordinary c002/c003 fail without annotation
        claims = fidelity.extract_claims(SUMMARY)
        passing = [{**a, "status": "pass"} for a in agg(claims)]
        g = og.evaluate(self.dir, SUMMARY.encode(), TRANSCRIPT, claims, passing, [], AUDIT, verdict, Checker(), None, "r", ROOT, final=True)
        self.assertEqual(g["verdict"], "pass with 1 accepted omission")


class Deltas(Case):
    def base(self):
        self.put(entries=[entry()], decisions=[FULL_DECISION])
        return self.gate()

    def test_moved_changed_and_removed_claims(self):
        baseline = self.base()["record"]
        summary = ("## [00:00:00] Một\n- Câu A có chứng cứ.\n- Câu mới thêm vào.\n- Câu C có chứng cứ.\n"
                   "## [00:01:10] Hai\n- Câu D khác.\n")
        (self.dir / og.LEDGER_NAME).unlink()  # the annotated claim is gone from the new snapshot
        self.put(summary=summary, decisions=[FULL_DECISION])
        g = self.gate(baseline=baseline, summary=summary)
        d = g["delta"]
        self.assertTrue(g["provisional"] and d["provisional"])
        self.assertEqual(len(d["changed"]), 2)
        self.assertEqual(len(d["moved"]), 1)
        self.assertEqual(len(d["removed"]), 2)
        self.assertEqual(d["reused_claims"], 1)
        self.assertIn("cap-000070", d["touched_segments"])  # old location of the moved claim C
        self.assertEqual(d["moved"][0]["from"][0][0], "[00:01:10] Hai")
        self.assertEqual(d["moved"][0]["to"][0], "[00:00:00] Một")
        self.assertTrue(g["verdict"].startswith("provisional "))

    def test_contradiction_reused_only_when_inputs_unchanged(self):
        first = self.base()
        checker = Checker()
        g = self.gate(checker, baseline=first["record"])
        self.assertEqual(checker.calls, [])
        self.assertEqual(g["delta"]["contradiction_checks"]["reused"], ["a1"])
        approved = entry(approval={"approved_by": "owner", "approved_at": "2026-11-28T09:30:00Z",
                                   "summary_sha256": sha(SUMMARY), "transcript_sha256": sha(TRANSCRIPT)})
        self.put(entries=[approved], decisions=[FULL_DECISION])
        checker = Checker()
        g = self.gate(checker, baseline=first["record"])
        self.assertEqual(len(checker.calls), 1)  # changed approval is never silently renewed
        self.assertEqual(g["delta"]["contradiction_checks"]["checked"], ["a1"])

    def test_ledger_bindings_are_revalidated_on_delta(self):
        first = self.base()
        self.put(entries=[entry()], decisions=[FULL_DECISION], ledger_over={"summary_sha256": "0" * 64})
        self.assertEqual(self.blocked(baseline=first["record"])[0]["ref"], "ledger")

    def test_stale_transcript_blocks_reuse(self):
        first = self.base()
        other = TRANSCRIPT + "[00:04:10] thêm\n"
        self.put(transcript=other, entries=[ent(SUMMARY, other)],
                 decisions=[decision("d1", "00:02:00-00:04:00", segs=seg_hashes("cap-000130", "cap-000131"))])
        checker = Checker()
        g = self.gate(checker, baseline=first["record"], transcript=other)
        self.assertEqual(g["delta"]["reuse_blocked"], "stale transcript hash")
        self.assertEqual(g["delta"]["reused_claims"], 0)
        self.assertEqual(g["delta"]["mapping"]["reused"], [])
        self.assertEqual(len(checker.calls), 1)  # the contradiction check ran again on the changed transcript
        self.assertEqual(g["delta"]["contradiction_checks"]["reused"], [])

    def test_full_confirmation_binds_inputs_and_reports_disagreement(self):
        self.put(entries=[entry(), entry(id="a0", occurrence=1)], decisions=[FULL_DECISION])  # no claim left unmatched
        first = self.gate()
        delta = self.gate(baseline=first["record"])
        full = self.gate()
        ok = og.confirm_full(delta, full)
        self.assertTrue(delta["verdict"].startswith("provisional "))
        self.assertEqual(ok["unresolved"], [])  # the "provisional " label is not a disagreement
        self.assertTrue(ok["confirmed"])
        diverged = copy.deepcopy(delta)
        diverged["verdict"] = "provisional flag"
        self.assertEqual([u["field"] for u in og.confirm_full(diverged, full)["unresolved"]], ["verdict"])
        same = og.confirm_full(copy.deepcopy(full), full)
        self.assertTrue(same["confirmed"])
        self.assertEqual(same["binding"]["summary_sha256"], sha(SUMMARY))
        self.assertEqual(same["binding"]["ledger_sha256"], full["ledger_sha256"])
        tampered = copy.deepcopy(full)
        tampered["gaps"]["pending"] = ["00:00:00-00:00:01"]
        self.assertFalse(og.confirm_full(tampered, full)["confirmed"])
        with self.assertRaises(ValueError):
            og.confirm_full(full, delta)


class Amendment(Case):
    """Criterion 2 amendment: only a confirmed final run, inside the amendment's scope, with the evidence it names."""

    def qualified(self):
        """A confirmed final run: a provisional delta, then one full run that agrees with it."""
        self.put(entries=[entry(), entry(id="a0", occurrence=1)], decisions=[FULL_DECISION])
        first = self.gate(final=False)
        delta = self.gate(baseline=first["record"])
        return og.finalize(self.gate(), delta)

    def record(self, **over):
        path = self.dir / og.AMENDMENT_NAME
        record = {"recorded_by": "owner", "recorded_at": "2026-12-01",
                  "scope": {"description": "run 8 only", "summary_sha256": sha(SUMMARY)},
                  "counts": {"verdicts": ["pass with N owner-asserted claims and N accepted omissions"],
                             "coverage_evidence": ["omissions-decided.json"]}}
        path.write_text(json.dumps({**record, **over}))
        return path

    def test_absent_amendment_refuses(self):
        ok, why = og.counts_under_criterion_2({"verdict": "pass with 2 owner-asserted claims"}, self.dir / og.AMENDMENT_NAME)
        self.assertFalse(ok)
        self.assertIn("criterion 2 is unchanged", why)

    def test_incomplete_amendment_refuses_and_complete_counts(self):
        result = self.qualified()
        self.assertEqual(result["verdict"], "pass with 2 owner-asserted claims and 1 accepted omission")
        for name, bad in {"no scope": {"scope": ""}, "scope without summary hash": {"scope": {"description": "x"}},
                          "bad date": {"recorded_at": "2026-02-30"}, "not owner": {"recorded_by": "reviewer"}}.items():
            with self.subTest(name):
                self.assertFalse(og.counts_under_criterion_2(result, self.record(**bad))[0])
        path = self.record()
        self.assertTrue(og.counts_under_criterion_2(result, path)[0])
        self.assertTrue(og.counts_under_criterion_2({**result, "verdict": "pass with 1 owner-asserted claims and 2 accepted omissions"}, path)[0])
        self.assertFalse(og.counts_under_criterion_2({**result, "verdict": "pass"}, path)[0])

    def test_only_a_confirmed_final_run_counts(self):
        result, path = self.qualified(), None
        path = self.record()
        self.assertTrue(og.counts_under_criterion_2(result, path)[0])
        for name, bad in {"provisional": {"provisional": True}, "not final": {"final": False},
                          "no confirmation": {"confirmation": None},
                          "unconfirmed": {"confirmation": {**result["confirmation"], "confirmed": False}}}.items():
            with self.subTest(name):
                ok, why = og.counts_under_criterion_2({**result, **bad}, path)
                self.assertFalse(ok)
        self.assertIn("confirmed final run", og.counts_under_criterion_2({**result, "confirmation": None}, path)[1])

    def test_scope_is_checked_against_the_result(self):
        result = self.qualified()
        other = self.record(scope={"description": "another summary", "summary_sha256": "0" * 64})
        ok, why = og.counts_under_criterion_2(result, other)
        self.assertFalse(ok)
        self.assertIn("scope", why)
        wrong_transcript = self.record(scope={"description": "x", "summary_sha256": sha(SUMMARY), "transcript_sha256": "1" * 64})
        self.assertFalse(og.counts_under_criterion_2(result, wrong_transcript)[0])
        right = self.record(scope={"description": "x", "summary_sha256": sha(SUMMARY), "transcript_sha256": sha(TRANSCRIPT)})
        self.assertTrue(og.counts_under_criterion_2(result, right)[0])

    def test_coverage_evidence_must_be_in_the_result(self):
        result = self.qualified()
        path = self.record()
        self.assertTrue(og.counts_under_criterion_2(result, path)[0])
        ok, why = og.counts_under_criterion_2({**result, "decisions_sha256": None}, path)
        self.assertFalse(ok)
        self.assertIn("omissions-decided.json", why)
        bare = {**result, "gaps": {**result["gaps"], "decided": []}}  # a decisions-file hash with no decision applied
        self.assertFalse(og.counts_under_criterion_2(bare, path)[0])
        self.assertFalse(og.counts_under_criterion_2({**result, "coverage_complete": False}, path)[0])
        self.assertFalse(og.counts_under_criterion_2(result, self.record(counts={
            "verdicts": ["pass with N owner-asserted claims and N accepted omissions"], "coverage_evidence": ["a hunch"]}))[0])
        both = self.record(counts={"verdicts": ["pass with N owner-asserted claims and N accepted omissions"],
                                   "coverage_evidence": ["model-coverage-audit", "segment-mapping"]})
        self.assertFalse(og.counts_under_criterion_2(result, both)[0])  # the audit saw no candidates: it checked nothing
        result = {**result, "model_coverage": {**result["model_coverage"], "candidates_seen": 2}}
        self.assertTrue(og.counts_under_criterion_2(result, both)[0])
        self.assertFalse(og.counts_under_criterion_2({**result, "model_coverage_complete": False}, both)[0])


class Integration(Case):
    def test_review_video_uses_gate_and_records_ledger_hash_and_commit(self):
        import json as j
        summary = ("## [00:00:01] P\n- Có thể hỗ trợ sức khỏe.\n- Không phải lúc nào cũng đúng.\n")
        transcript = "[00:00:01] Có thể hỗ trợ sức khỏe.\n[00:00:02] Điều khác hẳn.\n"
        self.put(summary, transcript, decisions=[decision("d1", "00:00:02-00:00:03", segs={
            "cap-000002": og.segment_inventory(transcript)["cap-000002"]["sha256"]})], entries=[{
            **entry(anchor="Không phải lúc nào cũng đúng.", occurrence=None, transcript_ref="00:00:01-00:00:03",
                    approval={"approved_by": "owner", "approved_at": NOW, "summary_sha256": sha(summary),
                                "transcript_sha256": sha(transcript)})}])
        (self.dir / "metadata.json").write_text(j.dumps({"video_id": "v"}))

        def client(prompt):
            if "<candidates>" in prompt:  # the model coverage audit always runs with a ledger
                return j.dumps({"coverage_complete": True, "omissions": []})
            body = {"claims": [{"id": "c001", "quote": "Có thể hỗ trợ sức khỏe.", "status": "in_slice", "supported": True,
                                "attributed": True, "qualifications_preserved": True, "contradicts": False, "finding": ""},
                               {"id": "c002", "status": "in_slice", "supported": False, "attributed": True,
                                "qualifications_preserved": True, "contradicts": False, "finding": "no support",
                                "quote": "Điều khác hẳn."}],
                    "concerns": [], "omitted_topics": []}
            return j.dumps(body, ensure_ascii=False)

        result = review_summaries.review_video(self.dir, client, sleep=lambda s: None,
                                               contradiction_checker=Checker())
        self.assertEqual(result["verdict"], "provisional pass with 1 owner-asserted claims and 1 accepted omission")
        gate = result["owner_gate"]
        self.assertEqual(gate["ledger_sha256"], og.sha256_bytes((self.dir / og.LEDGER_NAME).read_bytes()))
        self.assertTrue(gate["git_commit"])
        self.assertFalse(queue_state.publishable(self.dir))


# ---------------------------------------------------------------- review 2026-11-28 fixes

def ent(summary, transcript=TRANSCRIPT, **over):
    """A ledger entry whose approval is bound to `summary` and `transcript`."""
    return entry(approval={"approved_by": "owner", "approved_at": NOW, "summary_sha256": sha(summary),
                           "transcript_sha256": sha(transcript)}, **over)


def seg_of(transcript, *ids):
    inv = og.segment_inventory(transcript)
    return {i: inv[i]["sha256"] for i in ids}


def review_of(quote, ts, text=ASSERTED, when="2026-11-28T10:00:00Z", summary=SUMMARY, transcript=TRANSCRIPT):
    """A contradiction review naming the one caption at `ts` whose whole text is `quote`."""
    return {"term": quote, "captions": [{"timestamp": ts, "text": quote}],
            "approval": {"approved_by": "owner", "approved_at": when, "summary_sha256": sha(summary),
                         "transcript_sha256": sha(transcript)}}


# One annotated claim over a small transcript whose only segment the evidence of c001 covers.
SMALL_S = f"## [00:00:00] Một\n- Câu A có chứng cứ.\n- {ASSERTED}\n"
SMALL_T = "[00:00:10] Câu A có chứng cứ\n"


class AnchorBinding(Case):
    """F1, F2, F3, F21 (anchor spanning claims, time-less approval, removed annotated claim)."""

    QUOTED = f"## [00:00:00] Một\n> {ASSERTED}\n- Câu A có chứng cứ.\n- {ASSERTED}\n- {ASSERTED}\n"

    def test_skipped_regions_never_count_toward_occurrence(self):
        s = f"## [00:00:00] Một\n> {ASSERTED}\n- Câu A có chứng cứ.\n- {ASSERTED}\n"
        self.put(summary=s, entries=[ent(s, occurrence=None)])
        g = self.gate(summary=s)  # one kept occurrence: not ambiguous, binds the claim, not the quote
        self.assertEqual([r["claim_id"] for r in g["owner_asserted"]], ["c002"])
        self.put(summary=s, entries=[ent(s, occurrence=1)])
        self.assertEqual([r["claim_id"] for r in self.gate(summary=s)["owner_asserted"]], ["c002"])
        self.put(summary=s, entries=[ent(s, occurrence=2)])
        self.assertEqual(self.blocked(summary=s)[0]["ref"], "a1")

    def test_anchor_never_rebinds_when_skipped_text_repeats_it(self):
        s = self.QUOTED
        self.put(summary=s, entries=[ent(s, occurrence=2)])
        g = self.gate(summary=s)
        self.assertEqual([r["claim_id"] for r in g["owner_asserted"]], ["c003"])  # the 2nd kept copy, not c002

    def test_anchor_only_in_skipped_text_blocks(self):
        for name, s in {"quote": f"## [00:00:00] Một\n- Câu A có chứng cứ.\n> {ASSERTED}\n",
                        "Q line": f"## [00:00:00] Một\n**Q: {ASSERTED}**\n- Câu A có chứng cứ.\n",
                        "table": f"## [00:00:00] Một\n- Câu A có chứng cứ.\n| {ASSERTED} | x |\n",
                        "heading": f"## [00:00:00] {ASSERTED}\n- Câu A có chứng cứ.\n"}.items():
            with self.subTest(name):
                self.put(summary=s, entries=[ent(s, occurrence=None)])
                self.assertEqual(self.blocked(summary=s)[0]["ref"], "a1")

    def test_anchor_spanning_two_claims_blocks(self):
        s = "## [00:00:00] Một\n- Câu A có chứng cứ. Câu B do chủ sở hữu duyệt.\n"
        self.assertEqual(len(fidelity.extract_claims(s)), 2)
        self.put(summary=s, entries=[ent(s, anchor="Câu A có chứng cứ. Câu B do chủ sở hữu duyệt.", occurrence=None)])
        self.assertEqual(self.blocked(summary=s)[0]["ref"], "a1")

    def test_fragment_anchor_is_allowed_but_flagged_partial(self):
        fragment = "do chủ sở hữu"
        self.put(entries=[entry(anchor=fragment, occurrence=2), entry(id="a0", occurrence=1)], decisions=[FULL_DECISION])
        checker = Checker()
        g = self.gate(checker)
        row = next(r for r in g["owner_asserted"] if r["ledger_ref"] == "a1")
        self.assertTrue(row["partial"])
        self.assertEqual((row["anchor"], row["claim"]), (fragment, ASSERTED))
        self.assertFalse(next(r for r in g["owner_asserted"] if r["ledger_ref"] == "a0")["partial"])
        shown = {c["id"]: c for c in g["claims"]}["c003"]
        self.assertEqual((shown["anchor"], shown["partial"], shown["rationale"]), (fragment, True, "owner listened"))
        self.assertIn(ASSERTED, [c[0] for c in checker.calls])  # the contradiction check sees the full claim
        self.assertIn({"kind": "partial-annotation", "ledger_ref": "a1", "anchor": fragment, "claim": ASSERTED},
                      g["caveats"])

    def test_approval_must_be_bound_to_this_summary(self):
        for name, approval in {"unbound": {"approved_by": "owner", "approved_at": NOW},
                               "other summary": {"approved_by": "owner", "approved_at": NOW,
                                                 "summary_sha256": "0" * 64}}.items():
            with self.subTest(name):
                self.put(entries=[entry(approval=approval)], decisions=[FULL_DECISION])
                err = self.blocked()[0]
                self.assertEqual(err["ref"], "a1")
                self.assertIn("not bound to this summary", err["error"])

    def test_time_less_approval_blocks(self):
        approval = {"approved_by": "owner", "approved_at": "2026-11-27", "summary_sha256": sha(SUMMARY),
                    "transcript_sha256": sha(TRANSCRIPT)}
        self.put(entries=[entry(approval=approval)], decisions=[FULL_DECISION])
        self.assertIn("timestamped", self.blocked()[0]["error"])

    def test_removed_annotated_claim_blocks_and_is_listed_in_delta(self):
        first = self.put(entries=[entry()], decisions=[FULL_DECISION]) or self.gate()
        s = "## [00:00:00] Một\n- Câu A có chứng cứ.\n## [00:01:10] Hai\n- Câu C có chứng cứ.\n"
        self.put(summary=s, entries=[ent(s, occurrence=None)], decisions=[FULL_DECISION])
        self.assertEqual(self.blocked(summary=s)[0]["ref"], "a1")  # the annotation is never dropped or rebound
        (self.dir / og.LEDGER_NAME).unlink()
        g = self.gate(baseline=first["record"], summary=s)
        gone = og.claim_hash({"claim": ASSERTED})
        self.assertEqual([r["hash"] for r in g["delta"]["removed"]], [gone, gone])


class ContradictionReview(Case):
    """F4: a contradiction blocks, citing quote and timestamp, until the ledger records the reviewed one."""

    BOTH = [entry(id="a0", occurrence=1), entry()]

    def test_check_contradiction_blocks_without_a_recorded_review(self):
        self.put(entries=self.BOTH, decisions=[FULL_DECISION])
        g = self.gate(Checker(contradicts=True))
        self.assertEqual(g["verdict"], "fail")
        hit = g["contradictions"][0]
        self.assertEqual((hit["evidence"][0]["quote"], hit["evidence"][0]["timestamp"], hit["evidence"][0]["source"]),
                         ("đoạn bị bỏ sót", "00:02:10", "contradiction-check"))
        self.assertEqual(g["overrides"], [])

    def test_reviewed_contradiction_becomes_owner_asserted_and_is_listed(self):
        reviewed = entry(contradiction_review=review_of("đoạn bị bỏ sót", "00:02:10"))
        self.put(entries=[entry(id="a0", occurrence=1), reviewed], decisions=[FULL_DECISION])
        g = self.gate(Checker(contradicts={"a1"}))
        self.assertEqual(g["verdict"], "pass with 2 owner-asserted claims and 1 accepted omission")
        self.assertEqual({c["id"]: c["status"] for c in g["claims"]}["c003"], "owner_asserted")
        [over] = g["overrides"]
        self.assertEqual((over["ledger_ref"], over["claim_id"], over["claim"]), ("a1", "c003", ASSERTED))
        self.assertEqual(over["evidence"][0]["quote"], "đoạn bị bỏ sót")
        self.assertEqual(over["review_approved_at"], "2026-11-28T10:00:00Z")
        self.assertIn("overridden_contradictions", {c["id"]: c for c in g["claims"]}["c003"])
        self.assertTrue(any(c["kind"] == "overridden-contradiction" for c in g["caveats"]))

    def test_a_different_contradiction_needs_a_new_review(self):
        for name, review in {"other quote": review_of("đoạn khác bị bỏ sót", "00:02:11"),
                             "other timestamp": review_of("đoạn bị bỏ sót", "00:02:11")}.items():
            with self.subTest(name):
                if name == "other timestamp":  # the quote exists at 00:02:10 only; a wrong timestamp is invalid
                    self.put(entries=[entry(contradiction_review=review)], decisions=[FULL_DECISION])
                    self.assertEqual(self.blocked(checker=Checker(contradicts=True))[0]["ref"], "a1")
                    continue
                self.put(entries=[entry(id="a0", occurrence=1), entry(contradiction_review=review)],
                         decisions=[FULL_DECISION])
                g = self.gate(Checker(contradicts={"a1"}))
                self.assertEqual({c["id"]: c["status"] for c in g["claims"]}["c003"], "fail")
                self.assertIn("new or different", g["contradictions"][0]["note"])
                self.assertEqual(g["overrides"], [])

    def test_ordinary_review_contradiction_blocks_and_can_be_reviewed(self):
        found = {"c003": [{"contradicts": True, "quote": "đoạn khác bị bỏ sót", "timestamp": "00:02:11",
                           "finding": "đối lập"}]}
        self.put(entries=self.BOTH, decisions=[FULL_DECISION])
        g = self.gate(Checker(contradicts=False), ordinary=found)
        claim = {c["id"]: c for c in g["claims"]}["c003"]
        self.assertEqual(claim["status"], "fail")
        issue = claim["issues"][0]
        self.assertEqual((issue["quote"], issue["timestamp"], issue["source"]),
                         ("đoạn khác bị bỏ sót", "00:02:11", "ordinary-review"))
        reviewed = entry(contradiction_review=review_of("đoạn khác bị bỏ sót", "00:02:11"))
        self.put(entries=[entry(id="a0", occurrence=1), reviewed], decisions=[FULL_DECISION])
        g = self.gate(Checker(contradicts=False), ordinary=found)
        self.assertEqual({c["id"]: c["status"] for c in g["claims"]}["c003"], "owner_asserted")
        self.assertEqual(g["overrides"][0]["evidence"][0]["source"], "ordinary-review")

    def test_unverifiable_ordinary_contradiction_cannot_be_overridden(self):
        found = {"c003": [{"contradicts": True, "quote": "không có trong băng", "timestamp": None, "finding": "?"}]}
        self.put(entries=self.BOTH, decisions=[FULL_DECISION])
        g = self.gate(Checker(), ordinary=found)
        self.assertEqual({c["id"]: c["status"] for c in g["claims"]}["c003"], "fail")

    def test_review_needs_dated_owner_approval_bound_to_both_hashes(self):
        good = review_of("đoạn bị bỏ sót", "00:02:10")
        cases = {"time-less": {**good, "approval": {**good["approval"], "approved_at": "2026-11-28"}},
                 "not owner": {**good, "approval": {**good["approval"], "approved_by": "reviewer"}},
                 "no transcript hash": {**good, "approval": {k: v for k, v in good["approval"].items()
                                                             if k != "transcript_sha256"}},
                 "no evidence": {"approval": good["approval"]},
                 "not verbatim": review_of("câu bịa", "00:02:10")}
        for name, review in cases.items():
            with self.subTest(name):
                self.put(entries=[entry(contradiction_review=review)], decisions=[FULL_DECISION])
                self.assertEqual(self.blocked(checker=Checker(contradicts=True))[0]["ref"], "a1")


class NfdTranscript(Case):
    """F6: an NFD-encoded transcript matches NFC quotes; hashes still bind the raw bytes."""

    def test_nfd_transcript_gives_the_same_gate(self):
        tn = NFD(TRANSCRIPT)
        self.assertNotEqual(tn, TRANSCRIPT)
        review = review_of("đoạn bị bỏ sót", "00:02:10", transcript=tn)
        review["captions"][0]["text"] = NFD("đoạn bị bỏ sót")  # the ledger may record either form
        self.put(transcript=tn, entries=[ent(SUMMARY, tn, id="a0", occurrence=1),
                                         ent(SUMMARY, tn, contradiction_review=review)],
                 decisions=[decision("d1", "00:02:00-00:04:00", segs=seg_of(tn, "cap-000130", "cap-000131"))])
        checker = Checker(contradicts={"a1"})
        g = self.gate(checker, transcript=tn)
        self.assertEqual(checker.calls[0][1], tn)  # the whole transcript, as stored
        self.assertEqual(g["binding"]["transcript_sha256"], sha(tn))
        rows = {r["claim_id"]: r for r in g["mapping"]}
        self.assertEqual(rows["c001"]["segments"], ["cap-000010"])  # NFC evidence quote found in the NFD transcript
        self.assertEqual(g["gaps"]["computed"], ["00:02:10-00:02:12"])
        self.assertEqual(g["verdict"], "pass with 2 owner-asserted claims and 1 accepted omission")
        self.assertEqual(og.segment_inventory(tn), og.segment_inventory(TRANSCRIPT))
        self.assertEqual(g["gaps"]["decided"][0]["content"][0], "[00:02:10] đoạn bị bỏ sót")


class CoverageRules(Case):
    """F7–F11, F13, F14."""

    def small(self, decisions=None, audit=AUDIT, entries=True):
        self.put(SMALL_S, SMALL_T, entries=[ent(SMALL_S, SMALL_T, occurrence=None)] if entries else None, decisions=decisions)
        claims = fidelity.extract_claims(SMALL_S)
        rows = [{**c, "status": "pass" if c["id"] == "c001" else "fail", "issues": [],
                 "evidence": [{"chunk": 1, "timestamp": "00:00:10", "quote": "Câu A có chứng cứ"}] if c["id"] == "c001" else []}
                for c in agg(claims)]
        return og.evaluate(self.dir, SMALL_S.encode(), SMALL_T, claims, rows, [], audit, verdict, Checker(), None, "r", ROOT, final=True)

    def test_model_coverage_audit_always_applies_even_without_decisions(self):
        self.assertEqual(self.small()["verdict"], "pass with 1 owner-asserted claims")
        bad = {"coverage_complete": False, "omissions": [{"topic": "x", "quote": "Câu A có chứng cứ", "timestamp": "00:00:10"}]}
        g = self.small(audit=bad)
        self.assertEqual(g["verdict"], "fail")
        self.assertFalse(g["coverage_complete"])
        self.assertTrue(g["segment_coverage_complete"])
        self.assertFalse(g["model_coverage_complete"])
        self.assertEqual(g["model_coverage"]["omissions"][0]["topic"], "x")
        self.assertEqual([c["kind"] for c in g["caveats"]], ["model-coverage-omission"])

    def test_model_audit_and_segment_coverage_must_both_pass(self):
        self.put(entries=[entry(), entry(id="a0", occurrence=1)], decisions=[FULL_DECISION])
        bad = {"coverage_complete": False, "omissions": []}
        g = self.gate(audit=bad)
        self.assertEqual((g["verdict"], g["segment_coverage_complete"]), ("fail", True))
        (self.dir / og.DECISIONS_NAME).unlink()
        self.put(entries=[entry(), entry(id="a0", occurrence=1)])  # segments uncovered, model audit fine
        g = self.gate()
        self.assertEqual((g["verdict"], g["model_coverage_complete"], g["segment_coverage_complete"]), ("fail", True, False))

    def test_empty_decisions_file_changes_nothing(self):
        self.put(SMALL_S, SMALL_T, entries=[ent(SMALL_S, SMALL_T, occurrence=None)])
        without = self.small(decisions=None)
        with_empty = self.small(decisions=[])
        for key in ("verdict", "coverage_complete", "decisions_sha256", "gaps", "binding", "caveats"):
            self.assertEqual(without[key], with_empty[key], key)
        bad = {"coverage_complete": False, "omissions": []}
        self.assertEqual(self.small(decisions=[], audit=bad)["verdict"], "fail")  # still no relaxation
        (self.dir / og.LEDGER_NAME).unlink()
        self.put(SMALL_S, SMALL_T, decisions=[])  # empty file and no ledger: the gate is not engaged at all
        self.assertFalse(og.engaged(self.dir))
        claims = fidelity.extract_claims(SMALL_S)
        self.assertIsNone(og.apply(self.dir, SMALL_S.encode(), SMALL_T, claims, agg(claims), [], AUDIT, verdict))
        (self.dir / og.DECISIONS_NAME).write_text("{", encoding="utf-8")  # malformed must block, not vanish
        self.assertTrue(og.engaged(self.dir))
        with self.assertRaises(og.OwnerGateError):
            og.apply(self.dir, SMALL_S.encode(), SMALL_T, claims, agg(claims), [], AUDIT, verdict)

    def test_all_claims_owner_asserted_reads_pass_with_both_counts(self):
        s = f"## [00:00:00] Một\n- {ASSERTED}\n"
        t = "[00:00:10] Câu A có chứng cứ\n"
        self.put(s, t, entries=[ent(s, t, occurrence=None)],
                 decisions=[decision("d1", "00:00:00-00:01:00", segs=seg_of(t, "cap-000010"))])
        claims = fidelity.extract_claims(s)
        g = og.evaluate(self.dir, s.encode(), t, claims, agg(claims), [], AUDIT, verdict, Checker(), None, "r", ROOT, final=True)
        self.assertEqual(g["verdict"], "pass with 1 owner-asserted claims and 1 accepted omission")
        self.assertEqual(og.evaluate(self.dir, s.encode(), t, claims, agg(claims), [], {"coverage_complete": False, "omissions": []},
                                     verdict, Checker(), None, "r", ROOT, final=True)["verdict"], "fail")
        material = [{"severity": "material", "finding": "x", "quote": "", "timestamp": None}]
        self.assertEqual(og.evaluate(self.dir, s.encode(), t, claims, agg(claims), material, AUDIT, verdict,
                                     Checker(), None, "r", ROOT, final=True)["verdict"], "fail")

    def test_verdict_names_claims_and_distinct_omitted_ranges(self):
        a = decision("d1", "00:02:10-00:02:11", segs=seg_hashes("cap-000130"))
        b = decision("d2", "00:02:11-00:02:12", segs=seg_hashes("cap-000131"))
        self.put(entries=[entry(), entry(id="a0", occurrence=1)], decisions=[a, b])
        g = self.gate()
        self.assertEqual(len(g["gaps"]["decided"]), 2)  # two decision-gap pairs ...
        self.assertEqual(g["gaps"]["accepted_ranges"], ["00:02:10-00:02:12"])  # ... one omitted range
        self.assertEqual(g["verdict"], "pass with 2 owner-asserted claims and 1 accepted omission")
        self.assertEqual(og.qualified_verdict(0, 3), "pass with 3 accepted omissions")
        self.assertEqual(og.qualified_verdict(2, 0), "pass with 2 owner-asserted claims")

    def test_closed_fidelity_ranges_touch_the_segment_they_end_in(self):
        s, t = "## [00:00:00] Một\n- Ý trọn vẹn nhiều dòng.\n", "[00:00:50] mở đầu một ý\n[00:01:00] kết thúc ý đó\n"
        claims = fidelity.extract_claims(s)
        ev = [{"id": "c001", "claim": claims[0]["claim"], "section": claims[0]["section"], "status": "pass",
               "issues": [], "evidence": [{"chunk": 1, "timestamp": "00:00:50-00:01:00",
                                           "quote": "mở đầu một ý kết thúc ý đó"}]}]
        rows = og.claim_mapping(claims, ev, t, og.segment_inventory(t))
        self.assertEqual(rows[0]["segments"], ["cap-000050", "cap-000060"])  # the caption the closed range ends in counts
        self.assertEqual(og._evidence_interval("00:01:00"), (60, 61))

    def test_decision_evidence_is_tied_to_its_range(self):
        cases = {"omits a segment": seg_hashes("cap-000130"),
                 "cites a segment outside": seg_hashes("cap-000130", "cap-000131", "cap-000010")}
        for name, segs in cases.items():
            with self.subTest(name):
                self.put(entries=[entry()], decisions=[decision("d1", "00:02:00-00:04:00", segs=segs)])
                err = self.blocked()
                self.assertEqual(err[0]["ref"], "d1")
                self.assertIn("evidence", err[0]["error"])
        self.put(entries=[entry()], decisions=[decision("d1", "00:10:00-00:11:00", segs=seg_hashes("cap-000130"))])
        self.assertIn("no transcript segment", self.blocked()[0]["error"])

    def test_decided_gaps_show_their_content(self):
        self.put(entries=[entry(), entry(id="a0", occurrence=1)], decisions=[FULL_DECISION])
        g = self.gate()
        self.assertEqual(g["gaps"]["decided"][0]["content"], ["[00:02:10] đoạn bị bỏ sót", "[00:02:11] đoạn khác bị bỏ sót"])
        self.assertEqual(g["gaps"]["content"]["00:02:10-00:02:12"], g["gaps"]["decided"][0]["content"])
        self.assertIn({"kind": "accepted-omission", "decision": "d1", "range": ["00:02:00-00:04:00"]}, g["caveats"])

    def covered_rows(self):
        """Evidence that also covers the two formerly omitted segments, as if the summary now said it."""
        claims = fidelity.extract_claims(SUMMARY)
        rows = agg(claims)
        for row in rows:
            if "Câu C" in row["claim"]:
                row["evidence"] += [{"chunk": 1, "timestamp": "00:02:10", "quote": "đoạn bị bỏ sót"},
                                    {"chunk": 1, "timestamp": "00:02:11", "quote": "đoạn khác bị bỏ sót"}]
        return rows

    def test_later_covered_gap_leaves_unused_decision_that_does_not_block(self):
        both = [entry(), entry(id="a0", occurrence=1)]
        for disposition in ("to-add", "accepted-omitted"):
            with self.subTest(disposition):
                # a to-add is released to the coverage rule only after the summary changed (story 3.5)
                bound = {"summary_sha256": "0" * 64} if disposition == "to-add" else {}
                d = decision("d1", "00:02:00-00:04:00", disposition, segs=seg_hashes("cap-000130", "cap-000131"), **bound)
                self.put(entries=both, decisions=[d])
                self.assertEqual(self.gate()["gaps"]["unused_decisions"], [])  # gap still open: decision applies
                g = self.gate(aggregated=self.covered_rows())  # decisions file untouched
                self.assertTrue(g["coverage_complete"])
                self.assertTrue(g["verdict"].startswith("pass"), g["verdict"])
                self.assertEqual(g["gaps"]["unused_decisions"], ["d1"])
                self.assertIn({"kind": "unused-decision", "decision": "d1"}, g["caveats"])

    def test_stale_decisions_block_used_or_unused(self):
        both = [entry(), entry(id="a0", occurrence=1)]
        stale = decision("d2", "00:00:00-00:01:00", segs={"cap-000010": "0" * 64})  # no gap there, evidence changed
        self.put(entries=both, decisions=[FULL_DECISION, stale])
        g = self.gate()
        self.assertFalse(g["coverage_complete"])
        self.assertEqual([c["decision"] for c in g["gaps"]["changed_evidence"]], ["d2"])
        self.put(entries=both, decisions=[stale])  # stale and unused after the gap was covered
        g = self.gate(aggregated=self.covered_rows())
        self.assertFalse(g["coverage_complete"])
        self.assertEqual(g["verdict"], "fail")

    def test_unused_current_decision_does_not_block(self):
        both = [entry(), entry(id="a0", occurrence=1)]
        unused = decision("d2", "00:00:00-00:01:00", segs=seg_hashes("cap-000010"))
        self.put(entries=both, decisions=[FULL_DECISION, unused])
        g = self.gate()
        self.assertTrue(g["coverage_complete"])
        self.assertEqual(g["gaps"]["unused_decisions"], ["d2"])
        self.assertIn({"kind": "unused-decision", "decision": "d2"}, g["caveats"])


class ChunkIndependence(Case):
    """F12: segments, mapping and gaps do not depend on which review chunk produced the evidence."""

    def test_evidence_chunk_numbers_do_not_change_the_gate(self):
        self.put(entries=[entry(), entry(id="a0", occurrence=1)], decisions=[FULL_DECISION])
        claims = fidelity.extract_claims(SUMMARY)
        outs = []
        for chunk in (1, 9):
            rows = agg(claims)
            for row in rows:
                for ev in row["evidence"]:
                    ev["chunk"] = chunk
            outs.append(self.gate(aggregated=rows))
        a, b = outs
        for key in ("segments", "mapping", "gaps", "verdict", "coverage_complete"):
            self.assertEqual(a[key], b[key], key)


class DeltaReuse(Case):
    """F15, F16, F19."""

    def base(self):
        self.put(entries=[entry(), entry(id="a0", occurrence=1)], decisions=[FULL_DECISION])
        return self.gate()

    def test_reuse_is_performed_not_just_reported(self):
        first = self.base()
        claims = fidelity.extract_claims(SUMMARY)
        g = self.gate(baseline=first["record"])
        self.assertEqual(g["gaps"]["computed"], first["gaps"]["computed"])
        self.assertEqual(g["delta"]["mapping"]["recomputed"], [])
        self.assertEqual(g["delta"]["reused_claims"], len(claims))
        self.assertTrue(all(row["reused"] for row in g["mapping"]))
        self.assertEqual(g["delta"]["mapping"]["disagreed"], [])
        full = self.gate()  # without a baseline nothing is reused
        self.assertFalse(any(row.get("reused") for row in full["mapping"]))

    def test_cached_mapping_must_agree_with_fresh_evidence(self):
        first = self.base()
        claims = fidelity.extract_claims(SUMMARY)
        stripped = [{**r, "evidence": [], "status": "pass"} for r in agg(claims)]  # a fresh run that found nothing
        g = self.gate(baseline=first["record"], aggregated=stripped)
        # the baseline mapping of claims A and C no longer agrees with what this run found: recomputed, not trusted
        self.assertEqual(g["delta"]["mapping"]["disagreed"], ["c001", "c004"])
        self.assertEqual(g["delta"]["mapping"]["recomputed"], ["c001", "c004"])
        self.assertEqual(g["gaps"]["computed"], ["00:00:10-00:00:11", "00:01:10-00:01:11", "00:02:10-00:02:12"])
        self.assertTrue(next(r for r in g["mapping"] if r["claim_id"] == "c001")["baseline_rejected"])

    def test_tampered_baseline_mapping_is_recomputed(self):
        first = self.base()
        record = copy.deepcopy(first["record"])
        row = next(r for r in record["claims"] if r["mapping"]["evidence"])
        row["mapping"]["evidence"][0]["quote"] = "câu bịa đặt"
        row["mapping"]["segments"] = ["cap-000131"]
        g = self.gate(baseline=record)
        self.assertEqual(len(g["delta"]["mapping"]["recomputed"]), 1)
        self.assertEqual(g["gaps"], first["gaps"])

    def test_cached_contradiction_outcomes_are_verified_before_reuse(self):
        first = self.base()
        forged = {
            "bad evidence": lambda o: o.update(contradicts=True, evidence=[
                {"quote": "câu bịa", "timestamp": "00:00:10", "reason": "nói ngược lại", "contradicts_claim": True}]),
            "not a bool": lambda o: o.update(contradicts="no"),
            "other transcript": lambda o: o.update(transcript_sha256="0" * 64),
            "limited scope": lambda o: o.update(scope="snippets"),
            "contradiction without evidence": lambda o: o.update(contradicts=True, evidence=[]),
        }
        for name, tamper in forged.items():
            with self.subTest(name):
                record = copy.deepcopy(first["record"])
                for outcome in record["contradiction"].values():
                    tamper(outcome)
                checker = Checker()
                g = self.gate(checker, baseline=record)
                self.assertEqual(len(checker.calls), 2)  # both entries re-checked, nothing trusted
                self.assertEqual(g["delta"]["contradiction_checks"]["reused"], [])
                self.assertEqual(len(g["delta"]["contradiction_checks"]["invalidated"]), 2)
                self.assertEqual(g["verdict"], "provisional pass with 2 owner-asserted claims and 1 accepted omission")
                self.assertTrue(any(c["kind"] == "cached-outcome-rejected" for c in g["caveats"]))

    def test_rules_hash_covers_every_rule_that_decides_a_result(self):
        base = og.rules_hash("r")
        self.assertEqual(base, og.rules_hash("r"))
        for name, patch in {"review rules": lambda: mock.patch.object(og, "rules_hash", og.rules_hash),
                            "segmentation rule": lambda: mock.patch.object(og, "SEGMENT_RULE", "per-window"),
                            "section tolerance": lambda: mock.patch.object(fidelity, "TOLERANCE", 5),
                            "bases": lambda: mock.patch.object(og, "BASES", {"audio-confirmed"}),
                            "dispositions": lambda: mock.patch.object(og, "DISPOSITIONS", {"covered"}),
                            "code": lambda: mock.patch.object(og, "_source_hash", return_value="edited")}.items():
            with self.subTest(name), patch():
                self.assertEqual(og.rules_hash("r"), base) if name == "review rules" else self.assertNotEqual(og.rules_hash("r"), base)
        self.assertNotEqual(og.rules_hash("r2"), base)

    def test_changed_rule_blocks_reuse_on_delta(self):
        first = self.base()
        with mock.patch.object(fidelity, "TOLERANCE", 5):
            checker = Checker()
            g = self.gate(checker, baseline=first["record"])
        self.assertEqual(g["delta"]["reuse_blocked"], "review rules changed")
        self.assertEqual(len(checker.calls), 2)
        self.assertEqual(g["delta"]["reused_claims"], 0)


class ModelChecker(Case):
    """F5: the production adapter."""

    def reply(self, body):
        calls = []

        def ask(prompt):
            calls.append(prompt)
            return "Kết quả:\n" + body
        return og.ModelContradictionChecker(ask), calls

    def test_prompt_carries_whole_transcript_and_result_records_scope_and_hash(self):
        checker, calls = self.reply('{"contradicts": false, "evidence": []}')
        data = checker.check(ASSERTED, TRANSCRIPT, {"id": "a1"})
        self.assertIn(TRANSCRIPT, calls[0])
        self.assertIn(ASSERTED, calls[0])
        self.assertEqual((data["scope"], data["transcript_sha256"], data["contradicts"]),
                         ("whole-transcript", sha(TRANSCRIPT), False))

    def test_reply_without_json_blocks_naming_the_entry(self):
        checker, _ = self.reply("không có JSON")
        with self.assertRaises(og.OwnerGateError) as ctx:
            checker.check(ASSERTED, TRANSCRIPT, {"id": "a1"})
        self.assertEqual(ctx.exception.errors[0]["ref"], "a1")

    def test_gate_with_model_checker_cites_or_qualifies(self):
        self.put(entries=[entry(), entry(id="a0", occurrence=1)], decisions=[FULL_DECISION])
        checker, _ = self.reply('{"contradicts": true, "evidence": [{"quote": "đoạn bị bỏ sót", "timestamp": "00:02:10", '
                                '"reason": "nói ngược lại", "contradicts_claim": true}]}')
        g = self.gate(checker)
        self.assertEqual(g["verdict"], "fail")
        self.assertEqual(g["contradictions"][0]["evidence"][0]["timestamp"], "00:02:10")
        checker, _ = self.reply('{"contradicts": true, "evidence": [{"quote": "câu bịa", "timestamp": "00:02:10"}]}')
        self.assertIn("without verbatim", self.blocked(checker=checker)[0]["error"])
        checker, _ = self.reply('{"contradicts": false, "evidence": []}')
        self.assertEqual(self.gate(checker)["verdict"], "pass with 2 owner-asserted claims and 1 accepted omission")


def model_client(calls):
    """A canned model: answers in_slice with the claim as its own quote when the part holds it."""
    def client(prompt):
        calls.append(prompt)
        if "<candidates>" in prompt:  # the model coverage audit
            return json.dumps({"coverage_complete": True, "omissions": []})
        part = prompt.split("<timestamped_transcript>")[1]
        out = []
        for cid, text in re.findall(r"^\[(c\d{3})\] (.*)$", prompt, re.M):
            if text in part:
                out.append({"id": cid, "status": "in_slice", "supported": True, "attributed": True,
                            "qualifications_preserved": True, "contradicts": False, "finding": "", "quote": text})
            else:
                out.append({"id": cid, "status": "not_in_slice"})
        return json.dumps({"claims": out, "concerns": [], "omitted_topics": []}, ensure_ascii=False)
    return client


PS1 = "## [00:00:01] P\n- Có thể hỗ trợ sức khỏe.\n- Không phải lúc nào cũng đúng.\n"
PS2 = PS1 + "- Có thể hỗ trợ sức khỏe.\n"
PT = "[00:00:01] Có thể hỗ trợ sức khỏe.\n[00:00:02] Điều khác hẳn.\n"


class Pipeline(Case):
    """F18, F12, F21 (byte identity), through review_video and run_batch."""

    def setUp(self):
        super().setUp()
        self.calls = []
        self.client = model_client(self.calls)

    def ledger(self, summary):
        self.put(summary, PT, decisions=[decision("d1", "00:00:02-00:00:03", segs=seg_of(PT, "cap-000002"))],
                 entries=[ent(summary, PT, anchor="Không phải lúc nào cũng đúng.", occurrence=None,
                              transcript_ref="00:00:01-00:00:03")])
        (self.dir / "metadata.json").write_text(json.dumps({"video_id": "v"}))

    def run_review(self, **kw):
        return review_summaries.review_video(self.dir, self.client, sleep=lambda s: None,
                                             contradiction_checker=Checker(), **kw)

    def test_deltas_then_one_final_full_run_then_skips(self):
        self.ledger(PS1)
        first = self.run_review()
        self.assertTrue(first["owner_gate"]["provisional"])  # D2: every run without --final is provisional, the first too
        self.assertTrue(first["verdict"].startswith("provisional "))
        self.assertIsNone(first["owner_gate"]["delta"])  # nothing to reuse yet
        n = len(self.calls)
        self.assertEqual(self.run_review(), first)  # an up-to-date gate review is skipped, no model call
        self.assertEqual(len(self.calls), n)
        self.ledger(PS2)  # an iteration: the summary changed
        delta = self.run_review()
        self.assertTrue(delta["owner_gate"]["provisional"])
        self.assertTrue(delta["verdict"].startswith("provisional "))
        self.assertIsNotNone(delta["owner_gate"]["delta"])
        n = len(self.calls)
        self.assertEqual(self.run_review(), delta)  # still current for an iteration
        self.assertEqual(len(self.calls), n)
        final = self.run_review(final=True)  # one final full run: no reuse
        gate = final["owner_gate"]
        self.assertTrue(gate["final"])
        self.assertIsNone(gate["delta"])
        self.assertFalse(gate["provisional"])
        self.assertFalse(final["verdict"].startswith("provisional "))
        self.assertEqual(gate["confirmation"]["mode"], "full-confirmation")
        self.assertTrue(gate["confirmation"]["confirmed"], gate["confirmation"])
        n = len(self.calls)
        self.assertEqual(self.run_review(final=True), final)  # a finished final run is not repeated
        self.assertEqual(self.run_review(), final)
        self.assertEqual(len(self.calls), n)

    def test_changed_inputs_make_a_gate_review_stale(self):
        self.ledger(PS1)
        self.run_review()
        client = self.client
        same = Checker()
        self.assertIsNotNone(review_summaries.gate_review_current(self.dir, client, contradiction_checker=same))
        self.assertIsNone(review_summaries.gate_review_current(self.dir, client))  # another checker: not current
        ledger = json.loads((self.dir / og.LEDGER_NAME).read_text(encoding="utf-8"))
        ledger["entries"][0]["rationale"]["text"] = "owner changed his mind"
        (self.dir / og.LEDGER_NAME).write_text(json.dumps(ledger), encoding="utf-8")
        self.assertIsNone(review_summaries.gate_review_current(self.dir, client, contradiction_checker=same))
        self.ledger(PS1)
        self.assertIsNone(review_summaries.gate_review_current(self.dir, client, 30, 0, contradiction_checker=same))  # other rules

    def test_batch_runner_skips_an_up_to_date_gate_review(self):
        videos = self.dir / "videos"
        self.dir = videos / "2026-11-27-v"
        self.dir.mkdir(parents=True)
        self.ledger(PS1)
        with mock.patch.object(review_summaries.owner_gate, "ModelContradictionChecker", lambda ask, *a, **k: Checker()):
            first = review_summaries.run_batch(videos, self.client, ROOT, commit=False, log=lambda m: None)
            n = len(self.calls)
            second = review_summaries.run_batch(videos, self.client, ROOT, commit=False, log=lambda m: None)
            self.assertEqual(len(self.calls), n)  # skipped: no model call
            final = review_summaries.run_batch(videos, self.client, ROOT, commit=False, log=lambda m: None, final=True)
        self.assertEqual((first["done"], second["done"], second["skipped"]), (["v"], [], ["v"]))
        self.assertEqual(final["done"], ["v"])  # a first full run is not yet a confirmed final run
        self.assertEqual(json.loads((self.dir / "review.md").read_text(encoding="utf-8"))["owner_gate"]["final"], True)

    def test_chunking_does_not_change_segments_or_gaps(self):
        self.ledger(PS1)
        small = review_summaries.review_video(self.dir, self.client, chunk_chars=40, overlap_chars=0, sleep=lambda s: None,
                                              contradiction_checker=Checker())
        self.assertGreater(small["chunks"], 1)
        (self.dir / "review.md").unlink()
        big = self.run_review()
        self.assertEqual(big["chunks"], 1)
        for key in ("segments", "gaps", "mapping", "coverage_complete"):
            self.assertEqual(small["owner_gate"][key], big["owner_gate"][key], key)

    def test_existing_path_is_byte_identical_without_annotations_or_decisions(self):
        outputs = []
        for name, setup in (("plain", None), ("empty decisions", []), ("gate disabled", None)):
            self.setUp()
            self.put(PS1, PT)
            (self.dir / "metadata.json").write_text(json.dumps({"video_id": "v"}))
            if setup is not None:
                (self.dir / og.DECISIONS_NAME).write_text(json.dumps({"decisions": setup}))
            if name == "gate disabled":
                with mock.patch.object(review_summaries.owner_gate, "apply", return_value=None):
                    result = self.run_review()
            else:
                result = self.run_review()
            self.assertNotIn("owner_gate", result)
            self.assertIn(result["verdict"], {"pass", "flag", "fail"})
            outputs.append((self.dir / "review.md").read_bytes())
        self.assertEqual(outputs[0], outputs[1])
        self.assertEqual(outputs[0], outputs[2])


    def test_a_final_run_with_no_provisional_run_is_unconfirmed_then_a_provisional_run_unblocks_it(self):
        self.ledger(PS1)
        first = self.run_review(final=True)
        self.assertEqual((first["verdict"], first["owner_gate"]["verdict"]), ("unconfirmed", "unconfirmed"))
        self.assertIsNone(queue_state.completed_review(self.dir))
        self.assertFalse(queue_state.publishable(self.dir))
        n = len(self.calls)
        self.assertEqual(self.run_review(final=True), first)  # nothing new to learn: not repeated
        self.assertEqual(len(self.calls), n)
        provisional = self.run_review()  # not skipped: an unconfirmed final run waits for a provisional run
        self.assertGreater(len(self.calls), n)
        self.assertTrue(provisional["verdict"].startswith("provisional "))
        final = self.run_review(final=True)
        self.assertTrue(final["owner_gate"]["confirmation"]["confirmed"])
        self.assertEqual(final["verdict"], "pass with 1 owner-asserted claims and 1 accepted omission")

    def test_the_candidates_the_audit_saw_are_recorded(self):
        self.ledger(PS1)
        self.assertEqual(self.run_review()["owner_gate"]["model_coverage"]["candidates_seen"], 0)
        (self.dir / "review.md").unlink()
        base = self.client

        def nominating(prompt):
            if "<candidates>" in prompt:
                return base(prompt)
            data = json.loads(base(prompt))
            data["omitted_topics"] = [{"topic": "t", "quote": "Điều khác hẳn."}]
            return json.dumps(data, ensure_ascii=False)
        self.client = nominating
        self.assertEqual(self.run_review()["owner_gate"]["model_coverage"]["candidates_seen"], 1)


# ---------------------------------------------------------------- review 2026-11-28 (second): fixes and their tests

SR_SUMMARY = f"## [00:00:00] Một\n- Dùng được cho người lớn.\n- {ASSERTED}\n"
SR_T = "[00:00:10] dùng được cho người lớn\n[00:00:40] nhưng không dùng cho trẻ em\n"
SR_WARNING = "[00:00:40] nhưng không dùng cho trẻ em"


def sr_rows(summary=SR_SUMMARY):
    """The model's review of the second-reader fixture: the 00:00:10 quote supports c001; c002 is annotated."""
    claims = fidelity.extract_claims(summary)
    return [{"id": c["id"], "claim": c["claim"], "section": c["section"], "issues": [],
             "status": "pass" if c["id"] == "c001" else "fail",
             "evidence": [{"chunk": 1, "timestamp": "00:00:10", "quote": "dùng được cho người lớn"}]
             if c["id"] == "c001" else []} for c in claims]


class PerCaption(Case):
    """D1: one segment per caption; a caption is covered only by a quote that matches it, or by an owner decision."""

    def sr(self, decisions=None, audit=AUDIT, quote_ts="00:00:10", rows=None):
        self.put(SR_SUMMARY, SR_T, decisions=decisions,
                 entries=[ent(SR_SUMMARY, SR_T, anchor=ASSERTED, occurrence=None, transcript_ref="00:00:00-00:00:20")])
        return self.gate(summary=SR_SUMMARY, transcript=SR_T, audit=audit, aggregated=rows or sr_rows())

    def test_second_reader_fixture_warning_is_uncovered_and_blocks_until_decided(self):
        g = self.sr(audit={"coverage_complete": True, "omissions": []})  # the model audit reports complete
        self.assertTrue(g["model_coverage_complete"])
        self.assertEqual(g["gaps"]["pending"], ["00:00:40-00:00:41"])
        self.assertFalse(g["coverage_complete"])
        self.assertEqual(g["verdict"], "fail")
        shown = [c for c in g["caveats"] if c["kind"] == "uncovered-pending"]
        self.assertEqual(shown, [{"kind": "uncovered-pending", "range": "00:00:40-00:00:41", "captions": [SR_WARNING]}])
        self.assertEqual(g["gaps"]["content"]["00:00:40-00:00:41"], [SR_WARNING])
        for disposition in ("to-add", "covered"):  # still blocked while the owner has not accepted the omission
            d = decision("d1", "00:00:40-00:00:41", disposition, segs={"cap-000040": og.segment_inventory(SR_T)["cap-000040"]["sha256"]})
            self.assertFalse(self.sr(decisions=[d])["coverage_complete"], disposition)
        d = decision("d1", "00:00:40-00:00:41", segs={"cap-000040": og.segment_inventory(SR_T)["cap-000040"]["sha256"]})
        g = self.sr(decisions=[d])  # decided: it passes, and the warning stays visible
        self.assertEqual(g["verdict"], "pass with 1 owner-asserted claims and 1 accepted omission")
        self.assertEqual(g["gaps"]["decided"][0]["content"], [SR_WARNING])
        self.assertIn({"kind": "accepted-omission", "decision": "d1", "range": ["00:00:40-00:00:41"]}, g["caveats"])

    def test_one_segment_per_caption_with_chunk_independent_ids_and_hashes(self):
        inv = og.segment_inventory(SR_T)
        self.assertEqual(list(inv), ["cap-000010", "cap-000040"])
        self.assertEqual(inv["cap-000040"]["sha256"], og.sha256_bytes(("40 " + fidelity.squash("nhưng không dùng cho trẻ em")).encode()))
        more = og.segment_inventory(SR_T + "[00:01:00] thêm\n")
        self.assertEqual({k: v["sha256"] for k, v in inv.items()}, {k: more[k]["sha256"] for k in inv})  # others unchanged
        edited = og.segment_inventory(SR_T.replace("trẻ em", "người già"))
        self.assertEqual(inv["cap-000010"], edited["cap-000010"])
        self.assertNotEqual(inv["cap-000040"]["sha256"], edited["cap-000040"]["sha256"])
        twice = og.segment_inventory("[00:00:05] một\n[00:00:05] hai\n[00:00:06] \n[00:00:07] ...\n")
        self.assertEqual(list(twice), ["cap-000005", "cap-000005-2"])  # same second: numbered; wordless captions skipped

    def test_a_quote_covers_only_the_captions_it_matches_never_the_range_it_cites(self):
        rows = sr_rows()
        rows[0]["evidence"][0]["timestamp"] = "00:00:00-00:05:00"  # a wide citation around both captions
        g = self.sr(rows=rows)
        self.assertEqual(next(r for r in g["mapping"] if r["claim_id"] == "c001")["segments"], ["cap-000010"])
        # The wide citation covers nothing by quote beyond cap-000010; cap-000040 lies inside the passed claim's
        # 60 s time window, so it is covered by time window and says so (story 3.3, req 3).
        self.assertEqual(g["gaps"]["pending"], [])
        self.assertEqual(g["coverage_basis"], {"cap-000010": "quote", "cap-000040": "time-window"})

    def test_quote_spanning_two_captions_covers_those_two_not_a_third(self):
        t = "[00:00:10] một hai\n[00:00:11] ba bốn\n[00:00:12] năm sáu\n"
        index = og.CaptionIndex(t, og.segment_inventory(t))
        self.assertEqual(index.match("hai ba bốn", "00:00:10-00:00:11"), {"cap-000010": [1], "cap-000011": [0, 1]})
        self.assertEqual(index.match("một hai ba bốn", None), {"cap-000010": [0, 1], "cap-000011": [0, 1]})
        self.assertEqual(index.match("không có", None), {})

    def test_partly_matched_captions_are_listed_in_the_mapping(self):
        t = "[00:00:10] một hai ba\n[00:00:11] bốn năm sáu\n"
        segs = og.segment_inventory(t)
        claim = fidelity.extract_claims("## [00:00:00] A\n- Một ý.\n")[0]
        row = og._evidence_row(claim, {"timestamp": "00:00:10-00:00:11", "quote": "ba bốn"}, t, og.CaptionIndex(t, segs))
        self.assertEqual((row["segments"], row["partial"]), (["cap-000010", "cap-000011"], ["cap-000010", "cap-000011"]))

    def test_repeated_words_bind_to_the_occurrence_at_the_cited_time(self):
        t = "[00:00:10] lặp lại câu này\n[00:05:10] lặp lại câu này\n"
        segs = og.segment_inventory(t)
        index = og.CaptionIndex(t, segs)
        self.assertEqual(list(index.match("lặp lại câu này", "00:05:10")), ["cap-000310"])
        self.assertEqual(list(index.match("lặp lại câu này", "00:00:10")), ["cap-000010"])


class OverrideBindsToOccurrence(Case):
    """F4: evidence_key passed resolve_quote's arguments in the wrong order, so the same words anywhere matched."""

    T = TRANSCRIPT + "[00:05:10] đoạn bị bỏ sót\n"  # the same words again, at another time

    def test_key_distinguishes_the_same_words_at_two_timestamps(self):
        tn = og.norm(self.T)
        early, late = og.evidence_key("đoạn bị bỏ sót", "00:02:10", tn), og.evidence_key("đoạn bị bỏ sót", "00:05:10", tn)
        self.assertEqual((early[1], late[1]), ("00:02:10", "00:05:10"))
        self.assertNotEqual(early, late)

    def test_review_of_the_same_words_elsewhere_does_not_override(self):
        review = review_of("đoạn bị bỏ sót", "00:05:10", transcript=self.T)
        self.put(transcript=self.T, entries=[ent(SUMMARY, self.T, id="a0", occurrence=1),
                                             ent(SUMMARY, self.T, contradiction_review=review)],
                 decisions=[FULL_DECISION])
        g = self.gate(Checker(contradicts={"a1"}), transcript=self.T)  # the check cites the words at 00:02:10
        self.assertEqual({c["id"]: c["status"] for c in g["claims"]}["c003"], "fail")
        self.assertIn("new or different", g["contradictions"][0]["note"])
        self.assertEqual(g["overrides"], [])

    def test_review_of_the_exact_occurrence_overrides(self):
        review = review_of("đoạn bị bỏ sót", "00:02:10", transcript=self.T)
        self.put(transcript=self.T, entries=[ent(SUMMARY, self.T, id="a0", occurrence=1),
                                             ent(SUMMARY, self.T, contradiction_review=review)],
                 decisions=[FULL_DECISION])
        g = self.gate(Checker(contradicts={"a1"}), transcript=self.T)
        self.assertEqual({c["id"]: c["status"] for c in g["claims"]}["c003"], "owner_asserted")
        self.assertEqual(g["overrides"][0]["evidence"][0]["timestamp"], "00:02:10")


class Approvals(Case):
    """Approvals bind the transcript too; provenance defects are named; dates are calendar dates."""

    def test_annotation_approval_must_bind_the_transcript_hash(self):
        base = {"approved_by": "owner", "approved_at": NOW, "summary_sha256": sha(SUMMARY)}
        for name, approval in {"missing": base, "other": {**base, "transcript_sha256": "0" * 64}}.items():
            with self.subTest(name):
                self.put(entries=[entry(approval=approval)], decisions=[FULL_DECISION])
                err = self.blocked()[0]
                self.assertEqual(err["ref"], "a1")
                self.assertIn("transcript", err["error"])

    def test_malformed_ids_and_null_text_give_named_errors(self):
        cases = {"numeric id": entry(id=7), "list id": entry(id=["a"]), "empty id": entry(id=""),
                 "spaced id": entry(id="a b"), "no id": {k: v for k, v in entry().items() if k != "id"},
                 "null rationale text": entry(rationale={"basis": "audio-confirmed", "text": None}),
                 "blank rationale text": entry(rationale={"basis": "audio-confirmed", "text": "  "}),
                 "number rationale text": entry(rationale={"basis": "audio-confirmed", "text": 5})}
        for name, bad in cases.items():
            with self.subTest(name):
                self.put(entries=[bad], decisions=[FULL_DECISION])
                err = self.blocked()[0]
                self.assertEqual(err["ref"], "entries[0]" if "id" in name or name == "no id" else "a1", name)
        self.put(entries=[entry(id="a-1.b_2")], decisions=[FULL_DECISION])
        self.assertEqual(self.gate()["owner_asserted"][0]["ledger_ref"], "a-1.b_2")

    def test_decision_provenance_is_named_and_dates_are_calendar_dates(self):
        cases = {"null source": {"source": None}, "null rationale": {"rationale": None}, "number id": {"id": 3},
                 "impossible date": {"date": "2026-02-30"}, "month 13": {"date": "2026-13-01"},
                 "not a date": {"date": "soon"}}
        for name, over in cases.items():
            with self.subTest(name):
                self.put(entries=[entry()], decisions=[{**FULL_DECISION, **over}])
                err = self.blocked()[0]
                self.assertEqual(err["ref"], "decisions[0]" if name == "number id" else "d1", name)
        self.assertTrue(og.is_calendar_date("2028-02-29"))
        self.assertFalse(og.is_calendar_date("2027-02-29"))

    def test_impossible_approval_date_is_not_an_approval(self):
        approval = {"approved_by": "owner", "approved_at": "2026-02-30T10:00:00Z", "summary_sha256": sha(SUMMARY),
                    "transcript_sha256": sha(TRANSCRIPT)}
        self.put(entries=[entry(approval=approval)], decisions=[FULL_DECISION])
        self.assertIn("timestamped", self.blocked()[0]["error"])


class FirstRunsAreProvisional(Case):
    """D2 and D3 at the module level."""

    def test_a_run_without_final_is_provisional_with_or_without_a_baseline(self):
        self.put(entries=[entry(), entry(id="a0", occurrence=1)], decisions=[FULL_DECISION])
        first = self.gate(final=False)
        self.assertTrue(first["provisional"] and not first["final"])
        self.assertEqual(first["verdict"], "provisional pass with 2 owner-asserted claims and 1 accepted omission")
        self.assertIsNone(first["delta"])
        final = self.gate(final=True)
        self.assertFalse(final["provisional"])
        self.assertTrue(final["final"])
        self.assertEqual(final["verdict"], "pass with 2 owner-asserted claims and 1 accepted omission")

    def test_final_run_reuses_nothing_even_when_handed_a_baseline(self):
        self.put(entries=[entry(), entry(id="a0", occurrence=1)], decisions=[FULL_DECISION])
        first = self.gate(final=False)
        checker = Checker()
        final = self.gate(checker, baseline=first["record"], final=True)
        self.assertEqual(len(checker.calls), 2)  # every contradiction check runs again
        self.assertIsNone(final["delta"])
        self.assertFalse(any(row.get("reused") for row in final["mapping"]))
        self.assertEqual(final["verdict"], "pass with 2 owner-asserted claims and 1 accepted omission")
        checker = Checker()
        delta = self.gate(checker, baseline=first["record"])  # the same inputs as a delta do reuse
        self.assertEqual(checker.calls, [])
        self.assertTrue(delta["provisional"])

    def test_final_disagreeing_with_the_last_delta_reads_unresolved(self):
        self.put(entries=[entry(), entry(id="a0", occurrence=1)], decisions=[FULL_DECISION])
        delta = self.gate(final=False)
        agreed = og.finalize(self.gate(), delta)
        self.assertTrue(agreed["confirmation"]["confirmed"])
        self.assertEqual(agreed["verdict"], "pass with 2 owner-asserted claims and 1 accepted omission")
        full = self.gate(Checker(contradicts={"a1"}))  # the final run finds a contradiction the delta did not
        self.assertEqual(full["verdict"], "fail")
        disagreed = og.finalize(full, delta)
        self.assertEqual(disagreed["verdict"], "unresolved")
        self.assertFalse(disagreed["confirmation"]["confirmed"])
        self.assertIn("verdict", [u["field"] for u in disagreed["unresolved"]])
        self.assertTrue(disagreed["final"])
        none = og.finalize(self.gate(), None)  # nothing to compare with: no confirmation, never a silent pass
        self.assertIsNone(none["confirmation"])
        self.assertIn("no provisional", none["confirmation_note"])

    def test_confirmation_compares_reviewed_contradictions_by_named_caption_not_by_quote(self):
        """Story 3.16 (was: different override quotes never confirm)."""
        first, second = ("đoạn bị bỏ sót", "00:02:10"), ("đoạn khác bị bỏ sót", "00:02:11")
        both = {**review_of(*first), "term": "bị bỏ sót",
                "captions": [{"timestamp": ts, "text": quote} for quote, ts in (first, second)]}

        def run(review, quote, ts):
            self.put(entries=[entry(id="a0", occurrence=1), entry(contradiction_review=review)], decisions=[FULL_DECISION])
            return self.gate(ordinary={"c003": [{"contradicts": True, "quote": quote, "timestamp": ts, "finding": "x"}]})
        a, b = run(both, *first), run(both, *second)
        self.assertEqual([[e["quote"] for e in g["overrides"][0]["evidence"]] for g in (a, b)], [[first[0]], [second[0]]])
        out = og.confirm_full({**a, "provisional": True}, b)
        self.assertEqual(out["unresolved"], [])
        self.assertTrue(out["confirmed"])
        # Two ledgers are two sets of inputs: the pair does not confirm, whatever the reviews name.
        diff = og.confirm_full({**run(review_of(*first), *first), "provisional": True}, run(review_of(*second), *second))
        self.assertFalse(diff["confirmed"])
        self.assertEqual([u["field"] for u in diff["unresolved"]], ["binding"])


class ModelCheckerLimits(Case):
    """D4 and F5: an oversized, truncated or malformed check fails closed."""

    def test_oversized_prompt_refuses_to_qualify_and_names_the_limit(self):
        calls = []
        checker = og.ModelContradictionChecker(lambda p: calls.append(p) or "{}", max_prompt_chars=200, model="small")
        with self.assertRaises(og.OwnerGateError) as ctx:
            checker.check(ASSERTED, TRANSCRIPT * 20, {"id": "a1"})
        err = ctx.exception.errors[0]
        self.assertEqual(err["ref"], "a1")
        self.assertIn("200 limit", err["error"])
        self.assertIn("small", err["error"])
        self.assertEqual(calls, [])  # the model was never asked
        self.put(entries=[entry(), entry(id="a0", occurrence=1)], decisions=[FULL_DECISION])
        self.assertEqual(self.blocked(checker=checker)[0]["ref"], "a1")

    def test_prompt_within_the_limit_is_asked_whole(self):
        checker = og.ModelContradictionChecker(lambda p: '{"contradicts": false, "evidence": []}', 10_000, "m")
        self.assertFalse(checker.check(ASSERTED, TRANSCRIPT, {"id": "a1"})["contradicts"])

    def test_limits_are_configured_per_model_with_a_conservative_default(self):
        with mock.patch.dict(og.PROMPT_LIMITS, {"tiny": 123}):
            self.assertEqual(og.prompt_limit("tiny"), 123)
        self.assertEqual(og.prompt_limit("unlisted-model"), og.DEFAULT_PROMPT_LIMIT)
        self.assertEqual(og.prompt_limit(None), og.DEFAULT_PROMPT_LIMIT)

    def test_truncated_or_malformed_replies_fail_closed(self):
        replies = ['{"contradicts": false, "evid', '{"contradicts": false, "evidence": [{"quote": "x"', "[1, 2]",
                   "", "Không thể kết luận.", '{"contradicts": "no", "evidence": []}']
        self.put(entries=[entry(), entry(id="a0", occurrence=1)], decisions=[FULL_DECISION])
        for reply in replies:
            with self.subTest(reply):
                checker = og.ModelContradictionChecker(lambda p, r=reply: r, 100_000, "m")
                self.assertEqual(self.blocked(checker=checker)[0]["ref"], "a1")

    def test_the_review_pipeline_uses_the_limit_of_the_clients_model(self):
        class Client:
            _model = "tiny"  # the review model does not decide the contradiction model (E1)

            def __call__(self, prompt):
                return model_client([])(prompt)

        self.put(PS1, PT, decisions=[decision("d1", "00:00:02-00:00:03", segs=seg_of(PT, "cap-000002"))],
                 entries=[ent(PS1, PT, anchor="Không phải lúc nào cũng đúng.", occurrence=None,
                              transcript_ref="00:00:01-00:00:03")])
        (self.dir / "metadata.json").write_text(json.dumps({"video_id": "v"}))
        with mock.patch.dict(og.PROMPT_LIMITS, {og.CONTRADICTION_MODEL: 50}):
            with self.assertRaises(review_summaries.ReviewError) as ctx:
                review_summaries.review_video(self.dir, Client(), sleep=lambda s: None)
        self.assertIn("50 limit", str(ctx.exception))
        self.assertIn(og.CONTRADICTION_MODEL, str(ctx.exception))
        self.assertFalse((self.dir / "review.md").exists())


class PipelineFixes(Case):
    """Fixes in review_summaries.py, through review_video / run_batch / main."""

    PD = lambda self: decision("d1", "00:00:02-00:00:03", segs=seg_of(PT, "cap-000002"))  # noqa: E731

    def setUp(self):
        super().setUp()
        self.calls = []
        self.client = model_client(self.calls)

    def meta(self):
        (self.dir / "metadata.json").write_text(json.dumps({"video_id": "v"}))

    def sidecars(self, summary=PS1, transcript=PT, **over):
        self.put(summary, transcript, decisions=[self.PD()], entries=[ent(
            summary, transcript, anchor="Không phải lúc nào cũng đúng.", occurrence=None,
            transcript_ref="00:00:01-00:00:03", **over)])
        self.meta()

    def review(self, **kw):
        kw.setdefault("contradiction_checker", Checker())
        return review_summaries.review_video(self.dir, self.client, sleep=lambda s: None, **kw)

    def audits(self):
        return [c for c in self.calls if "<candidates>" in c]

    # -- bypass: the gate's freshness check comes before the legacy shortcut
    def legacy_review(self):
        self.put(PS1, PT)
        self.meta()
        old = review_summaries.review_video(self.dir, self.client, sleep=lambda s: None)
        self.assertNotIn("owner_gate", old)
        self.assertIsNotNone(queue_state.completed_review(self.dir))  # the old review would be skipped as current
        return old

    def test_old_plain_review_never_hides_a_new_or_malformed_ledger(self):
        self.legacy_review()
        n = len(self.calls)
        self.sidecars()
        result = self.review()
        self.assertIn("owner_gate", result)  # not the old plain review
        self.assertGreater(len(self.calls), n)
        (self.dir / og.LEDGER_NAME).write_text("{", encoding="utf-8")  # malformed: blocks, never the old review
        with self.assertRaises(review_summaries.ReviewError) as ctx:
            self.review()
        self.assertIn("owner gate blocked", str(ctx.exception))

    def test_old_plain_review_never_hides_a_new_decisions_file(self):
        self.legacy_review()
        (self.dir / og.DECISIONS_NAME).write_text("not json", encoding="utf-8")
        with self.assertRaises(review_summaries.ReviewError):
            self.review()
        (self.dir / og.DECISIONS_NAME).write_text(json.dumps({"decisions": [self.PD()]}), encoding="utf-8")
        self.assertIn("owner_gate", self.review())

    def test_batch_does_not_skip_a_plain_review_when_a_ledger_appears(self):
        videos = self.dir / "videos"
        self.dir = videos / "2026-11-27-v"
        self.dir.mkdir(parents=True)
        self.legacy_review()
        self.sidecars()
        with mock.patch.object(review_summaries.owner_gate, "ModelContradictionChecker", lambda ask, *a, **k: Checker()):
            done = review_summaries.run_batch(videos, self.client, ROOT, commit=False, log=lambda m: None)
        self.assertEqual((done["done"], done["skipped"]), (["v"], []))
        self.assertIn("owner_gate", json.loads((self.dir / "review.md").read_text(encoding="utf-8")))

    def test_without_sidecars_the_old_review_is_still_skipped(self):
        old = self.legacy_review()
        n = len(self.calls)
        self.assertEqual(self.review(), old)
        self.assertEqual(len(self.calls), n)

    # -- F9/F10: the model coverage audit always runs
    def test_model_audit_runs_when_the_chunks_nominate_no_omissions(self):
        self.sidecars()
        self.review()
        self.assertEqual(len(self.audits()), 1)
        (self.dir / "review.md").unlink()
        incomplete = json.dumps({"coverage_complete": False, "omissions": [{"topic": "x", "quote": "Điều khác hẳn."}]})
        base = self.client
        self.client = lambda prompt: incomplete if "<candidates>" in prompt else base(prompt)
        result = self.review()
        self.assertFalse(result["coverage_complete"])
        self.assertEqual(result["verdict"], "provisional fail")
        self.assertFalse(result["owner_gate"]["model_coverage_complete"])

    def test_without_sidecars_no_audit_is_asked_when_nothing_is_nominated(self):
        self.put(PS1, PT)
        self.meta()
        review_summaries.review_video(self.dir, self.client, sleep=lambda s: None)
        self.assertEqual(self.audits(), [])

    # -- D3: a final run reuses no progress cache
    def test_final_run_ignores_the_progress_cache(self):
        self.sidecars()
        base, state = self.client, {"fail": True}

        def flaky(prompt):
            if "<candidates>" in prompt and state["fail"]:
                raise RuntimeError("boom")
            return base(prompt)
        self.client = flaky
        with self.assertRaises(RuntimeError):
            self.review()
        self.assertTrue((self.dir / review_summaries.PROGRESS_NAME).exists())
        state["fail"] = False
        n = len(self.calls)
        self.review()  # a provisional run restores the chunk review from the cache: only the audit is asked
        self.assertEqual(len(self.calls) - n, 1)
        state["fail"] = True
        (self.dir / "review.md").unlink()
        with self.assertRaises(RuntimeError):
            self.review()
        state["fail"] = False
        n = len(self.calls)
        final = self.review(final=True)  # reuses nothing: the chunk review and the audit are both asked again
        self.assertEqual(len(self.calls) - n, 2)
        self.assertTrue(final["owner_gate"]["final"])

    def test_final_disagreeing_with_the_last_provisional_run_reads_unresolved(self):
        self.sidecars()
        self.review()
        base = self.client
        flipped = json.dumps({"coverage_complete": False, "omissions": [{"topic": "x", "quote": "Điều khác hẳn."}]})
        self.client = lambda prompt: flipped if "<candidates>" in prompt else base(prompt)
        final = self.review(final=True)
        self.assertEqual(final["verdict"], "unresolved")
        self.assertEqual(final["owner_gate"]["verdict"], "unresolved")
        self.assertFalse(final["owner_gate"]["confirmation"]["confirmed"])
        self.assertIsNone(queue_state.completed_review(self.dir))
        self.assertFalse(queue_state.publishable(self.dir))

    # -- CRLF: hashes bind the raw bytes
    def test_crlf_transcript_hash_is_of_the_raw_bytes(self):
        crlf = PT.replace("\n", "\r\n")
        (self.dir / "transcript.md").write_bytes(crlf.encode("utf-8"))
        self.put(PS1, "x")  # puts the files; then restore the raw CRLF bytes
        (self.dir / "transcript.md").write_bytes(crlf.encode("utf-8"))
        raw = (self.dir / "transcript.md").read_bytes()
        self.assertIn(b"\r\n", raw)
        ledger = {"summary_sha256": sha(PS1), "transcript_sha256": og.sha256_bytes(raw),
                  "entries": [entry(approval={"approved_by": "owner", "approved_at": NOW, "summary_sha256": sha(PS1),
                                              "transcript_sha256": og.sha256_bytes(raw)},
                                    anchor="Không phải lúc nào cũng đúng.", occurrence=None,
                                    transcript_ref="00:00:01-00:00:03")]}
        (self.dir / og.LEDGER_NAME).write_text(json.dumps(ledger), encoding="utf-8")
        inv = og.segment_inventory(crlf.decode() if isinstance(crlf, bytes) else crlf)
        (self.dir / og.DECISIONS_NAME).write_text(json.dumps({"decisions": [
            decision("d1", "00:00:02-00:00:03", segs={"cap-000002": inv["cap-000002"]["sha256"]})]}), encoding="utf-8")
        self.meta()
        gate = self.review()["owner_gate"]
        self.assertEqual(gate["binding"]["transcript_sha256"], og.sha256_bytes(raw))
        self.assertNotEqual(og.sha256_bytes(raw), sha(PT))  # not the hash of newline-translated text
        self.assertEqual(gate["transcript_searched"]["sha256"], og.sha256_bytes(raw))

    # -- raw ordinary contradictions reach the gate
    def test_raw_ordinary_contradictions_are_forwarded_to_the_gate(self):
        self.sidecars()
        base = self.client

        def contradicting(prompt):
            if "<candidates>" in prompt:
                return base(prompt)
            data = json.loads(base(prompt))
            for item in data["claims"]:
                if item["id"] == "c002":
                    item.update(status="in_slice", supported=False, attributed=True, qualifications_preserved=True,
                                contradicts=True, finding="đối lập", quote="Điều khác hẳn.")
            return json.dumps(data, ensure_ascii=False)
        self.client = contradicting
        gate = self.review()["owner_gate"]
        hit = gate["contradictions"][0]
        self.assertEqual((hit["claim_id"], hit["evidence"][0]["source"], hit["evidence"][0]["quote"]),
                         ("c002", "ordinary-review", "Điều khác hẳn."))
        self.assertEqual(gate["overrides"], [])

    # -- freshness
    def test_transcript_and_decisions_changes_each_force_a_re_review(self):
        self.sidecars()
        first = self.review()
        checker = Checker()
        self.assertEqual(review_summaries.gate_review_current(self.dir, self.client, contradiction_checker=checker), first)
        (self.dir / "transcript.md").write_text(PT + "[00:00:03] thêm\n", encoding="utf-8")
        self.assertIsNone(review_summaries.gate_review_current(self.dir, self.client, contradiction_checker=checker))
        self.sidecars()
        self.assertIsNotNone(review_summaries.gate_review_current(self.dir, self.client, contradiction_checker=checker))
        (self.dir / og.DECISIONS_NAME).write_text(json.dumps({"decisions": [
            {**self.PD(), "rationale": "đổi ý"}]}), encoding="utf-8")
        self.assertIsNone(review_summaries.gate_review_current(self.dir, self.client, contradiction_checker=checker))

    def test_batch_skips_current_provisional_and_final_reviews(self):
        videos = self.dir / "videos"
        self.dir = videos / "2026-11-27-v"
        self.dir.mkdir(parents=True)
        self.sidecars()
        log = lambda m: None  # noqa: E731
        with mock.patch.object(review_summaries.owner_gate, "ModelContradictionChecker", lambda ask, *a, **k: Checker()):
            self.assertEqual(review_summaries.run_batch(videos, self.client, ROOT, commit=False, log=log)["done"], ["v"])
            n = len(self.calls)
            self.assertEqual(review_summaries.run_batch(videos, self.client, ROOT, commit=False, log=log)["skipped"], ["v"])
            self.assertEqual(review_summaries.run_batch(videos, self.client, ROOT, commit=False, log=log, final=True)["done"], ["v"])
            n2 = len(self.calls)
            self.assertGreater(n2, n)
            self.assertEqual(review_summaries.run_batch(videos, self.client, ROOT, commit=False, log=log, final=True)["skipped"], ["v"])
            self.assertEqual(review_summaries.run_batch(videos, self.client, ROOT, commit=False, log=log)["skipped"], ["v"])
            self.assertEqual(len(self.calls), n2)

    # -- CLI
    def test_cli_final_flag_is_forwarded(self):
        for argv, expected in ((["--final", "--no-commit"], True), (["--no-commit"], False)):
            with self.subTest(argv), mock.patch.object(review_summaries, "run_batch",
                                                      return_value={"done": [], "failed": [], "stopped_reset": None}) as run:
                review_summaries.main(argv, client=lambda p: "")
            self.assertEqual(run.call_args.kwargs["final"], expected)

    # -- F15: the rules fingerprint
    def test_rules_fingerprint_covers_parser_aggregator_retry_limit_and_checker(self):
        base = review_summaries.gate_review_rules(self.client)
        self.assertEqual(base, review_summaries.gate_review_rules(self.client))
        self.assertNotEqual(base, review_summaries.gate_review_rules(self.client, max_retries=2))
        for name in ("parse_model_review", "parse_coverage_audit", "aggregate_claim", "determine_verdict"):
            with self.subTest(name):
                original = getattr(review_summaries, name)

                def edited(*a, __o=original, **k):  # a different implementation, same behaviour
                    return __o(*a, **k)
                with mock.patch.object(review_summaries, name, edited):
                    self.assertNotEqual(review_summaries.gate_review_rules(self.client), base)
        a, b = Checker(), og.ModelContradictionChecker(lambda p: "", 1000, "m")
        self.assertNotEqual(og.rules_hash("r", og.checker_fingerprint(a)), og.rules_hash("r", og.checker_fingerprint(b)))
        self.assertNotEqual(og.checker_fingerprint(b),
                            og.checker_fingerprint(og.ModelContradictionChecker(lambda p: "", 2000, "m")))
        self.sidecars()
        first = self.review()
        self.assertIsNone(review_summaries.gate_review_current(self.dir, self.client))  # the stored one used a test checker
        self.assertIsNotNone(review_summaries.gate_review_current(self.dir, self.client, contradiction_checker=Checker()))
        self.assertIsNone(review_summaries.gate_review_current(self.dir, self.client, max_retries=2,
                                                               contradiction_checker=Checker()))
        self.assertEqual(first["owner_gate"]["checker"], og.checker_fingerprint(Checker()))


class Parsers(unittest.TestCase):
    """F6: NFC/NFD never decides whether a quote is verbatim, in the ordinary review and the coverage audit."""

    WORDS = "Điều này không dùng cho trẻ em"

    def chunk(self, form):
        return unicodedata.normalize(form, f"[00:00:05] {self.WORDS}\n")

    def review_json(self, quote):
        return json.dumps({"claims": [{"id": "c001", "status": "in_slice", "supported": True, "attributed": True,
                                       "qualifications_preserved": True, "contradicts": False, "finding": "",
                                       "quote": quote}],
                           "concerns": [{"severity": "minor", "finding": "x", "quote": quote}],
                           "omitted_topics": [{"topic": "t", "quote": quote}]}, ensure_ascii=False)

    def test_review_parser_matches_across_normal_forms(self):
        for chunk, quote in (("NFD", "NFC"), ("NFC", "NFD")):
            with self.subTest(chunk=chunk, quote=quote):
                data = review_summaries.parse_model_review(
                    self.review_json(unicodedata.normalize(quote, self.WORDS)), self.chunk(chunk), {"c001"})
                self.assertEqual(data["claims"][0]["timestamp"], "00:00:05")
                self.assertEqual(data["concerns"][0]["timestamp"], "00:00:05")
                self.assertEqual(data["omitted_topics"][0]["timestamp"], "00:00:05")

    def test_coverage_audit_parser_matches_across_normal_forms(self):
        for chunk, quote in (("NFD", "NFC"), ("NFC", "NFD")):
            with self.subTest(chunk=chunk, quote=quote):
                text = json.dumps({"coverage_complete": False, "omissions": [
                    {"topic": "t", "quote": unicodedata.normalize(quote, self.WORDS)}]}, ensure_ascii=False)
                audit = review_summaries.parse_coverage_audit(text, self.chunk(chunk))
                self.assertEqual(audit["omissions"][0]["timestamp"], "00:00:05")

    def test_a_quote_that_is_not_in_the_transcript_still_fails(self):
        with self.assertRaises(review_summaries.ReviewError):
            review_summaries.parse_coverage_audit(json.dumps({"coverage_complete": False, "omissions": [
                {"topic": "t", "quote": "không có trong băng"}]}), self.chunk("NFD"))


class BareQuestionLines(Case):
    """F1: a bare `Q:` line is treated exactly as extract_claims treats it (as claim text); bold ones are skipped."""

    def test_bare_q_line_is_a_claim_like_extract_claims_says(self):
        s = f"## [00:00:00] Một\nQ: {ASSERTED}\n- Câu A có chứng cứ.\n"
        claims = fidelity.extract_claims(s)
        self.assertEqual(claims[0]["claim"], f"Q: {ASSERTED}")
        self.put(summary=s, entries=[ent(s, anchor=ASSERTED, occurrence=None)])
        g = self.gate(summary=s)
        self.assertEqual([r["claim_id"] for r in g["owner_asserted"]], ["c001"])  # the same claim the review reviews
        self.assertTrue(g["owner_asserted"][0]["partial"])  # the anchor is part of the claim "Q: ..."

    def test_bold_q_line_is_skipped_like_extract_claims_says(self):
        s = f"## [00:00:00] Một\n**Q: {ASSERTED}**\n- Câu A có chứng cứ.\n"
        self.assertEqual(len(fidelity.extract_claims(s)), 1)
        self.put(summary=s, entries=[ent(s, anchor=ASSERTED, occurrence=None)])
        self.assertEqual(self.blocked(summary=s)[0]["ref"], "a1")


class DeltaLocations(Case):
    def base(self):
        self.put(entries=[entry(), entry(id="a0", occurrence=1)], decisions=[FULL_DECISION])
        return self.gate(final=False)

    def test_in_place_mapping_change_touches_old_and_new_segments(self):
        first = self.base()
        claims = fidelity.extract_claims(SUMMARY)
        rows = agg(claims)
        for row in rows:
            if "Câu A" in row["claim"]:  # same claim, same place, now quoting another caption
                row["evidence"] = [{"chunk": 1, "timestamp": "00:01:10", "quote": "Câu C có chứng cứ"}]
        g = self.gate(baseline=first["record"], aggregated=rows)
        plan = g["delta"]
        self.assertEqual(len(plan["remapped"]), 1)
        self.assertEqual((plan["remapped"][0]["from"], plan["remapped"][0]["to"]), (["cap-000010"], ["cap-000070"]))
        self.assertIn("cap-000010", plan["touched_segments"])  # old location
        self.assertIn("cap-000070", plan["touched_segments"])  # new location
        self.assertEqual((plan["changed"], plan["moved"], plan["removed"]), ([], [], []))
        self.assertEqual(plan["reused_claims"], len(claims) - 1)

    def test_removing_one_of_two_identical_claims_is_a_removal(self):
        first = self.base()
        s = "## [00:00:00] Một\n- Câu A có chứng cứ.\n- Câu B do chủ sở hữu duyệt.\n## [00:01:10] Hai\n- Câu C có chứng cứ.\n"
        self.put(summary=s, entries=[ent(s, occurrence=None)], decisions=[FULL_DECISION])
        g = self.gate(baseline=first["record"], summary=s)
        gone = og.claim_hash({"claim": ASSERTED})
        self.assertEqual([r["hash"] for r in g["delta"]["removed"]], [gone])
        self.assertEqual(g["delta"]["removed"][0]["was"][1], 3)  # the second copy (ordinal 3 of the section) is gone
        self.assertEqual((g["delta"]["changed"], g["delta"]["moved"]), ([], []))

    def test_duplicate_claims_pair_one_to_one(self):
        def plan(now):
            return og.plan_delta(
                {"claims": [{"hash": "h", "section": "S", "ordinal": 1, "segments": []},
                            {"hash": "h", "section": "S", "ordinal": 2, "segments": []}], "segments": {},
                 "transcript_sha256": "t", "rules_hash": "r"},
                {"claims": [{"hash": "h", "section": "S", "ordinal": n, "segments": []} for n in now], "segments": {},
                 "transcript_sha256": "t", "rules_hash": "r"})
        same_place = plan([2])  # one stays where it was, the other is gone
        self.assertEqual((len(same_place["removed"]), len(same_place["moved"]), same_place["reused_claims"]), (1, 0, 1))
        self.assertEqual(same_place["removed"][0]["was"], ["S", 1])
        moved = plan([3])  # one moved, the other is gone
        self.assertEqual((len(moved["removed"]), len(moved["moved"]), moved["reused_claims"]), (1, 1, 0))
        self.assertEqual(moved["moved"][0]["from"], [["S", 1]])
        grown = plan([1, 2, 3])  # a third copy is a new claim
        self.assertEqual((len(grown["changed"]), grown["reused_claims"], grown["removed"]), (1, 2, []))


class PartialCaveat(Case):
    def test_partial_marker_stays_in_caveats_when_the_claim_is_blocked(self):
        fragment = "do chủ sở hữu"
        self.put(entries=[entry(anchor=fragment, occurrence=2), entry(id="a0", occurrence=1)], decisions=[FULL_DECISION])
        g = self.gate(Checker(contradicts={"a1"}))
        self.assertEqual({c["id"]: c["status"] for c in g["claims"]}["c003"], "fail")
        self.assertIn({"kind": "partial-annotation", "ledger_ref": "a1", "anchor": fragment, "claim": ASSERTED}, g["caveats"])
        self.assertTrue(g["contradictions"][0]["partial"])


# ---------------------------------------------------------------- story 3.2: third-review findings, decisions E1-E6

SB_T = "[00:00:10] dùng được cho người lớn nhưng không dùng cho trẻ em\n"  # the warning shares a caption with a quote
SR_WARNING_WORDS = "nhưng không dùng cho trẻ em"


def sr_two_quotes(second_quote, second_ts="00:00:40"):
    rows = sr_rows()
    rows[0]["evidence"].append({"chunk": 1, "timestamp": second_ts, "quote": second_quote})
    return rows


class RecordingClaude:
    made = []

    def __init__(self, command, model):
        type(self).made.append((command, model))

    def __call__(self, prompt):
        return '{"contradicts": false, "evidence": []}'


class ContradictionModel(Case):
    """Req 1 (E1): the exact model ID, never an alias, whatever provider ran the review."""

    def test_exact_id_and_limit(self):
        self.assertEqual(og.CONTRADICTION_MODEL, "claude-sonnet-5-5")
        self.assertEqual(og.PROMPT_LIMITS["claude-sonnet-5-5"], 400_000)
        self.assertEqual(og.prompt_limit(og.CONTRADICTION_MODEL), 400_000)

    def test_checker_is_built_on_a_claude_client_with_the_exact_id_for_any_review_provider(self):
        import review_batch
        for client in (review_batch.CodexClient("codex", "gpt-6.1-sol"), review_batch.ClaudeClient("claude", "sonnet"),
                       lambda prompt: "{}"):
            RecordingClaude.made = []
            with self.subTest(type(client).__name__), mock.patch.dict(os.environ, {}, clear=False), \
                    mock.patch.object(review_summaries.review_batch, "ClaudeClient", RecordingClaude):
                os.environ.pop("REVIEW_SUMMARIES_CLAUDE", None)
                checker = review_summaries.contradiction_checker_for(client, sleep=lambda s: None)
                data = checker.check(ASSERTED, TRANSCRIPT, {"id": "a1"})
            self.assertFalse(data["contradicts"])
            self.assertEqual([m for _, m in RecordingClaude.made], ["claude-sonnet-5-5"])
            self.assertEqual((checker.model, checker.max_prompt_chars), ("claude-sonnet-5-5", 400_000))
            self.assertIn("claude-sonnet-5-5", og.checker_fingerprint(checker))

    def test_a_claude_review_client_keeps_its_command_but_not_its_model(self):
        import review_batch
        built = review_summaries._contradiction_client(review_batch.ClaudeClient("claude --foo", "haiku"))
        self.assertEqual(built._argv[:2], ["claude", "--foo"])
        self.assertEqual(built._argv[-2:], ["--model", "claude-sonnet-5-5"])

    def test_the_model_id_is_part_of_the_rules_fingerprint(self):
        with mock.patch.object(og, "CONTRADICTION_MODEL", "claude-other"):
            other = review_summaries.contradiction_checker_for(lambda p: "{}")
        mine = review_summaries.contradiction_checker_for(lambda p: "{}")
        self.assertNotEqual(og.rules_hash("r", og.checker_fingerprint(mine)), og.rules_hash("r", og.checker_fingerprint(other)))

    def test_a_prompt_over_the_limit_is_refused(self):
        checker = og.ModelContradictionChecker(lambda p: "{}", og.prompt_limit(og.CONTRADICTION_MODEL), og.CONTRADICTION_MODEL)
        with self.assertRaises(og.OwnerGateError) as ctx:
            checker.check(ASSERTED, "x" * 400_001, {"id": "a1"})
        self.assertIn("400000 limit", ctx.exception.errors[0]["error"])


class WordCoverage(Case):
    """Reqs 2, 10 (E4): a caption is covered only when all its words are; whole words; a leading BOM."""

    def sr(self, transcript, rows, decisions=None):
        self.put(SR_SUMMARY, transcript, decisions=decisions,
                 entries=[ent(SR_SUMMARY, transcript, anchor=ASSERTED, occurrence=None, transcript_ref="00:00:00-00:00:20")])
        return self.gate(summary=SR_SUMMARY, transcript=transcript, aggregated=rows)

    def test_a_partly_quoted_caption_is_not_covered_and_its_rest_blocks_with_its_text(self):
        g = self.sr(SB_T, sr_rows())
        self.assertEqual(g["captions_covered"], [])
        self.assertEqual(g["gaps"]["pending"], ["00:00:10-00:00:11"])
        self.assertFalse(g["coverage_complete"])
        self.assertEqual(g["gaps"]["partly_covered"][0]["uncovered_words"], SR_WARNING_WORDS)
        pending = [c for c in g["caveats"] if c["kind"] == "uncovered-pending"]
        self.assertEqual(pending[0]["partly_covered"][0]["uncovered_words"], SR_WARNING_WORDS)
        self.assertIn(SR_WARNING_WORDS, pending[0]["captions"][0])

    def test_quotes_union_to_cover_a_caption(self):
        both = sr_rows()
        both[0]["evidence"].append({"chunk": 1, "timestamp": "00:00:10", "quote": SR_WARNING_WORDS})
        g = self.sr(SB_T, both)
        self.assertEqual(g["captions_covered"], ["cap-000010"])
        self.assertEqual(g["gaps"]["pending"], [])
        self.assertEqual(g["gaps"]["partly_covered"], [])
        c1 = sr_rows()  # a quote of the other half by an owner-asserted claim counts for nothing
        c1[1] = {**c1[1], "status": "pass", "evidence": [{"chunk": 1, "timestamp": "00:00:10", "quote": SR_WARNING_WORDS}]}
        self.assertEqual(self.sr(SB_T, c1)["captions_covered"], [])

    def test_a_mid_word_fragment_covers_nothing(self):
        t = "[00:00:10] một hai ba\n"
        index = og.CaptionIndex(t, og.segment_inventory(t))
        for fragment in ("ột hai", "hai b", "ột", "mộ"):
            self.assertEqual(index.match(fragment, None), {}, fragment)
        self.assertEqual(index.match("hai", None), {"cap-000010": [1]})
        g = self.sr(SR_T, sr_two_quotes("hưng không dùng cho trẻ"))  # verbatim as a substring, but starts mid-word
        self.assertEqual(g["gaps"]["pending"], ["00:00:40-00:00:41"])

    def test_nfc_quote_matches_an_nfd_transcript_and_the_reverse(self):
        words = "Điều này không dùng cho trẻ em"
        for transcript_form, quote_form in (("NFD", "NFC"), ("NFC", "NFD")):
            with self.subTest(transcript_form, quote=quote_form):
                t = unicodedata.normalize(transcript_form, f"[00:00:05] {words}\n")
                index = og.CaptionIndex(t, og.segment_inventory(t))
                self.assertEqual(index.match(unicodedata.normalize(quote_form, words), None),
                                 {"cap-000005": list(range(7))})

    def test_a_leading_bom_keeps_the_first_caption_and_hashes_stay_on_the_raw_bytes(self):
        raw = ("\ufeff" + SMALL_T).encode("utf-8")
        self.assertEqual(og.norm("\ufeffabc"), "abc")
        self.assertEqual(list(og.segment_inventory("\ufeff" + SMALL_T)), ["cap-000010"])
        self.assertEqual(og.captions_in("\ufeff" + SMALL_T, 0, 60), ["[00:00:10] Câu A có chứng cứ"])
        (self.dir / "summary.md").write_text(SMALL_S, encoding="utf-8")
        (self.dir / "transcript.md").write_bytes(raw)
        ledger = {"summary_sha256": sha(SMALL_S), "transcript_sha256": og.sha256_bytes(raw),
                  "entries": [entry(anchor=ASSERTED, occurrence=None, transcript_ref="00:00:10-00:00:11", approval={
                      "approved_by": "owner", "approved_at": NOW, "summary_sha256": sha(SMALL_S),
                      "transcript_sha256": og.sha256_bytes(raw)})]}
        (self.dir / og.LEDGER_NAME).write_text(json.dumps(ledger), encoding="utf-8")
        claims = fidelity.extract_claims(SMALL_S)
        g = og.evaluate(self.dir, SMALL_S.encode(), "", claims, agg(claims), [], AUDIT, verdict, Checker(), None, "r", ROOT,
                        None, True, raw)  # the ledger's transcript_ref names the first caption
        self.assertEqual(g["captions_covered"], ["cap-000010"])
        self.assertEqual(g["binding"]["transcript_sha256"], og.sha256_bytes(raw))
        self.assertNotEqual(og.sha256_bytes(raw), og.sha256_bytes(SMALL_T.encode()))


class MappingReuse(Case):
    """Req 15: a stored mapping row is trusted only when it re-verifies against the transcript."""

    def base(self):
        self.put(entries=[entry(), entry(id="a0", occurrence=1)], decisions=[FULL_DECISION])
        return self.gate(final=False)

    def tampered(self, **changes):
        first = self.base()
        record = copy.deepcopy(first["record"])
        mapping = record["claims"][0]["mapping"]  # c001, quoting only cap-000010
        self.assertEqual(mapping["segments"], ["cap-000010"])
        mapping.update(changes)
        return first, self.gate(baseline=record)

    def test_untouched_baseline_is_reused(self):
        first = self.base()
        again = self.gate(baseline=first["record"])
        self.assertTrue(next(r for r in again["mapping"] if r["claim_id"] == "c001").get("reused"))

    def test_a_row_tampered_only_in_its_segments_is_not_reused(self):
        first, g = self.tampered(segments=["cap-000010", "cap-000130"])
        row = next(r for r in g["mapping"] if r["claim_id"] == "c001")
        self.assertNotIn("reused", row)
        self.assertIn("baseline_rejected", row)
        self.assertEqual(row["segments"], ["cap-000010"])
        self.assertEqual(g["gaps"]["computed"], first["gaps"]["computed"])

    def test_a_row_tampered_only_in_its_covered_words_is_not_reused(self):
        _, g = self.tampered(covered_words={"cap-000010": [0]})
        row = next(r for r in g["mapping"] if r["claim_id"] == "c001")
        self.assertNotIn("reused", row)
        self.assertIn("baseline_rejected", row)


class ConfirmationRules(Case):
    """Reqs 3, 4, 17 (E5, E6)."""

    def put_base(self, **over):
        self.put(entries=[entry(), entry(id="a0", occurrence=1)], decisions=[over.get("decision", FULL_DECISION)])

    def test_a_final_run_with_no_provisional_run_reads_unconfirmed(self):
        self.put_base()
        final = og.finalize(self.gate(), None)
        self.assertEqual(final["verdict"], "unconfirmed")
        self.assertTrue(final["unconfirmed_verdict"].startswith("pass with"))
        self.assertIsNone(final["confirmation"])
        self.assertTrue(final["final"])
        self.assertIn("no provisional run", final["confirmation_note"])

    def test_a_provisional_run_on_other_inputs_does_not_confirm(self):
        self.put_base(decision={**FULL_DECISION, "rationale": "đổi ý"})
        other = self.gate(final=False)
        self.put_base()
        final = og.finalize(self.gate(), other)
        self.assertEqual(final["verdict"], "unconfirmed")
        self.assertIsNone(final["confirmation"])

    def test_a_second_final_run_cannot_clear_unresolved(self):
        self.put_base()
        delta = self.gate(final=False)
        unresolved = og.finalize(self.gate(Checker(contradicts={"a1"})), delta)
        self.assertEqual(unresolved["verdict"], "unresolved")
        again = og.finalize(self.gate(), unresolved)  # a clean final run on the same inputs
        self.assertEqual(again["verdict"], "unresolved")
        self.assertEqual(again["unresolved"], unresolved["unresolved"])
        self.assertIsNone(again["confirmation"])
        self.assertFalse(again["verdict"].startswith("pass"))

    def test_agreeing_runs_with_different_model_wording_confirm(self):
        self.put_base()
        delta = self.gate(final=False)
        claims = fidelity.extract_claims(SUMMARY)
        reworded = agg(claims)
        for row in reworded:
            for ev in row["evidence"]:
                ev["quote"] = ev["quote"].lower() + "."
            row["issues"] = [{"finding": "lời khác của mô hình"}] if row["status"] == "fail" else []
        full = self.gate(aggregated=reworded)
        own = full["binding"]["review_inputs_sha256"]
        self.assertNotEqual(own, delta["binding"]["review_inputs_sha256"])  # the wording differs
        final = og.finalize(full, delta)
        self.assertTrue(final["confirmation"]["confirmed"], final["confirmation"])
        self.assertEqual(final["verdict"], "pass with 2 owner-asserted claims and 1 accepted omission")
        self.assertEqual(final["binding"]["review_inputs_sha256"], own)  # the final stays bound to its own inputs

    def test_confirmation_compares_claim_statuses_and_captions_covered(self):
        self.put_base()
        delta, full = self.gate(final=False), self.gate()
        self.assertTrue(og.confirm_full(delta, full)["confirmed"])
        flipped = copy.deepcopy(delta)
        flipped["claims"][0]["status"] = "flag"
        self.assertEqual([u["field"] for u in og.confirm_full(flipped, full)["unresolved"]], ["claim_statuses"])
        fewer = copy.deepcopy(delta)
        fewer["captions_covered"] = []  # quote-choice detail: reported, not compared (story 3.3, req 1)
        out = og.confirm_full(fewer, full)
        self.assertTrue(out["confirmed"])
        self.assertEqual([i["field"] for i in out["informational_differences"]], ["captions_covered"])
        other = copy.deepcopy(delta)
        other["binding"]["decisions_sha256"] = "0" * 64
        self.assertEqual([u["field"] for u in og.confirm_full(other, full)["unresolved"]], ["binding"])


class ContradictionNeverDropped(Case):
    """Req 5."""

    class Mixed(Checker):
        def check(self, claim_text, transcript_text, entry):
            data = super().check(claim_text, transcript_text, entry)
            data["evidence"] = [{"quote": "đoạn bị bỏ sót", "timestamp": "00:02:10", "reason": "nói ngược lại",
                                 "contradicts_claim": True},
                                {"quote": "câu bịa", "timestamp": "00:02:10", "reason": "nói ngược lại",
                                 "contradicts_claim": True}]
            return data

    def test_a_cited_item_that_fails_verification_blocks_and_names_the_entry(self):
        self.put(entries=[entry(), entry(id="a0", occurrence=1)], decisions=[FULL_DECISION])
        errors = self.blocked(checker=self.Mixed(contradicts=True))
        self.assertEqual(errors[0]["ref"], "a1")
        self.assertIn("not narrowed", errors[0]["error"])

    def test_an_unverified_item_blocks_also_when_the_answer_is_no_contradiction(self):
        """Story 3.20 (owner decision): a dismissed quote must be verbatim too, so it no longer goes unread."""
        self.put(entries=[entry(), entry(id="a0", occurrence=1)], decisions=[FULL_DECISION])

        class Dismissing(self.Mixed):
            def check(self, claim_text, transcript_text, entry):
                data = super().check(claim_text, transcript_text, entry)
                data["evidence"] = [{**e, "contradicts_claim": False} for e in data["evidence"]]
                return data
        errors = self.blocked(checker=Dismissing(contradicts=False))
        self.assertEqual(sorted(e["ref"] for e in errors), ["a0", "a1"])
        self.assertIn("1 of 2 cited items are not verbatim", errors[0]["error"])


class AuditEvidence(Case):
    """Req 6."""

    def test_the_report_records_how_many_candidates_the_audit_saw(self):
        self.put(entries=[entry(), entry(id="a0", occurrence=1)], decisions=[FULL_DECISION])
        self.assertEqual(self.gate(audit={**AUDIT, "candidates_seen": 3})["model_coverage"]["candidates_seen"], 3)
        self.assertEqual(self.gate()["model_coverage"]["candidates_seen"], 0)

    def test_an_audit_that_saw_no_candidates_is_not_criterion_2_evidence(self):
        self.put(entries=[entry(), entry(id="a0", occurrence=1)], decisions=[FULL_DECISION])
        none, some = self.gate(audit={**AUDIT, "candidates_seen": 0}), self.gate(audit={**AUDIT, "candidates_seen": 2})
        self.assertFalse(og._has_coverage_evidence("model-coverage-audit", none))
        self.assertTrue(og._has_coverage_evidence("model-coverage-audit", some))
        self.assertFalse(og._has_coverage_evidence("model-coverage-audit", {**some, "model_coverage_complete": False}))


class Caveats(Case):
    """Reqs 8, 9, 11."""

    def sr(self, decisions=None):
        self.put(SR_SUMMARY, SR_T, decisions=decisions,
                 entries=[ent(SR_SUMMARY, SR_T, anchor=ASSERTED, occurrence=None, transcript_ref="00:00:00-00:00:20")])
        return self.gate(summary=SR_SUMMARY, transcript=SR_T, aggregated=sr_rows())

    def test_an_undecided_range_appears_once(self):
        g = self.sr()
        self.assertEqual(g["gaps"]["unmatched"], ["00:00:40-00:00:41"])  # still listed in the gaps block
        ranges = [c["range"] for c in g["caveats"] if c["kind"].startswith("uncovered")]
        self.assertEqual(ranges, ["00:00:40-00:00:41"])
        self.assertNotIn("uncovered-unmatched", [c["kind"] for c in g["caveats"]])

    def test_a_provisional_run_says_the_work_limit_is_not_built(self):
        self.put(entries=[entry(), entry(id="a0", occurrence=1)], decisions=[FULL_DECISION])
        self.assertIn("not built", self.gate(final=False)["limit_note"])
        self.assertIn("every claim is reviewed", self.gate(final=False)["limit_note"])
        self.assertIsNone(self.gate(final=True)["limit_note"])

    def test_another_defect_on_an_owner_asserted_claim_is_a_caveat_and_the_verdict_stays(self):
        self.put(entries=[entry(), entry(id="a0", occurrence=1)], decisions=[FULL_DECISION])
        plain = self.gate()
        raw = {"c003": [{"id": "c003", "supported": False, "attributed": False, "qualifications_preserved": True,
                         "contradicts": False, "finding": "nói bởi khách mời", "quote": "đoạn bị bỏ sót",
                         "timestamp": "00:02:10"},
                        {"id": "c003", "supported": False, "attributed": True, "qualifications_preserved": True,
                         "contradicts": False, "finding": "chỉ thiếu bằng chứng", "quote": "", "timestamp": None}]}
        g = self.gate(ordinary=raw)
        self.assertEqual(g["verdict"], plain["verdict"])
        defect = [c for c in g["caveats"] if c["kind"] == "asserted-claim-defect"]
        self.assertEqual(len(defect), 1)
        self.assertEqual((defect[0]["claim_id"], defect[0]["ledger_ref"]), ("c003", "a1"))
        self.assertEqual([d["failed"] for d in defect[0]["defects"]], [["attributed"]])  # lacking support is not a defect
        self.assertEqual([c for c in plain["caveats"] if c["kind"] == "asserted-claim-defect"], [])


class SecondReader(Case):
    """Req 16: a second reader who has only the report sees the warning as undecided or unsupported."""

    def report(self, transcript, rows):
        self.put(SR_SUMMARY, transcript, entries=[ent(SR_SUMMARY, transcript, anchor=ASSERTED, occurrence=None,
                                                      transcript_ref="00:00:00-00:00:20")])
        return json.loads(json.dumps(self.gate(summary=SR_SUMMARY, transcript=transcript, aggregated=rows)))

    def read(self, report, words=SR_WARNING_WORDS):
        self.assertNotRegex(report["verdict"], r"^(provisional )?pass")
        self.assertFalse(report["coverage_complete"])
        pending = [c for c in report["caveats"] if c["kind"] == "uncovered-pending"]
        self.assertTrue(any(words in " ".join(c["captions"]) for c in pending), report["caveats"])
        self.assertIn(words, json.dumps(report["gaps"]["content"], ensure_ascii=False))

    def test_the_warning_in_its_own_caption(self):
        self.read(self.report(SR_T, sr_rows()))

    def test_the_warning_sharing_a_caption_with_a_quoted_phrase(self):
        self.read(self.report(SB_T, sr_rows()))

    def test_the_warning_matched_by_a_mid_word_fragment(self):
        self.read(self.report(SR_T, sr_two_quotes("hưng không dùng cho trẻ")))

    def test_the_warning_quoted_where_it_is_only_a_mid_word_fragment(self):
        self.read(self.report(HI_T, hi_rows()), HI_WARNING_WORDS)


class QueueRejectsUnpublishableVerdicts(Case):
    """Req 17: queue_state (unchanged) rejects a provisional, unconfirmed or unresolved verdict."""

    def test_verdicts_outside_pass_flag_fail_are_rejected(self):
        s, t = "## [00:00:01] P\n- Có thể hỗ trợ sức khỏe.\n", "[00:00:01] Có thể hỗ trợ sức khỏe.\n"
        self.put(s, t)
        (self.dir / "metadata.json").write_text(json.dumps({"video_id": "v"}))
        result = review_summaries.review_video(self.dir, model_client([]), sleep=lambda x: None)
        self.assertEqual(result["verdict"], "pass")
        self.assertTrue(queue_state.publishable(self.dir))
        for bad in ("provisional pass", "unconfirmed", "unresolved"):
            with self.subTest(bad):
                (self.dir / "review.md").write_text(json.dumps({**result, "verdict": bad}), encoding="utf-8")
                self.assertIsNone(queue_state.completed_review(self.dir))
                self.assertIsNone(queue_state.current_review(self.dir))
                self.assertFalse(queue_state.publishable(self.dir))


class ParsingRulesFingerprint(Case):
    """Req 12."""

    def test_the_fingerprint_changes_with_render_chunk_and_parse_transcript(self):
        client = lambda p: ""  # noqa: E731
        base = review_summaries.gate_review_rules(client)

        def render_chunk(chunk):  # same behaviour, different code
            return "\n".join(line for _, line in chunk) + ""

        original = review_summaries.summarize.parse_transcript

        def parse_transcript(text):  # same behaviour, different code
            return list(original(text))
        with mock.patch.object(review_summaries.summarize, "render_chunk", render_chunk):
            self.assertNotEqual(review_summaries.gate_review_rules(client), base)
        with mock.patch.object(review_summaries.summarize, "parse_transcript", parse_transcript):
            self.assertNotEqual(review_summaries.gate_review_rules(client), base)
        self.assertEqual(review_summaries.gate_review_rules(client), base)


# ---------------------------------------------------------------- story 3.2: fourth independent review

# The warning at 00:04:00 also sits, as a mid-word fragment ("xkhông ..."), inside the 00:00:10 caption. A quote of it
# cited at 00:00:10 is verbatim there as a substring, but on whole words it lies only at 00:04:00: it covers nothing.
HI_T = "[00:00:10] dùng được cho người lớn xkhông dùng cho trẻ em\n[00:04:00] không dùng cho trẻ em\n"
HI_WARNING_WORDS = "không dùng cho trẻ em"
HI_WARNING = "[00:04:00] không dùng cho trẻ em"


def hi_rows():
    rows = sr_rows()
    rows[0]["evidence"] = [{"chunk": 1, "timestamp": "00:00:10", "quote": "dùng được cho người lớn xkhông dùng cho trẻ em"},
                           {"chunk": 1, "timestamp": "00:00:10", "quote": HI_WARNING_WORDS}]
    return rows


class CitedOccurrence(Case):
    """Fourth review: a quote covers only captions at its cited place (req 2, req 7 decision)."""

    def run_on(self, transcript, rows, summary=SR_SUMMARY, final=None):
        self.put(summary, transcript, entries=[ent(summary, transcript, anchor=ASSERTED, occurrence=None,
                                                   transcript_ref="00:00:00-00:00:20")])
        return self.gate(summary=summary, transcript=transcript, aggregated=rows, final=final)

    def test_a_quote_never_covers_a_caption_it_does_not_cite(self):
        g = self.run_on(HI_T, hi_rows())
        self.assertEqual(g["captions_covered"], ["cap-000010"])
        self.assertEqual(g["gaps"]["pending"], ["00:04:00-00:04:01"])
        self.assertFalse(g["coverage_complete"])
        self.assertEqual(g["verdict"], "fail")
        shown = [c for c in g["caveats"] if c["kind"] == "uncovered-pending"]
        self.assertEqual([c["captions"] for c in shown], [[HI_WARNING]])
        self.assertEqual(g["gaps"]["content"]["00:04:00-00:04:01"], [HI_WARNING])
        c001 = next(r for r in g["mapping"] if r["claim_id"] == "c001")
        self.assertEqual(c001["segments"], ["cap-000010"])

    def test_neither_run_reads_pass_and_a_caption_pending_in_both_blocks_confirmation(self):
        delta = self.run_on(HI_T, hi_rows(), final=False)
        self.assertTrue(delta["provisional"])
        self.assertNotRegex(delta["verdict"], r"^(provisional )?pass")
        self.assertEqual(delta["gaps"]["pending"], ["00:04:00-00:04:01"])
        final = og.finalize(self.run_on(HI_T, hi_rows()), delta)
        self.assertFalse(final["confirmation"]["confirmed"])  # story 3.6: a caption pending in both runs blocks it
        self.assertEqual(final["pending_captions_needed"],
                         [{"range": "00:04:00-00:04:01", "pending_in": ["provisional", "final"]}])
        self.assertEqual(final["verdict"], "fail")
        self.assertEqual(final["gaps"]["pending"], ["00:04:00-00:04:01"])

    def test_a_cited_range_with_no_whole_word_occurrence_matches_nothing(self):
        index = og.CaptionIndex(HI_T, og.segment_inventory(HI_T))
        for ts in ("00:00:10", "00:00:00-00:00:20", "00:02:00"):
            self.assertEqual(index.match(HI_WARNING_WORDS, ts), {}, ts)
        self.assertEqual(index.match(HI_WARNING_WORDS, "00:04:00"), {"cap-000240": [0, 1, 2, 3, 4]})
        self.assertEqual(index.match(HI_WARNING_WORDS, "00:03:00-00:05:00"), {"cap-000240": [0, 1, 2, 3, 4]})
        self.assertEqual(index.match(HI_WARNING_WORDS, None), {"cap-000240": [0, 1, 2, 3, 4]})  # no cited range

    def test_a_repeated_whole_word_quote_binds_to_its_cited_occurrence(self):
        t = "[00:00:10] dùng được cho người lớn\n[00:00:40] dùng được cho người lớn\n"
        index = og.CaptionIndex(t, og.segment_inventory(t))
        self.assertEqual(index.match("dùng được cho người lớn", "00:00:40"), {"cap-000040": [0, 1, 2, 3, 4]})
        self.assertEqual(index.match("dùng được cho người lớn", "00:00:10"), {"cap-000010": [0, 1, 2, 3, 4]})
        self.assertEqual(index.match("dùng được cho người lớn", None), {"cap-000010": [0, 1, 2, 3, 4]})
        rows = sr_rows()
        rows[0]["evidence"][0]["timestamp"] = "00:00:40"
        g = self.run_on(t, rows)
        self.assertEqual(g["captions_covered"], ["cap-000040"])
        self.assertEqual(g["gaps"]["pending"], ["00:00:10-00:00:11"])

    def test_a_caption_with_every_word_but_the_last_quoted_is_not_covered(self):
        t = "[00:00:10] dùng được cho người lớn thôi\n"
        g = self.run_on(t, sr_rows())
        self.assertEqual(g["captions_covered"], [])
        self.assertEqual(g["gaps"]["pending"], ["00:00:10-00:00:11"])
        self.assertEqual([(p["covered_words"], p["of"], p["uncovered_words"]) for p in g["gaps"]["partly_covered"]],
                         [(5, 6, "thôi")])
        self.assertFalse(g["coverage_complete"])
        self.assertEqual(g["verdict"], "fail")

    def test_quotes_of_two_claims_union_to_cover_a_caption(self):
        s = f"## [00:00:00] Một\n- Dùng được cho người lớn.\n- {ASSERTED}\n- Nhưng không dùng cho trẻ em.\n"
        rows = sr_rows(s)
        rows[2].update(status="pass", evidence=[{"chunk": 1, "timestamp": "00:00:10", "quote": SR_WARNING_WORDS}])
        g = self.run_on(SB_T, rows, summary=s)
        self.assertEqual([sorted(r["covered_words"].get("cap-000010", [])) for r in g["mapping"]
                          if r["claim_id"] in ("c001", "c003")], [[0, 1, 2, 3, 4], [5, 6, 7, 8, 9, 10]])
        self.assertEqual(g["captions_covered"], ["cap-000010"])
        self.assertEqual((g["gaps"]["pending"], g["gaps"]["partly_covered"]), ([], []))


class FourthReviewSurvivors(Case):
    """Fourth review, low survivors: each check below has a test that fails when it is removed."""

    def put_base(self):
        self.put(entries=[entry(), entry(id="a0", occurrence=1)], decisions=[FULL_DECISION])

    def test_confirmation_compares_pending_gaps_owner_asserted_and_coverage(self):
        self.put_base()
        delta, full = self.gate(final=False), self.gate()
        self.assertTrue(og.confirm_full(delta, full)["confirmed"])
        for field, change in (("undecided_ranges", lambda g: g["gaps"].update(pending=["00:09:00-00:09:01"])),
                              ("owner_asserted", lambda g: g["owner_asserted"].pop()),
                              ("coverage_complete", lambda g: g.update(coverage_complete=not g["coverage_complete"]))):
            changed = copy.deepcopy(delta)
            change(changed)
            with self.subTest(field):
                self.assertEqual([u["field"] for u in og.confirm_full(changed, full)["unresolved"]], [field])

    def test_a_dropped_hedge_on_an_owner_asserted_claim_is_a_defect(self):
        raw = {"c003": [{"id": "c003", "supported": False, "attributed": True, "qualifications_preserved": False,
                         "contradicts": False, "finding": "bỏ mất điều kiện", "quote": "", "timestamp": None}]}
        out = og._asserted_defects([{"claim_id": "c003", "ledger_ref": "a1"}], raw)
        self.assertEqual([d["failed"] for d in out[0]["defects"]], [["qualifications_preserved"]])

    def test_the_rules_fingerprint_covers_resolve_at(self):
        client = lambda p: ""  # noqa: E731
        base = review_summaries.gate_review_rules(client)
        original = review_summaries._resolve_at

        def _resolve_at(*args, **kwargs):  # same behaviour, different code
            return original(*args, **kwargs)
        with mock.patch.object(review_summaries, "_resolve_at", _resolve_at):
            self.assertNotEqual(review_summaries.gate_review_rules(client), base)
        self.assertEqual(review_summaries.gate_review_rules(client), base)

    def test_a_claim_whose_covered_words_changed_is_remapped(self):
        def record(words):
            return {"claims": [{"hash": "h", "section": "S", "ordinal": 1, "segments": ["cap-000010"],
                                "covered_words": {"cap-000010": words}}],
                    "segments": {"cap-000010": {"sha256": "x"}}, "transcript_sha256": "t", "rules_hash": "r"}
        same = og.plan_delta(record([0, 1]), record([0, 1]))
        self.assertEqual((same["remapped"], same["reused_claims"]), ([], 1))
        moved = og.plan_delta(record([0, 1]), record([0]))
        self.assertEqual([r["hash"] for r in moved["remapped"]], ["h"])
        self.assertEqual(moved["touched_segments"], ["cap-000010"])

    def test_a_row_whose_evidence_was_tampered_is_not_reused(self):
        self.put_base()
        record = copy.deepcopy(self.gate(final=False)["record"])
        mapping = record["claims"][0]["mapping"]
        self.assertEqual(mapping["segments"], ["cap-000010"])
        mapping["evidence"][0]["partial"] = ["cap-000010"]  # segments, covered words, quote and time unchanged
        row = next(r for r in self.gate(baseline=record)["mapping"] if r["claim_id"] == "c001")
        self.assertNotIn("reused", row)
        self.assertIn("baseline_rejected", row)
        self.assertEqual(row["evidence"][0]["partial"], [])


class UnresolvedNote(Case):
    """Fourth review: the note on a sticky unresolved result names what clears it."""

    def test_the_note_says_only_an_input_or_rules_change_clears_it(self):
        self.put(entries=[entry(), entry(id="a0", occurrence=1)], decisions=[FULL_DECISION])
        delta = self.gate(final=False)
        unresolved = og.finalize(self.gate(Checker(contradicts={"a1"})), delta)
        note = og.finalize(self.gate(), unresolved)["confirmation_note"]
        self.assertNotIn("make a provisional run", note)
        self.assertIn("only a change to an input", note)
        self.assertIn("review rules", note)


class BareQuestionLinesAreReviewed(Case):
    """Req 14 (E2): a bare Q: line stays a claim in the review prompt; fidelity.py is unchanged."""

    def test_the_review_prompt_lists_it_as_a_claim(self):
        s = f"## [00:00:00] Một\nQ: {ASSERTED}\n- Câu A có chứng cứ.\n"
        claims = fidelity.extract_claims(s)
        self.assertIn(f"[c001] Q: {ASSERTED}", review_summaries.prompt_for_review(claims, "[00:00:10] x", "claim review", 1, 1))
        bold = fidelity.extract_claims(f"## [00:00:00] Một\n**Q: {ASSERTED}**\n- Câu A có chứng cứ.\n")
        self.assertEqual([c["claim"] for c in bold], ["Câu A có chứng cứ."])


# ------------------------------------------------------------------ story 3.18: the coverage sample of a long video

LONG_SUMMARY = "## [00:00:00] Một\n- Câu đầu.\n"


def caption_at(second):
    return f"[{second // 3600:02d}:{second % 3600 // 60:02d}:{second % 60:02d}] lời số {second}\n"


def long_transcript(last=7201):
    """One caption a minute, then a last caption at second `last`: 7200 is exactly 2 hours, 7201 is just over."""
    return "".join(caption_at(s) for s in [*range(0, 7200, 60), *([last] if last > 7199 else [])])


def sample_review_for(summary, transcript, **over):
    """A complete, signed sample review of the computed windows (the owner's fields are filled in by the test)."""
    windows = og.sample_windows(summary.encode(), transcript.encode())
    review = {"summary_sha256": sha(summary), "transcript_sha256": sha(transcript),
              "recorded_by": "owner", "recorded_at": "2027-01-05",
              "windows": [{"window": w["window"], "range": w["range"], "result": og.SAMPLE_NONE_MISSING}
                          for w in windows]}
    review.update(over)
    return review


class CoverageSample(Case):
    """Story 3.18, R1-R3 and R5-R10: the computed sample and the owner's signed review of it."""

    LONG = long_transcript()

    def write(self, review, summary=LONG_SUMMARY, transcript=None):
        (self.dir / "summary.md").write_text(summary, encoding="utf-8")
        (self.dir / "transcript.md").write_text(transcript or self.LONG, encoding="utf-8")
        (self.dir / og.SAMPLE_NAME).write_text(json.dumps(review), encoding="utf-8")

    def problems(self, summary=LONG_SUMMARY, transcript=None):
        return og.sample_review_problems(self.dir, summary.encode(), (transcript or self.LONG).encode())

    def valid(self, **over):
        self.write(sample_review_for(LONG_SUMMARY, self.LONG, **over))
        return not self.problems()

    def test_the_windows_match_a_recomputation_by_hand_from_the_documented_hash(self):
        # R1, R2. Independent of og: the key is sha256("<transcript sha>:<summary sha>:<window number>") as hex.
        t, s = hashlib.sha256(self.LONG.encode()).hexdigest(), hashlib.sha256(LONG_SUMMARY.encode()).hexdigest()
        self.assertEqual((t, s), ("ca2484d0dcd7c2fcf692d9ca471aab61321dffc285a72d2e7d95ce3d4fe078bb",
                                  "871159f83745eb2e12d915578603fde64988cc779c9b04c826215d14ae8adecd"))
        key = lambda n: hashlib.sha256(f"{t}:{s}:{n}".encode()).hexdigest()  # noqa: E731
        self.assertEqual(key(83), "01732a20d3d509aa5bdcd2eec0b59a8b46649fce604a37bc47feae64c36994ba")  # by sha256sum
        self.assertLess(key(83), key(50))
        by_hand = sorted(range(121), key=key)[:60]  # a caption a minute: windows 0 to 120 all hold one
        windows = og.sample_windows(LONG_SUMMARY.encode(), self.LONG.encode())
        self.assertEqual([w["window"] for w in windows], by_hand)
        self.assertEqual(by_hand[:5], [83, 50, 45, 107, 113])
        self.assertEqual(windows[0]["range"], "01:23:00-01:24:00")
        self.assertEqual(windows[0]["captions"], ["[01:23:00] lời số 4980"])

    def test_the_same_inputs_give_the_same_sixty_windows_and_another_summary_another_order(self):
        first = og.sample_windows(LONG_SUMMARY.encode(), self.LONG.encode())
        self.assertEqual(first, og.sample_windows(LONG_SUMMARY.encode(), self.LONG.encode()))
        self.assertEqual(len(first), 60)
        self.assertEqual(len({w["window"] for w in first}), 60)
        other = og.sample_windows((LONG_SUMMARY + "- Câu hai.\n").encode(), self.LONG.encode())
        self.assertNotEqual([w["window"] for w in first], [w["window"] for w in other])
        other_transcript = og.sample_windows(LONG_SUMMARY.encode(), long_transcript(7202).encode())
        self.assertNotEqual([w["window"] for w in first], [w["window"] for w in other_transcript])

    def test_only_windows_with_a_caption_count_and_a_short_list_is_taken_whole(self):
        sparse = caption_at(10) + caption_at(3700) + "[01:01:45] \n" + caption_at(7201)
        windows = og.sample_windows(LONG_SUMMARY.encode(), sparse.encode())
        self.assertEqual(sorted(w["window"] for w in windows), [0, 61, 120])  # the blank caption adds no window
        self.assertTrue(og.is_long_video(sparse.encode()))

    def test_exactly_two_hours_needs_no_sample_and_just_over_does(self):
        self.assertFalse(og.is_long_video(long_transcript(7200).encode()))
        self.assertTrue(og.is_long_video(long_transcript(7201).encode()))
        self.assertTrue(og.sample_satisfied(self.dir, LONG_SUMMARY.encode(), long_transcript(7200).encode()))
        self.assertFalse(og.sample_satisfied(self.dir, LONG_SUMMARY.encode(), long_transcript(7201).encode()))
        self.assertEqual(og.video_length(long_transcript(7200)), 7200)
        self.assertEqual(og.video_length(""), 0)

    def test_length_is_the_start_of_the_last_caption_not_of_a_caption_without_words(self):
        self.assertFalse(og.is_long_video((long_transcript(7200) + "[02:00:05] \n").encode()))

    def test_a_valid_signed_review_counts_whatever_else_it_carries(self):
        self.assertTrue(self.valid())
        review = sample_review_for(LONG_SUMMARY, self.LONG, note="read on the train")
        for w in review["windows"]:
            w.update(captions=["not compared"], note="fine")
        self.write(review)
        self.assertEqual(self.problems(), [])
        self.assertTrue(og.sample_satisfied(self.dir, LONG_SUMMARY.encode(), self.LONG.encode()))

    def test_no_review_does_not_count(self):
        (self.dir / "summary.md").write_text(LONG_SUMMARY, encoding="utf-8")
        self.assertEqual(self.problems(), [f"no readable {og.SAMPLE_NAME}"])
        for text in ("not json", "[]", "null"):
            (self.dir / og.SAMPLE_NAME).write_text(text, encoding="utf-8")
            with self.subTest(text):
                self.assertTrue(self.problems())

    def test_a_review_bound_to_another_summary_or_transcript_does_not_count(self):
        for key in ("summary_sha256", "transcript_sha256"):
            for bad in ("0" * 64, None, 7):
                with self.subTest(f"{key} {bad}"):
                    self.assertFalse(self.valid(**{key: bad}))
        self.write(sample_review_for(LONG_SUMMARY, self.LONG))  # signed for these, then the summary changes
        self.assertTrue(self.problems(summary=LONG_SUMMARY + "- Câu hai.\n"))
        self.assertTrue(self.problems(transcript=long_transcript(7202)))

    def test_a_review_without_the_owners_name_or_date_does_not_count(self):
        for over in ({"recorded_by": ""}, {"recorded_by": None}, {"recorded_by": "builder"}, {"recorded_at": ""},
                     {"recorded_at": "2027-13-40"}, {"recorded_at": None}, {"recorded_at": "05/01/2027"}):
            with self.subTest(over):
                self.assertFalse(self.valid(**over))
        review = sample_review_for(LONG_SUMMARY, self.LONG)
        del review["recorded_by"]
        self.write(review)
        self.assertTrue(self.problems())

    def test_a_window_without_a_result_does_not_count(self):
        for bad in ("", None, "done", True, ["no-important-omission"]):
            with self.subTest(bad):
                review = sample_review_for(LONG_SUMMARY, self.LONG)
                review["windows"][17]["result"] = bad
                self.write(review)
                self.assertTrue(self.problems())
        review = sample_review_for(LONG_SUMMARY, self.LONG)
        del review["windows"][59]["result"]
        self.write(review)
        self.assertTrue(self.problems())

    def test_one_important_omission_blocks_and_a_new_summary_needs_its_own_sample(self):
        review = sample_review_for(LONG_SUMMARY, self.LONG)
        review["windows"][30]["result"] = og.SAMPLE_MISSED
        self.write(review)
        self.assertEqual(len(self.problems()), 1)
        self.assertIn("important omission", self.problems()[0])
        # A new candidate: the old review, even with the miss corrected, is bound to the old summary and order.
        fixed = sample_review_for(LONG_SUMMARY, self.LONG)
        new_summary = LONG_SUMMARY + "- Câu bổ sung.\n"
        self.write(fixed)
        self.assertTrue(self.problems(summary=new_summary))
        self.write(sample_review_for(new_summary, self.LONG), summary=new_summary)
        self.assertEqual(self.problems(summary=new_summary), [])

    def test_an_edited_window_list_does_not_count(self):
        def edit(change):
            review = sample_review_for(LONG_SUMMARY, self.LONG)
            change(review["windows"])
            self.write(review)
            return self.problems()
        swapped = lambda w: w.insert(0, w.pop(1))  # noqa: E731
        renumbered = lambda w: w[0].update(window=w[0]["window"] + 1)  # noqa: E731
        rerange = lambda w: w[0].update(range="00:00:00-00:01:00")  # noqa: E731
        boolean = lambda w: w.__setitem__(0, {**w[0], "window": w[0]["window"] == 1})  # noqa: E731
        cases = {"swapped": swapped, "removed": lambda w: w.pop(12), "removed last": lambda w: w.pop(),
                 "repeated": lambda w: w.append(dict(w[3])), "replaced by a repeat": lambda w: w.__setitem__(5, dict(w[4])),
                 "added": lambda w: w.append({"window": 999, "range": "16:39:00-16:40:00", "result": og.SAMPLE_NONE_MISSING}),
                 "renumbered": renumbered, "other range": rerange, "emptied": lambda w: w.clear(),
                 "not dicts": lambda w: w.__setitem__(slice(None), ["x"] * 60), "boolean number": boolean}
        for name, change in cases.items():
            with self.subTest(name):
                self.assertTrue(edit(change))
        review = sample_review_for(LONG_SUMMARY, self.LONG, windows="all of them")
        self.write(review)
        self.assertTrue(self.problems())
        review.pop("windows")
        self.write(review)
        self.assertTrue(self.problems())


if __name__ == "__main__":
    unittest.main()
