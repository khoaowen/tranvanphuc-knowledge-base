---
title: '2.9 Owner-gated review of the V-Qfwjo28Zg 2.8 candidate'
type: chore
ticket: 'story-the-owner-decides-whether-v-qfwjo28zg-is-unblocked-and-the-r'
created: '2026-11-22'
status: ready-for-dev
baseline_revision: 'a6ca012d91ba53b5b72eee9ed9e3fef77219fe81'
route: oneshot
route_source: auto
risk: high
review: ''
review_source: ''
lenses_ran: []
review_loop_iteration: 0
context: []
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** V-Qfwjo28Zg is blocked: the applied 2.7 summary (SHA-256 `8c910a25…0979`) failed four gate runs. The 2.8 candidate `regenerated-2.8/summary.md` (SHA-256 `e5db3498…4944`, committed in `eb2cd89`) has never been gated.

**Approach:** Run the review gate on the candidate in a temporary folder outside `videos/`, one owner-permitted paid run at a time, at most two (amended by the owner 2026-11-24 to three: a third run on `regenerated-2.9b/summary.md`). The gate's own verdict is the only pass. Applying to `videos/` and unblocking are two further separate owner yeses. All acceptance criteria are in the ticket story file and are not restated here.

## Boundaries & Constraints

**Always:** every step that spends quota, changes `videos/`, or unblocks waits for the owner's explicit yes, recorded with the date. Every gate record names the SHA-256 of the summary and of the transcript it reviewed. A fix goes into a new `regenerated-2.9/summary.md`, committed (owner yes) before the second run.

**Never:** edit `regenerated-2.8/`, `scripts/`, transcripts, existing reviews, other tickets, or q7uDJG8YQ5c. Never call a keep, accept or owner confirmation a pass. Never publish. No public-facing wording.

</frozen-after-approval>

## Implementation Notes

Oneshot: the work is an operator-run procedure plus records, with no code change.

