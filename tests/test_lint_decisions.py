import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import lint_decisions as ld  # noqa: E402

GOOD = """## D-001 | 2.6 | 2026-01-05 10:30
- **Question:** which parser
- **Options:** A) regex B) ast
- **Default taken:** A (simpler)
- **Severity:** NORMAL
- **Reversible:** yes
- **Blast radius:** scripts/x.py
- **Branch/worktree:** story-2-6
- **Status:** built-on-default
"""


class LintDecisions(unittest.TestCase):
    def test_valid(self):
        self.assertEqual(ld.lint_text(GOOD), [])

    def test_empty_ok(self):
        self.assertEqual(ld.lint_text(""), [])

    def test_missing_field(self):
        bad = GOOD.replace("- **Blast radius:** scripts/x.py\n", "")
        self.assertTrue(any("Blast radius" in e for e in ld.lint_text(bad)))

    def test_bad_enum(self):
        bad = GOOD.replace("NORMAL", "MEDIUM")
        self.assertTrue(any("invalid Severity" in e for e in ld.lint_text(bad)))

    def test_duplicate_id(self):
        self.assertTrue(any("duplicate id" in e for e in ld.lint_text(GOOD + "\n" + GOOD)))

    def test_malformed_header(self):
        self.assertTrue(any("malformed" in e for e in ld.lint_text("## D-1 | x\n")))

    def test_one_option(self):
        bad = GOOD.replace("A) regex B) ast", "A) regex")
        self.assertTrue(any("Options" in e for e in ld.lint_text(bad)))

    def test_default_must_be_letter(self):
        bad = GOOD.replace("A (simpler)", "simpler")
        self.assertTrue(any("Default taken" in e for e in ld.lint_text(bad)))

    def test_critical_built_on_default(self):
        bad = GOOD.replace("NORMAL", "CRITICAL")
        self.assertTrue(any("CRITICAL" in e for e in ld.lint_text(bad)))

    def test_critical_blocked_ok(self):
        ok = GOOD.replace("NORMAL", "CRITICAL").replace("built-on-default", "blocked")
        self.assertEqual(ld.lint_text(ok), [])


if __name__ == "__main__":
    unittest.main()
