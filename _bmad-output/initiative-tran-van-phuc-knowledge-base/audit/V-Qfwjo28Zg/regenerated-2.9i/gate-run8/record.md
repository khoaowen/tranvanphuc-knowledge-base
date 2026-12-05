# 2.9 gate run 8 — candidate regenerated-2.9i/summary.md, new owner gate (stories 3.1, 3.2)

- Summary reviewed: SHA-256 `94e1357dbbbef00b7f3eae61c942f804d37effbc8ffe40bc47823c93f2685fe8` (unchanged since run 7).
- Transcript reviewed against: SHA-256 `dedb6e4d414945da6e0c7895fbcdf5344d5c366305b1bcc7a034eb6cc59776e4` (searched whole-transcript).
- review.md SHA-256 `f6584db75e69e854fb313cb42f76027251f0e9917418a3a9d8b5ee745a1c51c4` (about 12 MB JSON, mostly the gap/segment mapping).
- Annotations ledger: `annotations.json` committed a90a789, ledger SHA-256 `1959aaef70122ddb6b41ba9881e8e334f5e36fd90875fa6d7e9e09dcb3a5c79e`, 5 annotations. No omissions-decided.json (decisions_sha256 null).
- Run in `/tmp/gate2.9-run8/work` (outside `videos/`), `scripts/review_summaries.py --no-commit`, exit 0, "reviewed 1, failed 0". Owner yes recorded in e523b1c. Run once only. Checker: claude-sonnet-5-5.
- **Verdict (the gate's own): provisional fail** (provisional true, final false). 589 claims: 581 pass, 5 owner_asserted, 3 fail. 1 concern (material). 0 model omissions. `coverage_complete` false (model_coverage_complete true, segment_coverage_complete false).
- Not applied to `videos/`; V-Qfwjo28Zg not unblocked, not published.

## Failing claims (run-8 IDs)

| ID | Gate finding |
|---|---|
| c090 | "gốc tự do ban đầu không đủ chống trả": transcript says the kamikaze force is not enough to resist, so subject is wrong (also the one material concern) |
| c496 | Mechanism supported, but transcript writes "GSGS", claim writes "GSSG"; source notation inconsistent |
| c536 | "bệnh viện lớn tại Hà Nội" / chồng→bố chồng correction: chị Ngân nurse and diabetes supported, but the owner's correction is not in the transcript |

## Owner annotations (owner_asserted, 5 of 5 applied, 0 validation errors)

| Claim | Ledger | Basis | Status |
|---|---|---|---|
| c385 Nhật Bản | ann-001 | audio-confirmed | owner_asserted |
| c460 thì thở ra | ann-002 | audio-confirmed | owner_asserted |
| c474 Hải Dương / Hưng Yên | ann-003 | approved-paraphrase | owner_asserted |
| c497 GSSG | ann-004 | audio-confirmed | owner_asserted |
| c500 NADPH | ann-005 | audio-confirmed | owner_asserted |

owner_asserted is not a pass: it means the owner stands behind the wording. overrides 0, contradictions 0.

## owner_gate gaps

- computed 4573, **pending 4573**, decided 0, conflicts 0, blocking true. Caption gaps are uncovered by any claim and await an omissions decision (expected; no omissions-decided.json). Partly-covered captions: 423. Segments: 8158.

## New-wording items — gate verdict

| Item | Run-8 claim | Verdict |
|---|---|---|
| 01:01:54 sacrificial step creates free radicals | c090 | **fail** (passed in run 7) |
| 04:31:09 damaged glutathions lock together | c496 | **fail** (passed in run 7; GSGS vs GSSG) |
| c385, c460, c474, c497, c500 | owner annotations | owner_asserted |
| c536 chị Ngân (new to the fail list) | c536 | **fail** |

(Alpha carbon, c486 in run 7, not among fails in run 8.)

## Result

Raw verdict is provisional fail, not a pass. Omissions: none from the model; the real blocker is 4573 pending caption gaps plus 3 failing claims. `videos/` unchanged; V-Qfwjo28Zg stays blocked. Next owner decision needed: fix c090/c496/c536 in a new candidate, or accept them as annotations; decide the gaps via omissions-decided.json; or stop.
