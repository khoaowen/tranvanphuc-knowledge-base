---
type: epic
title: "Summary gate reliability"
parent: initiative-tran-van-phuc-knowledge-base
covers: []
risk: high
status: in-progress
---

# Summary gate reliability

## Description

Track a follow-up to the source audit: retain the distinction between transcript evidence and owner assertions, and make transcript coverage decisions repeatable across review iterations.

## Outcome

The owner can tell what the transcript supports, what the owner asserted, and which transcript gaps still need action, without treating a qualified result as release approval.

## Requirements

- E3-R1 (source: 2.9 criterion 2 and follow-up brief): The gate keeps owner assertions distinct from transcript-supported claims and rejects stale approvals, and contradictions the owner has not reviewed (amended 2026-11-28, owner; see story 3.1 Notes).
- E3-R2 (source: follow-up brief): The gate calculates coverage from stable transcript segments and recorded omission dispositions. Delta results are confirmed by one full run before they count as final.

## Done when

- The story's acceptance checks establish accurate evidence labels, reproducible coverage, and a full confirmation on approved test inputs.
- A qualified result cannot authorize release. No 2.9 rerun or acceptance is needed to show the new gate works.

## Boundaries

- The source-audit epic keeps ownership of its evidence and historical records. The pipeline retains its existing publication checks; no new release eligibility is authorized here.
- The initiative's current Boundaries exclude changes to review tooling. This epic records proposed work; do not start implementation until the owner explicitly records the scope exception. Approval to commit this ticket is not that exception.
- No changes to `videos/` or transcripts, no medical validation, and no unblocking, applying or publishing a summary.

## References

- parent — `_bmad-output/initiative-tran-van-phuc-knowledge-base/initiative-tran-van-phuc-knowledge-base.md`, Boundaries
- source — `_bmad-output/initiative-tran-van-phuc-knowledge-base/tickets/epic-summary-source-audit/epic-summary-source-audit.md`, Boundaries
- source — `_bmad-output/initiative-tran-van-phuc-knowledge-base/tickets/epic-summary-source-audit/tickets/story-the-owner-decides-whether-v-qfwjo28zg-is-unblocked-and-the-r.md`, Requirements and Notes

## Notes

- Decision (2026-11-27, owner): any release decision on a qualified result is for V-Qfwjo28Zg only, for now, recorded on 2.9 when it is made. No standing rule for releasing qualified results and no release ticket is written; revisit only after 3.1 passes on test fixtures.
- Decision (2026-11-27, owner): the choice between one 2.9 rerun with the new gate and an owner-accepted release of 2.9i is deferred until 3.1 passes on test fixtures. The owner leans toward one rerun; this neither authorizes a run nor amends 2.9 criterion 2, which still needs its own dated owner amendment before a qualified result can count.
- Decision (2026-11-27, owner): if a standing release rule is ever proposed, an owner-approved paraphrase with no transcript support never qualifies; an audio-confirmed claim may qualify only through a separate, explicit eligibility check that leaves the plain-`pass` rule in `queue_state.current_review` unchanged. That work needs its own ticket and scope exception.
- Amendment (2026-12-08, owner): story 3.3 may add one release path. A qualified result that is final and confirmed can make `queue_state.publishable` true only with a dated owner release record bound to the exact summary, transcript, ledger and decisions SHA-256 and the exact verdict (3.3 requirement 8). This replaces, for that path only, "A qualified result cannot authorize release" (Done when) and "no new release eligibility is authorized here" (Boundaries); both still hold for every other path. The plain-`pass` rule in `queue_state.current_review` is unchanged. The 2026-11-27 rule that an approved paraphrase never qualifies is replaced by the owner decision of 2026-12-06 (owner-corrected claims rest on the owner's word; the contradiction check stays as a safety net).
- Decision (2026-12-16, owner): story 3.5 (caption-gap decisions under quote drift) follows 3.4; both change the same gate code. 3.5 also amends 3.4's `to-add` rule for model omissions (see 3.5 Notes).
- Closed (2026-12-18, owner): epic accepted-with-open-items per [the retrospective](epic-summary-gate-reliability-retrospective.md); story 3.5 marked done. Open, not blocking: F1 (a pair of runs that leave the same caption pending still reads `confirmed: true` on a `fail`; owner decision needed) and F7 (3.5 had a quick review only). Neither is scheduled.
- Decision (2026-12-19, owner): reopened for story 3.6 (a pending caption in either run blocks pair confirmation), which closes retrospective finding F1. It stays under E3-R2. The build waits for a dated scope exception in the initiative file.
- Decision (2026-12-21, owner): story 3.6 marked done (PR #24, `d1b2dcc`). Stories 3.7 (TP-5, pin the worker allowed-tools set) and 3.8 (TP-6, plan test counts match the suite) added from the retrospective update's proposals on branch `retro-epic-3`. Both are test-only follow-ups with no E3 requirement of their own (`covers` empty), so the epic is open again until they close. They need a scope exception in the initiative file before the build, as 3.6 did. TP-1 to TP-4, TP-7 and TP-8 are not added; the CI-related ones wait for owner review.
- Decision (2026-12-21, owner): TP-2 keeps numeric inbox ids and adds base-branch checks; TP-8 archives resolved inbox entries and leaves the Status enum alone. Stories 3.9 (TP-1), 3.10 and 3.11 (TP-2, lint and CI wiring), 3.12 (full-suite CI job, TP-3), 3.13 (TP-4), 3.14 (TP-7) and 3.15 (TP-8) added on branch `coordinator-followup-20261221`. Stories 3.11 and 3.12 change a workflow, so they are `hitl: true` and need owner review before any build; 3.13 and 3.15 are `hitl: true` for an owner step. Every new story still needs a scope exception in the initiative file before its build. Nothing is built.
- Decision (2026-12-26, owner): "Accept as recommended" on `docs/proposals/long-video-gate-release.md`. Stories 3.16 (contradiction review tied to the disputed caption, 60-second quote limit), 3.17 (decide the omissions a pair found) and 3.18 (signed caption coverage sample: 60 windows, every video over 2 hours, a miss forces a new candidate and sample) are added in that order, with no separate release path. The sample replaces run 8's result as the reason for the blanket caption decisions (D-301). All three change `scripts/`, are held until the owner records a dated scope exception, and need owner review before merge. 3.18 adds a condition to 3.3's release path and loosens nothing.
- Decision (2026-12-26, owner): replied "Ok with you" to the coordinator's proposal (the coordinator's reading: all of it approved). Scope exception for 3.16-3.18, recorded in the initiative file; 3.18 also requires the sample for a plain `pass` on a video over 2 hours (D-310); the 2.9l amendment also covers a final qualified pass reached under the new gate rules (D-311); the story assumptions are accepted (D-312). Merging still needs owner review.
- Added (2026-12-27): story 3.19 (a contradiction finding carries the model's stated reason), the follow-up to D-343, ordered after 3.16 and under E3-R1. It changes `scripts/` and a paid prompt, and the 2026-12-26 scope exception covers only 3.16-3.18, so it is held until the owner records its own dated exception. It should be built before the next paid gate pair.
- Decision (2026-12-27, owner): replied "Ok follow your recommendation" to the coordinator's recommendation to grant story 3.19 a scope exception and build it before the next paid gate pair (the coordinator's reading: the exception is granted). Recorded in the initiative file, "Scope exception extension — 2026-12-27 (story 3.19)"; the hold on 3.19 is removed. Merging still needs owner review.
