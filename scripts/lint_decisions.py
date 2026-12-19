#!/usr/bin/env python3
"""Lint decision inbox entries (read-only, stdlib only).

Format: docs/orchestration/decisions/README.md. Checks each `## D-NNN | story | date`
entry for required fields, allowed enum values, unique ids and CRITICAL handling.

Usage: lint_decisions.py [path ...]   (default: decisions/inbox.md if present)
Exit codes: 0 ok (or nothing to lint); 1 violations found.
"""

import re
import sys
from pathlib import Path

HEADER = re.compile(r"^## (D-\d{3,}) \| (\S+) \| (\d{4}-\d{2}-\d{2} \d{2}:\d{2})\s*$")
FIELD = re.compile(r"^- \*\*([^*]+):\*\*\s*(.*)$")
REQUIRED = ["Question", "Options", "Default taken", "Severity", "Reversible",
            "Blast radius", "Branch/worktree", "Status"]
ENUMS = {
    "Severity": {"CRITICAL", "HIGH", "NORMAL", "LOW"},
    "Reversible": {"yes", "no", "costly"},
    "Status": {"open", "blocked", "built-on-default"},
}
OPTIONS = re.compile(r"\b[A-Z]\)\s*\S")


def first_word(value):
    return re.split(r"[\s(]", value.strip(), maxsplit=1)[0]


def lint_text(text, name="inbox"):
    errors, seen, entry = [], set(), None

    def finish():
        if not entry:
            return
        id_, fields, line = entry["id"], entry["fields"], entry["line"]
        for key in REQUIRED:
            if not fields.get(key):
                errors.append(f"{name}:{line}: {id_} missing or empty '{key}'")
        for key, allowed in ENUMS.items():
            if fields.get(key) and first_word(fields[key]) not in allowed:
                errors.append(f"{name}:{line}: {id_} invalid {key} '{fields[key]}'")
        if fields.get("Options") and len(OPTIONS.findall(fields["Options"])) < 2:
            errors.append(f"{name}:{line}: {id_} Options needs at least two lettered options (A) ... B) ...)")
        taken = fields.get("Default taken", "")
        if taken and not re.match(r"[A-Z]\b", taken):
            errors.append(f"{name}:{line}: {id_} 'Default taken' must start with an option letter")
        if first_word(fields.get("Severity", "")) == "CRITICAL" and first_word(fields.get("Status", "")) == "built-on-default":
            errors.append(f"{name}:{line}: {id_} CRITICAL must be 'blocked' or 'open', not built-on-default")

    for n, raw in enumerate(text.splitlines(), 1):
        line = raw.rstrip()
        if line.startswith("## "):
            finish()
            m = HEADER.match(line)
            if not m:
                errors.append(f"{name}:{n}: malformed entry header '{line}'")
                entry = None
                continue
            if m.group(1) in seen:
                errors.append(f"{name}:{n}: duplicate id {m.group(1)}")
            seen.add(m.group(1))
            entry = {"id": m.group(1), "fields": {}, "line": n}
            continue
        if entry is None:
            continue
        m = FIELD.match(line)
        if m:
            key = m.group(1).strip()
            if key in entry["fields"]:
                errors.append(f"{name}:{n}: {entry['id']} duplicate field '{key}'")
            entry["fields"][key] = m.group(2).strip()
    finish()
    return errors


def main(argv):
    paths = [Path(p) for p in argv] or [Path("decisions/inbox.md")]
    errors = []
    for path in paths:
        if not path.exists():
            if argv:
                errors.append(f"{path}: not found")
            continue
        errors += lint_text(path.read_text(encoding="utf-8"), str(path))
    for e in errors:
        print(e, file=sys.stderr)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
