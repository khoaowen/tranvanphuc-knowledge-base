---
epic: epic-summary-gate-reliability
date: 2026-12-21
verdict: accepted-with-open-items
criteria: declared
headless: true
---

# Retrospective: Summary gate reliability

This is the second pass of this retrospective. The first pass (2026-12-18, interactive) covered stories 3.1 to 3.5 and recorded findings F1 to F7. The owner reopened the epic on 2026-12-19 for story 3.6, which closes F1. This pass (2026-12-21, headless) adds 3.6, the orchestration around it, and findings F8 to F16. Earlier findings keep their numbers and text. Updates are marked **Update 2026-12-21**.

## Epic summary

Epic file: [epic-summary-gate-reliability.md](epic-summary-gate-reliability.md). Requirements E3-R1 and E3-R2, with a `Done when` and the owner amendments of 2026-11-28 and 2026-12-08 in Notes. The 2026-12-19 Notes entry reopens the epic for 3.6. The initiative records the 3.6 scope exception (commit `0f74483`, initiative file "Scope exception extension — 2026-12-19 (story 3.6)").

| Ticket | Handle | status / state |
| --- | --- | --- |
| 3.1 | Gate honours owner-asserted annotations and decided omissions | done / done |
| 3.2 | Gate fix round, third-review findings E1-E6 | done / done |
| 3.3 | Reachable strict confirmation, paraphrase coverage, owner-release path | done / done |
| 3.4 | Owner decisions on model-coverage omissions | done / done |
| 3.5 | Owner caption-gap decisions hold under quote drift | done / done |
| 3.6 | A pending caption in either run blocks pair confirmation | **built** / review |

