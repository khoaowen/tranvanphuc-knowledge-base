---
title: 'Gate fix round: third-review findings and owner decisions E1-E6'
type: 'bugfix'
ticket: '2'
created: '2026-11-30'
status: 'done'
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

- 2026-11-30: fix round after the fourth independent review (on 9ebe522, uncommitted): `CaptionIndex.match` returns no coverage when a cited range holds no whole-word occurrence; the sticky-`unresolved` note reworded; 13 tests added (`CitedOccurrence`, `FourthReviewSurvivors`, `UnresolvedNote`, a fourth `SecondReader` fixture). Frozen block and Decisions unchanged.

## Review Triage Log

- 2026-11-30 fourth independent review (read-only, dd91191..9ebe522). Findings and fix:
  - **HIGH, fixed.** A quote could cover a caption it does not cite: in `CaptionIndex.match`, when no whole-word occurrence lay in the cited range, the match fell back to the first whole-word occurrence anywhere. fidelity verifies the quote at the cited place by plain substring, so a quote that is only a mid-word fragment there was counted and its coverage landed on another caption (synthetic reproduction: the 00:04:00 warning counted covered via a quote cited at 00:00:10 where it is only `xkhông ...`; provisional then final read `pass with 1 owner-asserted claims`). Broke req 2 and the req-7 decision. Fix: with a cited range (`RANGE` matches the timestamp) and no whole-word occurrence in it, `match` returns `{}`; with no cited timestamp the first occurrence is kept. Tests: `CitedOccurrence.test_a_quote_never_covers_a_caption_it_does_not_cite`, `..._neither_the_provisional_nor_the_confirmed_final_run_reads_pass`, `..._a_cited_range_with_no_whole_word_occurrence_matches_nothing`, `SecondReader.test_the_warning_quoted_where_it_is_only_a_mid_word_fragment`.
  - **MEDIUM, fixed (tests).** Survivors: segment word count lowered by 1 (`CitedOccurrence.test_a_caption_with_every_word_but_the_last_quoted_is_not_covered`); the cited-occurrence choice (`..._a_repeated_whole_word_quote_binds_to_its_cited_occurrence`).
  - **LOW, fixed (tests).** Union across claims in `covered_captions` (`CitedOccurrence.test_quotes_of_two_claims_union_to_cover_a_caption`); `pending`, `computed`, `owner_asserted` and `coverage_complete` in `confirm_full` (`FourthReviewSurvivors.test_confirmation_compares_pending_gaps_owner_asserted_and_coverage`); `qualifications_preserved` in `_asserted_defects`; `_resolve_at` in the rules digest; `covered_words` in `plan_delta`; `again == evidence` in `_reusable_row` (one test each in `FourthReviewSurvivors`).
  - **LOW, fixed.** The sticky-`unresolved` `confirmation_note` said "or make a provisional run first", which is wrong (`current_review` treats the stored unresolved final run as current for a provisional run, and `review_video` skips). Now: "an unresolved result is not cleared by another final run, and a provisional run is skipped while it stands; only a change to an input (summary, transcript, ledger or decisions) or to the review rules clears it". Test: `UnresolvedNote`.
  - Verification: `python3 -m unittest discover tests` 521 run (508 + 13), only `test_validate_summaries.RealVideos` fails. Mutation check in a temporary git worktree under /tmp (removed afterwards; `git worktree list` shows only the original two entries), with a logging fake `claude`/`codex` first on PATH (no call logged): 17 mutations, all killed (the fix in A reverted; word count -1; cited-occurrence choice ignored; no union across claims; `pending`, `computed`, `owner_asserted`, `coverage_complete` not compared; `qualifications_preserved` dropped; `_resolve_at` dropped from the digest; `covered_words` not compared in `plan_delta`; `again == evidence` dropped; old note text; and the re-run of the earlier `match` kills: NFC dropped, mid-word at the start, mid-word at the end, any single word counting as covered). Second reader, report only, provisional and provisional-then-final: all four fixtures (own caption, shared caption, mid-word fragment, the HIGH fixture) read `provisional fail` / `fail`, coverage incomplete, the warning in `gaps.pending`, an `uncovered-pending` caveat and `gaps.content`. `git diff --stat 9ebe522 -- scripts/fidelity.py scripts/queue_state.py videos` empty. Next: short re-review, then `bmad-loop resume 20261130-100848-1517`.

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
