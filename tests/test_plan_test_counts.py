"""Advisory check: a plan's quoted test count matches the suite file.

A plan's Auto Run Result may quote ``N/N pass`` for a named suite. This
compares N with the number of ``def test_`` lines in that suite file and
warns on a mismatch. It never fails on one: older plans may quote
historical counts. Reads the repository only; no network, secrets or models.
"""

import re
import sys
import tempfile
import unittest
import warnings
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

SECTION_HEADING = "## Auto Run Result"
FIGURE_RE = re.compile(r"(\d+)/\d+ pass")
SUITE_RE = re.compile(r"tests/(test_\w+\.py)|-p\s+'(test_\w+\.py)'")
TEST_DEF_RE = re.compile(r"def test_")


def auto_run_result(text):
    """Return the text from the Auto Run Result heading to the next `## ` heading, or None."""
    lines = text.splitlines()
    start = None
    for i, line in enumerate(lines):
        if line.strip() == SECTION_HEADING:
            start = i + 1
            break
    if start is None:
        return None
    body = []
    for line in lines[start:]:
        if line.startswith("## "):
            break
        body.append(line)
    return "\n".join(body)


def quoted_figures(section):
    """Map suite file name -> last quoted N. Figures naming no suite are ignored."""
    figures = {}
    for line in section.splitlines():
        figure = FIGURE_RE.search(line)
        suite = SUITE_RE.search(line)
        if not figure or not suite:
            continue
        figures[suite.group(1) or suite.group(2)] = int(figure.group(1))
    return figures


def check_plan(text, tests_dir):
    """Return findings for one plan text: dicts with kind 'mismatch' or 'missing'."""
    section = auto_run_result(text)
    if section is None:
        return []
    findings = []
    for suite, quoted in quoted_figures(section).items():
        path = Path(tests_dir) / suite
        if not path.is_file():
            findings.append({"kind": "missing", "suite": suite, "quoted": quoted})
            continue
        actual = len(TEST_DEF_RE.findall(path.read_text(encoding="utf-8")))
        if quoted != actual:
            findings.append(
                {"kind": "mismatch", "suite": suite, "quoted": quoted, "actual": actual}
            )
    return findings


def describe(plan, finding):
    if finding["kind"] == "missing":
        return f"{plan}: names suite file {finding['suite']}, which does not exist"
    return (
        f"{plan}: suite {finding['suite']} quoted as {finding['quoted']} tests, "
        f"file has {finding['actual']}"
    )


def make_suite(tests_dir, name, count):
    body = "".join(f"    def test_{i}(self):\n        pass\n" for i in range(count))
    (Path(tests_dir) / name).write_text("class T:\n" + body, encoding="utf-8")


class CheckerTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tests_dir = Path(tmp.name)
        make_suite(self.tests_dir, "test_x.py", 3)

    def plan(self, *lines):
        return "# Plan\n\n## Auto Run Result\n\n" + "\n".join(lines) + "\n"

    def test_matching_count_reports_nothing(self):
        text = self.plan("- `tests/test_x.py`: 3/3 pass")
        self.assertEqual(check_plan(text, self.tests_dir), [])

    def test_last_figure_for_a_suite_wins(self):
        text = self.plan("- tests/test_x.py: 2/2 pass", "- tests/test_x.py: 3/3 pass")
        self.assertEqual(check_plan(text, self.tests_dir), [])
        text = self.plan("- tests/test_x.py: 3/3 pass", "- tests/test_x.py: 2/2 pass")
        self.assertEqual(
            check_plan(text, self.tests_dir),
            [{"kind": "mismatch", "suite": "test_x.py", "quoted": 2, "actual": 3}],
        )

    def test_mismatch_is_reported_with_both_numbers(self):
        make_suite(self.tests_dir, "test_y.py", 16)
        text = self.plan("- `python3 -m unittest discover -s tests -p 'test_y.py'`: 12/12 pass")
        findings = check_plan(text, self.tests_dir)
        self.assertEqual(
            findings,
            [{"kind": "mismatch", "suite": "test_y.py", "quoted": 12, "actual": 16}],
        )
        message = describe("p-plan.md", findings[0])
        for part in ("p-plan.md", "test_y.py", "12", "16"):
            self.assertIn(part, message)

    def test_missing_suite_file_is_reported(self):
        text = self.plan("- tests/test_gone.py: 5/5 pass")
        findings = check_plan(text, self.tests_dir)
        self.assertEqual(findings, [{"kind": "missing", "suite": "test_gone.py", "quoted": 5}])
        self.assertIn("test_gone.py", describe("p-plan.md", findings[0]))

    def test_figure_without_a_suite_file_is_ignored(self):
        text = self.plan("- the full suite: 787/787 pass", "- 4/4 pass")
        self.assertEqual(check_plan(text, self.tests_dir), [])

    def test_plan_without_the_section_is_skipped(self):
        self.assertEqual(check_plan("# Plan\n\ntests/test_x.py: 9/9 pass\n", self.tests_dir), [])

    def test_figures_after_the_next_h2_heading_are_not_read(self):
        text = self.plan("- tests/test_x.py: 3/3 pass") + "\n## Later\n\ntests/test_x.py: 9/9 pass\n"
        self.assertEqual(check_plan(text, self.tests_dir), [])

    def test_h3_heading_does_not_end_the_section(self):
        text = self.plan("### Detail", "- tests/test_x.py: 9/9 pass")
        self.assertEqual(len(check_plan(text, self.tests_dir)), 1)


class RepositoryPlansTest(unittest.TestCase):
    def test_plans_quote_current_counts(self):
        """Advisory: warns on a stale count, never fails on one."""
        plans = sorted((ROOT / "_bmad-output").rglob("*-plan.md"))
        messages = []
        for plan in plans:
            text = plan.read_text(encoding="utf-8")
            for finding in check_plan(text, ROOT / "tests"):
                messages.append(describe(str(plan.relative_to(ROOT)), finding))
        for message in messages:
            print(f"ADVISORY plan test count: {message}", file=sys.stderr)
            warnings.warn(message, UserWarning, stacklevel=1)


if __name__ == "__main__":
    unittest.main()
