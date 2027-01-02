import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))
import draft_omissions  # noqa: E402
import owner_gate as og  # noqa: E402
import test_owner_gate as tog  # noqa: E402

TRANSCRIPT = ("[00:00:10] dùng được cho người lớn\n[00:00:40] nhưng không dùng cho trẻ em\n"
              "[00:00:41] hãy hỏi bác sĩ trước\n")


class DraftOmissions(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        (self.dir / "transcript.md").write_text(TRANSCRIPT, encoding="utf-8")
        self.write_review(["00:00:40-00:00:42"])

    def write_review(self, pending, transcript_sha=None):
        gate = {"binding": {"transcript_sha256": transcript_sha or og.sha256_bytes(TRANSCRIPT.encode("utf-8"))},
                "gaps": {"pending": pending}}
        (self.dir / "review.md").write_text(json.dumps({"owner_gate": gate}), encoding="utf-8")

    def test_writes_ids_hashes_and_text_with_every_decision_field_empty(self):
        code, message = draft_omissions.draft(self.dir)
        self.assertEqual(code, 0, message)
        data = json.loads((self.dir / og.DECISIONS_NAME).read_text(encoding="utf-8"))
        self.assertEqual(len(data["decisions"]), 1)
        d = data["decisions"][0]
        inv = og.segment_inventory(TRANSCRIPT)
        self.assertEqual(d["range"], "00:00:40-00:00:42")
        self.assertEqual(d["evidence"]["segments"], {"cap-000040": inv["cap-000040"]["sha256"],
                                                     "cap-000041": inv["cap-000041"]["sha256"]})
        self.assertEqual(d["captions"], ["[00:00:40] nhưng không dùng cho trẻ em", "[00:00:41] hãy hỏi bác sĩ trước"])
        for key in ("disposition", "source", "rationale", "date"):
            self.assertEqual(d[key], "", key)

    def test_every_drafted_entry_blocks_until_the_owner_fills_it_in(self):
        draft_omissions.draft(self.dir)
        data = json.loads((self.dir / og.DECISIONS_NAME).read_text(encoding="utf-8"))
        segments = og.segment_inventory(TRANSCRIPT)
        with self.assertRaises(og.OwnerGateError) as ctx:
            og.validate_decisions(data, segments)
        problems = " ".join(e["error"] for e in ctx.exception.errors)
        for word in ("disposition", "source", "rationale", "date"):
            self.assertIn(word, problems)
        d = data["decisions"][0]
        d.update(disposition="accepted-omitted", source="owner chat", rationale="đã duyệt", date="2026-12-01")
        self.assertEqual(og.validate_decisions(data, segments)[0]["evidence_current"], True)

    def test_never_overwrites_an_existing_decisions_file(self):
        for existing in ('{"decisions": []}', '{"decisions": [{"id": "d1"}]}', "not json"):
            with self.subTest(existing):
                path = self.dir / og.DECISIONS_NAME
                path.write_text(existing, encoding="utf-8")
                code, _ = draft_omissions.draft(self.dir)
                self.assertNotEqual(code, 0)
                self.assertEqual(path.read_text(encoding="utf-8"), existing)
                path.unlink()

    def test_an_existing_file_is_refused_before_anything_else_is_read(self):
        (self.dir / og.DECISIONS_NAME).write_text('{"decisions": []}', encoding="utf-8")
        (self.dir / "review.md").unlink()
        code, message = draft_omissions.draft(self.dir)
        self.assertNotEqual(code, 0)
        self.assertIn("already exists", message)

    def test_a_file_that_appears_meanwhile_is_not_overwritten(self):
        path = self.dir / og.DECISIONS_NAME
        real_exists = Path.exists

        def late(self_path):  # the owner's file appears after the existence check
            found = real_exists(self_path)
            if self_path == path and not found:
                path.write_text('{"decisions": ["owner"]}', encoding="utf-8")
            return found
        with mock.patch.object(Path, "exists", late):
            code, _ = draft_omissions.draft(self.dir)
        self.assertNotEqual(code, 0)
        self.assertEqual(path.read_text(encoding="utf-8"), '{"decisions": ["owner"]}')

    def test_writes_nothing_when_the_review_is_missing_stale_or_has_no_gate(self):
        path = self.dir / og.DECISIONS_NAME
        self.write_review(["00:00:40-00:00:42"], transcript_sha="0" * 64)
        self.assertNotEqual(draft_omissions.draft(self.dir)[0], 0)
        (self.dir / "review.md").write_text(json.dumps({"verdict": "pass"}), encoding="utf-8")
        self.assertNotEqual(draft_omissions.draft(self.dir)[0], 0)
        (self.dir / "review.md").unlink()
        self.assertNotEqual(draft_omissions.draft(self.dir)[0], 0)
        self.write_review(["not a range"])
        self.assertNotEqual(draft_omissions.draft(self.dir)[0], 0)
        self.assertFalse(path.exists())

    def test_no_uncovered_range_writes_nothing(self):
        self.write_review([])
        self.assertEqual(draft_omissions.draft(self.dir)[0], 0)
        self.assertFalse((self.dir / og.DECISIONS_NAME).exists())

    def test_command_line_exit_codes(self):
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(draft_omissions.main([str(self.dir)]), 0)
            self.assertNotEqual(draft_omissions.main([str(self.dir)]), 0)  # now it exists
            self.assertEqual(draft_omissions.main([]), 2)


REVIEW_T = ("[00:00:10] một hai\n[00:00:20] ba bốn\n[00:00:30] năm sáu\n[00:00:40] bảy tám\n[00:04:00] chín mười\n"
            "[00:06:00] mười một\n")
SUMMARY = "## [00:00:00] Một\n- Câu đầu.\n"


class DraftReviewed(unittest.TestCase):
    """Story 3.5, R7 and R8."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        (self.dir / "transcript.md").write_text(REVIEW_T, encoding="utf-8")
        (self.dir / "summary.md").write_text(SUMMARY, encoding="utf-8")
        self.sha = og.sha256_bytes(SUMMARY.encode("utf-8"))

    def decision(self, did, rng, disposition="accepted-omitted", **over):
        lo, hi = og.parse_range(rng)
        segs = {k: s["sha256"] for k, s in og.segment_inventory(REVIEW_T).items() if lo <= s["start"] < hi}
        return {"id": did, "range": rng, "disposition": disposition, "source": "owner", "rationale": "read",
                "date": "2026-12-16", "evidence": {"segments": segs}, **over}

    def decide(self, *entries):
        (self.dir / og.DECISIONS_NAME).write_text(json.dumps({"decisions": list(entries)}), encoding="utf-8")

    def test_drafts_only_the_captions_outside_every_decision_breaking_at_decided_ones_and_at_300_s(self):
        self.decide(self.decision("d1", "00:00:20-00:00:21"))
        code, entries, messages = draft_omissions.draft_reviewed(self.dir)
        self.assertEqual((code, messages), (0, []))
        self.assertEqual([e["range"] for e in entries],
                         ["00:00:10-00:00:11", "00:00:30-00:04:01", "00:06:00-00:06:01"])
        self.assertEqual([sorted(e["evidence"]["segments"]) for e in entries],
                         [["cap-000010"], ["cap-000030", "cap-000040", "cap-000240"], ["cap-000360"]])
        self.assertEqual(entries[0]["captions"], ["[00:00:10] một hai"])

    def test_owner_fields_are_empty_and_the_summary_hash_is_filled_in(self):
        _, entries, _ = draft_omissions.draft_reviewed(self.dir)
        for e in entries:
            self.assertEqual({k: e[k] for k in ("disposition", "source", "rationale", "date")},
                             {"disposition": "", "source": "", "rationale": "", "date": ""})
            self.assertEqual(e["summary_sha256"], self.sha)

    def test_the_drafts_validate_once_the_owner_fills_them_in(self):
        _, entries, _ = draft_omissions.draft_reviewed(self.dir)
        segments = og.segment_inventory(REVIEW_T)
        with self.assertRaises(og.OwnerGateError):
            og.validate_decisions({"decisions": entries}, segments)
        for e in entries:
            e.update(disposition="reviewed", source="owner", rationale="read", date="2026-12-16")
        out = og.validate_decisions({"decisions": entries}, segments)
        self.assertTrue(all(d["evidence_current"] for d in out))
        self.assertEqual(og.reconcile([(0, 400)], out, summary_sha=self.sha)["pending"],
                         og.fmt(og.subtract([(0, 400)], [d["interval"] for d in out])))

    def test_the_decisions_file_is_untouched_and_none_is_created(self):
        path = self.dir / og.DECISIONS_NAME
        self.assertEqual(draft_omissions.draft_reviewed(self.dir)[0], 0)
        self.assertFalse(path.exists())
        self.decide(self.decision("d1", "00:00:20-00:00:21"))
        before = path.read_bytes()
        draft_omissions.draft_reviewed(self.dir)
        self.assertEqual(path.read_bytes(), before)

    def test_a_model_omission_entry_excludes_nothing(self):
        self.decide(self.decision("m1", "00:00:20-00:00:21", kind="model-omission"))
        _, entries, _ = draft_omissions.draft_reviewed(self.dir)
        self.assertIn("cap-000020", {sid for e in entries for sid in e["evidence"]["segments"]})

    def test_a_review_of_another_summary_and_changed_captions_are_named_and_not_drafted(self):
        stale = self.decision("d2", "00:06:00-00:06:01")
        stale["evidence"]["segments"]["cap-000360"] = "0" * 64
        self.decide(self.decision("d1", "00:00:20-00:00:21", "reviewed", summary_sha256="0" * 64), stale)
        code, entries, messages = draft_omissions.draft_reviewed(self.dir)
        self.assertEqual(code, 0)
        drafted = {sid for e in entries for sid in e["evidence"]["segments"]}
        self.assertFalse(drafted & {"cap-000020", "cap-000360"})
        self.assertEqual([m.split(":")[0] for m in messages], ["d1", "d2"])
        self.assertTrue(all("delete it and rerun" in m for m in messages))

    def test_a_released_to_add_and_a_covered_entry_are_named_and_not_drafted(self):
        self.decide(self.decision("d1", "00:00:20-00:00:21", "to-add", summary_sha256="0" * 64),
                    self.decision("d2", "00:00:30-00:00:31", "covered"),
                    self.decision("d3", "00:00:40-00:00:41", "to-add", summary_sha256=self.sha),
                    self.decision("d4", "00:06:00-00:06:01", "to-add"))
        before = (self.dir / og.DECISIONS_NAME).read_bytes()
        code, entries, messages = draft_omissions.draft_reviewed(self.dir)
        self.assertEqual(code, 0)
        self.assertEqual({sid for e in entries for sid in e["evidence"]["segments"]}, {"cap-000010", "cap-000240"})
        self.assertEqual([m.split(":")[0] for m in messages], ["d1", "d2"])  # the two binding to-adds are not named
        self.assertTrue(all("delete it and rerun" in m for m in messages))
        self.assertEqual((self.dir / og.DECISIONS_NAME).read_bytes(), before)
        err = io.StringIO()
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(err):
            draft_omissions.main(["--reviewed", str(self.dir)])
        self.assertEqual(err.getvalue().splitlines(), messages)

    def test_ids_skip_the_ones_already_used(self):
        self.decide(self.decision("reviewed-001", "00:00:20-00:00:21"))
        _, entries, _ = draft_omissions.draft_reviewed(self.dir)
        self.assertEqual([e["id"] for e in entries], ["reviewed-002", "reviewed-003", "reviewed-004"])

    def test_an_unreadable_or_malformed_input_drafts_nothing(self):
        self.decide({"id": "d1"})
        self.assertIsNone(draft_omissions.draft_reviewed(self.dir)[1])
        (self.dir / og.DECISIONS_NAME).unlink()
        (self.dir / "summary.md").unlink()
        self.assertIsNone(draft_omissions.draft_reviewed(self.dir)[1])

    def test_command_line_prints_json(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(draft_omissions.main(["--reviewed", str(self.dir)]), 0)
        self.assertTrue(json.loads(out.getvalue()))


class DraftsCarryTheSummaryHash(unittest.TestCase):
    """Story 3.5: an owner who turns a drafted gap or model entry into a `to-add` gets a bound one."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        (self.dir / "transcript.md").write_text(TRANSCRIPT, encoding="utf-8")
        (self.dir / "summary.md").write_text(SUMMARY, encoding="utf-8")
        gate = {"binding": {"transcript_sha256": og.sha256_bytes(TRANSCRIPT.encode("utf-8"))},
                "gaps": {"pending": ["00:00:40-00:00:42"]},
                "model_coverage": {"omissions": [{"topic": "t", "quote": "q", "timestamp": "00:00:41"}]}}
        (self.dir / "review.md").write_text(json.dumps({"owner_gate": gate}), encoding="utf-8")
        self.sha = og.sha256_bytes(SUMMARY.encode("utf-8"))

    def test_gap_draft(self):
        self.assertEqual(draft_omissions.draft(self.dir)[0], 0)
        data = json.loads((self.dir / og.DECISIONS_NAME).read_text(encoding="utf-8"))
        self.assertEqual([d["summary_sha256"] for d in data["decisions"]], [self.sha])

    def test_model_draft(self):
        _, entries, _ = draft_omissions.draft_model(self.dir)
        self.assertEqual([e["summary_sha256"] for e in entries], [self.sha])


class EarlierOmissions(unittest.TestCase):
    """Story 3.17: --earlier lists the omissions of earlier candidates on stderr and drafts nothing from them."""

    setUp = DraftsCarryTheSummaryHash.setUp

    def draft(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = draft_omissions.main(["--model-omissions", str(self.dir), *argv])
        return code, out.getvalue(), err.getvalue()

    def earlier(self, name, transcript_sha=None, **gate):
        path = self.dir / name
        path.write_text(json.dumps({"owner_gate": {
            "binding": {"transcript_sha256": transcript_sha or og.sha256_bytes(TRANSCRIPT.encode("utf-8"))},
            "model_coverage": {"omissions": [{"topic": f"topic of {name}", "quote": "q", "timestamp": "00:00:10"}]},
            **gate}}), encoding="utf-8")
        return str(path)

    def test_several_earlier_reviews_are_listed_and_the_json_does_not_change(self):
        plain = self.draft()
        one, two = self.earlier("one.md"), self.earlier("two.md")
        for argv in (["--earlier", one, two], ["--earlier", one, "--earlier", two]):
            with self.subTest(argv):
                code, out, err = self.draft(*argv)
                self.assertEqual((code, out), (0, plain[1]))
                for text in (one, two, "00:00:10 topic of one.md: 'q'", "00:00:10 topic of two.md: 'q'"):
                    self.assertIn(text, err)

    def test_a_review_that_cannot_be_used_is_named_and_the_entries_are_still_printed(self):
        good, bad = self.earlier("good.md"), self.dir / "bad.md"
        bad.write_text("not json", encoding="utf-8")
        for path, reason in ((str(self.dir / "absent.md"), "No such file"), (str(bad), "no owner_gate result"),
                             (self.earlier("other.md", "0" * 64), "another transcript"),
                             (self.earlier("odd.md", model_coverage=[1]), "")):
            with self.subTest(path):
                code, out, err = self.draft("--earlier", path, good)
                self.assertEqual((code, out), (1, self.draft()[1]))
                self.assertIn(f"cannot list the omissions of {path}: ", err)
                self.assertIn(reason, err)
                self.assertIn("topic of good.md", err)

    def test_a_wrong_command_line_prints_the_usage(self):
        for argv in (["--earlier"], ["--later", "x"], ["x"], ["--earlier", "--final"]):
            with self.subTest(argv):
                code, out, err = self.draft(*argv)
                self.assertEqual((code, out), (2, ""))
                self.assertIn("Usage", err)


class DraftSample(unittest.TestCase):
    """Story 3.18, R3: `--sample` prints the computed windows of a long video with every owner field blank."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.long = tog.long_transcript()
        (self.dir / "transcript.md").write_text(self.long, encoding="utf-8")
        (self.dir / "summary.md").write_text(tog.LONG_SUMMARY, encoding="utf-8")

    def run_main(self):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = draft_omissions.main(["--sample", str(self.dir)])
        return code, out.getvalue(), err.getvalue()

    def test_a_long_video_gets_sixty_windows_with_their_captions_and_every_owner_field_blank(self):
        before = sorted(p.name for p in self.dir.iterdir())
        code, out, err = self.run_main()
        self.assertEqual((code, err), (0, ""))
        draft = json.loads(out)
        self.assertEqual(sorted(p.name for p in self.dir.iterdir()), before)  # nothing is written
        self.assertEqual(len(draft["windows"]), 60)
        computed = og.sample_windows(tog.LONG_SUMMARY.encode(), self.long.encode())
        self.assertEqual([(w["window"], w["range"], w["captions"]) for w in draft["windows"]],
                         [(w["window"], w["range"], w["captions"]) for w in computed])
        self.assertTrue(all(w["captions"] for w in draft["windows"]))
        self.assertEqual((draft["recorded_by"], draft["recorded_at"]), ("", ""))
        self.assertEqual({w["result"] for w in draft["windows"]}, {""})
        self.assertEqual(draft["summary_sha256"], tog.sha(tog.LONG_SUMMARY))
        self.assertEqual(draft["transcript_sha256"], tog.sha(self.long))

    def test_the_blank_draft_does_not_count_until_the_owner_fills_it_in(self):
        draft = json.loads(self.run_main()[1])
        (self.dir / og.SAMPLE_NAME).write_text(json.dumps(draft), encoding="utf-8")
        summary, transcript = tog.LONG_SUMMARY.encode(), self.long.encode()
        problems = og.sample_review_problems(self.dir, summary, transcript)
        self.assertEqual(len(problems), 2)  # unsigned; and a window has no result
        draft.update(recorded_by="owner", recorded_at="2027-01-05")
        for w in draft["windows"]:
            w["result"] = og.SAMPLE_NONE_MISSING
        (self.dir / og.SAMPLE_NAME).write_text(json.dumps(draft), encoding="utf-8")
        self.assertEqual(og.sample_review_problems(self.dir, summary, transcript), [])

    def test_a_video_of_two_hours_or_less_needs_no_sample_and_nothing_is_printed(self):
        (self.dir / "transcript.md").write_text(tog.long_transcript(7200), encoding="utf-8")
        code, out, err = self.run_main()
        self.assertEqual((code, out), (1, ""))
        self.assertIn("no sample review is needed", err)

    def test_a_missing_file_is_named_and_nothing_is_printed(self):
        (self.dir / "summary.md").unlink()
        code, out, err = self.run_main()
        self.assertEqual((code, out), (1, ""))
        self.assertIn("cannot read summary.md or transcript.md", err)


if __name__ == "__main__":
    unittest.main()
