---
title: 'Gate: a pending caption in either run blocks pair confirmation'
type: feature
ticket: '6'
created: '2026-12-20'
status: built
baseline_revision: '6332f8efd09d54920dcfc604fa52de5b8882cefe'
route: full
route_source: auto
risk: high
review: thorough
review_source: pinned
lenses_ran: [quick, blind-hunter, edge-case-hunter, verification-gap, intent-alignment]
review_loop_iteration: 0
followup_review_recommended: false
context:
  - _bmad-output/initiative-tran-van-phuc-knowledge-base/tickets/epic-summary-gate-reliability/epic-summary-gate-reliability-retrospective.md
  - _bmad-output/initiative-tran-van-phuc-knowledge-base/tickets/epic-summary-gate-reliability/tickets/story-gate-owner-caption-gap-decisions-hold-when-a-run-maps-eviden-plan.md
warnings: []
deferred: []
blocked_at: ""
blocked_reason: ""
---

<intent-contract>

## Intent

**Traces:** E3-R2; story R1–R8

**Problem:** `confirm_full` compares the two runs' pending ranges for equality only, so two runs that leave the same caption pending agree and the pair reads `confirmed: true` on a `fail` (retrospective F1).

**Approach:** `confirm_full` lists every pending range of either run, with the runs that leave it pending, and does not confirm while that list is non-empty. Verdicts are not touched. Bump the rules version.

## Boundaries & Constraints

**Always:**
- A caption is pending when no live decision settles it and the run's quotes do not cover it (`gaps.pending`, 3.5).
- A gap or `reviewed` decision never settles a model omission, and the reverse (3.4, 3.5).
- The pending list never changes a run's verdict and never enters `unresolved` (R5).
- Synthetic fixtures only; no network or model calls.
- R1 and R2 each have a test that fails when the new check is reverted.

**Never:**
- Change anything outside `scripts/owner_gate.py`, its tests and `docs/review-summaries.md` (plus this plan). `scripts/fidelity.py`, `scripts/queue_state.py`, `scripts/review_summaries.py`, `scripts/draft_omissions.py` stay untouched.
- Change the plain-`pass` rule, the `N accepted omission(s)` wording, release records, `videos/`, transcripts, V-Qfwjo28Zg artifacts, 2.9.
- Change any existing assertion or fixture that the new check makes fail beyond the owner-approved patch (story Notes: the owner decides before any is changed; decided 2026-12-20, decision inbox D-002, option R-A: apply the proposed patch to the seven listed tests; the owner confirmed D-002 on 2026-12-20).
- Change any existing assertion outside the pending-caption rule except the two rules-version pins that R6 moves (R8).

## I/O & Edge-Case Matrix

Pair rows evaluate one summary, transcript and decisions file twice (provisional, then final) with stubbed quotes.

| ID | Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----|----------|--------------|---------------------------|----------------|
| R1, R3 | Shared pending | Same never-decided caption uncovered in both runs | `confirmed: false`; `pending_captions_needed` lists the range with both run names; `unresolved` empty | Blocks |
| R2, R3 | Pending in one run | Uncovered in the provisional run only, then in the final run only | `confirmed: false` both times; range listed with the one run name | Blocks |
| R4 | All settled | Every caption covered or settled in both runs, runs agree | `confirmed: true`; list empty | None |
| R5 | Verdicts | Each case above | Each run's verdict and the `unresolved` list equal those with the check reverted; no `pending_captions_needed` field enters `unresolved`. For R1 and R4 the final verdict is not `unresolved`; in R2 it was already `unresolved` at the baseline (runs differ in `verdict`, `coverage_complete`, `undecided_ranges`) and stays so | None |
| R6 | Old rules version | Result stored under `owner-gate-6` | Not reused by `current_review` or as a delta baseline | None |

</intent-contract>

## Code Map

