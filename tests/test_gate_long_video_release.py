"""Story 3.21: the owner releases a video over 2 hours from one provisional pass, with a signed coverage sample and a
record that names every open item. Synthetic text only, no model calls: the provisional result comes from
og.evaluate with stubbed contradiction findings, and every release goes through queue_state."""
import copy
import json
import socket
import subprocess
import sys
import unittest
import urllib.request
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))
import owner_gate as og  # noqa: E402
import queue_state  # noqa: E402
import test_gate_contradiction_review as tgc  # noqa: E402
import test_owner_gate as tog  # noqa: E402
from test_gate_contradiction_review import ON_X, OTHER, REASON, S, X  # noqa: E402

WHY_NOT = "câu này chỉ nhắc lại lời dẫn, không nói ngược với tóm tắt"
SIDE_STORY = {"topic": "chuyện bên lề", "quote": "lời dẫn sau", "timestamp": "00:02:00"}
PROVISIONAL_PASS = "provisional pass with 2 owner-asserted claims and 2 accepted omissions"
LABEL = "released by owner on a provisional pass"


class Checker(tgc.Stub):
    """The contradiction check: `found` quotes say yes, `dismissed` quotes say no, each by ledger entry."""

    def __init__(self, found=None, dismissed=None):
        super().__init__(found)
        self.dismissed = dismissed or {}

    def check(self, claim_text, transcript_text, entry):
        outcome = super().check(claim_text, transcript_text, entry)
        no = [{"quote": q, "timestamp": t, "reason": WHY_NOT, "contradicts_claim": False}
              for q, t in self.dismissed.get(entry["id"], [])]
        return {**outcome, "evidence": outcome["evidence"] + no}


def omission_audit(*omissions):
    return {"coverage_complete": not omissions, "omissions": list(omissions), "candidates_seen": len(omissions)}


def copied(gate):
    """What the owner copies from review.md into the record, field by field (docs/review-summaries.md)."""
    return {
        "owner_asserted": [{"claim_id": r["claim_id"], "ledger_ref": r["ledger_ref"]} for r in gate["owner_asserted"]],
        "overridden_findings": [{"claim_id": r["claim_id"], "ledger_ref": r["ledger_ref"], "quote": e["quote"],
                                 "timestamp": e["timestamp"], **{k: e[k] for k in ("finding", "reason") if k in e}}
                                for r in gate["overrides"] for e in r["evidence"]],
        "dismissed_quotes": [{k: r[k] for k in og.DISMISSED_KEYS} for r in gate["dismissed_quotes"]],
        "accepted_omissions": (
            [{"kind": "captions", "decision": d["decision"], "disposition": d["disposition"], "range": d["range"],
              "rationale": d["rationale"]} for d in gate["gaps"]["decided"]]
            + [{"kind": "model-decision", "decision": d["decision"], "disposition": d["disposition"],
                "range": d["range"], "rationale": d["reason"]}
               for d in gate["model_decisions"]["decisions"] if d["state"] == "accepted"]
            + [{"kind": "reported-omission", "topic": o["topic"], "quote": o["quote"], "timestamp": o["timestamp"]}
               for o in gate["model_decisions"]["accepted_omissions"]])}


