---
title: 'Gate fix round: third-review findings and owner decisions E1-E6'
type: 'bugfix'
ticket: '2'
created: '2026-11-30'
status: 'in-progress'
baseline_revision: 'dd911914a8a845230212b75c3b269ffc409ef8bc'
route: 'full'
route_source: 'auto'
risk: 'high'
review: ''
review_source: ''
lenses_ran: []
review_loop_iteration: 0
context: []
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** Story 3.1's third review left findings 1-12 open or partly fixed. A caption partly quoted counts as covered, a final run with no provisional run stands, confirmation compares model wording, and the contradiction model is an alias. A qualified result could hide unsupported public medical content.

**Approach:** Implement story 3.2 requirements 1-18 in `scripts/owner_gate.py` and `scripts/review_summaries.py` under owner decisions E1-E6, add one draft-omissions helper script, and prove every fix with a test that fails when the fix is reverted. A person approves the plan and fills in every omission decision.

## Boundaries & Constraints

**Always:** Follow the story file's requirements 1-18 and its Boundaries. Keep the existing path byte-identical when no ledger or decisions file exists. Keep hashes over raw bytes.

**Never:** Edit `scripts/fidelity.py` or `scripts/queue_state.py`. Touch `videos/`, transcripts or V-Qfwjo28Zg artifacts, use its text in fixtures, or run a gate on a real video. Record a 2.9 criterion 2 amendment. Decide, infer or overwrite an omission decision. Stage files outside scope, push, rebase or amend. Change story 3.1's state or decisions D1-D4 and E1-E6.

## Decisions (owner, 2026-11-30)

- Finding 6 (req 7): add an optional `HH:MM:SS` `timestamp` to the review prompt's quote fields and pass it to `resolve_quote`; absent keeps the first occurrence; a quote not verbatim at the cited place does not count. The prompt change changes the rules fingerprint.
- Finding 7 (req 8): not built. The report says plainly that provisional runs do not limit their work. Building it is a separate ticket.
- Helper (req 13): `scripts/draft_omissions.py <video-dir>` reads the stored `review.md` gate block; if `omissions-decided.json` exists it exits non-zero and writes nothing.

</frozen-after-approval>

## Code Map

- `scripts/owner_gate.py` -- `PROMPT_LIMITS` (l.42), `norm` (l.67), `caption_lines`/`captions_in`, `CaptionIndex.match` (substring match, `whole` flag), `_evidence_row`, `claim_mapping`, `uncovered_segments`/`computed_gaps`, `check_asserted` (l.552, drops failed cited items silently), `reconcile`, `rules_hash`, `confirm_full`/`finalize`, `_has_coverage_evidence`, `_caveats`, `evaluate`, `apply`.
- `scripts/review_summaries.py` -- `parse_model_review` and `parse_coverage_audit` (call `resolve_quote` without a timestamp), `gate_review_rules` (`_source_digest` list; add `summarize.render_chunk`, `summarize.parse_transcript`), `contradiction_checker_for` (uses the review client's model, today `sonnet` or the codex model), `review_video` (candidates; passes `audit` to the gate).
- `scripts/review_batch.py` -- `ClaudeClient(command, model)`: build the contradiction client with the exact model ID.
- `scripts/fidelity.py` (`resolve_quote(quote, transcript, timestamp)` already takes a timestamp), `scripts/queue_state.py` -- unchanged.
- `tests/test_owner_gate.py`, `tests/test_review_summaries.py` -- unittest style; add tests here; `tests/test_draft_omissions.py` for the helper.
- Baseline: `python3 -m unittest discover tests` = 463 run, only `RealVideos` fails (at dd91191).

## Tasks & Acceptance

**Execution:**
- [x] `scripts/owner_gate.py` + `scripts/review_summaries.py` -- req 1: `CONTRADICTION_MODEL = "claude-sonnet-5-5"`, `PROMPT_LIMITS["claude-sonnet-5-5"] = 400_000`; the checker is built on a `ClaudeClient` with that exact ID whatever the review provider; the ID is in the checker fingerprint -- E1.
- [x] `scripts/owner_gate.py` -- reqs 2, 10: per-caption covered word sets from verified quotes, word-boundary matching, union across quotes; a caption is covered only when all its words are; the uncovered rest is a blocking gap with its text; strip a leading BOM in `norm`, hashes stay on raw bytes -- E4, finding 1, 9.
- [x] `scripts/owner_gate.py` -- reqs 3, 4, 17: `finalize` reads `unconfirmed` (not publishable) with no provisional run bound to the same four input hashes, and a final run never clears `unresolved`; `confirm_full` compares verdict, coverage, gaps, each claim's status, captions covered, owner-asserted claims, overrides; binding compares the input hashes only, and the final keeps its own `review_inputs_sha256` -- E5, E6.
- [x] `scripts/owner_gate.py` -- reqs 5, 6, 9, 11: block and name the entry when `contradicts` is true and any cited item fails; record `candidates_seen` and refuse `model-coverage-audit` as evidence with none; one caveat per undecided range; caveat for other ordinary defects on an owner-asserted claim, verdict unchanged.
- [x] `scripts/review_summaries.py` -- reqs 7, 8, 12: per the Decisions (timestamp field in prompt; state limit not built); add `summarize.render_chunk` and `summarize.parse_transcript` to the rules digest.
- [x] `scripts/draft_omissions.py` -- req 13: write caption IDs, hashes and text of the uncovered ranges to a draft `omissions-decided.json` with empty disposition, rationale and date; never overwrite.
- [x] `tests/` -- reqs 14-17 and every fix above: one test per fix that fails when the fix is reverted; NFC quote in `CaptionIndex.match`; mapping row tampered only in `segments`; second final run after `unresolved`; agreeing runs with different wording; three second-reader fixtures; bare `Q:` line stays a claim; queue rejects provisional, `unconfirmed`, `unresolved`.
- [x] Revert each fix in a temporary worktree (removed afterwards); at least one test must fail each time -- req 15.
- [x] Append an outcome entry to the 3.1 plan's Review Triage Log -- req 18.

**Acceptance Criteria:**
- Given the story's requirements 1-18, when `python3 -m unittest discover tests` runs, then only `RealVideos` fails.
- Given the three fixtures, when a second reader uses only the report, then none reads `pass` while the warning is undecided.
- Given `git diff`, then `fidelity.py`, `queue_state.py`, `videos/` and V-Qfwjo28Zg are untouched.

## Implementation Notes

## Plan Change Log

## Review Triage Log

## Design Notes

- Coverage is per word, not per range: `CaptionIndex.match` returns covered word indices per caption; a caption is covered when the union over all quotes equals its words. Mapping rows keep `segments` (touched) and gain `covered`; `_reusable_row` re-verifies both.
- `unconfirmed` and `unresolved` are verdict strings outside `pass|flag|fail`, so `queue_state` rejects them unchanged (test it).
- The drafted decisions file fails `validate_decisions` until the owner fills it in, so the gate blocks on it by design.
- After a 4th independent read-only review (manual): mutation check and second-reader check, as the story's Notes say.

## Verification

**Commands:**
- `python3 -m unittest tests.test_owner_gate tests.test_review_summaries tests.test_draft_omissions` -- expected: OK
- `python3 -m unittest discover tests` -- expected: only `RealVideos` fails
- `git diff --stat dd91191 -- scripts/fidelity.py scripts/queue_state.py videos` -- expected: empty