`pending_tickets` is empty. 3.6 is at `built`: the build finished it and it is merged to main (`d1b2dcc`, PR #24), but nobody has called it done yet.

**How the status was read.** `tickets.py status` fails on this epic folder with `story-gate-a-pending-caption-in-either-run-blocks-pair-confirmatio-code-review.md and ...-plan.md are both plans for ticket 6` (see F8). This run loaded `tickets.py` in memory and dropped the `ticket` key from files whose name ends in `-code-review.md`. It wrote nothing to disk. `status` and `trace` then ran clean.

**Ranges** (oldest first):

- 3.1: `2866b57e..dd911914`, 15 commits, 78 files
- 3.2: `dd911914..dcd2c22`, 12 commits, 22 files
- 3.3: `dcd2c22..35a3626~1`, 27 commits, 7 merges (6 measured), 37 files
- 3.4: `35a3626~1..67bd787`, 8 commits, 2 merges, 24 files. 3.4's plan records no `baseline_revision`, so this range comes from the commit subjects and the 3.5 baseline.
- 3.5: `67bd787..6364f7c`, 1 commit, 9 files
- 3.6: `d1b2dcc~1..d1b2dcc`, 1 squash commit, 10 files (+909/-19). The plan baseline `6332f8e` is on `HEAD`, but `32b5425` (#22) and `83adc4b` (#23) landed between the baseline and the squash. They are not 3.6 work, so this run measured the squash commit alone. The branch commits `e533c29` and `dcc0dd7` exist only on `story-3.6` (F14).

3.6 churn from `git_evidence.py`: `tests/test_gate_pending_pair.py` +286, the plan +222, the code-review report +147, the proposed patch +91, `decisions/inbox.md` +87, `scripts/owner_gate.py` +54/-6, `tests/test_gate_reachable.py` +16/-10, `tests/test_owner_gate.py` +4/-2, `tests/test_gate_quote_drift.py` +1/-1, `docs/review-summaries.md` +1.

**Trace** (`tickets.py trace`, with the F8 workaround): no uncovered IDs, no dangling covers, no OKRs or invariants declared. `plan_coverage` still reports E3-R1 and E3-R2 missing from the plans of 3.1, 3.2 and 3.3 (F3). 3.4 has no entry because its plan is a stub (F2). The 3.5 and 3.6 plans restate their IDs.

**Evidence inventory.**

- Read in full this pass: the epic file, `tickets.toml`, the 3.6 story, plan and code-review report, `decisions/inbox.md`, `docs/orchestration/decisions/README.md`, `docs/orchestration/coordinator-prompt.md`, `.github/workflows/lint-decisions.yml`, and the squash commit `d1b2dcc` with its message.
- Read in part: the frontmatter of every plan (risk, review, lenses), the first line of the proposed patch, and the inbox at `d1b2dcc~1`.
- Carried from the first pass: the 3.5 story and plan, the 3.4 stub plan, and the ranges 3.1 to 3.5. The 3.1, 3.2 and 3.3 stories and plans are still not read in full.
- Missing:
  - Worker session logs. `decisions/dispatch-log.md` and `decisions/dispatch-events.jsonl` are not committed. The 3.6 plan's Auto Run Result and the inbox are the only process record. This retrospective session's own tool denials are used as first-hand evidence for F11 and F12.
  - A previous-epic retrospective: epic 2 has none.
  - Run folders: only `arch-epic-summary-gate-reliability/`, which `status` reports as an unadopted `final` run.

## Findings

### Carried from the first pass (F1–F7)

**F1: Pair confirmation agrees when both runs leave the same caption pending (medium, defer).**
Source: [3.5 plan, Review Triage Log](tickets/story-gate-owner-caption-gap-decisions-hold-when-a-run-maps-eviden-plan.md) and Implementation Notes. Two runs that both leave one caption pending read `confirmed: true` on a shared `fail`. Rule 3.3's `confirm_full` is unchanged from main, and a stricter version broke 9 tests outside AD-1/AD-2. The result stays a `fail` with incomplete coverage, so it cannot publish. The matrix row for R4 is met only for the "uncovered in one run, covered in the other" case. This touches E3-R2's "confirmed by one full run" and needs an owner decision.
**Update 2026-12-21: closed by story 3.6.** The owner chose option 2 on 2026-12-19 ([3.6 story](tickets/story-gate-a-pending-caption-in-either-run-blocks-pair-confirmatio.md), Notes). `confirm_full` now lists `pending_captions_needed` and does not confirm while that list has entries. `RULES_VERSION` is `owner-gate-7` (`scripts/owner_gate.py:41`). Squash commit `d1b2dcc` (#24). The thorough four-lens review says "The core rule holds" for R1 to R6 ([code-review report](tickets/story-gate-a-pending-caption-in-either-run-blocks-pair-confirmatio-code-review.md), 2026-12-20). The real count of affected existing tests was 7, not 9 (inbox D-002). The owner approved all 7 changes and confirmed that approval (D-002 Resolution).

**F2: 3.4's plan is a five-line stub (low, accept with note).**
Source: [3.4 plan](tickets/story-gate-owner-decisions-on-model-coverage-omissions-plan.md). It has frontmatter only, with no intent block, verification or review log. The design lives in the architecture document ([arch-epic-summary-gate-reliability.md](arch-epic-summary-gate-reliability/arch-epic-summary-gate-reliability.md)) and in `_bmad-output/plan-3-4-owner-decides-model-coverage-omissions.md` (128 lines, added in commit range 3.4). The story file carries the requirements. I could not check 3.4's review history from its own plan.
**Update 2026-12-21:** unchanged. The plan is still a stub.

**F3: Plans 3.1, 3.2 and 3.3 do not restate E3-R1/E3-R2 (low, accept).**
Source: trace `plan_coverage`. The coverage gap is a traceability gap, not a behavior gap.
**Update 2026-12-21:** unchanged in this pass's trace. The 3.6 plan restates E3-R2.

**F4: 3.5 changes 3.4's `to-add` rule, with a known limit (low, accept).**
Source: [epic Notes, 2026-12-16](epic-summary-gate-reliability.md) and 3.5 Design Notes. A model-omission `to-add` now stops blocking only after the summary hash changes. Any byte change to the summary, even an unrelated one, returns a `to-add` to the coverage rule. The owner decided this on 2026-12-16. Plan lists each changed 3.4-era assertion in Implementation Notes, so nothing was silently weakened.

**F5: `owner_gate.py` is now a 1,789-line module (low, defer).**
Source: `scripts/owner_gate.py` at `HEAD`, with churn from each range (net +1,184 in 3.1, +119 in 3.2, +234 in 3.3, +216 in 3.4, +36 in 3.5). One module holds validation, reconciliation, pair confirmation and queue-state output. `tests/test_owner_gate.py` is 2,314 lines. No ticket asked for a split, and the plans deliberately kept the changes inside it (3.5 "Never" list). Worth a refactor ticket if the gate grows again.
**Update 2026-12-21:** the gate grew again. 3.6 added net +48, so `scripts/owner_gate.py` is now 1,837 lines and `tests/test_owner_gate.py` 2,316. 3.6 put its new tests in a separate suite (`tests/test_gate_pending_pair.py`, 286 lines), which slows the growth of the test file. The refactor trigger named above has fired. Still deferred, because no ticket exists.

**F6: Range attribution is noisy for 3.1-3.3 (info).**
Source: `git_evidence.py` output. The 3.1 range includes `_bmad/scripts/config_utils.py`, `setup.py` and `knowledge.py` churn from a BMad refresh. The 3.2 range includes a 412,863-line audit artifact (`gate-run8/review.md`). I counted gate files only when judging growth.

**F7: 3.5 got a `quick` review only (medium, defer).**
Source: 3.5 plan frontmatter (`review: quick`, `lenses_ran: [quick]`, `risk: high`). The plan's own revert checks cover R2, R3, R4, R9 and R20 and the review log shows three triaged findings (one defer, two patches). I did not run the `bmad-review` code lenses over the epic diff, so the cross-ticket boundaries in `owner_gate.py` were not independently reviewed here. Scope narrowed.
**Update 2026-12-21: still open, and the evidence for it is stronger.** On 3.6, the quick lens rejected the touching-captions grouping defect as low (3.6 plan, Review Triage Log). The thorough review graded the same defect medium, because the `pending_in` field shown to the owner was wrong. The owner then approved the fix (inbox D-009). The plan frontmatter shows the same pattern across the epic. Every ticket is `risk: high`, but 3.1 has `review: quick` and `lenses_ran: []`, 3.2 has `review: ''` and `lenses_ran: []`, and 3.5 has `review: quick`. Only 3.6 ran thorough lenses. See ticket proposal TP-4.

### New in this pass (F8–F16)

**F8: A code-review report beside the plan breaks `tickets.py` for the whole epic (medium, fix now).**
Source: the report's frontmatter (`ticket: '6'`, lines 1–11 of [the 3.6 code-review report](tickets/story-gate-a-pending-caption-in-either-run-blocks-pair-confirmatio-code-review.md)). `tickets.py` treats any `tickets/*.md` file without a leaf `type` and with a `ticket` key as a plan (`_bmad/method/scripts/tickets.py:356-363`). Two plans for one ticket raise an error (`:446-447`). Result: `status`, `trace` and `find` on this epic all exit 1. Sofia's board, the coordinator's "find ready stories" step and this retrospective all depend on those commands. The report was written under inbox D-008 (a new file, not a plan append), and its `ticket` key came from the plan-section template it copied. Fix: drop or rename the `ticket` key in the report, for example to `reviews_ticket` (a docs edit for Sofia or Amelia). Prevention: TP-1.

**F9: Inbox ids collided across branches, and renumbering at merge left stale references (medium, fix now).**
Source: the inbox at `d1b2dcc~1` holds one entry, `D-001 | fix-weekly-sync-test` (from #22, `32b5425`). Branch `story-3.6` had numbered its own entries from D-001, so the merge renumbered them D-002 to D-009. The squash message of `d1b2dcc` still uses the branch numbers. It names "decision inbox D-001" for the seven-test decision (now D-002), "D-002" for the baseline failure (now D-003), "D-006" for the Status enum (now D-007), and "D-008" for the row split (now D-009). Line 1 of the proposed patch file says "owner decision D-001, option R-A", but D-001 on main is the unrelated `fix-weekly-sync-test` entry. `scripts/lint_decisions.py:61-62` checks id uniqueness within one file only, so it cannot see a collision between branches. D-007 is also stamped 07:51, a minute before D-006 (07:52), which the 3.6 review rejected as cosmetic. Fix: correct the patch file's first line to D-002. Commit messages cannot be rewritten on main, so record the mapping D-001→D-002, D-002→D-003, D-006→D-007, D-008→D-009 for story 3.6 (this finding is that record). Prevention: TP-2.

**F10: Main was red at the 3.6 baseline, and no CI job runs the full suite (medium, defer the CI change for owner review).**
Source: `e6f6a27` (#20) added `.github/workflows/lint-decisions.yml` without updating the workflow list pinned in `test_weekly_sync.SecretsTest.test_workflow_scopes_key_and_forbids_claude_and_raw_check`. Main stayed red until `32b5425` (#22, inbox D-001). 3.6 was built on that red baseline (`6332f8e`) and carried a known failure through every verification (inbox D-003; 3.6 plan, Implementation Notes). The root cause is that no workflow runs `python3 -m unittest discover -s tests`. `lint-decisions.yml:35-36` runs only `tests.test_lint_decisions`, and none of `codeql.yml`, `secret-scan.yml`, `summarize-seed.yml` or `weekly-sync.yml` runs the full suite. The coordinator preflight added in `83adc4b` (#23) now blocks dispatch on a red main, but it runs only when the coordinator dispatches, not when a PR merges. D-003 still reads `open` in the inbox although #22 fixed the test. Fix now: the coordinator closes D-003 with a pointer to `32b5425`. Prevention: TP-3. It is a workflow change, so it needs owner review (AGENTS.md).

**F11: `claude -p` workers lost checks to silent permission denials (medium, partly addressed).**
Source: 3.6 plan, Verification and Auto Run Result: "`git status` and `git diff` are denied by this session's permissions". The worker rebuilt the boundary diff with Python `difflib` against two other checkouts, and it did not diff `videos/` at all. `83adc4b` (#23) now gives every worker a fixed `--allowedTools` set that includes `git status`, `git diff`, `git log`, `git show` and the `rtk` forms (coordinator-prompt.md, Rate limits). This retrospective session hit the same class of denial. These were denied: `git rev-parse --path-format=absolute --git-common-dir` (which the retrospective skill uses to find the project root in a worktree), `mkdir` under `/tmp`, the context-mode sandbox tool, and any Bash command that sets a shell variable or uses a `for` loop. The allowed set still lacks `git rev-parse`, `git merge-base` (which `evidence-gathering.md` uses for `--is-ancestor`) and `git branch`. Workers routed around each denial without reporting it. The 3.6 worker did list the skipped `videos/` diff, but nothing flags "verification substituted" in a machine-readable way. Prevention: TP-5, plus action item 6.

**F12: `rtk` rewrites git commands and their output (low, accept with a rule).**
Source: RTK.md (the user's global instructions) and coordinator-prompt.md ("Git is wrapped by rtk on this host, so without the `rtk` and `rtk git` rules git commands are denied in `claude -p` workers"; added in `83adc4b`). In this session the rewritten output differed from plain git. `git branch -a --contains dcc0dd7` printed `* `, `+ story-3.6` and `remote-only (1):`. `git show <sha> -- <path>` printed a one-line summary header and indented hunks with `@@` markers. A worker that parses that output, or pastes it as evidence, gets a format plain git never prints. Repository scripts call git through `subprocess`, so the hook does not rewrite them. Rule: when output feeds a parser or a recorded check, use `rtk proxy git ...` or a script, not the rewritten command. Prevention: action item 7 (a doc line). No deterministic check fits.

**F13: The 3.6 plan's Auto Run Result is stale after the follow-ups (low, fix now).**
Source: [3.6 plan](tickets/story-gate-a-pending-caption-in-either-run-blocks-pair-confirmatio-plan.md), Auto Run Result. It says "12/12 pass" for the story suite and "764 tests". The Implementation Notes and Plan Change Log of the same plan say 16 tests and 768. `grep -c "def test_" tests/test_gate_pending_pair.py` gives 16. Its "Review (quick lens, 7 findings)" section does not mention the thorough review's F2 and F3, which were applied. The squash message says "11 tests". Code-review patch F7 ("bring the plan's stale text in line") is ticked as applied, but it fixed only the lines it named. Fix: refresh the Auto Run Result. Lesson: a summary section that repeats counts goes stale with each append. TP-6 makes the check deterministic.

**F14: The 3.6 plan and patch cite commits that exist only on the story branch (low, defer).**
Source: the plan's Implementation Notes cite `e533c29` and `dcc0dd7`. The patch file's line 1 cites `dcc0dd7`. `git branch -a --contains dcc0dd7` lists only `story-3.6` (local and remote). PR #24 was squash-merged as `d1b2dcc`, so deleting the branch leaves those references dangling. The first-pass ranges in this document cite main commits, so they do not have this problem. Prevention: TP-7.

**F15: The owner-gated test change worked as designed (positive, accept).**
Source: inbox D-002 and D-006, and the 3.6 plan's R7 table. The story Notes said existing tests change only after the owner decides. The worker stopped on CRITICAL D-002. It listed each of the 7 tests with a reason, committed a verified proposed patch, and did not touch the tests. After the owner chose R-A, a resume applied the patch with a clean dry run, and the owner confirmed the decision (settling review finding F9). The R2 tests were also strengthened so that removing only the new term fails them (plan, "Resume 2026-12-20"). Keep this pattern for owner-scoped test changes.

**F16: The inbox Status enum has no resolved state (low, defer for owner decision).**
Source: `scripts/lint_decisions.py:22` allows `open`, `blocked` and `built-on-default`. The README lifecycle line (`docs/orchestration/decisions/README.md:29`) names `approved`, `challenged`, `applied` and `superseded`, so the two disagree. D-002 and D-009 record a resolution as "open (RESOLVED ...)" with a `Resolution` field the README does not define (D-007). A digest that reads the first word of Status counts D-002 and D-009 as open. No `decisions/archive/` folder exists, although the README says applied entries move there. Prevention: TP-8, which needs an owner decision between extending the enum and archiving.

### Diff-scope review

Scope narrowed. This pass did not rerun `bmad-review` over the epic diff. For 3.6 it relies on the thorough four-lens report (blind hunter, edge-case hunter, verification gap, intent alignment). That report's 9 findings are all ticked as resolved, applied or settled (report, "Follow-up 2026-12-20"). The boundary between tickets that 3.6 touches is `confirm_full` and `finalize` (3.3 to 3.5 code). The report checked that boundary: its rejected list covers interactions with 3.3's `_undecided`, 3.4's `to-add` and 3.5's coverage definition. The cross-ticket boundaries inside 3.1 to 3.5 remain unreviewed by any thorough pass (F7).

## Behavior verification

Exercised offline on `HEAD` (`d1b2dcc`, the same commit as `origin/main`; the local `main` ref is stale at `6332f8e`):

- `python3 -m unittest discover -s tests`: 787 tests, OK (158.3 s). The suite includes the 16 tests of `tests/test_gate_pending_pair.py`. The rise from the 768 in the 3.6 plan includes `tests/test_rate_limit_watchdog.py` growth from `83adc4b`. This run did not attribute the rest test by test. The D-003 failure is gone, so main is green.
- `scripts/owner_gate.py:41` is `RULES_VERSION = "owner-gate-7"`, as R6 requires.
- `tests/test_weekly_sync.py:688` now lists `lint-decisions.yml`, so the D-003 baseline failure is fixed on main by `32b5425`.
- `git diff --stat d1b2dcc~1 d1b2dcc` over `videos`, `scripts/fidelity.py`, `scripts/queue_state.py`, `scripts/review_summaries.py`, `scripts/draft_omissions.py` and `.github`: empty. The 3.6 **Never** boundary held, including the `videos/` path the worker could not diff (F11).

Not exercised: a real or paid gate run, and the owner's R7 read of the plan. The story assigns that read to the owner, and D-002's confirmation records it.

## Previous-retro follow-through

There is no previous-epic retrospective. The epic before this one (`epic-summary-source-audit`) has none, and epic 1 has none either. That is a missing file, not a list of settled items.

The first pass of this retrospective (2026-12-18) did commit action items, so this pass checks them too:

1. **Owner decision on F1** (owner, via Sofia). **Landed.** The owner chose option 2 on 2026-12-19 (3.6 story Notes), and story 3.6 shipped it (`d1b2dcc`).
2. **Run the full code-review lenses on 3.5** (owner, then Amelia). **No evidence found.** No 3.5 code-review report exists, and the 3.5 plan still shows `lenses_ran: [quick]`. 3.6's thorough review covered only 3.6's diff.
3. **Close 3.5 and the epic** (Sofia). **Landed.** The epic Notes record "Closed (2026-12-18, owner)", and `tickets.py status` shows 3.5 as `done / done`. The epic was then reopened for 3.6 (Notes, 2026-12-19).
4. **Spec reconciliation: point the `Done when` sentence to the amendment** (Sofia, optional). **No evidence found.** Epic file line 28 still reads "A qualified result cannot authorize release." with no pointer.
5. **Optional refactor ticket for `owner_gate.py` (F5) and a plan for 3.4 (F2)** (Sofia). **No evidence found.** `tickets.toml` has no such entry, and the 3.4 plan is still a stub.

## Action items

All items are proposals. This retrospective changes no status and edits no ticket, plan, script, test or workflow.

1. **Fix F8:** remove or rename the `ticket` key in the 3.6 code-review report so that `tickets.py status` runs again on this epic. Owner: Sofia (`bmad-agent-po`) or Amelia (`bmad-agent-dev`). Fix now, because it blocks the board for this epic.
2. **Fix F9's stale pointer:** change line 1 of the proposed patch file from "D-001" to "D-002". Owner: Amelia. Fix now.
3. **Close D-003** in the inbox with a pointer to `32b5425` (F10). Owner: the coordinator, at the next digest.
4. **Refresh the 3.6 plan's Auto Run Result** to 16 story tests, 768 full-suite tests and the thorough review (F13). Owner: Amelia. Fix now. It is docs only.
5. **Close 3.6 as done, and the epic,** after the owner confirms. Owner: Sofia.
6. **Process lesson, permission denials (F11):** when a worker replaces a planned check because of a denial, it logs an inbox entry (NORMAL) naming the check it lost and what it ran instead, rather than only noting it in prose. Owner: coordinator prompt maintainer. Proposed doc change to `docs/orchestration/coordinator-prompt.md`, Workers section. Also consider adding `"Bash(git rev-parse:*)" "Bash(git merge-base:*)" "Bash(git branch:*)"` to the allowed set, because the retrospective skill needs them.
7. **Process lesson, rtk (F12):** add one line to the coordinator prompt: output that a parser reads, or that is recorded as a check, comes from `rtk proxy git ...` or a script. Owner: coordinator prompt maintainer.
8. **Process lesson, baseline-red main (F10):** the coordinator preflight (already in `83adc4b`) stays. Additionally, a PR that adds a workflow updates `test_weekly_sync`'s pinned list in the same PR. TP-3 makes this enforced.
9. **Process lesson, inbox id collisions (F9):** until TP-2 lands, a worker on a branch takes the next id after the highest id on `origin/main` *and* on every open story branch, and the coordinator renumbers only at digest time, fixing every reference in the same commit. Owner: coordinator.
10. **Carried:** F7 (thorough review of 3.5 or of the 3.1–3.5 boundaries), F5 (refactor ticket for `owner_gate.py`), F2 (a pointer plan for 3.4) and first-pass item 4 (the `Done when` pointer). Owner: Sofia, when the owner wants them.

### Ticket proposals (deterministic checks; not implemented, not added to `tickets.toml`)

Sofia creates the ticket, and the owner approves its scope, before any build. Each check runs offline with stdlib `unittest`.

- **TP-1 (F8): The ticket tree stays readable.** A test that runs `tickets.py status` and `trace` on every `epic-*` folder under `_bmad-output/*/tickets/` and expects exit 0. Possibly also a lint rule that, inside a `tickets/` folder, only files named `*-plan.md` may carry a `ticket` frontmatter key. Fails today on this epic.
- **TP-2 (F9): Inbox ids are stable across a merge.** A lint mode, `lint_decisions.py --base <ref>`, that reads `decisions/inbox.md` at the merge base. It fails when any id present there has a different `story-key` or timestamp in the working copy (renumbering), or when a new id is lower than or equal to the base's highest id. Alternative for the owner: namespace ids by branch (`D-<story-key>-NNN`), which needs a README and regex change (`lint_decisions.py:15`). The CI job would pass the PR base. It touches `.github/workflows/lint-decisions.yml`, so it needs owner review.
- **TP-3 (F10): Every PR runs the full offline suite.** A workflow that runs `python3 -m unittest discover -s tests` on `pull_request` with `contents: read`, no secrets and no `GEMINI_API_KEY`, plus a posture test in `tests/test_weekly_sync.py` like the one D-001 added. It is a workflow change, so it needs owner review (AGENTS.md).
- **TP-4 (F7): High-risk plans record a thorough review.** A lint check over `*-plan.md` files. When frontmatter has `risk: high` and `status` is `built` or `done`, `lenses_ran` must contain a lens other than `quick`, or the plan must carry `review_waiver: <owner, date>`. Legacy plans 3.1, 3.2, 3.4 and 3.5 would need a waiver or a grandfather list the owner approves. Do not use an allow-list to hide new cases.
- **TP-5 (F11): The worker allowed-tools set is pinned.** A test that parses the `--allowedTools` line in `docs/orchestration/coordinator-prompt.md`. It asserts the line contains `Bash(rtk:*)`, `Bash(rtk git:*)`, `Bash(git status:*)` and `Bash(git diff:*)`, and that it never contains `git push`. If action item 6 is accepted, it also asserts `Bash(git rev-parse:*)` and `Bash(git merge-base:*)`.
- **TP-6 (F13): Plan test counts match the suite.** A test that, for each plan with a `## Auto Run Result`, takes the last "N/N pass" figure given for a named `tests/test_*.py` suite and compares N with the number of `def test_` in that file. Advisory first, because older plans may quote historical counts.
- **TP-7 (F14): Cited commits are reachable from main.** A check that every 7–40 hex token labelled as a commit in a plan that is `done` or `built` resolves with `git merge-base --is-ancestor <sha> origin/main`. Otherwise the plan names the squash commit next to the branch commit. It runs where git history is available; skip it in shallow clones.
- **TP-8 (F16): The inbox Status enum matches the README lifecycle.** A test that the Status values in `lint_decisions.py` `ENUMS` equal the set the README lifecycle names, after the owner picks one of two directions: extend the enum (`approved`, `applied`, `superseded`) or keep it and require archiving. It changes `scripts/lint_decisions.py`, so it needs an owner decision (D-007).

## Decision records

No decision passed the test. The 3.6 choices are local and reversible: the separate `pending_captions_needed` list (D-004), the `RULES_VERSION` bump (D-005) and the row split at every boundary (D-009). They are already recorded in the decisions folder (`decisions/inbox.md`) and in the plan's Design Notes. The first pass found the same for AD-1 to AD-3 and the 2026-12-16 owner decisions. No `adr-*.md` file is proposed.

## Acceptance verdict

**accepted-with-open-items**, criteria **declared**.

- `Done when`, first bullet: met. The story acceptance checks establish evidence labels (3.1), reproducible coverage and omission dispositions (3.1, 3.4, 3.5), and full confirmation on synthetic fixtures (3.3, 3.5, 3.6). Since 3.6, "confirmed" means every caption is settled or covered in both runs (R1 to R4, `tests/test_gate_pending_pair.py`).
- `Done when`, second bullet: met as amended. A qualified result can become publishable only through the dated, hash-bound owner release record of 3.3 (epic Notes, 2026-12-08). 3.6 did not touch `scripts/queue_state.py`, and no 2.9 rerun was needed.
- E3-R1: covered by 3.1 to 3.3. E3-R2: covered by 3.1 to 3.6. Trace shows no uncovered IDs.
- `pending_tickets` is empty. 3.6 is at `built` and still has to be marked done, so the machine verdict is not `rejected`.
- Open, not blocking acceptance: F8, F9 and F13 (fix now, docs only), F10 (CI gap, owner review), F11 and F16 (process), F7, F5 and F14 (deferred). F1 is closed. None of these breaks an epic criterion. F8 breaks the ticket tooling, not the gate's behaviour.

## Open questions

- Is a thorough review of the 3.1 to 3.5 boundaries still wanted, now that 3.6's thorough review checked the parts it touched (F7)?
- For inbox ids: should the owner choose stable-id lint (TP-2, first option) or branch-namespaced ids (TP-2, alternative)?
- For the Status enum: extend it, or archive resolved entries (F16, D-007)?
- Should a CI job running the full suite be added (TP-3)? It is a workflow change that needs owner review.

## Assumptions

Headless run, 2026-12-21. Every choice below was made without the user.

- The epic reference `epic-summary-gate-reliability` resolved by slug to `_bmad-output/initiative-tran-van-phuc-knowledge-base/tickets/epic-summary-gate-reliability/`.
- `tickets.py status` exited 1 (F8). Instead of stopping, this run read the status in memory, with the `ticket` key ignored on `*-code-review.md` files, and wrote nothing (inbox D-010). With that workaround, `pending_tickets` is empty, so the machine verdict is not forced to `rejected`.
- The existing retrospective was updated in place. F1 to F7 keep their numbers and text, and new findings start at F8 (inbox D-011).
- `HEAD` is `d1b2dcc` (= `origin/main`). The local `main` ref is behind at `6332f8e` and was ignored.
- The 3.6 range is the squash commit alone, because `32b5425` and `83adc4b` sit between the plan baseline and the squash and belong to other work.
- `bmad-review` was not rerun. The 3.6 thorough report stands in for the diff-scope review of 3.6 (inbox D-012).
- The ticket proposals TP-1 to TP-8 live only in this document. Adding them to `tickets.toml` would reopen the epic and is Sofia's job (inbox D-012).
- D-003 is left `open` in the inbox even though `32b5425` fixed it. Closing another session's entry is the coordinator's job (action item 3).
- The verdict **accepted-with-open-items** is the machine verdict. No human decision was taken in this run. Each action item and ticket proposal above is proposed, not applied.
