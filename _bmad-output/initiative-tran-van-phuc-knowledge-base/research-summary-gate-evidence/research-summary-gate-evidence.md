---
title: 'Codebase research: Summary gate evidence'
type: codebase
repository: '/home/openclaw/orca/workspaces/tranvanphuc-knowledge/lane-b-audit'
commit: 'e9e1d714f73a0c976de7a3f324cef4c351272f65'
branch: 'khoaowen/lane-b-audit'
status: complete
validation: 'pinned-source inspection; no gate or tests executed'
created: '2026-11-27'
updated: '2026-11-27'
---

# Codebase research: Summary gate evidence

## Questions and scope

This recon follows the four questions in [brief.md](brief.md) at `e9e1d71`. Analysis and source cross-check were done inline, not by independent agents. The owner-supplied run-7 and release state is context, not a result of this research. Paths below are repo-relative. `A` denotes `_bmad-output/initiative-tran-van-phuc-knowledge-base/audit/V-Qfwjo28Zg/`; `E` denotes `_bmad-output/initiative-tran-van-phuc-knowledge-base/tickets/epic-summary-source-audit/`.

## 1. Claims, evidence, and verdicts

- `extract_claims` already provides deterministic sentence text and section start/end, but strips Markdown list markers and bold first. Its `cNNN` keys are ordinal and can shift on insertions; they are not durable ledger identities or exact Markdown byte spans. `resolve_quote` matches normalized transcript words (including across consecutive captions), and can use a supplied timestamp to select the matching occurrence. These are reusable extraction and range-resolution primitives, not annotation approval or an exact-anchor validator. (`scripts/fidelity.py:15 (squash) @ e9e1d71`; `scripts/fidelity.py:30 (resolve_quote) @ e9e1d71`; `scripts/fidelity.py:68 (evidence_timestamp_matches) @ e9e1d71`; `scripts/fidelity.py:91 (extract_claims) @ e9e1d71`; lines 118–135.)
- The reviewer already reports `contradicts` separately from lack of support. Its normal aggregation fails on a hard defect or absence of clean full support, including no evidence at all; there is no annotation lane. The contradiction signal and checked evidence are reusable, but the ordinary support rule cannot serve as the annotation rule. The bigram-based chunk selection is evidence retrieval, not proof of coverage or an exhaustive search for contradictions. (`scripts/review_summaries.py:70 (prompt_for_review) @ e9e1d71`; `scripts/review_summaries.py:144 (parse_model_review) @ e9e1d71`; `scripts/review_summaries.py:255 (aggregate_claim) @ e9e1d71`; `scripts/fidelity.py:152 (candidate_chunks) @ e9e1d71`.)

## 2. Coverage and incremental work

- The reviewer already has a timestamped caption parser and an overlapping, size-based prompt chunker. It does not inventory fixed, hash-identified coverage segments. Chunk prompts nominate substantive omissions, and the whole-summary coverage pass can only filter those nominations. If no nominations arrive, coverage is set to complete without a whole-transcript gap calculation. Caption times, section windows and verified quote ranges are inputs available for mechanical mapping; overlap chunks and a model's candidate list are not a stable coverage unit. (`scripts/summarize.py:152 (parse_transcript) @ e9e1d71`; `scripts/review_summaries.py:36 (chunk_overlapping) @ e9e1d71`; `scripts/review_summaries.py:114 (prompt_for_coverage_audit) @ e9e1d71`; see also lines 105–108 and 374–388.)
- The progress file is **same-input crash/retry resume**, not delta review: summary SHA and protocol version gate reuse, and each chunk key includes index/total, assigned claim IDs and rendered transcript. An edited summary invalidates all progress; successful completion deletes the file. The SHA helper, protocol invalidation, chunk fingerprints and atomic writes are reusable patterns. The final review record binds summary SHA only and the in-flight guard checks summary bytes only. (`scripts/review_summaries.py:32 (summary_hash) @ e9e1d71`; `scripts/review_summaries.py:317 (review_video) @ e9e1d71`; lines 340–362 and 395–409.)

## 3. Audit evidence versus decisions

