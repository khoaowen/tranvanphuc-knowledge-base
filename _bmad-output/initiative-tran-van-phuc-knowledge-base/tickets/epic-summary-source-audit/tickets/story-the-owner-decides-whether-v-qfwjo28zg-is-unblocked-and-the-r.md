---
id: 9
type: story
title: "The owner decides whether V-Qfwjo28Zg is unblocked, and the review gate runs on the chosen summary"
parent: epic-summary-source-audit
covers: [E2-R3, E2-R4]
after: [8]
refined: true
hitl: true
risk: high
---

# The owner decides whether V-Qfwjo28Zg is unblocked, and the review gate runs on the chosen summary

## Description

The review gate runs on the 2.8 candidate `regenerated-2.8/summary.md` (SHA-256 `e5db3498c1fa5329d98c4845cc07eff2aeb88df3fba9daf602450980487f4944`), in a temporary folder outside `videos/`, never on the applied 2.7 file. A passing result reaches the real file only if the owner says yes to copying the exact gated bytes into `videos/`, and that yes is separate from the gate result. The owner's steps are: permitting each paid gate run, deciding any failure the gate raises, and the separate yeses below. Nothing is published.

## Requirements

Verify: a gate run on the candidate names its SHA-256; V-Qfwjo28Zg becomes publishable only through a passing review of the exact bytes in `videos/` plus the owner's yeses; otherwise it stays blocked; `videos/` changes only as the owner approved; nothing is published.

1. **The gated file is the committed candidate** (E2-R4)
   **Given** the candidate, untracked at the start of 2.9
   **When** the owner says yes to committing it
   **Then** it is committed unchanged with SHA-256 `e5db3498…4944` before any gate run, and every gate run names the SHA-256 of the file it reviewed and the SHA-256 of the transcript it reviewed against.
   **And** no gate run starts on an uncommitted or changed candidate.

2. **A gate run is the only pass** (E2-R4)
   **Given** the 2.8 keep, accept and fix decisions
   **When** the result is recorded
   **Then** only a gate run's own verdict counts as pass or fail; no 2.8 decision, owner acceptance or second reading is called a pass.
   **And** under a passing verdict `coverage_complete` is true with no failing claim, concern or omission left, as `queue_state.current_review` requires.
   **And** if the gate does not pass, the verdict is recorded as the gate gave it, never as "pass with acceptances".

3. **Each paid run is permitted, and there are at most two** (E2-R4)
   **Given** a gate run uses codex quota
   **When** a run is about to start
   **Then** the owner has said yes to that run.
   **And** at most two runs happen in 2.9: one on the candidate, and one more only after a fix under criterion 4.

