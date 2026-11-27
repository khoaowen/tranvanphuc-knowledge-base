---
type: epic
title: "Summary gate reliability"
parent: initiative-tran-van-phuc-knowledge-base
covers: []
risk: high
---

# Summary gate reliability

## Description

Track a follow-up to the source audit: retain the distinction between transcript evidence and owner assertions, and make transcript coverage decisions repeatable across review iterations.

## Outcome

The owner can tell what the transcript supports, what the owner asserted, and which transcript gaps still need action, without treating a qualified result as release approval.

## Requirements

- E3-R1 (source: 2.9 criterion 2 and follow-up brief): The gate keeps owner assertions distinct from transcript-supported claims and rejects stale approvals or contradictions.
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
