# 2.9 gate run 1 — candidate regenerated-2.8/summary.md

- Date: run 1 of at most 2 (owner yes to this run recorded in the session).
- Summary reviewed: SHA-256 `e5db3498c1fa5329d98c4845cc07eff2aeb88df3fba9daf602450980487f4944` (the committed 2.8 candidate).
- Transcript reviewed against: SHA-256 `dedb6e4d414945da6e0c7895fbcdf5344d5c366305b1bcc7a034eb6cc59776e4` (same as run 6).
- Run in `/tmp/gate2.9-run1/work` (outside `videos/`), `scripts/review_summaries.py --no-commit`, provider codex gpt-6.1-sol. Exit 0.
- **Verdict (the gate's own): FAIL.** 584 claims, 575 pass, 9 fail, 2 concerns (1 material, 1 minor), 2 omissions, `coverage_complete` false.
- `videos/` unchanged; the applied 2.7 file (`8c910a25…0979`) stays fail.

## Failing claims (run-1 IDs)

| ID | Section | Gate finding |
|---|---|---|
| c114 | 01:12:21 | "xương cổ đùi" split into "xương cổ" and "xương đùi" (also the material concern) |
| c234 | 02:13:40 | detail beyond the cited slice |
| c384 | 03:25:17 | "như bản" — country name not verifiable |
| c457 | 04:09:52 | reviewer-confirmed "thì thở ra" not in the slice |
| c471 | 04:14:18 | earlier-record detail (Hưng Yên) not in this slice |
| c491 | 04:29:03 | note "GSSG là xác nhận của người duyệt" — no transcript evidence |
| c494 | 04:29:03 | note "NADPH là xác nhận của người duyệt" — no reviewer confirmation in slice |
| c531 | 04:53:37 | "Bác sĩ không nêu rõ liều…" — no transcript evidence |
| c579 | 05:19:25 | "bán rất đắt" generalised (also the minor concern) |

Omissions raised: viewer Nhung (breastfeeding, magnetic brain treatment); COPD air-trapping mention.

## New-wording table (ticket Notes) — gate verdict per item

Matched by text to the run-1 claims; claim IDs differ from 2.7 IDs.

| Item | Run-1 claims | Verdict |
|---|---|---|
| c152 line 218 (bóng đè) | c152 | pass |
| c568 line 774 (cystein / "Fittain") | c567 | pass |
| c554 line 761 (sublingual) | c556, c557 | pass |
| Disease sentence, line 38 | c017, c105 | pass |
| Symptoms sentence, line 484 | c362 | pass |
| c419 line 571 | c421 | pass |
| "Theo transcript" removals (lines 510, 523, 531, 545, 561, 589, 597, 607) | c378, c385, c388, c396, c404, c416 and neighbours | pass (no failing claim on those lines) |
| c434 change (line 597) | no failing claim now | pass |

A failure here is not on new wording. The 9 failures are on text 2.7 already had or notes about reviewer-confirmed terms (c491, c494).
