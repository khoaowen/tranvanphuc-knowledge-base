---
tracker_id: ""
key: ""
type: epic
title: "Summary source-grounded audit"
parent: initiative-tran-van-phuc-knowledge-base
covers: [R3]
after: []
assignee: ""
risk: high
status: in-progress
---

# Summary source-grounded audit

## Description

Complete an independent, human-checkable source-grounded audit of the current summaries for q7uDJG8YQ5c and V-Qfwjo28Zg. The canonical requirements and evidence contract are in `../../initiative-tran-van-phuc-knowledge-base.md` and its companion `audit-record-format.md`; this audit is separate from the automated video knowledge pipeline and its ticket 1.12.

## Outcome

A human can inspect every current claim against its transcript, review important omissions and separately proposed corrections, while both videos remain blocked from publication.

## Requirements

- E2-R1 (audit spec R1): Every current summary claim in both videos has an exact-text claim record with section, verbatim timestamped transcript evidence where available, speaker/attribution, class, and note; unresolved claims remain unresolved until checked against the full transcript. No claim IDs are copied from stale reviews.
- E2-R2 (audit spec R2): Each video has an important-omissions list with timestamp range and verbatim anchor quote, or an explicit “none found” after a full-transcript pass.
- E2-R3 (audit spec R3): Proposed corrections are separate from findings, each marked `pending-human-approval`; source video files and review artifacts remain unchanged.
- E2-R4 (audit spec R4): Both videos remain blocked from publication throughout and are reported as `blocked`.

## Done when

1. All 149 current claims for q7uDJG8YQ5c and all 554 current claims for V-Qfwjo28Zg have records in the companion’s format, and every non-unresolved quote is script-checkable as a verbatim transcript substring at its cited timestamp.
2. Each video has a full-transcript omissions result and a separate proposed-corrections file whose items are pending human approval.
3. An independent second pass has re-checked every non-supported claim; no old review verdicts or IDs are treated as current, and no medical correction or inference is introduced.
4. Both videos are still unpublishable and reported blocked; no summary, transcript, review, or review-progress artifact was edited, and no content was published or committed.

## Boundaries

This epic owns only the read-only audit and its outputs under `../../audit/<video_id>/`. It does not own changes to `videos/`, review refreshes, medical validation, applying corrections, auditing other videos, changing review tooling, unblocking or publishing, or committing. Preserve all existing audit artifacts; continue or supplement them without restarting, overwriting, or deleting prior work.

## References

- parent — `../../initiative-tran-van-phuc-knowledge-base.md`, R3
- spec — `../../initiative-tran-van-phuc-knowledge-base.md`, R1–R4, Constraints, Non-goals, Assumptions (approval)
- companion — `../../audit-record-format.md`
- existing work — `../../.memlog.md` and `../../audit/`

## Notes

- Decision: The work is a separate audit epic with exactly two independently verifiable stories, one for each confirmed video (user approval, 2026-10-15).
- Decision: Preserve and continue all existing audit artifacts; do not restart, overwrite, or delete them (user approval, 2026-10-15).
- Decision: Do not change ticket 1.12; do not perform the audits, edit summaries/transcripts/reviews, publish, or commit as part of inception (user direction, 2026-10-15).
- Open question: Before any audit subagent is launched, confirm that `claude-opus-5-5` is accepted by the subagent runtime, as required by the spec.
- Decision: Amendment (2026-10-18): corrections for q7uDJG8YQ5c only were approved and applied by the human; "pending-human-approval" and "no applying" still hold for V-Qfwjo28Zg. Requirement text unchanged.
- Decision: Amendment (2026-10-26): by the owner's explicit authorization, the q7uDJG8YQ5c publication blockers were corrected in commit `cce328c0e75693fae8c82fd6fca5112594477929` (local branch `khoaowen/Epic2-publish-videos`, not pushed, merged or published). It changed `scripts/review_summaries.py`, its tests, and the video's `summary.md` and `review.md`. Verified from current files: `review.md` binds summary SHA-256 `148c1dc2…d028f`, verdict pass, 222/222 claims pass, `coverage_complete` true, no concerns or omissions; `validate_summaries.py` exits 0 and `queue_state.publishable` is true for q7uDJG8YQ5c; all 205 tests pass; working tree clean. This lifts the q7uDJG8YQ5c publication block (E2-R4) for eligibility only, by that authorization; it does not publish it. The original requirements E2-R1–R4, Done-when and every historical audit file stay as written and describe the audit-phase state (blocked, 149/194-claim records, stale review). V-Qfwjo28Zg is not covered: its audit (2.2) has not run, its summary has no passing review, it stays blocked and unapproved.
- Open (2026-10-26), human acceptance still required, nothing marked done: 2.1 (q7uDJG8YQ5c audit, state review) needs the owner to accept the audit evidence as superseded for publication purposes by the cce328c fresh review, then say done. Its plan records the pre-remediation, blocked-state verification and stays untouched.
- Decision: 2026-10-26, owner accepted ticket 2.1 (q7uDJG8YQ5c audit) as done, the audit evidence being superseded for publication purposes by the cce328c fresh review. Supersedes the "Open (2026-10-26)" line above for 2.1. Audit files and plan body unchanged. V-Qfwjo28Zg remains blocked and unapproved.
- Decision: 2026-11-05, after the 2.4 review the owner approved follow-up tickets 2.5 (c286 and 16 headings, one review rerun; the first count of 13 was corrected to the 16 listed in regenerated-timefix/report.md section 4) and 2.6 (review-gate failures and 46 undecided corrections until the gate passes), both in the temporary folder only. The 8 vocabulary tags go to ticket 1.14 in the pipeline epic, which owns the validator. 2.4 stays in review.
- Parked: applying the summary to videos/ and unblocking V-Qfwjo28Zg. This epic's Boundaries exclude it; it needs its own approval and a ticket or amendment after 1.14 and 2.6 are done (owner agreed to wait, 2026-11-05).
- Applied, still blocked (2026-11-14): the 2.6 final summary (SHA-256 8c910a25a0edc763e885db855c5d930fe4955ed061129dffcd46112366660979) is in videos/ as an unreviewed summary (ticket 2.7, commit b0dc841). The 2.6 verdict stays fail; no gate has run on this file; V-Qfwjo28Zg stays blocked, publishable false.
- Decision: 2026-11-18, after 2.7 the four review runs of the applied summary all failed (9–11 failing claims each, coverage_complete false). The owner approved ticket 2.8 (decide each failing claim and repeated concern; fixes only in a candidate summary in regenerated-2.8/) and ticket 2.9 (review gate on the chosen summary and the unblock-or-keep-blocked decision). Requirements E2-R1–R4 unchanged. The Boundaries exclusion of unblocking applies to 2.9 only as far as deciding and gating, and no videos/ change happens without the owner's explicit yes. V-Qfwjo28Zg stays blocked, publishable false, nothing published.
