---
id: 14
type: story
title: "Cited commits are reachable from main"
parent: epic-summary-gate-reliability
covers: []
context:
  - _bmad-output/initiative-tran-van-phuc-knowledge-base/tickets/epic-summary-gate-reliability/epic-summary-gate-reliability-retrospective.md
  - _bmad-output/initiative-tran-van-phuc-knowledge-base/tickets/epic-summary-gate-reliability/tickets/story-gate-a-pending-caption-in-either-run-blocks-pair-confirmatio-plan.md
after: []
refined: true
hitl: false
risk: low
---

# Cited commits are reachable from main

## Description

An advisory test checks that every commit a built or done plan cites is an ancestor of `origin/main`, so a squash-merge cannot leave the plan pointing at branch-only commits. Closes the prevention step TP-7 of retrospective finding F14. Test only.

## Requirements

`covers` is empty. The source is retrospective finding F14 and proposal TP-7. A cited commit is every backticked 7 to 40 character hex token in a plan whose `status` is `built` or `done`, whatever words surround it (owner decision 2026-12-22, option B). A finding is an advisory warning only.

- **R1 — Citations found:** WHEN the test runs, it shall extract cited commits from each built or done plan under `_bmad-output/`.
- **R2 — Ancestry checked:** The check shall run `git merge-base --is-ancestor <sha> origin/main` for each cited commit.
- **R3 — Unreachable warns:** IF a commit is not an ancestor, or does not resolve, THEN the test shall warn with the plan and the commit.
- **R4 — Warning only:** The test shall pass whether or not it warns.
- **R5 — Shallow skips:** IF the clone is shallow, or `origin/main` does not resolve, THEN the test shall skip the git cases.
- **R6 — Checker is a function:** The extraction shall take plan text, so synthetic cases need no real plan or repository.
- **R7 — Existing files unchanged:** The build shall not edit any plan, `scripts/` or any existing test.

## Invariants & Boundaries

- Must not change: every `*-plan.md`, `scripts/`, `.github/`, existing tests.
- Out of scope: rewriting any plan, and failing on a gap.
- The test reads the repository only through local `git`. No network, no fetch, no secrets.

## Verification

| Case / ID | Input / Condition | Expected output | Check |
| --- | --- | --- | --- |
| R1 | Text "commits `e533c29` and `dcc0dd7`" in a done plan | Both extracted | Automated test |
| R1 | Same text in a plan with another status | Nothing extracted | Automated test |
| R2, R3 | Temp repository, one commit on `origin/main`, one on a side branch | Only the side-branch commit warns | Automated test |
| R5 | Shallow temp clone | Git cases skipped | Automated test |
| R3 | The real repository, if the clone is full | The 3.6 plan's `e533c29` and `dcc0dd7` appear as warnings | Run the test and read the output |
| R7 | `git diff --stat` | Only the new test file | Owner or reviewer reads it |

Verify: run `python3 -m unittest discover -s tests`; it passes offline.

## References

- parent — `_bmad-output/initiative-tran-van-phuc-knowledge-base/tickets/epic-summary-gate-reliability/epic-summary-gate-reliability.md`, Notes
- evidence — `_bmad-output/initiative-tran-van-phuc-knowledge-base/tickets/epic-summary-gate-reliability/epic-summary-gate-reliability-retrospective.md`, F14, TP-7

## Notes

- Build hint: new file `tests/test_plan_commit_refs.py`; build temp repositories at runtime.
- Assumption: a `status` key exists in plan frontmatter as the retrospective read it. Confirm at build time.
- Decision (2026-12-21, owner, epic Notes): needs a scope exception in the initiative file before the build.
- Decision (2026-12-22, owner): option B (context logged as inbox D-071). Every backticked 7 to 40 character hex token in a built or done plan counts as a cited commit; advisory warning only. Replaces the earlier rule that required the word `commit` or `commits` before the token.
