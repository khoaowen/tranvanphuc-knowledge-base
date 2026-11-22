---
id: 8
type: story
title: "Each failing claim and repeated concern in the four V-Qfwjo28Zg review runs of the applied 2.7 summary is decided, and fixes are made only in a candidate summary"
parent: epic-summary-source-audit
covers: [E2-R3, E2-R4]
after: [7]
refined: true
hitl: true
risk: high
---

# Each failing claim and repeated concern in the four V-Qfwjo28Zg review runs of the applied 2.7 summary is decided, and fixes are made only in a candidate summary

## Description

The four review runs (codex1, codex2, opus1, opus2) of the applied 2.7 summary all returned fail with `coverage_complete` false. The owner decides each of the 16 failing claims and each of the 7 concerns or omissions raised by two or more runs as fix, keep, or accept with a reason. The draft brief `regenerated-2.8/decision-brief.md` already lists a draft decision for each of the 16 claims (15 keep, 1 fix: c152). The owner confirms or changes each of them, and decides the 7 repeated items, which have none yet. Fixes go only into the candidate `regenerated-2.8/summary.md`. No gate runs here. The owner's step is the decisions. The c275/c279 audio check stays deferred.

## Acceptance Criteria

1. **Every item decided**
   **Given** the 16 failing claims and the 7 repeated concerns or omissions in the brief
   **When** the owner has gone through them
   **Then** each has one recorded decision (fix, keep, or accept), a reason, and the owner's date in `human-decisions.md`. A draft decision counts only once the owner has confirmed it.
2. **Attribution items settled**
   **Given** c406, c417 and c419, which all four runs fail on speaker attribution
   **When** the owner decides
   **Then** the decision says whether "Bác sĩ nói" stays (the doctor wrote the note read aloud) or the wording changes, and the same wording is used for all three.
3. **Fixes only in the candidate**
   **Given** a decision of fix
   **When** it is applied
   **Then** the change is in `regenerated-2.8/summary.md` only, is a verbatim-checked quote at its cited timestamp where it adds text, and adds nothing medical beyond the transcript. Exceptions: for c152, the owner-approved paraphrase may remain after checking it against the transcript at 01:31:24–01:31:30; for repeated concern 6 (c554), the owner-approved paraphrase may remain instead of a verbatim quote; it must be checked against the transcript at 05:12:05–05:12:09, with its potential ambiguity disclosed in `human-decisions.md`. For c568, the owner's audio-confirmed correction “cystein” may replace transcript “Fittain” at 05:15:52, with both the owner confirmation and transcript wording disclosed.
4. **Candidate bound to its SHA**
   **Given** the candidate after the fixes
   **When** it is hashed
   **Then** its SHA-256 is recorded, differs from `8c910a25a0edc763e885db855c5d930fe4955ed061129dffcd46112366660979`, and the file has no "Theo transcript" wording.
5. **Acceptance is not a pass**
   **Given** the decisions
   **When** they are summarised
   **Then** no item decided as keep or accept is counted as passing, and the verdict stays fail until 2.9 runs the gate.
6. **Stays blocked**
   **Given** the repo after the work
   **When** `queue_state.publishable` runs for V-Qfwjo28Zg
   **Then** it returns false, and no `review.md` or `.review-progress.json` exists for it.

## Boundaries

- Must not change: `videos/` (the applied summary keeps SHA `8c910a25…0979`), `scripts/`, the audit JSON files, `regenerated-2.5/`, `regenerated-2.6/`, the four run folders in `regenerated-2.8/`, transcripts, reviews, tickets 1.12 and 2.7.
- Must not: run the review gate, unblock or publish, edit the epic text, or commit anything except the ticket records and `human-decisions.md`.
- Out of scope: omissions raised by one run only, and the c275/c279 audio check. The owner can add either, with a dated Decision line.

## References

- brief — `../../../audit/V-Qfwjo28Zg/regenerated-2.8/decision-brief.md`
- candidate — `../../../audit/V-Qfwjo28Zg/regenerated-2.8/summary.md`
- final record of the applied file — `../../../audit/V-Qfwjo28Zg/regenerated-2.6/final-record.md`
- earlier owner decisions — `../../../audit/V-Qfwjo28Zg/human-decisions.md`
- parent — `epic-summary-source-audit.md`, E2-R3 and E2-R4

## Notes

- Decision (2026-11-21): For repeated concern 6 (c554) only, keep the source-checked paraphrase rather than require a verbatim quote. The owner prefers it to the awkward transcript wording despite its disclosed ambiguity.
- Decision (2026-11-21): For c152 only, retain the owner-approved paraphrase, checked against 01:31:24–01:31:30, instead of requiring a verbatim quote.
- Decision (2026-11-21): For c568 only, allow the owner's audio-confirmed “cystein” in place of transcript “Fittain”, retaining the disclosure of the confirmation and transcript wording.
- Other fixes remain subject to AC3's verbatim-quote requirement.
- Assumption: the draft decisions in the brief (dated 2026-11-16 where marked) are proposals until the owner confirms them in this ticket.
- Verified (2026-11-21): the candidate contains the "Theo transcript" replacements and the c152 fix described in the brief; subsequent owner-approved changes are recorded in `human-decisions.md`.
- Open question: whether the 2.9 gate runs on the candidate or on the applied file. This does not block 2.8.
- Check outside the criteria (risk high): the owner reads the diff between the candidate and the applied summary.
- Completion evidence (2026-11-21): All 16 claims and seven repeated items are decided in `human-decisions.md`; the owner-approved changes and AC3 exceptions are recorded there and above. Candidate SHA-256: `e5db3498c1fa5329d98c4845cc07eff2aeb88df3fba9daf602450980487f4944`; the candidate contains no "Theo transcript". The applied summary remains `8c910a25a0edc763e885db855c5d930fe4955ed061129dffcd46112366660979`; `queue_state.publishable` is false for V-Qfwjo28Zg and no `review.md` or `.review-progress.json` exists there. The four runs still fail; no gate was run. The candidate diff remains for owner inspection before final acceptance.
