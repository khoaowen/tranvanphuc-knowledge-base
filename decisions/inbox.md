# Decision inbox

Format: [docs/orchestration/decisions/README.md](../docs/orchestration/decisions/README.md).

## D-001 | story-3.6 | 2026-12-20 07:16
- **Question:** The stricter pair rule fails 7 existing tests (6 in `tests/test_gate_reachable.py`, 1 in `tests/test_owner_gate.py`; the 3.5 plan counted 9). Each asserts `confirmed: true` on a pair that leaves a caption pending in both runs. The story Notes say "the build lists each one and the owner decides before any is changed", but the run must not wait for a human.
- **Options:** A) Leave the 7 tests unchanged, list each with reason and proposed change in the plan, save a verified proposed patch, commit the rest and stop the story as blocked on the owner decision. B) Apply the proposed fixture and assertion changes and finish the story. C) Drop the new check so the suite stays green.
- **Default taken:** A (the decision is reserved to the owner in the ticket; B would take it for them and C would drop R1/R2)
- **Severity:** CRITICAL
- **Reversible:** yes
- **Blast radius:** tests/test_gate_reachable.py, tests/test_owner_gate.py, scripts/owner_gate.py; story 3.6 cannot reach built until the owner decides
- **Branch/worktree:** story-3.6
- **Status:** open (RESOLVED 2026-12-20 by the owner; see Resolution. `open` only because the inbox enum has no resolved state, D-006)
- **Resolution:** Owner approved R-A: apply the proposed test-changes patch to the seven listed tests (option B above), with every changed test and its reason listed in the plan. Applied on story-3.6. The full suite then fails only the D-002 baseline test. The story resumed to review.

## D-002 | story-3.6 | 2026-12-20 07:16
- **Question:** `test_weekly_sync.SecretsTest.test_workflow_scopes_key_and_forbids_claude_and_raw_check` fails at the baseline: commit e6f6a27 added `.github/workflows/lint-decisions.yml` without updating the workflow list the test pins. Should 3.6 fix it?
- **Options:** A) Leave it and report it as a failure that predates the baseline. B) Add `lint-decisions.yml` to the test's expected list in this story.
- **Default taken:** A (outside 3.6's scope exception, and workflow-related changes need owner review)
- **Severity:** HIGH
- **Reversible:** yes
- **Blast radius:** tests/test_weekly_sync.py; the full-suite gate fails on every branch cut from main until it is fixed
- **Branch/worktree:** story-3.6
- **Status:** open

## D-003 | story-3.6 | 2026-12-20 07:16
- **Question:** Where should the pending-caption result go in the pair confirmation?
- **Options:** A) A separate `pending_captions_needed` list (range plus the runs that leave it pending) that sets `confirmed: false`, also copied to the final result. B) A new `unresolved` field.
- **Default taken:** A (`finalize` turns any `unresolved` entry into the `unresolved` verdict, which R5 forbids)
- **Severity:** NORMAL
- **Reversible:** yes
- **Blast radius:** scripts/owner_gate.py `confirm_full`, `finalize`; docs/review-summaries.md
- **Branch/worktree:** story-3.6
- **Status:** built-on-default

## D-004 | story-3.6 | 2026-12-20 07:16
- **Question:** R6 says a result stored under the previous rules version is not reused. How?
- **Options:** A) Bump `RULES_VERSION` to `owner-gate-7` and move the two existing version pins (`test_gate_reachable.test_the_rules_version_is_pinned`, `test_gate_quote_drift` R18). B) Rely on the source hash in `rules_hash` alone and leave the version.
- **Default taken:** A (same pattern as 3.3 to 3.5; the version is what `queue_state` reads)
- **Severity:** NORMAL
- **Reversible:** yes
- **Blast radius:** scripts/owner_gate.py, two version-pin assertions
- **Branch/worktree:** story-3.6
- **Status:** built-on-default

## D-005 | story-3.6 | 2026-12-20 07:52
- **Question:** After stopping on D-001, the branch has 7 known test failures (owner-gated) plus the baseline failure of D-002. Commit it, and run the review step first?
- **Options:** A) Commit on story-3.6 without running the review step, with the failures and the stop recorded in the plan; do not push. B) Leave the work uncommitted. C) Run the review lenses first, then commit.
- **Default taken:** A (the user asked for a commit on story-3.6 and for CRITICAL to stop the story; a local commit is reversible and keeps the work safe)
- **Severity:** NORMAL
- **Reversible:** yes
- **Blast radius:** branch story-3.6 only; review of 3.6 still to run after the owner decides
- **Branch/worktree:** story-3.6
- **Status:** built-on-default

## D-006 | story-3.6 | 2026-12-20 07:51
- **Question:** The owner asked for D-001 to be marked resolved in this inbox. `scripts/lint_decisions.py` only accepts `open`, `blocked` or `built-on-default` as Status, and a CRITICAL entry must be `open` or `blocked`. The README lifecycle (`approved`, `applied`, archive) has no matching value either, so "resolved" fails lint. How should D-001 record it?
- **Options:** A) Keep `open` as the first word of Status, write RESOLVED right after it, and add a `Resolution` field; leave the linter alone. B) Add `resolved` (or `approved`/`applied`) to the linter's Status enum. C) Move D-001 to `decisions/archive/` now.
- **Default taken:** A (B changes a CI-checked tool outside story 3.6's scope; C is the coordinator's job per `docs/orchestration/coordinator-prompt.md`)
- **Severity:** LOW
- **Reversible:** yes
- **Blast radius:** decisions/inbox.md only; any digest tool that reads only the first word of Status sees D-001 as open
- **Branch/worktree:** story-3.6
- **Status:** built-on-default
