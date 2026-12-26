# 2.9 gate run 15 (final) — candidate regenerated-2.9l/summary.md, 11-entry ledger, 117 decisions

- Summary reviewed: SHA-256 `fbb4e1dd0a07fa2b46b778f4a6f1bc5d6f728f338e8509a597e70991c7b9fb13` (kept as `summary.md` in this folder; same as runs 11 to 14).
- Transcript reviewed against: SHA-256 `dedb6e4d414945da6e0c7895fbcdf5344d5c366305b1bcc7a034eb6cc59776e4` (searched whole-transcript).
- review.md SHA-256 `3508b83de3bf79e2f60188024f3e726eb4786897f60b9b3429084c1d9f54317e` (12089755 bytes).
- Annotations ledger: `regenerated-2.9l/annotations.json`, ledger SHA-256 `6a9fe35af6a8d4f168b960a8bc891de20f548783a6487b00bbc1ee4c3af3a619`, 11 entries, unchanged since run 13.
- Decisions file: `regenerated-2.9l/omissions-decided.json`, SHA-256 `57684e4c9e0d76bfe155dc06aff7a87f21db0df6c0e6dff4c40a31bc69333c76`, 117 decisions, unchanged since run 14.
- **This is a full `--final` run.** All 11 chunk reviews, the coverage audit and the contradiction checks were redone; no cache was reused. The gate compared it with run 14's `review.md` (SHA-256 `ff77edf294564092b96344e99c16189c3dd15d061911afb0b7e119aa9f2d2682`), copied into the work folder. Both are bound to the same four input hashes and the same review rules hash (`250ce382…1d0c`).
- Offline check before the run: ledger 11 valid, 0 errors; preflight raised no error; 117 decisions valid; 0 not applied, 0 conflicts; run 14 provisional, on the same inputs and rules, with nothing open.
- Run in `/tmp/gate2.9-run15/work` (fresh folder outside `videos/`, at commit f5c1bb3), `scripts/review_summaries.py --videos-dir /tmp/gate2.9-run15/work --no-commit --limit 1 --final --record-dir /tmp/gate2.9-run15/record`, script defaults (codex `gpt-6.1-sol`; checker claude-sonnet-5-5). Exit 0, "reviewed 1, failed 0" (this counts reviews completed; it is not the verdict). Owner yes stated on 2026-12-23 (D-280). Run once only, no rerun. No in-run retries (see `run.log`).
- **Verdict (the gate's own): `unresolved`** (provisional false, final true, `confirmed` false). This run's own verdict before the comparison was `fail`; run 14's was `provisional pass with 11 owner-asserted claims and 95 accepted omissions`. 594 claims: 583 pass, 10 owner_asserted, 1 fail (c499). 0 concerns. 4 model omissions, **2 undecided**. `coverage_complete` false (model_coverage_complete false, segment_coverage_complete true). 0 caption gaps pending, not blocking.
- Not a pass. Not applied to `videos/`; V-Qfwjo28Zg not unblocked, not published.

## Where the final run disagrees with run 14

| Field | Run 14 (provisional) | Run 15 (final) |
|---|---|---|
| verdict | `provisional pass with 11 owner-asserted claims and 95 accepted omissions` | `fail` |
| coverage_complete | true | false |
| c499 status | owner_asserted | fail |
| owner_asserted claims | 11 | 10 (without c499 / ann-006) |
| open model omissions | none | 01:15:55–01:16:08, 04:12:21–04:12:39 |

All other claim statuses agree. Informational only, never compared by the gate: 311 claims have different evidence quotes; 310 captions are covered only in run 14 and 317 only in run 15.

## Failing claims and concerns

- **c499** (ann-006, GSSG): "Hai glutathion hỏng sẽ tạm thời khóa vào nhau để các thành phần khác không đến làm hỏng thêm, tạo thành GSSG." The ordinary review supports the mechanism but reports that the captions read 'GSGS' where the claim says GSSG. The gate's note: "a contradiction here is new or different from the one the owner reviewed; it needs a new review".
  - The quote runs 04:31:01–04:31:52. The owner's contradiction review on ann-006 lists three spans: 04:31:42–04:31:52, 04:31:44–04:31:52 and 04:31:42–04:31:58. The new quote ends with the same 'GSGS' caption but starts 41 seconds earlier than the first of them, so it matches none. D-262 named this risk.
- No concerns. overrides 0, contradictions 1 (c499).

## Owner annotations (owner_asserted, 10 of 11)

| Run-15 claim | Ledger | Basis | Status |
|---|---|---|---|
| c388 Nhật Bản | ann-001 | audio-confirmed | owner_asserted |
| c463 thì thở ra | ann-002 | audio-confirmed | owner_asserted |
| c477 Hải Dương / Hưng Yên | ann-003 | approved-paraphrase | owner_asserted |
| c500 GSSG note | ann-004 | audio-confirmed | owner_asserted |
| c503 NADPH note | ann-005 | audio-confirmed | owner_asserted |
| c499 GSSG, locked glutathions | ann-006 | audio-confirmed | **fail** |
| c541 chị Ngân, bố chồng | ann-007 | approved-paraphrase | owner_asserted |
| c226 bố chồng | ann-008 | approved-paraphrase | owner_asserted |
| c237 bố chồng, nói lỡ | ann-009 | approved-paraphrase | owner_asserted |
| c318 500–600 and 6.000–7.000 UI | ann-010 | audio-confirmed | owner_asserted |
| c577 cystein | ann-011 | audio-confirmed | owner_asserted |

owner_asserted is not a pass: it means the owner stands behind the wording.

## Model coverage omissions (4, 2 undecided)

| Timestamp | Omission | State |
|---|---|---|
| 01:15:55–01:16:08 | Thu Trang says doctors in Japan prescribed only nasal spray and temporary painkillers, and that normal blood tests led them to say nothing was serious | **undecided** |
| 01:29:05–01:29:13 | Nhung says they took no medicine while breastfeeding, had magnetic brain treatment, and stayed tired | accepted by model-007 |
| 01:39:15–01:39:23 | The doctor relays feedback that a child studying abroad is alert and no longer sleepy in class | accepted by model-002 |
| 04:12:21–04:12:39 | The doctor says air trapping in COPD comes from bronchiectasis and emphysema, and that recovery needs micronutrients, breathing practice and relief of mental strain | **undecided** (owner-A04 covers 04:12:21–04:12:30 only) |

The two undecided omissions are new: run 14, which used run 13's coverage audit, did not report them.

## owner_gate gaps

computed 4521, gap decisions 105 (73 `accepted-omitted`, 32 `reviewed`), **pending 0**, conflicts 0, not applied 0, changed evidence 0, unused decisions 30 (26 `reviewed`, 4 `accepted-omitted`), blocking false. Partly-covered captions: 431.

reviewed-027, which rests on a coordinator judgement for the owner to confirm (D-240, D-250), is again among the unused decisions, so it did not affect the verdict.

## Wording added in 2.9l — gate verdict

| Item | Run-15 claim | Run-15 verdict |
|---|---|---|
| Line 357: how people with trigeminal nerve pain live (was model-003) | c249 | pass |
| Line 733: glutathione also gathers on the outer side of the membrane (was model-004) | c537 | pass |

## Result

The raw verdict is `unresolved`. It is **not a pass**, and run 14's provisional result is not confirmed.

- The owner's amendment of 2026-12-23 (plan file, D-281) counts only a final `pass with N owner-asserted claims and M accepted omissions`. This verdict does not have that form, so the amendment does not apply to it.
- An `unresolved` result is not cleared by another `--final` run on the same inputs. What is open: a decision on c499 (D-291), a decision on the two omissions (D-292), and whether to pay for further runs (D-290).

`videos/` unchanged at `8c910a25…0979`; V-Qfwjo28Zg stays blocked. Criteria 6 and 7 are not reached.
