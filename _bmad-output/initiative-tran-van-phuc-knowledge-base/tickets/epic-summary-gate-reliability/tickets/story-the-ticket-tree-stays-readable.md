---
id: 9
type: story
title: "The ticket tree stays readable"
parent: epic-summary-gate-reliability
covers: []
context:
  - _bmad-output/initiative-tran-van-phuc-knowledge-base/tickets/epic-summary-gate-reliability/epic-summary-gate-reliability-retrospective.md
  - _bmad/method/scripts/tickets.py
after: []
refined: true
hitl: false
risk: low
---

# The ticket tree stays readable

## Description

A test runs `tickets.py status` and `trace` on every epic folder under `_bmad-output/`, and a lint rule keeps stray `ticket` keys out of non-plan files, so one misplaced report cannot break the board again. Closes the prevention step TP-1 of retrospective finding F8. Test only; no CI change.

## Requirements

`covers` is empty: no epic requirement applies. The source is retrospective finding F8 and proposal TP-1. A plan is a file in a `tickets/` folder whose name ends in `-plan.md`. A leaf is a file with a `type` key.

- **R1 — Epics are exercised:** WHEN the test runs, it shall run `status` and `trace` on every `epic-*` folder under `_bmad-output/*/tickets/` and on every standalone `_bmad-output/epic-*` folder.
- **R2 — Exit 0 required:** IF any of those commands exits non-zero, THEN the test shall fail with the folder, the verb and the stderr.
- **R3 — Stray key found:** IF a `*.md` file in a `tickets/` folder has a `ticket` frontmatter key, no `type` key and a name not ending in `-plan.md`, THEN the test shall fail naming the file.
- **R3b — Plans and leaves pass:** The lint shall accept `*-plan.md` files with a `ticket` key and leaf files with a `type` key.
- **R4 — Checker is a function:** The lint shall take file text and a file name, so the synthetic cases need no real tree.
- **R5 — Existing files unchanged:** The build shall not edit any ticket, plan, report, existing test, `_bmad/` or `scripts/` file.

## Invariants & Boundaries

- Must not change: `_bmad/`, `scripts/`, `.github/`, existing tests, `decisions/inbox.md`, any ticket or report file.
- Out of scope: fixing `tickets.py` itself, and renaming the key in any existing report (retrospective action item 1).
- The test reads the repository only. No network, no secrets, no model calls. `tickets.py` runs through `uv run`; IF it cannot run offline, THEN the test shall skip the command cases and keep the lint cases.

## Verification

| Case / ID | Input / Condition | Expected output | Check |
| --- | --- | --- | --- |
| R1, R2 | The real repository | Every epic folder exits 0 for both verbs | Automated test |
| R2 | Temp epic folder with two plans for one ticket | Test fails with folder, verb and stderr | Negative test on a temp copy |
| R3 | `x-code-review.md` with `ticket: '6'` and no `type` | Lint names the file | Automated test |
| R3b | A `-plan.md` with `ticket`, and a leaf with `type` | No finding | Automated test |
| R5 | `git diff --stat` | Only the new test file | Owner or reviewer reads it |

Verify: run `python3 -m unittest discover -s tests`; it passes offline, and each negative case fails as listed.

## References

- parent — `_bmad-output/initiative-tran-van-phuc-knowledge-base/tickets/epic-summary-gate-reliability/epic-summary-gate-reliability.md`, Notes
- evidence — `_bmad-output/initiative-tran-van-phuc-knowledge-base/tickets/epic-summary-gate-reliability/epic-summary-gate-reliability-retrospective.md`, F8, TP-1

## Notes

- Build hint: new file `tests/test_ticket_tree.py` (stdlib `unittest`, `subprocess`, `pathlib`).
- Decision (2026-12-21, owner, epic Notes): needs a scope exception in the initiative file before the build, as 3.6 did. Do not start until it is recorded.
- Assumption: the report that triggered F8 may already be fixed by the time this is built; the test then passes on the real tree, and the negative cases carry the proof.
