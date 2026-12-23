---
title: 'High-risk plans record a thorough review'
type: chore
ticket: '13'
created: '2026-12-23'
status: built
baseline_revision: '75748402e8f528570cb2b968ad35ef57f126ac28'
route: oneshot
route_source: auto
risk: low
review: quick
review_source: pinned
lenses_ran: [quick]
review_loop_iteration: 0
followup_review_recommended: false
context:
  - _bmad-output/initiative-tran-van-phuc-knowledge-base/tickets/epic-summary-gate-reliability/epic-summary-gate-reliability-retrospective.md
warnings: []
deferred: []
---

<intent-contract>

## Intent

**Problem:** A plan with `risk: high` can be `built` or `done` after only a `quick` review, and nothing says so (retrospective finding F7, proposal TP-4).

**Approach:** Add `tests/test_plan_review_lenses.py`, a stdlib advisory test. It reads the frontmatter of every `*-plan.md` under `_bmad-output/` (R1) and warns when `risk` is `high`, `status` is `built` or `done`, `lenses_ran` has no entry other than `quick`, and there is no `review_waiver` (R2). A waiver with an owner and a date silences it (R3). The test passes either way (R4), holds no allow-list (R5), checks frontmatter text through a function (R6) and edits no existing plan, script or test (R7). The owner approved the build on 2026-12-23 and asked in the same commit to delete the leftover `story-every-pr-runs-the-full-offline-suite-plan.patch`.

</intent-contract>

## Implementation Notes

Oneshot: one new test file of about 150 lines of mostly table-like cases, no production code, no subagent needed to write it. The initiative's "Scope exception extension — 2026-12-21 (stories 3.9-3.15)" covers this build.

## Review Triage Log

### 2026-12-23 — Review pass
- verdicts: 5 findings — high 0, medium 0, low 5, false 0, maybe-false 0
- findings:
  - `[low]` `[patch]` D-160 named only 3.4; `plan-pipeline-secret-leak-prevention.md` (`risk: high`, `built`, quick only) is missed the same way — confirmed in its frontmatter; named it in D-160. The glob stays as R1 states it.
  - `[low]` `[reject]` `lenses_ran: null` or `~` counts as a lens — no plan writes it and the template default is `[]`; the fix adds a special case.
  - `[low]` `[reject]` A flow list wrapped over two lines silences the warning — no plan writes one; the fix adds multi-line parsing.
  - `[low]` `[patch]` Items under a hyphenated key were appended to the previous key — the key pattern now accepts hyphens, and the existing test covers it.
  - `[low]` `[reject]` With warnings turned into errors the advisory test fails — neither the documented command nor CI does that, and `tests/test_plan_test_counts.py` uses the same pattern.

## Verification

**Commands:**
- `python3 -m unittest discover -s tests` -- expected: OK, with advisory warnings for high-risk plans.
- `python3 scripts/scan_secrets.py bootstrap` then `repository` -- expected: exit 0.
- `python3 scripts/lint_decisions.py decisions/inbox.md --base origin/main` -- expected: exit 0.

## Auto Run Result

Status: built

**Summary:** Added an advisory test that warns when a built or done `risk: high` plan has no review beyond `quick` and no owner waiver. No waiver or allow-list was written.

**Files changed:**
- `tests/test_plan_review_lenses.py` -- the new checker and its tests.
- `decisions/inbox.md` -- D-160 (plans the R1 glob misses) and D-161 (dead link left by the deletion).
- `story-every-pr-runs-the-full-offline-suite-plan.patch` -- deleted, as the owner asked.
- This plan.

**Review:** quick lens, 5 findings; 2 low patched, 3 low rejected (see the triage log). Nothing deferred. Follow-up review recommended: no.

**Verification:**
- `python3 -m unittest discover -s tests`: OK, 863 tests.
- `python3 -m unittest discover -s tests -p 'test_plan_review_lenses.py'`: 13/13 pass.
- Secret scan `bootstrap` and `repository`: clean.
- Inbox lint with `--base origin/main`: exit 0.

**Residual risks:**
- Story 3.4 does not warn, although the owner expected it to (D-160).
- The test warns on 12 plans: 3.1, 3.2, 3.3 and 3.5 in this epic, six in the source audit and two in the video pipeline.