class Route(tgc.Case):
    """A video with a 7201 s last caption: one reviewed contradiction, one dismissed quote, two caption decisions, one
    accepted model omission that the audit reported. Every test starts from a video that the route releases."""

    PAD = [7201]

    def setUp(self):
        super().setUp()
        self.transcript = tgc.T + "".join(tog.caption_at(s) for s in self.PAD)
        self.gate = None

    def video(self, found=(ON_X,), audit=None, checker=None, decisions=None):
        """The files, a provisional result stored in review.md, a signed sample and a full record."""
        long = self.transcript
        model = {"id": "m1", "kind": og.MODEL_KIND, "range": "00:02:00-00:02:01", "disposition": "accepted-omitted",
                 "source": "owner", "rationale": "a side story", "date": "2026-12-16",
                 "evidence": {"segments": {"cap-000120": og.segment_inventory(long)["cap-000120"]["sha256"]}}}
        decisions = decisions or [self.decision("d1", "00:01:00-00:05:01"), model,
                                  *(self.decision(f"pad-{s}", og.fmt([(s, s + 1)])[0]) for s in self.PAD)]
        self.setup_video(tgc.review(transcript=long), transcript=long, decisions=decisions)
        self.gate = self.run_gate(audit=audit or omission_audit(SIDE_STORY),
                                  checker=checker or Checker({"a1": list(found)}, {"a2": [OTHER]}))
        self.store(self.gate)
        self.sign()
        self.record()
        return self.gate

    def sign(self, **over):
        (self.dir / og.SAMPLE_NAME).write_text(json.dumps(tog.sample_review_for(S, self.transcript, **over)),
                                               encoding="utf-8")

    def record(self, **over):
        row = {"route": queue_state.PROVISIONAL_ROUTE, "recorded_by": "owner", "recorded_at": "2027-01-06",
               "verdict": self.gate["verdict"],
               **og.input_hashes(self.dir, (self.dir / "summary.md").read_bytes(),
                                 (self.dir / "transcript.md").read_bytes()), **copied(self.gate)}
        row.update(over)
        (self.dir / "owner-release.json").write_text(json.dumps({k: v for k, v in row.items() if v != "ABSENT"}),
                                                     encoding="utf-8")

    def edit_record(self, change):
        path = self.dir / "owner-release.json"
        record = json.loads(path.read_text(encoding="utf-8"))
        change(record)
        path.write_text(json.dumps(record), encoding="utf-8")

    def edit_review(self, change):
        path = self.dir / "review.md"
        review = json.loads(path.read_text(encoding="utf-8"))
        change(review)
        path.write_text(json.dumps(review, ensure_ascii=False), encoding="utf-8")

    def released(self):
        result = queue_state.provisional_release_publishable(self.dir)
        self.assertEqual(queue_state.publishable(self.dir), result)  # the only route to publication here
        self.assertEqual(queue_state.release_publishable(self.dir), False)  # never the confirmed-pair path
        return result

    def assert_blocked(self, what, change=None, record=None, review=None):
        """The video is released; after `change` (or an edit of the record or of review.md) it is not."""
        self.assertTrue(self.released(), what)
        (change or (lambda: None))()
        if record:
            self.edit_record(record)
        if review:
            self.edit_review(review)
        self.assertFalse(self.released(), what)


