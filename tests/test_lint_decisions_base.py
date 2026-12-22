"""`lint_decisions.py --base <ref>` on git repositories built at runtime."""

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "lint_decisions.py"
# Inherited GIT_* variables (as set inside a hook) would point git elsewhere.
ENV = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
ENV.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1",
           GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@example.invalid",
           GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@example.invalid")


def entry(number, story="3.1", stamp="2026-01-05 10:30"):
    return f"""## D-{number:03d} | {story} | {stamp}
- **Question:** which parser
- **Options:** A) regex B) ast
- **Default taken:** A (simpler)
- **Severity:** NORMAL
- **Reversible:** yes
- **Blast radius:** scripts/x.py
- **Branch/worktree:** story-3-1
- **Status:** built-on-default

"""


class LintDecisionsBase(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.repo = Path(tmp.name)
        self.git("init", "-q")

    def git(self, *args):
        return subprocess.run(["git", *args], cwd=self.repo, env=ENV, check=True,
                              capture_output=True, text=True).stdout.strip()

    def write(self, path, text):
        file = self.repo / path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(text, encoding="utf-8")

    def commit(self, inbox=None, **archive):
        """Commit the given decision files and tag the commit `base`."""
        if inbox is not None:
            self.write("decisions/inbox.md", inbox)
        for name, text in archive.items():
            self.write(f"decisions/archive/{name}.md", text)
        self.git("add", "-A")
        self.git("commit", "-q", "--allow-empty", "-m", "base")
        self.git("tag", "base")

    def lint(self, *args, cwd="."):
        return subprocess.run([sys.executable, str(SCRIPT), *args], cwd=self.repo / cwd,
                              env=ENV, capture_output=True, text=True)

    def assert_ok(self, run):
        self.assertEqual((run.returncode, run.stderr), (0, ""))

    def assert_fails(self, run, *needles):
        self.assertEqual(run.returncode, 1, run.stderr)
        self.assertNotIn("Traceback", run.stderr)
        for needle in needles:
            self.assertIn(needle, run.stderr)

    def test_r1_base_read(self):
        self.commit(entry(1))
        (self.repo / "sub").mkdir()
        self.assert_ok(self.lint("--base", "base"))
        self.assert_ok(self.lint("--base=base"))
        self.assert_ok(self.lint("--base", "base", cwd="sub"))
        # Plain checks still run beside the comparison, on the default inbox too.
        self.write("decisions/inbox.md", entry(1).replace("NORMAL", "MEDIUM"))
        self.assert_fails(self.lint("--base", "base"), "invalid Severity")
        self.assert_fails(self.lint("--base", "base", cwd="sub"), "invalid Severity")
        self.assert_fails(self.lint("--base", "base", "nope.md"), "nope.md: not found")
        # git failure: the blob behind the base inbox is gone.
        blob = self.git("rev-parse", "base:decisions/inbox.md")
        (self.repo / ".git" / "objects" / blob[:2] / blob[2:]).unlink()
        self.assert_fails(self.lint("--base", "base"), "--base base:")

    def test_r2_renumbered_or_collided(self):
        self.commit(entry(1, "a"))
        for changed in (entry(1, "b"), entry(1, "a", "2026-01-06 09:00"),
                        entry(1, "a") + entry(1, "b")):
            with self.subTest(changed=changed):
                self.write("decisions/inbox.md", changed)
                self.assert_fails(self.lint("--base", "base"), "D-001: renumbered or collided")

    def test_r3_low_new_id(self):
        self.commit(entry(5))
        self.write("decisions/inbox.md", entry(5) + entry(3))
        self.assert_fails(self.lint("--base", "base"), "D-003: new id must be greater than D-005")

    def test_r3_higher_new_id(self):
        self.commit(entry(5))
        self.write("decisions/inbox.md", entry(5) + entry(6))
        self.assert_ok(self.lint("--base", "base"))
        # One new id for two entries, split between inbox and archive.
        self.write("decisions/archive/x.md", entry(6, "b"))
        self.assert_fails(self.lint("--base", "base"), "D-006: collided")

    def test_r4_removed(self):
        self.commit(entry(1) + entry(2))
        self.write("decisions/inbox.md", entry(1))
        self.assert_fails(self.lint("--base", "base"), "D-002: present at base but removed")
        (self.repo / "decisions/inbox.md").unlink()
        self.assert_fails(self.lint("--base", "base"), "D-001", "D-002")

    def test_r5_archived(self):
        self.commit(entry(8) + entry(9), old=entry(20))
        self.write("decisions/inbox.md", entry(8) + entry(21))
        self.write("decisions/archive/new.md", entry(9))
        self.assert_ok(self.lint("--base", "base"))
        # Base archive ids count toward the max, and reusing one is caught.
        self.write("decisions/inbox.md", entry(8) + entry(15))
        self.assert_fails(self.lint("--base", "base"), "D-015", "D-020, the highest")
        self.write("decisions/inbox.md", entry(8) + entry(20, "b"))
        self.assert_fails(self.lint("--base", "base"), "D-020: renumbered or collided")

    def test_r6_no_base_inbox(self):
        self.commit()
        self.write("decisions/inbox.md", entry(1))
        self.assert_ok(self.lint("--base", "base"))

    def test_r7_bad_ref(self):
        self.commit(entry(1))
        self.assert_fails(self.lint("--base", "nope"), "nope")
        self.assert_fails(self.lint("--base"), "--base")
        self.assert_fails(self.lint("--base="), "--base")

    def test_r8_plain_mode(self):
        self.commit(entry(5))
        self.write("decisions/inbox.md", entry(3))
        self.assert_ok(self.lint())
        self.assert_ok(self.lint("decisions/inbox.md"))


if __name__ == "__main__":
    unittest.main()
