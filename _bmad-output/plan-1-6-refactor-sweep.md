---
title: 'Refactor sweep: shared SHA-256 helper'
type: refactor
ticket: '1.6'
created: '2026-12-15'
status: built
baseline_revision: '57d04fa0eb958f6a159f4a8fdfbcd903a45182dc'
route: oneshot
route_source: auto
risk: low
review: none
review_source: auto
lenses_ran: []
review_loop_iteration: 0
context: []
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** SHA-256 hashing is re-implemented in six scripts (validate_summaries, fetch_transcript, review_summaries, queue_state, recover_weekly, scan_secrets; the last is left alone, see Never), two of them as inline `__import__("hashlib")` expressions.

**Approach:** Add one `scripts/hashing.py` (`sha256_hex(data)`, `sha256_file(path)`) and point those call sites at it. Behavior, digests and public names used by tests (`review_summaries.summary_hash`) stay unchanged. Human decisions (2026-12-15): sweep is the hash helper only; no lint tidying.

**Never:** change behavior or output; touch `scan_secrets.py` (security gate, kept self-contained); merge the two `load_vocabulary` functions (different return types); implement deferred behavior findings.

</frozen-after-approval>

## Tasks & Acceptance

- Add `scripts/hashing.py`; use it in validate_summaries, fetch_transcript, review_summaries, queue_state, recover_weekly. Remove their private duplicates and unused `hashlib` imports.
- Acceptance: full unittest suite passes (baseline 625 tests OK after rebase onto main) with no test edits.

## Implementation Notes

Oneshot: about 40 lines, mechanical, covered by existing tests. Added scripts/hashing.py; migrated 5 scripts (16 lines added, 22 removed). Full suite: 625 tests OK after rebase onto main before and after. Independent review subagent not launched (no explicit user go-ahead); diff was inspected inline instead: no behavior change, no leftover hashlib uses.

## Verification

**Commands:**
- `python3 -m unittest discover -s tests` -- expected: OK, 346 tests