- `scripts/owner_gate.py`
  - `RULES_VERSION` (:41) -> `owner-gate-7`; it feeds `rules_hash`, and `queue_state` reads it.
  - `pending_captions_needed(*runs)` (new, just above `confirm_full`) and the `confirmed` term plus `pending_captions_needed` key in `confirm_full`'s return: already in the working tree from planning investigation; keep, adjust if review asks.
  - `finalize` (:~1376) -- copy `confirmation["pending_captions_needed"]` to `full_gate["pending_captions_needed"]`, next to `owner_decisions_needed`, so the final result lists it for the owner (R3).
  - `_undecided` (:1246) -- unchanged; equality of pending still reads `undecided_ranges` in `unresolved`.
- `tests/test_gate_quote_drift.py` -- `Case.run_gate/pair`, `NARROW`/`PART`/`WIDE`, `T`, `MIDDLE_GAPS`: reuse for the new pair cases. `test_r18_...` (:350) is the pattern for R6; its pin at :363 moves to `owner-gate-7`.
- `tests/test_gate_reachable.py` -- `test_the_rules_version_is_pinned` pins the version (moves to `owner-gate-7`).
- Read only: `scripts/queue_state.py` (`confirmation.get("confirmed") is not True` already blocks publishing).

## Tasks & Acceptance