class Released(Route):
    maxDiff = None

    """R1 and R7, and the hand check of the open items."""

    def test_r1_a_long_video_with_a_provisional_pass_a_sample_and_a_full_record_is_publishable(self):
        gate = self.video()
        self.assertEqual(gate["verdict"], PROVISIONAL_PASS)
        self.assertTrue(og.is_long_video((self.dir / "transcript.md").read_bytes()))
        self.assertEqual((gate["provisional"], gate["final"]), (True, False))
        self.assertIsNone(gate.get("confirmation"))  # no confirmed final pair
        self.assertTrue(self.released())

    def test_r7_the_release_reads_released_by_owner_on_a_provisional_pass(self):
        self.video()
        basis = queue_state.publication_basis(self.dir)
        self.assertEqual(basis, LABEL)
        self.assertEqual(basis, queue_state.BASIS_PROVISIONAL_RELEASE)
        self.assertNotIn("confirmed", basis)
        self.assertNotEqual(basis, queue_state.BASIS_PASS)
        self.assertNotEqual(basis, queue_state.BASIS_CONFIRMED_RELEASE)

    def test_the_open_items_match_a_list_made_by_hand_from_the_fixture(self):
        gate = self.video()
        by_hand = {
            "owner_asserted": [{"claim_id": "c002", "ledger_ref": "a1"}, {"claim_id": "c003", "ledger_ref": "a2"}],
            "overridden_findings": [{"claim_id": "c002", "ledger_ref": "a1", "quote": X, "timestamp": "00:01:20",
                                     "reason": REASON}],
            "dismissed_quotes": [{"claim_id": "c003", "ledger_ref": "a2", "quote": "lời dẫn sau",
                                  "timestamp": "00:02:00", "reason": WHY_NOT}],
            "accepted_omissions": [
                {"kind": "captions", "decision": "d1", "disposition": "accepted-omitted",
                 "range": ["00:01:00-00:05:01"], "rationale": "off topic"},
                {"kind": "captions", "decision": "pad-7201", "disposition": "accepted-omitted",
                 "range": ["02:00:01-02:00:02"], "rationale": "off topic"},
                {"kind": "model-decision", "decision": "m1", "disposition": "accepted-omitted",
                 "range": "00:02:00-00:02:01", "rationale": "a side story"},
                {"kind": "reported-omission", "topic": "chuyện bên lề", "quote": "lời dẫn sau",
                 "timestamp": "00:02:00"}]}
        items = og.open_items(gate, gate["claims"])
        self.assertEqual({k: sorted(v, key=json.dumps) for k, v in items.items()},
                         {k: sorted(v, key=json.dumps) for k, v in by_hand.items()})
        self.record(**by_hand)  # a record written entirely by hand releases the video
        self.assertTrue(self.released())

    def test_every_kind_of_open_item_is_listed_once_per_item(self):
        gate = self.video()
        items = og.open_items(gate, gate["claims"])
        self.assertEqual({k: len(v) for k, v in items.items()},
                         {"owner_asserted": 2, "overridden_findings": 1, "dismissed_quotes": 1, "accepted_omissions": 4})
        self.assertEqual(og.open_items(gate, []), items)  # the carried copies add no second row

    def test_r4_a_finding_or_quote_that_only_a_caveat_carries_must_still_be_named(self):
        self.video()
        over = {"kind": "overridden-contradiction", "claim_id": "c003", "ledger_ref": "a2",
                "evidence": [{"quote": "lời dẫn sau", "timestamp": "00:02:00", "reason": "một lý do khác"}]}
        dismissed = {"kind": "dismissed-quote", "claim_id": "c002", "ledger_ref": "a1", "quote": X,
                     "timestamp": "00:01:20", "reason": "một lý do bị bỏ"}
        for name, row, key in (("overridden", over, "overridden_findings"), ("dismissed", dismissed, "dismissed_quotes")):
            with self.subTest(name):
                self.video()
                self.assert_blocked(name, review=lambda r, row=row: r["owner_gate"]["caveats"].append(row))
                gate = json.loads((self.dir / "review.md").read_text(encoding="utf-8"))["owner_gate"]
                named = og.open_items(gate, [])[key]
                self.assertEqual(len(named), 2)  # the caveat's row is one more than the record names
                self.record(**og.open_items(gate, []))
                self.assertTrue(self.released())

    def test_a_video_with_nothing_to_name_needs_only_the_empty_lists(self):
        self.video(checker=Checker(), audit=omission_audit(), decisions=[
            self.decision("d1", "00:01:00-00:05:01"), *(self.decision(f"pad-{s}", og.fmt([(s, s + 1)])[0])
                                                        for s in self.PAD)])
        self.assertTrue(self.gate["verdict"].startswith("provisional pass with 2 owner-asserted claims and 2 accepted"))
        self.assertTrue(self.released())
        self.edit_record(lambda r: [r.pop(k) for k in ("overridden_findings", "dismissed_quotes")])
        self.assertTrue(self.released())  # a list that is empty may be left out


class ShortVideo(Route):
    """R2."""

    PAD = [7200]

    def test_r2_a_video_of_exactly_two_hours_is_not_released_on_this_route(self):
        self.video()
        self.assertFalse(og.is_long_video((self.dir / "transcript.md").read_bytes()))
        self.assertFalse(self.released())
        self.assertIsNone(queue_state.publication_basis(self.dir))

    def test_r2_one_second_more_and_the_same_record_releases(self):
        self.PAD = [7201]
        self.transcript = tgc.T + "".join(tog.caption_at(s) for s in self.PAD)
        self.video()
        self.assertTrue(self.released())


