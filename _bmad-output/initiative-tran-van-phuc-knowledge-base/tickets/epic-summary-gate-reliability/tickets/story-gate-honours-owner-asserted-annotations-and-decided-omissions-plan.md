---
title: 'Gate honours owner-asserted annotations and decided omissions'
type: feature
ticket: 1
created: '2026-11-27'
status: 'done'
baseline_revision: '2866b57e57cab785cc1cd31c51a7ddcea2b953e2'
route: full
route_source: auto
risk: high
review: quick
review_source: pinned
lenses_ran: []
review_loop_iteration: 0
context: []
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** The gate has only transcript-supported `pass`/`flag`/`fail`. Owner-approved paraphrases and decided omissions have no place in it, and coverage rests on model-nominated omissions that vary between iterations.

**Approach:** New module `scripts/owner_gate.py` (beside `fidelity.py`) holds ledger validation, owner-asserted contradiction checks, fixed segments with claim mappings, omission reconciliation, delta reuse and full confirmation. `review_summaries.py` only calls it. Behaviour follows story 3.1 requirements 1–6 verbatim; the story file is the spec.

## Boundaries & Constraints

**Always:** Ticket Notes decisions of 2026-11-27 hold:
- Annotation rationale records basis `audio-confirmed` or `approved-paraphrase`.
- Checkpoints in order: criteria 1, 2, 6; then 3, 4; then 5. Split only if checkpoint 3 overruns, with a dated note.
- The contradiction check sits behind an interface and receives the whole transcript. Tests use canned responses.
- The report records the ledger SHA-256 and git commit.
- Ranges are start-inclusive, end-exclusive.
- Commits stage only 3.1 files.

**Never:**
- Edit `queue_state.py`; a test shows `current_review`/`publishable` reject the qualified verdict.
- Touch `videos/`, transcripts, or V-Qfwjo28Zg artifacts; run a gate on a real video; use V-Qfwjo28Zg text in fixtures.
- Infer ledger entries or omissions; silently drop or rebind entries.
- Record a 2.9 criterion 2 amendment.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Valid annotation, no contradiction | Ledger bound to both hashes, other checks pass | Claim `owner_asserted`; verdict `pass with N owner-asserted claims` | None |
| Contradiction | Valid annotation, transcript contradicts | Claim fails with cited transcript evidence, unless the ledger entry records the owner's review of that exact contradiction; then `owner_asserted`, and the override is listed with its evidence | Fail until reviewed |
| Bad ledger | Missing provenance, repeated sentence without location, unmatched anchor, or changed hash | Blocking error naming the entry or ledger | Never dropped or rebound |
| Partial overlap | Decision covers part of a computed gap | Only the overlap is accounted for; the rest and conflicting dispositions are reported | Unmatched gaps block |
| Delta run | Changed, moved or removed claim | Old and new locations re-checked; reuse only if hashes and rules are unchanged; result provisional | Stale hash blocks reuse |
| Amendment absent | Qualified result offered under criterion 2 | Not counted | Refused until dated owner amendment record exists |

</frozen-after-approval>

## Code Map

- `scripts/fidelity.py` -- `extract_claims` (stable claim IDs, section windows), `resolve_quote`, `squash`, `RANGE`/`to_seconds`/`stamp`, and `evidence_timestamp_matches`. Reuse them and leave them unchanged.
- `scripts/review_summaries.py` -- `review_video` builds the result dict. `determine_verdict` returns only pass/flag/fail. `aggregate_claim` is the per-claim status. Add one call to the new module after aggregation; keep the existing path byte-identical when no ledger exists.
- `scripts/queue_state.py` -- `completed_review` accepts only pass/flag/fail verdicts, so the qualified verdict is rejected there already; `current_review` and `publishable` require plain `pass`. Do not edit.
- `tests/test_review_summaries.py` -- unittest style, with `make`/`entry`/`resp` helpers. Add `tests/test_owner_gate.py` in the same style, run with `python3 -m unittest`.
- `_bmad-output/.../research-summary-gate-evidence/research-summary-gate-evidence.md` -- recon at e9e1d71 for context.

## Tasks & Acceptance

**Execution:**
- [ ] `scripts/owner_gate.py` -- CP1: ledger load/validate (exact-occurrence anchor + location, rationale basis, dated owner approval, transcript timestamp, summary and transcript SHA-256), contradiction interface, `owner_asserted` labelling, qualified verdict, criterion-2 amendment check -- reqs 1, 2, 6
- [ ] `scripts/owner_gate.py` -- CP2: fixed segments (IDs and content hashes, independent of review chunks), claim-to-segment mapping, computed gaps, `omissions-decided.json` reconcile by time overlap -- reqs 3, 4
- [ ] `scripts/owner_gate.py` -- CP3: delta planning (changed, moved and removed claims, touched segments), reuse rules, provisional marking, full confirmation with input binding -- req 5
- [ ] `scripts/review_summaries.py` -- call the module and write ledger SHA-256 and git commit into the report; no other logic
- [ ] `tests/test_owner_gate.py` -- synthetic fixtures: NFD Vietnamese, repeated sentence, edge-touching ranges, moved and removed claim; test that `queue_state` rejects the qualified verdict; every I/O row

**Acceptance Criteria:**
- Given any story 3.1 requirement 1–6, when its Given/When/Then is exercised on fixtures, then the stated outcome holds, including the blocking errors.
- Given a qualified verdict, when `queue_state.publishable` runs, then it is false.
- Given identical inputs, when coverage runs twice, then the gap lists are identical.
- Given the full `python3 -m unittest discover tests` run, then all tests pass, including the existing ones.