**Execution:**
- [x] `tests/test_gate_pending_pair.py` -- new suite: one test per matrix row through `og.apply` pairs (reuse `test_gate_quote_drift.Case`), plus a direct `confirm_full`/`pending_captions_needed` check -- the story's named verification
- [x] `scripts/owner_gate.py` -- keep the new check; add the `finalize` copy; bump `RULES_VERSION` -- R1–R6
- [x] `tests/test_gate_quote_drift.py`, `tests/test_gate_reachable.py` -- move the two version pins to `owner-gate-7` only -- R6
- [x] `docs/review-summaries.md` -- document `pending_captions_needed` and that any pending caption in either run blocks confirmation, next to the `model_omissions_needed` line -- R3
- [x] this plan -- list each existing test the new check fails, with reason and proposed change; save the proposed change as a patch beside this plan and verify the suite passes with it applied; the tests stayed unchanged until the owner decided (D-002), and the next task applied the patch -- R7, story Notes
- [x] `tests/test_gate_reachable.py`, `tests/test_owner_gate.py` -- apply the owner-approved proposed patch (D-002, R-A) to the seven listed tests -- R7
- [x] `tests/test_gate_pending_pair.py` -- R2 tests also check the new term in isolation (3.3's `pending` part of `_undecided` switched off), so they fail when only the pending term of `confirmed` is removed -- R1, R2
- [x] code-review follow-up: F5–F8 patches, F4 rename, F1/D-009 split of `pending_captions_needed` rows with a pinning test -- R3, R5
- [x] owner decisions 2026-12-20: F2 option (a), `finalize` writes `pending_captions_needed(("final", full_gate))` on the `unconfirmed` and carried-`unresolved` paths; F3 option (a), the `--new-pair` `supersedes` record carries `pending_captions_needed`; docs, docstrings and three tests -- R3

**Acceptance Criteria:**
- E3-R2: WHEN `tests/test_gate_pending_pair.py` runs offline, the system shall pass every test.
- R1, R2: WHEN the new check is reverted, `tests/test_gate_pending_pair.py` shall fail its R1 and R2 tests.
- R7: the plan shall list each existing assertion the build changes or the new check fails, with the reason; the owner reads it.
- R8: WHEN the full suite runs, the only failing tests shall be those listed under R7 and failures that predate the baseline.

## Implementation Notes

First run 2026-12-20 on `story-3.6` (committed as `e533c29`). At that point the full suite ran 763 tests (11 new) with 8 failures: the 7 listed below and the baseline failure `test_weekly_sync.SecretsTest.test_workflow_scopes_key_and_forbids_claude_and_raw_check` (decision inbox D-003). Final state after the resume (`dcc0dd7`): 764 tests (12 new), 1 failure, the baseline one. After the code-review follow-up: 765 tests (13 new in `tests/test_gate_pending_pair.py`), same single baseline failure. After the owner's F2/F3 decisions: 768 tests (16 in `tests/test_gate_pending_pair.py`), same single baseline failure.

**Changes made**

- `scripts/owner_gate.py`: `RULES_VERSION` `owner-gate-6` -> `owner-gate-7`; `finalize` copies `confirmation["pending_captions_needed"]` to `full_gate["pending_captions_needed"]`; `confirm_full` docstring names the third list. `pending_captions_needed` and the `confirmed` term were already in the tree from planning and are kept as they were.
- Existing assertions changed for R6: `test_gate_reachable.test_the_rules_version_is_pinned` (both lines) and `test_gate_quote_drift.test_r18_...` `rules_version` pin, `owner-gate-6` -> `owner-gate-7`. The seven tests in the R7 table below were changed later, after the owner's decision (see "Resume 2026-12-20"). Nothing else in an existing suite was changed.
- `docs/review-summaries.md`: one bullet on `pending_captions_needed` after the `model_omissions_needed` line.

**Existing tests the new check failed (R7; changed after the owner's decision D-002, R-A)**

Each asserts `confirmed: true` on a pair whose two runs leave the same captions pending, which is exactly the F1 behaviour this story removes. None is about pending captions; in six of them the pending captions are an accident of the `Confirmation.ALL` quote spec, which quotes three of the five captions of `T` (`00:00:30` and `00:02:00` stay pending).

| Test | Why it fails now | Proposed change |
|------|------------------|-----------------|
| `test_gate_reachable.Confirmation.test_same_outcomes_with_different_quote_choices_confirm_and_are_reported` | Both runs leave `00:02:00-00:02:01` pending. | Fixture: `c002` also quotes `("00:02:00", "mười một")` in both specs. Assertions unchanged. |
| `test_gate_reachable.Confirmation.test_every_outcome_field_makes_a_disagreement_unresolved` | Its baseline `confirmed` (first assertion) runs on `ALL`/`ALL`, two shared pending ranges. | Fixture: use the new `Confirmation.COVERED` spec (every caption quoted). Assertions unchanged. |
| `test_gate_reachable.Confirmation.test_a_minor_concern_difference_is_not_an_outcome_difference` | `ALL`/`ALL` pair, shared pending. | Fixture: `COVERED`. |
| `test_gate_reachable.Confirmation.test_a_fresh_pair_clears_unresolved_and_keeps_the_old_result_on_record` | Fresh pair over `ALL` rows, shared pending. | Fixture: `COVERED` rows. |
| `test_gate_reachable.RulesHashConfirmation.test_a_pair_under_equal_rules_still_confirms` | `ALL` pair, shared pending. | Fixture: `Confirmation.COVERED`. |
| `test_gate_reachable.MutationGaps.test_conflicts_to_add_and_changed_evidence_ranges_are_undecided` | Its baseline `confirmed` runs on an `ALL` pair. | Fixture: `Confirmation.COVERED`. |
| `test_owner_gate.CitedOccurrence.test_neither_the_provisional_nor_the_confirmed_final_run_reads_pass` | It encodes F1 itself: both runs leave `00:04:00-00:04:01` pending, verdict `fail`, and it asserts the pair confirms. | Assertion: `assertTrue(...confirmed)` -> `assertFalse`, plus `pending_captions_needed == [{"range": "00:04:00-00:04:01", "pending_in": ["provisional", "final"]}]`. Verdict and pending assertions unchanged. |

`COVERED = {"c001": ("pass", [("00:00:10", "một hai ba")]), "c002": ("pass", [("00:00:20-00:00:30", "bốn năm sáu bảy tám chín"), ("00:02:00", "mười một")]), "c003": ("pass", [("00:03:00", "mười hai")])}` (a `c003` quote at `00:02:00` does not cover it: outside its section window). `ALL` itself is not changed, because other tests (version pin, single-run owner list, release paths) rely on it.

The proposed change is saved as `story-gate-a-pending-caption-in-either-run-blocks-pair-confirmatio-proposed-test-changes.patch` beside this plan (paths `a/tests/...`, against this branch, so it already contains the `owner-gate-7` pin as context). With it applied, the full suite ran 763 tests with only the baseline `test_weekly_sync` failure; the tests were then restored to their committed text.

**Revert check** (scratch copy of `scripts/` and `tests/`, `test_gate_pending_pair.py` run):

- Full revert to the baseline `confirm_full`/`finalize` (no pending list, no `confirmed` term): R1 tests, both R2 tests, both R4 tests and the direct `confirm_full` test fail (13 failures/errors).
- Only the `and not pending` term removed: both R1 tests and the direct `confirm_full` test fail; the R2 tests pass. Reason: runs that disagree on what is pending also differ in `_undecided` (`gaps.pending` is part of it), so the 3.3 rule already reads `undecided_ranges` (plus `verdict` and `coverage_complete`) as unresolved and the pair does not confirm with or without the new term. The R2 tests still catch the full revert through the `pending_captions_needed` listing (R3). There is no R2 input where the new term alone decides `confirmed`.

**Resume 2026-12-20 (owner decision D-002 resolved, R-A)**

- Proposed patch applied with `patch -p1` (dry run clean first) to `tests/test_gate_reachable.py` (six tests: `COVERED` fixture or the extra `c002` quote) and `tests/test_owner_gate.py` (`CitedOccurrence...`: `assertFalse(confirmed)` plus the `pending_captions_needed` assertion). These are the seven tests in the table above, for the reasons given there. Nothing else in an existing suite was changed beyond the two R6 version pins.
- R2 strengthened: both R2 tests now also run `assert_pending_alone_blocks`. It takes a real NARROW/PART pair (both leave `LAST` pending), clears `LAST` from one run only, and switches off the `pending` part of `_undecided` (`undecided_without_pending`), so `unresolved`, `owner_decisions_needed` and `model_omissions_needed` are empty and only the new term can block. It asserts `confirmed: false` with `LAST` listed for the one run, then clears the other run as a control and asserts the pair confirms. No R2 input through `og.apply` alone isolates the term (see the revert check above), so the 3.3 rule is switched off in the test, not in the code.
- Revert check repeated (owner_gate loaded in memory with only `and not pending` removed; nothing on disk changed): 7 failures. Both R2 tests fail on their "pending check alone" subtest, plus the R1 tests (4 subtests or tests) and the direct `confirm_full` test.
- Full suite: 763 tests, one failure: the baseline `test_weekly_sync...test_workflow_scopes_key_and_forbids_claude_and_raw_check` (D-003, open, not touched). `scan_secrets.py bootstrap` and `repository` clean.

**Choices within the plan**

- R5 "final verdict is not `unresolved`" holds for R1 and R4. For R2 the final verdict was already `unresolved` at the baseline (`verdict`, `coverage_complete`, `undecided_ranges` differ), and stays so; the R5 test checks that each run's verdict and the `unresolved` list equal those with the check switched off (`pending_captions_needed` patched to return `[]`), and that no `pending_captions_needed` field enters `unresolved`.
- A pair with no decisions file and no ledger is not gated at all (`apply` returns `None`), so the "never decided" fixtures record one decision over a caption every quote covers (`00:00:10-00:00:11`) or over the other two middle captions.

## Plan Change Log

- 2026-12-20, owner decision D-002 resolved (R-A): the proposed patch was applied to the seven existing tests listed under Implementation Notes, with the reasons given there. The **Never** boundary on changing them now reads "beyond the owner-approved patch". Two tasks added: apply the patch, and strengthen the R2 tests.
- 2026-12-20: matrix row R5 corrected. "Final verdict is not `unresolved`" holds for R1 and R4 only; in R2 the final verdict was already `unresolved` at the baseline. The row now states what the R5 test checks: verdicts and the `unresolved` list match the reverted check.
- 2026-12-20: R2 tests strengthened at the owner's request (see Implementation Notes, resume).
- 2026-12-20, code-review follow-up (owner-approved): applied the thorough review's patch items F5–F8 (the R5 test asserts `confirmed` for the R1 case; docs sentence on which pending ranges `draft_omissions.py` drafts; this plan's stale text; a note on the proposed patch file that it was applied), renamed the F4 test (body unchanged), and fixed F1/D-009 (`pending_captions_needed` splits rows at every boundary of either run; Design Notes updated; new test `Direct.test_touching_captions_merged_differently_are_split_so_each_row_names_every_run_that_leaves_it_pending`, which fails with the old exact-string grouping). F2 and F3 (owner decisions) were not done. Verification: full suite 765 tests, only the D-003 baseline failure; the story suite 13/13; revert check with only the `and not pending` term removed now also fails the R5 test (8 failures); `scan_secrets.py bootstrap` and `repository` clean; `lint_decisions.py` clean; the boundary `git status` (including `.github/`) is empty.
- 2026-12-20, owner decisions: (1) the owner CONFIRMED D-002, so the seven existing-test changes in the proposed-test-changes patch are owner-approved (recorded in decision inbox D-002; this settles review finding F9). (2) F2, option (a): `finalize` now writes `pending_captions_needed(("final", full_gate))` on the `unconfirmed` path and on the path that carries an earlier `unresolved`, matching `owner_decisions_needed`, so a final result always has the key; `finalize` docstring and `docs/review-summaries.md` updated; new tests `FinalWithoutPair.test_an_unconfirmed_final_result_lists_its_own_pending_captions` and `...test_a_final_result_carrying_an_earlier_unresolved_lists_its_own_pending_captions`. (3) F3, option (a): the `--new-pair` `supersedes` record now holds `"pending_captions_needed": previous_gate.get("pending_captions_needed") or []`; `apply` docstring and docs updated; new test `Supersedes.test_the_supersedes_record_keeps_the_old_pending_captions` (also checks an older stored result without the key gives `[]`). All three new tests fail (KeyError) with `owner_gate` loaded from the previous commit and pass now. `confirmed`, verdicts and `RULES_VERSION` are unchanged. Verification: full suite 768 tests, only the D-003 baseline failure; the story suite 16/16; `scan_secrets.py bootstrap` and `repository` clean; `lint_decisions.py` clean.

## Review Triage Log

### 2026-12-20 — Review pass
- verdicts: 7 findings — high 0, medium 1, low 6, false 0, maybe-false 0
- findings:
  - `[medium]` `[patch]` Two existing tests (`test_gate_reachable.Confirmation.test_a_failing_claim_goes_on_the_owner_list_and_the_result_does_not_confirm` and `...test_finalize_lists_the_claims_and_never_confirms_with_a_non_empty_list`) were the only checks of the `not needed` term. They build on `Confirmation.ALL`, which leaves captions pending, so their `assertFalse(confirmed)` now holds even without that term. — Patched without touching those tests (owner-scoped): added `Direct.test_a_failing_claim_still_stops_confirmation_when_nothing_is_pending` to `tests/test_gate_pending_pair.py`. Revert check with only `not needed` removed: that test fails (1 failure).
  - `[low]` `[reject]` `pending_captions_needed` groups by exact range string. When two runs merge touching captions into different gap shapes, one caption can appear in two rows, each naming one run. — Real, but captions are `[at, at+1)`, so this needs captions exactly 1 s apart plus a partial quote. Confirmation is still blocked, so R1 and R2 hold. String comparison is the plan's Design Note choice, matching `_undecided`. The fix, overlap-based grouping, adds logic. Named under residual risks.
  - `[low]` `[reject]` `decisions/inbox.md` is outside the plan's file boundary, and its format is off: D-002 has a `Resolution` field the README does not define, `Default taken: A` while option B was applied, and Status `open`. — The boundary part does not hold: the **Never** boundary covers story code, the orchestration README requires workers to append to the inbox, and the owner asked for D-002 to be marked resolved there. `Default taken` records what the worker took at the time, which was correct. The Status and field choice is the linter-enum gap, logged as D-007 for the owner. Lint passes.
  - `[low]` `[reject]` The plan contradicts itself: stale `blocked_*` frontmatter, a stale Auto Run Result, "Changes made" says R6 only, and the `git status` boundary check is not run. — A plan-file finding that names no code defect. The stale parts were still updated during finalization: `blocked_*` cleared, Changes made corrected, Auto Run Result rewritten. The boundary was checked by file diff against the baseline (Auto Run Result).
  - `[low]` `[reject]` `test_owner_gate.CitedOccurrence.test_neither_the_provisional_nor_the_confirmed_final_run_reads_pass` now asserts the pair does not confirm, so its name no longer fits. — Renaming goes beyond the patch the owner approved for the seven tests. Reported to the owner as a suggested rename.
  - `[low]` `[patch]` The `finalize` docstring still says only `owner_decisions_needed` stops confirmation. — Docstring now names `pending_captions_needed` and the open model omissions.
  - `[low]` `[reject]` A fresh pair's `supersedes` record does not carry the old result's `pending_captions_needed`. — The superseded result stays recoverable through `review_sha256` and git history. Adding a key changes the record shape beyond the plan, and such a pair usually also differs in `undecided_ranges`. (Later applied as review finding F3, option (a), by owner decision 2026-12-20.)

## Design Notes

- The pending list is a separate output, like `owner_decisions_needed`, not an `unresolved` field: `finalize` turns any `unresolved` entry into the `unresolved` verdict, which R5 forbids.
- Shape: `[{"range": "HH:MM:SS-HH:MM:SS", "pending_in": ["provisional", "final"]}]`, sorted by range. Originally ranges were compared as strings, as `_undecided` does. Since the code-review follow-up (D-009, option a) the rows are split at every range boundary of either run, and adjacent pieces with the same runs are joined, so each row is a maximal range whose `pending_in` holds for every caption in it. Touching captions (1 s apart) that the two runs merge into differently shaped gaps no longer show one caption in two rows. A range string that does not parse keeps an exact-string row. `_undecided` still compares strings (3.3, unchanged), and `confirmed` is unchanged.

## Verification

**Commands:**
- `python3 -m unittest discover -s tests -p 'test_gate_pending_pair.py' -v` -- expected: all pass
- `python3 -m unittest discover -s tests` -- expected (patch applied): all pass. At the time of the build only `test_weekly_sync...test_workflow_scopes_key_and_forbids_claude_and_raw_check` failed (baseline failure, D-003, since fixed by #22); on 2026-12-21 the suite runs 787 tests, OK
- `git status --short videos/ scripts/fidelity.py scripts/queue_state.py scripts/review_summaries.py scripts/draft_omissions.py` -- expected: empty. Not run in the first two sessions (denied there; see Auto Run Result for the substitute check); run in the code-review follow-up

## Auto Run Result

Status: built

**Summary.** `confirm_full` lists every caption either run leaves pending (`pending_captions_needed`, with the runs that leave it pending). The pair does not confirm while that list is non-empty, and `finalize` copies the list to the final result. Verdicts are unchanged. `RULES_VERSION` is `owner-gate-7`. This closes retrospective F1: a pair that shares a pending caption no longer reads `confirmed: true` on a `fail`. Current suite count (2026-12-21, on this branch): 787 tests, OK, including the 16 in `tests/test_gate_pending_pair.py`; the 768 counted at the end of the 3.6 build, with the D-003 baseline failure, predates #22 and later suite growth.

**History.** First run 2026-12-20: implemented and verified, then stopped as blocked on owner decision D-002 (7 existing tests) before review. Resumed 2026-12-20 after the owner resolved D-002 (R-A: apply the proposed patch). The patch was applied, the R2 tests strengthened, the R5 matrix row fixed, D-002 marked resolved, and the review run.

**Files changed (since baseline `6332f8e`)**
- `scripts/owner_gate.py`: `pending_captions_needed`; the pending term in `confirm_full`'s `confirmed`, plus the new key; the `finalize` copy (and, since F2, the final run's own list on the `unconfirmed` and carried-`unresolved` paths); the `pending_captions_needed` entry in the `supersedes` record (F3); `RULES_VERSION` bump; `confirm_full`, `finalize` and `apply` docstrings.
- `tests/test_gate_pending_pair.py` (new, 16 tests since the F2/F3 follow-up): R1–R6 pair cases, isolation checks for R2 and for the owner-decision term, direct checks, F2 and F3 checks.
- `tests/test_gate_reachable.py`: the version pin (R6), plus six tests changed by the owner-approved patch (`COVERED` fixture or the extra `c002` quote; reasons in the R7 table).
- `tests/test_owner_gate.py`: `CitedOccurrence...` now asserts the pair does not confirm and lists `00:04:00-00:04:01` (owner-approved patch).
- `tests/test_gate_quote_drift.py`: the R18 version pin (R6).
- `docs/review-summaries.md`: one bullet on `pending_captions_needed`.
- `decisions/inbox.md`: D-002 marked resolved; D-007 added (the inbox Status enum has no resolved state).
- This plan, and the proposed patch file beside it (kept as the record of what the owner approved).

**Review (quick lens, 7 findings).**
- Patched (2):
  - medium: the owner-decision term had lost its only isolating tests. A new test in the story suite covers it.
  - low: the `finalize` docstring.
- Deferred: none.
- Rejected (5), reasons in the triage log:
  - pending range grouping by exact string (low, residual risk);
  - inbox outside the boundary and its format (low; boundary does not apply, Status gap logged as D-007);
  - plan self-contradictions (plan-only; the stale parts were also corrected);
  - stale test name (low, owner-scoped);
  - `supersedes` record missing the new list (low).

**Follow-up review recommended:** false. Patched counts by verdict: high 0, medium 1, low 1.

**Verification (2026-12-20, after the review patches)**
- `python3 -m unittest discover -s tests -p 'test_gate_pending_pair.py'`: 12/12 pass.
- `python3 -m unittest discover -s tests`: 764 tests, 1 failure. That failure is `test_weekly_sync.SecretsTest.test_workflow_scopes_key_and_forbids_claude_and_raw_check`, which already failed at the baseline (D-003, open, not touched). R8 holds.
- Revert checks: `owner_gate` loaded in memory with one term removed; nothing on disk changed.
  - Only `and not pending` removed: 7 failures, including both R2 tests ("pending check alone") and the R1 tests.
  - Only `not needed` removed: the new owner-decision test fails.
- `python3 scripts/scan_secrets.py bootstrap` and `repository`: clean. Repository mode scanned commit `e533c29`, the tree before this resume's commit.
- `python3 scripts/lint_decisions.py decisions/inbox.md`: clean.
- Boundary check: `git status` and `git diff` are denied by this session's permissions. Instead, the review diff was built with Python `difflib` against two baseline checkouts, the main checkout and `flow-watchdog-result`. Both gave identical hunks, and they match the plan exactly. `scripts/fidelity.py`, `scripts/queue_state.py`, `scripts/review_summaries.py`, `scripts/draft_omissions.py` and `tests/test_weekly_sync.py` are unchanged; `.github/workflows/` was not touched. `videos/` was not diffed, but no file under it was edited.

**Residual risks**
- ~~`pending_captions_needed` groups by exact range string.~~ Fixed in the code-review follow-up (D-009): rows are split at every boundary of either run.
- The R2 isolation check switches off the `pending` part of `_undecided` in the test. No real pair isolates the new term, because 3.3 already blocks every R2 pair.
- For the owner:
  - ~~a suggested rename of `test_owner_gate...test_neither_the_provisional_nor_the_confirmed_final_run_reads_pass`~~ done in the code-review follow-up (now `test_neither_run_reads_pass_and_a_caption_pending_in_both_blocks_confirmation`, body unchanged);
  - two existing failing-claim tests in `test_gate_reachable` now also pass through the pending term (covered by the new test; left unchanged as owner-scoped);
  - D-003 is still open;
  - D-007 (inbox Status enum).
- The build session ran one quick review lens. The thorough follow-up review (four lenses) is in `story-gate-a-pending-caption-in-either-run-blocks-pair-confirmatio-code-review.md`; its patch items, F1 (D-009) and F4 were applied in the code-review follow-up. F2 and F3 were resolved with option (a) by owner decision 2026-12-20, and F9 is settled by the owner's confirmation of D-002 the same day.
