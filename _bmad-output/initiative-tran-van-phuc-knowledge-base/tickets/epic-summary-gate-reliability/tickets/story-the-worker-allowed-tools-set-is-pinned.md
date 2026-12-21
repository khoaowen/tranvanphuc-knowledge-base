---
id: 7
type: story
title: "The worker allowed-tools set is pinned"
parent: epic-summary-gate-reliability
covers: []
context:
  - docs/orchestration/coordinator-prompt.md
  - _bmad-output/initiative-tran-van-phuc-knowledge-base/tickets/epic-summary-gate-reliability/epic-summary-gate-reliability-retrospective.md
after: []
refined: true
hitl: false
risk: low
---

# The worker allowed-tools set is pinned

## Description

A unit test pins the worker `--allowedTools` set in the coordinator prompt, so a later edit cannot silently drop the `rtk` and `git` read rules or add `git push`. Closes the prevention step TP-5 of retrospective finding F11. Docs and test only.

## Requirements

`covers` is empty: no epic requirement applies. The source is retrospective finding F11 and proposal TP-5. The set is the backticked line that follows the sentence containing "exactly this `--allowedTools` set" in `docs/orchestration/coordinator-prompt.md` (the Rate limits section). It is not the line that shows the `claude -p` command template.

- **R1 — Set is found:** WHEN the test runs, it shall locate the set line after the sentence "exactly this `--allowedTools` set" and split it into entries.
- **R2 — Missing set fails:** IF the sentence or the set line is absent, THEN the test shall fail with a message naming the file.
- **R3 — Required entries:** The test shall fail unless the set contains the entries `Bash(rtk:*)`, `Bash(rtk git:*)`, `Bash(git status:*)` and `Bash(git diff:*)`.
- **R4 — No push:** IF any entry of the set contains `git push`, THEN the test shall fail.
- **R5 — Entry-level match:** The test shall compare whole entries, so `Bash(rtk git:*)` does not satisfy `Bash(rtk:*)` by substring.
- **R6 — Prompt unchanged:** The build shall not edit `docs/orchestration/coordinator-prompt.md`.

## Invariants & Boundaries

- Must not change: `docs/orchestration/coordinator-prompt.md`, `scripts/`, `.github/`, any existing test file, `decisions/inbox.md`, the retrospective.
- Out of scope: retrospective action item 6 (adding `git rev-parse`, `git merge-base`, `git branch`) is not accepted. The test asserts none of them. A later story adds those assertions with the prompt change.
- The test reads the repository only. No network, no secrets, no model calls.

## Verification

| Case / ID | Input / Condition | Expected output | Check |
| --- | --- | --- | --- |
| R1 | The current prompt file | Set parsed into entries, including `Read` and `Bash(uv run:*)` | Automated test |
| R2 | Prompt text with the sentence removed | Test fails, file named | Negative test on a temp copy |
| R3 | Set with `Bash(git diff:*)` removed | Test fails, names the missing entry | Negative test on a temp copy |
| R4 | Set with `"Bash(git push:*)"` added | Test fails | Negative test on a temp copy |
| R5 | Set with `Bash(rtk:*)` removed but `Bash(rtk git:*)` kept | Test fails | Negative test on a temp copy |
| R6 | `git diff --stat` for the prompt file | Empty | Owner or reviewer reads it |

Verify: run `python3 -m unittest discover -s tests`; the new test passes on the current prompt and the temp-copy cases fail as listed. Revert nothing in the prompt.

## References

- parent — `_bmad-output/initiative-tran-van-phuc-knowledge-base/tickets/epic-summary-gate-reliability/epic-summary-gate-reliability.md`, Notes (2026-12-21 decision)
- evidence — `_bmad-output/initiative-tran-van-phuc-knowledge-base/tickets/epic-summary-gate-reliability/epic-summary-gate-reliability-retrospective.md`, F11, TP-5, action item 6
- source — `docs/orchestration/coordinator-prompt.md`, Rate limits

## Notes

- Build hint: put the test in a new file `tests/test_coordinator_prompt.py` (stdlib `unittest`, `pathlib`, `shlex`; build the temp-copy inputs as strings in the test).
- Decision (2026-12-21, owner, epic Notes): needs a scope exception in the initiative file before the build, as 3.6 did. Do not start until it is recorded.
- Assumption: action item 6 is still undecided, so the set is pinned as it is today. If the owner accepts it first, the item moves to a follow-up story rather than widening this one.
