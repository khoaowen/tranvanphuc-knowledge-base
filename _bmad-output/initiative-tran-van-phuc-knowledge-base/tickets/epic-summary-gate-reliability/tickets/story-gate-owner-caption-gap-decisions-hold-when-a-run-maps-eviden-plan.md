---
title: 'Gate: owner caption-gap decisions hold when a run maps evidence quotes differently'
type: feature
ticket: '5'
created: '2026-12-16'
status: built
baseline_revision: '67bd787f27149d169f70000132e938f9100ac131'
route: full
route_source: auto
risk: high
review: quick
review_source: pinned
lenses_ran: [quick]
review_loop_iteration: 0
context:
  - _bmad-output/initiative-tran-van-phuc-knowledge-base/tickets/epic-summary-gate-reliability/arch-epic-summary-gate-reliability/arch-epic-summary-gate-reliability.md
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Traces:** E3-R2; story R1–R22

**Problem:** A caption-gap decision only applies where the current run's quotes leave a gap, so another run over the same summary finds new pending captions and a different accepted count, and the pair cannot confirm. A wider quote also clears a `to-add` (gap or model omission) on an unedited summary.

**Approach:** Add a `reviewed` disposition bound to the summary SHA-256 and caption hashes, bind both kinds of `to-add` to the summary SHA-256, and compute decision-derived outputs from decision ranges instead of gap intersections. The draft helper prints blank `reviewed` entries for undecided captions.

## Boundaries & Constraints

**Always:**
- Gap/`reviewed` entries never settle a model omission; model entries never settle a gap.
- Fail closed: a caption that is neither settled by a live decision nor covered by the run blocks.
- Synthetic fixtures only, no network or model access.
- Each of R2, R3, R4, R9, R20 has a test that fails when its check is reverted.

**Never:**
- Change anything outside `scripts/owner_gate.py`, `scripts/draft_omissions.py`, their tests and `docs/review-summaries.md` (plus this plan). That leaves `fidelity.py`, `queue_state.py`, `review_summaries.py` untouched.
- Change the `N accepted omission(s)` wording or the plain-`pass` rule.
- Touch `videos/`, transcripts, V-Qfwjo28Zg artifacts or decisions, or 2.9; run a paid or real gate; write a release record; publish.
- Convert or treat `accepted-omitted` as `reviewed`; fill in a disposition, rationale or date for the owner.

## I/O & Edge-Case Matrix

Pair rows evaluate the same summary, transcript and decisions twice with different stubbed quotes.

| ID | Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----|----------|--------------|---------------------------|----------------|
| R1, R12, R15 | All settled | Different quotes | Same verdict and count; pair confirms | None |
| R2 | Summary edited | `reviewed`, other hash, caption uncovered | Not applied; caption pending | Blocks |
| R3 | Caption edited | Any gap decision, caption hash differs, any quotes | Changed evidence | Blocks |
| R4 | Never decided | Caption uncovered in either run | Pending; pair does not confirm | Blocks |
| R5 | Overlap | `reviewed` over a live `to-add`, range fully covered | Conflict | Blocks |
| R6 | Malformed | `reviewed` with missing or non-hex `summary_sha256` | No result | `OwnerGateError` naming the entry |
| R7, R8 | Draft | Partly decided transcript | Entries for undecided captions only; owner fields empty; file untouched | None |
| R9 | Gap to-add | Same hash; narrow then wide quote | Blocks both times | Blocks |
| R10 | Gap to-add, edited | Other hash | Uncovered: pending. Fully covered: no block | By coverage |
| R11, R22 | Unbound to-add | Gap or model `to-add`, no hash | Blocks at full coverage | Blocks until replaced |
| R13 | Gap boundaries move | Same decisions, different gaps | Identical decided, to-add, conflict, changed-evidence ranges | None |
| R14 | Full coverage | Live accepting decision, all captions quoted | `pass with N accepted omission(s)` | None |
| R16, R17, R18 | Compatibility | Existing-shape file; result stored under old rules | Loads unedited as `accepted-omitted`; stored result not reused | None |
| R20 | Model to-add | Same hash; narrow then wide quote | Blocks both times | Blocks |
| R21 | Model to-add, edited | Other hash | 3.4 passing-claims coverage rule decides | By coverage |

</frozen-after-approval>

## Code Map