class Sample(Route):
    """The route needs the 3.18 sample review and never replaces it."""

    def test_no_sample_no_release(self):
        self.video()
        self.assert_blocked("no sample", change=lambda: (self.dir / og.SAMPLE_NAME).unlink())

    def test_an_invalid_sample_is_no_sample(self):
        self.video()
        partial = tog.sample_review_for(S, self.transcript)
        partial["windows"][0]["result"] = ""
        missed = tog.sample_review_for(S, self.transcript)
        missed["windows"][0]["result"] = og.SAMPLE_MISSED
        for name, review in {"partial": partial, "a miss": missed,
                             "another summary": tog.sample_review_for(S, self.transcript, summary_sha256="0" * 64),
                             "unsigned": tog.sample_review_for(S, self.transcript, recorded_by=""),
                             "edited": tog.sample_review_for(S, self.transcript, windows=[])}.items():
            with self.subTest(name):
                self.sign()
                self.assertTrue(self.released())
                (self.dir / og.SAMPLE_NAME).write_text(json.dumps(review), encoding="utf-8")
                self.assertFalse(self.released())

    def test_a_record_cannot_stand_in_for_the_sample(self):
        self.video()
        (self.dir / og.SAMPLE_NAME).unlink()
        review = tog.sample_review_for(S, self.transcript)
        self.record(sample_review=review, **review)
        self.assertFalse(self.released())


class Failures(Route):
    """R3: a failing claim, a concern or an undecided omission of the provisional result blocks, whatever else holds."""

    def test_r3_an_unreviewed_contradiction_fails_a_claim_and_blocks(self):
        gate = self.video(found=(ON_X, OTHER))
        self.assertTrue(gate["verdict"].startswith("provisional fail"), gate["verdict"])
        self.assertFalse(self.released())
        self.assertIsNone(queue_state.publication_basis(self.dir))

    def test_r3_an_undecided_omission_blocks(self):
        gate = self.video(audit=omission_audit(SIDE_STORY, {"topic": "khác", "quote": "bảy tám", "timestamp": "00:00:10"}))
        self.assertTrue(gate["verdict"].startswith("provisional fail"), gate["verdict"])
        self.assertFalse(gate["model_omissions_needed"] == [])
        self.assertFalse(self.released())

    def test_r3_a_result_edited_to_read_pass_still_blocks_on_its_own_fields(self):
        self.video()

        def fail_claim(review):
            review["claims"][0].update(status="fail", issues=[{"finding": "x"}])
        cases = {
            "a failing claim": lambda r: fail_claim(r),
            "a flagged claim": lambda r: r["claims"][0].update(status="flag"),
            "a failing claim in both copies of the result": lambda r: [
                x.update(status="fail") for x in (r["claims"][0], r["owner_gate"]["claims"][0])],
            "a claim without evidence": lambda r: r["claims"][0].update(evidence=[]),
            "an unverbatim quote": lambda r: r["claims"][0]["evidence"][0].update(quote="không có trong bản ghi"),
            "a minor concern in the review": lambda r: r.update(concerns=[{"severity": "minor", "finding": "x"}]),
            "a material concern in the gate": lambda r: r["owner_gate"].update(concerns=[{"severity": "material"}]),
            "a minor concern in the gate": lambda r: r["owner_gate"].update(concerns=[{"severity": "minor"}]),
            "no concerns list": lambda r: r.pop("concerns"),
            "an undecided omission": lambda r: r["owner_gate"].update(model_omissions_needed=[SIDE_STORY]),
            "an open omission": lambda r: r["owner_gate"].update(model_omissions_open=[SIDE_STORY]),
            "no list of needed omissions": lambda r: r["owner_gate"].pop("model_omissions_needed"),
            "a pending caption": lambda r: r["owner_gate"]["gaps"].update(pending=["00:00:50-00:00:51"]),
            "a changed-evidence decision": lambda r: r["owner_gate"]["gaps"].update(changed_evidence=[{"decision": "d1"}]),
            "conflicting decisions": lambda r: r["owner_gate"]["gaps"].update(conflicts=[{"decisions": ["d1", "d2"]}]),
            "a binding to-add": lambda r: r["owner_gate"]["gaps"].update(to_add=[{"decision": "d1"}]),
            "a model to-add": lambda r: r["owner_gate"]["model_decisions"].update(to_add=["00:02:00-00:02:01"]),
            "a model decision on changed evidence": lambda r: r["owner_gate"]["model_decisions"].update(
                changed_evidence=[{"decision": "m1"}]),
            "an owner decision needed": lambda r: r["owner_gate"].update(owner_decisions_needed=[{"claim_id": "c002"}]),
            "an unreviewed contradiction": lambda r: r["owner_gate"].update(contradictions=[{"claim_id": "c002"}]),
            "incomplete coverage": lambda r: r["owner_gate"].update(coverage_complete=False),
            "incomplete review coverage": lambda r: r.update(coverage_complete=False),
            "an unresolved list": lambda r: r["owner_gate"].update(unresolved=[{"field": "verdict"}]),
        }
        for name, change in cases.items():
            with self.subTest(name):
                self.video()
                self.assert_blocked(name, review=change)

    def test_r3_a_verdict_that_is_not_a_provisional_pass_never_releases(self):
        self.video()
        for verdict in ("provisional fail", "provisional flag", "pass with 2 owner-asserted claims and 3 accepted omissions",
                        "unconfirmed", "unresolved", "provisional pass with everything", "provisional  pass", "provisional"):
            with self.subTest(verdict):
                self.video()
                self.edit_review(lambda r: (r.update(verdict=verdict), r["owner_gate"].update(verdict=verdict)))
                self.record(verdict=verdict)
                self.assertFalse(self.released())

    def test_the_result_must_be_provisional_and_under_the_current_rules(self):
        cases = {"marked final": lambda r: r["owner_gate"].update(final=True),
                 "not marked provisional": lambda r: r["owner_gate"].update(provisional=False),
                 "no provisional flag": lambda r: r["owner_gate"].pop("provisional"),
                 "old rules version": lambda r: r["owner_gate"].update(rules_version="owner-gate-3"),
                 "no rules version": lambda r: r["owner_gate"].pop("rules_version"),
                 "no rules hash": lambda r: r["owner_gate"]["record"].pop("rules_hash"),
                 "review verdict differs": lambda r: r.update(verdict="provisional pass"),
                 "gate claims differ from the review": lambda r: r["owner_gate"]["claims"][0].update(status="flag"),
                 "no owner_gate block": lambda r: r.pop("owner_gate")}
        for name, change in cases.items():
            with self.subTest(name):
                self.video()
                self.assert_blocked(name, review=change)


