#!/usr/bin/env python3
"""Lint decision inbox entries (read-only, stdlib only).

Format: docs/orchestration/decisions/README.md. Checks each `## D-NNN | story | date`
entry for required fields, allowed enum values, unique ids and CRITICAL handling.

A linted `inbox.md` brings `archive/*.md` beside it, and a linted archive file
brings the inbox, so ids must be unique across all of them. An inbox entry with a
`Resolution` field is a warning (move it with scripts/archive_decisions.py).

Usage: lint_decisions.py [--base <ref>] [path ...]
       (default path: decisions/inbox.md if present)

--base <ref> (or --base=<ref>) also checks ids against <ref>: decisions/inbox.md
plus decisions/archive/*.md, both at <ref> and in the working tree. An entry is
identified by its story key and timestamp, so a swap of ids between entries that
share both is not seen. It fails when an id at <ref> was renumbered, collided or
removed, or when a new id is not greater than the highest id at <ref>. <ref> is
compared as given (not the merge base), so a branch behind it must merge it first.

Exit codes: 0 ok (or nothing to lint), warnings included; 1 violations found, --base has no value,
or git failed.
"""

import os
import re
import subprocess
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


def lint_text(text, name="inbox", seen=None, warnings=None):
    """Return the errors in text. Pass one `seen` set to check ids across files,
    and a `warnings` list to collect the entries that have a `Resolution` field."""
    errors, entry = [], None
    seen = set() if seen is None else seen

    def finish():
        if not entry:
            return
        id_, fields, line = entry["id"], entry["fields"], entry["line"]
        if warnings is not None and "Resolution" in fields:
            warnings.append(f"{name}:{line}: warning: {id_} is resolved but still in the inbox "
                            "(run scripts/archive_decisions.py)")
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


def with_related(paths):
    """paths, plus the archive files beside an inbox and the inbox beside an archive file."""
    found, done, queue = [], set(), list(paths)
    while queue:
        path = queue.pop(0)
        real = path.resolve()
        if real in done:
            continue
        done.add(real)
        found.append(path)
        inbox = real.parent.parent / "inbox.md"
        if real.parent.name == "archive" and inbox.is_file():
            queue.append(Path(os.path.relpath(inbox)))
        if path.name == "inbox.md":
            queue += sorted(p for p in path.parent.glob("archive/*.md") if p.is_file())
    return found


def lint_files(paths):
    """Lint paths and their related files; return (errors, warnings). Skips missing files."""
    errors, warnings, seen = [], [], set()
    for path in with_related(paths):
        if path.exists():
            errors += lint_text(path.read_text(encoding="utf-8"), str(path), seen,
                                warnings if path.name == "inbox.md" else None)
    return errors, warnings


class GitError(Exception):
    pass


def git(args, cwd=None):
    try:
        run = subprocess.run(["git", *args], cwd=cwd, capture_output=True)
    except OSError as e:
        raise GitError(f"cannot run git: {e}") from e
    if run.returncode:
        detail = run.stderr.decode("utf-8", "replace").strip()
        raise GitError(detail or f"git {args[0]} failed")
    return run.stdout.decode("utf-8", "replace")


def is_decision_file(path):
    folder, _, name = path.rpartition("/")
    return path == "decisions/inbox.md" or (folder == "decisions/archive" and name.endswith(".md"))


def collect_ids(texts):
    """Map each id to the set of (story key, timestamp) identities that use it."""
    ids = {}
    for text in texts:
        for line in text.splitlines():
            m = HEADER.match(line.rstrip())
            if m:
                ids.setdefault(m.group(1), set()).add((m.group(2), m.group(3)))
    return ids


def base_texts(ref, root):
    try:
        sha = git(["rev-parse", "--verify", "--quiet", "--end-of-options", ref + "^{commit}"],
                  root).strip()
    except GitError as e:
        raise GitError(f"not a commit ({e})") from e
    listed = git(["ls-tree", "-r", "-z", "--name-only", sha, "--", "decisions/"], root)
    return [git(["show", f"{sha}:{path}"], root)
            for path in listed.split("\0") if is_decision_file(path)]


def working_texts(root):
    files = [root / "decisions/inbox.md", *sorted(root.glob("decisions/archive/*.md"))]
    return [f.read_text(encoding="utf-8", errors="replace") for f in files if f.is_file()]


def number(id_):
    return int(id_[2:])


def describe(identities):
    return ", ".join(f"'{story} | {stamp}'" for story, stamp in sorted(identities))


def compare_ids(base, working, ref):
    errors = []
    for id_ in sorted(base, key=number):
        if id_ not in working:
            errors.append(f"{id_}: present at {ref} but removed from inbox and archive "
                          f"(or this branch is behind {ref})")
        elif working[id_] - base[id_]:
            errors.append(f"{id_}: renumbered or collided: {describe(base[id_])} at {ref}, "
                          f"{describe(working[id_] - base[id_])} here")
    highest = max(base, key=number, default=None)
    for id_ in sorted(working.keys() - base.keys(), key=number):
        if highest and number(id_) <= number(highest):
            errors.append(f"{id_}: new id must be greater than {highest}, the highest at {ref}")
        if len(working[id_]) > 1:
            errors.append(f"{id_}: collided: used by {describe(working[id_])}")
    return errors


def split_base(argv):
    """Return (ref, paths). ref is None without --base, and "" when it has no value."""
    ref, paths, args = None, [], iter(argv)
    for arg in args:
        if arg == "--base":
            ref = next(args, "")
        elif arg.startswith("--base="):
            ref = arg.removeprefix("--base=")
        else:
            paths.append(arg)
    return ref, paths


def main(argv):
    ref, given = split_base(argv)
    if ref == "":
        print("--base needs a ref", file=sys.stderr)
        return 1
    errors, root, default = [], None, Path("decisions/inbox.md")
    if ref is not None:
        try:
            root = Path(git(["rev-parse", "--show-toplevel"]).rstrip("\n"))
            default = Path(os.path.relpath(root / default))
        except GitError as e:
            errors.append(f"--base {ref}: {e}")
    paths = [Path(p) for p in given]
    errors += [f"{path}: not found" for path in paths if not path.exists()]
    found, warnings = lint_files(paths or [default])
    errors += found
    if root:
        try:
            base = collect_ids(base_texts(ref, root))
            errors += compare_ids(base, collect_ids(working_texts(root)), ref)
        except GitError as e:
            errors.append(f"--base {ref}: {e}")
    for e in warnings + errors:
        print(e, file=sys.stderr)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
