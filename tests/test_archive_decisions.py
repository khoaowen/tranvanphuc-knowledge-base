"""Resolved inbox entries are archived (story 3.15), on files built at runtime."""

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"
PREAMBLE = "# Decision inbox\n\nFormat: see the README.\n\n"


def entry(number, resolved=False, status="built-on-default", question="which parser"):
    text = f"""## D-{number:03d} | 3.15 | 2026-01-05 10:30
- **Question:** {question}
- **Options:** A) regex B) ast
- **Default taken:** A (simpler)
- **Severity:** NORMAL
- **Reversible:** yes
- **Blast radius:** scripts/x.py
- **Branch/worktree:** story-3.15
- **Status:** {status}
"""
    return text + "- **Resolution:** owner chose A.\n" if resolved else text


class ArchiveDecisions(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.decisions = self.root / "decisions"
        self.inbox = self.decisions / "inbox.md"
        self.resolved = self.decisions / "archive" / "resolved.md"

    def write(self, file, text):
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(text.encode("utf-8"))

    def run_script(self, name, *args):
        return subprocess.run([sys.executable, str(SCRIPTS / name), *args], cwd=self.root,
                              capture_output=True, text=True)

    def lint(self, path="decisions/inbox.md"):
        return self.run_script("lint_decisions.py", path)

    def archive(self):
        return self.run_script("archive_decisions.py", str(self.decisions))

    def snapshot(self):
        """Every path under the temp root, with file bytes and modification time."""
        return {p: (p.read_bytes(), p.stat().st_mtime_ns) if p.is_file() else None
                for p in sorted(self.root.rglob("*"))}

    def assert_fails(self, run, *needles):
        self.assertEqual(run.returncode, 1, run.stderr)
        self.assertNotIn("Traceback", run.stderr)
        for needle in needles:
            self.assertIn(needle, run.stderr)

    def test_r1_no_resolved_status(self):
        self.write(self.inbox, entry(1, status="resolved"))
        self.assert_fails(self.lint(), "D-001 invalid Status 'resolved'")

    def test_r2_resolved_in_inbox_warns(self):
        self.write(self.inbox, entry(1, resolved=True) + "\n" + entry(2))
        run = self.lint()
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertIn("warning: D-001", run.stderr)
        self.assertNotIn("D-002", run.stderr)

    def test_r2_resolved_in_archive_is_silent(self):
        self.write(self.inbox, entry(2))
        self.write(self.resolved, entry(1, resolved=True))
        run = self.lint()
        self.assertEqual((run.returncode, run.stderr), (0, ""))

    def test_r3_archive_is_linted_with_the_inbox(self):
        self.write(self.inbox, entry(1))
        other = self.decisions / "archive" / "other.md"
        self.write(other, entry(2).replace("NORMAL", "MEDIUM"))
        self.assert_fails(self.lint(), "other.md", "D-002 invalid Severity")
        self.write(other, entry(2) + "\n" + entry(2))
        self.assert_fails(self.lint(), "other.md", "duplicate id D-002")
        self.write(other, entry(2))
        self.write(self.resolved, entry(2))
        self.assert_fails(self.lint(), "resolved.md", "duplicate id D-002")

    def test_r4_id_in_inbox_and_archive(self):
        self.write(self.inbox, entry(1))
        self.write(self.resolved, entry(1, resolved=True))
        for path in ("decisions/inbox.md", "decisions/archive/resolved.md"):
            with self.subTest(path=path):
                self.assert_fails(self.lint(path), "duplicate id D-001")
        run = subprocess.run([sys.executable, str(SCRIPTS / "lint_decisions.py"), "resolved.md"],
                             cwd=self.resolved.parent, capture_output=True, text=True)
        self.assert_fails(run, "duplicate id D-001")

    def test_r5_move(self):
        moved = entry(1, resolved=True, question="câu hỏi nào")
        kept = entry(2, question="giữ lại")
        self.write(self.inbox, PREAMBLE + moved + "\n" + kept)
        run = self.archive()
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(self.inbox.read_bytes(), (PREAMBLE + kept).encode("utf-8"))
        archived = self.resolved.read_bytes()
        self.assertTrue(archived.startswith(b"# Decision archive\n"), archived)
        self.assertTrue(archived.endswith(("\n\n" + moved).encode("utf-8")), archived)
        self.assertEqual(self.lint().returncode, 0)
        self.assertEqual(list(self.decisions.rglob("*.tmp")), [])

    def test_r5_last_entry_and_crlf(self):
        def crlf(text):
            return text.replace("\n", "\r\n")

        first, second, third = entry(1, resolved=True), entry(2), entry(3, resolved=True)
        self.write(self.inbox, crlf(PREAMBLE + first + "\n" + second + "\n" + third).rstrip())
        self.assertEqual(self.archive().returncode, 0)
        self.assertEqual(self.inbox.read_bytes(), crlf(PREAMBLE + second).encode("utf-8"))
        self.assertTrue(self.resolved.read_bytes().endswith(
            crlf("\n" + first + "\n" + third).encode("utf-8")))

    def test_r5_all_resolved_keeps_the_preamble(self):
        self.write(self.inbox, PREAMBLE + entry(1, resolved=True) + "\n" + entry(2, resolved=True))
        self.assertEqual(self.archive().returncode, 0)
        self.assertEqual(self.inbox.read_bytes(), PREAMBLE.encode("utf-8"))

    def test_r5_splits_lines_as_the_linter_does(self):
        kept = entry(1).rstrip("\n") + "\u2028"
        moved = entry(2, resolved=True)
        self.write(self.inbox, PREAMBLE + kept + moved)
        self.assertEqual(self.archive().returncode, 0)
        self.assertEqual(self.inbox.read_bytes(), (PREAMBLE + kept).encode("utf-8"))
        self.assertTrue(self.resolved.read_bytes().endswith(("\n\n" + moved).encode("utf-8")))

    def test_r5_existing_archive_keeps_its_bytes(self):
        for tail in ("", "\n"):
            with self.subTest(tail=tail):
                old = "# Old\n\n" + entry(1, resolved=True) + tail
                self.write(self.resolved, old)
                self.write(self.inbox, PREAMBLE + entry(2, resolved=True))
                self.assertEqual(self.archive().returncode, 0)
                self.assertEqual(self.resolved.read_bytes(),
                                 ("# Old\n\n" + entry(1, resolved=True) + "\n"
                                  + entry(2, resolved=True)).encode("utf-8"))

    def test_r5_unsafe_input_writes_nothing(self):
        cases = {
            "id already archived": (entry(1, resolved=True), entry(1, resolved=True)),
            "bad inbox entry": (entry(2, resolved=True) + "\n" + entry(3, status="resolved"),
                                entry(1)),
            "bad archive entry": (entry(2, resolved=True), entry(1).replace("NORMAL", "MEDIUM")),
        }
        for name, (inbox, archived) in cases.items():
            with self.subTest(name):
                self.write(self.inbox, inbox)
                self.write(self.resolved, archived)
                before = self.snapshot()
                self.assert_fails(self.archive(), "D-00", "nothing written")
                self.assertEqual(self.snapshot(), before)

    def assert_no_change(self):
        before = self.snapshot()
        run = self.archive()
        self.assertEqual((run.returncode, run.stderr), (0, ""))
        self.assertEqual(self.snapshot(), before)

    def test_r6_second_run(self):
        self.write(self.inbox, PREAMBLE + entry(1, resolved=True) + "\n" + entry(2))
        self.assertEqual(self.archive().returncode, 0)
        self.assert_no_change()

    def test_r6_nothing_resolved(self):
        self.write(self.inbox, PREAMBLE + entry(1))
        self.assert_no_change()

    def test_r6_no_inbox(self):
        self.assert_no_change()
        self.decisions.mkdir()
        self.assert_no_change()


if __name__ == "__main__":
    unittest.main()
