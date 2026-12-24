# 2.9 gate run 11 — candidate regenerated-2.9l/summary.md, 11-entry ledger re-bound, 90 decisions

- Summary reviewed: SHA-256 `fbb4e1dd0a07fa2b46b778f4a6f1bc5d6f728f338e8509a597e70991c7b9fb13` (kept as `summary.md` in this folder).
- Transcript reviewed against: SHA-256 `dedb6e4d414945da6e0c7895fbcdf5344d5c366305b1bcc7a034eb6cc59776e4` (searched whole-transcript).
- review.md SHA-256 `9e2d8465db970762928b913b11fd614661907762cbd58770857d22c370f82810` (11871659 bytes).
- Annotations ledger: `regenerated-2.9l/annotations.json`, ledger SHA-256 `73db40c40f1a8a99b1fddc39b315676b121743b36a996b3b00110a4e1fe34a51`, 11 entries: the 2.9k entries re-bound to the 2.9l hash (D-230).
- Decisions file: `regenerated-2.9l/omissions-decided.json`, SHA-256 `f37cf3c9ef8ebacd63959a79fa1b48bc6f09dd0f747b318ffe5d38b7443e78cb`, 90 decisions: 2.9k's 77 unchanged, plus 13 from the owner's 2026-12-23 reply "accept as recommended" on `regenerated-2.9k/owner-brief-gate-run10.md`: model-001 and model-002 `accepted-omitted`, and 11 caption windows `reviewed` against the 2.9l hash.
- **model-002 is a coordinator default, not a recommendation the owner accepted:** the brief gave none for it ("Owner's call"). Its entry says so (D-231).
- Offline check before the run: ledger 11 valid, 0 errors; preflight raised no error; 90 decisions valid; 0 not applied, 0 conflicts.
- Run in `/tmp/gate2.9-run11/work` (outside `videos/`, at commit b4d3dcf), `scripts/review_summaries.py --videos-dir /tmp/gate2.9-run11/work --no-commit --limit 1 --record-dir /tmp/gate2.9-run11/record`, script defaults (codex `gpt-6.1-sol`; checker claude-sonnet-5-5). The work folder also held a copy of the video's `metadata.json` (needed for discovery). Exit 0, "reviewed 1, failed 0". Owner yes stated on 2026-12-23. Run once only, no `--final`, no `--new-pair`, no rerun. No in-run retries (see `run.log`).
- **Verdict (the gate's own): provisional fail** (provisional true, final false). 594 claims: 583 pass, 11 owner_asserted, 0 fail. 0 concerns. 1 model omission, undecided. `coverage_complete` false (model_coverage_complete false, segment_coverage_complete false). **37 caption gaps pending**, blocking.
- Not applied to `videos/`; V-Qfwjo28Zg not unblocked, not published.

## Failing claims and concerns

No claim has status `fail`. No concerns. overrides 0, contradictions 0.

## Owner annotations (owner_asserted, 11 of 11 applied)

| Run-11 claim | Ledger | Basis | Status |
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

owner_asserted is not a pass: it means the owner stands behind the wording. The gate marks six of these as not supported by the transcript on its own (c237, c388, c463, c477, c500, c503).

## Model coverage omissions (1, undecided)

| Timestamp | Omission |
|---|---|
| 01:28:11–01:28:28 | Chị Nhung's own account: took no micronutrients, had lost trust in supplements, over-restricted their diet, and had too little breast milk. |

This is new: none of the four omissions of run 10 was reported again. It lies inside the caption-gap decision draft-018, but a caption-gap decision never accepts a model omission, so it needs its own owner decision.

## owner_gate gaps

computed 4539, applied gap decisions 84 (73 `accepted-omitted`, 11 `reviewed`), **pending 37**, conflicts 0, not applied 0, changed evidence 0, unused decisions 12, blocking true. Partly-covered captions: 431.

No pending gap is in the 11 windows decided as `reviewed`. All 37 are in four other windows of `regenerated-2.9k/omissions-draft-run10.json` that have no owner decision:

| Window | Pending gaps | Undecided draft (range) |
|---|---|---|
| 01:11:21–01:11:53 | 13 | reviewed-007 (01:11:21-01:11:58) |
| 01:31:53–01:32:06 | 5 | reviewed-010 (01:31:53-01:32:37) |
| 04:08:37–04:08:42 | 3 | reviewed-029 (04:08:31-04:08:42) |
| 04:33:50–04:34:46 | 16 | reviewed-030 (04:33:50-04:34:46) |

(Grouped where neighbouring gaps are under 2 minutes apart; the exact ranges are in `review.md`, `owner_gate.gaps.pending`.)

## New-wording items — gate verdict

The wording changes since run 10 are on lines 357 and 733.

| Item | Run-11 claim | Run-11 verdict |
|---|---|---|
| Line 357: how people with trigeminal nerve pain live (was model-003) | c249 | pass |
| Line 733: glutathione also gathers on the outer side of the membrane (was model-004) | c537 | pass |

## Result

Raw verdict is provisional fail, not a pass. No failing claims and no concerns; the run is held by 1 undecided model omission and 37 pending caption gaps (`coverage_complete` false). `videos/` unchanged at `8c910a25…0979`; V-Qfwjo28Zg stays blocked. Criteria 6 and 7 are not reached.