| Artifact | What exists and can be reused | What it does not establish |
|---|---|---|
| `A/effective-overrides.json` | One historical classification override, c158: original and effective classes, explicit reason, supersession link, and timestamped quotes. Useful as a provenance pattern. (lines 1–16, 29–35.) | Not authority to approve any run-7 annotation; not an exact-text dual-hash ledger. |
| `A/human-decisions.md` | Reviewer confirmations explicitly described as absent from the transcript, plus later keep/fix and omission decisions. Useful as cited provenance to reconcile with exact current text and explicit owner authority. (lines 3–14, 43–52, 82–96, 99–129.) | Mixed historical baselines and reviewer/owner provenance; not safe to convert by claim number or assume every reviewer confirmation is owner-approved. |
| `A/omission-anchors.json` and `A/omissions.md` | The JSON gives `oNN` IDs and timestamped evidence quotes; the Markdown explains historical consolidation and binds the historical summary. The audit also has a read-only quote checker. Evidence can seed candidate transcript ranges. (JSON lines 1–27; Markdown lines 3–13; [audit/verify_quotes.py](../audit/verify_quotes.py), lines 2–5.) | Anchors are not ledger dispositions. They do not decide whether a gap is covered, accepted as omitted or still to add on a new summary. |

A pinned `git grep` found no reference to these three audit artifacts or `omissions-decided` in `scripts/`, `tests/` or `.github/`. The reviewer reads summary, transcript, metadata, any completed review, and its progress file—not those audit records. (`scripts/review_summaries.py:317 (review_video) @ e9e1d71`; lines 319–352 and 395–409.)

## 4. Validator, compatibility, tests and placement evidence

- `validate_summaries.py` checks the summary's structural contract, stale marker and current publish eligibility. Its transcript before/after SHA check is a mutation guard, not a persisted review or approval binding. `queue_state.completed_review` accepts only `pass`/`flag`/`fail` verdicts and claim statuses. `current_review` additionally requires literal `pass`, complete coverage, no omissions/concerns, and passing claims with verified evidence. Merely emitting a new label or claim status in the reviewer would be rejected, not authorize publication. (`scripts/validate_summaries.py:39 (sha256) @ e9e1d71`; `scripts/validate_summaries.py:93 (check_summary) @ e9e1d71`; `scripts/validate_summaries.py:208 (validate_video) @ e9e1d71`; `scripts/queue_state.py:25 (completed_review) @ e9e1d71`; `scripts/queue_state.py:64 (current_review) @ e9e1d71`; `scripts/queue_state.py:90 (publishable) @ e9e1d71`.)
- Test fixtures already cover deterministic extraction, contradiction precedence, fabricated or mismatched quotes, stale reviews, and retry-cache isolation. They provide regression starting points, not tests for annotation approval, gap dispositions, or cross-edit delta review. (`tests/test_review_summaries.py:76 (test_claims_extracted_deterministically) @ e9e1d71`; `tests/test_review_summaries.py:131 (test_contradicting_chunk_fails_even_if_another_supports) @ e9e1d71`; `tests/test_review_summaries.py:247 (test_audit_with_fabricated_omission_quote_is_rejected) @ e9e1d71`; `tests/test_review_summaries.py:275 (test_stale_hash_blocks_publication) @ e9e1d71`; `tests/test_review_summaries.py:504 (test_previous_review_protocol_cache_is_not_reused) @ e9e1d71`; `tests/test_validate_summaries.py:308 (test_transcript_changed_aborts) @ e9e1d71`.)
- The source-audit epic explicitly excludes changes to review tooling (epic file under `E`, lines 17 and 37–39). Ticket 2.9 criterion 2 names the strict gate contract and prohibits treating acceptance as pass; criteria 6 and 7 are separate release decisions (`E/tickets/story-the-owner-decides-whether-v-qfwjo28zg-is-unblocked-and-the-r.md`, lines 29–34, 56–66). The prior run-specific exception in that story (line 88) did not rewrite the gate's raw verdict or waive coverage. This is a scope boundary and a criterion dependency, not a decision on 2.9.

## Prior documents

The initiative lists *Technical research: transcript fidelity for q7uDJG8YQ5c*. It was not used as evidence for this recon. No ADR was identified for the gate contracts in scope.