4. **One fix-and-rerun, decided by the owner** (E2-R3)
   **Given** the first run does not pass
   **When** the owner chooses to fix
   **Then** each failing claim, concern or omission is decided as fix, keep or accept with a reason and a date in `human-decisions.md`.
   **And** every fix goes into a new candidate `regenerated-2.9/summary.md`, never into `regenerated-2.8/summary.md`. It follows 2.8 AC3: a verbatim-checked quote at its cited timestamp where it adds text, nothing medical beyond the transcript, and an owner-approved exception named in Notes for any paraphrase.
   **And** the new candidate has its own SHA-256 and is committed (with the owner's yes) before the second run.
   **And** if the second run does not pass either, the result is recorded as fail, V-Qfwjo28Zg stays blocked, and 2.9 makes no further fix.

5. **Wording the gate sees for the first time is listed** (E2-R4)
   **Given** the candidate
   **When** the first gate result is recorded
   **Then** the record has a table of the new wording from Notes, each item with its gate verdict, so a failure on new wording is separable from a failure on text 2.7 already had.
   **And** wording added to a second candidate is listed the same way.

6. **Applying to `videos/` is a separate decision** (E2-R3)
   **Given** a run that passes on candidate SHA `X`
   **When** the owner is asked whether to replace the applied summary in `videos/`
   **Then** the yes or no is recorded on its own, after the gate result, with the date.
   **And** on yes, `videos/<V-Qfwjo28Zg>/summary.md` is byte-identical to the gated file (SHA-256 `X`); a copy with any other SHA-256 voids the result.
   **And** on no, `videos/` stays at SHA `8c910a25a0edc763e885db855c5d930fe4955ed061129dffcd46112366660979`.

7. **Unblocking is a third decision** (E2-R4)
   **Given** `videos/` holds the gated bytes
   **When** the owner is asked whether to unblock V-Qfwjo28Zg
   **Then** only a yes, recorded on its own, lets the passing `review.md` for SHA `X` be placed in `videos/`.
   **And** `queue_state.publishable` for V-Qfwjo28Zg is true only after that, never from the gate result alone.
   **And** on no, or on any gate result that is not pass, `videos/` has no `review.md` for V-Qfwjo28Zg and `publishable` is false.

8. **The 2.7 verdict stays fail** (E2-R4)
   **Given** the applied 2.7 file (SHA `8c910a25…0979`) failed four review runs
   **When** 2.9 ends
   **Then** the recorded verdict of that file is still fail, whatever the candidate's gate result is.
   **And** a gate verdict is attached only to the SHA-256 it reviewed.

9. **Nothing else moves** (E2-R4)
   **Given** the repo after 2.9
   **When** its changes are listed
   **Then** the only changes are the ticket records, `human-decisions.md`, the committed candidate or candidates, the gate's temporary-folder output kept under `audit/V-Qfwjo28Zg/regenerated-2.9/`, and, only on the owner's yeses in criteria 6 and 7, the `videos/` files named there.
   **And** no summary text added in 2.9 and no record written for it uses public-facing wording.
   **And** nothing is published.

## Boundaries

- Must not change: `scripts/`, transcripts, existing reviews, the audit JSON files, `regenerated-2.5/`, `regenerated-2.6/`, `regenerated-2.8/`, tickets 1.12, 2.7 and 2.8, and q7uDJG8YQ5c (publishable true by the 2026-10-26 amendment).
- Must not: replace the summary in `videos/`, unblock, or publish without the owner's explicit yes at that step; count a keep, accept or owner confirmation as a gate pass.
- Out of scope: the c275/c279 audio check (stays deferred, see Notes), omissions raised by one run only, and publication of any kind.

## References

- parent — `epic-summary-source-audit.md`, E2-R3 and E2-R4
- candidate — `../../../audit/V-Qfwjo28Zg/regenerated-2.8/summary.md`
- brief — `../../../audit/V-Qfwjo28Zg/regenerated-2.8/decision-brief.md`
- owner decisions, 2.8 section — `../../../audit/V-Qfwjo28Zg/human-decisions.md`
- final record of the applied file — `../../../audit/V-Qfwjo28Zg/regenerated-2.6/final-record.md`
- contract — `../../../summary-contract.md`
- earlier gate runs (how they ran, in a temporary folder) — `../../../audit/V-Qfwjo28Zg/regenerated-2.6/gate-run6/`

## Notes

- Decision (2026-11-21): the gate runs on the 2.8 candidate in a temporary folder, not on the applied file and not in `videos/`. The result becomes a result on the real file only by a byte-identical copy after the owner's separate yes (criteria 6 and 7). Any edit to the candidate after a gate run changes its SHA-256 and voids that run.
- Decision (2026-11-21): the candidate is committed (owner yes at that step) before the gate runs.
- Decision (2026-11-21): if the first run fails, 2.9 allows one fix-and-rerun (criterion 4), so at most two runs.
- Decision (2026-11-21): the c275/c279 audio check stays deferred and is not part of 2.9; the owner accepts the transcript-based wordings approved earlier. If a later audio check changes either wording, the candidate gets a new SHA-256 and any passed gate on the old one no longer applies.
- New wording the gate sees for the first time (line numbers are in the candidate; IDs are 2.7 applied-file IDs):
  - c152 (line 218): "Họ kể đôi lúc nhịp tim vẫn bị nhanh và thỉnh thoảng bị bóng đè khi ngủ." Owner-approved paraphrase of 01:31:24–01:31:30.
  - c568 (line 774): "cystein (xác nhận của người duyệt; phiên âm ghi “Fittain”)". Owner-confirmed by audio at 05:15:52; the transcript says "Fittain". The old summarizer note is removed.
  - c554 (line 761): "Bác sĩ nói người ta vẫn cho trẻ em bị sốt hoặc một số thuốc ngậm dưới lưỡi, …". Owner-approved paraphrase of 05:12:05–05:12:09, with its possible ambiguity disclosed in `human-decisions.md`.
  - Added disease sentence, section 00:07:11 (line 38): glutathion as the "ông vua để chúng ta thoát khỏi những các cái bệnh hiểm nghèo …" and "không rơi vào … bệnh lý ung thư", attributed to the doctor. Quote of 00:07:45–00:07:57.
  - Added symptoms sentence, section 03:13:53 (line 484): the listed signs in the doctor's review of bác Nghiên (hoa mắt chóng mặt, tay chân lạnh, da nhợt, thở hụt hơi), quoted from 03:15:55–03:16:16.
  - c419 (line 571): "Bác sĩ nói đây không phải những viên thuốc rời rạc …" (was "Bác sĩ nhấn mạnh"); the same attribution as c406 and c417.
  - Also new, from the 2.8 "Theo transcript" removal (not on the owner's list; shown so nothing is hidden): lines 510, 523, 531, 545, 561, 589, 597, 607, which now read "Phần nhận xét nêu…" or "Bác sĩ nói…", and the c434 change.
- Risk: the four earlier runs failed with 9–11 failing claims each and `coverage_complete` false. The gate may fail on text 2.8 kept, since keeps are not passes, so a fail is a likely outcome and a valid result of 2.9.
- Check outside the criteria (risk high): the owner reads the diff between the committed candidate and `videos/` before saying yes to criterion 6.
- Decision (2026-11-24, owner): for gate run 3 on `regenerated-2.9b/summary.md`, failing claims c384, c386, c491, c494 count as pass. This amends criterion 2 and the Must-not line for this run. The gate's raw verdict stays recorded as fail; 9 omissions and `coverage_complete` false are not covered by the amendment.
- Decision (2026-11-24, owner): after six gate runs the owner stops runs. Run-6 failures, omissions and coverage_complete false on regenerated-2.9e are accepted; the raw verdict stays fail and is not a pass. Ungated candidate regenerated-2.9f (c190 hedge restored, SHA 666403c2…ffa4) is the file proposed for criterion 6. Criteria 6 and 7 still need separate owner yeses.
- Ungated candidate `regenerated-2.9h/summary.md` (SHA-256 `e29c15c95585dba9550127ac5bb3c52b33f0133566e4f4d3b97b46946b1aae51`, commit ce32e14) is the latest candidate: 2.9g with c386, c408, c419, c421 attributed to "Phần nhận xét" instead of "Bác sĩ". It is ungated and not applied; `videos/` stays at `8c910a25…0979` and V-Qfwjo28Zg stays blocked. The owner has not yet decided which candidate (2.9f, 2.9g or 2.9h) goes to criterion 6; criteria 6 and 7 are open.
- Owner decisions (2026-11-27): (1) the candidate for criterion 6 is the new `regenerated-2.9i/summary.md` (SHA `94e1357d…685fe8`) = 2.9h plus the three run-6 omissions at 01:01:54, 04:26:01 and 04:31:09; (2) the run cap is amended to allow a gate run 7 on 2.9i only; (3) advance yes to apply to `videos/` (criterion 6) and unblock (criterion 7), but only after a passing gate on the exact 2.9i bytes, with the owner confirming again after seeing the result and the diff. If the gate does not pass, `videos/` stays at `8c910a25…0979` and V-Qfwjo28Zg stays blocked. Raw verdicts are recorded as the gate gives them.
- Gate run 7 (owner yes given, 2026-11-27) on `regenerated-2.9i/summary.md` (SHA `94e1357d…685fe8`): verdict **fail** (589 claims, 584 pass, 5 fail: c385, c460, c474, c497, c500, all owner-kept or reviewer-confirmed annotations; 0 concerns, 8 omissions, `coverage_complete` false). The three added omissions (c090, c486, c496) and the c386/c408/c419/c421 attribution fixes pass. Record: `audit/V-Qfwjo28Zg/regenerated-2.9i/gate-run7/`. The advance yes for criteria 6 and 7 is not triggered by a fail: not applied, not unblocked, `videos/` unchanged.
- Owner yes (2026-12-02): one gate run 8 on `regenerated-2.9i/summary.md` (SHA `94e1357d…685fe8`, unchanged, checked) with the new owner gate (stories 3.1/3.2, commits 88d50cd/2eab719). Run cap amended for run 8 on 2.9i only; it needs an owner-authored `annotations.json` and `omissions-decided.json` first, none exists yet. Not started. Criteria 2, 6 and 7 are unchanged: no qualified result counts as pass without its own dated amendment.
- Gate run 8 (done, once) on `regenerated-2.9i/summary.md` (SHA `94e1357d…685fe8`) with the new owner gate and 5 annotations: verdict **provisional fail** (589 claims: 581 pass, 5 owner_asserted, 3 fail c090/c496/c536; 1 material concern; 0 model omissions; `coverage_complete` false, gaps.pending 4573 because no omissions-decided.json). Not a pass. Record: `audit/V-Qfwjo28Zg/regenerated-2.9i/gate-run8/`. Not applied, not unblocked; `videos/` unchanged.
- Ungated candidate `regenerated-2.9j/summary.md` (2026-12-08, SHA `12ae7919…48d7`) is 2.9i with only line 135 (c090) changed. It uses a verbatim quote of 01:01:59–01:02:08, the owner's option (a). The 11 ledger entries are rebound and re-approved by the owner against the new SHA; validate_ledger shows 0 errors. No gate run, not applied, V-Qfwjo28Zg stays blocked; `videos/` unchanged. See `human-decisions.md` 2026-12-08.
- Owner audio check (2026-12-08) at 01:02:04–01:02:08: "cái này" is the sacrificial force. 2.9j is kept as committed; no new candidate.
- Gate run 9 (2026-12-15, done, once) on `regenerated-2.9j/summary.md` (SHA `12ae7919…48d7`) with the 11-entry ledger and 63 gap decisions: verdict **provisional fail** (590 claims: 579 pass, 11 owner_asserted, 0 fail; 0 concerns; 4 model omissions; `coverage_complete` false, gaps.pending 61). Not a pass. Record: `audit/V-Qfwjo28Zg/regenerated-2.9j/gate-run9/`. Not applied, not unblocked; criteria 6 and 7 not reached.

- Owner override (2026-12-28): 2.9l applied to `videos/` and V-Qfwjo28Zg unblocked without a gate pass. Last gate run 13: provisional fail, 0 claim fails, 3 model omissions, 42 gaps, `coverage_complete` false. Criteria 6 and 7 amended by the owner for this decision. See `audit/V-Qfwjo28Zg/human-decisions.md`.