class OpenItems(Route):
    """R4: the record names every owner-asserted claim, overridden finding, dismissed quote and accepted omission."""

    def test_r4_a_record_that_drops_repeats_rewords_or_adds_an_item_does_not_release(self):
        self.video()
        for name in ("owner_asserted", "overridden_findings", "dismissed_quotes", "accepted_omissions"):
            listed = json.loads((self.dir / "owner-release.json").read_text(encoding="utf-8"))[name]
            for label, change in {
                    "dropped": lambda rows: rows.pop(),
                    "dropped first": lambda rows: rows.pop(0),
                    "repeated": lambda rows: rows.append(copy.deepcopy(rows[0])),
                    "emptied": lambda rows: rows.clear(),
                    "an extra row": lambda rows: rows.append({**rows[0], "claim_id": "c999", "decision": "d999",
                                                              "quote": "thêm", "topic": "thêm"}),
                    "not a list": lambda rows: None}.items():
                with self.subTest(f"{name} {label}"):
                    self.video()
                    if label == "not a list":
                        self.edit_record(lambda r: r.update({name: {"claim_id": "c002"}}))
                    else:
                        self.edit_record(lambda r: change(r[name]))
                    self.assertFalse(self.released())
            self.assertTrue(listed)

    def test_r4_a_reworded_field_of_any_item_does_not_release(self):
        self.video()
        record = json.loads((self.dir / "owner-release.json").read_text(encoding="utf-8"))
        text_fields = {"owner_asserted": ("claim_id", "ledger_ref"),
                       "overridden_findings": ("claim_id", "ledger_ref", "quote", "timestamp", "reason"),
                       "dismissed_quotes": ("claim_id", "ledger_ref", "quote", "timestamp", "reason"),
                       "accepted_omissions": ("kind", "decision", "disposition", "range", "rationale", "topic", "quote",
                                              "timestamp")}
        for name, fields in text_fields.items():
            for index, row in enumerate(record[name]):
                for field in fields:
                    if field not in row:
                        continue
                    with self.subTest(f"{name}[{index}].{field}"):
                        self.video()

                        def reword(r):
                            value = r[name][index][field]
                            r[name][index][field] = [*value, "x"] if isinstance(value, list) else value + " "
                        self.edit_record(reword)
                        self.assertFalse(self.released())
                        self.edit_record(lambda r: r[name][index].pop(field))  # and a field left out
                        self.assertFalse(self.released())

    def test_r4_a_row_with_a_missing_key_or_the_wrong_kind_does_not_release(self):
        self.video()
        self.assertTrue(self.released())
        self.edit_record(lambda r: r["accepted_omissions"][0].update(kind="other"))
        self.assertFalse(self.released())
        self.video()
        self.edit_record(lambda r: r["accepted_omissions"].append("d1"))
        self.assertFalse(self.released())
        self.video()
        self.edit_record(lambda r: r.update(owner_asserted="ABSENT"))
        self.edit_record(lambda r: r.pop("owner_asserted"))
        self.assertFalse(self.released())

    def test_r4_a_partial_claim_must_be_marked_as_seen(self):
        self.video()
        ledger = json.loads((self.dir / og.LEDGER_NAME).read_text(encoding="utf-8"))
        ledger["entries"][1]["anchor"] = "Câu khác do chủ sở hữu"  # the anchor covers only part of the claim
        # The ledger is hash-bound, so rebuild the run on the changed ledger.
        (self.dir / og.LEDGER_NAME).write_text(json.dumps(ledger), encoding="utf-8")
        self.gate = self.run_gate(audit=omission_audit(SIDE_STORY), checker=Checker({"a1": [ON_X]}, {"a2": [OTHER]}))
        self.store(self.gate)
        self.record()
        self.assertTrue(any(r["partial"] for r in self.gate["owner_asserted"]))
        self.assertFalse(self.released())
        self.edit_record(lambda r: r["owner_asserted"][1].update(partial_seen=True))
        self.assertTrue(self.released())
        self.edit_record(lambda r: r["owner_asserted"][1].update(partial_seen="true"))
        self.assertFalse(self.released())


