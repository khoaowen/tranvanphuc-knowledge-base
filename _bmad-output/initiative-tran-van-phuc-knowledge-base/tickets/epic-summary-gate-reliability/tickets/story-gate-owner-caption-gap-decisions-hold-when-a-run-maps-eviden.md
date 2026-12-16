---
id: 5
type: story
title: "Gate: owner caption-gap decisions hold when a run maps evidence quotes differently"
parent: epic-summary-gate-reliability
covers: [E3-R2]
context:
  - _bmad-output/initiative-tran-van-phuc-knowledge-base/tickets/epic-summary-gate-reliability/arch-epic-summary-gate-reliability/arch-epic-summary-gate-reliability.md
after: [4]
refined: true
hitl: true
risk: high
---

# Gate: owner caption-gap decisions hold when a run maps evidence quotes differently

## Description

The owner can record that they reviewed a range of captions against one exact summary, and that decision keeps settling those captions whichever evidence quotes a later run picks. Neither a caption-gap nor a model-omission `to-add` can be cleared by a wider quote while the summary is unchanged. The owner does the reviewing and fills in each decision.

## Requirements

All under E3-R2. AD numbers refer to the architecture document in References.

Reviewed decision (AD-3):

- **R1:** WHILE a `reviewed` decision's summary hash and caption hashes match, the gate shall settle every caption in its range regardless of coverage.
- **R2:** IF a `reviewed` decision's summary hash differs from the run's summary, THEN the gate shall not apply that decision.
- **R3:** IF a caption under any gap decision has changed, THEN the gate shall block on changed evidence.
- **R4:** IF a caption has no applicable decision and the run does not cover it, THEN the gate shall block on it as pending.
- **R5:** IF live decisions with different dispositions overlap, THEN the gate shall block on the overlap as a conflict.
- **R6:** IF a `reviewed` entry is malformed, THEN the gate shall raise an error naming the entry.
- **R7:** The draft helper shall draft entries for the captions outside every existing decision.
- **R8:** The draft helper shall leave disposition, rationale and date for the owner to fill in.

Caption-gap `to-add` (AD-1):

- **R9:** WHILE the summary hash equals the one recorded on a gap `to-add`, the gate shall block on that `to-add`.
- **R10:** WHEN the summary hash differs from the one recorded on a gap `to-add`, the gate shall apply the existing coverage rule.
- **R11:** IF a gap `to-add` records no summary hash, THEN the gate shall block until the owner replaces the entry.

Model-omission `to-add` (AD-1 extended, owner 2026-12-16):

- **R20:** WHILE the summary hash equals the one recorded on a model-omission `to-add`, the gate shall block on that `to-add`.
- **R21:** WHEN that summary hash differs, the gate shall apply 3.4's existing passing-claims coverage rule to the `to-add`.
- **R22:** IF a model-omission `to-add` records no summary hash, THEN the gate shall block until the owner replaces the entry.

Outputs and pair confirmation (AD-2):

- **R12:** The gate shall compute the accepted count from decision ranges, without intersecting them with the run's gaps.
- **R13:** The gate shall compute decided, `to-add`, conflict and changed-evidence ranges from decision ranges, without intersecting them with the run's gaps.
- **R14:** WHERE a live accepting decision exists, the gate shall return a qualified verdict for an otherwise passing run, even at full coverage.
- **R15:** WHEN two runs differ only in evidence quotes and every caption is settled, pair confirmation shall confirm.

Compatibility:

- **R16:** The gate shall read the 63 existing `accepted-omitted` entries without any edit to them.
- **R17:** The gate shall never treat an `accepted-omitted` entry as `reviewed`.
- **R18:** The gate shall not reuse a result stored under the previous rules version.
- **R19:** The review documentation shall explain how the owner records and reads a `reviewed` decision.

## Invariants & Boundaries

