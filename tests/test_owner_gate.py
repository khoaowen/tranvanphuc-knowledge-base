import copy
import json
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
              "[00:02:10] đoạn bị bỏ sót\n[00:03:10] đoạn khác bị bỏ sót\n")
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
                "evidence": [{"quote": "đoạn bị bỏ sót", "timestamp": "00:02:10"}] if hit else [],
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
            "approval": {"approved_by": "owner", "approved_at": NOW, "summary_sha256": sha(SUMMARY)},
            "transcript_ref": "00:00:00-00:00:20"}
    base.update(over)
    return base


def decision(did, rng, disposition="accepted-omitted", segs=None, **over):
    segs = segs or {"seg-000120": og.segment_inventory(TRANSCRIPT)["seg-000120"]["sha256"]}
    return {"id": did, "range": rng, "disposition": disposition, "source": "owner chat", "rationale": "off topic",
            "date": "2026-11-27", "evidence": {"segments": segs}, **over}


def seg_hashes(*ids):
    inv = og.segment_inventory(TRANSCRIPT)
    return {i: inv[i]["sha256"] for i in ids}


FULL_DECISION = decision("d1", "00:02:00-00:04:00", segs=seg_hashes("seg-000120", "seg-000180"))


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
             aggregated=None):
        claims = fidelity.extract_claims(summary)
        return og.evaluate(self.dir, summary.encode(), transcript, claims, aggregated or agg(claims), [], audit,
                           verdict, checker or Checker(), baseline, "rules-1", ROOT, ordinary)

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
        self.assertEqual(first, ["00:02:00-00:04:00"])
        inv = og.segment_inventory(TRANSCRIPT)
        self.assertEqual(inv, og.segment_inventory(TRANSCRIPT))
        self.assertEqual(sorted(inv), ["seg-000000", "seg-000060", "seg-000120", "seg-000180"])

    def test_section_timestamp_alone_and_annotation_do_not_cover(self):
        self.put(entries=[entry()])
        claims = fidelity.extract_claims(SUMMARY)
        bare = [{**a, "status": "pass", "evidence": []} for a in agg(claims)]
        g = og.evaluate(self.dir, SUMMARY.encode(), TRANSCRIPT, claims, bare, [], AUDIT, verdict, Checker(), None, "r", ROOT)
        self.assertEqual(g["gaps"]["computed"], ["00:00:00-00:04:00"])
        self.assertTrue(all(row["segments"] == [] for row in g["mapping"]))

    def test_unmatched_gap_blocks(self):
        self.put(entries=[entry()])
        g = self.gate()
        self.assertEqual(g["verdict"], "fail")
        self.assertFalse(g["coverage_complete"])
        self.assertEqual(g["gaps"]["unmatched"], ["00:02:00-00:04:00"])

    def test_decision_matches_by_time_not_claim(self):
        self.put(entries=[entry()], decisions=[FULL_DECISION])
        g = self.gate()
        self.assertTrue(g["coverage_complete"])
        self.assertEqual(g["gaps"]["decided"][0]["decision"], "d1")
        self.assertEqual(g["gaps"]["pending"], [])

    def test_partial_overlap_accounts_only_the_overlap(self):
        part = decision("d1", "00:02:00-00:03:00", segs=seg_hashes("seg-000120"))
        self.put(entries=[entry()], decisions=[part])
        g = self.gate()
        self.assertEqual(g["gaps"]["decided"][0]["range"], ["00:02:00-00:03:00"])
        self.assertEqual(g["gaps"]["pending"], ["00:03:00-00:04:00"])
        self.assertEqual(g["gaps"]["unmatched"], ["00:03:00-00:04:00"])
        self.assertFalse(g["coverage_complete"])

    def test_edge_touching_ranges_do_not_overlap(self):
        self.assertEqual(og.intersect([(120, 180)], [(180, 240)]), [])
        self.assertEqual(og.intersect([(120, 180)], [(60, 120)]), [])
        self.assertEqual(og.intersect([(120, 181)], [(180, 240)]), [(180, 181)])
        a = decision("d1", "00:02:00-00:03:00", segs=seg_hashes("seg-000120"))
        b = decision("d2", "00:03:00-00:04:00", segs=seg_hashes("seg-000180"))
        self.put(entries=[entry()], decisions=[b, a])
        g = self.gate()
        self.assertTrue(g["coverage_complete"])
        self.assertEqual(g["gaps"]["conflicts"], [])

    def test_conflicting_dispositions_are_surfaced(self):
        a = decision("d1", "00:02:00-00:04:00", segs=seg_hashes("seg-000120", "seg-000180"))
        b = decision("d2", "00:03:00-00:04:00", "to-add", segs=seg_hashes("seg-000180"))
        self.put(entries=[entry()], decisions=[a, b])
        g = self.gate()
        self.assertEqual(g["gaps"]["conflicts"][0]["range"], ["00:03:00-00:04:00"])
        self.assertEqual(g["gaps"]["pending"], ["00:03:00-00:04:00"])
        self.assertTrue(g["gaps"]["to_add"])

    def test_covered_and_to_add_block(self):
        for disposition in ("covered", "to-add"):
            self.put(entries=[entry()], decisions=[decision("d1", "00:02:00-00:04:00", disposition,
                                                            segs=seg_hashes("seg-000120", "seg-000180"))])
            g = self.gate()
            self.assertFalse(g["coverage_complete"], disposition)

    def test_changed_evidence_is_surfaced_not_applied(self):
        stale = decision("d1", "00:02:00-00:04:00", segs={"seg-000120": "0" * 64, "seg-000180": "1" * 64})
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
        g = og.evaluate(self.dir, SUMMARY.encode(), TRANSCRIPT, claims, passing, [], AUDIT, verdict, Checker(), None, "r", ROOT)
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
        self.assertIn("seg-000060", d["touched_segments"])  # old location of the moved claim C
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
                                   "summary_sha256": sha(SUMMARY)})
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
        self.put(transcript=other, entries=[entry()],
                 decisions=[decision("d1", "00:02:00-00:04:00", segs=seg_hashes("seg-000120", "seg-000180"))])
        checker = Checker()
        g = self.gate(checker, baseline=first["record"], transcript=other)
        self.assertEqual(g["delta"]["reuse_blocked"], "stale transcript hash")
        self.assertEqual(g["delta"]["reused_claims"], 0)
        self.assertEqual(g["delta"]["mapping"]["reused"], [])
        self.assertEqual(len(checker.calls), 1)  # the contradiction check ran again on the changed transcript
        self.assertEqual(g["delta"]["contradiction_checks"]["reused"], [])

    def test_full_confirmation_binds_inputs_and_reports_disagreement(self):
        first = self.base()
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
        tampered["gaps"]["computed"] = ["00:00:00-00:00:01"]
        self.assertFalse(og.confirm_full(tampered, full)["confirmed"])
        with self.assertRaises(ValueError):
            og.confirm_full(full, delta)


