---
title: 'Cited commits are reachable from main'
type: feature
ticket: '14'
created: '2026-12-23'
status: built
baseline_revision: '916319e35c7b13f14becfec0dfcaaddc0a997a9a'
route: full
route_source: auto
risk: low
review: quick
review_source: pinned
lenses_ran: [quick]
review_loop_iteration: 0
followup_review_recommended: false
context:
  - _bmad-output/initiative-tran-van-phuc-knowledge-base/tickets/epic-summary-gate-reliability/epic-summary-gate-reliability-retrospective.md
  - _bmad-output/initiative-tran-van-phuc-knowledge-base/tickets/epic-summary-gate-reliability/tickets/story-gate-a-pending-caption-in-either-run-blocks-pair-confirmatio-plan.md
warnings: []
deferred:
  - summary: >-
      Inbox entries D-110 to D-112 fail the base-branch id check because origin/main already holds D-105.
    evidence: |-
      lint_decisions.py with --base origin/main reports "new id must be greater than D-105" for new entries; the invocation limited ids to D-071..D-079 (D-053 predicted this).
    location: >-
      decisions/inbox.md
    severity: medium
---

<intent-contract>

## Intent

**Problem:** A squash-merge leaves built or done plans citing commits that exist only on a deleted story branch (retrospective finding F14, proposal TP-7).

**Approach:** Add an advisory test that warns for every cited commit that is not an ancestor of `origin/main`. Per the owner decision of 2026-12-22 (option B), a cited commit is every backticked 7 to 40 character hex token in a built or done plan.

## Boundaries & Constraints

**Always:** Warning only; the test never fails on a finding. Read the repository only through local `git`: no network, no fetch, no secrets. Temporary repositories are built at runtime. Standard library `unittest` only.

**Never:** Edit any existing plan, `scripts/`, `.github/` or an existing test. Rewrite a citation. Fail on a gap.

## I/O & Edge-Case Matrix

| ID | Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----|----------|--------------|---------------------------|----------------|
| R1 | Cited tokens | done or built plan (status quoted or not) with two backticked hex tokens, with or without the word "commit" | Both extracted, once each | No error expected |
| R1 | Other status | same text, other or no status, or no frontmatter | Nothing extracted | No error expected |
| R1 | Not a token | 6 or 41 hex characters, unbackticked hex, or a backtick span holding more than the token | Nothing extracted | No error expected |
| R2, R3 | Side branch | temp repo: one commit on `origin/main`, one on a side branch | Only the side-branch commit warns, naming plan and commit | No error expected |
| R3 | Unresolved | a token that names no object | Warns | git non-zero exit counts as unreachable |
| R4 | Warnings present | any finding | Test passes | No error expected |
| R5 | Cannot check | shallow clone, or `origin/main` missing | Git cases skipped | Skip, not fail |

</intent-contract>

## Code Map

- `tests/test_plan_commit_refs.py` -- new file, the only code change.
- `tests/test_plan_test_counts.py` -- pattern to follow, read only: pure checker on plan text, `describe`, advisory loop printing `ADVISORY ...` to stderr plus `warnings.warn`.
- `_bmad-output/` -- plans are `*-plan.md` (ticket plans) and `plan-*.md` (older ones); frontmatter `status` may be quoted.

## Tasks & Acceptance

**Execution:**
- [x] `tests/test_plan_commit_refs.py` -- add a pure extraction function over plan text, a reachability check over a repository path, synthetic cases for every matrix row and one advisory real-repository test -- delivers R1 to R6.

**Acceptance Criteria:**
- R1: WHEN the test runs, it shall extract cited commits from each built or done plan under `_bmad-output/`, both file name patterns.
- R2: The check shall run `git merge-base --is-ancestor <sha> origin/main` for each cited commit.
- R3: WHEN run in this full clone, the output shall warn for the 3.6 plan with e533c29 and with dcc0dd7.
- R6: The extraction shall take plan text, so synthetic cases need no real plan or repository.
- R7: The build shall leave every existing plan, `scripts/` and existing test unchanged.

## Implementation Notes

2026-12-23: added `tests/test_plan_commit_refs.py` (14 tests). Its run passes and, on the real repository, warns only for the two branch-only commits of the 3.6 plan. Full suite: 848 tests, OK. No existing plan, script, workflow or test was edited by the build.

## Plan Change Log

## Review Triage Log

### 2026-12-23 — Review pass
- verdicts: 1 findings — high 0, medium 1, low 0, false 0, maybe-false 0
- findings:
  - `[medium]` `[defer]` New inbox ids D-110 to D-112 are below D-105 on origin/main, so the base-branch lint rejects them — confirmed by running it; the invocation limits ids to D-071..D-079, so renumbering is excluded; logged as D-112; the CI workflow does not pass `--base` today.

## Design Notes

A token counts only when it is the whole backtick span. Ranges, commands and abbreviated SHA-256 values with an ellipsis are therefore not citations. A regular expression such as a backtick, 7 to 40 hex characters, a backtick is enough.

Do not write backticked hex tokens into this plan: it is itself scanned once built. Write synthetic tokens only in the test file.

Temporary repositories must not inherit the caller's git environment: drop `GIT_DIR`-style variables, ignore global and system config, set an identity per command. A shallow clone of a local repository needs a `file://` URL with `--depth 1`. CI checkouts are shallow, so the real-repository test skips there.

## Verification

**Commands:**
- `python3 -m unittest discover -s tests -p 'test_plan_commit_refs.py'` -- expected: passes, printing advisory warnings for the 3.6 plan.
- `python3 -m unittest discover -s tests` -- expected: passes offline.
- `git status --short` -- expected: no existing plan, script or test modified.

## Auto Run Result

Status: built

Summary: an advisory test warns for every backticked 7 to 40 character hex token, in a built or done plan, that is not an ancestor of origin/main. The story requirement now states the owner's option B.

Files changed:
- tests/test_plan_commit_refs.py: new checker and its tests.
- the story file for 3.14: requirement definition and a dated decision note.
- decisions/inbox.md: entries D-110 to D-112.
- this plan.

Review: quick lens, 1 finding. No patches, 1 deferred (base-branch id check, medium), none rejected. Follow-up review recommended: no.

Verification:
- tests/test_plan_commit_refs.py: 14/14 pass; the real repository warns only for e533c29 and dcc0dd7 in the 3.6 plan.
- Full suite: 848 tests, OK.
- lint_decisions.py on the inbox passes. With --base origin/main it fails on the new ids (see deferred).

Residual risks:
- The real-repository case skips in shallow clones, so CI reports nothing.
- A stale local origin/main can warn about commits already on main.
- A backticked hex-looking token that is not a commit will also warn.