- Gate run 1 (owner yes given): candidate SHA `e5db3498…4944`, verdict **fail** (9 failing claims, 2 concerns, 2 omissions, `coverage_complete` false). Record and output: `audit/V-Qfwjo28Zg/regenerated-2.9/gate-run1/`. New wording passed. Next: owner decides fix/keep/accept per failure (criterion 4); one more run allowed. `videos/` untouched, still blocked.
- Gate run 2 (owner yes given) on 2.9 candidate `0a027bba…d8e8` (commit 80c0df3): verdict **fail** (6 failing claims, 3 omissions, `coverage_complete` false). Record: `audit/V-Qfwjo28Zg/regenerated-2.9/gate-run2/`. Owner amended on 2026-11-24: a third run is allowed on `regenerated-2.9b/summary.md` (SHA `0b754140…f476`). V-Qfwjo28Zg stays blocked; applying and unblocking are not reached.
- Gate run 3 (owner yes given) on `regenerated-2.9b/summary.md` (SHA `0b754140…f476`): verdict **fail** (583 claims, 579 pass, 4 fail: c384, c386, c491, c494; 0 concerns, 9 omissions, `coverage_complete` false). c314, c490, c530 edits all pass. Record: `audit/V-Qfwjo28Zg/regenerated-2.9b/gate-run3/`. Not applied, not unblocked.
- Gate run 9 (owner yes given, 2026-12-15, run once) on `regenerated-2.9j/summary.md` (SHA `12ae7919…48d7`) with the 11-entry ledger and 63 gap decisions: verdict **provisional fail** (590 claims: 579 pass, 11 owner_asserted, 0 fail; 0 concerns, 4 model omissions, `coverage_complete` false, 61 caption gaps pending). Not a pass. Record: `audit/V-Qfwjo28Zg/regenerated-2.9j/gate-run9/`. Not applied, not unblocked.
- Gate run 10 (owner yes given, 2026-12-23, run once) on `regenerated-2.9k/summary.md` (SHA `1b2ce6b1…62e8`) with the 11-entry ledger re-bound to 2.9k by owner agreement (D-191) and the 77 decisions from 2.9j: verdict **provisional fail** (592 claims: 581 pass, 11 owner_asserted, 0 fail; 0 concerns, 4 new undecided model omissions, `coverage_complete` false, 54 caption gaps pending). The new wording on lines 323 and 721 passed. Not a pass. Record: `audit/V-Qfwjo28Zg/regenerated-2.9k/gate-run10/`. Not applied, not unblocked.
- Gate run 11 (owner yes given, 2026-12-23, run once) on `regenerated-2.9l/summary.md` (SHA `fbb4e1dd…fb13`) with the 11-entry ledger re-bound to 2.9l (D-230) and 90 decisions (2.9k's 77 plus 13 from the owner's 2026-12-23 reply; model-002 is a coordinator default, D-231): verdict **provisional fail** (594 claims: 583 pass, 11 owner_asserted, 0 fail; 0 concerns, 1 new undecided model omission, `coverage_complete` false, 37 caption gaps pending, all in windows with no owner decision). The new wording on lines 357 and 733 passed. Not a pass. Record: `audit/V-Qfwjo28Zg/regenerated-2.9l/gate-run11/`. Not applied, not unblocked.
- Gate run 12 (owner yes given, 2026-12-23, run once) on `regenerated-2.9l/summary.md` (SHA `fbb4e1dd…fb13`, unchanged) with the 11-entry ledger and 112 decisions (90 plus model-005 and 21 `reviewed`, from the owner's 2026-12-23 reply 'Accept and yes'). reviewed-027 was first withheld under the coordinator's own safeguard, then recorded on the coordinator's judgement, for the owner to confirm (D-240, D-250). Verdict **provisional fail** (594 claims: 583 pass, 10 owner_asserted, 1 fail; 0 concerns, 1 undecided model omission, `coverage_complete` false, 0 caption gaps pending). The fail is c499: the captions say 'GSGS' where the summary says GSSG, and ann-006 has no recorded review of that contradiction. The open omission is 02:50:57-02:51:05. Not a pass. Next step: D-251. Record: `audit/V-Qfwjo28Zg/regenerated-2.9l/gate-run12/`. Not applied, not unblocked.
- Prep for a possible gate run 13 (2026-12-24, no paid call): the owner's 2026-12-23 decisions are transcribed into `regenerated-2.9l/`: model-006 (`accepted-omitted`, 02:50:57-02:51:06, D-260) and a `contradiction_review` on ann-006 for c499 (D-261). `summary.md` unchanged (SHA `fbb4e1dd…fb13`). Offline check: ledger 11 valid, 0 errors; 113 decisions valid. An offline replay of run 12's stored findings reads c499 as owner_asserted with no open omission; this is not a gate result. The review matches only the run-12 quote and time range (D-262). Another run needs a separate owner yes. Not applied, not unblocked.
- Gate run 13 (owner yes given, 2026-12-23, run once) on `regenerated-2.9l/summary.md` (SHA `fbb4e1dd…fb13`, unchanged) with the 11-entry ledger, two more owner-approved 'GSGS' spans on ann-006, and 113 decisions: **no verdict**. All 11 chunks and the coverage audit finished, then the gate stopped with exit 1 because the contradiction check for ann-003 returned a truncated or malformed reply. No `review.md` was written and the run was not repeated. Not a pass. An offline replay of the cached findings (not a gate result) shows no failing claim but 4 undecided model omissions, so finishing this run would not give a pass until they are decided. Next step: D-270, D-271. Record: `audit/V-Qfwjo28Zg/regenerated-2.9l/gate-run13/`. Not applied, not unblocked.
- Gate run 14 (owner yes given, 2026-12-23, run once) on `regenerated-2.9l/summary.md` (SHA `fbb4e1dd…fb13`, unchanged) with the 11-entry ledger and 117 decisions (113 plus model-007 to model-010, the four run 13 omissions the owner accepted). It resumed run 13: the 11 chunk reviews and the coverage audit came from run 13's cache, and only the contradiction checks were new. Verdict **provisional pass with 11 owner-asserted claims and 95 accepted omissions** (594 claims: 583 pass, 11 owner_asserted, 0 fail; 0 concerns, 5 model omissions, all accepted, `coverage_complete` true, 0 caption gaps pending). Provisional, not final, and it does not count under criterion 2 without a confirming `--final` run (D-280) and a dated owner amendment (D-281). Record: `audit/V-Qfwjo28Zg/regenerated-2.9l/gate-run14/`. Not applied, not unblocked.
- **Owner amendment to criterion 2 (2026-12-23, owner: Khoa; recorded before gate run 15).** Owner's words: "Yes yes", in reply to two questions put by the coordinator. As the coordinator relayed them: (a) ONE paid `--final` gate run 15 on `regenerated-2.9l/summary.md` to confirm run 14 (D-280); (b) "for 2.9l a final 'pass with N owner-asserted claims and M accepted omissions' counts as a pass for the 2.9 ticket" (D-281). Scope: only `regenerated-2.9l/summary.md`, SHA-256 `fbb4e1dd0a07fa2b46b778f4a6f1bc5d6f728f338e8509a597e70991c7b9fb13`, and only a final verdict of that form. A provisional, `unresolved`, `unconfirmed`, `flag` or `fail` result does not count. The raw verdict is still recorded as the gate gives it. Criteria 6 (apply) and 7 (unblock) are unchanged and each needs its own owner yes.
- Gate run 15 (owner yes given, 2026-12-23, `--final`, run once) on `regenerated-2.9l/summary.md` (SHA `fbb4e1dd…fb13`, unchanged) with the same 11-entry ledger and 117 decisions as run 14. A full run with no cache, compared with run 14. Verdict **unresolved** (its own verdict before the comparison: `fail`; 594 claims: 583 pass, 10 owner_asserted, 1 fail; 0 concerns, 4 model omissions, 2 undecided, `coverage_complete` false, 0 caption gaps pending). The fail is c499: the captions say 'GSGS' where the summary says GSSG, and the quoted span 04:31:01-04:31:52 matches none of the three spans the owner reviewed on ann-006 (the D-262 risk). The open omissions are 01:15:55-01:16:08 and 04:12:21-04:12:39. Not a pass; run 14 is not confirmed and the amendment above does not apply. Next step: D-290, D-291, D-292. Record: `audit/V-Qfwjo28Zg/regenerated-2.9l/gate-run15/`. Not applied, not unblocked.


## Verification

**Commands:**
- `sha256sum _bmad-output/initiative-tran-van-phuc-knowledge-base/audit/V-Qfwjo28Zg/regenerated-2.8/summary.md` -- expected: `e5db3498c1fa5329d98c4845cc07eff2aeb88df3fba9daf602450980487f4944`
- `git status --short videos scripts` -- expected: no change unless the owner approved applying

**Manual checks:**
- Each gate run record names both SHA-256 values, and the new-wording table from the ticket Notes has a verdict per item.
- `videos/…/summary.md` is either still `8c910a25…0979` or byte-identical to the gated file; `review.md` is there only after the unblock yes.
- Owner amendment (2026-11-24): run-3 failures c384, c386, c491, c494 count as pass; raw gate verdict stays fail; omissions (9) and `coverage_complete` false remain open. Not applied, not unblocked.
- Owner decision (2026-11-24): run-3 omissions 2–7 accepted; items 1, 8, 9 added in new candidate `regenerated-2.9c/summary.md` (SHA `825c0ab6…8c54`), committed, not gated. A fourth run needs a separate owner yes. Not applied, not unblocked.
- Gate run 4 (owner yes given) on `regenerated-2.9c/summary.md` (SHA `825c0ab6…8c54`): verdict **fail** (587 claims, 582 pass, 5 fail: c015, c384, c454, c495, c498; 3 concerns, 6 omissions, `coverage_complete` false). Of these, c384/c495/c498 are covered by the owner amendment; c015 and c454 are not. Record: `audit/V-Qfwjo28Zg/regenerated-2.9c/gate-run4/`. Not applied, not unblocked.
- Owner chose fix-and-rerun (2026-11-24): candidate `regenerated-2.9d/summary.md` (SHA `502a4855…2460`) fixes c015 and c454; fifth gate run authorised.
- Gate run 5 (owner yes given) on `regenerated-2.9d/summary.md` (SHA `502a4855…2460`): verdict **fail** (587 claims, 584 pass, 3 fail: c384, c393, c495; 1 concern, 8 omissions, `coverage_complete` false). c384/c495 are covered by the owner amendment; c393 is not. c015 and c454 fixes pass. Record: `audit/V-Qfwjo28Zg/regenerated-2.9d/gate-run5/`. Not applied, not unblocked.
- Owner chose fix-and-rerun again (2026-11-24): candidate `regenerated-2.9e/summary.md` (SHA `60e863b7…0b68`) fixes c393; sixth gate run authorised.
- Gate run 6 (owner yes given) on `regenerated-2.9e/summary.md` (SHA `60e863b7…0b68`): verdict **fail** (587 claims, 578 pass, 9 fail: c190, c223, c384, c408, c419, c421, c459, c495, c498; 2 minor concerns, 3 omissions, `coverage_complete` false). c393 fix passes. Record: `audit/V-Qfwjo28Zg/regenerated-2.9e/gate-run6/`. Not applied, not unblocked.
- Owner stopped gate runs after run 6 (2026-11-24): accepted run-6 failures/omissions; raw verdict fail. Ungated candidate `regenerated-2.9f/summary.md` (SHA `666403c2…ffa4`) restores the c190 hedge. Not applied, not unblocked.
- Owner decision (2026-11-24): keep all owner annotations as reliable source. Ungated candidate `regenerated-2.9g/summary.md` (SHA `7083ad73…e930`) = 2.9f with annotations restored (c223, c314/c435, c651, GSSG, c530-adjacent). Not applied, not unblocked.
- Ungated candidate `regenerated-2.9h/summary.md` (SHA `e29c15c9…1aae51`, commit ce32e14) = 2.9g with attribution fixes c386, c408, c419, c421 ("Bác sĩ" → "Phần nhận xét", because Khánh Lành read the doctor's written review aloud); 2.9g owner annotations kept. No gate run covers this file (gate runs stopped after run 6). Not applied, not unblocked (`queue_state.publishable` false).
- Owner decisions (2026-11-27): (1) the candidate for criterion 6 is the new `regenerated-2.9i/summary.md` (SHA `94e1357d…685fe8`) = 2.9h plus the three run-6 omissions at 01:01:54, 04:26:01 and 04:31:09; (2) the run cap is amended to allow a gate run 7 on 2.9i only; (3) advance yes to apply to `videos/` (criterion 6) and unblock (criterion 7), but only after a passing gate on the exact 2.9i bytes, with the owner confirming again after seeing the result and the diff. If the gate does not pass, `videos/` stays at `8c910a25…0979` and V-Qfwjo28Zg stays blocked. Raw verdicts are recorded as the gate gives them.
- Gate run 7 (owner yes given, 2026-11-27) on `regenerated-2.9i/summary.md` (SHA `94e1357d…685fe8`): verdict **fail** (589 claims, 584 pass, 5 fail: c385, c460, c474, c497, c500, all owner-kept or reviewer-confirmed annotations; 0 concerns, 8 omissions, `coverage_complete` false). The three added omissions (c090, c486, c496) and the c386/c408/c419/c421 attribution fixes pass. Record: `audit/V-Qfwjo28Zg/regenerated-2.9i/gate-run7/`. The advance yes for criteria 6 and 7 is not triggered by a fail: not applied, not unblocked, `videos/` unchanged.