- `scripts/owner_gate.py`
  - `RULES_VERSION` (:41) -> `owner-gate-6`; `queue_state` reads the constant.
  - `DISPOSITIONS` (:50) gains `reviewed`; `MODEL_DISPOSITIONS` does not.
  - `validate_decisions` (:734) -- entry validation and `evidence_current`; add `summary_sha256` shape checks here.
  - `reconcile` (:824) -- today loops over gaps and intersects decisions; the main rewrite (AD-1, AD-2, AD-3). Needs the run's summary SHA.
  - `reconcile_model_omissions` (:957), `state` at :973-975 -- add the summary-SHA condition before `resolved`.
  - `evaluate` (:1535) -- `summary_sha` already computed at :1551; accepted count at :1617 reads `recon["accepted_ranges"]`.
  - `_undecided` (:1216), `_caveats` (:1504), `_has_coverage_evidence` (:1378) -- consumers of the recon keys; keep key shapes.
- `scripts/draft_omissions.py` -- `draft_model` is the pattern for a print-only mode; `group_ranges` spans across decided captions, so it cannot group `reviewed` drafts.
- `tests/test_owner_gate.py` -- `Case`, `decision`, `seg_hashes` helpers to reuse; `test_later_covered_gap_leaves_unused_decision_that_does_not_block` asserts the old to-add behaviour.
- `tests/test_gate_model_omissions.py` -- `to-add` resolution tests (:191-280, :487) assume an unbound to-add clears on coverage.
- `tests/test_gate_reachable.py`, `tests/test_draft_omissions.py` -- existing suites; 687 tests pass at planning time.
- `scripts/queue_state.py:26` -- `QUALIFIED` regex the verdict must keep matching. Read only.

## Tasks & Acceptance

**Execution:**
- [x] `tests/test_gate_quote_drift.py` -- tracer: two-quote pair harness with the R1/R15 case failing first, then one test per matrix row for gate behaviour -- the story's named verify file
- [x] `scripts/owner_gate.py` -- `reviewed` disposition and validation; rewrite `reconcile` over decision ranges; bind gap and model `to-add` to the summary SHA; blocking includes conflicts and binding to-adds; bump rules version -- AD-1..AD-3
- [x] `tests/test_owner_gate.py`, `tests/test_gate_reachable.py`, `tests/test_gate_model_omissions.py` -- move only assertions that AD-1/AD-2 change (bind resolving to-adds to a different summary hash); list each changed assertion in Implementation Notes -- no silent weakening
- [x] `scripts/draft_omissions.py`, `tests/test_draft_omissions.py` -- `--reviewed <video-dir>` mode; prefill `summary_sha256` in existing gap and model drafts so an owner can record a working `to-add` -- R7, R8
- [x] `docs/review-summaries.md` -- how to record and read `reviewed`, the summary binding of both `to-add`s, what to do after a summary edit -- R19

**Acceptance Criteria:**
- E3-R2: WHEN `tests/test_gate_quote_drift.py` and the full unittest suite run offline, the system shall pass every test.
- R2, R3, R4, R9, R20: WHEN any one of these checks is reverted, the suite shall fail at least one named test.
- R19: the documentation shall describe recording and reading a `reviewed` decision; the owner accepts it by reading.

## Implementation Notes

Implemented 2026-12-16 on `chore/3-5-quote-drift-ticket`, uncommitted. 687 tests before, 731 after (incl. one added for a review patch), all passing offline.

**Existing assertions and fixtures changed** (nothing else in the three suites moved):

- AD-2, `test_owner_gate`: `test_decided_gaps_show_their_content`, caveat range `00:02:10-00:02:12` -> `00:02:00-00:04:00` (the decision range).
- AD-2, `test_gate_reachable`: `test_a_confirmed_qualified_result_with_a_matching_release_is_publishable`, `2 accepted omissions` -> `1 accepted omission` (one decision range over two gaps).
- AD-2, `test_gate_model_omissions`: `test_an_accepted_omission_qualifies_even_without_an_accepted_gap`, `3` -> `2 accepted omissions`; `test_a_resolved_to_add_is_not_an_accepted_omission`, `2 accepted omissions` -> `1 accepted omission`.
- AD-1, fixture only (the `to-add` is recorded against another summary hash, `"0" * 64`): `test_owner_gate.test_later_covered_gap_leaves_unused_decision_that_does_not_block` (to-add subtest); in `test_gate_model_omissions` every `to-add` over `00:00:10-00:00:21`, plus the one in `test_a_stale_to_add_is_never_resolved`. This includes the tests that expect "still blocks", so they keep exercising the coverage rule and do not pass on the binding alone.
- Version pin: `test_gate_reachable.test_the_rules_version_is_pinned`, `owner-gate-5` -> `owner-gate-6`.

