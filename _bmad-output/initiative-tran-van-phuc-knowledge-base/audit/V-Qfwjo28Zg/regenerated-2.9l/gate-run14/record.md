# 2.9 gate run 14 — candidate regenerated-2.9l/summary.md, 11-entry ledger, 117 decisions

- Summary reviewed: SHA-256 `fbb4e1dd0a07fa2b46b778f4a6f1bc5d6f728f338e8509a597e70991c7b9fb13` (kept as `summary.md` in this folder; same as runs 11, 12 and 13).
- Transcript reviewed against: SHA-256 `dedb6e4d414945da6e0c7895fbcdf5344d5c366305b1bcc7a034eb6cc59776e4` (searched whole-transcript).
- review.md SHA-256 `ff77edf294564092b96344e99c16189c3dd15d061911afb0b7e119aa9f2d2682` (11865139 bytes).
- Annotations ledger: `regenerated-2.9l/annotations.json`, ledger SHA-256 `6a9fe35af6a8d4f168b960a8bc891de20f548783a6487b00bbc1ee4c3af3a619`, 11 entries, unchanged since run 13.
- Decisions file: `regenerated-2.9l/omissions-decided.json`, SHA-256 `57684e4c9e0d76bfe155dc06aff7a87f21db0df6c0e6dff4c40a31bc69333c76`, 117 decisions: run 13's 113 unchanged, plus model-007 to model-010, the four run 13 model omissions the owner accepted as `accepted-omitted` on 2026-12-23 (D-271).
- **This run resumed run 13; it is not an independent review.** The 11 chunk reviews and the coverage audit are run 13's, all restored from its progress cache (see `run.log`). Only the contradiction checks and the gate's own computation are new. The cache is bound to the summary text, which did not change; the decisions file is not part of its key.
- Offline check before the run: ledger 11 valid, 0 errors; preflight raised no error; 117 decisions valid; 0 not applied, 0 conflicts; 11 of 11 chunks and the audit found in the cache.
- Run in `/tmp/gate2.9-run13/work` (outside `videos/`, at commit 272ff45), `scripts/review_summaries.py --videos-dir /tmp/gate2.9-run13/work --no-commit --limit 1 --record-dir /tmp/gate2.9-run14/record`, script defaults (codex `gpt-6.1-sol`; checker claude-sonnet-5-5). Exit 0, "reviewed 1, failed 0". Owner yes stated on 2026-12-23. Run once only, no `--final`, no `--new-pair`, no rerun. No in-run retries (see `run.log`).
- **Verdict (the gate's own): `provisional pass with 11 owner-asserted claims and 95 accepted omissions`** (provisional true, final false). 594 claims: 583 pass, 11 owner_asserted, 0 fail. 0 concerns. 5 model omissions, 0 undecided. `coverage_complete` true (model_coverage_complete false, segment_coverage_complete true). 0 caption gaps pending, not blocking. `owner_decisions_needed` is empty.
- Not applied to `videos/`; V-Qfwjo28Zg not unblocked, not published.

## Failing claims and concerns

None. overrides 0, contradictions 0. The ann-003 check (c477), whose malformed reply stopped run 13, completed this time. c499 (ann-006, GSSG) is owner_asserted; no contradiction was reported, so the reviewed 'GSGS' spans were not put to use.

## Owner annotations (owner_asserted, 11 of 11)

| Run-14 claim | Ledger | Basis | Status |
|---|---|---|---|
| c388 Nhật Bản | ann-001 | audio-confirmed | owner_asserted |
| c463 thì thở ra | ann-002 | audio-confirmed | owner_asserted |
| c477 Hải Dương / Hưng Yên | ann-003 | approved-paraphrase | owner_asserted |
| c500 GSSG note | ann-004 | audio-confirmed | owner_asserted |
| c503 NADPH note | ann-005 | audio-confirmed | owner_asserted |
| c499 GSSG, locked glutathions | ann-006 | audio-confirmed | owner_asserted |
| c541 chị Ngân, bố chồng | ann-007 | approved-paraphrase | owner_asserted |
| c226 bố chồng | ann-008 | approved-paraphrase | owner_asserted |
| c237 bố chồng, nói lỡ | ann-009 | approved-paraphrase | owner_asserted |
| c318 500–600 and 6.000–7.000 UI | ann-010 | audio-confirmed | owner_asserted |
| c577 cystein | ann-011 | audio-confirmed | owner_asserted |

owner_asserted is not a pass: it means the owner stands behind the wording.

## Model coverage omissions (5, 0 undecided)

| Timestamp | Omission | State |
|---|---|---|
| 01:20:27–01:20:32 | A 50-year-old viewer says their atopic dermatitis and morning eye discharge cleared after five months of micronutrients | accepted by owner-A01 |
| 01:29:05–01:29:13 | Viewer Nhung says they took no medicine while breastfeeding, had magnetic brain treatment, and stayed tired | accepted by model-007 |
| 01:37:49–01:38:12 | The doctor says they were severely malnourished in childhood, short of nutrition, vitamins and minerals | accepted by model-008 |
| 03:11:49–03:11:54 | The commentary describes muscle as an energy store, a metabolic factory and a protective layer for the skeleton | accepted by model-009 |
| 03:34:40–03:34:56 | The commentary says bác Nghiên also lacks fibre | accepted by model-010 |

The audit itself still says coverage is incomplete (model_coverage_complete false). `coverage_complete` is true because the owner accepted every omission it reported.

## owner_gate gaps

computed 4535, gap decisions 105 (73 `accepted-omitted`, 32 `reviewed`), **pending 0**, conflicts 0, not applied 0, changed evidence 0, unused decisions 30 (27 `reviewed`, 3 `accepted-omitted`), blocking false. Partly-covered captions: 403.

reviewed-027, which rests on a coordinator judgement for the owner to confirm (D-240, D-250), is again among the unused decisions, so it did not affect the verdict.

## Wording added in 2.9l — gate verdict

| Item | Run-14 claim | Run-14 verdict |
|---|---|---|
| Line 357: how people with trigeminal nerve pain live (was model-003) | c249 | pass |
| Line 733: glutathione also gathers on the outer side of the membrane (was model-004) | c537 | pass |

## Result

The raw verdict is a **qualified, provisional pass**: `provisional pass with 11 owner-asserted claims and 95 accepted omissions`. It is not a final result, and it does not count as a pass under criterion 2:

- A provisional result stands only when a `--final` run on the same four inputs agrees with it. That run reuses no cache, so it is a full paid run, and it can disagree. It needs a separate owner yes (D-280).
- The ticket says no qualified result counts under criterion 2 without its own dated owner amendment. None is recorded for 2.9l (D-281).

`videos/` unchanged at `8c910a25…0979`; V-Qfwjo28Zg stays blocked. Criteria 6 and 7 are not reached.
