---
title: 'Every PR runs the full offline suite'
type: feature
ticket: '12'
created: '2026-12-23'
status: built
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
---

<intent-contract>

## Intent

**Traces:** none (story `covers` is empty; R1-R7 are the story's own requirement ids)

**Problem:** No CI job runs the full test suite, so a pull request can turn main red without anyone seeing it until the next dispatch (retrospective finding F10).

**Approach:** Add one read-only workflow that runs `python3 -m unittest discover -s tests` on every pull request, with no path filter, no secrets and no network step beyond checkout, Python setup and `python scripts/scan_secrets.py bootstrap`. In the same change, name it in the workflow list pinned in `tests/test_weekly_sync.py` and add a posture test for R1 to R5. Do not touch any other workflow, `scripts/scan_secrets.py` or `tests/test_scan_secrets.py`.

</intent-contract>

## Implementation Notes

- Route is oneshot: one new workflow and one test file, well under 100 lines.
- The owner approved the workflow for build on 2026-12-23, as stated in the run instruction. Owner review before merge is still required.
- First run (blocked): R1 and R5 could not both hold. `tests/test_scan_secrets.py` line 52 raises on import when `CI` is set and the pinned scanner is missing, `tests/test_weekly_sync.py` imports that module, and the scanner is a download, which R5 then forbade. Logged as D-150; the attempt is [the patch](story-every-pr-runs-the-full-offline-suite-plan.patch).
- Second run: the owner chose option A of D-150. R5 is amended, and the build is the patch plus the bootstrap step, a posture test that allows exactly four steps, and the two assertions left open in the triage log.
- `decisions/inbox.md`: D-150 (the contradiction, unedited), D-151 (its resolution).

## Plan Change Log

- 2026-12-23: Approach amended by the owner's decision on D-150 (option A). The network limit now allows the pinned scanner bootstrap step. `tests/test_scan_secrets.py` joined the files not to touch.

## Review Triage Log

### 2026-12-23 — Review pass (first run)
- verdicts: 6 findings — high 2, medium 2, low 1, false 1, maybe-false 0
- findings:
  - `[high]` `[intent_gap]` The new job fails on every pull request, because the scanner guard raises when `CI` is set — confirmed by reading `tests/test_scan_secrets.py:51-53` and the import at `tests/test_weekly_sync.py:25`; the workflow never installs the scanner. Closed in the second run by the bootstrap step.
  - `[high]` `[intent_gap]` R5 conflicts with that guard and the change did not raise it with the owner — same root cause; every fix changes R5 or weakens the guard. Logged as D-150; closed by the owner's decision (D-151).
  - `[medium]` `[intent_gap]` The workflow comment and a draft inbox entry said the scanner tests skip in CI — wrong for the same reason; the draft entry was withdrawn. Closed: the comment now states the guard.
  - `[low]` `[patch]` The posture test does not assert `fetch-depth: 0` — true. Applied in the second run.
  - `[medium]` `[patch]` The posture test does not assert `runs-on: ubuntu-latest`, so a self-hosted label such as `yt-home` would pass — true. Applied in the second run.
  - `[false]` `[reject]` Editing `decisions/inbox.md` breaks the story's "must not change" list — the run instruction, which is newer than the story, reserves D-150 to D-159 for this story.

The second run had no separate review pass; the author checked its diff only.

## Verification

**Commands:**
- `python3 -m unittest discover -s tests` -- expected: all pass, offline
- `python3 scripts/lint_decisions.py decisions/inbox.md --base origin/main` -- expected: exit 0
- `python3 scripts/scan_secrets.py bootstrap`, then `repository` -- expected: both clean
- `git diff --stat origin/main` -- expected: under `.github/workflows/` only the new file; `scripts/` unchanged

**Manual checks (if no CLI):**
- Owner: open a draft PR from a throwaway branch that breaks one test; the job must fail.
- Owner: a pull request that breaks nothing must be green. The story's own check misses this, because a job that always fails also passes it.

## Auto Run Result

Status: built

**Summary:** A new workflow runs the full suite on every pull request, read-only and without secrets. It installs the pinned, checksum-verified scanner first, so the CI guard in `tests/test_scan_secrets.py` holds unchanged.

**Files changed:**
- `.github/workflows/offline-suite.yml` -- new: checkout, Python setup, scanner bootstrap, suite.
- `tests/test_weekly_sync.py` -- the new file in the pinned list, and a posture test that allows those four steps only.
- `decisions/inbox.md` -- D-151 added; D-150 and every other entry unchanged.
- the story (R5) and its `verify` line in `tickets.toml` -- amended as the owner decided.
- this plan.

**Verification:**
- Full suite with `CI` set and the scanner installed: 850 tests, OK, run as three parallel parts that together cover every test file. Only this section changed afterwards.
- Posture test: fails when a `pip install` step is added to the workflow; that probe was reverted.

**Residual risks:**
- The workflow has not run on GitHub. The owner's two throwaway-branch checks are still to do.
- A failed scanner download fails the job, even when every test would pass.
- `uv` may be missing on a hosted runner, so the ticket tree command cases may skip in CI.
