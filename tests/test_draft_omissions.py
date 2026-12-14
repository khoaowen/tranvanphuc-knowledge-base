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
import draft_omissions  # noqa: E402
import owner_gate as og  # noqa: E402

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


if __name__ == "__main__":
    unittest.main()
