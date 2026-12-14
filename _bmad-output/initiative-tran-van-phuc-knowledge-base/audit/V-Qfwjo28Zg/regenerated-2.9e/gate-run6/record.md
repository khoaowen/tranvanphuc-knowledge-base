# 2.9 gate run 6 — candidate regenerated-2.9e/summary.md

- Summary reviewed: SHA-256 `60e863b79af60a5bf0a61972add3ef61b3d74a1782c6b3347ffc3e2f55ec0b68` (committed in 79bb155 before the run).
- Transcript reviewed against: SHA-256 `dedb6e4d414945da6e0c7895fbcdf5344d5c366305b1bcc7a034eb6cc59776e4`.
- review.md SHA-256 `3bfc04247f32d73ede98e799aa7a26ae6c80f8900681512a06f42562caad30d6`.
- Run in `/tmp/gate2.9-run6/work` (outside `videos/`), `scripts/review_summaries.py --no-commit`, exit 0. Owner yes given (fix-and-rerun, 2026-11-24).
- **Verdict (the gate's own): FAIL.** 587 claims, 578 pass, 9 fail, 2 concerns (minor), 3 omissions, `coverage_complete` false.
- Not applied to `videos/`; V-Qfwjo28Zg not unblocked.

## Failing claims (run-6 IDs)

| ID | Gate finding | Owner-amendment status |
|---|---|---|
| c384 | "Nhật Bản" reviewer-confirmed name not in transcript | covered |
| c495 | GSSG reviewer-confirmation note | covered |
| c498 | NADPH reviewer-confirmation note | covered |
| c190 | drops the hedge "dường như" in the revolution-soldiers/glutathion comparison (old text) | not covered |
| c223 | "bố chồng chị Ngân": the owner's correction is not in the transcript passage (owner-kept annotation) | not covered by name |
| c408 | "Bác sĩ nói …" for text read aloud by Khánh Lành from the doctor's written review | not covered |
| c419 | same attribution issue (passed in run 2) | not covered |
| c421 | same attribution issue (passed in run 2) | not covered |
| c459 | "1 1,5" breathing claim: the reviewer's confirmation is not in the transcript (owner-kept annotation) | not covered by name |

Concerns (minor): c190 hedge; c408/c419/c421 attribute to "Bác sĩ nói" content read by Khánh Lành (the doctor wrote it). Omissions (3): 01:01:54 (the sacrificial force creates more radicals), 04:26:01 (alpha carbon instability, also flagged in run 5), 04:31:09 (two damaged glutathions lock together).

## New-wording items — gate verdict

| Item | Run-6 claim | Verdict |
|---|---|---|
| c393 emphysema fix | c393 | pass |
| c015, c454, catalase, carbon alpha | c015, c454, c104, c484 | not among failures (pass) |
| c419 / c421 (2.7 new wording) | c419, c421 | **fail** (attribution; passed in run 2) |

## Reading

The c393 fix passes. The failure set changed again: six failures are new this run and none of them was failing in run 5. The gate is not stable between runs: c419 and c421 passed in run 2 and fail here on the same text. Raw verdict stays fail.

## Owner decision (2026-11-24)

Owner chose to stop gate runs after run 6. The run-6 failures (c190, c223, c384, c408, c419, c421, c459, c495, c498), the 3 omissions and `coverage_complete` false are accepted by the owner. The gate's raw verdict stays **FAIL**; this is not a gate pass. c190 is fixed in the ungated candidate `regenerated-2.9f/summary.md`. Applying (criterion 6) and unblocking (criterion 7) each need a separate owner yes.
