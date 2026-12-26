---
id: 16
type: story
title: "Gate: a contradiction review is tied to the disputed caption"
parent: epic-summary-gate-reliability
covers: [E3-R1, E3-R2]
context:
  - docs/proposals/long-video-gate-release.md
  - scripts/owner_gate.py
  - scripts/queue_state.py
  - docs/review-summaries.md
after: [6]
refined: true
hitl: true
risk: high
---

# Gate: a contradiction review is tied to the disputed caption

## Description

Today an owner's contradiction review counts only for the exact words and time range, so a run that quotes another span fails the claim again. After this story the review names the disputed term and the captions that hold it. This story changes `scripts/`. It is held until the owner records a dated scope exception, and merging needs owner review. Human steps: the owner records that exception, writes the new field of each real review, and reviews the merge.

## Requirements

Under E3-R1 and E3-R2. Source: the proposal, option B. A "named caption" is a caption the owner lists in the review as holding the disputed term.

- **R1 — Review names captions.** Given a ledger entry with a contradiction review, when the ledger is validated, then the review holds a disputed term, named captions and the owner's approval.
- **R2 — Bad names rejected.** Given a named caption that is not in the transcript at its time or does not hold the term, when validated, then the ledger is rejected.
- **R3 — Reviewed finding.** Given a finding on the bound claim with a verbatim quote holding one named caption in full, at most 60 seconds long, when checked, then it counts as reviewed.
- **R4 — Other claim.** Given a finding on a claim the ledger entry is not bound to, when checked, then that review does not cover it.
- **R5 — No named caption.** Given a quote that holds no named caption in full at that place, when checked, then the finding is unreviewed, even if the same words occur elsewhere.
- **R6 — Too long.** Given a quote longer than 60 seconds, when checked, then the finding is unreviewed.
- **R7 — Unreviewed fails.** Given any unreviewed finding on a claim, when the run is evaluated, then the claim fails, even if its other findings are reviewed.
- **R8 — Old reviews.** Given a review without the new fields, when the ledger is validated, then no finding counts as reviewed under it.
- **R9 — Pair comparison.** Given two runs, when they are compared, then reviewed contradictions are compared by claim, ledger entry and named captions, not by quote.
- **R10 — One run only.** Given a reviewed contradiction that only one run reported, when compared, then it is listed as information and does not block confirmation.
- **R11 — Release lists findings.** Given a release record that omits the text of any overridden finding of either run, when release is checked, then the video is not publishable.
- **R12 — Rules version.** Given a result stored under the previous rules version, when the gate or release reads it, then it is not reused and not released.
- **R13 — Changed tests listed.** Given any existing assertion the build changes, when the plan is written, then it lists that assertion with the reason.

## Invariants & Boundaries

- Only the owner writes or approves a contradiction review. No tool fills in the term, the captions or the approval.
- One review never covers every contradiction on a claim (the proposal rejects that variant).
- The plain-`pass` rule in `queue_state.current_review` and `scripts/fidelity.py` stay unchanged. No new release path.
- Synthetic fixtures only, built in the tests. No paid or real gate run.
- No change to `videos/`, transcripts, audit files, `.github/` or V-Qfwjo28Zg decisions.

## Scripts and tests touched

- `scripts/owner_gate.py`: `validate_ledger`, `check_asserted`, `_override_key`, `confirm_full`, `RULES_VERSION`
- `scripts/queue_state.py`: `release_publishable`
- `tests/test_owner_gate.py`: `test_confirmation_compares_override_evidence_not_just_ids` changes; `test_a_different_contradiction_needs_a_new_review` and `test_review_of_the_same_words_elsewhere_does_not_override` keep passing
- `tests/test_gate_reachable.py`: override comparison, release, version pin
- `tests/test_gate_quote_drift.py`, `tests/test_gate_pending_pair.py`: current-version assertions
- `docs/review-summaries.md`: the new review fields

## Verification

| Case | Input / Condition | Expected output | Check |
| --- | --- | --- | --- |
| R3, R9 | Two runs quote different spans holding a named caption | Both reviewed; pair confirms | Automated test |
| R10 | Only one run reports the reviewed contradiction | Confirms; listed as information | Automated test |
| R5, R6 | Quote without a named caption; quote over 60 seconds | Claim fails | Negative test |
| R11 | Release record missing one overridden finding's text | Not publishable | Negative test |
| Blocks: new contradiction | A second, unreviewed finding on the same claim | Claim fails; no release | Negative test |
| Blocks: undecided omission | One omission with no owner decision | No confirmation, no release | Negative test |
| Blocks: to-add | One `to-add` decision | No confirmation, no release | Negative test |
| Blocks: changed input | Summary, transcript, ledger or decisions edited after the pair | No release | Negative test |
| Blocks: edited sample | The sample does not exist yet | Tested in story 3.18 | None here |

Verify: run `python3 -m unittest discover -s tests`; all pass offline, and the R3 and R10 cases fail when the new matching is reverted.

## References

- source — `docs/proposals/long-video-gate-release.md`, "Option B", "Recommendation"
- parent — `_bmad-output/initiative-tran-van-phuc-knowledge-base/tickets/epic-summary-gate-reliability/epic-summary-gate-reliability.md`, Requirements E3-R1 and E3-R2
- evidence — `decisions/inbox.md`, D-291, D-300

## Notes

- Decision (2026-12-26, owner): "Accept as recommended" on the proposal: build B first; the quote limit is 60 seconds.
- Unknown: The owner has not recorded a dated scope exception for this story in the initiative file.
- Scope exception: the initiative Boundaries exclude changes to review tooling. Do not start the build until the owner adds a dated exception there.
- Owner review: this changes the publish gate in `scripts/`, so the owner reviews it before merge.
- Assumption: the 60 seconds run from the start of the first caption the quote touches to the start of the last (run 15's quote is 51).
- Assumption: R8 follows the proposal's "existing reviews need the new field", so an old review fails closed.
- Known limit: a different contradiction quoted around the same caption also counts as reviewed; R11 makes the owner read each one.
- High-risk check beyond the criteria: revert the 60-second limit and the named-caption test in a scratch copy and confirm the R5 and R6 tests fail.
