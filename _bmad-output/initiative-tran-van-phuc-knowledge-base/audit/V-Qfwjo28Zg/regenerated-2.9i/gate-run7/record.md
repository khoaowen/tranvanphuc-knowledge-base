# 2.9 gate run 7 — candidate regenerated-2.9i/summary.md

- Summary reviewed: SHA-256 `94e1357dbbbef00b7f3eae61c942f804d37effbc8ffe40bc47823c93f2685fe8` (committed in daf502a before the run).
- Transcript reviewed against: SHA-256 `dedb6e4d414945da6e0c7895fbcdf5344d5c366305b1bcc7a034eb6cc59776e4`.
- review.md SHA-256 ``.
- Run in `/tmp/gate2.9-run7/work` (outside `videos/`), `scripts/review_summaries.py --no-commit`, exit 0. Owner yes given (2026-11-27, run cap amended).
- **Verdict (the gate's own): FAIL.** 589 claims, 584 pass, 5 fail, 0 concerns, 8 omissions, `coverage_complete` false.
- Not applied to `videos/`; V-Qfwjo28Zg not unblocked.

## Failing claims (run-7 IDs)

| ID | Gate finding |
|---|---|
| c385 | "Nhật Bản" reviewer-confirmed name not in transcript (transcript reads "bản") |
| c460 | reviewer's "thì thở ra" confirmation not in transcript |
| c474 | Hải Dương vs Hưng Yên note; no doctor statement of Hải Dương in the cited chunk |
| c497 | GSSG reviewer-confirmation note: no transcript evidence |
| c500 | NADPH reviewer-confirmation note: no transcript evidence |

All five are owner-kept annotations or reviewer-confirmed notes (earlier ids c384, c459, c223, c495, c498); the owner amendment of 2026-11-24 covered c384/c495/c498 only by name. c408, c419, c421, c190, c386 no longer fail: the attribution fixes pass.

## New-wording items — gate verdict

| Item | Run-7 claim | Verdict |
|---|---|---|
| 01:01:54 sacrificial step creates free radicals | c090 | pass |
| 04:26:01 alpha carbon unstable | c486 | pass |
| 04:31:09 damaged glutathions lock together | c496 | pass |
| c408, c419, c421, c386 attribution to "Phần nhận xét" | not failed | pass |

## Omissions (8, new set)

00:37:43 (H2O2 after SOD), 00:48:17 (H2O2 second most dangerous), 01:20:23 (viewer, allergic dermatitis), 01:38:03 (doctor's childhood malnutrition), 01:39:15 (bác Điểm's child), 02:08:05 (Ngọc Thơ, carotene), 03:11:49 (muscle role), 04:12:21 (COPD air trapping). The three omissions of run 6 are no longer raised.

## Result

Raw verdict is fail, not a pass. Under criteria 6 and 7 the owner's advance yes applies only after a passing gate, so `videos/` is unchanged (`8c910a25…0979`) and V-Qfwjo28Zg stays blocked (publishable false). Next owner decision needed: accept the 5 failures and 8 omissions, fix them in a new candidate, or stop.
