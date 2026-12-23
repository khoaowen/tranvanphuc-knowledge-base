---
id: 12
type: story
title: "Every PR runs the full offline suite"
parent: epic-summary-gate-reliability
covers: []
context:
  - .github/workflows/lint-decisions.yml
  - tests/test_weekly_sync.py
  - _bmad-output/initiative-tran-van-phuc-knowledge-base/tickets/epic-summary-gate-reliability/epic-summary-gate-reliability-retrospective.md
after: []
refined: true
hitl: true
risk: medium
---

# Every PR runs the full offline suite

## Description

A new workflow runs `python3 -m unittest discover -s tests` on every pull request, so a red main is caught at merge and not at the next dispatch. Closes the prevention step of retrospective finding F10 (the retrospective's TP-3). This is a workflow change: the owner reviews it before build and before merge.

## Requirements

`covers` is empty. The source is retrospective finding F10 and proposal TP-3. Human step: the owner reviews the workflow diff and approves the scope exception.

- **R1 — Suite runs:** WHEN a pull request is opened or updated, the workflow shall run `python3 -m unittest discover -s tests`.
- **R2 — Failure blocks:** IF any test fails, THEN the job shall exit non-zero.
- **R3 — Read-only posture:** The workflow shall declare `permissions: contents: read`.
- **R4 — No secrets:** The workflow shall not reference any secret, `GEMINI_API_KEY` or `claude`.
- **R5 — No other network step:** The workflow shall run no step that fetches from the network beyond checkout, Python setup and one `python scripts/scan_secrets.py bootstrap` step, as in `secret-scan.yml` (checksum-verified download, no secret). Amended by the owner on 2026-12-23 (D-150 option A, recorded in D-151).
- **R6 — Listed and posture-checked:** The workflow list pinned in `tests/test_weekly_sync.py` shall name the new file, and a posture test shall assert R3 to R5.
- **R7 — Gate files untouched:** The build shall not edit `scripts/scan_secrets.py` or any other existing workflow.

## Invariants & Boundaries

- Must not change: `scripts/scan_secrets.py`, the other workflows, `decisions/inbox.md`.
- Out of scope: a required-check setting on the repository (the owner sets it in GitHub), and caching.
- The build adds the workflow and the test change in one PR. The pinned list and the workflow never land apart (the F10 root cause).
- Do not build until the owner approves this ticket in writing.

## Verification

| Case / ID | Input / Condition | Expected output | Check |
| --- | --- | --- | --- |
| R1, R2 | A draft PR that breaks one test | The job fails | Owner runs it on a throwaway branch |
| R3, R4, R5 | The workflow file | Posture as listed | Posture test |
| R6 | `tests/test_weekly_sync.py` | New file in the pinned list | Run the suite |
| R7 | `git diff --stat` | New workflow, the test file only | Owner reads it |

Verify: run `python3 -m unittest discover -s tests`; the owner then reads the workflow and the throwaway-branch result.

## References

- parent — `_bmad-output/initiative-tran-van-phuc-knowledge-base/tickets/epic-summary-gate-reliability/epic-summary-gate-reliability.md`, Notes
- evidence — `_bmad-output/initiative-tran-van-phuc-knowledge-base/tickets/epic-summary-gate-reliability/epic-summary-gate-reliability-retrospective.md`, F10, TP-3, action item 8
- source — `decisions/inbox.md`, D-001 and D-003

## Notes

- Needs owner review before build (workflow change; AGENTS.md). Not started by any automatic run, and no build worker edits `.github/workflows/`.
- The retrospective calls this TP-3. The 2026-12-21 task named it "TP-1"; this ticket is the full-suite job (inbox D-020).
- Open question: should the owner mark the job as a required check? That is a repository setting, not part of this ticket.
