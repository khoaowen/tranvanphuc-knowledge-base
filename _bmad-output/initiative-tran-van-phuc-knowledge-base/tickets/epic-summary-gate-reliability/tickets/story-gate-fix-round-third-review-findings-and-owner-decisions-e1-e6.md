---
id: 2
type: story
title: "Gate fix round: third-review findings and owner decisions E1-E6"
parent: epic-summary-gate-reliability
covers: [E3-R1, E3-R2]
after: [1]
refined: true
hitl: true
risk: high
---

# Gate fix round: third-review findings and owner decisions E1-E6

## Description

Story 3.1's third independent review (161f6a8..0787122) left items partly fixed or open. This story closes them under the owner's decisions E1-E6 of 2026-11-30, so the gate shows what the transcript supports, what the owner asserted and what is undecided. A person does these parts: the owner approves the plan gate, answers any escalation, and fills in every draft omission decision. The builder never decides for the owner.

## Requirements

1. **Contradiction model and prompt limit** (E3-R1, E1)
   **Given** the contradiction check runs, **when** it picks its model, **then** it uses the exact ID `claude-sonnet-5-5`, never an alias.
   **And** `PROMPT_LIMITS["claude-sonnet-5-5"]` is 400_000 characters and a prompt above it is refused.
   **And** the model ID is part of the rules fingerprint.

2. **A caption is covered only when all its words are** (E3-R2, E4, finding 1)
   **Given** a caption that a verified quote covers only in part, **when** coverage is calculated, **then** the caption is not covered and its uncovered rest is a blocking gap that shows its text.
   **And** matching is on whole words, so a mid-word fragment covers nothing.
   **And** a warning that shares a caption with a quoted phrase still blocks until it is quoted or decided.

3. **A final run needs a provisional run to confirm it** (E3-R2, E5, finding 2)
   **Given** a final run with no provisional run bound to the same inputs, **when** the verdict is reported, **then** it reads `unconfirmed` and is not publishable.
   **And** a second final run cannot clear `unresolved`.

4. **Confirmation compares results, not wording** (E3-R2, E6, finding 3)
   **Given** a provisional run and a final run on the same inputs, **when** they are compared, **then** the comparison covers verdict, coverage, gaps, each claim's status, captions covered, owner-asserted claims and overrides.
   **And** runs that agree but word their evidence differently confirm.
   **And** the final run stays bound to its own review inputs.

5. **A contradiction is never silently dropped** (E3-R1, finding 4)
   **Given** the check reports `contradicts: true` and a cited item fails verification, **when** the gate runs, **then** it blocks and names the entry.

6. **Coverage audit evidence is honest** (E3-R2, finding 5)
   **Given** no omission candidates were nominated, **when** the coverage audit runs, **then** the report records how many candidates it saw.
   **And** an audit that saw no candidates and no transcript does not count as criterion-2 evidence.

7. **Quotes bind to the cited occurrence** (E3-R2, finding 6)
   **Given** repeated words in one chunk, **when** the review parser resolves a quote, **then** it binds to the occurrence at the cited timestamp, not the first.

8. **Provisional runs limit their work, or say so** (E3-R2, finding 7)
   **Given** a provisional run, **when** it runs, **then** it re-checks only changed claims and touched segments.
   **And** if that is not built, the report says plainly that the limit is not built.

9. **One caveat per undecided range** (E3-R2, finding 8)
   **Given** an undecided range, **when** caveats are listed, **then** it appears once, not as both `uncovered-pending` and `uncovered-unmatched`.

10. **A leading BOM keeps the first caption** (E3-R2, finding 9)
    **Given** a transcript that starts with a byte-order mark, **when** captions are parsed, **then** the first caption is present.
    **And** the transcript hash is still taken over the raw bytes.

11. **Other defects on an owner-asserted claim get a caveat** (E3-R1, finding 10)
    **Given** the ordinary review finds another defect on an owner-asserted claim, **when** the report is written, **then** a caveat shows it.
    **And** the verdict is unchanged by it.

12. **The rules fingerprint covers the parsing rules** (E3-R1, finding 11)
    **Given** `summarize.render_chunk` or `summarize.parse_transcript` changes, **when** the rules fingerprint is computed, **then** it changes.

13. **Draft omissions helper** (E3-R2, E3)
    **Given** uncovered ranges, **when** the helper runs, **then** it writes their caption IDs, hashes and text into a draft `omissions-decided.json`.
    **And** disposition, rationale and date are empty, so every drafted entry blocks until the owner fills it in.
    **And** the helper never decides, infers or overwrites anything.

14. **Bare `Q:` lines stay claims** (E3-R1, E2)
    **Given** a plain `Q:` line, **when** the summary is reviewed, **then** it is checked as a claim, and `scripts/fidelity.py` is unchanged.

