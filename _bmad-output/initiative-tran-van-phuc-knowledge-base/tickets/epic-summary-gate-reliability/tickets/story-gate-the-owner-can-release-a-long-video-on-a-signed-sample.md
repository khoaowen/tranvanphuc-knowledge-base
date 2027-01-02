---
id: 21
type: story
title: "Gate: the owner can release a long video on a signed coverage sample and named accepted findings, without a confirmed final pair"
parent: epic-summary-gate-reliability
covers: [E3-R1]
context:
  - docs/proposals/long-video-gate-release.md
  - scripts/owner_gate.py
  - scripts/queue_state.py
  - docs/review-summaries.md
after: [18, 20]
refined: true
hitl: true
risk: high
---
# Gate: the owner can release a long video on a signed coverage sample and named accepted findings, without a confirmed final pair
## Description
V-Qfwjo28Zg (5.4 hours) has had 15 runs and no confirmed final pair: a full uncached final run reports other omissions than the provisional run. After this story the owner can release a video over 2 hours from a single provisional pass, with a signed record that names every open item and carries the story 3.18 coverage sample. The gate never calls that result confirmed: it reads "released by owner on a provisional pass". This is the release path that the 2026-12-26 exception excluded (option A of the proposal). Short videos keep today's rules. Human steps: the owner writes and signs the record, and reviews the merge.
## Requirements
Under E3-R1. Source: owner, 2027-01-01. A "provisional pass" is a stored result with `provisional` true and a verdict that starts `provisional pass`.
- **R1 — Route.** Given a video over 2 hours, a provisional pass bound to the current summary, transcript, ledger and decisions hashes, a valid 3.18 sample review and a record with `route: "long-video-provisional"`, when release is checked, then the video is publishable.
- **R2 — Short video.** Given a video of 2 hours or less, when that record is checked, then the video is not publishable.
- **R3 — No failing claim.** Given a provisional result with any failing claim, concern or undecided omission, when release is checked, then the video is not publishable.
- **R4 — Open items named.** Given a record that omits, repeats or rewords any owner-asserted claim, overridden finding, dismissed quote or accepted omission of the result, when release is checked, then the video is not publishable.
- **R5 — Owner signs.** Given a record with no owner name or date, when release is checked, then the video is not publishable.
- **R6 — Stale inputs.** Given a result bound to an older decisions file, ledger, summary or transcript, when release is checked, then the video is not publishable.
- **R7 — Label.** Given a release on this route, when the release is shown, then it reads "released by owner on a provisional pass" and never "confirmed" or "pass".
- **R8 — Nothing else loosened.** Given a plain `pass`, a confirmed pair or any existing release, when checked, then its rules are unchanged.
- **R9 — No model call.** Given a release check, when it runs, then it calls no model.
## Invariants & Boundaries
- Only the owner writes or approves a release record. No tool fills it in.
- The route needs the 3.18 sample review; it never replaces it.
- `queue_state.current_review` and `scripts/fidelity.py` stay unchanged.
- Synthetic fixtures only. No paid or real gate run, no change to `videos/`, transcripts, audit files, `.github/` or `scripts/scan_secrets.py`.
## Scripts and tests touched
- `scripts/queue_state.py`: `release_publishable` route; `scripts/owner_gate.py`: list of open items of a provisional result
- gate and release tests; `docs/review-summaries.md`
## Verification
| Case | Input / Condition | Expected output | Check |
| --- | --- | --- | --- |
| R1, R7 | Long fixture, provisional pass, full record, sample | Publishable, labelled provisional | Automated test |
| R2 | Same record, video of 2 hours | Not publishable | Negative test |
| R3 | Failing claim, concern or undecided omission | Not publishable | Negative test |
| R4, R5 | Item dropped, repeated, reworded; unsigned | Not publishable | Negative test |
| R6 | Decisions file or summary changed after the run | Not publishable | Negative test |
| R8 | Plain pass, confirmed pair | Unchanged | Existing tests |
Verify: run `python3 -m unittest discover -s tests`; all pass offline, and the R3, R4 and R6 cases fail when their checks are reverted.
## References
- source — `docs/proposals/long-video-gate-release.md`, "Option A"
- parent — `_bmad-output/initiative-tran-van-phuc-knowledge-base/tickets/epic-summary-gate-reliability/epic-summary-gate-reliability.md`, Requirement E3-R1
## Notes
- Decision (2027-01-01, owner): "we can even change the gate to release this", then "Yes" and "1" to building this route, and "One PR: 3.18 and 3.21 together".
- Scope exception: see the initiative file, "Scope exception extension — 2027-01-01 (stories 3.18 and 3.21)".
- Assumption: c499-style failures are handled by the owner's contradiction review (3.16), not by this route; a failing claim still blocks (R3). Confirm at review.
- Assumption: the provisional result must be rerun once, because changing the decisions file (model-011, model-012) changed its hash; run 14 no longer matches (R6). That one run is paid and needs its own owner yes.
- High-risk check beyond the criteria: recompute the open-item list of one fixture by hand and compare with the record.
