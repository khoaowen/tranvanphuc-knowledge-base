---
id: 8
type: story
title: "Plan test counts match the suite"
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

# Plan test counts match the suite

## Description

An advisory test compares the test count a plan quotes for a named suite with the number of tests in that suite file, so a stale count is reported instead of found by a retrospective. Closes the prevention step TP-6 of retrospective finding F13. Test only. It is advisory because older plans may quote historical counts.

## Requirements

`covers` is empty: no epic requirement applies. The source is retrospective finding F13 and proposal TP-6. Plans are the `*-plan.md` files under `_bmad-output/`. A plan's Auto Run Result is the text from its `## Auto Run Result` heading to the next `## ` heading. A figure is `N/N pass` on a line that names a `tests/test_<name>.py` file or a `-p 'test_<name>.py'` pattern.

- **R1 — Plans are scanned:** WHEN the test runs, it shall read every `*-plan.md` under `_bmad-output/` that has an `## Auto Run Result` section.
- **R2 — Last figure wins:** WHERE a plan gives several `N/N pass` figures for one named suite, the check shall use the last one.
- **R3 — Count is compared:** The check shall compare N with the number of lines matching `def test_` in the named `tests/test_<name>.py`.
- **R4 — Mismatch warns:** IF N differs from that count, THEN the test shall warn with the plan, the suite, N and the count.
- **R4b — Mismatch passes:** IF N differs from that count, THEN the test shall still pass.
- **R5 — Missing suite file warns:** IF the named suite file does not exist, THEN the test shall warn with the plan and the file.
- **R5b — Missing suite file passes:** IF the named suite file does not exist, THEN the test shall still pass.
- **R6 — Unnamed figures skipped:** IF a figure names no suite file, THEN the check shall ignore it.
- **R7 — Checker flags a mismatch:** WHEN synthetic plan text quotes a count that differs, the checker shall report a mismatch.
- **R7b — Checker accepts a match:** WHEN synthetic plan text quotes the true count, the checker shall report no mismatch.
- **R8 — Existing files unchanged:** The build shall not edit any plan, any existing test, or `scripts/`.

## Invariants & Boundaries

- Must not change: any `*-plan.md`, `scripts/`, `.github/`, existing tests, `decisions/inbox.md`, the retrospective. Fixing the stale 3.6 plan figure is retrospective action item 4, a separate docs change.
- Out of scope: failing on mismatch (a later owner decision), the full-suite total, and git commit checks (TP-7).
- The test reads the repository only. No network, no secrets, no model calls.

## Verification

| Case / ID | Input / Condition | Expected output | Check |
| --- | --- | --- | --- |
| R1, R3 | Synthetic plan with `## Auto Run Result` and `tests/test_x.py: 3/3 pass`, plus a 3-test `test_x.py` in a temp dir | No mismatch reported | Automated test |
| R2 | Same plan with an earlier `2/2 pass` line for the suite, and a later `3/3 pass` | Compared as 3 | Automated test |
| R4, R7 | Plan quotes `12/12 pass`, suite file holds 16 `def test_` | Mismatch reported with plan, suite, 12 and 16; test still passes | Automated test |
| R5 | Plan names a suite file that does not exist | Warning only | Automated test |
| R6 | Figure on a line with no suite file | Ignored | Automated test |
| R1, R4 | The real repository | The 3.6 plan's `12/12 pass` against 16 tests appears as a warning; the test passes | Run the test and read the warning |
| R8 | `git diff --stat` | Only the new test file | Owner or reviewer reads it |

Verify: run `python3 -m unittest discover -s tests`; it passes offline, and the verbose output of the new test names the 3.6 plan's stale figure as an advisory warning.

## References

- parent — `_bmad-output/initiative-tran-van-phuc-knowledge-base/tickets/epic-summary-gate-reliability/epic-summary-gate-reliability.md`, Notes (2026-12-21 decision)
- evidence — `_bmad-output/initiative-tran-van-phuc-knowledge-base/tickets/epic-summary-gate-reliability/epic-summary-gate-reliability-retrospective.md`, F13, TP-6, action item 4
- evidence — `_bmad-output/initiative-tran-van-phuc-knowledge-base/tickets/epic-summary-gate-reliability/tickets/story-gate-a-pending-caption-in-either-run-blocks-pair-confirmatio-plan.md`, Auto Run Result

## Notes

- Build hint: put the test in a new file `tests/test_plan_test_counts.py` (stdlib `unittest`, `re`, `warnings` or stderr). Keep the checker a function that takes plan text and a tests directory, so the synthetic cases need no real plan.
- Decision (2026-12-21, owner, epic Notes): needs a scope exception in the initiative file before the build, as 3.6 did. Do not start until it is recorded.
- Assumption: only one plan (the 3.6 plan) has an `## Auto Run Result` today, so the advisory result is one warning. Confirm at build time.
