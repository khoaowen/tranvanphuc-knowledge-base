#!/usr/bin/env python3
"""Move resolved decision inbox entries to the archive (stdlib only, offline).

A resolved entry is one with a `Resolution` field. Its text moves unchanged from
`inbox.md` to `archive/resolved.md`. Nothing is written when the inbox or the
archive fails lint.

Usage: archive_decisions.py [decisions-dir]
       (default: decisions/ beside scripts/)

Exit codes: 0 ok (or nothing to move); 1 lint errors, bad usage, or a file could
not be read or written.
"""

import os
import shutil
import sys
from pathlib import Path

from lint_decisions import FIELD, lint_files

ARCHIVE_HEAD = (
    "# Decision archive",
    "",
    "Resolved entries moved from [the inbox](../inbox.md). Format: "
    "[docs/orchestration/decisions/README.md](../../docs/orchestration/decisions/README.md).",
)


def split_blocks(data):
    """Split into the preamble and one list of lines per `## ` entry."""
    blocks = [[]]
    # str.splitlines, as the linter does: it also breaks on U+2028 and the like.
    for line in data.decode("utf-8").splitlines(keepends=True):
        if line.startswith("## "):
            blocks.append([])
        blocks[-1].append(line.encode("utf-8"))
    return blocks[0], blocks[1:]


def is_resolved(block):
    matches = (FIELD.match(line.decode("utf-8").rstrip()) for line in block)
    return any(m and m.group(1).strip() == "Resolution" for m in matches)


def without_trailing_blanks(lines):
    end = len(lines)
    while end and not lines[end - 1].strip():
        end -= 1
    return lines[:end]


def append(old, blocks, newline):
    """old followed by the blocks, one blank line between each."""
    if old:
        if not old.endswith((b"\n", b"\r")):
            old += newline
        if old.splitlines()[-1].strip():
            old += newline
    texts = []
    for block in blocks:
        text = b"".join(without_trailing_blanks(block))
        texts.append(text if text.endswith((b"\n", b"\r")) else text + newline)
    return old + newline.join(texts)


def replace(path, data):
    """Write data to path through a temp file, so path is never half written."""
    temp = path.with_name(path.name + ".tmp")
    try:
        with open(temp, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        if path.exists():
            shutil.copymode(path, temp)
        os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)


def archive(decisions):
    """Move the resolved entries; return (moved ids, lint errors)."""
    inbox, target = decisions / "inbox.md", decisions / "archive" / "resolved.md"
    if not inbox.is_file():
        return [], []
    errors, _ = lint_files([inbox])
    if errors:
        return [], errors
    data = inbox.read_bytes()
    preamble, blocks = split_blocks(data)
    moved = [block for block in blocks if is_resolved(block)]
    if not moved:
        return [], []
    kept = preamble + [line for block in blocks if not is_resolved(block) for line in block]
    if len(moved) < len(blocks) and is_resolved(blocks[-1]):
        kept = without_trailing_blanks(kept)
    newline = b"\r\n" if b"\r\n" in data else b"\n"
    if target.exists():
        old = target.read_bytes()
    else:
        old = b"".join(line.encode("utf-8") + newline for line in ARCHIVE_HEAD)
    target.parent.mkdir(exist_ok=True)
    # Archive first: a crash in between leaves a duplicate (lint reports it), not a loss.
    replace(target, append(old, moved, newline))
    replace(inbox, b"".join(kept))
    return [block[0].split()[1].decode("ascii", "replace") for block in moved], []


def main(argv):
    if len(argv) > 1 or any(a.startswith("-") for a in argv):
        print("usage: archive_decisions.py [decisions-dir]", file=sys.stderr)
        return 1
    decisions = Path(argv[0]) if argv else Path(__file__).resolve().parent.parent / "decisions"
    try:
        moved, errors = archive(decisions)
    except (OSError, UnicodeDecodeError) as e:
        print(f"{decisions}: {e}", file=sys.stderr)
        return 1
    if errors:
        for e in errors:
            print(e, file=sys.stderr)
        print("nothing written: fix the lint errors first", file=sys.stderr)
        return 1
    print(f"archived {', '.join(moved)}" if moved else "nothing to archive")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
