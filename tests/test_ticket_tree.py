"""The ticket tree stays readable.

Runs ``tickets.py status`` and ``trace`` on every epic folder, and lints
``tickets/*.md`` frontmatter for a stray ``ticket`` key: ``tickets.py`` reads
such a file as a plan, and two plans for one ticket break the whole epic.
Reads the repository only; no network, secrets or models. The command cases
are skipped when ``uv run --offline`` cannot run ``tickets.py``.
"""

import os
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TICKETS_PY = ROOT / "_bmad" / "method" / "scripts" / "tickets.py"
VERBS = ("status", "trace")
TIMEOUT_SECONDS = 120

FENCE_RE = re.compile(r"^---[ \t]*(?:\r?\n|\Z)", re.MULTILINE)
KEY_RE = re.compile(r"""^(["']?)([A-Za-z0-9_-]+)\1[ \t]*:(?=\s|$)""", re.MULTILINE)


def frontmatter_keys(text):
    """Top-level key names of the `---` block at the start of the text."""
    text = text.removeprefix("\ufeff")
    opening = FENCE_RE.match(text)
    if opening is None:
        return set()
    closing = FENCE_RE.search(text, opening.end())
    if closing is None:
        return set()
    block = text[opening.end() : closing.start()]
    return {match.group(2) for match in KEY_RE.finditer(block)}


def lint(text, name):
    """Return a finding for a stray `ticket` key, or None.

    A plan (`*-plan.md`) and a leaf (a file with a `type` key) may carry it.
    """
    if name.endswith("-plan.md"):
        return None
    keys = frontmatter_keys(text)
    if "ticket" not in keys or "type" in keys:
        return None
    return f"{name}: has a `ticket` frontmatter key but is neither a plan nor a leaf"


def ticket_files(output):
    """Every `*.md` directly inside a directory named `tickets` under `output`."""
    return sorted(p for p in Path(output).rglob("*.md") if p.parent.name == "tickets")


def epic_folders(output):
    output = Path(output)
    found = [*output.glob("*/tickets/epic-*"), *output.glob("epic-*")]
    return sorted(p for p in found if p.is_dir())


def run_tickets(*args):
    """Run tickets.py offline, writing no bytecode into the repository."""
    return subprocess.run(
        ["uv", "run", "--offline", str(TICKETS_PY), *args],
        cwd=ROOT,
        env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"},
        capture_output=True,
        text=True,
        timeout=TIMEOUT_SECONDS,
    )


def offline_problem():
    """Why tickets.py cannot run offline, or None when it can."""
    try:
        result = run_tickets("--help")
    except (OSError, subprocess.TimeoutExpired) as error:
        return f"cannot run `uv run --offline`: {error}"
    if result.returncode != 0:
        return f"tickets.py cannot run offline (exit {result.returncode}): {result.stderr.strip()}"
    return None


def command_failures(folder):
    """One message per verb that exits non-zero on the folder."""
    failures = []
    for verb in VERBS:
        result = run_tickets("--project-root", str(ROOT), verb, str(folder))
        if result.returncode != 0:
            failures.append(
                f"{folder}: `{verb}` exited {result.returncode}: {result.stderr.strip()}"
            )
    return failures


class LintTest(unittest.TestCase):
    def test_stray_key_names_the_file(self):
        text = "---\ntitle: 'Code review'\nticket: '6'\n---\n"
        self.assertIn("x-code-review.md", lint(text, "x-code-review.md"))

    def test_byte_order_mark_and_crlf_do_not_hide_the_key(self):
        text = "\ufeff---\r\nticket: '6'\r\n---\r\n"
        self.assertIsNotNone(lint(text, "x-code-review.md"))

    def test_plan_may_carry_the_key(self):
        self.assertIsNone(lint("---\nticket: '6'\n---\n", "x-plan.md"))

    def test_leaf_may_carry_the_key(self):
        self.assertIsNone(lint("---\ntype: story\nticket: '6'\n---\n", "x.md"))

    def test_key_outside_the_top_level_frontmatter_is_ignored(self):
        text = "---\nmeta:\n  ticket: '6'\n---\n\nticket: '6'\n"
        self.assertIsNone(lint(text, "x-code-review.md"))


class RepositoryTreeTest(unittest.TestCase):
    def test_discovery_finds_epic_folders(self):
        self.assertTrue(epic_folders(ROOT / "_bmad-output"), "no epic folder found")

    def test_no_stray_ticket_key(self):
        files = ticket_files(ROOT / "_bmad-output")
        self.assertTrue(files, "no tickets/*.md file found")
        findings = [
            lint(path.read_text(encoding="utf-8"), str(path.relative_to(ROOT)))
            for path in files
        ]
        self.assertEqual([f for f in findings if f], [])


class CommandTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        problem = offline_problem()
        if problem:
            raise unittest.SkipTest(problem)

    def test_status_and_trace_pass_on_every_epic(self):
        folders = epic_folders(ROOT / "_bmad-output")
        self.assertTrue(folders, "no epic folder found")
        for folder in folders:
            with self.subTest(epic=folder.name):
                failures = command_failures(folder)
                self.assertFalse(failures, "\n".join(failures))

    def test_two_plans_for_one_ticket_fail_both_verbs(self):
        with tempfile.TemporaryDirectory() as tmp:
            epic = Path(tmp) / "epic-x"
            tickets = epic / "tickets"
            tickets.mkdir(parents=True)
            (epic / "epic-x.md").write_text("---\ntype: epic\n---\n", encoding="utf-8")
            (tickets / "story-a.md").write_text(
                "---\ntype: story\nid: 1\n---\n", encoding="utf-8"
            )
            (tickets / "a-plan.md").write_text("---\nticket: '1'\n---\n", encoding="utf-8")
            # With one plan the epic reads clean, so the second plan is what breaks it.
            self.assertEqual(command_failures(epic), [])

            (tickets / "b-plan.md").write_text("---\nticket: '1'\n---\n", encoding="utf-8")
            failures = command_failures(epic)

        self.assertEqual(len(failures), len(VERBS), failures)
        for verb, message in zip(VERBS, failures):
            self.assertIn(str(epic), message)
            self.assertIn(f"`{verb}`", message)
            self.assertIn("both plans for ticket", message)


if __name__ == "__main__":
    unittest.main()
