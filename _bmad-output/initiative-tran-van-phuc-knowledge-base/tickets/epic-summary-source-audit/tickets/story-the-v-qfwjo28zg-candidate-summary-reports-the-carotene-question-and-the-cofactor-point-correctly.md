---
id: 10
type: story
title: "The V-Qfwjo28Zg candidate summary reports the carotene question and the cofactor point correctly"
parent: "epic-summary-source-audit"
covers: [E2-R3, E2-R4]
okrs: []
invariants: []
context:
  - _bmad-output/initiative-tran-van-phuc-knowledge-base/audit/V-Qfwjo28Zg/regenerated-2.9j/summary.md
  - _bmad-output/initiative-tran-van-phuc-knowledge-base/audit/V-Qfwjo28Zg/regenerated-2.9j/owner-brief-gate-run9.md
  - videos/2026-10-10-so-135-glutathione-can-bang-oxy-hoa-khu-phuc-hoi-ty-the-va-bao-ve-te-bao-tu-cap-do-phan-tu/transcript.md
after: [8]
refined: false
hitl: false
risk: high
---

# The V-Qfwjo28Zg candidate summary reports the carotene question and the cofactor point correctly

## Description

The 2.9j candidate misreports one viewer's question and leaves one stated point out of a section. This story fixes both in a new candidate that story 2.9 can gate.

Risk is high: the summary is meant for publication and currently attributes to a viewer a health question they did not ask.

## Requirements

- **E2-R3 REQ-01, new candidate:** WHEN applying this story, the builder shall write the corrected copy of the 2.9j summary to `regenerated-2.9k/summary.md`.
- **E2-R3 REQ-02, question:** The `[02:06:24]` answer shall report that the viewer asked whether eating carotene caused the jaundice.
- **E2-R3 REQ-03, carotene cut:** The `[02:06:24]` answer shall report that the viewer cut carotene entirely and the jaundice stayed.
- **E2-R3 REQ-04, viewer's reading:** The `[02:06:24]` answer shall attribute the iron-deficiency anaemia, haemolysis and jaundice explanation to the viewer as their own reading.
- **E2-R3 REQ-05, cofactors:** The `[04:44:28]` answer shall report the doctor saying glutathione does not work without cofactors.
- **E2-R3 REQ-06, enzymes:** The `[04:44:28]` answer shall report the doctor saying that, without cofactors, even ample glutathione and its enzymes do not work.
- **E2-R3 REQ-07, no additions:** The builder shall add only statements the transcript supports, each attributed to its speaker, with no medical advice.
- **E2-R3 REQ-08, scope:** The builder shall leave all other lines of the candidate identical to 2.9j.
- **E2-R4 REQ-09, voided reviews:** The story report shall state that review entries bound to the 2.9j SHA-256 are void for the new candidate.
- **E2-R4 REQ-10, owner fields:** The builder shall leave `disposition`, `rationale` and `date` in every `omissions-decided.json` unchanged.
- **E2-R4 REQ-11, still blocked:** IF any requirement cannot be met, THEN the builder shall stop, report it and leave V-Qfwjo28Zg blocked.

## Invariants & Boundaries

- Must not change: anything under `regenerated-2.9j/` or `videos/`, any `review.md`, review-progress file or script.
- Not in this story: running `./review-summaries` or `./review-batch`, re-approving review entries, gating, unblocking or publishing.

## Verification

| Case / ID | Input / Condition | Expected Observable Output | Check Method |
| --- | --- | --- | --- |
| REQ-01, REQ-08 | Diff 2.9j against 2.9k | Only the `[02:06:24]` and `[04:44:28]` answers differ | `diff` |
| REQ-02 to REQ-04 | Captions 02:07:41 to 02:08:18 | Carotene question, carotene cut, jaundice stayed, iron reading attributed to the viewer | Read against transcript |
| REQ-05, REQ-06 | Captions 04:44:53 to 04:45:11 | Both cofactor statements present, attributed to the doctor | Read against transcript |
| REQ-07 | The two changed answers | No unsupported statement and no advice | Read against transcript |
| REQ-09 | Story report | Names the old and new SHA-256 and says old review entries are void | Read report, `sha256sum` |
| REQ-10, REQ-11 | Git diff of the change | No owner field, `videos/`, review or script change | `git diff --stat` |

Verify: a reader compares the two changed answers with the cited captions and finds both errors gone.

## References

- parent — `_bmad-output/initiative-tran-van-phuc-knowledge-base/tickets/epic-summary-source-audit/epic-summary-source-audit.md`, Requirements and Boundaries
- evidence — `_bmad-output/initiative-tran-van-phuc-knowledge-base/audit/V-Qfwjo28Zg/regenerated-2.9j/owner-brief-gate-run9.md`, A3 and B10
- source — the video's `transcript.md` (path in `context`), 02:07:41 to 02:08:18 and 04:44:53 to 04:45:11
- related — story 2.9, the gate and unblock decision

## Notes

- Decision: 2026-12-23, the owner asked for this one story to fix both errors (task instruction).
- Assumption: the fix goes into a new `regenerated-2.9k/` folder, so the run-9 evidence bound to 2.9j stays intact (D-130).
- Assumption: the bold question line above the `[02:06:24]` answer is the summary's own topic line and stays unchanged (D-132).
- Open question: which candidate story 2.9 gates next is decided there; this story does not edit 2.9.
- Check beyond the criteria: the owner reads both changed answers against the captions before any gate run.
