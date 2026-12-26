---
id: 17
type: story
title: "Gate: the owner decides the omissions a pair found, without a new run"
parent: epic-summary-gate-reliability
covers: [E3-R2]
context:
  - docs/proposals/long-video-gate-release.md
  - scripts/owner_gate.py
  - scripts/review_summaries.py
  - scripts/draft_omissions.py
  - docs/review-summaries.md
after: [16]
refined: true
hitl: true
risk: high
---

# Gate: the owner decides the omissions a pair found, without a new run

## Description

Today each new omission decision changes the decisions hash and needs two new paid runs, which can report other omissions. After this story the owner's acceptances apply to the two stored results offline, so the list of omissions to decide is finite. This story changes `scripts/`. It is held until the owner records a dated scope exception, and merging needs owner review. Human steps: the owner records that exception, decides each omission, and reviews the merge.

## Requirements

Under E3-R2. Source: the proposal, option C. A "pair" is one provisional run and the final run compared with it. The "offline step" is the new command.

- **R1 — Provisional kept.** Given a final run, when it writes its result, then the provisional result it was compared with is still stored.
- **R2 — No model call.** Given a pair and new acceptances, when the offline step runs, then it repeats the comparison without calling any model.
- **R3 — Confirms.** Given acceptances for every omission either run reported or carried, and no other blocker, when the step runs, then the pair confirms.
- **R4 — Changed input refused.** Given a changed summary, transcript, ledger or gate rules since the pair, when the step runs, then it refuses.
- **R5 — Only new acceptances.** Given a decisions file that differs from the pair's by anything but new `accepted-omitted` model entries, when the step runs, then it refuses.
- **R6 — Entry bounded.** Given a new entry that does not fully contain an omission the pair reported or carried, when the step runs, then it refuses.
- **R7 — To-add.** Given a `to-add` decision, when the step runs, then nothing confirms; a new candidate and a new pair are required.
- **R8 — Other blockers stay.** Given a failing claim, a material concern, a pending caption or an undecided omission, when the step runs, then nothing confirms.
- **R9 — Refusal writes nothing.** Given any refusal, when the step ends, then both stored results are byte for byte unchanged and the reason is printed.
- **R10 — Recorded.** Given a result the step confirms, when it is stored, then it records the old and new decisions hashes and the added entries.
- **R11 — Same release rules.** Given a result the step confirms, when release is checked, then the existing confirmed pair and owner-release record are still required.
- **R12 — Draft from the pair.** Given a stored pair, when omissions are drafted, then every omission either run reported or carried is listed with blank owner fields.
- **R13 — Earlier omissions shown.** Given omissions from earlier candidates, when drafting, then they are listed for information only and add no decision entry.

## Invariants & Boundaries

- Only the owner fills `disposition`, `rationale` and `date`.
- The release rules do not change. No new release path. A final run stays required before anything counts as final.
- The plain-`pass` rule in `queue_state.current_review` and `scripts/fidelity.py` stay unchanged.
- Synthetic fixtures only, built in the tests. No paid or real gate run.
- No change to `videos/`, transcripts, audit files, `.github/` or V-Qfwjo28Zg decisions.

## Scripts and tests touched

- `scripts/owner_gate.py`: the offline step, reusing `reconcile_model_omissions` and `confirm_full`
- `scripts/review_summaries.py`: a command for the step; keeping the provisional result
- `scripts/draft_omissions.py`: draft from the pair; list earlier omissions
- `tests/test_gate_model_omissions.py`: new cases; `test_the_decision_changes_the_hash_and_a_fresh_pair_confirms` stays valid
- `tests/test_gate_reachable.py`, `tests/test_review_summaries.py`, `tests/test_draft_omissions.py`
- `docs/review-summaries.md`: the command and its refusals

## Verification

| Case | Input / Condition | Expected output | Check |
| --- | --- | --- | --- |
| R1, R3, R10 | Pair with different omissions; all accepted | Confirms; hashes and entries recorded | Automated test |
| R2 | Model client that raises on any call | Step still completes | Automated test |
| R5, R6, R9 | Edited old entry; entry shorter than its omission | Refused; files unchanged | Negative test |
| R11 | Confirmed result with no owner-release record | Not publishable | Negative test |
| R12, R13 | Draft from a pair and an earlier candidate | Pair omissions drafted blank; earlier ones only listed | Automated test |
| Blocks: new contradiction | Either run holds an unreviewed contradiction | No confirmation, no release | Negative test |
| Blocks: undecided omission | One reported omission left undecided | No confirmation, no release | Negative test |
| Blocks: to-add | One omission decided `to-add` | No confirmation, no release | Negative test |
| Blocks: changed input | Summary, transcript, ledger or rules changed | Refused; no release | Negative test |
| Blocks: edited sample | The sample does not exist yet | Tested in story 3.18 | None here |

Verify: run `python3 -m unittest discover -s tests`; all pass offline, and the R5 and R6 cases fail when their checks are reverted.

## References

- source — `docs/proposals/long-video-gate-release.md`, "Option C", "Recommendation", open question 7
- parent — `_bmad-output/initiative-tran-van-phuc-knowledge-base/tickets/epic-summary-gate-reliability/epic-summary-gate-reliability.md`, Requirements E3-R2
- evidence — `decisions/inbox.md`, D-292, D-300

## Notes

- Decision (2026-12-26, owner): "Accept as recommended" on the proposal: build C after B.
- Unknown: The owner has not recorded a dated scope exception for this story in the initiative file.
- Scope exception: the initiative Boundaries exclude changes to review tooling. Do not start the build until the owner adds a dated exception there.
- Owner review: this changes the publish gate in `scripts/`, so the owner reviews it before merge.
- Open question: does the 2.9l amendment apply to a pass reached under new rules with decisions made after the pair? The proposal asks and recommends nothing (inbox D-311). This story does not amend 2.9.
- Known limit: an omission neither run reported stays unseen; story 3.18 adds the owner-read sample.
- High-risk check beyond the criteria: edit the stored provisional result in a scratch copy and confirm the step does not confirm from it.
