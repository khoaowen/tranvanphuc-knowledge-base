---
id: 20
type: story
title: "Gate: a contradiction reply that corrects itself is read as a dismissed finding, not blocked"
parent: epic-summary-gate-reliability
covers: [E3-R1]
context:
  - decisions/inbox.md
  - scripts/owner_gate.py
  - scripts/queue_state.py
  - docs/review-summaries.md
after: [19]
refined: true
hitl: true
risk: high
---

# Gate: a contradiction reply that corrects itself is read as a dismissed finding, not blocked

## Description

The whole-transcript contradiction check sometimes replies `contradicts: true` with quotes whose own reasons say they do not contradict the claim. It then adds "Correction: nothing contradicts", or answers `false` on the re-ask. Story 3.19 (R12, R13) blocks that entry every time, because the second reply does not repeat the first one's findings. On V-Qfwjo28Zg 2.9l this blocked annotations ann-003 and ann-008 in every run (run 16, 2026-12-28), so no pair could finish. Both claims already note the discrepancy the model quotes (Hải Dương and Hưng Yên; "chồng chị" and "bố chồng").

After this story each quote carries its own verdict. A well-formed reply whose quotes all say they do not contradict counts as no contradiction, and the owner sees every dismissed quote. This story changes `scripts/` and a paid prompt, so it needs a dated scope exception and owner review before merge. Human steps: the owner decides whether a self-dismissed quote may count as no contradiction, grants the scope exception, and reviews the merge.

## Requirements

Under E3-R1. Source: 2.9 run 16, annotations ann-003 and ann-008.

- **R1 — Verdict per quote.** Given a claim sent to the contradiction check, when the prompt is built, then it asks for a yes or no verdict with each piece of evidence.
- **R2 — Dismissed quotes.** Given a well-formed reply whose every quote says it does not contradict, when it is read, then the claim counts as having no contradiction.
- **R3 — Dismissed quotes shown.** Given a claim with dismissed quotes, when the report is written, then it lists each dismissed quote, its time and its reason.
- **R4 — Release lists them.** Given a release record that omits or rewords a dismissed quote, when release is checked, then the video is not publishable.
- **R5 — One yes wins.** Given a reply with any quote that says it contradicts, when it is read, then the finding is handled as today, reviewed or unreviewed.
- **R6 — Missing verdict.** Given a quote with a missing or non-boolean verdict, when it is read, then the entry is blocked.
- **R7 — Mixed top level.** Given a reply with `contradicts: false` and a quote that says it contradicts, when it is read, then the entry is blocked.
- **R8 — Re-ask kept.** Given a truncated or malformed reply, when it is read, then the model is asked exactly once more, and the two replies are never merged.
- **R9 — Trailing prose.** Given one JSON object followed by other text, when it is read, then it is treated as malformed (R8).
- **R10 — Cached outcome.** Given a cached outcome stored without per-quote verdicts, when the gate reads it, then it is not reused.
- **R11 — Rules version.** Given a result stored under the previous rules version, when the gate or release reads it, then it is not reused and not released.
- **R12 — Changed tests listed.** Given any existing assertion the build changes, when the plan is written, then it lists that assertion with the reason.

## Invariants & Boundaries

- Story 3.16's matching rules, its 60-second limit and its comparison of reviewed contradictions stay unchanged.
- Story 3.19's rules for a malformed or unusable first reply (R12, R13 there) stay, except where R2 above applies to a well-formed reply.
- Only the owner writes or approves a contradiction review or a release record. No tool fills either one in.
- The plain-`pass` rule in `queue_state.current_review` and `scripts/fidelity.py` stay unchanged. No new release path.
- Synthetic fixtures only, built in the tests. No paid or real gate run, and no model call in any test.
- No change to `videos/`, transcripts, audit files, `.github/`, `scripts/scan_secrets.py` or V-Qfwjo28Zg decisions.

## Scripts and tests touched

Expected; the build confirms the list in its plan.

- `scripts/owner_gate.py`: the contradiction prompt, reply check, cached-outcome check, finding identity, `RULES_VERSION`
- `scripts/queue_state.py`: the release record's list of dismissed quotes
- `tests/test_owner_gate.py`, `tests/test_gate_reachable.py`, and other gate tests that build contradiction replies or pin the rules version
- `docs/review-summaries.md`: the per-quote verdict and what the release record lists

## Verification

| Case | Input / Condition | Expected output | Check |
| --- | --- | --- | --- |
| R1 | Build the prompt | It asks for a verdict per quote | Automated test |
| R2, R3 | Reply with `contradicts: true` and every quote `false` | No contradiction; report lists the quotes and reasons | Automated test |
| R4 | Release record drops or rewords one dismissed quote | Not publishable | Negative test |
| R5 | One quote `true`, one `false` | Finding handled as today; the `false` one is listed | Automated test |
| R6, R7 | Missing or non-boolean verdict; `contradicts: false` with a `true` quote | Entry blocked | Negative tests |
| R8, R9 | Truncated reply; JSON then prose | One re-ask; never merged | Automated and negative tests |
| R10, R11 | Old cache entry; result under the old version | Not reused; not released | Negative test |
| ann-003 case | Fixture of the run 16 reply: `true`, two quotes whose reasons say consistent | No contradiction; two quotes listed | Automated test |

Verify: run `python3 -m unittest discover -s tests`; all pass offline, and the R2, R4 and R7 cases fail when the change is reverted.

## References

- evidence — `decisions/inbox.md`, D-358 and D-361 (3.19 R12, R13)
- related — `_bmad-output/initiative-tran-van-phuc-knowledge-base/tickets/epic-summary-gate-reliability/tickets/story-gate-a-contradiction-finding-carries-the-model-s-stated-reas.md`, R12 and R13
- parent — `_bmad-output/initiative-tran-van-phuc-knowledge-base/tickets/epic-summary-gate-reliability/epic-summary-gate-reliability.md`, Requirement E3-R1

## Notes

- Scope exception: recorded in the initiative file, "Scope exception extension — 2026-12-28 (story 3.20)". The hold is removed.
- Decision (2026-12-28, owner): "Approve": a quote the model itself marks "does not contradict" may be dismissed by the gate. It is the model's own judgement, so it can be wrong; R3 and R4 keep every dismissed quote visible to the owner and in the release record.
- Assumption: dismissal needs every quote to say no (R2). One `true` quote keeps today's handling (R5).
- Known limit: a wrongly dismissed quote is caught only if the owner reads the listed quotes against the transcript.
- Order: build before the next paid gate pair on V-Qfwjo28Zg 2.9l. R11 makes any pair stored earlier unusable.
- Owner review: this changes the publish gate and a paid prompt, so the owner reviews it before merge.
- High-risk check beyond the criteria: in a scratch copy, make the gate count a `true` quote as dismissed and confirm the R5 test fails.
