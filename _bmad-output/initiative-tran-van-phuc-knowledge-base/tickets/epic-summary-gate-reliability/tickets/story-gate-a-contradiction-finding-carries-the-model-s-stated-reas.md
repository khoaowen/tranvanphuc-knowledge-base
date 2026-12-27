---
id: 19
type: story
title: "Gate: a contradiction finding carries the model's stated reason"
parent: epic-summary-gate-reliability
covers: [E3-R1]
context:
  - decisions/inbox.md
  - scripts/owner_gate.py
  - scripts/queue_state.py
  - docs/review-summaries.md
after: [16]
refined: true
hitl: true
risk: high
---

# Gate: a contradiction finding carries the model's stated reason

## Description

A finding from the whole-transcript contradiction check holds only a quote and a time, so it does not say what the model objected to. After story 3.16, a different contradiction quoted around a named caption also counts as reviewed (D-343). After this story each such finding states the model's reason in one line, so the owner can tell the two apart. This story changes `scripts/` and a paid prompt under the 2026-12-27 scope exception, and merging needs owner review. It should be built before the next paid gate pair. Human steps: the owner reads each reason before a release, and reviews the merge.

## Requirements

Under E3-R1. Source: D-343, option B.

- **R1 — Reason asked.** Given a claim sent to the contradiction check, when the prompt is built, then it asks for a one-line reason with each piece of evidence.
- **R2 — Reason kept.** Given a reply whose evidence states a reason, when the run is evaluated, then the finding carries that reason unchanged.
- **R3 — No reason.** Given a contradiction with any evidence whose reason is missing, blank, not text or multi-line, when evaluated, then the entry is blocked.
- **R4 — Reason shown.** Given a finding with a reason, reviewed or unreviewed, when the report is written, then it shows the reason beside the quote and time.
- **R5 — Release lists reasons.** Given a release record whose overridden finding has a missing or different reason, when release is checked, then the video is not publishable.
- **R6 — Every distinct reason.** Given two runs that give different reasons for one quote and time, when the pair lists overridden findings, then both reasons are listed.
- **R7 — Wording does not block.** Given two runs that differ only in reason wording, when they are compared, then the difference does not block confirmation.
- **R8 — Reason decides nothing.** Given a finding, when it is matched against an owner's review, then its reason does not change the result.
- **R9 — Cached outcome.** Given a cached contradiction outcome with evidence that states no reason, when the gate reads it, then it is not reused.
- **R10 — Rules version.** Given a result stored under the previous rules version, when the gate or release reads it, then it is not reused and not released.
- **R11 — Changed tests listed.** Given any existing assertion the build changes, when the plan is written, then it lists that assertion with the reason.
- **R12 — One more question.** Given a contradiction check reply that is truncated or malformed, or whose verbatim quote has no usable reason, when it is read, then the model is asked exactly once more; a second unusable reply blocks the entry as R3 does, and the two replies are never merged. (D-358)
- **R13 — No contradiction lost.** Given a second reply that does not repeat every contradiction of the first, or a first reply that cannot be compared, when it is read, then the entry is blocked. (D-358, D-361)

## Invariants & Boundaries

- Story 3.16's matching rules, its 60-second limit and its comparison of reviewed contradictions by claim, ledger entry and named captions stay unchanged.
- Only the owner writes or approves a contradiction review or a release record. No tool fills either one in.
- The plain-`pass` rule in `queue_state.current_review` and `scripts/fidelity.py` stay unchanged. No new release path.
- Synthetic fixtures only, built in the tests. No paid or real gate run, and no model call in any test.
- No change to `videos/`, transcripts, audit files, `.github/`, `scripts/scan_secrets.py` or V-Qfwjo28Zg decisions.

## Scripts and tests touched

Expected; the build confirms the list in its plan.

- `scripts/owner_gate.py`: the contradiction prompt and reply check, cached-outcome check, finding identity, `RULES_VERSION`
- `scripts/queue_state.py`: the release record's list of overridden findings
- `tests/test_owner_gate.py`, `tests/test_gate_reachable.py`, and other gate tests that build contradiction replies or pin the rules version
- `docs/review-summaries.md`: the reason, and what the release record lists

## Verification

| Case | Input / Condition | Expected output | Check |
| --- | --- | --- | --- |
| R1, R2, R4 | Fake checker replies with a reason | Prompt asks for it; finding and report carry it | Automated test |
| R3 | Reason missing, blank, a number, or two lines | Entry blocked | Negative test |
| R5 | Release record drops or rewords one reason | Not publishable | Negative test |
| R6, R7 | Two runs, same quote, different reason wording | Pair confirms; both reasons listed | Automated test |
| R8 | Unreviewed quote with a reason copied from the reviewed one | Claim fails | Negative test |
| D-343 case | Two different contradictions quoted around one named caption | Both count as reviewed; report shows two different reasons | Automated test |
| R9, R10 | Cached outcome without a reason; result under the old version | Not reused; not released | Negative test |
| R12 | Unusable first reply, then a usable or an unusable one | Second reply used; or entry blocked; never more than two questions | Automated and negative tests |
| R13 | Second reply with fewer, other or no contradictions | Entry blocked | Negative test |

Verify: run `python3 -m unittest discover -s tests`; all pass offline, and the R2, R3 and R5 cases fail when the change is reverted.

## References

- evidence — `decisions/inbox.md`, D-343 and D-350
- related — `_bmad-output/initiative-tran-van-phuc-knowledge-base/tickets/epic-summary-gate-reliability/tickets/story-gate-a-contradiction-review-is-tied-to-the-disputed-caption.md`, R11 and Notes (known limit)
- parent — `_bmad-output/initiative-tran-van-phuc-knowledge-base/tickets/epic-summary-gate-reliability/epic-summary-gate-reliability.md`, Requirement E3-R1

## Notes

- Scope exception: recorded in the initiative file, "Scope exception extension — 2026-12-27 (story 3.19)".
- Order: build before the next paid gate pair. R10 makes any pair stored before this story unusable, so a pair paid for earlier would be lost.
- Owner review: this changes the publish gate and a paid prompt, so the owner reviews it before merge.
- Assumption: a missing reason blocks the entry (R3), as an unverifiable quote does today (D-350).
- Decision (2026-12-27, owner): replied "Ok" to the coordinator's recommendation on D-358: ask the model once more before blocking. Added here as R12 and R13; R3 then applies to the second reply.
- Assumption: the reason is shown to the owner and listed in the release record, and is never compared by code (R5-R8, D-350).
- Known limit: the reason is the model's own words and may be wrong or vague; the owner still reads the captions in the transcript.
- High-risk check beyond the criteria: in a scratch copy, drop the reason from the release check and confirm the R5 test fails.
