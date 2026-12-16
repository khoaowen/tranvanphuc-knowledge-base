# 2.9 gate run 9 — candidate regenerated-2.9j/summary.md, 11-entry ledger, 63 gap decisions

- Summary reviewed: SHA-256 `12ae791923a36d2c49ce91ec342817b693cee1972c244f3dd7cd9d30b6e148d7`.
- Transcript reviewed against: SHA-256 `dedb6e4d414945da6e0c7895fbcdf5344d5c366305b1bcc7a034eb6cc59776e4` (searched whole-transcript).
- review.md SHA-256 `e767cd96f8ff4853f38c1188fcbe9eddcb075fa0fb5547d7844dfb1065cc5634` (14390007 bytes).
- Annotations ledger: `regenerated-2.9j/annotations.json`, ledger SHA-256 `145864ca8a5655d3725414790eaef27b5213de1a7b78ad096cfe7cde805fd45f`, 11 entries.
- Decisions file: `regenerated-2.9j/omissions-decided.json` (commit 484934e), SHA-256 `e403d325c0f17706b9703521f1678c614937e3c8eb45c2fc7206bd165e2cfa7d`, 63 `accepted-omitted` decisions.
- Run in `/tmp/gate2.9-run9/work` (outside `videos/`, at commit 21bb1fc), `scripts/review_summaries.py --videos-dir /tmp/gate2.9-run9/work --no-commit --limit 1 --record-dir /tmp/gate2.9-run9/record`, script defaults as in run 8 (codex `gpt-6.1-sol`; checker claude-sonnet-5-5). The work folder also held a copy of the video's `metadata.json` (needed for discovery). Exit 0, "reviewed 1, failed 0". Owner yes recorded in 21bb1fc. Run once only, no `--final`, no `--new-pair`, no rerun. One in-run retry by the script itself: chunk 9/11 returned a non-verbatim quote for c055 and was asked again (see `run.log`).
- **Verdict (the gate's own): provisional fail** (provisional true, final false). 590 claims: 579 pass, 11 owner_asserted, 0 fail. 0 concerns. 4 model omissions. `coverage_complete` false (model_coverage_complete false, segment_coverage_complete false). **61 caption gaps pending**, blocking.
- Not applied to `videos/`; V-Qfwjo28Zg not unblocked, not published.

## Failing claims and concerns

No claim has status `fail`. No concerns. overrides 0, contradictions 0.

## Owner annotations (owner_asserted, 11 of 11 applied)

| Run-9 claim | Ledger | Basis | Status |
|---|---|---|---|
| c386 Nhật Bản | ann-001 | audio-confirmed | owner_asserted |
| c461 thì thở ra | ann-002 | audio-confirmed | owner_asserted |
| c475 Hải Dương / Hưng Yên | ann-003 | approved-paraphrase | owner_asserted |
| c498 GSSG note | ann-004 | audio-confirmed | owner_asserted |
| c501 NADPH note | ann-005 | audio-confirmed | owner_asserted |
| c497 GSSG, locked glutathions | ann-006 | audio-confirmed | owner_asserted |
| c537 chị Ngân, bố chồng | ann-007 | approved-paraphrase | owner_asserted |
| c225 bố chồng | ann-008 | approved-paraphrase | owner_asserted |
| c236 bố chồng, nói lỡ | ann-009 | approved-paraphrase | owner_asserted |
| c316 500–600 and 6.000–7.000 UI | ann-010 | audio-confirmed | owner_asserted |
| c573 cystein | ann-011 | audio-confirmed | owner_asserted |

owner_asserted is not a pass: it means the owner stands behind the wording. The gate marks several of these as not supported by the transcript on its own (for example c236, c386, c475, c498, c501).

## Model coverage omissions (4)

| Timestamp | Omission |
|---|---|
| 01:20:23–01:20:32 | A 50-year-old viewer reports that allergic dermatitis and eye discharge (ghèn mắt) cleared after micronutrient supplementation. |
| 01:38:03–01:38:35 | The doctor's own account of childhood nutrient deficiency, malnutrition and illness, and of struggling to recover their intellect. |
| 02:08:05–02:08:13 | The viewer cut carotene from their diet entirely and the jaundice still did not resolve. |
| 04:12:21–04:12:29 | The doctor links air trapping in COPD to bronchiectasis and alveolar distension (giãn phế quản, giãn phế nang). |

Run 8's audit found 0 omissions; this audit found 4. The owner's blanket rule was based on the run 8 result. An accepted gap is not a pass.

## owner_gate gaps

computed 4557, accepted-omitted 4496, **pending 61**, conflicts 0, unused decisions 0, changed evidence 0, blocking true. Partly-covered captions: 422.

The 63 decisions were drawn from run 8's uncovered captions. In run 9 the claims' evidence quotes mapped to the transcript differently, so these 61 gaps fall outside every decided range:

| Window | Pending gaps |
|---|---|
| 00:15:07–00:15:08 | 1 |
| 00:38:04–00:40:17 | 41 |
| 01:06:39–01:06:40 | 1 |
| 01:21:42–01:21:43 | 1 |
| 01:37:20–01:37:21 | 1 |
| 01:47:16–01:47:21 | 3 |
| 02:55:39–02:55:40 | 1 |
| 03:10:49–03:10:54 | 3 |
| 04:08:26–04:08:31 | 3 |
| 04:44:59–04:45:12 | 6 |

(Grouped where neighbouring gaps are under 2 minutes apart; the exact ranges are in `review.md`, `owner_gate.gaps.pending`.)

## New-wording items — gate verdict

The only wording change since run 8 is line 135 (run-8 c090), which the claim extractor splits into two claims.

| Item | Run-8 verdict | Run-9 claim | Run-9 verdict |
|---|---|---|---|
| 01:01:59 verbatim quote, first sentence ("cái quá trình cảm tử này nó sẽ tạo thành một loạt gốc tự do") | fail (c090, earlier wording) | c090 | pass |
| 01:02:02 verbatim quote, second sentence ("Tiếp nữa là … đội đặc nhiệm") | fail (c090, earlier wording) | c091 | pass |

## Result

Raw verdict is provisional fail, not a pass. No failing claims and no concerns; the run is held by 4 model omissions and 61 pending caption gaps (`coverage_complete` false). `videos/` unchanged at `8c910a25…0979`; V-Qfwjo28Zg stays blocked. Criteria 6 and 7 are not reached.
