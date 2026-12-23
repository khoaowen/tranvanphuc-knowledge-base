"""Advisory check: a finished high-risk plan records more than a quick review.

A ``*-plan.md`` under ``_bmad-output/`` with ``risk: high`` and ``status``
``built`` or ``done`` should list a ``lenses_ran`` entry other than ``quick``,
or carry an owner's ``review_waiver: <owner>, <YYYY-MM-DD>``. This warns on a
gap and never fails on one. There is no list of exempt plans, and only the owner
writes a waiver. Reads the repository only; no network, secrets or models.
"""

import datetime
import re
import sys
import unittest
import warnings
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

FRONTMATTER_RE = re.compile(r"\A---[ \t]*\n(.*?)^---[ \t]*$", re.DOTALL | re.MULTILINE)
WAIVER_RE = re.compile(r"[^,]*\w[^,]*,\s*(\d{4}-\d{2}-\d{2})")
FINISHED = {"built", "done"}


def frontmatter(text):
    """Return the text between the opening and closing ``---`` lines, or ''."""
    match = FRONTMATTER_RE.match(text)
    return match.group(1) if match else ""


def scalar(value):
    """Drop a trailing ``# comment`` and surrounding quotes."""
    return re.sub(r"(^|\s)#.*$", "", value).strip().strip("'\"").strip()


def fields(front):
    """Map each top-level key to its value: a string, or a list for list values."""
    result = {}
    key = None
    for line in front.splitlines():
        top = re.match(r"([\w-]+):(.*)$", line)
        if top:
            key, value = top.group(1), re.sub(r"(^|\s)#.*$", "", top.group(2)).strip()
            if value.startswith("[") and value.endswith("]"):
                result[key] = [scalar(v) for v in value[1:-1].split(",") if scalar(v)]
            else:
                result[key] = scalar(value)
            continue
        item = re.match(r"\s*-\s+(.*)$", line)
        if item and key and (result[key] == "" or isinstance(result[key], list)):
            result[key] = list(result[key]) + [scalar(item.group(1))]
    return result


def has_waiver(value):
    """True for ``<owner>, <YYYY-MM-DD>`` with a real calendar date."""
    match = WAIVER_RE.fullmatch(value) if isinstance(value, str) else None
    if not match:
        return False
    try:
        datetime.date.fromisoformat(match.group(1))
    except ValueError:
        return False
    return True


def lacks_thorough_review(front):
    """True when this frontmatter text should be warned about."""
    data = fields(front)
    if data.get("risk") != "high" or data.get("status") not in FINISHED:
        return False
    lenses = data.get("lenses_ran") or []
    if isinstance(lenses, str):
        lenses = [lenses]
    if any(lens != "quick" for lens in lenses):
        return False
    return not has_waiver(data.get("review_waiver"))


def plan(*extra, risk="high", status="built"):
    return "\n".join([f"risk: {risk}", f"status: {status}", *extra])


class CheckerTest(unittest.TestCase):
    def test_quick_only_warns(self):
        self.assertTrue(lacks_thorough_review(plan("lenses_ran: [quick]")))

    def test_empty_or_absent_lenses_warn(self):
        self.assertTrue(lacks_thorough_review(plan("lenses_ran: []")))
        self.assertTrue(lacks_thorough_review(plan("review: quick")))

    def test_done_status_and_quoted_values_warn(self):
        text = plan("lenses_ran: ['quick']", risk="'high'", status="'done'")
        self.assertTrue(lacks_thorough_review(text))

    def test_trailing_comments_are_ignored(self):
        text = plan("lenses_ran: [] # none", risk="high # why", status="done # yes")
        self.assertTrue(lacks_thorough_review(text))

    def test_thorough_lens_does_not_warn(self):
        text = plan("lenses_ran: [quick, blind-hunter]")
        self.assertFalse(lacks_thorough_review(text))

    def test_block_list_lenses_are_read(self):
        self.assertTrue(lacks_thorough_review(plan("lenses_ran:", "  - quick")))
        text = plan("lenses_ran:", "  - quick", "  - edge-case-hunter")
        self.assertFalse(lacks_thorough_review(text))

    def test_other_lists_are_not_counted_as_lenses(self):
        for key in ("context", "follow-ups"):
            text = plan("lenses_ran: []", f"{key}:", "  - docs/security.md")
            self.assertTrue(lacks_thorough_review(text), key)

    def test_low_risk_does_not_warn(self):
        self.assertFalse(lacks_thorough_review(plan("lenses_ran: [quick]", risk="low")))

    def test_unfinished_plan_does_not_warn(self):
        for status in ("draft", "ready-for-dev", "in-review", "dropped"):
            self.assertFalse(lacks_thorough_review(plan(status=status)), status)

    def test_owner_waiver_does_not_warn(self):
        for waiver in ("owner, 2026-12-21", "'owner, 2026-12-21'"):
            text = plan("lenses_ran: [quick]", f"review_waiver: {waiver}")
            self.assertFalse(lacks_thorough_review(text), waiver)

    def test_incomplete_waiver_still_warns(self):
        for waiver in ("", "owner", "2026-12-21", ", 2026-12-21", "owner, 2026-13-45"):
            text = plan("lenses_ran: [quick]", f"review_waiver: {waiver}")
            self.assertTrue(lacks_thorough_review(text), repr(waiver))

    def test_frontmatter_stops_at_the_closing_line(self):
        text = "---\nrisk: high\n---\nstatus: done\n"
        self.assertEqual(frontmatter(text), "risk: high\n")
        self.assertEqual(frontmatter("# no frontmatter\nrisk: high\n"), "")


class RepositoryPlansTest(unittest.TestCase):
    def test_finished_high_risk_plans_record_a_thorough_review(self):
        """Advisory: warns on a gap, never fails on one."""
        plans = sorted((ROOT / "_bmad-output").rglob("*-plan.md"))
        self.assertTrue(plans, "no plans found under _bmad-output/")
        for path in plans:
            if not lacks_thorough_review(frontmatter(path.read_text(encoding="utf-8"))):
                continue
            message = (
                f"{path.relative_to(ROOT)}: risk is high, but no review beyond quick "
                "and no owner review_waiver"
            )
            print(f"ADVISORY plan review: {message}", file=sys.stderr)
            warnings.warn(message, UserWarning, stacklevel=1)


if __name__ == "__main__":
    unittest.main()
