---
title: 'Inbox ids are checked against the base branch'
type: feature
ticket: '10'
created: '2026-12-22'
status: built
baseline_revision: '13106a7bcfcf4fc8f0d761d9da5be7eb601f210c'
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
  - _bmad-output/initiative-tran-van-phuc-knowledge-base/tickets/epic-summary-gate-reliability/epic-summary-gate-reliability-retrospective.md
warnings: []
deferred: []
---

<intent-contract>

## Intent

**Traces:** none (story `covers` is empty; R1-R9 below are the story's own requirement ids)

**Problem:** `scripts/lint_decisions.py` checks id uniqueness inside one file only, so ids that collide or get renumbered across branches are not seen (retrospective F9).

**Approach:** Add a `--base <ref>` mode that compares the working `decisions/inbox.md` and `decisions/archive/*.md` with the same files at the base ref. Script and test only.

## Boundaries & Constraints

**Always:** Ids stay numeric; the pattern `D-\d{3,}` does not change (R9). Without `--base`, behaviour, output and exit codes are unchanged (R8). Stdlib only, offline. Tests build git repositories in a temp directory at runtime.

**Never:** Touch `.github/` (CI wiring is story 3.11), `scripts/scan_secrets.py`, the README, `tests/test_lint_decisions.py`. No branch-namespaced ids (owner declined). No archiving (story 3.15). The build adds its own entries to `decisions/inbox.md` as the run requires, and edits no existing entry.

## I/O & Edge-Case Matrix

| ID | Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----|----------|--------------|---------------------------|----------------|
| R1 | Base read | `--base <ref>` | Base inbox read with `git show <ref>:decisions/inbox.md` | git failure: exit 1 |
| R2 | Renumbered or collided | Base `D-001 \| a`, working `D-001 \| b`, or other timestamp | Exit 1, names D-001 | No error expected |
| R3 | Low new id | Base max D-005, working adds D-003 | Exit 1, names D-003 | No error expected |
| R3 | Higher new id | Base max D-005, working adds D-006 | Exit 0 | No error expected |
| R4 | Removed | Base D-002 absent from working inbox and archive | Exit 1, names D-002 | No error expected |
| R5 | Archived | Base D-009 moved to archive, working adds D-010 | Exit 0; base archive ids count toward the max | No error expected |
| R6 | No base inbox | Ref has no `decisions/inbox.md` | Exit 0 | Treated as empty |
| R7 | Bad ref | `--base nope` | Exit 1, names `nope` | No traceback |
| R8 | Plain mode | No `--base` | As before | As before |

</intent-contract>

## Code Map

- `scripts/lint_decisions.py` -- `HEADER` (id, story key, timestamp groups) is the identity to reuse; `lint_text` stays as is; `main(argv)` treats every argument as a path, default `decisions/inbox.md`, errors to stderr, returns 0/1. Docstring holds usage.
- `tests/test_lint_decisions.py` -- read-only; its `GOOD` entry shows a valid entry; imports via `sys.path` to `scripts/`.
- `.github/workflows/lint-decisions.yml` -- read-only; runs only the old test file and plain mode.

## Tasks & Acceptance

**Execution:**
- [x] `scripts/lint_decisions.py` -- add `--base <ref>` (also `--base=<ref>`), the git reads and the comparison; update the docstring -- R1-R7
- [x] `tests/test_lint_decisions_base.py` -- new file, one test per matrix row on temp git repositories -- R2-R7

**Acceptance Criteria:**
- R7: IF `--base` has no value, THEN the linter shall exit 1 with a message naming `--base`.
- R8: WHERE `--base` is absent, the linter shall pass the unchanged tests in `tests/test_lint_decisions.py`.
- R1: WHEN `--base` is given, the linter shall also run the plain checks on the paths given (default inbox).

## Implementation Notes

- With `--base`, the default inbox path is resolved from the repository root, so the plain checks also run from a subdirectory.
- The comparison always covers the repository's inbox and archive; paths given on the command line get the plain checks only.
- `tests/test_lint_decisions_base.py` also has tests for R1 and R8.
- Manual check run in this worktree, not a scratch clone (inbox D-050, renumbered from D-035 to stay in this run's id range).

- Added a note to story 3.11: CI needs the base commit in its checkout, and should run the new test file.

## Plan Change Log

## Review Triage Log

### 2026-12-22 — Review pass
- verdicts: 4 findings — high 0, medium 1, low 2, false 1, maybe-false 0
- findings:
  - `[medium]` `[patch]` A new id used by two different entries, one in the inbox and one in the archive, passed -- `compare_ids` checked only the number; added a "collided" error for a new id with two identities, with a test.
  - `[low]` `[patch]` Swapping ids between entries that share story key and timestamp is unseen -- real (D-002 to D-005 share both), but R2 defines identity that way, so the code is unchanged; the docstring now states the limit.
  - `[low]` `[patch]` A branch behind `<ref>` is told entries were "removed" -- comparing at `<ref>` follows R1-R4 (D-051); the message now adds that the branch may be behind.
  - `[false]` `[reject]` D-051 should have been CRITICAL and stopped the story as a spec contradiction -- R1-R5 consistently say base ref, and in a PR merge checkout the merge base of the ref and HEAD is the ref, so the Description and requirements give the same result in the intended CI use. D-051 records the reasoning for the owner to overturn.

## Design Notes

- Identity of an entry is (story key, timestamp) from `HEADER`. Collect `id -> set of identities` for base and for working, each over inbox plus archive. For a base id: no working identity means removed (R4); a working identity not among the base ones means renumbered (R2). A working id unknown to the base must be numerically greater than the highest base id (R3, R5). This also catches a new entry that reuses an archived id.
- The base is `<ref>` itself, as R1 says, not `git merge-base`: comparing at the fork point would miss an id added to main since. A branch behind main therefore reports main's newer ids as missing until it merges main.
- Check the ref with `git rev-parse --verify --quiet --end-of-options <ref>^{commit}`. List base files with `git ls-tree` so "file absent" (R6) is told apart from a failed read. A missing base inbox is an empty inbox; base archive files still count.
- Resolve working files from `git rev-parse --show-toplevel`, so a run from a subdirectory does not report every id as removed.
- Archive means `decisions/archive/*.md`, not nested folders.

## Verification

**Commands:**
- `python3 -m unittest discover -s tests` -- expected: all pass, offline
- `python3 scripts/lint_decisions.py --base origin/main` -- expected: exit 0 on this branch

**Manual checks (if no CLI):**
- In a scratch clone of this repository, renumber an entry that exists on main, run `--base origin/main`, and read the output: it names the id and exits 1.

## Auto Run Result

Status: built

**Summary:** `scripts/lint_decisions.py` has a new `--base <ref>` mode that fails on renumbered, collided, removed or too-low ids against the base ref. Plain mode is unchanged. CI wiring is story 3.11.

**Files changed:**
- `scripts/lint_decisions.py` -- the `--base` mode and docstring.
- `tests/test_lint_decisions_base.py` -- new tests on temporary git repositories.
- `decisions/inbox.md` -- added D-050 to D-053; no existing entry changed.
- `story-ci-passes-the-pr-base-to-the-inbox-lint.md` -- one note for story 3.11.
- this plan.

**Review (quick, 4 findings):** patched 1 medium and 2 low; deferred none. Rejected 1 as false: D-051 rated CRITICAL (reason in the triage log).

**Follow-up review recommended:** false.

**Verification:**
- `python3 -m unittest discover -s tests` -- 811 tests, OK, after the patches. It prints an advisory warning about the 3.6 plan's test count, which this change does not touch.
- `python3 scripts/lint_decisions.py --base origin/main decisions/inbox.md` -- exit 0. `origin/main` was not fetched in this run.
- Manual check, in this worktree and not a scratch clone (D-050): renumbering D-010 gave exit 1 naming D-010, then the inbox was restored.

**Residual risks:**
- A swap of ids between entries with the same story key and timestamp is not detected.
- With reserved id ranges, a branch using a lower range fails once a higher one is on the base (D-053). This run's ids D-050 to D-053 put lower unmerged ids in that position.
