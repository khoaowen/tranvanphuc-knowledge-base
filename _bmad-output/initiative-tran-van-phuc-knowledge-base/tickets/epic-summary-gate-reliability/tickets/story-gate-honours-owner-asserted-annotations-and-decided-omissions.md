---
id: 1
type: story
title: "Gate honours owner-asserted annotations and decided omissions"
parent: epic-summary-gate-reliability
covers: [E3-R1, E3-R2]
after: []
refined: true
hitl: true
risk: high
---

# Gate honours owner-asserted annotations and decided omissions

## Description

The owner can approve exact annotations and decide transcript gaps once. The gate distinguishes those approvals from transcript proof, reports unresolved gaps, and re-checks only affected work during iteration.

## Requirements

1. **Annotations bind to exact text and input bytes** (E3-R1)
   **Given** an annotation ledger for a candidate, **when** the gate loads it, **then** every entry identifies one exact occurrence of the summary text (with a location to disambiguate repeats), its rationale, dated and timestamped owner approval, and the relevant transcript timestamp or range. The ledger binds to the summary and transcript SHA-256. Missing provenance, an ambiguous or unmatched anchor, or either hash changing produces an explicit blocking error naming the affected entry or ledger. The tool never silently drops or rebinds entries. Historical IDs, class overrides and reviewer confirmations are provenance, not approval.

2. **No transcript support is not a contradiction** (E3-R1)
   **Given** a valid owner annotation, **when** it is checked against the transcript, **then** the gate asks only whether the transcript contradicts the exact claim. A contradiction fails with cited transcript evidence, unless the owner has reviewed that evidence and overridden it (amended 2026-11-28, see Notes). The report identifies the transcript searched; a check limited to retrieved snippets or missing transcript segments cannot qualify. A completed check finding no contradiction reports `owner_asserted`, not transcript-supported `pass`. When all other required checks and coverage pass, the verdict reads `pass with N owner-asserted claims` and lists those claims and their ledger references; it never reads plain `pass` with any `owner_asserted` claim. Claims without valid owner annotations retain ordinary support checks. The qualified verdict alone never makes a video publishable.

3. **Coverage gaps are reproducible** (E3-R2)
   **Given** the same transcript and segmentation rules, **when** coverage is calculated, **then** fixed timestamped segments have the same IDs and content hashes, independent of model review chunks. The tool records an auditable claim-to-segment mapping using summary section timestamps and verified quote ranges. A section timestamp alone does not prove coverage, and an annotation is not transcript evidence. The tool computes uncovered ranges from the segment inventory and mappings; free-form model nominations cannot add or remove required gaps. Identical inputs and evidence produce the same gap list.

4. **An omission decision stays decided** (E3-R2)
   **Given** `omissions-decided.json`, **when** the tool reconciles computed gaps against transcript ranges, **then** it matches by time overlap, not topic label or changing claim ID. It accounts only for the overlapping portion; it surfaces unmatched portions and conflicting dispositions instead of swallowing them. `covered` requires a valid coverage mapping; `accepted-omitted` stays visible but does not block; `to-add` blocks until actual coverage is verified. Unmatched gaps block pending a decision. Each decision records its source, rationale, date, and the transcript evidence it relied on. The same gap is not re-presented when its decision and underlying evidence still apply; materially changed evidence is surfaced, not silently treated as decided.

5. **Iterations are deltas, final confirmation is full** (E3-R1, E3-R2)
   **Given** a reviewed baseline, **when** a claim, mapping, segment, or relevant approval changes, **then** the tool identifies and re-checks only changed claims and touched segments, including old and new locations of moved claims and the former locations of removed claims. Reuse requires verifiably unchanged inputs and review rules; a delta cannot bypass either stale-hash check or silently renew an approval. Revalidating ledger bindings is separate from re-running contradiction and coverage checks. The result shows what was checked or reused and is provisional. One full run without delta reuse confirms the final snapshot on approved test inputs, binds it to its summary, transcript and review inputs, and reports disagreement as unresolved. This does not order a rerun of 2.9.

6. **Only the owner can amend 2.9 criterion 2** (E3-R1)
   **Given** a qualified gate result might later be offered under 2.9, **when** anyone proposes counting it under criterion 2, **then** the owner must explicitly record the dated amendment, its scope and what verdict and coverage evidence count before the qualified result can be used that way. Until then criterion 2 and the recorded run-7 failure remain unchanged. No amendment is presumed or recorded by this story; criteria 6 and 7 retain their separate approvals and their passing-gate condition.

## Boundaries

- Preserve historical audit artifacts and gate verdicts. Do not infer new ledger entries or accepted omissions for V-Qfwjo28Zg from the five run-7 flags, quote anchors, or previous exceptions. Do not alter its blocked state.
- Do not apply candidate bytes to `videos/`, edit transcripts, replace a production review, unblock, or publish. Leave the choice between one 2.9 rerun after the new gate exists and an owner-accepted release of 2.9i open.
- Drafting and committing this ticket authorize ticket records only. The initiative scope exception is a separate owner action before implementation.

## References

- parent — `_bmad-output/initiative-tran-van-phuc-knowledge-base/tickets/epic-summary-gate-reliability/epic-summary-gate-reliability.md`, Requirements and Boundaries
- source — `_bmad-output/initiative-tran-van-phuc-knowledge-base/tickets/epic-summary-source-audit/tickets/story-the-owner-decides-whether-v-qfwjo28zg-is-unblocked-and-the-r.md`, criteria 2, 6 and 7; run-7 Notes

## Notes

- High risk: a qualified result could obscure unsupported public medical content. Beyond the acceptance checks, have a second reader inspect a redacted fixture result and say which assertions lack transcript support and which gaps were accepted, using only the report and its cited decisions.
- Decision (2026-11-27, owner): build choices for 3.1, within the existing criteria:
  - Every annotation's rationale records its basis, `audio-confirmed` or `approved-paraphrase` (criterion 1).
  - Build in three checkpoints, in order: criteria 1, 2 and 6; then 3 and 4; then 5. Split only if checkpoint 3 overruns, with a dated note.
  - New logic lives in its own module beside `fidelity.py`; `review_summaries.py` only calls it. `queue_state.py` is unchanged, and a test shows it rejects the qualified verdict.
  - The contradiction check sits behind an interface with canned fixture responses in tests, and must receive the whole transcript (criterion 2).
  - Fixtures are synthetic, with no V-Qfwjo28Zg text. They include NFD-encoded Vietnamese, a repeated sentence, ranges that touch at an edge (start-inclusive, end-exclusive), and a moved claim and a removed claim.
  - The gate report records the annotation ledger's SHA-256 and git commit.
  - Commits stage only 3.1's files; unrelated working-tree changes stay out.
- Amendment (2026-11-28, owner) to requirement 2, scope story 3.1 only. The owner may override a transcript contradiction, but only after seeing it:
  - A contradiction found by the contradiction check or by the ordinary claim review still blocks first, citing the transcript quote and timestamp. It is never silently replaced by `owner_asserted`.
  - The claim qualifies as `owner_asserted` only when its ledger entry records the reviewed contradiction (its quote and timestamp) with a dated and timestamped owner approval. A different or new contradiction needs a new review.
  - The report lists every overridden contradiction with its evidence, beside the claim and ledger reference. Overridden claims count among the N owner-asserted claims and never read as plain `pass`.
  - This is not an amendment to 2.9 criterion 2. Requirement 6 and the recorded run-7 failure are unchanged.