class Amendment(Case):
    def qualified(self):
        self.put(entries=[entry()], decisions=[FULL_DECISION])
        return self.gate()

    def record(self, **over):
        path = self.dir / og.AMENDMENT_NAME
        record = {"recorded_by": "owner", "recorded_at": "2026-12-01", "scope": "run 8 only",
                  "counts": {"verdicts": ["pass with N owner-asserted claims and N accepted omissions"],
                             "coverage_evidence": ["omissions-decided.json"]}}
        path.write_text(json.dumps({**record, **over}))
        return path

    def test_absent_amendment_refuses(self):
        ok, why = og.counts_under_criterion_2({"verdict": "pass with 2 owner-asserted claims"}, self.dir / og.AMENDMENT_NAME)
        self.assertFalse(ok)
        self.assertIn("criterion 2 is unchanged", why)

    def test_incomplete_amendment_refuses_and_complete_counts(self):
        # the result must be a complete one; only an owner-asserted claim is qualified here
        result = {**self.qualified(), "verdict": "pass with 2 owner-asserted claims and 1 accepted omission",
                  "coverage_complete": True}
        self.assertFalse(og.counts_under_criterion_2(result, self.record(scope=""))[0])
        path = self.record()
        self.assertTrue(og.counts_under_criterion_2(result, path)[0])
        self.assertTrue(og.counts_under_criterion_2({**result, "verdict": "pass with 1 owner-asserted claims and 1 accepted omission"}, path)[0])
        self.assertFalse(og.counts_under_criterion_2({**result, "verdict": "pass"}, path)[0])

    def test_coverage_evidence_must_be_in_the_result(self):
        result = {**self.qualified(), "verdict": "pass with 2 owner-asserted claims and 1 accepted omission"}
        path = self.record()
        self.assertTrue(og.counts_under_criterion_2(result, path)[0])
        ok, why = og.counts_under_criterion_2({**result, "decisions_sha256": None}, path)
        self.assertFalse(ok)
        self.assertIn("omissions-decided.json", why)
        self.assertFalse(og.counts_under_criterion_2({**result, "coverage_complete": False}, path)[0])
        self.assertFalse(og.counts_under_criterion_2({**result, "provisional": True}, path)[0])
        self.assertFalse(og.counts_under_criterion_2(result, self.record(counts={
            "verdicts": ["pass with N owner-asserted claims and N accepted omissions"], "coverage_evidence": ["a hunch"]}))[0])
        both = self.record(counts={"verdicts": ["pass with N owner-asserted claims and N accepted omissions"],
                                   "coverage_evidence": ["model-coverage-audit", "segment-mapping"]})
        self.assertTrue(og.counts_under_criterion_2(result, both)[0])
        self.assertFalse(og.counts_under_criterion_2({**result, "model_coverage_complete": False}, both)[0])


