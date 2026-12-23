# 2.9 gate run 10 — candidate regenerated-2.9k/summary.md, 11-entry ledger re-bound, 77 owner decisions

- Summary reviewed: SHA-256 `1b2ce6b1ba7e00979e5b51d275adf73089efcaf6efc13b938feb7076f9ca62e8` (kept as `summary.md` in this folder).
- Transcript reviewed against: SHA-256 `dedb6e4d414945da6e0c7895fbcdf5344d5c366305b1bcc7a034eb6cc59776e4` (searched whole-transcript).
- review.md SHA-256 `87d7d3542e1b1a3a9992ab10f5a203dd9399a2fc20635e5c809ec80598693e09` (11231199 bytes).
- Annotations ledger: `regenerated-2.9k/annotations.json`, ledger SHA-256 `97432fd95199c4e9e1f212340385bf2ba3b65649cb2e7c7620334b5183929d67`, 11 entries: the 2.9j entries re-bound to the 2.9k hash under the owner agreement of 2026-12-23 (D-191).
- Decisions file: `regenerated-2.9k/omissions-decided.json`, byte-identical to 2.9j's, SHA-256 `b730dacf8d34a3a9de01020da5f6f057b34bc739634506a0e95621f83a92c84e`, 77 `accepted-omitted` decisions (73 caption gaps, 4 model omissions).
- Offline check before the run: ledger 11 valid, 0 errors; preflight raised no error; 77 decisions valid.
- Run in `/tmp/gate2.9-run10/work` (outside `videos/`, at commit 1242b07), `scripts/review_summaries.py --videos-dir /tmp/gate2.9-run10/work --no-commit --limit 1 --record-dir /tmp/gate2.9-run10/record`, script defaults (codex `gpt-6.1-sol`; checker claude-sonnet-5-5). The work folder also held a copy of the video's `metadata.json` (needed for discovery). Exit 0, "reviewed 1, failed 0". Owner yes stated on 2026-12-23. Run once only, no `--final`, no `--new-pair`, no rerun. One in-run retry by the script itself: chunk 6/11 returned a non-verbatim quote for c212 and was asked again (see `run.log`).
- `scripts/owner_gate.py` has changed since run 9 (commit 21bb1fc), so gap and omission counts are not strictly comparable between the two runs.
- **Verdict (the gate's own): provisional fail** (provisional true, final false). 592 claims: 581 pass, 11 owner_asserted, 0 fail. 0 concerns. 4 model omissions, all undecided. `coverage_complete` false (model_coverage_complete false, segment_coverage_complete false). **54 caption gaps pending**, blocking.
- Not applied to `videos/`; V-Qfwjo28Zg not unblocked, not published.

## Failing claims and concerns

No claim has status `fail`. No concerns. overrides 0, contradictions 0.

## Owner annotations (owner_asserted, 11 of 11 applied)

| Run-10 claim | Ledger | Basis | Status |
|---|---|---|---|
| c387 Nhật Bản | ann-001 | audio-confirmed | owner_asserted |
| c462 thì thở ra | ann-002 | audio-confirmed | owner_asserted |
| c476 Hải Dương / Hưng Yên | ann-003 | approved-paraphrase | owner_asserted |
| c499 GSSG note | ann-004 | audio-confirmed | owner_asserted |
| c502 NADPH note | ann-005 | audio-confirmed | owner_asserted |
| c498 GSSG, locked glutathions | ann-006 | audio-confirmed | owner_asserted |
| c539 chị Ngân, bố chồng | ann-007 | approved-paraphrase | owner_asserted |
| c226 bố chồng | ann-008 | approved-paraphrase | owner_asserted |
| c237 bố chồng, nói lỡ | ann-009 | approved-paraphrase | owner_asserted |
| c317 500–600 and 6.000–7.000 UI | ann-010 | audio-confirmed | owner_asserted |
| c575 cystein | ann-011 | audio-confirmed | owner_asserted |

owner_asserted is not a pass: it means the owner stands behind the wording. The gate marks five of these as not supported by the transcript on its own (c387, c462, c476, c499, c502).

## Model coverage omissions (4, all undecided)

| Timestamp | Omission |
|---|---|
| 00:48:17–00:48:22 | Relative danger ranking: H₂O₂ comes second, superoxide is less dangerous. |
| 01:39:15–01:39:23 | The doctor relays bác Điểm's account that their child studies better, is alert and is no longer sleepy in class. |
| 02:20:10–02:20:24 | Trigeminal nerve pain (dây thần kinh số 5) affects contact and daily life: people avoid others, cover the face and find life dreary. |
| 04:52:51–04:52:58 | Glutathione also gathers outside the mitochondrial membrane to neutralise free radicals that leak through. |

None of these is one of run 9's four omissions. Those four (decisions owner-A01 to owner-A04, `accepted`) were not reported again. Each new omission lies inside a caption-gap decision (draft-010, draft-020, draft-028, draft-057), but a caption-gap decision never accepts a model omission, so each needs its own owner decision.

## owner_gate gaps

computed 4845, applied `accepted-omitted` decisions 73, **pending 54**, conflicts 0, unused decisions 3 (owner-B03, owner-B06, owner-B08), changed evidence 0, blocking true. Partly-covered captions: 423.

The claims' evidence quotes mapped to the transcript differently again, so these 54 gaps fall outside every decided range:

| Window | Pending gaps |
|---|---|
| 00:15:05–00:15:06 | 1 |
| 00:40:25–00:40:45 | 8 |
| 00:50:50–00:50:56 | 3 |
| 01:01:02–01:01:08 | 3 |
| 01:59:02–01:59:03 | 1 |
| 02:34:49–02:35:06 | 8 |
| 02:50:21–02:50:32 | 5 |
| 02:54:17–02:55:31 | 17 |
| 03:21:45–03:21:53 | 3 |
| 04:39:33–04:39:43 | 4 |
| 04:45:14–04:45:15 | 1 |

(Grouped where neighbouring gaps are under 2 minutes apart; the exact ranges are in `review.md`, `owner_gate.gaps.pending`.)

## New-wording items — gate verdict

The wording changes since run 9 are on lines 323 and 721.

| Item | Run-10 claim | Run-10 verdict |
|---|---|---|
| Line 323: her own assumption (iron-deficiency anaemia, haemolysis, jaundice) | c218 | pass |
| Line 323: the carotene question, and the jaundice staying after she cut carotene | c219 | pass |
| Line 721: glutathione and its enzymes do not work without the synergistic micronutrients | c525 | pass |

## Result

Raw verdict is provisional fail, not a pass. No failing claims and no concerns; the run is held by 4 undecided model omissions and 54 pending caption gaps (`coverage_complete` false). `videos/` unchanged at `8c910a25…0979`; V-Qfwjo28Zg stays blocked. Criteria 6 and 7 are not reached.
