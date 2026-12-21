---
id: 15
type: story
title: "Resolved inbox entries are archived"
parent: epic-summary-gate-reliability
covers: []
context:
  - scripts/lint_decisions.py
  - docs/orchestration/decisions/README.md
  - decisions/inbox.md
  - _bmad-output/initiative-tran-van-phuc-knowledge-base/tickets/epic-summary-gate-reliability/epic-summary-gate-reliability-retrospective.md
after: [10]
refined: true
hitl: true
risk: medium
---

# Resolved inbox entries are archived

## Description

A resolved entry moves out of `decisions/inbox.md` into `decisions/archive/`, so `Status` keeps its three values and no digest counts a resolved entry as open. Closes TP-8 of retrospective finding F16 on the owner's choice of archiving. Human step: the owner approves the move of the existing resolved entries (D-002, D-003, D-008, D-009) before it is committed.

## Requirements

`covers` is empty. The source is retrospective finding F16, proposal TP-8, and the owner decision of 2026-12-21 (archive resolved inbox entries). An entry is resolved when its entry carries a `Resolution` field.

- **R1 — Status enum unchanged:** The `Status` values in `lint_decisions.py` shall stay `open`, `blocked` and `built-on-default`.
- **R2 — Resolved in inbox warns:** IF `decisions/inbox.md` holds an entry with a `Resolution` field, THEN the linter shall warn naming the id and shall not fail.
- **R3 — Archive is linted:** WHEN the linter runs on `decisions/archive/*.md`, it shall apply the entry format checks and the unique-id check.
- **R4 — Ids unique across files:** IF an id appears in both the inbox and the archive, THEN the linter shall fail naming the id.
- **R5 — Archiver moves entries:** WHEN run, a script shall move each resolved entry unchanged from the inbox to `decisions/archive/` and shall keep its id.
- **R6 — Archiver is idempotent:** IF no entry is resolved, THEN the script shall change nothing.
- **R7 — README matches:** The README lifecycle shall name archiving as the end state and shall not list `approved`, `applied` or `superseded` as Status values.
- **R8 — Existing entries moved:** The build shall archive D-002, D-003, D-008 and D-009 only after the owner approves the move.

## Invariants & Boundaries

- Must not change: `.github/`, `scripts/scan_secrets.py`, the text of any entry (only its file), the id format.
- Out of scope: the base-branch check (3.10; it already counts the archive), and adding a `resolved` Status value (owner declined).
- Tests build their inbox and archive files in a temp directory at runtime.

## Verification

| Case / ID | Input / Condition | Expected output | Check |
| --- | --- | --- | --- |
| R2 | Inbox entry with a `Resolution` field | Warning, exit 0 | Automated test |
| R3, R4 | Same id in inbox and archive | Exit 1 naming the id | Automated test |
| R5 | Temp inbox with one resolved and one open entry | Resolved entry in the archive byte for byte; open entry stays | Automated test |
| R6 | Run the script twice | Second run changes nothing | Automated test |
| R7 | README | Lifecycle names archiving; no extra Status values | Owner or reviewer reads it |
| R8 | `git diff --stat` for the move | Four entries move; no text edited | Owner reads it |

Verify: run `python3 -m unittest discover -s tests` and `python3 scripts/lint_decisions.py decisions/inbox.md`; both pass.

## References

- parent — `_bmad-output/initiative-tran-van-phuc-knowledge-base/tickets/epic-summary-gate-reliability/epic-summary-gate-reliability.md`, Notes
- evidence — `_bmad-output/initiative-tran-van-phuc-knowledge-base/tickets/epic-summary-gate-reliability/epic-summary-gate-reliability-retrospective.md`, F16, TP-8, Open questions
- source — `decisions/inbox.md`, D-007

## Notes

- Decision (2026-12-21, owner): archive resolved inbox entries; do not extend the Status enum.
- Build hint: script `scripts/archive_decisions.py` and tests in new files; the README edit is docs only.
- Risk medium: the move touches the decision record. Beyond the criteria, diff the inbox and archive text against the old inbox and read that no entry changed.
- Decision (2026-12-21, owner, epic Notes): needs a scope exception in the initiative file before the build.
