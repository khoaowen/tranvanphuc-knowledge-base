import copy
import json
import sys
import tempfile
import unicodedata
import unittest
from pathlib import Path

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
        self.calls, self.contradicts, self.scope = [], contradicts, scope

    def check(self, claim_text, transcript_text, entry):
        self.calls.append((claim_text, transcript_text))
        return {"contradicts": self.contradicts, "scope": self.scope,
                "evidence": [{"quote": "đoạn bị bỏ sót", "timestamp": "00:02:10"}] if self.contradicts else [],
                "transcript_sha256": og.sha256_bytes(transcript_text.encode())}


def verdict(claims, concerns, complete):
    return review_summaries.determine_verdict(claims, concerns, complete)


def sha(text):
    return og.sha256_bytes(text.encode("utf-8"))


def entry(**over):
    base = {"id": "a1", "anchor": NFD(ASSERTED), "occurrence": 2,
            "rationale": {"basis": "audio-confirmed", "text": "owner listened"},
            "approval": {"approved_by": "owner", "approved_at": "2026-11-27T09:30:00Z"},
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

    def gate(self, checker=None, baseline=None, summary=SUMMARY, transcript=TRANSCRIPT):
        claims = fidelity.extract_claims(summary)
        return og.evaluate(self.dir, summary.encode(), transcript, claims, agg(claims), [], verdict,
                           checker or Checker(), baseline, "rules-1", ROOT)

    def blocked(self, **kw):
        with self.assertRaises(og.OwnerGateError) as ctx:
            self.gate(**kw)
        return ctx.exception.errors


class LedgerAndAssertion(Case):
    def test_valid_annotation_is_owner_asserted_and_qualified(self):
        self.put(entries=[entry(), entry(id="a0", occurrence=1)], decisions=[FULL_DECISION])
        g = self.gate(Checker())
        self.assertEqual(g["verdict"], "pass with 2 owner-asserted claims")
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
        g = og.evaluate(self.dir, SUMMARY.encode(), TRANSCRIPT, claims, bare, [], verdict, Checker(), None, "r", ROOT)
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
        g = og.evaluate(self.dir, SUMMARY.encode(), TRANSCRIPT, claims, passing, [], verdict, Checker(), None, "r", ROOT)
        self.assertEqual(g["verdict"], "pass with 1 accepted omissions")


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
        approved = entry(approval={"approved_by": "owner", "approved_at": "2026-11-28T09:30:00Z"})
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
        self.put(transcript=other, entries=[entry()], decisions=[FULL_DECISION])
        plan = og.plan_delta(first["record"], {**first["record"], "transcript_sha256": sha(other)})
        self.assertEqual(plan["reuse_blocked"], "stale transcript hash")
        self.assertEqual(plan["reused_claims"], 0)

    def test_full_confirmation_binds_inputs_and_reports_disagreement(self):
        first = self.base()
        delta = self.gate(baseline=first["record"])
        full = self.gate()
        ok = og.confirm_full(delta, full)
        self.assertTrue(ok["unresolved"][0]["field"] == "verdict")  # provisional vs full verdict differ by label
        self.assertFalse(ok["confirmed"])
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
    def test_absent_amendment_refuses(self):
        ok, why = og.counts_under_criterion_2({"verdict": "pass with 2 owner-asserted claims"}, self.dir / og.AMENDMENT_NAME)
        self.assertFalse(ok)
        self.assertIn("criterion 2 is unchanged", why)

    def test_incomplete_amendment_refuses_and_complete_counts(self):
        path = self.dir / og.AMENDMENT_NAME
        record = {"recorded_by": "owner", "recorded_at": "2026-12-01", "scope": "run 8 only",
                  "counts": {"verdicts": ["pass with N owner-asserted claims"], "coverage_evidence": ["omissions-decided.json"]}}
        path.write_text(json.dumps({**record, "scope": ""}))
        self.assertFalse(og.counts_under_criterion_2({"verdict": "pass with 2 owner-asserted claims"}, path)[0])
        path.write_text(json.dumps(record))
        self.assertTrue(og.counts_under_criterion_2({"verdict": "pass with 2 owner-asserted claims"}, path)[0])
        self.assertFalse(og.counts_under_criterion_2({"verdict": "pass"}, path)[0])


class Integration(Case):
    def test_review_video_uses_gate_and_records_ledger_hash_and_commit(self):
        import json as j
        summary = ("## [00:00:01] P\n- Có thể hỗ trợ sức khỏe.\n- Không phải lúc nào cũng đúng.\n")
        transcript = "[00:00:01] Có thể hỗ trợ sức khỏe.\n[00:00:02] Điều khác hẳn.\n"
        self.put(summary, transcript, entries=[{
            **entry(anchor="Không phải lúc nào cũng đúng.", occurrence=None, transcript_ref="00:00:01-00:00:03")}])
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


if __name__ == "__main__":
    unittest.main()
