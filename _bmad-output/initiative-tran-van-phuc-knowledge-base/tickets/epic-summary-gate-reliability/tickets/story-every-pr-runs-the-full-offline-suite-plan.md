---
title: 'Every PR runs the full offline suite'
type: feature
ticket: '12'
created: '2026-12-23'
status: blocked
baseline_revision: '8bf9b7087926c8afb0d6ec6c902433c26a3002d6'
route: 'oneshot'
route_source: 'auto'
risk: 'medium'
review: 'quick'
review_source: 'pinned'
lenses_ran: ['quick']
review_loop_iteration: 0
followup_review_recommended: false
context:
  - .github/workflows/lint-decisions.yml
  - tests/test_weekly_sync.py
  - _bmad-output/initiative-tran-van-phuc-knowledge-base/tickets/epic-summary-gate-reliability/epic-summary-gate-reliability-retrospective.md
warnings: []
deferred: []
blocked_at: "2026-12-23"
blocked_reason: "intent gap"
---

<intent-contract>

## Intent

**Traces:** none (story `covers` is empty; R1-R7 are the story's own requirement ids)

**Problem:** No CI job runs the full test suite, so a pull request can turn main red without anyone seeing it until the next dispatch (retrospective finding F10).

**Approach:** Add one read-only workflow that runs `python3 -m unittest discover -s tests` on every pull request, with no path filter, no secrets and no network step beyond checkout and Python setup. In the same change, name it in the workflow list pinned in `tests/test_weekly_sync.py` and add a posture test for R1 to R5. Do not touch any other workflow or `scripts/scan_secrets.py`.

</intent-contract>

## Implementation Notes

- Route is oneshot: one new workflow and one test file, well under 100 lines.
- The owner approved the workflow for build on 2026-12-23, as stated in the run instruction. Owner review before merge is still required.
- Attempted, then withdrawn: `.github/workflows/offline-suite.yml` (`pull_request` with no filter; checkout, Python setup and the suite as the only steps) and, in `tests/test_weekly_sync.py`, the pinned list entry and a posture test. Saved in [the patch](story-every-pr-runs-the-full-offline-suite-plan.patch).
- Intent gap: R1 and R5 cannot both hold. `tests/test_scan_secrets.py` line 52 raises on import when `CI` is set and the pinned scanner is missing. `tests/test_weekly_sync.py` imports that module, so it fails to load too. The scanner is a download, which R5 forbids.
- `decisions/inbox.md`: D-150 (the contradiction, CRITICAL, blocked).

## Plan Change Log

## Review Triage Log

### 2026-12-23 — Review pass
- verdicts: 6 findings — high 2, medium 2, low 1, false 1, maybe-false 0
- findings:
  - `[high]` `[intent_gap]` The new job fails on every pull request, because the scanner guard raises when `CI` is set — confirmed by reading `tests/test_scan_secrets.py:51-53` and the import at `tests/test_weekly_sync.py:25`; the workflow never installs the scanner. Attempt saved in [the patch](story-every-pr-runs-the-full-offline-suite-plan.patch).
  - `[high]` `[intent_gap]` R5 conflicts with that guard and the change did not raise it with the owner — same root cause; every fix changes R5 or weakens the guard. Now logged as D-150, CRITICAL.
  - `[medium]` `[intent_gap]` The workflow comment and a draft inbox entry said the scanner tests skip in CI — wrong for the same reason; the draft entry is withdrawn and the comment exists only in the patch.
  - `[low]` `[patch]` The posture test does not assert `fetch-depth: 0` — true; not applied because the code is withdrawn. Add it in the rebuild.
  - `[medium]` `[patch]` The posture test does not assert `runs-on: ubuntu-latest`, so a self-hosted label such as `yt-home` would pass — true; not applied because the code is withdrawn. Add it in the rebuild.
  - `[false]` `[reject]` Editing `decisions/inbox.md` breaks the story's "must not change" list — the run instruction, which is newer than the story, reserves D-150 to D-159 for this story.

## Verification

**Commands:**
- `python3 -m unittest discover -s tests` -- expected: all pass, offline
- `python3 scripts/lint_decisions.py decisions/inbox.md --base origin/main` -- expected: exit 0
- `git diff --stat origin/main` -- expected: under `.github/workflows/` only the new file; `scripts/` unchanged

**Manual checks (if no CLI):**
- Owner: open a draft PR from a throwaway branch that breaks one test; the job must fail.
- Owner: a pull request that breaks nothing must be green. The story's own check misses this, because a job that always fails also passes it.

## Auto Run Result

Status: blocked
Blocking condition: intent gap

**Summary:** Not built. A workflow that follows the story fails on every pull request, because R5 forbids the download that an existing CI guard requires. No workflow or test change is committed.

**Question for the owner (D-150):** which rule gives way?
- A (recommended): amend R5 to allow `python scripts/scan_secrets.py bootstrap` before the suite, as `secret-scan.yml` does. The rebuild is the patch plus that step, a posture test that allows four steps, and the two assertions from the triage log.
- B: clear `CI` for the suite step. The real-scanner tests then skip, which the guard exists to prevent.
- C: change the guard in `tests/test_scan_secrets.py`.

**Files changed:**
- `decisions/inbox.md` -- D-150 added; no existing entry changed.
- this plan, and [the patch](story-every-pr-runs-the-full-offline-suite-plan.patch) with the attempted change.

**Review (quick, 6 findings):** patches applied none; deferred none. Three findings are the intent gap. Two posture-test gaps (checkout depth, hosted runner) wait for the rebuild. Rejected 1: the inbox edit (false: the run instruction reserves the ids).

**Follow-up review recommended:** false (no patches).

**Verification:**
- With the attempted change in place and `CI` not set, every test passed locally, also with installed packages disabled (`python3 -S`). This does not show the CI failure.
- The CI failure was found by reading the guard and the import chain. A run in a runner-like environment needed an approval that this session could not get.

**Residual risks:**
- The attempted workflow file could not be deleted (the command needed approval). It is uncommitted in the `story-3.12` worktree and must be removed there: `git rm -f .github/workflows/offline-suite.yml`. Until then the pinned-list test fails in that worktree only.
- `uv` may be missing on a hosted runner, so the ticket tree command cases may skip in CI under any option.
