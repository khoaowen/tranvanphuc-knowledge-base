# 2.9 gate run 12 — candidate regenerated-2.9l/summary.md, 11-entry ledger, 112 decisions

- Summary reviewed: SHA-256 `fbb4e1dd0a07fa2b46b778f4a6f1bc5d6f728f338e8509a597e70991c7b9fb13` (kept as `summary.md` in this folder; same as run 11).
- Transcript reviewed against: SHA-256 `dedb6e4d414945da6e0c7895fbcdf5344d5c366305b1bcc7a034eb6cc59776e4` (searched whole-transcript).
- review.md SHA-256 `128fc932d55071fe9315c91978f62d736df82892434735ff7c11f52ce84ccdce` (12243328 bytes).
- Annotations ledger: `regenerated-2.9l/annotations.json`, ledger SHA-256 `73db40c40f1a8a99b1fddc39b315676b121743b36a996b3b00110a4e1fe34a51`, 11 entries, unchanged since run 11.
- Decisions file: `regenerated-2.9l/omissions-decided.json`, SHA-256 `9aedc90c5e90bb7c6e3ac45b7483c4115b1d2b16e53266f53f567693edd01c6e`, 112 decisions: run 11's 90 unchanged, plus 22 from the owner's 2026-12-23 reply "Accept and yes": model-005 `accepted-omitted`, and 21 caption windows `reviewed` against the 2.9l hash.
- **reviewed-027 rests on a coordinator judgement, for the owner to confirm:** the summary gives the breathing steps but not the reasons for them, and the coordinator judged those reasons to be explanatory detail. Its entry says so (D-240, D-250).
- Offline check before the run: ledger 11 valid, 0 errors; preflight raised no error; 112 decisions valid; 0 not applied, 0 conflicts.
- Run in `/tmp/gate2.9-run12/work` (outside `videos/`, at commit 89d1757), `scripts/review_summaries.py --videos-dir /tmp/gate2.9-run12/work --no-commit --limit 1 --record-dir /tmp/gate2.9-run12/record`, script defaults (codex `gpt-6.1-sol`; checker claude-sonnet-5-5). The work folder also held a copy of the video's `metadata.json` (needed for discovery). Exit 0, "reviewed 1, failed 0". Owner yes stated on 2026-12-23. Run once only, no `--final`, no `--new-pair`, no rerun. No in-run retries (see `run.log`).
- **Verdict (the gate's own): provisional fail** (provisional true, final false). 594 claims: 583 pass, 10 owner_asserted, **1 fail**. 0 concerns. 2 model omissions, 1 of them undecided. `coverage_complete` false (model_coverage_complete false, segment_coverage_complete true). 0 caption gaps pending, not blocking.
- Not applied to `videos/`; V-Qfwjo28Zg not unblocked, not published.

## Failing claims and concerns

| Run-12 claim | Timestamp | Ledger | Finding |
|---|---|---|---|
| c499: two spent glutathiones lock together, forming GSSG | 04:31:42–04:31:52 | ann-006 (audio-confirmed) | The locking together is supported, but the captions call the complex "GSGS", not "GSSG". The gate adds: "no owner review of this contradiction is recorded in the ledger entry". |

The owner already confirmed GSSG by ear, and the rationale of ann-006 names the "GSGS" captions. The gate still fails the claim, because the entry has no `contradiction_review`. In runs 9, 10 and 11 the reviewer did not report this difference and the claim was owner_asserted; before ann-006 existed, the same finding failed it in run 8 and in some earlier runs. The gate lists it as an owner decision (fix, annotate or accept).

No concerns. overrides 0, contradictions 1 (c499).

## Owner annotations (owner_asserted, 10 of 11)

| Run-12 claim | Ledger | Basis | Status |
|---|---|---|---|
| c388 Nhật Bản | ann-001 | audio-confirmed | owner_asserted |
| c463 thì thở ra | ann-002 | audio-confirmed | owner_asserted |
| c477 Hải Dương / Hưng Yên | ann-003 | approved-paraphrase | owner_asserted |
| c500 GSSG note | ann-004 | audio-confirmed | owner_asserted |
| c503 NADPH note | ann-005 | audio-confirmed | owner_asserted |
| c499 GSSG, locked glutathions | ann-006 | audio-confirmed | **fail** (contradicted, see above) |
| c541 chị Ngân, bố chồng | ann-007 | approved-paraphrase | owner_asserted |
| c226 bố chồng | ann-008 | approved-paraphrase | owner_asserted |
| c237 bố chồng, nói lỡ | ann-009 | approved-paraphrase | owner_asserted |
| c318 500–600 and 6.000–7.000 UI | ann-010 | audio-confirmed | owner_asserted |
| c577 cystein | ann-011 | audio-confirmed | owner_asserted |

owner_asserted is not a pass: it means the owner stands behind the wording. The gate marks three of these as not supported by the transcript on its own (c388, c477, c500).

## Model coverage omissions (2, 1 undecided)

| Timestamp | Omission | State |
|---|---|---|
| 01:28:11–01:28:28 | Chị Nhung's own account (no micronutrients, distrust of supplements, over-restricted diet, too little breast milk) | accepted by model-005 |
| 02:50:57–02:51:05 | The doctor relays that, after taking vitamin D, a viewer and their family felt better and a child abroad studied better | **undecided** |

The second was not reported in run 11, but the first stored review (`regenerated/review.md`) and run 5 reported it. It lies inside the caption-gap decision draft-034 (02:50:36-02:54:16), but a caption-gap decision never accepts a model omission, so it needs its own owner decision.

## owner_gate gaps

computed 4361, gap decisions 105 (73 `accepted-omitted`, 32 `reviewed`), **pending 0**, conflicts 0, not applied 0, changed evidence 0, unused decisions 34 (30 `reviewed`, 4 `accepted-omitted`), blocking false. Partly-covered captions: 419.

reviewed-027 is among the unused decisions: no gap opened in its window in this run, so it did not affect the verdict.

## Wording added in 2.9l — gate verdict

| Item | Run-12 claim | Run-12 verdict |
|---|---|---|
| Line 357: how people with trigeminal nerve pain live (was model-003) | c249 | pass |
| Line 733: glutathione also gathers on the outer side of the membrane (was model-004) | c537 | pass |

## Result

Raw verdict is provisional fail, not a pass. The run is held by 1 failing claim (c499) and 1 undecided model omission (`coverage_complete` false); caption coverage is complete. `videos/` unchanged at `8c910a25…0979`; V-Qfwjo28Zg stays blocked. Criteria 6 and 7 are not reached.
