# 2.9 gate run 2 — candidate regenerated-2.9/summary.md

- Summary reviewed: SHA-256 `0a027bba0bba2e28332850e24369907ae9459ce118e28c5dbf51bebc0109d8e8` (committed in 80c0df3 before the run).
- Transcript reviewed against: SHA-256 `dedb6e4d414945da6e0c7895fbcdf5344d5c366305b1bcc7a034eb6cc59776e4`.
- Run in `/tmp/gate2.9-run2/work` (outside `videos/`), `scripts/review_summaries.py --no-commit`, codex gpt-6.1-sol, exit 0. Owner yes given to this run.
- **Verdict (the gate's own): FAIL.** 583 claims, 577 pass, 6 fail, 2 concerns, 3 omissions, `coverage_complete` false.
- This was the last allowed run. V-Qfwjo28Zg stays blocked; 2.9 makes no further fix. `videos/` unchanged; applied 2.7 file (`8c910a25…0979`) stays fail; no `review.md` placed in `videos/`; `publishable` false.

## Failing claims (run-2 IDs)

| ID | Gate finding |
|---|---|
| c314 | "500–600 UI … 6.000–7.000" transcript strings "5 600", "6 7000" lack reviewer confirmation (text 2.7 already had; not a 2.9 edit) |
| c384 | "như bản" / Japan — owner-kept annotation (run 1 also) |
| c490 | transcript says "GSGS", summary says GSSG (new in run 2; same text as 2.7) |
| c491 | GSSG reviewer-confirmation note — owner-kept (run 1 also) |
| c494 | NADPH reviewer-confirmation note — owner-kept (run 1 also) |
| c530 | chị Ngân claim: bệnh viện/ "điều dưỡng" and outcome detail not established (text on line 732) |

Resolved since run 1: c114, c234, c457, c471, c531, c579 (all pass).
Concerns: 1973/1953 birth-year contradiction in the source; GSGS vs GSSG. Omissions: catalase and Fe2+, Ngọc Thơ carotene, carbon alpha/beta naming.

## New-wording table — gate verdict per item

| Item | Run-2 claims | Verdict |
|---|---|---|
| c152 (bóng đè) | c152, c153 | pass |
| c568 (cystein / "Fittain") | c566 | pass |
| c554 (sublingual) | c555, c556 | pass |
| Disease sentence | c017, c105 | pass |
| Symptoms sentence | c362 | pass |
| c419 | c421 | pass |
| 2.9 edit c114 | c114 | pass |
| 2.9 edit c579 | c578 | pass |
| 2.9 edit c234 | c234 | pass |
| 2.9 edit c471 | c471 | pass |
| 2.9 edit c531 (sentence removed) | — | n/a; c530 (adjacent sentence) fails |

No 2.9 edit failed. The failures are owner-kept notes (c384, c491, c494) and text 2.7 already had (c314, c490, c530).
