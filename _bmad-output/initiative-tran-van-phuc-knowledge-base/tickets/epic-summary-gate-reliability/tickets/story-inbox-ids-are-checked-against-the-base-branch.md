---
id: 10
type: story
title: "Inbox ids are checked against the base branch"
parent: epic-summary-gate-reliability
covers: []
context:
  - scripts/lint_decisions.py
  - docs/orchestration/decisions/README.md
  - _bmad-output/initiative-tran-van-phuc-knowledge-base/tickets/epic-summary-gate-reliability/epic-summary-gate-reliability-retrospective.md
after: []
refined: true
hitl: false
risk: medium
---

# Inbox ids are checked against the base branch

## Description

`lint_decisions.py` gets a `--base <ref>` mode that compares the working inbox with the inbox at the merge base, so a renumbered or colliding id fails before merge. Ids stay numeric (`D-NNN`). Closes the lint half of TP-2 for retrospective finding F9; wiring it into CI is story 3.11. Script and test only.

## Requirements

`covers` is empty. The source is retrospective finding F9, proposal TP-2, and the owner decision of 2026-12-21 (TP-2: keep numeric inbox ids and add base-branch checks). Base entries are those in `decisions/inbox.md` and `decisions/archive/*.md` at the base ref.

- **R1 — Option exists:** WHEN run with `--base <ref>`, the linter shall read the base inbox with `git show <ref>:decisions/inbox.md`.
- **R2 — Renumbering fails:** IF an id in the base inbox has a different story key or timestamp in the working inbox, THEN the linter shall report it and exit 1.
- **R3 — Low new id fails:** IF a new id is not greater than the highest id in the base inbox and archive, THEN the linter shall report it and exit 1.
- **R4 — Removal fails:** IF a base id is missing from both the working inbox and the working archive, THEN the linter shall report it and exit 1.
- **R5 — Archive counts:** The linter shall count ids in `decisions/archive/*.md` when it computes the highest base id.
- **R6 — Missing base file is empty:** IF the base ref has no `decisions/inbox.md`, THEN the linter shall treat the base as empty and shall not fail.
- **R7 — Unknown ref fails:** IF the base ref does not resolve, THEN the linter shall exit 1 and name the ref.
- **R8 — Plain mode unchanged:** WHERE `--base` is absent, the linter shall behave and exit exactly as before.
- **R9 — Ids stay numeric:** The id pattern `D-\d{3,}` shall not change.

## Invariants & Boundaries

- Must not change: `.github/`, `scripts/scan_secrets.py`, `decisions/inbox.md`, the README id format.
- Out of scope: the CI wiring (3.11), the branch-namespaced id alternative (owner declined), and archiving (3.15).
- Tests build their git repositories in a temp directory at runtime. No network, no secrets.

## Verification

| Case / ID | Input / Condition | Expected output | Check |
| --- | --- | --- | --- |
| R2 | Base has `D-001 \| a`, working has `D-001 \| b` | Exit 1, names D-001 | Automated test on a temp repo |
| R3 | Base highest D-005, working adds D-003 | Exit 1 | Automated test |
| R3 | Base highest D-005, working adds D-006 | Exit 0 | Automated test |
| R4 | Base D-002 absent from working inbox and archive | Exit 1 | Automated test |
| R5 | Base D-009 moved to the archive; working adds D-010 | Exit 0 | Automated test |
| R6, R7 | Base without an inbox; a bad ref | Exit 0; exit 1 naming the ref | Automated test |
| R8 | No `--base` | Existing tests in `tests/test_lint_decisions.py` unchanged and green | Run the suite |

Verify: run `python3 -m unittest discover -s tests`; it passes offline.

## References

- parent — `_bmad-output/initiative-tran-van-phuc-knowledge-base/tickets/epic-summary-gate-reliability/epic-summary-gate-reliability.md`, Notes
- evidence — `_bmad-output/initiative-tran-van-phuc-knowledge-base/tickets/epic-summary-gate-reliability/epic-summary-gate-reliability-retrospective.md`, F9, TP-2, Open questions
- source — `docs/orchestration/decisions/README.md`

## Notes

- Decision (2026-12-21, owner): keep numeric ids and add base-branch checks.
- Build hint: add tests in a new file (for example `tests/test_lint_decisions_base.py`) so the existing file stays unchanged.
- Risk medium: a wrong check blocks every PR once 3.11 wires it. Beyond the criteria, run the new mode against this repository's real history (main against a branch with a renumbered entry) and read the output.
- Decision (2026-12-21, owner, epic Notes): needs a scope exception in the initiative file before the build. Do not start until it is recorded.
