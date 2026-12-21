"""Pin the worker --allowedTools set in docs/orchestration/coordinator-prompt.md."""

import shlex
import unittest
from pathlib import Path

PROMPT = Path(__file__).resolve().parent.parent / "docs" / "orchestration" / "coordinator-prompt.md"
MARKER = "exactly this `--allowedTools` set"
REQUIRED = ("Bash(rtk:*)", "Bash(rtk git:*)", "Bash(git status:*)", "Bash(git diff:*)")


def parse_allowed_tools(text, name):
    """Return the entries of the backticked line after the marker sentence."""
    idx = text.find(MARKER)
    if idx < 0:
        raise AssertionError(f"{name}: sentence containing {MARKER!r} not found")
    for line in text[idx:].splitlines()[1:]:
        stripped = line.strip()
        if not stripped:
            continue
        if stripped.startswith("`") and stripped.endswith("`") and len(stripped) > 1:
            return shlex.split(stripped[1:-1])
        break
    raise AssertionError(f"{name}: no backticked set line after {MARKER!r}")


def check_set(entries, name):
    missing = [e for e in REQUIRED if e not in entries]
    if missing:
        raise AssertionError(f"{name}: allowed-tools set is missing {missing}")
    pushes = [e for e in entries if "git push" in e]
    if pushes:
        raise AssertionError(f"{name}: allowed-tools set must not allow git push: {pushes}")


class CoordinatorPromptAllowedTools(unittest.TestCase):
    def setUp(self):
        self.text = PROMPT.read_text(encoding="utf-8")
        self.name = str(PROMPT)

    def mutated(self, old, new):
        self.assertIn(old, self.text)
        return self.text.replace(old, new, 1)

    def test_current_prompt_set_parses_and_passes(self):
        entries = parse_allowed_tools(self.text, self.name)
        self.assertIn("Read", entries)
        self.assertIn("Bash(uv run:*)", entries)
        check_set(entries, self.name)

    def test_missing_sentence_fails_naming_file(self):
        text = self.text.replace(MARKER, "some other wording")
        with self.assertRaises(AssertionError) as cm:
            parse_allowed_tools(text, self.name)
        self.assertIn(self.name, str(cm.exception))

    def test_missing_set_line_fails_naming_file(self):
        idx = self.text.index(MARKER)
        text = self.text[:idx] + MARKER + "\n\nplain prose, no set\n"
        with self.assertRaises(AssertionError) as cm:
            parse_allowed_tools(text, self.name)
        self.assertIn(self.name, str(cm.exception))

    def test_removed_required_entry_fails(self):
        text = self.mutated(' "Bash(git diff:*)"', "")
        with self.assertRaises(AssertionError) as cm:
            check_set(parse_allowed_tools(text, self.name), self.name)
        self.assertIn("Bash(git diff:*)", str(cm.exception))

    def test_git_push_entry_fails(self):
        text = self.mutated(' "Bash(rtk:*)"', ' "Bash(rtk:*)" "Bash(git push:*)"')
        with self.assertRaises(AssertionError) as cm:
            check_set(parse_allowed_tools(text, self.name), self.name)
        self.assertIn("git push", str(cm.exception))

    def test_rtk_git_does_not_satisfy_rtk_by_substring(self):
        text = self.mutated(' "Bash(rtk:*)"', "")
        entries = parse_allowed_tools(text, self.name)
        self.assertIn("Bash(rtk git:*)", entries)
        with self.assertRaises(AssertionError) as cm:
            check_set(entries, self.name)
        self.assertIn("Bash(rtk:*)", str(cm.exception))


if __name__ == "__main__":
    unittest.main()
