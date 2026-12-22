---
title: 'The ticket tree stays readable'
type: feature
ticket: '9'
created: '2026-12-22'
status: built
baseline_revision: '9f0d523f55562e6e28b42147409fabab2eb0accd'
route: full
route_source: auto
risk: low
review: quick
review_source: pinned
lenses_ran: [quick]
review_loop_iteration: 0
followup_review_recommended: false
context:
  - _bmad-output/initiative-tran-van-phuc-knowledge-base/tickets/epic-summary-gate-reliability/epic-summary-gate-reliability-retrospective.md
  - _bmad/method/scripts/tickets.py
warnings: []
deferred:
  - summary: >-
      The stray-key lint exempts any file with a `type` key, but `tickets.py` exempts only `story`, `spike` and `bug`.
    evidence: |-
      `load_folder` in `tickets.py` reads any other file with a `ticket` key as a plan. The story defines a leaf as any file with a `type` key, so the lint follows it (inbox D-060).
    location: >-
      tests/test_ticket_tree.py
    severity: medium
---

<intent-contract>

## Intent

**Problem:** A report with a stray `ticket` frontmatter key in a `tickets/` folder made `tickets.py status` and `trace` exit 1 for a whole epic (retrospective F8), and nothing tests for it.

**Approach:** One stdlib test file, `tests/test_ticket_tree.py`, that runs `status` and `trace` on every epic folder and lints `tickets/*.md` frontmatter for stray `ticket` keys (TP-1). Test only; no CI change.

## Boundaries & Constraints

**Always:** Read the repository only; negative cases use temporary directories. No network, secrets or model calls. `tickets.py` runs through `uv run`; if it cannot run offline, skip the command cases and keep the lint cases. The lint is a function of file text and file name. A plan is a file in a `tickets/` folder whose name ends in `-plan.md`; a leaf is a file with a `type` key.

**Never:** Edit any ticket, plan (other than this one), report, existing test, `_bmad/`, `scripts/`, `.github/`. Do not fix `tickets.py` or rename keys in existing reports. No new dependency.

## I/O & Edge-Case Matrix

| ID | Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----|----------|--------------|---------------------------|----------------|
| R1, R2 | Real repo | Every `_bmad-output/*/tickets/epic-*` and `_bmad-output/epic-*` folder | `status` and `trace` exit 0 | Failure names folder, verb, stderr |
| R2 | Broken temp epic | Two plans for one ticket | Both verbs reported as failing | Message holds folder, verb, stderr |
| R3 | Stray key | `x-code-review.md`, `ticket: '6'`, no `type` | Lint names the file | |
| R3b | Plan and leaf | `x-plan.md` with `ticket`; leaf with `type` and `ticket` | No finding | |

</intent-contract>

## Code Map

- `tests/test_ticket_tree.py` -- new; the only code file.
- `tests/test_plan_test_counts.py` -- sibling repo-reading test (story 3.8); follow its style (`ROOT = parents[1]`, pure checker plus `unittest` cases). Read only.
- `_bmad/method/scripts/tickets.py` -- CLI: `tickets.py --project-root <root> status|trace <dir>`; success exit 0, errors exit 1 or 2 with JSON on stderr. An absolute `<dir>` outside the root works. PEP 723 dependency `pyyaml`, so `uv run --offline` needs a warm cache. Read only.
- `_bmad/scripts/frontmatter.py` -- how frontmatter is delimited (`---` block). Do not import it; the lint only needs top-level key names.
- Lint scope: `*.md` directly inside any directory named `tickets` under `_bmad-output/`.

## Tasks & Acceptance

**Execution:**
- [x] `tests/test_ticket_tree.py` -- add the lint function `(text, name)`, the epic-folder discovery and command runner, and tests for every matrix row -- TP-1.

**Acceptance Criteria:**
- R1: WHEN the test runs and `tickets.py` can run offline, the test shall run `status` and `trace` on every epic folder named in the matrix.
- R1: WHEN discovery finds no epic folder, the test shall fail.
- R2: IF `uv` is absent or `tickets.py` cannot run offline, THEN the command cases shall be skipped with a reason and the lint cases shall still run.
- R3: WHEN the real tree is linted, the test shall report no finding.
- R5: WHEN the build is committed, `git diff --stat` against the baseline shall list no existing ticket, plan, report, test, `_bmad/` or `scripts/` file.

## Implementation Notes

- The negative temp epic also holds `epic-x.md` (`type: epic`). Without it both verbs fail for the missing epic file, not for the duplicate plans. The test first checks that one plan reads clean.
- The F8 report no longer carries a `ticket` key, so the real tree lints clean.
- Verified: the story suite ran 9 tests with none skipped; the full suite ran 820 tests, OK. With `subprocess.run` mocked to raise `FileNotFoundError`, the command cases skipped with a reason and the other 7 tests passed.
- No `decisions/inbox.md` entry from the implementation; review added D-060 and D-061.

## Plan Change Log

## Review Triage Log

### 2026-12-22 — Review pass
- verdicts: 2 findings — high 0, medium 1, low 0, false 1, maybe-false 0
- findings:
  - `[medium]` `[defer]` The lint passes a report with a non-leaf `type` and a `ticket` key — confirmed in `load_folder`; the intent contract defines a leaf as any file with a `type` key, so the stricter rule is excluded by the intent. Logged as D-060.
  - `[false]` `[reject]` The plan's expected `git status` output contradicts the story's "Must not change" list — it names no defect in the code, and the run instructions require the inbox entries (D-061).

## Design Notes

Offline probe: run `uv run --offline <tickets.py> --help` once; non-zero exit or missing `uv` skips the command cases. Only the probe may skip: after it passes, any non-zero `status`/`trace` is a failure. Set `PYTHONDONTWRITEBYTECODE=1` so the run writes nothing into the repo. Negative temp epic: `epic-x/tickets/` holding one leaf (`type: story`, `id: 1`) and two `*-plan.md` files with `ticket: '1'`.

## Verification

**Commands:**
- `python3 -m unittest discover -s tests -p 'test_ticket_tree.py' -v` -- expected: all pass, none skipped on this machine.
- `python3 -m unittest discover -s tests` -- expected: OK.
- `git status --short` -- expected: only the new test, this plan and `decisions/inbox.md`.

## Auto Run Result

Status: built

**Summary:** Added a test that runs `tickets.py status` and `trace` on every epic folder and lints `tickets/*.md` for a stray `ticket` key.

**Files changed:**
- `tests/test_ticket_tree.py` -- the new test.
- `decisions/inbox.md` -- entries D-060 and D-061.
- This plan.

**Review:** quick lens. Patches applied: none (high 0, medium 0, low 0). Deferred: the non-leaf `type` gap in the lint. Rejected: the finding on the plan's expected `git status` output, because it names no code defect.

**Follow-up review recommended:** false.

**Verification:** the new test file ran 9 tests, none skipped, OK. The full suite ran 820 tests, OK, with one advisory warning about the story 3.6 plan's quoted test count, which predates this change.

**Residual risks:**
- The command cases skip where `uv` or a cached `pyyaml` is missing, and the suite still reports OK. Story 3.12 (full-suite CI job) would need both for those cases to run in CI. No ticket note was written, because the story forbids editing ticket files.
- The deferred lint gap above.