## Implementation Notes

- Built directly (no subagent authorised) in `scripts/owner_gate.py`; `review_summaries.py` gains one `owner_gate.apply` call plus an optional `contradiction_checker` argument. `queue_state.py` untouched.
- Ledger `annotations.json`: entries `{id, anchor, occurrence (1-based, required when the anchor repeats), rationale{basis,text}, approval{approved_by: owner, approved_at (datetime), summary_sha256, transcript_sha256}, transcript_ref, optional contradiction_review{evidence[{quote, timestamp}], approval{approved_by, approved_at, summary_sha256, transcript_sha256}}}` (approval and review fields added 2026-11-28, the transcript hash on the annotation approval on 2026-11-28 after the second review; see the Review Triage Log); bound to summary and transcript SHA-256 (of the raw file bytes). Decisions `omissions-decided.json`: `{id, range, disposition, source, rationale, date (calendar date), evidence.segments{caption id: sha256}}`.
- Segments are one per transcript caption (D1, 2026-11-28; this replaces the 60 s windows): ID `cap-<second>` (`cap-<second>-<n>` for the n-th caption in the same second), content hash of the second plus the squashed NFC caption words, independent of review chunks; captions without words are skipped. A caption is covered only when a claim's verified, in-section-window quote matches it (the occurrence at the cited time; a quote never covers the range it was cited with), or when an owner decision covers it. Partly matched captions are marked `partial` in the mapping. Gaps are the merged time ranges of uncovered captions. Ranges are half-open.
- Every run without `--final` is provisional, the first too (D2). A final run reuses nothing: no baseline, no contradiction cache, no progress cache (D3); it is compared with the last provisional result and any disagreement makes the verdict `unresolved`. The committed `review.md` is trusted as the baseline of a provisional run; git history records edits (D3).
- The contradiction check refuses (blocks, naming the entry) when its prompt exceeds the limit configured for the model (`owner_gate.PROMPT_LIMITS`, default `DEFAULT_PROMPT_LIMIT`; D4). The numbers are the builder's placeholders for the owner to set from the real context windows. Uncheckable even then: that the model read every caption and noticed every conflict (only a cited contradiction is verified, its absence is the model's word), and anything outside the transcript text (the speaker's visuals, audio the captions mis-transcribe); the `audio-confirmed` basis is the only record of the latter.
- Fingerprint, freshness, baseline and confirmation logic (`rules_hash`, `current_review`, `previous_gate`, `finalize`) live in `owner_gate.py`; `review_summaries.py` supplies its own rules text (prompts, parser/aggregator source digest, chunking, retry limits, model) and calls them. When a ledger or decisions file exists the gate's freshness check runs before the legacy plain-pass shortcut, and the model coverage audit always runs.
- Not specified by the ticket, chosen conservatively: omissions-only passes read `pass with M accepted omissions`; any delta run is prefixed `provisional `, so neither can be published by `queue_state`.
- Full suite: only `test_validate_summaries.RealVideos` fails, and it fails identically without this change.

## Plan Change Log

- 2026-11-28: the owner renegotiated the frozen I/O row "Contradiction" to follow the story's requirement 2 amendment of the same date (override only after review of the cited evidence).

## Review Triage Log

- Self-review by inspection (no review subagents were authorised); no lens ran. Verified: queue rejects qualified verdicts (test), existing path unchanged without ledger/decisions (existing tests pass), delta without reuse still marked provisional (fixed during review).
- 2026-11-28 independent review of a1bcb49 (inspection plus synthetic fixtures; no files changed). 21 findings plus a second-reader check. Owner decisions, 2026-11-28:
  - F2 (anchor shorter than its claim): **allowed but flagged**. The report shows the anchor, the full claim and a `partial` approval marker. The contradiction check still runs on the full claim.
  - F4 (ordinary-review contradiction silently replaced by `owner_asserted`): **the owner overrides only after seeing the evidence**. A contradiction blocks and cites the transcript. The claim qualifies only when its ledger entry records the reviewed contradiction (quote and timestamp), and the report lists every overridden contradiction. **This changes story requirement 2** ("a contradiction fails with cited transcript evidence"). Amendment recorded in the story Notes, 2026-11-28.
  - F7 (every claim owner-asserted, which today gives `fail`): **`pass with N owner-asserted claims`** when every gap is decided and nothing contradicts.
  - F8 (verdict hides accepted omissions): **name both**, e.g. `pass with 2 owner-asserted claims and 1 accepted omission`. Count distinct omitted ranges, not decision-gap pairs.
  - F9 (one quote covers a whole 60 s segment): **keep 60 s segments and also require the model coverage audit to pass**. Both must agree before any pass.
  - F10 (an empty decisions file replaces the model coverage audit): **the model coverage audit always applies**. Segment coverage is added on top and never replaces it.
  - F18 (no full run in production; qualified reviews re-run each batch): **delta runs on each iteration, then one final full run** with no reuse, compared with the last delta through `confirm_full`. The batch runner must skip an up-to-date gate review without editing `queue_state.py`.
  - Fix, no decision needed: F1 (anchor rebinding via skipped regions), F3 (approval not bound to the summary it approved), F6 (NFD transcript matching), F11 (closed fidelity ranges read as half-open), F13 (decision evidence not tied to its range), F14 (decided gaps show no content; stale and unused decisions do not block), F15 (rules hash too narrow), F16 (cached outcomes trusted unchecked), F17 (`confirm_full` compares the `provisional ` prefix), F19 (delta reuse reported but not performed), F20 (amendment `coverage_evidence` not checked against the result).
  - Tests only: F5 (`ModelContradictionChecker` untested), F12 (chunk independence never varied), F21 (verify that the `RealVideos` failure also occurs at 2866b57; add tests for an anchor spanning claims, a time-less `approved_at`, a removed annotated claim, and byte-identity without a ledger), plus the unused setup in `test_stale_transcript_blocks_reuse`.
  - Second-reader check: not passed. Repeat it after the fixes. The report must show anchor and rationale text, the content of accepted gaps, and every uncovered caveat.

- 2026-11-28 fixes to the independent review of a1bcb49, built on b995042 (`scripts/owner_gate.py`, `scripts/review_summaries.py`, `tests/test_owner_gate.py`; `queue_state.py`, `videos/`, transcripts and V-Qfwjo28Zg artifacts untouched, no gate run on a real video). Verified with `python3 -m unittest discover tests`: 413 tests, only `test_validate_summaries.RealVideos` fails. Each new behaviour has a test; a mutation run reverting each fix in turn made at least one test fail. Outcome per finding:
  - F1 **fixed**: occurrences are counted only over claim text `extract_claims` keeps (per claim, so an anchor cannot span claims); quotes, tables, Q: lines and headings never shift an occurrence. Tests: `AnchorBinding`.
  - F4 **fixed** (amendment of the same date, story Notes): a contradiction from the check or from the ordinary review (the raw `contradicts` items are now passed in) blocks and cites quote and timestamp. The entry qualifies only through `contradiction_review: {evidence: [{quote, timestamp}], approval: {approved_by: owner, approved_at: <datetime>, summary_sha256, transcript_sha256}}` that matches every found contradiction (same words, same canonical range); a different or unverifiable one stays blocked. `overrides` lists each with evidence; overridden claims count among the N. Tests: `ContradictionReview`.
  - F9, F10 **fixed**: `coverage_complete` = model coverage audit AND segment coverage; the model audit result is a required input and its omissions stay in the report. An empty `omissions-decided.json` is treated as absent (it neither engages the gate nor relaxes anything); a malformed one still blocks. Tests: `CoverageRules`.
  - F2 **fixed**: an anchor inside its claim is allowed; rows carry `anchor`, full `claim`, `partial: true`, plus a `partial-annotation` caveat. The check still receives the full claim.
  - F7 **fixed**: with every claim owner-asserted the verdict rests on concerns and coverage, giving `pass with N owner-asserted claims`.
  - F8 **fixed**: `pass with 2 owner-asserted claims and 1 accepted omission`; the count is distinct merged omitted ranges (`gaps.accepted_ranges`), "claims" stays plural per the story template, "omission" is singular for 1 (`verdict_shape` normalises both for the amendment check).
  - F18 **fixed**: iterations are delta runs (baseline = last stored gate record); `review_video(final=True)` / `--final` runs once with no reuse and stores `confirm_full(last delta, final)` as `owner_gate.confirmation`. `gate_review_current` lets `review_video` and `run_batch` skip a gate review bound to the current summary, transcript, ledger, decisions and review rules, without touching `queue_state.py`; a final run is skipped only after a final run exists. A final run with no earlier delta records `confirmation: null` and says why. Test: `Pipeline`.
  - F3 **fixed**: each approval carries `summary_sha256` (the review approval also `transcript_sha256`) and a different or missing hash blocks naming the entry. Old ledgers without it now block (provenance, never silently renewed).
  - F6 **fixed**: matching against the transcript uses NFC; hashes still bind the raw bytes. Test with an NFD transcript (`NfdTranscript`).
  - F11 **fixed**: fidelity ranges are closed; evidence intervals now read `[lo, hi+1)`; decisions stay half-open.
  - F13 **fixed**: a decision's `evidence.segments` must be exactly the inventory segments overlapping its range; extra or missing ones block naming the decision.
  - F14 **fixed**: decided gaps carry their caption `content` (and `gaps.content` for every computed gap, plus a `caveats` list of every uncovered or accepted item); a stale decision blocks even when it touches no gap; a current decision that matches no gap also blocks (conservative reading, "unused decisions must not pass silently").
  - F15 **fixed**: `rules_hash` covers the source of `owner_gate.py` and `fidelity.py`, segment size, tolerance, bases, dispositions, and the caller's rules (prompts, chunking, retry policy, model).
  - F16 **fixed**: a cached contradiction outcome is reused only if well formed, bound to this transcript hash and whole-transcript scope, and its evidence is still verbatim; otherwise it is re-checked and listed as `cached-outcome-rejected`.
  - F17 **fixed**: `confirm_full` compares verdicts without the `provisional ` label, also compares `overrides`.
  - F19 **fixed**: delta reuse is performed: mapping rows of unchanged claims come from the baseline after re-verification (otherwise recomputed); `delta.reused_claims` and `delta.mapping` report what was actually reused. Contradiction outcomes were already reused.
  - F20 **fixed**: the amendment's `coverage_evidence` must name known evidence (`omissions-decided.json`, `segment-mapping`, `model-coverage-audit`) that the result carries; the result must be non-provisional with complete coverage.
  - F5, F12 **tests added**: `ModelChecker` (whole transcript in the prompt, scope and hash, no JSON, cited evidence); `ChunkIndependence` and `Pipeline.test_chunking_does_not_change_segments_or_gaps`.
  - F21 **tests added**: anchor spanning claims, time-less `approved_at`, removed annotated claim, byte-identity without a ledger or decisions (also with an empty decisions file), and `test_stale_transcript_blocks_reuse` now runs the gate on the changed transcript. `test_validate_summaries.RealVideos` also fails at 2866b57 (checked in a throwaway worktree, since removed) with the same message for the same video (`2026-10-10-so-135-...`: `['no passing review bound to this summary']`), so it is pre-existing and unrelated to 3.1.
  - Second-reader check: **not repeated by the builder**. The report now carries anchor and rationale text (`owner_asserted`, claims), the caption content of accepted gaps, and a `caveats` list of every uncovered, overridden, partial, stale, unused or model-flagged item; the independent reviewer repeats the check on the synthetic fixture.
- No 2.9 criterion 2 amendment is recorded or implied.
- 2026-11-28 owner decision on the F14 follow-up in e5a56c7: **a current decision that matches no gap does not block**. It stays listed in `gaps.unused_decisions` and in `caveats` as `unused-decision`. Reason: a gap that is later covered (a `to-add` gap that was added, or an accepted gap a summary edit covered) must not need a decisions-file edit to pass. Unmatched or pending gaps, `to-add` gaps that still exist, conflicts, and decisions whose transcript evidence changed (used or not) still block. To build before the independent review of the fix.
  - **Built (outcome):** `reconcile` in `scripts/owner_gate.py` no longer puts `unused_decisions` in `blocking`; it stays in `gaps.unused_decisions` and in `caveats` as `unused-decision`. Pending/unmatched gaps, `to-add` gaps still present, conflicts and changed-evidence decisions (used or unused) still block. Tests in `tests/test_owner_gate.py` (`CoverageRules`): later-covered `to-add` and `accepted-omitted` gaps pass without editing `omissions-decided.json` and show the unused decision in `caveats`; an unused current decision does not block; a stale decision still blocks, also when unused. The old `test_stale_and_unused_decisions_block` was replaced by these. The first and third new tests fail without the change (checked by reverting `owner_gate.py`); the stale test passes both ways by design. `python3 -m unittest discover tests`: 415 run, only `test_validate_summaries.RealVideos` fails (same as at 2866b57). No gate run on a real video; `queue_state.py`, videos/, transcripts and V-Qfwjo28Zg artifacts untouched; no 2.9 criterion 2 amendment.
- 2026-11-28 second independent review of b995042..751b340 (e5a56c7, b41cf96, 751b340), by inspection, synthetic fixtures and temporary-worktree mutations; the checkout was left clean. Statuses: fixed F3, F7, F8, F12, F13, F14 and the stale-transcript test setup; partly fixed F1, F2, F4, F6, F9, F10, F11, F15, F16, F17, F18, F19, F20; F5 and F21 tests added, with limits. Second-reader check **not passed**: with the model audit reporting complete, the fixture read `pass with 1 owner-asserted claims and 1 accepted omission` and the `[00:00:40]` child-use warning appeared nowhere, because the `00:00:10` quote covered the whole 60 s segment. Suite: 415 run, only `RealVideos` fails, as at 2866b57. No rule broken.
  - Owner decisions, 2026-11-28:
    - D1 (hidden caveat): **per-caption coverage**. Every transcript caption needs a claim quoting it, verified to the captions the quote actually matches, or an owner decision covering it. Segments become one per caption (ID and content hash per caption, independent of review chunks). This replaces the 60 s windows in the Implementation and Design Notes. The model coverage audit still always runs and must also pass.
    - D2: **every run without `--final` is provisional**, including the first. Only the final full run gives a non-provisional verdict.
    - D3: **trust the committed `review.md`**; git history records edits. A final run reuses nothing: no baseline, no contradiction cache, no progress cache.
    - D4 (whole-transcript proof): **refuse to qualify when the contradiction prompt exceeds a configured size limit for the model**. Document what remains uncheckable.
  - Fix, no decision needed:
    - F4: bind the override to the exact occurrence. `scripts/owner_gate.py:260` passes `resolve_quote` arguments in the wrong order (signature is quote, transcript, timestamp). Test the same words at a different timestamp.
    - F17: `confirm_full` compares override evidence, not only IDs.
    - F2: keep the partial marker in `caveats` when the claim is blocked.
    - Bypass: `review_summaries.py:364` returns an old plain-pass review before the gate sees a new or malformed ledger. When either sidecar file exists, the gate's freshness check comes first.
    - F9, F10: the model coverage audit always runs, including when chunks nominate no omissions (`review_summaries.py:417-431`).
    - Overbroad citation: a quote covers only the captions it matches, not the supplied range.
    - Hash the transcript's raw bytes (CRLF fixture fails today). Bind each approval to the transcript hash as well as the summary hash.
    - F6: normalise NFC/NFD in the ordinary-review and coverage-audit parsers too.
    - F1: bare `Q:` lines. Treat them as `extract_claims` does. If a `fidelity.py` change seems needed, stop and ask the owner instead.
    - F19: a cached mapping must agree with fresh ordinary evidence; limit work to changed claims and touched segments.
    - Delta locations: an in-place mapping change touches old and new segments; removing one of two identical claims is reported as a removal.
    - Final disagreement with the last delta makes the verdict unresolved.
    - F15: the rules fingerprint includes the parser/aggregator implementation, the retry limit and the contradiction checker in use.
    - Provenance: malformed IDs and `null` text give named errors; dates are validated as calendar dates.
    - F20: the amendment check requires a confirmed final run, checks scope and named evidence against the result, and rejects a bare decisions-file hash.
    - Plan task "call the module, no other logic": move fingerprint, freshness, baseline and confirmation logic from `review_summaries.py` into `owner_gate.py`.
  - Tests:
    - F5: a truncated or oversized contradiction check fails closed.
    - Freshness: transcript and decisions changes each force a re-review; batch skips current provisional and final reviews.
    - CLI `--final` forwarding; forwarding of raw ordinary contradictions.
    - Every fix, including those in `review_summaries.py`, has a test that fails when the fix is reverted.
  - Second-reader check: repeat after the fixes on the same fixture. With the audit reporting complete, the `[00:00:40]` warning must still appear as an uncovered caption and block until decided.

- 2026-11-28 fixes to the second independent review, built on 161f6a8 (`scripts/owner_gate.py`, `scripts/review_summaries.py`, `tests/test_owner_gate.py`; `scripts/fidelity.py`, `queue_state.py`, `videos/`, transcripts and V-Qfwjo28Zg artifacts untouched, no gate run on a real video, synthetic fixtures only, no 2.9 criterion 2 amendment). `python3 -m unittest discover tests`: 463 run, only `test_validate_summaries.RealVideos` fails, as at 2866b57. Mutation check: each fix below was reverted in turn in a temporary git worktree (since removed) and at least one test failed every time (39 mutations; the first run left two survivors, the redundant second layer of D3 in `apply` and a pattern that matched three places, both re-run as full reversions and killed). Outcome per item:
  - **D1 fixed.** One segment per caption (`cap-<second>[-n]`, hash of the second plus caption words, independent of chunks). A caption is covered only by a claim whose verified quote matches it (occurrence at the cited time; partly matched captions marked `partial`) or by an owner decision. Implementation and Design Notes updated. Tests: `PerCaption`, `Coverage`.
  - **Bypass fixed.** `current_stored_review` runs the gate's freshness check first, and alone, when `annotations.json` or a non-empty `omissions-decided.json` exists; the legacy plain-pass shortcut applies only without them (`review_video` and `run_batch`). Tests: `PipelineFixes.test_old_plain_review_never_hides_*`, `test_batch_does_not_skip_a_plain_review_when_a_ledger_appears`, `test_without_sidecars_the_old_review_is_still_skipped`.
  - **F9, F10 fixed.** With a ledger or decisions file the model coverage audit runs even when the chunks nominate nothing; without them it does not (existing path unchanged). Tests: `test_model_audit_runs_when_the_chunks_nominate_no_omissions`, `test_without_sidecars_no_audit_is_asked_when_nothing_is_nominated`.
  - **F4 fixed.** `evidence_key` now calls `resolve_quote(quote, transcript, timestamp)`; an override binds to the exact occurrence. Tests: `OverrideBindsToOccurrence` (same words at 00:05:10 do not override a contradiction at 00:02:10).
  - **Overbroad citation fixed.** A quote covers only the captions it matches. Tests: `PerCaption.test_a_quote_covers_only_*`, `test_quote_spanning_two_captions_*`, `test_repeated_words_bind_to_the_occurrence_at_the_cited_time`.
  - **D2 fixed.** Every run without `--final` is provisional (verdict prefix `provisional `, `provisional: true`). Tests: `FirstRunsAreProvisional`, `Pipeline.test_deltas_then_one_final_full_run_then_skips`.
  - **D3 fixed.** `evaluate(final=True)` ignores any baseline (no contradiction cache, no mapping reuse), `apply` passes none, `review_video` ignores `.review-progress.json` on a final run. A final run that disagrees with the last provisional result reads `unresolved` (`finalize`). Tests: `FirstRunsAreProvisional`, `PipelineFixes.test_final_run_ignores_the_progress_cache`, `test_final_disagreeing_with_the_last_provisional_run_reads_unresolved`.
  - **D4 fixed.** `ModelContradictionChecker` refuses a prompt over its limit (per-model `PROMPT_LIMITS`, default `DEFAULT_PROMPT_LIMIT`) before asking the model; the pipeline uses the limit of the client's model. What stays uncheckable is documented in the module docstring and the Implementation Notes. The limit values are placeholders for the owner to confirm. Tests: `ModelCheckerLimits`.
  - **F17 fixed.** `confirm_full` compares override evidence (quote, timestamp), not only IDs. Test: `test_confirmation_compares_override_evidence_not_just_ids`.
  - **F2 fixed.** The `partial-annotation` caveat is kept when the claim is blocked by a contradiction. Test: `PartialCaveat`.
  - **Raw bytes and approval binding fixed.** The gate hashes the transcript's raw bytes (CRLF kept); every annotation approval carries `transcript_sha256` as well as `summary_sha256` (old ledgers without it now block). Tests: `PipelineFixes.test_crlf_transcript_hash_is_of_the_raw_bytes`, `Approvals.test_annotation_approval_must_bind_the_transcript_hash`.
  - **F6 fixed.** The ordinary-review and coverage-audit parsers compare in NFC. Tests: `Parsers`.
  - **F1: no code change, no fidelity.py edit needed.** The anchor counts the claim text `extract_claims` keeps, so a bare `Q:` line is a claim (as `extract_claims` makes it) and a bold `**Q: ...**` line is skipped. Tests: `BareQuestionLines`. If the owner wants bare `Q:` lines skipped, that is a `fidelity.py` change and needs the owner's go-ahead first.
  - **F19 fixed.** A cached mapping row is reused only if it re-verifies and agrees with this run's fresh evidence; otherwise it is recomputed and listed in `delta.mapping.disagreed`. Tests: `DeltaReuse.test_cached_mapping_must_agree_with_fresh_evidence`.
  - **Delta locations fixed.** An in-place mapping change is `remapped` and touches old and new captions; identical claims pair one-to-one, so removing one of two is a removal. Tests: `DeltaLocations`.
  - **F15 fixed.** The rules fingerprint now includes the parser, aggregator and review-helper source digests, the retry limit and the contradiction checker in use. Tests: `PipelineFixes.test_rules_fingerprint_covers_*`.
  - **Provenance fixed.** Malformed or missing IDs and `null`/blank/non-string text give named errors; dates (decisions, amendment) must be calendar dates. Tests: `Approvals`.
  - **F20 fixed.** The amendment needs a confirmed final run, a scope `{description, summary_sha256}` that matches the result, and decisions evidence that was actually applied (a bare hash is rejected). Tests: `Amendment`.
  - **Move fixed.** Fingerprint, freshness, baseline and confirmation logic moved into `owner_gate.py` (`rules_hash`, `current_review`, `previous_gate`, `finalize`). `review_summaries.py` keeps only its own rules text and calls.
  - **Tests added:** F5 truncated or oversized check fails closed (`ModelCheckerLimits`); freshness on transcript and decisions changes; batch skips current provisional and final reviews; CLI `--final` forwarding; raw ordinary contradictions forwarded (`PipelineFixes`).
  - **Second-reader check: passed on the synthetic fixture** (`PerCaption.test_second_reader_fixture_warning_is_uncovered_and_blocks_until_decided`). With the model audit reporting complete, `[00:00:40] nhưng không dùng cho trẻ em` appears as an uncovered caption (`gaps.pending`, `caveats` `uncovered-pending` with the caption text), the verdict is `fail` and coverage incomplete until the owner decides it; `to-add` and `covered` still block; `accepted-omitted` passes as `pass with 1 owner-asserted claims and 1 accepted omission` and the warning stays listed. An independent reviewer should repeat it.
  - **Noted for the owner:** per-caption coverage means every caption not quoted by a claim needs a decision whose `evidence.segments` lists each caption in its range; on a real transcript that is many entries. Decision ranges are time-based, so captions sharing a second are decided together.
- 2026-11-28 third independent review of 161f6a8..0787122, by inspection, synthetic fixtures and temporary-worktree mutations (58 reversions, 54 killed); the checkout was left clean. Statuses: fixed Bypass, F4, D2, D4, F17, F2, raw bytes and approval transcript hash, F6, delta locations, provenance, F20, the move into `owner_gate.py`, F5 and the added tests; partly fixed D1, the overbroad citation, F9/F10, D3, F19, F15; F1 unchanged (owner question). Second-reader check **passed** on the separate-caption fixture (`fail` until decided; after `accepted-omitted`, `pass with 1 owner-asserted claims and 1 accepted omission` with the claim, ledger entry, basis, decision and caption text all shown), but **fails** when the warning shares a caption with a quoted phrase (finding 1). Suite: 463 run, only `RealVideos` fails.
  - Owner decisions, 2026-11-30 (the reviewer's recommendations, accepted):
    - E1 (contradiction model): use the latest Sonnet, 5.5, by its **exact model ID**, not the `sonnet` alias (an alias can move to a new model without changing the rules fingerprint). Its `PROMPT_LIMITS` entry is set from Sonnet 5.5's verified context window, in characters and well below the window (Vietnamese text uses more tokens per character). The ID and window are to be verified from the provider's documentation before they are entered; they are not guessed.
        - 2026-11-30 verified, **confirmed by owner 2026-11-30** (limit): model ID `claude-sonnet-5-5` (https://platform.claude.com/docs/en/models/sonnet-5-5/overview, read 2026-11-30). Context window 1M tokens, native: no beta header, standard pricing (https://platform.claude.com/docs/en/build-with-claude/context-windows, read 2026-11-30); max output 128K tokens (same model page, read 2026-11-30). `claude --model` takes full model names (https://code.claude.com/docs/en/model-config, read 2026-11-30); a `claude -p --model claude-sonnet-5-5` run on 2026-11-30 succeeded and reported modelUsage `claude-sonnet-5-5` (Claude Code 2.1.332). Measured ratio: no API key, so no count_tokens call; instead `claude -p` usage on synthetic Vietnamese text (no transcripts), 20,006 chars vs 1,000 chars with the same wrapper = 10,088 extra tokens for 19,006 extra chars = **1.88 chars/token** (docs average for all text: 1M tokens ≈ 2.5M chars). Limit arithmetic: 1,000,000 window - 128,000 max reply - ~50,000 wrapper = ~822,000 tokens; at a worst-case 1.0 char/token that is ~822,000 chars; halved for margin = **400,000 chars** (= ~213k tokens, 21% of the window, at the measured ratio; 40% at 1.0). Value for `PROMPT_LIMITS["claude-sonnet-5-5"]`: **400_000**, entered in code by the fix round.
    - E2 (F1, bare `Q:` lines): **keep the current behaviour**. A plain `Q:` line stays a claim and is checked; a question line that should not be checked is made bold in the summary. No `fidelity.py` change.
    - E3 (per-caption decision workload): **a draft helper**. A tool writes the uncovered ranges, with their caption IDs, hashes and text, into a draft `omissions-decided.json` whose disposition, rationale and date are left empty, so every drafted entry still blocks until the owner fills it in. The tool never decides or infers a decision.
    - E4 (finding 1, partly matched caption): **a partly matched caption is not covered**. A caption is covered only when the matched quotes cover all of its words (matching on word boundaries, so a mid-word fragment covers nothing); the rest is reported as an uncovered, blocking gap with its text until it is quoted or decided.
    - E5 (finding 2, final run without a provisional run): a final run with no provisional run bound to the same inputs to compare with reads **`unconfirmed`** (not publishable) instead of standing; a second final run can no longer clear `unresolved`.
    - E6 (finding 3, what confirmation compares): **compare results** (verdict, coverage, gaps, each claim's status, captions covered, owner-asserted claims and overrides), **not the model's wording**. The final run stays bound to its own review inputs.
  - Fix, no decision needed:
    - Finding 4: when the contradiction check reports `contradicts: true` and any cited item fails verification, block and name the entry (no silent drop).
    - Finding 5: record the number of omission candidates the coverage audit saw; with none, `model-coverage-audit` does not count as criterion-2 evidence (or the auditor receives the transcript).
    - Finding 6: pass the cited timestamp into `resolve_quote` in the review parser, so repeated words in one chunk bind to the cited occurrence.
    - Finding 7: provisional runs limit work to changed claims and touched segments, or the limit is documented as not built.
    - Finding 8: show one caveat per undecided range, not both `uncovered-pending` and `uncovered-unmatched`.
    - Finding 9: strip a leading byte-order mark before parsing captions; keep hashing the raw bytes.
    - Finding 10: a caveat for other ordinary-review defects on an owner-asserted claim (visibility only).
    - Finding 11: the rules fingerprint also covers `summarize.render_chunk` and `summarize.parse_transcript`.
  - Tests: NFC of the quote in `CaptionIndex.match`; a stored mapping row tampered only in its `segments`; the shared-caption and mid-word variants of the second-reader fixture; a second final run after an `unresolved` one; agreeing runs with different model wording confirm. Every fix has a test that fails when it is reverted.
  - Second-reader check: repeat after the fixes, including the shared-caption variant.
- 2026-11-30 outcome of story 3.2 (fix round for the third independent review), built on dd91191 (`scripts/owner_gate.py`, `scripts/review_summaries.py`, new `scripts/draft_omissions.py`, `tests/test_owner_gate.py`, `tests/test_review_summaries.py`, new `tests/test_draft_omissions.py`; `scripts/fidelity.py`, `scripts/queue_state.py`, `videos/`, transcripts and V-Qfwjo28Zg artifacts untouched, synthetic fixtures only, no gate run on a real video, no 2.9 criterion 2 amendment, no omission decided; changes staged, not committed). `python3 -m unittest discover tests`: 508 run, only `test_validate_summaries.RealVideos` fails (463 at dd91191, 45 new). `git diff --stat dd91191 -- scripts/fidelity.py scripts/queue_state.py videos` is empty. Mutation check: 29 reversions in a temporary git worktree (removed afterwards), at least one test failed each time; the first run left 3 survivors (a prompt-field test too weak, and the two redundant "never overwrite" guards of the helper), the tests were strengthened and all were then killed. Outcome per item:
  - **E1 / req 1 fixed.** `CONTRADICTION_MODEL = "claude-sonnet-5-5"`, `PROMPT_LIMITS["claude-sonnet-5-5"] = 400_000`. `contradiction_checker_for` builds a `ClaudeClient` on that exact ID whatever the review provider (the command is the review client's when it is a Claude client, else `REVIEW_SUMMARIES_CLAUDE` or `claude`); the ID is in the checker fingerprint, so in the rules fingerprint. An over-limit prompt is refused. The test that took the limit from the review client's model now patches the limit of the contradiction model. Tests: `ContradictionModel`, `ModelCheckerLimits`.
  - **E4 / req 2 (finding 1) fixed.** `CaptionIndex.match` matches whole words and returns the covered word indices per caption; a mapping row gains `covered_words` (re-verified by `_reusable_row`, compared by `plan_delta`); a caption is covered only when the union over all quotes and claims holds all its words (`covered_captions`, new `captions_covered` in the report). The uncovered rest blocks: `gaps.partly_covered` and the `uncovered-pending` caveat show its words. Segments gain `words`. Tests: `WordCoverage`, `PerCaption`.
  - **E5 / req 3 (finding 2) fixed.** `finalize`: a final run with no provisional run bound to the same four input hashes reads `unconfirmed` (original verdict kept in `unconfirmed_verdict`, no confirmation); an `unresolved` result bound to the same inputs stays `unresolved` under another final run. `current_review` no longer treats a stored `unconfirmed` final review as current for a provisional run (otherwise it could never get one). `unresolved` stays sticky until an input or the rules change. Tests: `ConfirmationRules`, `Pipeline.test_a_final_run_with_no_provisional_run_is_unconfirmed_*`.
  - **E6 / req 4 (finding 3) fixed.** `confirm_full` compares verdict, coverage, gaps (computed and pending), each claim's status, captions covered, owner-asserted claims and overrides; binding compares only the four input hashes; the final keeps its own `review_inputs_sha256`. Test: `test_agreeing_runs_with_different_model_wording_confirm`.
  - **Req 5 (finding 4) fixed.** `contradicts: true` with any cited item failing verification blocks and names the entry. Test: `ContradictionNeverDropped`.
  - **Req 6 (finding 5) fixed.** The report records `model_coverage.candidates_seen`; `model-coverage-audit` is refused as evidence with none. Tests: `AuditEvidence`, `Pipeline.test_the_candidates_the_audit_saw_are_recorded`.
  - **Req 7 (finding 6) fixed, per the owner's decision.** The review prompt's quote fields take an optional `HH:MM:SS` `timestamp` (the prompt and so the rules fingerprint changed; `PROGRESS_VERSION` is now 6); `_resolve_at` passes it to `resolve_quote`; absent keeps the first occurrence; a quote not verbatim at the cited place does not count. The old test that said a cited timestamp is ignored now says it is checked. Tests: `QuoteTimestamps`.
  - **Req 8 (finding 7) not built, per the owner's decision.** A provisional report carries `limit_note`: "not built: a provisional run does not limit its work to changed claims and touched segments; every claim is reviewed and every caption is mapped again" (None on a final run). Building the limit is a separate ticket. Test: `Caveats`.
  - **Req 9 (finding 8) fixed.** One `uncovered-pending` caveat per undecided range; `uncovered-unmatched` is gone from the caveats (still in `gaps.unmatched`). Test: `Caveats`.
  - **Req 10 (finding 9) fixed.** `norm` strips a leading BOM; hashes stay on the raw bytes. The ledger's `transcript_ref` check uses the normalised text. Test: `WordCoverage`.
  - **Req 11 (finding 10) fixed.** An `asserted-claim-defect` caveat lists `attributed` or `qualifications_preserved` failures the ordinary review found on an owner-asserted claim (not lack of support, not contradictions); the verdict is unchanged. Test: `Caveats`.
  - **Req 12 (finding 11) fixed.** The rules digest covers `summarize.render_chunk`, `summarize.parse_transcript` and the new `_resolve_at`. Test: `ParsingRulesFingerprint`.
  - **E3 / req 13 done.** `scripts/draft_omissions.py <video-dir>` writes a draft `omissions-decided.json` from the stored `gaps.pending` (caption IDs, hashes, caption text; `disposition`, `source`, `rationale`, `date` empty, so `validate_decisions` blocks on each until the owner fills them in). It exits non-zero and writes nothing when the file exists (any content, exclusive create), when `review.md` has no gate block or was made for another transcript. Tests: `tests/test_draft_omissions.py`.
  - **E2 / req 14: no code change.** A bare `Q:` line stays a claim; tests: `BareQuestionLines`, `BareQuestionLinesAreReviewed`.
  - **Req 15 / 17 tests.** NFC of a quote in `CaptionIndex.match` (both directions), a stored mapping row tampered only in `segments` (and only in `covered_words`), a second final run after `unresolved`, agreeing runs with different wording; `queue_state` rejects `provisional pass`, `unconfirmed` and `unresolved` verdicts (`QueueRejectsUnpublishableVerdicts`, unchanged `queue_state.py`).
  - **Req 16 second reader: passed on all three fixtures** (`SecondReader`): the warning in its own caption, sharing a caption with a quoted phrase, and matched by a mid-word fragment each read `fail` with coverage incomplete and the warning text in an `uncovered-pending` caveat and `gaps.content`; none reads `pass`. The manual 4th independent review should repeat it.
  - **Noted for the owner / reviewer:** existing tests changed on purpose: the match return type (word indices, not booleans), the `model-coverage-audit` amendment test (needs `candidates_seen > 0`), the pipeline-limit test (contradiction model, not the review model), the cited-timestamp parser test. `docs/review-summaries.md` was not updated (outside the plan's scope). Next: manual 4th independent review, then `bmad-loop resume 20261130-100848-1517`.
  - **After the 4th independent review (2026-11-30, on 9ebe522, uncommitted).** One HIGH finding fixed: `CaptionIndex.match` no longer falls back to the first whole-word occurrence anywhere when the cited range holds none; it returns no coverage (a quote never covers a caption it does not cite). The sticky-`unresolved` note was reworded (only an input or rules change clears it). `python3 -m unittest discover tests`: 521 run (508 + 13 new), only `test_validate_summaries.RealVideos` fails. Mutation check (temporary worktree, removed; fake `claude` first on PATH, never called): 17 mutations, all killed, including the fix reverted, the MEDIUM and LOW survivors of the 4th review, and the re-run NFC, mid-word start, mid-word end and any-single-word kills on `CaptionIndex.match`. Second reader (report only, provisional and provisional-then-final): all four fixtures, the three earlier ones plus the new cited-mid-word fixture, show the warning as undecided (`gaps.pending`, `uncovered-pending` caveat, `gaps.content`) and read `provisional fail` / `fail`; none reads `pass`. Details in the 3.2 plan's Review Triage Log, entry "2026-11-30 fourth independent review". Story 3.1's state and decisions D1-D4, E1-E6 unchanged.

## Design Notes

- File names are not fixed by the ticket. Ledger: `annotations.json` beside the candidate summary. Decisions: `omissions-decided.json`, as the ticket names it.
- Segment inventory: one segment per timestamped caption line (D1, replacing the 60 s windows), with an ID and hash per caption. Mapping uses section timestamps plus the captions a verified quote matches; a section timestamp alone never counts, and a wide cited range never widens what a quote covers.
- Amendment record (`criterion2-amendment.json`) shape, chosen here: `{recorded_by: owner, recorded_at: <date>, scope: {description, summary_sha256, optional transcript_sha256}, counts: {verdicts, coverage_evidence}}`; it counts only a confirmed final run inside that scope. No amendment is recorded.
- High risk: the second-reader check in the ticket Notes (a redacted fixture result) is a review task, not code.

## Verification

- `python3 -m unittest discover tests`
