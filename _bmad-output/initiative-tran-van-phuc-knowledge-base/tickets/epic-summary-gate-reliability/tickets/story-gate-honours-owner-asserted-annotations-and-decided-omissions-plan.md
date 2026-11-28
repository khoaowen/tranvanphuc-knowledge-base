---
title: 'Gate honours owner-asserted annotations and decided omissions'
type: feature
ticket: 1
created: '2026-11-27'
status: built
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
- Ledger `annotations.json`: entries `{id, anchor, occurrence (1-based, required when the anchor repeats), rationale{basis,text}, approval{approved_by: owner, approved_at}, transcript_ref}`; bound to summary and transcript SHA-256. Decisions `omissions-decided.json`: `{id, range, disposition, source, rationale, date, evidence.segments{id: sha256}}`.
- Segments are 60 s windows aligned to 0; a segment is covered when a verified, in-section-window evidence range overlaps it. Ranges are half-open.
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

## Design Notes

- File names are not fixed by the ticket. Ledger: `annotations.json` beside the candidate summary. Decisions: `omissions-decided.json`, as the ticket names it.
- Segment inventory: fixed windows over timestamped caption lines, with a hash per window. Mapping uses section timestamps plus `resolve_quote` ranges; a section timestamp alone never counts.
- High risk: the second-reader check in the ticket Notes (a redacted fixture result) is a review task, not code.

## Verification

- `python3 -m unittest discover tests`