- A gap or `reviewed` decision never settles a model omission, and a model-omission decision never settles a gap (3.4).
- Must not change: `scripts/fidelity.py`, the plain-`pass` rule in `queue_state.current_review`, the `N accepted omission(s)` verdict wording.
- Synthetic fixtures only. No paid or real gate run, no change to `videos/`, transcripts, V-Qfwjo28Zg artifacts or decisions, or 2.9. No release record, no publishing.

## Verification

Each pair case evaluates one summary, transcript and decisions file twice, with different stubbed quotes. No model calls.

| Case / ID | Input / Condition | Expected output | Check |
| --- | --- | --- | --- |
| R1, R12, R15 | Different quotes, all captions settled | Same verdict and count, pair confirms | Automated test |
| R4 | A never-decided caption uncovered in either run | Blocks, pair does not confirm | Negative test |
| R9 | Gap `to-add`, narrow then wide quote, same summary | Blocks both times | Negative test |
| R10, R11 | Gap `to-add` after a summary edit; gap `to-add` with no hash | Coverage decides; blocks | Automated test |
| R20 | Model-omission `to-add`, narrow then wide quote, same summary | Blocks both times | Negative test |
| R21, R22 | Model-omission `to-add` after a summary edit; with no hash | Passing-claims coverage decides; blocks | Automated test |
| R3 | Changed caption text under a decision, any quotes | Not applied, blocks | Negative test |
| R2, R6 | `reviewed` with another summary hash; malformed `reviewed` | Not applied; error names the entry | Negative test |
| R5 | `reviewed` overlapping a `to-add` | Blocks as a conflict | Negative test |
| Invariant 1 | Gap or `reviewed` entry over a model omission, and the reverse | Neither settles the other | Negative test |
| R13 | Same decisions, different gap boundaries | Identical reported ranges | Automated test |
| R14 | Every caption covered by quotes, decisions present | Qualified, never a plain `pass` | Automated test |
| R7, R8 | Draft helper on a partly decided transcript | Drafts only undecided captions, owner fields empty | Automated test |
| R16, R17, R18 | Existing-shape decisions file; result stored under old rules | Loads unedited, stays `accepted-omitted`; no reuse | Automated test |
| R19 | Documentation | Describes recording and reading `reviewed` | Owner reads it |

Verify: run `tests/test_gate_quote_drift.py` and the existing gate test suites; all pass with no network or model access.

## References

- parent — `_bmad-output/initiative-tran-van-phuc-knowledge-base/tickets/epic-summary-gate-reliability/epic-summary-gate-reliability.md`, Requirements E3-R2
- architecture — `_bmad-output/initiative-tran-van-phuc-knowledge-base/tickets/epic-summary-gate-reliability/arch-epic-summary-gate-reliability/arch-epic-summary-gate-reliability.md` (AD-1, AD-2, AD-3)
- evidence — `_bmad-output/initiative-tran-van-phuc-knowledge-base/audit/V-Qfwjo28Zg/regenerated-2.9j/gate-run9/record.md`, owner_gate gaps

## Notes

- Decision (2026-12-16, owner): option 2, a reviewed decision bound to the exact summary and the captions the owner read.
- Decision (2026-12-16, owner): the caption-gap `to-add` fix is part of this story.
- Decision (2026-12-16, owner): the 63 existing ranges stay as they are, including the 260 captions accepted between runs 8 and 9.
- Decision (2026-12-16, owner): 3.4's model-omission `to-add` gets the same rule (R20–R22). This amends 3.4's decision that coverage by passing claims clears a `to-add`: it now does so only after the summary changes. Evidence: on main, `test_partly_covered_range_still_blocks` and `test_to_add_covered_by_passing_claims_no_longer_blocks` differ only by a wider quote.
- High-risk check beyond the criteria: each of R2, R3, R4, R9 and R20 has a test that fails when its check is reverted.
- Scope exception granted 2026-12-16 by the owner; see the initiative file, "Scope exception extension — 2026-12-16 (story 3.5)".