15. **Every fix is proven** (E3-R1, E3-R2, finding 12)
    **Given** each fix above, **when** it is reverted in a temporary worktree (removed afterwards), **then** at least one test fails.
    **And** the tests include the NFC form of a quote in `CaptionIndex.match`, a stored mapping row tampered only in its `segments`, a second final run after an `unresolved` one, and agreeing runs with different model wording.

16. **The second reader sees the warning** (E3-R1, E3-R2)
    **Given** three fixtures (the warning in its own caption, sharing a caption with a quoted phrase, and matched by a mid-word fragment), **when** a second reader uses only the report, **then** each report shows the warning as undecided or unsupported.
    **And** none reads `pass` while the warning is undecided.

17. **Nothing provisional, unconfirmed or unresolved reaches the queue** (E3-R1, E3-R2)
    **Given** a provisional, `unconfirmed` or `unresolved` verdict, **when** it is offered to `queue_state.completed_review` or `publishable`, **then** it is rejected.
    **And** `scripts/queue_state.py` is unchanged.

18. **Suite and record** (E3-R1, E3-R2)
    **Given** `python3 -m unittest discover tests`, **when** it finishes, **then** only `RealVideos` fails (known, also at 2866b57).
    **And** the builder appends an outcome entry to the 3.1 plan's Review Triage Log.

## Boundaries

- Never edit `scripts/fidelity.py` or `scripts/queue_state.py`.
- Never touch `videos/`, transcripts or V-Qfwjo28Zg artifacts; never use V-Qfwjo28Zg text in fixtures; never run a gate on a real video.
- Never record a 2.9 criterion 2 amendment.
- Never stage files outside this story's scope, push, or rebase or amend earlier commits.
- Never choose for the owner. Where a decision is missing or instructions conflict, stop and escalate; do not guess.
- Must not change: story 3.1's state, and the owner decisions D1-D4 and E1-E6 as recorded.

## References

- parent — `_bmad-output/initiative-tran-van-phuc-knowledge-base/tickets/epic-summary-gate-reliability/epic-summary-gate-reliability.md`, Requirements and Boundaries
- source — `_bmad-output/initiative-tran-van-phuc-knowledge-base/tickets/epic-summary-gate-reliability/tickets/story-gate-honours-owner-asserted-annotations-and-decided-omissions.md`, Requirement 2 and Notes (amendment 2026-11-28)
- source — `_bmad-output/initiative-tran-van-phuc-knowledge-base/tickets/epic-summary-gate-reliability/tickets/story-gate-honours-owner-asserted-annotations-and-decided-omissions-plan.md`, Review Triage Log, entry "2026-11-28 third independent review of 161f6a8..0787122"
- parent — `_bmad-output/initiative-tran-van-phuc-knowledge-base/initiative-tran-van-phuc-knowledge-base.md`, Scope exception extension — 2026-11-30

## Notes

- High risk: a qualified result could obscure unsupported public medical content. Beyond the criteria, a fourth independent read-only review checks the work (mutation check, and the second-reader check on all three fixtures). It is manual because bmad-loop's own review runs neither.
- Decision (2026-11-30, owner): E1-E6, copied from the 3.1 plan, Review Triage Log:
  - E1 (contradiction model): use the latest Sonnet, 5.5, by its **exact model ID**, not the `sonnet` alias (an alias can move to a new model without changing the rules fingerprint). Its `PROMPT_LIMITS` entry is set from Sonnet 5.5's verified context window, in characters and well below the window (Vietnamese text uses more tokens per character). Confirmed by owner 2026-11-30: model ID `claude-sonnet-5-5`; value for `PROMPT_LIMITS["claude-sonnet-5-5"]`: **400_000** characters. The derivation stays in the 3.1 plan, under E1.
  - E2 (F1, bare `Q:` lines): **keep the current behaviour**. A plain `Q:` line stays a claim and is checked; a question line that should not be checked is made bold in the summary. No `fidelity.py` change.
  - E3 (per-caption decision workload): **a draft helper**. A tool writes the uncovered ranges, with their caption IDs, hashes and text, into a draft `omissions-decided.json` whose disposition, rationale and date are left empty, so every drafted entry still blocks until the owner fills it in. The tool never decides or infers a decision.
  - E4 (finding 1, partly matched caption): **a partly matched caption is not covered**. A caption is covered only when the matched quotes cover all of its words (matching on word boundaries, so a mid-word fragment covers nothing); the rest is reported as an uncovered, blocking gap with its text until it is quoted or decided.
  - E5 (finding 2, final run without a provisional run): a final run with no provisional run bound to the same inputs to compare with reads **`unconfirmed`** (not publishable) instead of standing; a second final run can no longer clear `unresolved`.
  - E6 (finding 3, what confirmation compares): **compare results** (verdict, coverage, gaps, each claim's status, captions covered, owner-asserted claims and overrides), **not the model's wording**. The final run stays bound to its own review inputs.
- Findings 4-12 are fixes that need no decision; their wording is in the same 3.1 plan entry.
- Open question: the per-caption decision workload for the owner. E3's helper reduces it but does not remove it.
