---
id: 13
type: story
title: "High-risk plans record a thorough review"
parent: epic-summary-gate-reliability
covers: []
context:
  - _bmad-output/initiative-tran-van-phuc-knowledge-base/tickets/epic-summary-gate-reliability/epic-summary-gate-reliability-retrospective.md
after: []
refined: true
hitl: true
risk: low
---

# High-risk plans record a thorough review

## Description

An advisory test warns when a built or done plan has `risk: high` and no review beyond `quick`, unless the plan carries an owner waiver. Closes the prevention step TP-4 of retrospective finding F7. Test only. Human step: the owner decides, plan by plan, whether to review or waive the legacy plans; the build never writes a waiver.

## Requirements

`covers` is empty. The source is retrospective finding F7 and proposal TP-4. A plan is any `*-plan.md` under `_bmad-output/`.

- **R1 — Plans are scanned:** WHEN the test runs, it shall read the frontmatter of every `*-plan.md` under `_bmad-output/`.
- **R2 — Gap warns:** IF a plan has `risk: high`, a `status` of `built` or `done`, no `lenses_ran` entry other than `quick`, and no `review_waiver`, THEN the test shall warn with the plan.
- **R3 — Waiver accepted:** IF a plan has `review_waiver` with an owner and a date, THEN the test shall not warn for it.
- **R4 — Warning only:** The test shall pass whether or not it warns.
- **R5 — No allow-list:** The test shall hold no list of exempt plans.
- **R6 — Checker is a function:** The check shall take frontmatter text, so synthetic cases need no real plan.
- **R7 — Existing files unchanged:** The build shall not edit any plan, `scripts/` or any existing test.

## Invariants & Boundaries

- Must not change: every `*-plan.md`, `scripts/`, `.github/`, existing tests.
- Out of scope: failing on a gap. Legacy plans 3.1, 3.2, 3.4 and 3.5 would warn today. Turning the warning into a failure needs an owner decision after they are reviewed or waived.
- The build does not add `review_waiver` to any plan; only the owner does.

## Verification

| Case / ID | Input / Condition | Expected output | Check |
| --- | --- | --- | --- |
| R2 | `risk: high`, `status: built`, `lenses_ran: [quick]` | Warning naming the plan | Automated test |
| R2 | Same with `lenses_ran: []` | Warning | Automated test |
| R3 | Same with `review_waiver: owner, 2026-12-21` | No warning | Automated test |
| R2 | `risk: high`, thorough lens present | No warning | Automated test |
| R2 | `risk: low`, `lenses_ran: [quick]` | No warning | Automated test |
| R4 | The real repository | Warnings for the legacy plans; test passes | Run the test and read the output |
| R7 | `git diff --stat` | Only the new test file | Owner or reviewer reads it |

Verify: run `python3 -m unittest discover -s tests`; it passes offline.

## References

- parent — `_bmad-output/initiative-tran-van-phuc-knowledge-base/tickets/epic-summary-gate-reliability/epic-summary-gate-reliability.md`, Notes
- evidence — `_bmad-output/initiative-tran-van-phuc-knowledge-base/tickets/epic-summary-gate-reliability/epic-summary-gate-reliability-retrospective.md`, F7, TP-4

## Notes

- Build hint: new file `tests/test_plan_review_lenses.py`.
- Assumption: plan frontmatter keys are `risk`, `status`, `lenses_ran`, as the retrospective read them; confirm at build time and name any plan whose keys differ.
- Decision (2026-12-21, owner, epic Notes): needs a scope exception in the initiative file before the build.