class Integration(Case):
    def test_review_video_uses_gate_and_records_ledger_hash_and_commit(self):
        import json as j
        summary = ("## [00:00:01] P\n- Có thể hỗ trợ sức khỏe.\n- Không phải lúc nào cũng đúng.\n")
        transcript = "[00:00:01] Có thể hỗ trợ sức khỏe.\n[00:00:02] Điều khác hẳn.\n"
        self.put(summary, transcript, entries=[{
            **entry(anchor="Không phải lúc nào cũng đúng.", occurrence=None, transcript_ref="00:00:01-00:00:03",
                    approval={"approved_by": "owner", "approved_at": NOW, "summary_sha256": sha(summary)})}])
        (self.dir / "metadata.json").write_text(j.dumps({"video_id": "v"}))

        def client(prompt):
            body = {"claims": [{"id": "c001", "quote": "Có thể hỗ trợ sức khỏe.", "status": "in_slice", "supported": True,
                                "attributed": True, "qualifications_preserved": True, "contradicts": False, "finding": ""},
                               {"id": "c002", "status": "in_slice", "supported": False, "attributed": True,
                                "qualifications_preserved": True, "contradicts": False, "finding": "no support",
                                "quote": "Điều khác hẳn."}],
                    "concerns": [], "omitted_topics": []}
            return j.dumps(body, ensure_ascii=False)

        result = review_summaries.review_video(self.dir, client, sleep=lambda s: None,
                                               contradiction_checker=Checker())
        self.assertEqual(result["verdict"], "pass with 1 owner-asserted claims")
        gate = result["owner_gate"]
        self.assertEqual(gate["ledger_sha256"], og.sha256_bytes((self.dir / og.LEDGER_NAME).read_bytes()))
        self.assertTrue(gate["git_commit"])
        self.assertFalse(queue_state.publishable(self.dir))


# ---------------------------------------------------------------- review 2026-11-28 fixes

def ent(summary, **over):
    """A ledger entry whose approval is bound to `summary`."""
    return entry(approval={"approved_by": "owner", "approved_at": NOW, "summary_sha256": sha(summary)}, **over)


def seg_of(transcript, *ids):
    inv = og.segment_inventory(transcript)
    return {i: inv[i]["sha256"] for i in ids}


