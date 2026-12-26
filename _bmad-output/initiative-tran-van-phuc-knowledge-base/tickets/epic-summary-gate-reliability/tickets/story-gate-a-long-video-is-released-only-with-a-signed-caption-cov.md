---
id: 18
type: story
title: "Gate: a long video is released only with a signed caption coverage sample"
parent: epic-summary-gate-reliability
covers: [E3-R2]
context:
  - docs/proposals/long-video-gate-release.md
  - scripts/owner_gate.py
  - scripts/queue_state.py
  - scripts/draft_omissions.py
  - docs/review-summaries.md
after: [17]
refined: true
hitl: true
risk: high
---

# Gate: a long video is released only with a signed caption coverage sample

## Description

The model's audit is weak evidence of coverage. After this story, publishing a video over 2 hours, by owner release or by plain `pass`, also needs the owner's signed reading of 60 computed caption windows. This story changes `scripts/` under the 2026-12-26 scope exception, and merging needs owner review. Human steps: the owner reads the windows, signs the result, and reviews the merge.

## Requirements

Under E3-R2. Source: the proposal, option A's sample only. A "long video" is one over 2 hours. The "sample review" is the owner's signed file.

- **R1 — Windows computed.** Given a transcript and summary, when the sample is computed, then 60-second windows are ordered by a hash of transcript, summary and window number.
- **R2 — First 60.** Given that order, when the sample is computed, then it is the first 60 windows, the same on every computation.
- **R3 — Printed blank.** Given a long video, when the sample is drafted, then each window's captions are printed and every owner field is blank.
- **R4 — Required.** Given a long video with no sample review, when release is checked, then the video is not publishable.
- **R5 — Hash bound.** Given a sample review bound to another summary or transcript hash, when release is checked, then the video is not publishable.
- **R6 — Edited sample.** Given a review whose window list differs from the computed one, when release is checked, then the video is not publishable.
- **R7 — Unsigned or partial.** Given a review missing the owner's name, date or any window's result, when release is checked, then the video is not publishable.
- **R8 — A miss blocks.** Given a review recording one important omission, when release is checked, then that summary is not publishable.
- **R9 — Miss forces both.** Given a new candidate after a miss, when release is checked, then it needs its own sample review for its own summary hash.
- **R10 — Shorter videos.** Given a video of 2 hours or less, when release is checked, then no sample review is required.
- **R11 — Nothing else loosened.** Given a valid sample review, when any existing release or plain-`pass` condition fails, then the video is not publishable.
- **R12 — Plain pass too.** Given a long video with a plain `pass` and no valid sample review (R4 to R9), when publication is checked, then it is not publishable.

## Invariants & Boundaries

- Only the owner records a window's result, the signature and the date. No tool fills them in.
- No second release path: the sample is an added condition on the existing owner release and on a long video's plain `pass`.
- `queue_state.current_review` and `scripts/fidelity.py` stay unchanged; the plain-`pass` condition is added in `queue_state.publishable`.
- Out of scope: option A's release path and its list of every omission ever reported.
- Synthetic fixtures only, built in the tests. No paid or real gate run.
- No change to `videos/`, transcripts, audit files, `.github/` or the existing caption decisions.

## Scripts and tests touched

- `scripts/queue_state.py`: `publishable` (plain `pass`) and `release_publishable` require the sample review for a long video
- `scripts/owner_gate.py`: sample computation and review validation
- `scripts/draft_omissions.py`: print the sample
- `tests/test_gate_reachable.py` (`OwnerRelease`, `ReleaseForgery`), `tests/test_owner_gate.py`, `tests/test_draft_omissions.py`
- `tests/test_validate_summaries.py`, `tests/test_end_to_end.py`
- `docs/review-summaries.md`: how the owner reads and signs the sample

## Verification

| Case | Input / Condition | Expected output | Check |
| --- | --- | --- | --- |
| R1, R2, R9 | Same inputs twice; then another summary | Same 60 windows; then a different order | Automated test |
| R3 | Draft for a long synthetic transcript | 60 windows, owner fields blank | Automated test |
| R4, R5, R7, R8 | Missing, stale, unsigned, partial or missed | Not publishable | Negative test |
| R10 | Videos of exactly 2 hours and just over | Sample required only for the longer | Automated test |
| R12 | Long video, plain `pass`: no sample, then a valid one | Not publishable, then publishable | Negative test |
| Blocks: new contradiction | Valid sample; unreviewed contradiction | Not publishable | Negative test |
| Blocks: undecided omission | Valid sample; one omission undecided | Not publishable | Negative test |
| Blocks: to-add | Valid sample; one `to-add` | Not publishable | Negative test |
| Blocks: changed input | Summary or transcript edited after signing | Not publishable | Negative test |
| Blocks: edited sample | One window swapped, removed or repeated | Not publishable | Negative test |

Verify: run `python3 -m unittest discover -s tests`; all pass offline, and the R4, R6 and R12 cases fail when their checks are reverted.

## References

- source — `docs/proposals/long-video-gate-release.md`, "Option A", "Recommendation", open questions 3 to 5
- parent — `_bmad-output/initiative-tran-van-phuc-knowledge-base/tickets/epic-summary-gate-reliability/epic-summary-gate-reliability.md`, Requirements E3-R2
- evidence — `decisions/inbox.md`, D-300, D-301

## Notes

- Decision (2026-12-26, owner): "Accept as recommended": 60 windows, every video over 2 hours, one important miss forces a new candidate and sample, no separate release path.
- Decision (2026-12-26, owner): the sample replaces run 8's result as the reason for the blanket caption decisions (D-301). The build edits no existing decision entry.
- Scope exception: recorded in the initiative file, "Scope exception extension — 2026-12-26 (stories 3.16-3.18)".
- Decision (2026-12-26, owner): a long video with a plain `pass` also needs the sample (D-310), and the assumptions below are accepted (D-312).
- Effect on a published summary: the omega-3 video (`2025-12-06-…`, about 3.5 hours) has a plain `pass`, so it is not publishable after this build until the owner signs its sample (D-320).
- Owner review: this changes the publish gate in `scripts/`, so the owner reviews it before merge.
- Assumption: length is the start time of the transcript's last caption, so it is bound by the transcript hash.
- Assumption: "signed" means an owner-recorded, dated file as `owner-release.json` is, not a cryptographic signature.
- What the owner judges: whether a window holds an important omission. The sample bound assumes the owner notices it.
- High-risk check beyond the criteria: recompute the 60 windows by hand from the documented hash for one fixture and compare.
