# 2.9 gate run 13 — candidate regenerated-2.9l/summary.md, 11-entry ledger, 113 decisions

- Summary under review: SHA-256 `fbb4e1dd0a07fa2b46b778f4a6f1bc5d6f728f338e8509a597e70991c7b9fb13` (kept as `summary.md` in this folder; same as runs 11 and 12).
- Transcript: SHA-256 `dedb6e4d414945da6e0c7895fbcdf5344d5c366305b1bcc7a034eb6cc59776e4`.
- **No review.md:** the gate stopped before writing one, so this folder has none and the script made no record folder.
- Annotations ledger: `regenerated-2.9l/annotations.json`, file SHA-256 `6a9fe35af6a8d4f168b960a8bc891de20f548783a6487b00bbc1ee4c3af3a619`, 11 entries. Changed since run 12: ann-006 has a `contradiction_review` with three 'GSGS' spans. 04:31:42-04:31:52 was recorded before (D-261). 04:31:44-04:31:52 (quote from `regenerated-2.9/gate-run2`) and 04:31:42-04:31:58 (quote from `regenerated-2.9i/gate-run8`) were added for this run on the owner's yes (D-262, option B).
- Decisions file: `regenerated-2.9l/omissions-decided.json`, file SHA-256 `3926c1c782f67e1690c13078c10e6258e34c0b6ed5630300e3ab8aa3eef4c348`, 113 decisions: run 12's 112 plus model-006 (D-260).
- Offline check before the run: ledger 11 valid, 0 errors; preflight raised no error; 113 decisions valid; 0 not applied, 0 conflicts.
- Run in `/tmp/gate2.9-run13/work` (outside `videos/`, at commit 145777d), `scripts/review_summaries.py --videos-dir /tmp/gate2.9-run13/work --no-commit --limit 1 --record-dir /tmp/gate2.9-run13/record`, script defaults (codex `gpt-6.1-sol`; checker claude-sonnet-5-5). The work folder also held a copy of the video's `metadata.json` (needed for discovery). Owner yes stated on 2026-12-23. Run once only, no `--final`, no `--new-pair`, no rerun. One in-run retry by the script itself: chunk 9, a quote that was not verbatim (see `run.log`).
- **Verdict: none.** Exit 1, "reviewed 0, failed 1". This is an error, neither a pass nor a fail verdict.
- Not applied to `videos/`; V-Qfwjo28Zg not unblocked, not published.

## What stopped the run

All 11 chunk reviews and the coverage audit finished. The gate then runs one contradiction check per ledger entry, and stopped with:

> owner gate blocked: ann-003: contradiction check returned no complete JSON object (truncated or malformed reply)

The checker's reply is not kept, so what it contained is unknown. A malformed checker reply is not retried by the script. The results of the other contradiction checks are not kept either.

## Offline replay of the cached findings (not a gate result)

The chunk reviews and the audit are in the progress cache, `/tmp/gate2.9-run13/work/V-Qfwjo28Zg/.review-progress.json` (489319 bytes, SHA-256 `b19c1199ba06a4b4100e3b4e4cf2bb994b26d83ecbdf9b61e3116018037a77ef`; not committed). They were replayed in a copy of the work folder with no model call and a stub contradiction checker that reports nothing. The replay therefore says nothing about what the real checker would find.

- 594 claims: 583 pass, 11 owner_asserted, 0 fail. 0 concerns. 0 caption gaps pending.
- c499 (ann-006): the chunk reviews did not report the 'GSGS' difference as a contradiction, so the new spans were not put to use.
- 5 model omissions, **4 undecided**. The replay reads provisional fail because of them, so the real gate could not have given a pass with these findings.

| Timestamp | Omission | State |
|---|---|---|
| 01:20:27–01:20:32 | A 50-year-old viewer says their atopic dermatitis and morning eye discharge cleared after five months of micronutrients | accepted by owner-A01 |
| 01:29:05–01:29:13 | Viewer Nhung says they took no medicine while breastfeeding, had magnetic brain treatment, and stayed tired | **undecided** |
| 01:37:49–01:38:12 | The doctor says they were severely malnourished in childhood, short of nutrition, vitamins and minerals | **undecided** (owner-A02 starts at 01:38:03 and covers only part of it) |
| 03:11:49–03:11:54 | The commentary describes muscle as an energy store, a metabolic factory and a protective layer for the skeleton | **undecided** |
| 03:34:40–03:34:56 | The commentary says bác Nghiên also lacks fibre | **undecided** |

## Result

No verdict, so not a pass. `videos/` unchanged at `8c910a25…0979`; V-Qfwjo28Zg stays blocked. Another run needs a separate owner yes (D-270), and the four omissions need owner decisions first (D-271). Criteria 6 and 7 are not reached.
