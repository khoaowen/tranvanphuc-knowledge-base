---
title: 'Resolved inbox entries are archived'
type: feature
ticket: '15'
created: '2026-12-22'
status: built
baseline_revision: '9f0d523f55562e6e28b42147409fabab2eb0accd'
route: 'full'
route_source: 'auto'
risk: 'medium'
review: 'quick'
review_source: 'pinned'
lenses_ran: ['quick']
review_loop_iteration: 0
followup_review_recommended: false
context:
  - scripts/lint_decisions.py
  - docs/orchestration/decisions/README.md
  - decisions/inbox.md
  - _bmad-output/initiative-tran-van-phuc-knowledge-base/tickets/epic-summary-gate-reliability/epic-summary-gate-reliability-retrospective.md
warnings: []
deferred:
  - summary: >-
      The coordinator prompt still says to move "applied" entries and does not mention the Resolution field or the archive script.
    evidence: |-
      docs/orchestration/coordinator-prompt.md, "After my reply"; a coordinator following it may leave resolved entries open in the inbox with no warning.
    location: >-
      docs/orchestration/coordinator-prompt.md
    severity: medium
---

<intent-contract>

## Intent

**Traces:** none (story `covers` is empty; R1-R8 below are the story's own requirement ids)

**Problem:** Resolved entries stay in `decisions/inbox.md` as `open` because `Status` has no resolved value, so digests count them as open (retrospective F16, TP-8).

**Approach:** Move resolved entries (those with a `Resolution` field) to `decisions/archive/` with a new script; have the linter lint the archive, check ids across both files and warn about resolved entries left in the inbox.

## Boundaries & Constraints

**Always:** `Status` values stay `open`, `blocked`, `built-on-default`. Entry text never changes, only its file; ids and the id format stay. Stdlib only, offline. Tests build inbox and archive in a temp directory at runtime.

**Never:** Touch `.github/` or `scripts/scan_secrets.py`. No `resolved` Status value. No change to the `--base` comparison (story 3.10). Edit no existing entry. No new entry may carry a `Resolution` field.

## I/O & Edge-Case Matrix

| ID | Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----|----------|--------------|---------------------------|----------------|
| R1 | Enum unchanged | `Status: resolved` | Lint error, invalid Status | Exit 1 |
| R2 | Resolved in inbox | Inbox entry with `Resolution` | Warning on stderr naming the id, exit 0 | None |
| R3 | Archive linted | Bad entry, or id twice, in `archive/*.md` | Exit 1; also when only the inbox path is given (as CI does) | Names file and id |
| R4 | Cross-file id | Same id in inbox and archive | Exit 1 naming the id | None |
| R5 | Archive move | One resolved and one open inbox entry | Resolved block in archive byte for byte; open entry and preamble stay byte for byte | None |
| R5 | Existing archive | Archive already holds entries | New blocks appended, old bytes kept | None |
| R5 | Unsafe input | Lint errors, e.g. id already in archive | Nothing written | Exit 1 with errors |
| R6 | Idempotent | Run twice, or nothing resolved, or no inbox | No file changes or creations, exit 0 | None |

</intent-contract>

## Code Map

- `scripts/lint_decisions.py` -- `HEADER`, `FIELD`, `lint_text(text, name)` (its `seen` set is per file), `main(argv)` (default `decisions/inbox.md`, resolved from the repo root in `--base` mode). Reuse `HEADER`/`FIELD`/`lint_text` from the archiver by import.
- `tests/test_lint_decisions.py` -- read-only; must keep passing. `tests/test_lint_decisions_base.py` -- must keep passing; has temp-repo helpers.
- `.github/workflows/lint-decisions.yml` -- read-only; runs `lint_decisions.py decisions/inbox.md`.
- `docs/orchestration/decisions/README.md` -- `## Lifecycle` section at the end.
- `decisions/inbox.md` -- holds resolved D-002, D-003, D-008, D-009 (the only entries with `Resolution`); owner approved moving exactly these on 2026-12-22.

## Tasks & Acceptance

**Execution:**
- [x] `scripts/lint_decisions.py` -- share the seen-ids state across files, include `archive/*.md` beside a linted inbox (and the inbox beside a linted archive file), warn for `Resolution` entries in an inbox; update the docstring -- R2-R4
- [x] `scripts/archive_decisions.py` -- new: `archive_decisions.py [decisions-dir]` (default `decisions/` beside `scripts/`) moves resolved entries to `archive/resolved.md` -- R5, R6
- [x] `tests/test_archive_decisions.py` -- new: cover every matrix row -- R1-R6
- [x] `docs/orchestration/decisions/README.md` -- rewrite Lifecycle: archived is the end state; no `approved`/`applied`/`superseded` as Status values -- R7
- [x] `decisions/inbox.md`, `decisions/archive/resolved.md` -- run the script to move D-002, D-003, D-008, D-009 -- R8

**Acceptance Criteria:**
- R7: The README Lifecycle shall name moving a resolved entry to `decisions/archive/` with the script as the end state, and shall name no Status value outside `open`, `blocked`, `built-on-default`.
- R8: WHEN the move is committed, `decisions/archive/resolved.md` shall hold exactly D-002, D-003, D-008 and D-009, each byte for byte as in the baseline inbox, and the inbox shall keep every other baseline entry unchanged.

## Implementation Notes

## Plan Change Log

## Review Triage Log

### 2026-12-22 — Review pass
- verdicts: 3 findings — high 0, medium 1, low 2, false 0, maybe-false 0
- findings:
  - `[low]` `[patch]` The preamble lost its blank line when every entry was resolved -- trim only when an entry is kept; test asserts the inbox bytes.
  - `[low]` `[patch]` The archiver split lines differently from the linter (U+2028 and similar) -- now splits with `str.splitlines`; test added.
  - `[medium]` `[defer]` The coordinator prompt describes the old lifecycle -- agent-instruction file, not patched from review (D-092).

## Design Notes

- An entry block runs from a `## ` line to the next `## ` line (the linter's boundary). Trailing blank lines are separators, not entry text: blocks are joined with one blank line.
- Read and write bytes, splitting with `bytes.splitlines(keepends=True)`, so line endings and non-ASCII text are untouched.
- The decision record must survive a crash: write the archive first, then the inbox, each via a temp file and `os.replace`. A crash between leaves a duplicate, which the linter reports.
- A new archive file starts with a `# Decision archive` heading and a link to the README.

## Verification

**Commands:**
- `python3 -m unittest discover -s tests` -- expected: all pass, offline
- `python3 scripts/lint_decisions.py decisions/inbox.md` -- expected: exit 0, no resolved warnings
- `python3 scripts/lint_decisions.py --base origin/main` -- expected: exit 0
- `python3 scripts/archive_decisions.py` (second run) -- expected: no change

## Auto Run Result

Status: built

**Summary:** Resolved inbox entries now move to `decisions/archive/` with `scripts/archive_decisions.py`. The linter checks the archive with the inbox, requires unique ids across both, and warns about a resolved entry left in the inbox. D-002, D-003, D-008 and D-009 are archived (owner approval, 2026-12-22).

**Files changed:**
- `scripts/lint_decisions.py` -- archive linting, cross-file ids, resolved warning.
- `scripts/archive_decisions.py` -- new archiver.
- `tests/test_archive_decisions.py` -- new tests.
- `docs/orchestration/decisions/README.md` -- Lifecycle ends in the archive.
- `decisions/inbox.md`, `decisions/archive/resolved.md` -- the move, plus new entries D-090 to D-092.
- this plan.

**Review (quick, 3 findings):** patched 2 low; deferred 1 medium (coordinator prompt); rejected none.

**Follow-up review recommended:** false.

**Verification:**
- `python3 -m unittest discover -s tests` -- 825 tests, OK. It prints an advisory warning about the 3.6 plan's test count, which this change does not touch.
- `python3 scripts/lint_decisions.py decisions/inbox.md` and `--base origin/main` -- exit 0, no output. `origin/main` was not fetched in this run.
- `python3 scripts/archive_decisions.py` after the move -- nothing to archive.
- Compared with the baseline inbox: the four archived entries, every kept entry and the preamble are identical.

**Residual risks:**
- CI runs only `tests/test_lint_decisions.py`, so the archive tests run locally only until a workflow change (story 3.12 adds a full-suite job).
- A branch that edits one of the four moved entries will conflict when merged.
- R7 asks for an owner or reviewer to read the README; R8 asks the owner to read the move.
