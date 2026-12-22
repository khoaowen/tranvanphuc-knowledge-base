---
id: 11
type: story
title: "CI passes the PR base to the inbox lint"
parent: epic-summary-gate-reliability
covers: []
context:
  - .github/workflows/lint-decisions.yml
  - _bmad-output/initiative-tran-van-phuc-knowledge-base/tickets/epic-summary-gate-reliability/tickets/story-inbox-ids-are-checked-against-the-base-branch.md
after: [10]
refined: true
hitl: true
risk: medium
---

# CI passes the PR base to the inbox lint

## Description

The `lint-decisions` workflow runs the new `--base` mode against the PR base. This is a workflow change, so the owner reviews it before the build starts and again before merge (AGENTS.md: a PR runs its own copy of the gate). Closes the CI half of TP-2.

## Requirements

`covers` is empty. The source is proposal TP-2 and the owner decision of 2026-12-21. Human step: the owner reviews the workflow diff and approves the scope exception.

- **R1 — Base is passed:** WHEN a pull request triggers the workflow, the lint step shall run with `--base` set to the PR base ref.
- **R2 — History is available:** The checkout shall fetch enough history for the merge base to resolve.
- **R3 — Posture unchanged:** The workflow shall keep `contents: read`, no secrets, no `GEMINI_API_KEY` and no `claude` call.
- **R4 — Posture test updated:** The posture test for this workflow in `tests/test_weekly_sync.py` shall assert R1 to R3.
- **R5 — Other workflows untouched:** The build shall not edit any other file under `.github/workflows/` or `scripts/scan_secrets.py`.

## Invariants & Boundaries

- Must not change: `scripts/scan_secrets.py`, any workflow other than `lint-decisions.yml`.
- Out of scope: the lint logic (3.10) and the full-suite job (3.12).
- Do not build until story 3.10 is done and the owner has approved this ticket in writing.

## Verification

| Case / ID | Input / Condition | Expected output | Check |
| --- | --- | --- | --- |
| R1, R2 | The workflow file | `--base` with the PR base ref; history depth set | Posture test |
| R3 | The workflow file | Permissions and secrets as before | Posture test |
| R5 | `git diff --stat` | Only `lint-decisions.yml` and its test | Owner reads it |
| R1 | A draft PR with a renumbered inbox entry | The check fails | Owner runs it on a throwaway branch |

Verify: run `python3 -m unittest discover -s tests`; the owner then reads the workflow diff and the throwaway-branch result.

## References

- parent — `_bmad-output/initiative-tran-van-phuc-knowledge-base/tickets/epic-summary-gate-reliability/epic-summary-gate-reliability.md`, Notes
- evidence — `_bmad-output/initiative-tran-van-phuc-knowledge-base/tickets/epic-summary-gate-reliability/epic-summary-gate-reliability-retrospective.md`, TP-2
- source — `.github/workflows/lint-decisions.yml`

## Notes

- Decision (2026-12-21, owner): TP-2 keeps numeric ids and adds base-branch checks.
- Needs owner review before build (workflow change). Not started by any automatic run.
- Open question: none. The base ref comes from the PR event; the owner confirms the depth setting in review.
- From 3.10: lint_decisions.py --base needs the base commit in the CI checkout (actions/checkout is shallow by default), and the workflow path filters and test step should include tests/test_lint_decisions_base.py.
