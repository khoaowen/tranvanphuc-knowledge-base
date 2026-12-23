---
title: 'CI passes the PR base to the inbox lint'
type: feature
ticket: '11'
created: '2026-12-23'
status: built
baseline_revision: 'dd8861c2797e59c7f03313f8f11a5a864a615905'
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
  - _bmad-output/initiative-tran-van-phuc-knowledge-base/tickets/epic-summary-gate-reliability/tickets/story-inbox-ids-are-checked-against-the-base-branch.md
warnings: []
deferred:
  - summary: >-
      The coordinator prompt tells workers to lint the inbox without `--base`, so a worker can see a clean inbox and open a pull request that CI fails.
    evidence: |-
      Line 31 of the prompt runs `python3 scripts/lint_decisions.py decisions/inbox.md`. Plain mode passes an id lower than the base's highest; the new pull-request step rejects it. The file holds agent instructions and is outside this story.
    location: >-
      docs/orchestration/coordinator-prompt.md:31
    severity: medium
---

<intent-contract>

## Intent

**Traces:** none (story `covers` is empty; R1-R5 are the story's own requirement ids)

**Problem:** The `lint-decisions` workflow runs the inbox lint without `--base`, so CI does not see ids that a pull request renumbers, removes, collides or adds too low.

**Approach:** On a pull request, run the lint with `--base` set to the PR base ref on a full-history checkout; keep the plain lint for other events. Run the base-mode tests too, and list them in the path filters. Extend the existing posture test to assert R1 to R3. Do not touch any other workflow, `scripts/scan_secrets.py` or the lint logic.

</intent-contract>

## Implementation Notes

- Route is oneshot: two files and well under 100 lines, with the lint mode already built in story 3.10.
- The owner approved the workflow change for build on 2026-12-23, as stated in the run instruction. Owner review before merge is still required.
- `.github/workflows/lint-decisions.yml`: full-history checkout, a pull-request step with `--base "origin/$GITHUB_BASE_REF"`, the plain step kept for other events, and the base-mode tests in the test step and path filters (the 3.10 note on the story).
- `tests/test_weekly_sync.py`: the existing posture test also asserts one permissions block; a new test asserts the base ref, the event conditions and the checkout depth.
- `decisions/inbox.md`: D-140 (files in the commit), D-141 (base ref and depth), D-142 (separate steps, no file check on pull requests).

## Plan Change Log

## Review Triage Log

### 2026-12-23 — Review pass
- verdicts: 3 findings — high 0, medium 1, low 1, false 1, maybe-false 0
- findings:
  - `[false]` `[reject]` The pre-build owner approval has no direct record in the repository — the build did not start without approval: the run instruction states that the owner approved the workflow change for build on 2026-12-23, and the Implementation Notes record that. The workflow may not edit the ticket; the owner can add a dated note there.
  - `[low]` `[reject]` The story's R5 check expects two files in `git diff --stat`, and the commit holds four — R5 itself holds (no other workflow, `scripts/scan_secrets.py` unchanged); the extra files are this plan and the inbox entries the run requires, disclosed in D-140.
  - `[medium]` `[defer]` The coordinator prompt tells workers to lint without `--base`, so a clean local lint can still fail in CI — confirmed at `docs/orchestration/coordinator-prompt.md:31`; it is an agent-instruction file outside this story.

## Verification

**Commands:**
- `python3 -m unittest discover -s tests` -- expected: all pass, offline
- `python3 scripts/lint_decisions.py decisions/inbox.md --base origin/main` -- expected: exit 0
- `git diff --stat origin/main` -- expected: under `.github/workflows/` only `lint-decisions.yml`; `scripts/` unchanged

**Manual checks (if no CLI):**
- Owner: open a draft PR from a throwaway branch that renumbers an inbox entry; the check must fail and name the id.

## Auto Run Result

Status: built

**Summary:** On a pull request, the `lint-decisions` workflow now runs the inbox lint with `--base "origin/$GITHUB_BASE_REF"` on a full-history checkout. Push and manual runs keep the plain lint. Permissions stay read-only, with no secrets.

**Files changed:**
- `.github/workflows/lint-decisions.yml` -- checkout depth, the pull-request lint step, the base-mode tests in the test step and path filters.
- `tests/test_weekly_sync.py` -- posture test extended, and a new test for the base ref and history depth.
- `decisions/inbox.md` -- added D-140 to D-142; no existing entry changed.
- this plan.

**Review (quick, 3 findings):** patched none; deferred 1 medium (coordinator prompt lints without `--base`). Rejected 2: the approval record (false: the run instruction states it) and the four-file diff (low: disclosed in D-140).

**Follow-up review recommended:** false (no patches).

**Verification:**
- `python3 -m unittest discover -s tests` -- 849 tests, OK.
- `python3 scripts/lint_decisions.py decisions/inbox.md --base origin/main` -- exit 0. `origin/main` was not fetched in this run.
- `python3 scripts/lint_decisions.py --base origin/main`, the pull-request form -- exit 0.
- The workflow parses as YAML with the expected steps.
- The reviewer read `git diff` directly, because writing a diff file to the temp directory was not permitted.

**Residual risks:**
- The workflow has not run on GitHub. The owner's throwaway-branch check is still to do.
- A branch whose new ids are lower than the base's highest, or that is behind its base, now fails this check on a pull request (D-053, D-141).