**Revert check** (each check disabled alone in a scratch copy, `test_gate_quote_drift.py` run): R2 fails `test_r2_a_review_of_another_summary_is_not_applied`; R3 fails `test_r3_a_changed_caption_blocks_whatever_the_disposition_and_the_quotes`; R4 fails `test_r4_a_never_decided_caption_uncovered_in_a_run_is_pending`; R9 fails `test_r9_blocks_with_a_narrow_and_with_a_wide_quote`; R20 fails `test_r20_blocks_with_a_narrow_and_with_a_wide_quote`.

**Choices within the plan**

- New recon keys: `not_applied` (reviewed against another summary) and `to_add_released`, each with a caveat. `decided` rows carry `disposition` and include `reviewed`.
- `covered_without_mapping` stays a gap intersection: it is informational and says that this run has no mapping there.
- `_has_coverage_evidence("omissions-decided.json")` ignores `unused_decisions`. `decided` now lists decisions no gap used, and without this a full-coverage run would newly count as decision evidence for criterion 2.
- A `to-add` with a present but malformed `summary_sha256` is an `OwnerGateError`; otherwise a typo would read as "summary changed" and release it.
- `--reviewed` excludes captions under gap entries only. A model-omission entry never settles a gap, so excluding its captions would leave them pending with no draft.
- R4's pair case is "uncovered in one run, covered in the other". Two runs that leave the same caption pending agree on a `fail` and still read `confirmed: true`, as on main (3.3's agreement rule). A stricter `confirm_full` (no confirmation while either run has a pending caption) was tried in a scratch copy and not kept: it fails 9 existing tests outside AD-1/AD-2. Open for the owner.

## Plan Change Log

## Review Triage Log

- R4, both runs leave the same caption pending and the pair reads `confirmed: true` — `medium`, defer: reproduced by reading `confirm_full`, which is unchanged from main; the result is a `fail` with incomplete coverage, so it is not publishable. Matching the matrix row in that case fails 9 existing tests outside AD-1/AD-2. Not written to `deferred-work.md`, which is outside the scope exception; raised to the owner instead.
- Docs equated N with the number of `gaps.accepted_ranges` — `low`, patch: `evaluate` merges gap and model accepted ranges for N. Sentence corrected.
- `--reviewed` silently left out captions under a released `to-add` or a `covered` entry — `medium`, patch: both settle nothing, so their captions can be pending, and a hand-written `reviewed` over them conflicts. Both are now named on stderr, with a test and docs.

## Design Notes

- **Settled set** = merged ranges of live, unconflicted `accepted-omitted`, `summarised-by` and summary-matching `reviewed` entries. `pending = gaps - settled`. Only `pending` and informational fields (`unmatched`, `unused_decisions`) may depend on the run's gaps.
- **Live** = caption hashes current and, for `reviewed`, summary hash equal. A `to-add` stays live after a summary edit (so it still conflicts with an overlapping acceptance) but stops blocking by itself: it is listed separately as released, and its uncovered captions are pending. `to_add` lists only blocking ones, at full decision range.
- **Accepting** (counts in N, forces a qualified verdict) = `accepted-omitted` and `reviewed`. `summarised-by` stays non-accepting.
- **Drafting after a summary edit:** R7 says "outside every existing decision", so stale `reviewed` entries still exclude their captions. The helper names them on stderr and tells the owner to delete them and rerun. No carry-over of untouched ranges.
- **Draft ranges** break at every decided caption and at 300 s. The helper prints JSON and writes no file, like `--model-omissions`.
- **Known limit of AD-1 as decided:** any byte change to the summary, even an unrelated one, returns a `to-add` to the coverage rule.

## Verification

**Commands:**
- `python3 -m unittest discover -s tests -p 'test_gate_quote_drift.py' -v` -- expected: all pass
- `python3 -m unittest discover -s tests` -- expected: all pass (687 existing plus new)
- `git status --short videos/ scripts/fidelity.py scripts/queue_state.py scripts/review_summaries.py` -- expected: empty

**Manual checks (if no CLI):**
- Owner reads the `reviewed` section of `docs/review-summaries.md` (R19).
