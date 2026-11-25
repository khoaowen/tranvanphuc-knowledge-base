# 2.9 gate run 3 — candidate regenerated-2.9b/summary.md

- Summary reviewed: SHA-256 `0b7541408fd215b71ff7a6964ecf5ddd87daa05c6991f910460c36aa73e6f476` (committed in f3a8e6e before the run).
- Transcript reviewed against: SHA-256 `dedb6e4d414945da6e0c7895fbcdf5344d5c366305b1bcc7a034eb6cc59776e4`.
- review.md SHA-256 `482b7494b40c2c27cd42b6f3769e72d8aa84404d583186466243b9b959728500`.
- Run in `/tmp/gate2.9-run3/work` (outside `videos/`), `scripts/review_summaries.py --no-commit`, exit 0. Owner yes given to this run; run once.
- **Verdict (the gate's own): FAIL.** 583 claims, 579 pass, 4 fail, 0 concerns, 9 omissions, `coverage_complete` false.
- Not applied to `videos/`; V-Qfwjo28Zg not unblocked; `videos/`, `scripts/`, regenerated-2.8/ and regenerated-2.9/ untouched.

## Failing claims (run-3 IDs)

| ID | Gate finding |
|---|---|
| c384 | "như bản" / Nhật Bản — reviewer-confirmed name not in transcript (owner-kept annotation; failed runs 1 and 2) |
| c386 | "Bác sĩ hiếm khi bận tâm…" — gate found no direct evidence it is the doctor's own statement (new in run 3; not a 2.9 edit) |
| c491 | GSSG reviewer-confirmation note, no transcript evidence (owner-kept; failed runs 1 and 2) |
| c494 | NADPH reviewer-confirmation note; transcript shows NA/DPH, NADH (owner-kept; failed runs 1 and 2) |

Concerns: none. Omissions (9): catalase/Fe2+, Tokyo teacher, 50-year-old viewer, jaundice self-report, chị Nhung, vitamin D family, bác Điểm's child, elderly-buying warning, amino-acid/carbon alpha.

## New-wording items — gate verdict

| Item | Run-3 claim | Verdict |
|---|---|---|
| c314 ("5 600" / "6 7000" UI) | c314 | pass (failed run 2) |
| c490 (GSGS wording + see note) | c490 | pass (failed run 2); the separate note c491 still fails |
| c530 (chị Ngân, điều dưỡng, bệnh viện lớn tại Hà Nội) | c530 | pass (failed run 2) |
| c531 (sentence removed in 2.9) | c531 (melanocyte image) | pass |

All three new-wording edits pass. The remaining failures are owner-kept reviewer-confirmation annotations (c384, c491, c494) and c386 (new, from older text). Overall gate result stays fail, so criterion 6 (apply) and 7 (unblock) are not met.

## Owner amendment (2026-11-24)

Owner decision: the four failing claims c384, c386, c491, c494 count as pass for the 2.9 verdict. This amends criterion 2 and the "Must not" line of the ticket for this run only.

- The gate's own raw verdict above stays **FAIL**; it is not rewritten.
- Owner-amended reading: 583 claims, 583 count as pass, 0 failing claims, 0 concerns.
- Not covered by the amendment: 9 omissions and `coverage_complete` false. Criterion 2 also requires `coverage_complete` true with no omission left, so that is still open.
- Not applied to `videos/`; not unblocked. Criteria 6 and 7 each need a separate owner yes.

## Omission decision (2026-11-24)

Owner: omissions 2–7 (testimonials) accepted as intentional. Omissions 1, 8, 9 are to be added to the summary: done as new candidate `regenerated-2.9c/summary.md`, which voids run 3 for any apply. A fourth gate run on 2.9c needs a separate paid owner yes.
