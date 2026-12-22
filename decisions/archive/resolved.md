# Decision archive

Resolved entries moved from [the inbox](../inbox.md). Format: [docs/orchestration/decisions/README.md](../../docs/orchestration/decisions/README.md).

## D-002 | story-3.6 | 2026-12-20 07:16
- **Question:** The stricter pair rule fails 7 existing tests (6 in `tests/test_gate_reachable.py`, 1 in `tests/test_owner_gate.py`; the 3.5 plan counted 9). Each asserts `confirmed: true` on a pair that leaves a caption pending in both runs. The story Notes say "the build lists each one and the owner decides before any is changed", but the run must not wait for a human.
- **Options:** A) Leave the 7 tests unchanged, list each with reason and proposed change in the plan, save a verified proposed patch, commit the rest and stop the story as blocked on the owner decision. B) Apply the proposed fixture and assertion changes and finish the story. C) Drop the new check so the suite stays green.
- **Default taken:** A (the decision is reserved to the owner in the ticket; B would take it for them and C would drop R1/R2)
- **Severity:** CRITICAL
- **Reversible:** yes
- **Blast radius:** tests/test_gate_reachable.py, tests/test_owner_gate.py, scripts/owner_gate.py; story 3.6 cannot reach built until the owner decides
- **Branch/worktree:** story-3.6
- **Status:** open (RESOLVED 2026-12-20 by the owner; see Resolution. `open` only because the inbox enum has no resolved state, D-007)
- **Resolution:** Owner approved R-A: apply the proposed test-changes patch to the seven listed tests (option B above), with every changed test and its reason listed in the plan. Applied on story-3.6. The full suite then fails only the D-003 baseline test. The story resumed to review. CONFIRMED by the owner on 2026-12-20: the seven existing-test changes in the proposed-test-changes patch are approved (this settles code review finding F9).

## D-003 | story-3.6 | 2026-12-20 07:16
- **Question:** `test_weekly_sync.SecretsTest.test_workflow_scopes_key_and_forbids_claude_and_raw_check` fails at the baseline: commit e6f6a27 added `.github/workflows/lint-decisions.yml` without updating the workflow list the test pins. Should 3.6 fix it?
- **Options:** A) Leave it and report it as a failure that predates the baseline. B) Add `lint-decisions.yml` to the test's expected list in this story.
- **Default taken:** A (outside 3.6's scope exception, and workflow-related changes need owner review)
- **Severity:** HIGH
- **Reversible:** yes
- **Blast radius:** tests/test_weekly_sync.py; the full-suite gate fails on every branch cut from main until it is fixed
- **Branch/worktree:** story-3.6
- **Status:** built-on-default (CLOSED 2026-12-21; see Resolution. The Status enum has no closed state, D-007)
- **Resolution:** Fixed on main by merged PR #22 (`32b5425`), which added `lint-decisions.yml` to the workflow list in `tests/test_weekly_sync.py`. The full suite passes again (787 tests, OK on 2026-12-21).

## D-008 | story-3.6 | 2026-12-20 13:50
- **Question:** The thorough code review of story 3.6 (bmad-code-review) normally appends its findings to the plan's `## Code Review` section, applies `patch` findings, and appends `defer` findings to `_bmad-output/deferred-work.md`. This run was told not to edit source or tests, to write a new report file only, and to commit only that report. How should the review be recorded?
- **Options:** A) Write every finding (decision-needed, patch, defer, rejected) to a new file `story-gate-a-pending-caption-in-either-run-blocks-pair-confirmatio-code-review.md` beside the plan. Apply no patch, leave the plan and `deferred-work.md` alone, and commit only the report. B) Follow the skill: append to the plan, apply the patches and write `deferred-work.md`. C) Write the report but also append the deferred item to `deferred-work.md`.
- **Default taken:** A (the run's instructions override the skill's defaults; B edits tests and the plan, C writes a second file)
- **Severity:** NORMAL
- **Reversible:** yes
- **Blast radius:** the new review report only. Four `patch` items (F5–F8) and one deferred item (F9) stay open in the report; this inbox edit stays uncommitted because only the report is committed.
- **Branch/worktree:** story-3.6
- **Status:** built-on-default (HANDLED 2026-12-20 in the owner-approved code-review follow-up; see Resolution)
- **Resolution:** The follow-up applied the report's patch items F5–F8, renamed the F4 test (body unchanged) and fixed F1 (D-009), and ticked them in the report. F2 and F3 stay open for the owner, and F9 stays deferred in the report. This inbox file is committed with the follow-up. Later on 2026-12-20 the owner resolved F2 and F3 with option (a) (applied on story-3.6) and confirmed D-002, which settles F9.

## D-009 | story-3.6 | 2026-12-20 13:50
- **Question:** The thorough review confirmed the finding about captions exactly one second apart. When two runs merge touching captions into different gap shapes, `pending_captions_needed` lists one caption in two rows, each naming one run. It was shown with `00:02:10-00:02:12` (provisional) against `00:02:10-00:02:11` (final): caption 00:02:10 is pending in both runs, but no row says so. Confirmation still blocks. The quick review rejected this as low; the thorough review grades it medium because the `pending_in` shown to the owner is wrong. How should rows be grouped?
- **Options:** A) Change nothing now. Record the finding as decision-needed in the review report, recommending a split at every boundary from either run so that each row has an exact `pending_in`, plus a test that pins it. B) Group overlapping ranges into one combined row. C) Keep exact-string grouping, document it and pin it with a test.
- **Default taken:** A (the run must not edit source or tests, and the fix replaces the plan's Design Note choice, so the owner decides)
- **Severity:** NORMAL
- **Reversible:** yes
- **Blast radius:** scripts/owner_gate.py `pending_captions_needed`; tests/test_gate_pending_pair.py; docs/review-summaries.md
- **Branch/worktree:** story-3.6
- **Status:** open (RESOLVED 2026-12-20 by the owner; see Resolution. `open` only because the inbox enum has no resolved state, D-007)
- **Resolution:** Owner approved the review's recommended fix, option (a): `pending_captions_needed` now splits rows at every range boundary of either run, so each row's `pending_in` holds for every caption in it. The example now gives `00:02:10-00:02:11` for both runs and `00:02:11-00:02:12` for provisional only. `confirmed` is unchanged. A new test pins this and fails with the old exact-string grouping. The docs and the plan's Design Notes were updated.