class Signature(Route):
    """R5 and the route marker."""

    def test_r5_a_record_without_the_owner_or_a_date_does_not_release(self):
        self.video()
        for name, over in {"no owner": {"recorded_by": "ABSENT"}, "not the owner": {"recorded_by": "builder"},
                           "empty owner": {"recorded_by": ""}, "no date": {"recorded_at": "ABSENT"},
                           "empty date": {"recorded_at": ""}, "null date": {"recorded_at": None},
                           "impossible date": {"recorded_at": "2027-02-30"},
                           "not a date": {"recorded_at": "6 January 2027"}}.items():
            with self.subTest(name):
                self.record(**over)
                self.assertFalse(self.released())
        self.record()
        self.assertTrue(self.released())

    def test_the_record_must_carry_the_route_and_the_result_s_exact_verdict(self):
        self.video()
        for name, over in {"no route": {"route": "ABSENT"}, "another route": {"route": "long-video"},
                           "route of the confirmed pair": {"route": "confirmed-pair"},
                           "another verdict": {"verdict": "provisional pass"}, "no verdict": {"verdict": "ABSENT"}}.items():
            with self.subTest(name):
                self.record(**over)
                self.assertFalse(self.released())

    def test_a_record_without_the_route_is_not_released_by_any_other_path(self):
        self.video()
        self.record(route="ABSENT")
        self.assertFalse(queue_state.release_publishable(self.dir))
        self.assertFalse(queue_state.publishable(self.dir))
        self.assertIsNone(queue_state.publication_basis(self.dir))


