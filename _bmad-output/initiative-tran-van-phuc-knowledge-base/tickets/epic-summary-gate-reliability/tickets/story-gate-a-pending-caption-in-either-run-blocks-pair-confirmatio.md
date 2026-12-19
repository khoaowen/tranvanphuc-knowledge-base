---
id: 6
type: story
title: "Gate: a pending caption in either run blocks pair confirmation"
parent: epic-summary-gate-reliability
covers: [E3-R2]
context:
  - _bmad-output/initiative-tran-van-phuc-knowledge-base/tickets/epic-summary-gate-reliability/epic-summary-gate-reliability-retrospective.md
  - _bmad-output/initiative-tran-van-phuc-knowledge-base/tickets/epic-summary-gate-reliability/tickets/story-gate-owner-caption-gap-decisions-hold-when-a-run-maps-eviden-plan.md
after: [5]
refined: true
hitl: true
risk: high
---

# Gate: a pending caption in either run blocks pair confirmation

## Description

Today two runs that leave the same caption undecided and uncovered agree with each other, so the pair reads `confirmed: true` on a `fail`. After this story such a pair does not confirm, so "confirmed" always means every caption is settled or covered. Closes retrospective finding F1 of epic 3. The owner reviews each existing test the build changes.

## Requirements

All under E3-R2. A caption is pending when no live decision settles it and the run's quotes do not cover it (3.5, R4).

- **R1 — Shared pending blocks:** WHEN both runs leave the same caption pending, the pair confirmation shall not confirm.
- **R2 — Either run blocks:** IF either run has a pending caption, THEN the pair confirmation shall not confirm.
- **R3 — Pending is reported:** WHERE the pair does not confirm because of a pending caption, the result shall list each pending range for the owner.
- **R4 — Settled pairs still confirm:** WHEN every caption is settled or covered in both runs and the runs otherwise agree, the pair confirmation shall confirm.
- **R5 — Verdict untouched:** The gate shall leave the verdict of each run unchanged by this rule.
- **R6 — Rules version:** The gate shall not reuse a result stored under the previous rules version.
- **R7 — Changed tests listed:** The plan shall list each existing assertion the build changes, with the reason.
- **R8 — No other test changes:** The build shall change no existing assertion outside the pending-caption rule.

## Invariants & Boundaries

- A gap or `reviewed` decision never settles a model omission, and the reverse (3.4, 3.5).
- Must not change: `scripts/fidelity.py`, the plain-`pass` rule in `queue_state.current_review`, the `N accepted omission(s)` wording, release records, `videos/`, transcripts, V-Qfwjo28Zg artifacts, 2.9.
- Synthetic fixtures only. No paid or real gate run, no publishing.

## Verification

Each pair case evaluates one summary, transcript and decisions file twice. No model calls.

| Case / ID | Input / Condition | Expected output | Check |
| --- | --- | --- | --- |
| R1 | Same never-decided caption uncovered in both runs | Not confirmed, range listed | Negative test |
| R2 | Pending in the delta run only, then the full run only | Not confirmed both times | Negative test |
| R3 | Any non-confirming case above | Each pending range listed | Automated test |
| R4 | Every caption settled or covered, runs agree | Confirmed | Automated test |
| R5 | Cases above | Each run's verdict identical to before | Automated test |
| R6 | Result stored under the previous rules version | Not reused | Automated test |
| R7 | The plan | Lists each changed assertion and its reason | Owner reads it |

Verify: run `python3 -m unittest discover -s tests`; all pass offline, and the pending-caption cases fail when the new check is reverted.

## References

- parent — `_bmad-output/initiative-tran-van-phuc-knowledge-base/tickets/epic-summary-gate-reliability/epic-summary-gate-reliability.md`, Requirements E3-R2
- evidence — `_bmad-output/initiative-tran-van-phuc-knowledge-base/tickets/epic-summary-gate-reliability/epic-summary-gate-reliability-retrospective.md`, F1
- evidence — `_bmad-output/initiative-tran-van-phuc-knowledge-base/tickets/epic-summary-gate-reliability/tickets/story-gate-owner-caption-gap-decisions-hold-when-a-run-maps-eviden-plan.md`, Review Triage Log and Implementation Notes (R4 entry)

## Notes

- Decision (2026-12-19, owner): option 2 on retrospective finding F1. Tighten pair confirmation so a pending caption in either run blocks it.
- Open question: the 3.5 plan found that a stricter rule fails 9 existing tests outside 3.5's change. Do they encode intended agreement behaviour, or only the old fixtures? The build lists each one and the owner decides before any is changed.
- Decision (2026-12-19, owner): this is story 3.6 in epic 3, which reopens the epic closed on 2026-12-18.
- Scope exception: the initiative Boundaries exclude changes to review tooling. The owner has not recorded an exception for 3.6, so do not start the build until the owner adds one in the initiative file, as for 3.1 to 3.5.
- High-risk check beyond the criteria: revert the new check in a scratch copy and confirm the R1 and R2 tests fail.