def review_of(quote, ts, text=ASSERTED, when="2026-11-28T10:00:00Z", summary=SUMMARY, transcript=TRANSCRIPT):
    return {"evidence": [{"quote": quote, "timestamp": ts}],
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
        approval = {"approved_by": "owner", "approved_at": "2026-11-27", "summary_sha256": sha(SUMMARY)}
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
        for name, review in {"other quote": review_of("đoạn khác bị bỏ sót", "00:03:10"),
                             "other timestamp": review_of("đoạn bị bỏ sót", "00:03:10")}.items():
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
        found = {"c003": [{"contradicts": True, "quote": "đoạn khác bị bỏ sót", "timestamp": "00:03:10",
                           "finding": "đối lập"}]}
        self.put(entries=self.BOTH, decisions=[FULL_DECISION])
        g = self.gate(Checker(contradicts=False), ordinary=found)
        claim = {c["id"]: c for c in g["claims"]}["c003"]
        self.assertEqual(claim["status"], "fail")
        issue = claim["issues"][0]
        self.assertEqual((issue["quote"], issue["timestamp"], issue["source"]),
                         ("đoạn khác bị bỏ sót", "00:03:10", "ordinary-review"))
        reviewed = entry(contradiction_review=review_of("đoạn khác bị bỏ sót", "00:03:10"))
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
        review["evidence"][0]["quote"] = NFD("đoạn bị bỏ sót")  # the ledger may record either form
        self.put(transcript=tn, entries=[entry(id="a0", occurrence=1), entry(contradiction_review=review)],
                 decisions=[decision("d1", "00:02:00-00:04:00", segs=seg_of(tn, "seg-000120", "seg-000180"))])
        checker = Checker(contradicts={"a1"})
        g = self.gate(checker, transcript=tn)
        self.assertEqual(checker.calls[0][1], tn)  # the whole transcript, as stored
        self.assertEqual(g["binding"]["transcript_sha256"], sha(tn))
        rows = {r["claim_id"]: r for r in g["mapping"]}
        self.assertEqual(rows["c001"]["segments"], ["seg-000000"])  # NFC evidence quote found in the NFD transcript
        self.assertEqual(g["gaps"]["computed"], ["00:02:00-00:04:00"])
        self.assertEqual(g["verdict"], "pass with 2 owner-asserted claims and 1 accepted omission")
        self.assertEqual(og.segment_inventory(tn), og.segment_inventory(TRANSCRIPT))
        self.assertEqual(g["gaps"]["decided"][0]["content"][0], "[00:02:10] đoạn bị bỏ sót")


class CoverageRules(Case):
    """F7–F11, F13, F14."""

    def small(self, decisions=None, audit=AUDIT, entries=True):
        self.put(SMALL_S, SMALL_T, entries=[ent(SMALL_S, occurrence=None)] if entries else None, decisions=decisions)
        claims = fidelity.extract_claims(SMALL_S)
        rows = [{**c, "status": "pass" if c["id"] == "c001" else "fail", "issues": [],
                 "evidence": [{"chunk": 1, "timestamp": "00:00:10", "quote": "Câu A có chứng cứ"}] if c["id"] == "c001" else []}
                for c in agg(claims)]
        return og.evaluate(self.dir, SMALL_S.encode(), SMALL_T, claims, rows, [], audit, verdict, Checker(), None, "r", ROOT)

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
        self.put(SMALL_S, SMALL_T, entries=[ent(SMALL_S, occurrence=None)])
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
        self.put(s, t, entries=[ent(s, occurrence=None)],
                 decisions=[decision("d1", "00:00:00-00:01:00", segs=seg_of(t, "seg-000000"))])
        claims = fidelity.extract_claims(s)
        g = og.evaluate(self.dir, s.encode(), t, claims, agg(claims), [], AUDIT, verdict, Checker(), None, "r", ROOT)
        self.assertEqual(g["verdict"], "pass with 1 owner-asserted claims and 1 accepted omission")
        self.assertEqual(og.evaluate(self.dir, s.encode(), t, claims, agg(claims), [], {"coverage_complete": False, "omissions": []},
                                     verdict, Checker(), None, "r", ROOT)["verdict"], "fail")
        material = [{"severity": "material", "finding": "x", "quote": "", "timestamp": None}]
        self.assertEqual(og.evaluate(self.dir, s.encode(), t, claims, agg(claims), material, AUDIT, verdict,
                                     Checker(), None, "r", ROOT)["verdict"], "fail")

    def test_verdict_names_claims_and_distinct_omitted_ranges(self):
        a = decision("d1", "00:02:00-00:03:00", segs=seg_hashes("seg-000120"))
        b = decision("d2", "00:03:00-00:04:00", segs=seg_hashes("seg-000180"))
        self.put(entries=[entry(), entry(id="a0", occurrence=1)], decisions=[a, b])
        g = self.gate()
        self.assertEqual(len(g["gaps"]["decided"]), 2)  # two decision-gap pairs ...
        self.assertEqual(g["gaps"]["accepted_ranges"], ["00:02:00-00:04:00"])  # ... one omitted range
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
        self.assertEqual(rows[0]["segments"], ["seg-000000", "seg-000060"])  # half-open reading would miss seg-000060
        self.assertEqual(og._evidence_interval("00:01:00"), (60, 61))

    def test_decision_evidence_is_tied_to_its_range(self):
        cases = {"omits a segment": seg_hashes("seg-000120"),
                 "cites a segment outside": seg_hashes("seg-000120", "seg-000180", "seg-000000")}
        for name, segs in cases.items():
            with self.subTest(name):
                self.put(entries=[entry()], decisions=[decision("d1", "00:02:00-00:04:00", segs=segs)])
                err = self.blocked()
                self.assertEqual(err[0]["ref"], "d1")
                self.assertIn("evidence", err[0]["error"])
        self.put(entries=[entry()], decisions=[decision("d1", "00:10:00-00:11:00", segs=seg_hashes("seg-000120"))])
        self.assertIn("no transcript segment", self.blocked()[0]["error"])

    def test_decided_gaps_show_their_content(self):
        self.put(entries=[entry(), entry(id="a0", occurrence=1)], decisions=[FULL_DECISION])
        g = self.gate()
        self.assertEqual(g["gaps"]["decided"][0]["content"], ["[00:02:10] đoạn bị bỏ sót", "[00:03:10] đoạn khác bị bỏ sót"])
        self.assertEqual(g["gaps"]["content"]["00:02:00-00:04:00"], g["gaps"]["decided"][0]["content"])
        self.assertIn({"kind": "accepted-omission", "decision": "d1", "range": ["00:02:00-00:04:00"]}, g["caveats"])

    def covered_rows(self):
        """Evidence that also covers the two formerly omitted segments, as if the summary now said it."""
        claims = fidelity.extract_claims(SUMMARY)
        rows = agg(claims)
        for row in rows:
            if "Câu C" in row["claim"]:
                row["evidence"] += [{"chunk": 1, "timestamp": "00:02:10", "quote": "đoạn bị bỏ sót"},
                                    {"chunk": 1, "timestamp": "00:03:10", "quote": "đoạn khác bị bỏ sót"}]
        return rows

    def test_later_covered_gap_leaves_unused_decision_that_does_not_block(self):
        both = [entry(), entry(id="a0", occurrence=1)]
        for disposition in ("to-add", "accepted-omitted"):
            with self.subTest(disposition):
                d = decision("d1", "00:02:00-00:04:00", disposition, segs=seg_hashes("seg-000120", "seg-000180"))
                self.put(entries=both, decisions=[d])
                self.assertEqual(self.gate()["gaps"]["unused_decisions"], [])  # gap still open: decision applies
                g = self.gate(aggregated=self.covered_rows())  # decisions file untouched
                self.assertTrue(g["coverage_complete"])
                self.assertTrue(g["verdict"].startswith("pass"), g["verdict"])
                self.assertEqual(g["gaps"]["unused_decisions"], ["d1"])
                self.assertIn({"kind": "unused-decision", "decision": "d1"}, g["caveats"])

    def test_stale_decisions_block_used_or_unused(self):
        both = [entry(), entry(id="a0", occurrence=1)]
        stale = decision("d2", "00:00:00-00:01:00", segs={"seg-000000": "0" * 64})  # no gap there, evidence changed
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
        unused = decision("d2", "00:00:00-00:01:00", segs=seg_hashes("seg-000000"))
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
        stripped = [{**r, "evidence": [], "status": "pass"} for r in agg(claims)]  # a fresh run that found nothing
        g = self.gate(baseline=first["record"], aggregated=stripped)
        self.assertEqual(g["gaps"]["computed"], first["gaps"]["computed"])  # unchanged claims kept their baseline mapping
        self.assertEqual(g["delta"]["mapping"]["recomputed"], [])
        self.assertEqual(g["delta"]["reused_claims"], len(claims))
        self.assertTrue(all(row["reused"] for row in g["mapping"]))
        full = self.gate(aggregated=stripped)  # without a baseline nothing is reused
        self.assertEqual(full["gaps"]["computed"], ["00:00:00-00:04:00"])

    def test_tampered_baseline_mapping_is_recomputed(self):
        first = self.base()
        record = copy.deepcopy(first["record"])
        row = next(r for r in record["claims"] if r["mapping"]["evidence"])
        row["mapping"]["evidence"][0]["quote"] = "câu bịa đặt"
        row["mapping"]["segments"] = ["seg-000180"]
        g = self.gate(baseline=record)
        self.assertEqual(len(g["delta"]["mapping"]["recomputed"]), 1)
        self.assertEqual(g["gaps"], first["gaps"])

    def test_cached_contradiction_outcomes_are_verified_before_reuse(self):
        first = self.base()
        forged = {
            "bad evidence": lambda o: o.update(contradicts=True, evidence=[{"quote": "câu bịa", "timestamp": "00:00:10"}]),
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
                            "segment size": lambda: mock.patch.object(og, "SEGMENT_SECONDS", 30),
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
            return "Kết quả:\n" + body + "\nxong"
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
        checker, _ = self.reply('{"contradicts": true, "evidence": [{"quote": "đoạn bị bỏ sót", "timestamp": "00:02:10"}]}')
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
        self.put(summary, PT, entries=[ent(summary, anchor="Không phải lúc nào cũng đúng.", occurrence=None,
                                           transcript_ref="00:00:01-00:00:03")])
        (self.dir / "metadata.json").write_text(json.dumps({"video_id": "v"}))

    def run_review(self, **kw):
        return review_summaries.review_video(self.dir, self.client, sleep=lambda s: None,
                                             contradiction_checker=Checker(), **kw)

    def test_deltas_then_one_final_full_run_then_skips(self):
        self.ledger(PS1)
        first = self.run_review()
        self.assertFalse(first["owner_gate"]["provisional"])  # nothing to reuse yet: a full run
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
        self.assertIsNotNone(review_summaries.gate_review_current(self.dir, client))
        ledger = json.loads((self.dir / og.LEDGER_NAME).read_text(encoding="utf-8"))
        ledger["entries"][0]["rationale"]["text"] = "owner changed his mind"
        (self.dir / og.LEDGER_NAME).write_text(json.dumps(ledger), encoding="utf-8")
        self.assertIsNone(review_summaries.gate_review_current(self.dir, client))
        self.ledger(PS1)
        self.assertIsNone(review_summaries.gate_review_current(self.dir, client, 30, 0))  # other review rules

    def test_batch_runner_skips_an_up_to_date_gate_review(self):
        videos = self.dir / "videos"
        self.dir = videos / "2026-11-27-v"
        self.dir.mkdir(parents=True)
        self.ledger(PS1)
        with mock.patch.object(review_summaries.owner_gate, "ModelContradictionChecker", lambda ask: Checker()):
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


if __name__ == "__main__":
    unittest.main()