class StaleInputs(Route):
    """R6: a result bound to an older decisions file, ledger, summary or transcript does not release."""

    def test_r6_a_changed_decisions_file_or_ledger_after_the_run_blocks(self):
        self.video()
        path = self.dir / og.DECISIONS_NAME
        data = json.loads(path.read_text(encoding="utf-8"))
        data["decisions"][0]["rationale"] = "a later note"
        self.assert_blocked("decisions", change=lambda: path.write_text(json.dumps(data), encoding="utf-8"))
        self.video()
        ledger = self.dir / og.LEDGER_NAME
        self.assert_blocked("ledger", change=lambda: ledger.write_text(ledger.read_text(encoding="utf-8") + "\n",
                                                                       encoding="utf-8"))

    def test_r6_a_changed_summary_or_transcript_after_the_run_blocks_even_with_a_new_sample_and_record(self):
        self.video()
        (self.dir / "summary.md").write_text(S + "- Câu thêm.\n", encoding="utf-8")
        (self.dir / og.SAMPLE_NAME).write_text(json.dumps(tog.sample_review_for(S + "- Câu thêm.\n", self.transcript)),
                                               encoding="utf-8")
        self.record()  # hashes refreshed, the stored result still is the old one
        self.assertFalse(self.released())
        self.video()
        longer = self.transcript + tog.caption_at(7202)
        (self.dir / "transcript.md").write_text(longer, encoding="utf-8")
        (self.dir / og.SAMPLE_NAME).write_text(json.dumps(tog.sample_review_for(S, longer)), encoding="utf-8")
        self.record()
        self.assertFalse(self.released())

    def test_r6_a_result_whose_own_binding_is_older_than_the_files_blocks(self):
        for key in og.INPUT_KEYS:
            with self.subTest(key):
                self.video()
                self.assert_blocked(key, review=lambda r: r["owner_gate"]["binding"].update({key: "0" * 64}))

    def test_r6_a_record_bound_to_older_hashes_blocks(self):
        self.video()
        for key in og.INPUT_KEYS:
            with self.subTest(key):
                self.video()
                self.assert_blocked(key, record=lambda r: r.update({key: "0" * 64}))
        self.video()
        self.assert_blocked("no decisions hash", record=lambda r: r.pop("decisions_sha256"))

    def test_r6_the_review_must_be_of_the_current_summary(self):
        self.video()
        self.assert_blocked("review of another summary", review=lambda r: r.update(summary_sha256="0" * 64))


class NothingElseLoosened(Route):
    """R8 and R9."""

    def test_r8_a_provisional_result_is_not_released_without_the_route_and_the_plain_rules_stand(self):
        gate = self.video()
        self.assertIsNone(queue_state.current_review(self.dir))  # a provisional result is never a plain pass
        self.assertIsNone(queue_state.completed_review(self.dir))
        self.assertFalse(queue_state.release_publishable(self.dir))

    def test_r8_the_route_does_not_release_a_final_or_confirmed_result_as_provisional(self):
        self.video()
        first = self.gate
        final = self.run_gate(audit=omission_audit(SIDE_STORY), checker=Checker({"a1": [ON_X]}, {"a2": [OTHER]}),
                              final=True, previous=first)
        self.assertTrue(final["confirmation"]["confirmed"], final["confirmation"])
        self.store(final)
        self.gate = final
        self.record()
        self.assertFalse(queue_state.provisional_release_publishable(self.dir))  # a final result is not provisional
        self.assertTrue(queue_state.release_publishable(self.dir))  # the confirmed pair keeps its own rules
        self.assertEqual(queue_state.publication_basis(self.dir), queue_state.BASIS_CONFIRMED_RELEASE)  # never relabelled
        self.edit_record(lambda r: r.pop("route"))
        self.assertEqual(queue_state.publication_basis(self.dir), queue_state.BASIS_CONFIRMED_RELEASE)
        self.edit_record(lambda r: r.pop("dismissed_quotes"))  # the confirmed-pair rule about the lists is unchanged
        self.assertFalse(queue_state.publishable(self.dir))

    def test_r8_a_plain_pass_keeps_its_basis(self):
        import test_validate_summaries as tvs  # noqa: PLC0415
        case = tvs.Validate("test_published")
        case.setUp()
        self.addCleanup(case.tearDown)
        case.put()
        tvs.write_review(case.d)
        self.assertEqual(queue_state.publication_basis(case.d), queue_state.BASIS_PASS)

    def test_r9_checking_a_release_calls_no_model_and_opens_no_connection(self):
        self.video()
        trap = AssertionError("a release check must not run a program or reach the network")
        with mock.patch.object(subprocess, "run", side_effect=trap), mock.patch.object(subprocess, "Popen", side_effect=trap), \
                mock.patch.object(urllib.request, "urlopen", side_effect=trap), \
                mock.patch.object(socket.socket, "connect", side_effect=trap):
            self.assertTrue(queue_state.publishable(self.dir))
            self.assertEqual(queue_state.publication_basis(self.dir), LABEL)
        source = (ROOT / "scripts" / "queue_state.py").read_text(encoding="utf-8")
        for word in ("review_summaries", "review_batch", "summarize", "subprocess", "claude"):
            self.assertNotIn(f"import {word}", source)


if __name__ == "__main__":
    unittest.main()
