# 2.9 gate run 4 — candidate regenerated-2.9c/summary.md

- Summary reviewed: SHA-256 `825c0ab6c83b51d795ce048dd8a5cf2672c23d450f7fbae0c36cba8b6ebc8c54` (committed in b0b3eb0 before the run).
- Transcript reviewed against: SHA-256 `dedb6e4d414945da6e0c7895fbcdf5344d5c366305b1bcc7a034eb6cc59776e4`.
- review.md SHA-256 `c54217936f7687bdf97a5741f0ea58610bb5af99d3bbef02273304ad6787fd28`.
- Run in `/tmp/gate2.9-run4/work` (outside `videos/`), `scripts/review_summaries.py --no-commit`, exit 0. Owner yes given to this fourth run (ticket cap of three raised by the owner).
- **Verdict (the gate's own): FAIL.** 587 claims, 582 pass, 5 fail, 3 concerns (1 material, 2 minor), 6 omissions, `coverage_complete` false.
- Not applied to `videos/`; V-Qfwjo28Zg not unblocked.

## Failing claims (run-4 IDs)

| ID | Gate finding | Owner-amendment status |
|---|---|---|
| c015 | "vua chống gốc tự do" drops the hedge "có thể nói rằng" (old text; new in run 4) | not covered |
| c384 | "Nhật Bản", reviewer-confirmed name not in transcript | covered (2026-11-24 amendment) |
| c454 | elderly-warning sentence: "không phải chỉ người trẻ mới biết làm" rests on an ambiguous transcript break ("con cháu đâu phải là con cháu trẻ mới biết") — **my new 2.9c wording** | not covered |
| c495 | GSSG reviewer-confirmation note | covered |
| c498 | NADPH reviewer-confirmation note | covered |

Concerns: c015 hedge dropped (minor); c454 interpretation depends on unclear sentence break (material, plus a minor duplicate). Omissions (6): endoplasmic reticulum/peptides (00:10:44), too little protein (00:16:54), 50-year-old viewer (01:20:23, accepted earlier), childhood malnutrition (01:38:16), TCM liver (03:16:34), fibre in 42 kg patient (03:34:40).

## New-wording items — gate verdict

| Item | Run-4 claim | Verdict |
|---|---|---|
| Item 1 catalase "sắt hai cộng" | c104 | pass |
| Item 8 elderly warning (TikTok) | c453 | pass |
| Item 8 elderly warning (closing sentence) | c454 | **fail** |
| Item 9 alpha/beta/gamma carbon | c484 | pass |
| c314 ("5 600"/"6 7000") | c314 | pass |
| c490 GSGS wording (now c494) | c494 | pass; its note c495 fails (covered) |

## Reading

Of the five failures, three are owner-amended notes (c384, c495, c498). c015 and c454 are not covered by any owner decision; c454 is in text I added in 2.9c. Four omissions are new, and the omission set changes between runs. `coverage_complete` remains false.
