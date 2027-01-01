# Decision inbox

Format: [docs/orchestration/decisions/README.md](../docs/orchestration/decisions/README.md).

## D-001 | fix-weekly-sync-test | 2026-12-20 10:00
- **Question:** Commit e6f6a27 added lint-decisions.yml, so the workflow-list assertion in test_workflow_scopes_key_and_forbids_claude_and_raw_check fails. How should the test account for it?
- **Options:** A) Add the file to the expected list and add a dedicated posture test (no secrets, no GEMINI, no claude, read-only permissions) B) Only add the file name to the list C) Edit the workflow
- **Default taken:** A (keeps the "new workflow needs its posture checked" guarantee; owner approved as R-B; the workflow and scan_secrets.py stay untouched)
- **Severity:** HIGH
- **Reversible:** yes
- **Blast radius:** tests/test_weekly_sync.py only; relates to workflow gates, so the PR needs owner review
- **Branch/worktree:** fix-weekly-sync-test
- **Status:** built-on-default

## D-004 | story-3.6 | 2026-12-20 07:16
- **Question:** Where should the pending-caption result go in the pair confirmation?
- **Options:** A) A separate `pending_captions_needed` list (range plus the runs that leave it pending) that sets `confirmed: false`, also copied to the final result. B) A new `unresolved` field.
- **Default taken:** A (`finalize` turns any `unresolved` entry into the `unresolved` verdict, which R5 forbids)
- **Severity:** NORMAL
- **Reversible:** yes
- **Blast radius:** scripts/owner_gate.py `confirm_full`, `finalize`; docs/review-summaries.md
- **Branch/worktree:** story-3.6
- **Status:** built-on-default

## D-005 | story-3.6 | 2026-12-20 07:16
- **Question:** R6 says a result stored under the previous rules version is not reused. How?
- **Options:** A) Bump `RULES_VERSION` to `owner-gate-7` and move the two existing version pins (`test_gate_reachable.test_the_rules_version_is_pinned`, `test_gate_quote_drift` R18). B) Rely on the source hash in `rules_hash` alone and leave the version.
- **Default taken:** A (same pattern as 3.3 to 3.5; the version is what `queue_state` reads)
- **Severity:** NORMAL
- **Reversible:** yes
- **Blast radius:** scripts/owner_gate.py, two version-pin assertions
- **Branch/worktree:** story-3.6
- **Status:** built-on-default

## D-006 | story-3.6 | 2026-12-20 07:52
- **Question:** After stopping on D-002, the branch has 7 known test failures (owner-gated) plus the baseline failure of D-003. Commit it, and run the review step first?
- **Options:** A) Commit on story-3.6 without running the review step, with the failures and the stop recorded in the plan; do not push. B) Leave the work uncommitted. C) Run the review lenses first, then commit.
- **Default taken:** A (the user asked for a commit on story-3.6 and for CRITICAL to stop the story; a local commit is reversible and keeps the work safe)
- **Severity:** NORMAL
- **Reversible:** yes
- **Blast radius:** branch story-3.6 only; review of 3.6 still to run after the owner decides
- **Branch/worktree:** story-3.6
- **Status:** built-on-default

## D-007 | story-3.6 | 2026-12-20 07:51
- **Question:** The owner asked for D-002 to be marked resolved in this inbox. `scripts/lint_decisions.py` only accepts `open`, `blocked` or `built-on-default` as Status, and a CRITICAL entry must be `open` or `blocked`. The README lifecycle (`approved`, `applied`, archive) has no matching value either, so "resolved" fails lint. How should D-002 record it?
- **Options:** A) Keep `open` as the first word of Status, write RESOLVED right after it, and add a `Resolution` field; leave the linter alone. B) Add `resolved` (or `approved`/`applied`) to the linter's Status enum. C) Move D-002 to `decisions/archive/` now.
- **Default taken:** A (B changes a CI-checked tool outside story 3.6's scope; C is the coordinator's job per `docs/orchestration/coordinator-prompt.md`)
- **Severity:** LOW
- **Reversible:** yes
- **Blast radius:** decisions/inbox.md only; any digest tool that reads only the first word of Status sees D-002 as open
- **Branch/worktree:** story-3.6
- **Status:** built-on-default

## D-010 | retro-epic-3 | 2026-12-21 16:20
- **Question:** `tickets.py status` exits 1 on the epic folder: the 3.6 code-review report has a `ticket: '6'` frontmatter key, so the tool reads it as a second plan for ticket 6. The retrospective skill says to stop on a non-zero exit. Stop, or work around?
- **Options:** A) Load `tickets.py` in memory, ignore the `ticket` key on `*-code-review.md` files, write nothing, and record the failure as retrospective finding F8. B) Stop the retrospective as CRITICAL. C) Edit the report's frontmatter.
- **Default taken:** A (read-only and reversible; the epic's evidence is unchanged; C edits a tree file, which the retrospective must not do; B leaves the epic with no retro over a tooling defect with a known cause)
- **Severity:** HIGH
- **Reversible:** yes
- **Blast radius:** the retrospective's status and trace inputs only; every `tickets.py` verb on this epic still fails until F8 is fixed
- **Branch/worktree:** retro-epic-3
- **Status:** built-on-default

## D-011 | retro-epic-3 | 2026-12-21 16:25
- **Question:** A retrospective file already exists for epic 3 (2026-12-18, F1-F7). How should 3.6 and the orchestration lessons be added?
- **Options:** A) Update the file in place: keep F1-F7 with their text, mark changes as "Update 2026-12-21", close F1 with its evidence, add F8 onward, set `headless: true` and the new date. B) Write a second retrospective file. C) Rewrite the file from scratch.
- **Default taken:** A (the skill uses one fixed file name, and the user asked to keep earlier findings)
- **Severity:** NORMAL
- **Reversible:** yes
- **Blast radius:** epic-summary-gate-reliability-retrospective.md only
- **Branch/worktree:** retro-epic-3
- **Status:** built-on-default

## D-012 | retro-epic-3 | 2026-12-21 16:30
- **Question:** How should the ticket proposals and the diff-scope review be handled in a docs-only headless run?
- **Options:** A) Write the proposals (TP-1 to TP-8) only in the retrospective, not in `tickets.toml`, and use 3.6's thorough four-lens report as the diff-scope review instead of rerunning `bmad-review`. B) Add the proposals as `tickets.toml` entries. C) Rerun `bmad-review` over the whole epic diff.
- **Default taken:** A (new entries would reopen the epic and are Sofia's job after owner approval; the 3.6 review already covers the only diff since the first pass; the narrowing is recorded in the retrospective)
- **Severity:** NORMAL
- **Reversible:** yes
- **Blast radius:** epic-summary-gate-reliability-retrospective.md only. Inbox ids D-010 to D-012 may collide with ids taken on other open branches (retrospective F9)
- **Branch/worktree:** retro-epic-3
- **Status:** built-on-default

## D-013 | 3.7 | 2026-12-21 17:00
- **Question:** The story and scope exception say the build must not change `decisions/inbox.md`, but the run instructions require logging decisions there. Also the skill wants a plan file; the exception allows one new test file only.
- **Options:** A) Append this entry to the inbox as instructed and build only `tests/test_coordinator_prompt.py`, no plan file. B) Leave the inbox untouched and report decisions in chat only. C) Add a plan file under `_bmad-output/`.
- **Default taken:** A (the run instruction is explicit and its forbidden-file list omits the inbox; the exception's inbox clause is about the build's own artifacts; flagged for the owner)
- **Severity:** NORMAL
- **Reversible:** yes
- **Blast radius:** decisions/inbox.md, tests/test_coordinator_prompt.py
- **Branch/worktree:** story-3.7
- **Status:** built-on-default

## D-014 | story-3.8 | 2026-12-21 17:00
- **Question:** The local `main` ref has no `decisions/inbox.md`, so the last id on main could not be read. Which id should this story continue from?
- **Options:** A) Continue after D-012, the last id in this branch, which descends from main at f65bbb6. B) Wait for a human to confirm main's last id. C) Use a high id range to avoid collisions.
- **Default taken:** A (the branch history contains main's inbox; B is not allowed in an unattended run; C breaks the format's sequence)
- **Severity:** LOW
- **Reversible:** yes
- **Blast radius:** decisions/inbox.md ids only; another open branch may have taken D-013 onward (retrospective F9)
- **Branch/worktree:** story-3.8
- **Status:** built-on-default

## D-015 | story-3.8 | 2026-12-21 17:01
- **Question:** The build workflow normally writes a `*-plan.md` for the story, which this build's own test would scan, and R8 and the scope exception allow only the new test file. Write the plan file?
- **Options:** A) Write no plan file; record the run in this inbox and the final report. B) Write the plan file beside the story. C) Write it outside `_bmad-output/`.
- **Default taken:** A (R8 says the diff holds only the new test file; a plan with an Auto Run Result and suite figures would also become input to the new check)
- **Severity:** NORMAL
- **Reversible:** yes
- **Blast radius:** this story has no plan file; the HALT step writes nothing for it
- **Branch/worktree:** story-3.8
- **Status:** built-on-default

## D-016 | story-3.8 | 2026-12-21 17:02
- **Question:** Story R8 and Invariants say `decisions/inbox.md` must not change, but the run instruction requires logging decisions there. Which wins?
- **Options:** A) Append the entries to `decisions/inbox.md`, as the run instruction requires; entries are append-only and no existing one is edited. B) Skip logging. C) Log to a new file.
- **Default taken:** A (the explicit run instruction names this file and its lint)
- **Severity:** NORMAL
- **Reversible:** yes
- **Blast radius:** the commit holds the new test file and these inbox entries; the strict R8 check `git diff --stat` shows two files
- **Branch/worktree:** story-3.8
- **Status:** built-on-default

## D-017 | story-3.8 | 2026-12-21 17:03
- **Question:** The story names figures as `N/N pass` on a line with a suite name. How should a line with both a path and a `-p` pattern, or a figure like `12/16 pass`, be read?
- **Options:** A) Use the first suite name on the line and N from the first `N/M pass`. B) Require N to equal M. C) Use the last suite name.
- **Default taken:** A (simplest reading of R2 and R6; the real 3.6 plan has one suite per line)
- **Severity:** LOW
- **Reversible:** yes
- **Blast radius:** tests/test_plan_test_counts.py only
- **Branch/worktree:** story-3.8
- **Status:** built-on-default

## D-020 | coordinator-followup | 2026-12-21 18:00
- **Question:** The task names "TP-1" as the full-suite CI job, but the retrospective's TP-1 is the readable ticket tree and its TP-3 is the full-suite job. Which numbering do the tickets follow?
- **Options:** A) Follow the retrospective: TP-1 is the tree check (hitl false), TP-3 is the full-suite job (hitl true, workflow change), and the task's CI rule applies to every ticket that changes a workflow. B) Follow the task: mark the tree check as the CI ticket. C) Skip TP-1 until the owner clarifies.
- **Default taken:** A (the retrospective is the source of the findings; the task's intent, a hitl CI ticket, is met by 3.12 and 3.11; TP-3 was in the task's list either way)
- **Severity:** NORMAL
- **Reversible:** yes
- **Blast radius:** tickets 3.9, 3.11 and 3.12 only; no code
- **Branch/worktree:** coordinator-followup-20261221
- **Status:** built-on-default

## D-021 | coordinator-followup | 2026-12-21 18:01
- **Question:** TP-2 needs a lint change and a workflow change. One ticket or two?
- **Options:** A) Two stories: 3.10 (script and tests, hitl false) and 3.11 (workflow wiring, hitl true, after 3.10). B) One hitl story covering both. C) Lint only, wiring left unticketed.
- **Default taken:** A (keeps the workflow change isolated for owner review while the script part can be built and tested without it)
- **Severity:** NORMAL
- **Reversible:** yes
- **Blast radius:** tickets.toml order and ids 3.10 and 3.11
- **Branch/worktree:** coordinator-followup-20261221
- **Status:** built-on-default

## D-022 | coordinator-followup | 2026-12-21 18:02
- **Question:** With the owner's TP-8 choice (archive resolved entries), how does the Status enum, the TP-2 id check and the existing resolved entries interact?
- **Options:** A) Keep the enum unchanged. The base-id check counts `decisions/archive/*.md`, the linter warns on a `Resolution` entry left in the inbox, and moving D-002, D-003, D-008 and D-009 waits for the owner's approval inside story 3.15. B) Move the four entries now. C) Fail the lint on any resolved entry in the inbox.
- **Default taken:** A (this run creates tickets only and does not edit decision entries; a hard failure would break main until the move lands)
- **Severity:** NORMAL
- **Reversible:** yes
- **Blast radius:** stories 3.10 and 3.15 requirements; decisions/inbox.md is untouched except for these entries
- **Branch/worktree:** coordinator-followup-20261221
- **Status:** built-on-default

## D-023 | coordinator-followup | 2026-12-21 18:03
- **Question:** TP-4 would warn on legacy plans 3.1, 3.2, 3.4 and 3.5. How does the ticket treat them?
- **Options:** A) Advisory warning only, no allow-list, no waiver written by the build; the owner reviews or waives the legacy plans later, so the story is hitl true. B) Fail now with a grandfather list. C) Fail now and let the owner fix the plans first.
- **Default taken:** A (AGENTS.md forbids silencing a gate with allow-lists; waivers are owner decisions; the same advisory pattern is used by story 3.8)
- **Severity:** NORMAL
- **Reversible:** yes
- **Blast radius:** story 3.13 only
- **Branch/worktree:** coordinator-followup-20261221
- **Status:** built-on-default

## D-024 | coordinator-followup | 2026-12-21 18:04
- **Question:** Should the new stories be refined (`refined: true`) now, and does the coordinator treat them as buildable?
- **Options:** A) Write them as refined stories like 3.7 and 3.8, each noting that a scope exception in the initiative file is needed before build, and mark the two workflow stories (3.11, 3.12) as owner-review-first. B) Leave them as thin entries. C) Record the scope exception myself.
- **Default taken:** A (matches 3.7 and 3.8; C is an owner decision; `tickets.py next` lists 3.12 as ready because it has no `after`, so the coordinator must read `hitl: true` and the story Notes before dispatching)
- **Severity:** NORMAL
- **Reversible:** yes
- **Blast radius:** stories 3.9 to 3.15; the coordinator's ready list includes 3.12, which must not be dispatched
- **Branch/worktree:** coordinator-followup-20261221
- **Status:** built-on-default

## D-050 | story-3.10 | 2026-12-22 09:42
- **Question:** The plan's manual check renumbers an entry in a scratch clone, but the session denied the clone commands. How is the check done?
- **Options:** A) Renumber one entry in this worktree (D-010 to D-025), run `--base origin/main`, and restore it. B) Skip the check and rely on the temp-repository tests. C) Recreate the clone through another tool.
- **Default taken:** A (same observation on the real inbox; C would get around the denial). Result: exit 1, `D-010: present at origin/main but removed from inbox and archive`.
- **Severity:** NORMAL
- **Reversible:** yes
- **Blast radius:** verification of story 3.10 only
- **Branch/worktree:** story-3.10
- **Status:** built-on-default

## D-051 | story-3.10 | 2026-12-22 09:55
- **Question:** The story Description says the inbox is compared at the merge base, but R1 to R4 say at `<ref>`. The two differ when the base branch gained entries after the fork. Which is compared?
- **Options:** A) `<ref>` itself, as R1 says. B) `git merge-base <ref> HEAD`. C) Stop the story as a spec contradiction.
- **Default taken:** A (the requirements are the testable text, and B misses an id added to main since the fork, the F9 collision the story exists to catch; in a PR merge checkout both give the same result, so this is rated a wording mismatch, not a CRITICAL spec contradiction; the owner can overturn that)
- **Severity:** HIGH
- **Reversible:** yes
- **Blast radius:** `scripts/lint_decisions.py`; story 3.11 wiring; a local run on a branch behind its base fails until it merges the base
- **Branch/worktree:** story-3.10
- **Status:** built-on-default

## D-052 | story-3.10 | 2026-12-22 09:56
- **Question:** R2 names only the base inbox and the working inbox, and R6 does not say what a base with an archive but no inbox means. Where does the identity check apply?
- **Options:** A) Check every base id (inbox and archive) against working inbox and archive; a missing base inbox is empty, and base archive files still count. B) Check base inbox ids against the working inbox only, and ignore the base archive when the base has no inbox.
- **Default taken:** A (also catches a new entry that reuses an archived id, and keeps R5 true)
- **Severity:** NORMAL
- **Reversible:** yes
- **Blast radius:** `scripts/lint_decisions.py` and its base-mode tests; story 3.15 archiving
- **Branch/worktree:** story-3.10
- **Status:** built-on-default

## D-053 | story-3.10 | 2026-12-22 09:57
- **Question:** R3 requires a new id to be above the base's highest, but parallel workers get reserved id ranges (this run: D-050 to D-059). Once a higher range merges, a branch with a lower range fails. Should R3 allow that?
- **Options:** A) Build R3 as written and leave ranges to the coordinator. B) Fail only on reuse of an id, not on a lower new id.
- **Default taken:** A (R3 is explicit and owner-sourced; nothing runs `--base` in CI until story 3.11)
- **Severity:** HIGH
- **Reversible:** yes
- **Blast radius:** story 3.11; merge order or renumbering of open branches with lower ids
- **Branch/worktree:** story-3.10
- **Status:** built-on-default

## D-060 | story-3.9 | 2026-12-22 21:03
- **Question:** The story defines a leaf as any file with a `type` key, but `tickets.py` treats only `story`, `spike` and `bug` as leaves. A report with `type: code-review` and a `ticket` key passes the lint and is still read as a plan. Which definition does the lint use?
- **Options:** A) The story's: any `type` key is exempt. B) `tickets.py`'s: only the three leaf types are exempt. C) Stop the story as a spec contradiction.
- **Default taken:** A (R3 and R3b are explicit and catch the F8 file shape; the status and trace cases still fail on a real collision when they can run; rated a gap in the story's definition, not a CRITICAL contradiction; the owner can overturn that)
- **Severity:** HIGH
- **Reversible:** yes
- **Blast radius:** `tests/test_ticket_tree.py`; a typed report can still reach the tree unflagged by the lint
- **Branch/worktree:** story-3.9
- **Status:** built-on-default

## D-061 | story-3.9 | 2026-12-22 21:03
- **Question:** The story lists `decisions/inbox.md` under "Must not change", but the run instructions require logging decisions there. Is the inbox appended?
- **Options:** A) Append the entries; the invariant covers the build's own changes, not the worker decision log. B) Leave the inbox untouched and report decisions only in the plan.
- **Default taken:** A (the run instruction is direct and specific; only new entries are added)
- **Severity:** NORMAL
- **Reversible:** yes
- **Blast radius:** `decisions/inbox.md`
- **Branch/worktree:** story-3.9
- **Status:** built-on-default

## D-090 | story-3.15 | 2026-12-22 10:30
- **Question:** CI runs `lint_decisions.py decisions/inbox.md` only, and the story may not change the workflow. When is the archive linted and the cross-file id check run?
- **Options:** A) Linting `inbox.md` also lints `archive/*.md` beside it, and linting an archive file brings the inbox. B) Check the archive only when its files are passed as arguments.
- **Default taken:** A (R3 and R4 then hold in the existing CI command)
- **Severity:** NORMAL
- **Reversible:** yes
- **Blast radius:** scripts/lint_decisions.py. The workflow still runs only tests/test_lint_decisions.py, not the new archive tests
- **Branch/worktree:** story-3.15
- **Status:** built-on-default

## D-091 | story-3.15 | 2026-12-22 10:31
- **Question:** The scope exception for stories 3.9-3.15 names the linter, tests and an archive helper, but R7 requires a README change. Is the README edit in scope?
- **Options:** A) Make the docs-only README edit the story requires. B) Stop the story until the exception names the README.
- **Default taken:** A (the exception covers story 3.15, whose ticket names the README edit; the initiative non-goal is about the summary review tools)
- **Severity:** NORMAL
- **Reversible:** yes
- **Blast radius:** docs/orchestration/decisions/README.md
- **Branch/worktree:** story-3.15
- **Status:** built-on-default

## D-092 | story-3.15 | 2026-12-22 10:32
- **Question:** The review found that `docs/orchestration/coordinator-prompt.md` still says to move "applied" entries to the archive and does not mention the `Resolution` field or the archive script. Change it here?
- **Options:** A) Defer it and record it in the plan. B) Edit the prompt in this story.
- **Default taken:** A (it holds agent instructions, which this workflow does not patch from review, and the story does not name it)
- **Severity:** NORMAL
- **Reversible:** yes
- **Blast radius:** docs/orchestration/coordinator-prompt.md; until it is updated a coordinator may not add `Resolution` or run the script
- **Branch/worktree:** story-3.15
- **Status:** built-on-default

## D-100 | story-2.9 | 2026-12-21 18:00
- **Question:** `draft_omissions.py --model-omissions` needs a video dir holding `review.md`, but `review.md` lives only in the audit dir and copying to a scratch dir was not permitted. How to produce the omission entries?
- **Options:** A) Skip the helper, write the brief from `review.md` and name the exact command for the owner. B) Copy `review.md` into `videos/`. C) Hand-write JSON entries in the brief.
- **Default taken:** A (B would touch `videos/`; C risks wrong caption hashes)
- **Severity:** LOW
- **Reversible:** yes
- **Blast radius:** the brief only; `omissions-decided.json` is unchanged
- **Branch/worktree:** brief-2.9j-20261221
- **Status:** built-on-default

## D-101 | story-2.9 | 2026-12-21 18:01
- **Question:** How to group the 61 pending caption gaps in the brief?
- **Options:** A) Use the 10 windows from `gate-run9/record.md`, one decision block each. B) One block per gap (61). C) One block for all.
- **Default taken:** A (matches the record and the 300 s limit per entry; the 41-gap window is 133 s)
- **Severity:** LOW
- **Reversible:** yes
- **Blast radius:** `owner-brief-gate-run9.md` only
- **Branch/worktree:** brief-2.9j-20261221
- **Status:** built-on-default

## D-102 | story-2.9 | 2026-12-21 18:02
- **Question:** Should the brief recommend a disposition for each omission and gap?
- **Options:** A) List the choices with neutral considerations and leave every selection box empty. B) Recommend a disposition per item.
- **Default taken:** A (only the owner decides dispositions; the brief fills no disposition, rationale or date)
- **Severity:** NORMAL
- **Reversible:** yes
- **Blast radius:** the brief only
- **Branch/worktree:** brief-2.9j-20261221
- **Status:** built-on-default

## D-103 | story-2.9 | 2026-12-21 18:03
- **Question:** Where does the brief live and may it be committed with the run-9 audit files?
- **Options:** A) New file `owner-brief-gate-run9.md` in the `regenerated-2.9j` audit dir, committed on this branch, no push. B) Under `decisions/`. C) Do not commit.
- **Default taken:** A (the audit dir holds the run's evidence; no gate run, no `videos/` change, V-Qfwjo28Zg stays blocked)
- **Severity:** LOW
- **Reversible:** yes
- **Blast radius:** one new file plus these inbox entries
- **Branch/worktree:** brief-2.9j-20261221
- **Status:** built-on-default

## D-104 | story-2.9 | 2026-12-22 09:39
- **Question:** The task is to merge origin/main into this branch to resolve the `decisions/inbox.md` conflict, but both `git merge --no-ff --no-commit origin/main` and `git merge origin/main` were refused with "This command requires approval" in an unattended run. How to proceed?
- **Options:** A) Stop, leave the merge undone, log and report. B) Reproduce the merge with other git commands or by hand-editing main's entries into the inbox.
- **Default taken:** A (B would get around the approval gate, and a hand copy would not be a merge commit)
- **Severity:** CRITICAL
- **Reversible:** yes
- **Blast radius:** the branch still conflicts with origin/main; D-020..D-024 are not on it. Whoever runs the merge must keep them and D-100..D-104 unchanged.
- **Branch/worktree:** brief-2.9j-20261221
- **Status:** blocked

## D-105 | story-2.9 | 2026-12-22 12:00
- **Question:** The copied D-034 body names `D-030..D-034` as these same entries. Does "content unchanged except ids" cover that mention?
- **Options:** A) Renumber it to `D-100..D-104` too, leaving `D-020..D-024` as written. B) Renumber only the entry headings.
- **Default taken:** A (it refers to the renumbered entries, and the old ids would point elsewhere here)
- **Severity:** LOW
- **Reversible:** yes
- **Blast radius:** decisions/inbox.md only; D-104 keeps its historical `blocked` status, copied as is
- **Branch/worktree:** brief-2.9k-20261222
- **Status:** built-on-default

## D-110 | story-3.14 | 2026-12-23 09:00
- **Question:** Context, already resolved: which hex tokens in a plan count as cited commits in story 3.14? An earlier run on branch story-3.14 stopped on this (its D-070).
- **Options:** A) Only tokens after the word commit or commits. B) Every backticked 7 to 40 character hex token in a built or done plan. C) Add more trigger phrases.
- **Default taken:** B (owner decision on 2026-12-22, not a worker default; advisory warning only; story requirement adjusted)
- **Severity:** HIGH
- **Reversible:** yes
- **Blast radius:** story 3.14 requirement text and tests/test_plan_commit_refs.py
- **Branch/worktree:** story-3.14b
- **Status:** built-on-default

## D-111 | story-3.14 | 2026-12-23 09:01
- **Question:** Does a backticked hex token mean the whole backtick span, or also a hex word inside a longer span such as a range, a command or an abbreviated SHA-256?
- **Options:** A) The whole span is the token. B) Any hex word inside a backtick span.
- **Default taken:** A (B would also warn for abbreviated SHA-256 values that are not commits)
- **Severity:** NORMAL
- **Reversible:** yes
- **Blast radius:** tests/test_plan_commit_refs.py, advisory output only
- **Branch/worktree:** story-3.14b
- **Status:** built-on-default

## D-112 | story-3.14 | 2026-12-23 09:05
- **Question:** This run is limited to ids D-071..D-079, but origin/main already holds D-105, so `lint_decisions.py --base origin/main` fails every new entry. Which rule gives way?
- **Options:** A) Keep the assigned ids and accept the base-check failure; the plain lint passes. B) Renumber to D-106 and above, outside the assigned range. C) Change the linter.
- **Default taken:** A (the range is an explicit instruction; the clash is the one D-053 predicted; the lint-decisions workflow does not pass `--base` today)
- **Severity:** HIGH
- **Reversible:** yes
- **Blast radius:** this branch fails the base check until the entries are renumbered or the id rule changes
- **Branch/worktree:** story-3.14b
- **Status:** built-on-default

## D-130 | story-2.10 | 2026-12-23 10:00
- **Question:** Should the fix edit the 2.9j summary in place or write a new candidate?
- **Options:** A) New folder regenerated-2.9k, 2.9j untouched. B) Edit 2.9j in place.
- **Default taken:** A (epic 2 says preserve audit artifacts; gate run 9 evidence is bound to the 2.9j SHA-256)
- **Severity:** NORMAL
- **Reversible:** yes
- **Blast radius:** story 2.10 requirements only; no summary edited now
- **Branch/worktree:** po-summary-fix
- **Status:** built-on-default

## D-131 | story-2.10 | 2026-12-23 10:01
- **Question:** Where does the story go and how is it ordered against story 2.9?
- **Options:** A) Epic 2 as entry 10, listed before entry 9, after [8], entry 9 unchanged. B) Also make 2.9 depend on it. C) Backlog.
- **Default taken:** A (2.9 work lives in epic 2; changing 2.9 prerequisites was not asked, so which candidate 2.9 gates stays open)
- **Severity:** NORMAL
- **Reversible:** yes
- **Blast radius:** tickets.toml and one new story file
- **Branch/worktree:** po-summary-fix
- **Status:** built-on-default

## D-132 | story-2.10 | 2026-12-23 10:02
- **Question:** Does the bold question line above the 02:06:24 answer, which names iron-deficiency anaemia, also change?
- **Options:** A) Leave it; fix only the answer. B) Rewrite it too.
- **Default taken:** A (the request names the answer line; the question line does not attribute that wording to the viewer)
- **Severity:** LOW
- **Reversible:** yes
- **Blast radius:** one line of the future candidate
- **Branch/worktree:** po-summary-fix
- **Status:** built-on-default

## D-133 | story-2.10 | 2026-12-23 10:03
- **Question:** Can the story be marked refined with no human to approve it?
- **Options:** A) refined false with refine true on the entry. B) refined true.
- **Default taken:** A (only an approval sets refined true)
- **Severity:** LOW
- **Reversible:** yes
- **Blast radius:** story 2.10 shows as waiting for refinement approval
- **Branch/worktree:** po-summary-fix
- **Status:** built-on-default

## D-140 | story-3.11 | 2026-12-23 12:55
- **Question:** The run says to touch only the lint-decisions workflow and its posture test, but the build workflow needs a plan file and the run needs this inbox. Which files may the commit hold?
- **Options:** A) The two named files, plus the story's plan file and these inbox entries. B) The two named files and the inbox, with no plan file. C) The two named files only.
- **Default taken:** A (the limit is read as the code scope; stories 3.10, 3.14 and 3.15 committed their plan the same way, and the ticket tree reads the story's state from it)
- **Severity:** NORMAL
- **Reversible:** yes
- **Blast radius:** `git diff --stat` shows four files, not the two that R5's check names
- **Branch/worktree:** story-3.11
- **Status:** built-on-default

## D-141 | story-3.11 | 2026-12-23 12:56
- **Question:** Which base does CI pass to `--base`, and how much history does the checkout fetch?
- **Options:** A) `origin/$GITHUB_BASE_REF` with `fetch-depth: 0`. B) `github.event.pull_request.base.sha`. C) `HEAD^1` with `fetch-depth: 2`.
- **Default taken:** A (R1 says the PR base ref; the runner sets the variable, so no expression is pasted into the shell; depth 0 fetches the base branch and is what secret-scan.yml uses; the owner confirms the depth in review)
- **Severity:** HIGH
- **Reversible:** yes
- **Blast radius:** `.github/workflows/lint-decisions.yml`; re-running an old PR check after the base gained ids fails until the branch is updated. The id rule of D-053 is now enforced on every PR that triggers this workflow
- **Branch/worktree:** story-3.11
- **Status:** built-on-default

## D-142 | story-3.11 | 2026-12-23 12:57
- **Question:** The lint step also runs on push and manual runs, which have no PR base, and it is skipped when the inbox file is missing. How is the base mode added?
- **Options:** A) A separate pull-request step with `--base` and no file check, and the plain step kept for the other events. B) One step with a shell condition. C) Drop the push and manual triggers.
- **Default taken:** A (no shell logic in the workflow; a PR that deletes the inbox now fails instead of skipping the lint; C narrows the existing gate)
- **Severity:** NORMAL
- **Reversible:** yes
- **Blast radius:** `.github/workflows/lint-decisions.yml` and its posture test; a direct push gets no base check
- **Branch/worktree:** story-3.11
- **Status:** built-on-default

## D-150 | story-3.12 | 2026-12-23 14:24
- **Question:** Story 3.12 contradicts an existing CI guard. R5 allows no network step beyond checkout and Python setup, but `tests/test_scan_secrets.py` line 52 raises on import when `CI` is set and the pinned secret scanner is not installed, and the scanner is a download. A workflow that follows R1 and R5 fails on every pull request. Which rule gives way?
- **Options:** A) Amend R5 to allow one more step, `python scripts/scan_secrets.py bootstrap`, as secret-scan.yml does (checksum-verified download, no secret). B) Clear `CI` for the suite step, so the real-scanner tests skip. C) Change the guard in `tests/test_scan_secrets.py`, for example to skip in this workflow only.
- **Default taken:** A (recommended only, not applied: the story is stopped, because A changes an owner requirement, and B and C weaken a security guard whose comment says never to let CI pass with those tests skipped)
- **Severity:** CRITICAL
- **Reversible:** yes
- **Blast radius:** story 3.12 is not built; no pull request runs the full suite until this is decided. The attempted change is saved as a patch beside the story's plan
- **Branch/worktree:** story-3.12
- **Status:** blocked

## D-151 | story-3.12 | 2026-12-23 14:47
- **Question:** D-150 is resolved: the owner chose its option A on 2026-12-23, so story 3.12 is no longer blocked. How is that applied, given that D-150 itself stays unedited?
- **Options:** A) Amend R5 to allow exactly one more step, `python scripts/scan_secrets.py bootstrap`, assert that step and nothing else beyond checkout and Python setup in the posture test, leave the guard in `tests/test_scan_secrets.py` as it is, and record the resolution here. B) Also add a `Resolution` field to D-150 and archive it.
- **Default taken:** A (owner decision and run instruction; D-150 keeps its `blocked` status until the owner has it closed and archived)
- **Severity:** HIGH
- **Reversible:** yes
- **Blast radius:** R5 and its index line in `tickets.toml`, `.github/workflows/offline-suite.yml`, `tests/test_weekly_sync.py`; every pull request now downloads the pinned scanner once more. A digest that reads only D-150 still shows it as blocked
- **Branch/worktree:** story-3.12
- **Status:** built-on-default

## D-160 | story-3.13 | 2026-12-23 16:23
- **Question:** The owner expects legacy plans 3.1, 3.2, 3.4 and 3.5 to warn, but R1 scans `*-plan.md` only. Story 3.4's `*-plan.md` is a pointer with no `risk`; its real plan is `_bmad-output/plan-3-4-owner-decides-model-coverage-omissions.md` (`risk: high`, `lenses_ran: [quick]`). Should the test reach it?
- **Options:** A) Follow R1 as written, so 3.4 does not warn. B) Also scan `plan-*.md`. C) Move or rename the 3.4 plan.
- **Default taken:** A (R1 is explicit, and R7 forbids editing plans; widening the scan is an owner requirement change)
- **Severity:** NORMAL
- **Reversible:** yes
- **Blast radius:** `tests/test_plan_review_lenses.py`; no `plan-*.md` is checked. A second finished high-risk, quick-only plan is missed the same way: `_bmad-output/initiative-tran-van-phuc-knowledge-base/plan-pipeline-secret-leak-prevention.md`. The test does warn for 3.3 and for high-risk plans in other epics
- **Branch/worktree:** story-3.13
- **Status:** built-on-default

## D-161 | story-3.13 | 2026-12-23 16:23
- **Question:** Deleting the leftover `story-every-pr-runs-the-full-offline-suite-plan.patch`, as the owner asked, leaves a link to it in the 3.12 plan. Fix the link?
- **Options:** A) Leave the plan unedited. B) Edit the 3.12 plan to drop the link.
- **Default taken:** A (R7 says the build edits no plan; the patch stays readable in git history)
- **Severity:** NORMAL
- **Reversible:** yes
- **Blast radius:** one dead link in the 3.12 plan
- **Branch/worktree:** story-3.13
- **Status:** built-on-default

## D-170 | story-2.10 | 2026-12-23 16:59
- **Question:** The unattended build cannot copy the 120 KB 2.9j summary into `regenerated-2.9k/`, because the shell copy needs approval. How should story 2.10 proceed?
- **Options:** A) Stop as blocked; rerun with `cp` allowed, or after the owner makes the copy. B) Retype the whole file with the file-writing tool and check it with `diff`. C) Write the copy through a script or redirect.
- **Default taken:** A (C would sidestep the approval check; B risks silent changes to a publication candidate that must otherwise be identical)
- **Severity:** HIGH
- **Reversible:** yes
- **Blast radius:** story 2.10 is not built and V-Qfwjo28Zg stays blocked; the resume command and drafted text are in the 2.10 plan
- **Branch/worktree:** story-2.10
- **Status:** blocked

## D-171 | story-2.10 | 2026-12-23 17:30
- **Question:** D-170 blocked story 2.10 because the shell copy needed approval. How was it resolved?
- **Options:** A) Copy with `python3` `shutil.copyfile`, verify SHA-256 equality before editing, then edit the 2.9k copy only. B) Stay blocked until `cp` is allowed.
- **Default taken:** A (owner decision 2026-12-23; python3 is in the allowed tool set)
- **Severity:** HIGH
- **Reversible:** yes
- **Blast radius:** resolves D-170; 2.9k candidate created, only lines 323 and 721 differ from 2.9j; new SHA-256 1b2ce6b1ba7e00979e5b51d275adf73089efcaf6efc13b938feb7076f9ca62e8; reviews bound to 2.9j are void for it; no independent review run; V-Qfwjo28Zg stays blocked
- **Branch/worktree:** story-2.10
- **Status:** built-on-default

## D-180 | omissions-2.9 | 2026-12-23 21:00
- **Question:** The owner gave model-omission decisions A1 01:20:23-01:20:32, A2 01:38:03-01:38:35, A3 02:08:05-02:08:13 and A4 04:12:21-04:12:29 (all accepted-omitted, 2026-12-23, source owner). Each lies inside an existing caption-gap entry (draft-016, draft-020, draft-025, draft-049), and the instruction says an overlapping range must not be forced. Should they be added?
- **Options:** A) Hold A1-A4 and add only B1-B10. B) Add A1-A4 as `kind: model-omission` entries; docs/review-summaries.md says caption and model-omission entries are separate, a passage that is both needs both, and they raise no conflict.
- **Default taken:** A (the instruction is explicit; the rationales are kept below)
- **Severity:** CRITICAL
- **Reversible:** yes
- **Blast radius:** the four model omissions stay undecided in the decisions file. Rationales: A1 one viewer's self-reported outcome inside a letter, the doctor makes no claim, publishing it would put a health outcome on a page that carries no medical advice; A2 the doctor's own childhood nutrient list, the summary stays self-contained without it; A3 the carotene premise is stated correctly in the 2.9k candidate summary, the remaining detail is not needed; A4 the doctor gives no mechanism (very complicated), adding it would state a clinical mechanism he did not explain. Check the ends when adding them: decision ranges are end-exclusive, so an omission whose last caption is at the stated end second needs an end one second later
- **Branch/worktree:** omissions-2.9
- **Status:** blocked

## D-181 | omissions-2.9 | 2026-12-23 21:01
- **Question:** The instruction names videos/<V-Qfwjo28Zg dir>/omissions-decided.json, but no such file exists; the one holding 63 entries is in the audit folder regenerated-2.9j. Which file gets the new entries?
- **Options:** A) Append to audit/V-Qfwjo28Zg/regenerated-2.9j/omissions-decided.json. B) Create a file under videos/.
- **Default taken:** A (it holds the 63 entries the instruction says to keep; nothing under videos/ changes)
- **Severity:** HIGH
- **Reversible:** yes
- **Blast radius:** B1-B10 appended as owner-B01..owner-B10 under the owner's one-task override of the AGENTS.md owner-decision rule; caption entries bind caption hashes, not a summary, so they also hold for 2.9k; no gate run, no status change
- **Branch/worktree:** omissions-2.9
- **Status:** built-on-default

## D-182 | omissions-2.9 | 2026-12-23 21:30
- **Question:** D-180 held model-omission decisions A1-A4 because they overlap caption-gap entries. How was it resolved?
- **Options:** A) Add A1-A4 as `kind: model-omission` entries beside the caption-gap entries. B) Keep holding them.
- **Default taken:** A (the owner resolved D-180: add A1-A4 now; docs/review-summaries.md keeps the two kinds separate, so an overlap is not a conflict)
- **Severity:** LOW
- **Reversible:** yes
- **Blast radius:** owner-A01..owner-A04 appended to audit/V-Qfwjo28Zg/regenerated-2.9j/omissions-decided.json, accepted-omitted, 2026-12-23, source owner, rationales as saved in D-180. Each end is one second after the owner's stated last caption because decision ranges are end-exclusive: 01:20:33, 01:38:36, 02:08:14, 04:12:30. D-180 is not edited; no other entry changed; no gate run
- **Branch/worktree:** omissions-2.9
- **Status:** built-on-default

## D-190 | gate-2.9k | 2026-12-23 22:00
- **Question:** The owner said yes to one paid gate run 10 on regenerated-2.9k with 2.9k annotations.json and omissions-decided.json, but 2.9k holds only summary.md. The only ledger (regenerated-2.9j/annotations.json) and its 11 owner approvals are bound to the 2.9j summary SHA-256. How should run 10 proceed?
- **Options:** A) Stop without launching; the owner supplies a 2.9k ledger with approvals bound to SHA-256 1b2ce6b1ba7e00979e5b51d275adf73089efcaf6efc13b938feb7076f9ca62e8. B) Run with the 2.9j ledger. C) Run without a ledger. D) Rebind the 2.9j ledger to the 2.9k hash.
- **Default taken:** A (B is refused by the script before any model call: offline preflight gives 1 ledger error and 11 unbound approvals; C is not run 9's setup; D writes owner approvals the owner did not give)
- **Severity:** CRITICAL
- **Reversible:** yes
- **Blast radius:** gate run 10 not started, no model call, nothing paid, the owner's yes is unused; no gate-run10 folder, review or verdict exists; V-Qfwjo28Zg stays blocked
- **Branch/worktree:** gate-2.9k
- **Status:** blocked
- **Resolution:** the owner (Khoa) agreed on 2026-12-23 that the same 11 approvals (ann-001..ann-011) are re-bound to the 2.9k hash and that run 10 uses the 2.9j omissions-decided.json, and confirmed yes to the single paid run. See D-191.

## D-191 | gate-2.9k | 2026-12-23 21:45
- **Question:** May each of the 11 owner approvals be re-bound from the 2.9j summary hash to the 2.9k hash, given that lines 323 and 721 changed?
- **Options:** A) Re-bind all 11. B) Hold back any entry whose wording touches the changed content, and stop.
- **Default taken:** A (every anchor is on an unchanged line: 520, 633, 654, 689 three times, 738, 333, 343, 435 and 780; the closest is ann-009, line 343, which names the same viewer as line 323 but states only the outcome, which did not change)
- **Severity:** HIGH
- **Reversible:** yes
- **Blast radius:** audit/V-Qfwjo28Zg/regenerated-2.9k/annotations.json and a byte-identical omissions-decided.json; anchors, rationales, approved_by and approved_at are as in 2.9j, and a top-level note names the 2026-12-23 owner agreement, so approved_at still shows the original 2026-12-08 approval; offline check 11 valid, 0 errors, 77 decisions valid; carries the owner agreement, no new approval
- **Branch/worktree:** gate-2.9k
- **Status:** built-on-default

## D-192 | gate-2.9k | 2026-12-23 22:57
- **Question:** Gate run 10 on 2.9k gave provisional fail: no failing claim and no concern, but 4 new undecided model omissions and 54 pending caption gaps. How should story 2.9 proceed?
- **Options:** A) Keep V-Qfwjo28Zg blocked; the owner decides the 4 omissions and the open captions, then gives a separate yes for another run. B) Run the gate again now. C) Apply 2.9k anyway.
- **Default taken:** A (one paid run was approved and it is used; only the owner decides omissions; C is not allowed without a gate pass)
- **Severity:** HIGH
- **Reversible:** yes
- **Blast radius:** V-Qfwjo28Zg stays blocked, videos/ unchanged. Omissions to decide: 00:48:17-00:48:22, 01:39:15-01:39:23, 02:20:10-02:20:24, 04:52:51-04:52:58. The pending gaps moved again between runs 9 and 10 because the model quotes different captions, so deciding only these 54 may leave others open next time; docs/review-summaries.md has `draft_omissions.py --reviewed`, which drafts every caption no gap entry covers yet. Record: audit/V-Qfwjo28Zg/regenerated-2.9k/gate-run10/
- **Branch/worktree:** gate-2.9k
- **Status:** blocked

## D-200 | draft-omissions-2.9k | 2026-12-24 06:20
- **Question:** `draft_omissions.py` reads one folder holding summary.md, transcript.md, review.md and the decisions file, and no such folder exists for run 10. Which drafts should the owner get, and how, without touching videos/ or omissions-decided.json?
- **Options:** A) Run `--model-omissions` and `--reviewed` on copies in a temporary folder and save both outputs as regenerated-2.9k/omissions-draft-run10.json. B) Run the default mode on the copies without the decisions file, which drafts only the 54 pending gaps.
- **Default taken:** A (D-192 and the docs point to `--reviewed`; it covers all 54 pending gaps and also the captions no gap entry covers yet, so a later run quoting different captions leaves fewer new gaps)
- **Severity:** LOW
- **Reversible:** yes
- **Blast radius:** two new files in audit/V-Qfwjo28Zg/regenerated-2.9k/: omissions-draft-run10.json (4 model-omission and 32 reviewed entries, all blank) and owner-brief-gate-run10.md (suggestions only); no decision recorded
- **Branch/worktree:** draft-omissions-2.9k
- **Status:** built-on-default

## D-230 | gate-2.9l | 2026-12-24 06:45
- **Question:** The 11 owner approvals are bound to the 2.9k summary, and the owner's stated re-binding agreement of 2026-12-23 was for 2.9k. May they be re-bound to the 2.9l hash, given that lines 357 and 733 changed?
- **Options:** A) Re-bind all 11 as the coordinator instructed, and say in the ledger what the owner agreed to. B) Stop until the owner states the agreement for 2.9l.
- **Default taken:** A (every anchor is on an unchanged line: 520, 633, 654, 689 three times, 738, 333, 343, 435 and 780; none touches line 357 or 733)
- **Severity:** HIGH
- **Reversible:** yes
- **Blast radius:** audit/V-Qfwjo28Zg/regenerated-2.9l/annotations.json; only the summary hash and the top-level note differ from 2.9k's, and approved_at still shows the original 2026-12-08 approval; the owner should confirm the re-binding for 2.9l before any publication; offline check 11 valid, 0 errors
- **Branch/worktree:** gate-2.9l
- **Status:** built-on-default

## D-231 | gate-2.9l | 2026-12-24 06:45
- **Question:** The owner replied 'accept as recommended' to the run 10 brief, but the brief gave no recommendation for model-002 (01:39:15-01:39:24, relayed report that a child studies better). What is recorded for it?
- **Options:** A) `accepted-omitted` as the coordinator's default, marked as such in the entry. B) Leave it undecided, which blocks the gate if it is reported again.
- **Default taken:** A (coordinator's instruction)
- **Severity:** HIGH
- **Reversible:** yes
- **Blast radius:** one entry in audit/V-Qfwjo28Zg/regenerated-2.9l/omissions-decided.json, whose source and rationale say it is a coordinator default; run 11 did not report this omission; the owner should confirm or replace it before any publication
- **Branch/worktree:** gate-2.9l
- **Status:** built-on-default

## D-232 | gate-2.9l | 2026-12-24 08:05
- **Question:** Gate run 11 on 2.9l gave provisional fail: no failing claim and no concern, but 1 new undecided model omission and 37 pending caption gaps. How should story 2.9 proceed?
- **Options:** A) Keep V-Qfwjo28Zg blocked; the owner decides the omission and the open captions, then gives a separate yes for another run. B) Run the gate again now. C) Apply 2.9l anyway.
- **Default taken:** A (one paid run was approved and it is used; only the owner decides omissions; C is not allowed without a gate pass)
- **Severity:** HIGH
- **Reversible:** yes
- **Blast radius:** V-Qfwjo28Zg stays blocked, videos/ unchanged. To decide: model omission 01:28:11-01:28:28, and the captions of drafts reviewed-007, 010, 029 and 030, which hold all 37 gaps. The other 17 undecided `reviewed` drafts had no gap in runs 10 or 11 but can open in a later run, so deciding all 21 at once avoids that. Record: audit/V-Qfwjo28Zg/regenerated-2.9l/gate-run11/
- **Branch/worktree:** gate-2.9l
- **Status:** blocked

## D-240 | gate-2.9l-r12 | 2026-12-24 22:27
- **Question:** Draft reviewed-027 (03:37:08-03:38:23, breathing exercises for bác Nghiên, who has COPD) gives reasons for the techniques that the 2.9l summary does not state. Lines 559-561 give the steps only. Missing: slow pursed-lip breathing out makes a back pressure that pushes out trapped stale air and CO2; belly breathing draws air to the bottom of the lungs; the one-beat hold gives cells time to exchange oxygen; the 7-second hold calms a tense nervous system. Is it recorded as `reviewed` or added to the summary?
- **Options:** A) Withhold it and do not start gate run 12. The owner then picks A1) `reviewed`: the steps are enough, the summary does not change, and run 12 can start; or A2) `to-add`: add the reasons, attributed to the commentary, which makes a new summary, so the 31 `reviewed` entries and the 11 approvals must be bound again before a run. B) Record it as `reviewed` under the general reply and run the gate.
- **Default taken:** A (the owner's safeguard says to withhold a window with uncovered health content and not to run; no earlier run reported these reasons as an omission, so A1 is also defensible)
- **Severity:** HIGH
- **Reversible:** yes
- **Blast radius:** gate run 12 not started, no paid call, no gate-run12 folder; V-Qfwjo28Zg stays blocked, videos/ unchanged. reviewed-027 is the only caption range with no gap decision; the other 21 items are recorded and the offline check gives 0 errors
- **Branch/worktree:** gate-2.9l-r12
- **Status:** blocked
- **Resolution:** 2026-12-24, by the coordinator, not the owner directly: A1, reviewed-027 is recorded as `reviewed`, with no change to the summary. The owner's 2026-12-23 reply 'Accept and yes' covered all 21 drafts including this one, and the withhold rule was the coordinator's own, not the owner's as written above. That the missing reasons are explanatory detail is a coordinator judgement for the owner to confirm (D-250).

## D-241 | gate-2.9l-r12 | 2026-12-24 22:27
- **Question:** `draft_omissions.py --model-omissions` numbers the run 11 omission (01:28:11-01:28:29) model-003, but model-003 already names a run 10 omission that was added to the 2.9l summary. Which id does the decision get?
- **Options:** A) model-005, the next number not used in the run 10 brief. B) Keep the drafted model-003.
- **Default taken:** A (the id is only a label for the gate, and reusing model-003 would confuse the README and the run 11 record)
- **Severity:** LOW
- **Reversible:** yes
- **Blast radius:** one id in audit/V-Qfwjo28Zg/regenerated-2.9l/omissions-decided.json; range and evidence are as drafted
- **Branch/worktree:** gate-2.9l-r12
- **Status:** built-on-default

## D-250 | gate-2.9l-r12 | 2026-12-24 22:31
- **Question:** reviewed-027 (03:37:08-03:38:23) was withheld in D-240 because the 2.9l summary gives the breathing steps but not the reasons for them. The coordinator now says the owner's 2026-12-23 reply covers it. How is it recorded?
- **Options:** A) `reviewed`, dated to the owner's reply, with the missing reasons and the coordinator's judgement stated in the entry. B) Keep it withheld until the owner answers on this window by name.
- **Default taken:** A (coordinator's instruction; the reply accepted all 21 drafts as recommended, and no earlier run flagged the reasons)
- **Severity:** HIGH
- **Reversible:** yes
- **Blast radius:** one entry in audit/V-Qfwjo28Zg/regenerated-2.9l/omissions-decided.json (now 112 decisions, offline check 0 errors); gate run 12 can start. The owner should confirm it before any publication; if the owner prefers `to-add`, the summary changes and the approvals must be bound again
- **Branch/worktree:** gate-2.9l-r12
- **Status:** built-on-default

## D-251 | gate-2.9l-r12 | 2026-12-24 23:43
- **Question:** Gate run 12 on 2.9l gave provisional fail: all captions are decided, but claim c499 fails ('GSGS' in the captions, GSSG in the summary) and model omission 02:50:57-02:51:05 (a viewer's family felt better and a child studied better after vitamin D) is undecided. How should story 2.9 proceed?
- **Options:** A) Keep V-Qfwjo28Zg blocked; the owner reviews the GSGS contradiction for ann-006 and decides the omission, then gives a separate yes for another run. B) Run the gate again now, hoping the reviewer does not report GSGS, as in runs 9 to 11. C) Apply 2.9l anyway.
- **Default taken:** A (one paid run was approved and it is used; only the owner can review the contradiction or decide the omission; C is not allowed without a gate pass)
- **Severity:** HIGH
- **Reversible:** yes
- **Blast radius:** V-Qfwjo28Zg stays blocked, videos/ unchanged. ann-006 needs a `contradiction_review` with its own owner approval; its rationale already says the captions read 'GSGS', but the gate does not count that as a review. The summary need not change unless the owner picks `to-add` for the omission. Record: audit/V-Qfwjo28Zg/regenerated-2.9l/gate-run12/
- **Branch/worktree:** gate-2.9l-r12
- **Status:** blocked

## D-260 | prep-run13 | 2026-12-24 23:59
- **Question:** The owner stated on 2026-12-23 that the run 12 model omission 02:50:57-02:51:05 is accepted-omitted. How is it written, given that a decided range excludes its end second?
- **Options:** A) model-006 with range 02:50:57-02:51:06, the form `draft_omissions.py` uses, so that it contains the whole omission. B) Range 02:50:57-02:51:05 as quoted, which would leave the omission undecided.
- **Default taken:** A (same captions the owner decided on; `source` and `rationale` cite the reply)
- **Severity:** LOW
- **Reversible:** yes
- **Blast radius:** one new entry in audit/V-Qfwjo28Zg/regenerated-2.9l/omissions-decided.json (now 113 decisions); no other entry changed
- **Branch/worktree:** prep-run13
- **Status:** built-on-default

## D-261 | prep-run13 | 2026-12-24 23:59
- **Question:** The owner said yes to a contradiction review on ann-006 for c499. What evidence and approval time does it record?
- **Options:** A) The one quote and time range of run 12's finding, `approved_at` 2026-12-23T00:00:00+00:00 because the reply gives a date only. B) Also add the other quote spans that older runs cited for the same 'GSGS' captions.
- **Default taken:** A (the owner authorised this review only; run 12 is the finding they answered)
- **Severity:** HIGH
- **Reversible:** yes
- **Blast radius:** `contradiction_review` added to ann-006 in audit/V-Qfwjo28Zg/regenerated-2.9l/annotations.json; the ledger file hash changes, the summary and transcript bindings do not
- **Branch/worktree:** prep-run13
- **Status:** built-on-default

## D-262 | prep-run13 | 2026-12-24 23:59
- **Question:** A contradiction review covers a finding only when its words and time range match. Of 5 stored 'GSGS' findings on this claim, 2 match the recorded evidence (run 12 and the first stored review) and 3 do not (04:31:44-04:31:52 twice, 04:31:42-04:31:58 in run 8). Should the other spans be reviewed before another run?
- **Options:** A) Leave the single reviewed span; if a run cites another span, c499 fails again and the owner reviews it. B) The owner also approves the other spans for ann-006 before the next run.
- **Default taken:** A (adding spans needs the owner's yes)
- **Severity:** HIGH
- **Reversible:** yes
- **Blast radius:** the next paid gate run can fail on c499 again although GSSG is confirmed
- **Branch/worktree:** prep-run13
- **Status:** built-on-default

## D-270 | gate-run13 | 2026-12-25 16:55
- **Question:** Gate run 13 on 2.9l stopped with exit 1 and no verdict: the contradiction check for ann-003 (c477) returned a truncated or malformed reply, after all 11 chunks and the coverage audit had finished. How should the run be completed?
- **Options:** A) Stop and record the error; the owner decides about another run. B) Rerun in the same work folder: the progress cache restores the 11 chunks and the audit, so only the 11 contradiction checks are paid again. C) Start a new full run.
- **Default taken:** A (one paid run was approved, with no retry; B and C both need a separate owner yes)
- **Severity:** HIGH
- **Reversible:** yes
- **Blast radius:** V-Qfwjo28Zg stays blocked, videos/ unchanged. B depends on /tmp/gate2.9-run13/work/V-Qfwjo28Zg/.review-progress.json, which is not committed and is lost if /tmp is cleared; without it only C is left. Record: audit/V-Qfwjo28Zg/regenerated-2.9l/gate-run13/
- **Branch/worktree:** gate-run13
- **Status:** blocked
- **Resolution:** owner reply 2026-12-23: yes to one more run (option B). Done once as gate run 14 from the saved progress cache; see audit/V-Qfwjo28Zg/regenerated-2.9l/gate-run14/

## D-271 | gate-run13 | 2026-12-25 16:55
- **Question:** An offline replay of run 13's cached findings shows 4 model omissions with no owner decision: 01:29:05-01:29:13, 01:37:49-01:38:12, 03:11:49-03:11:54 and 03:34:40-03:34:56. Should they be decided before another run?
- **Options:** A) The owner decides all four first, `accepted-omitted` or `to-add`, then says yes to a run. B) Run again first, without decisions.
- **Default taken:** A (with these findings the gate cannot give a pass while the four are open; only the owner decides them)
- **Severity:** HIGH
- **Reversible:** yes
- **Blast radius:** four entries in audit/V-Qfwjo28Zg/regenerated-2.9l/omissions-decided.json. `accepted-omitted` leaves the summary and the cached chunks valid; `to-add` changes the summary, so the approvals must be bound again and a full run is needed. Topics are in gate-run13/record.md
- **Branch/worktree:** gate-run13
- **Status:** blocked
- **Resolution:** owner reply 2026-12-23: all four are `accepted-omitted` (option A). Recorded as model-007 to model-010 before gate run 14

## D-280 | gate-run14 | 2026-12-25 22:56
- **Question:** Gate run 14 on 2.9l gave `provisional pass with 11 owner-asserted claims and 95 accepted omissions`. A provisional result stands only when a `--final` run on the same inputs agrees. Should that run be made?
- **Options:** A) Stop here and record the provisional result; the owner decides about the final run. B) One paid `--final` run on the same summary, transcript, ledger and decisions.
- **Default taken:** A (one paid run was approved; B needs a separate owner yes)
- **Severity:** HIGH
- **Reversible:** yes
- **Blast radius:** V-Qfwjo28Zg stays blocked, videos/ unchanged. B reuses no cache, so all 11 chunks, the audit and the contradiction checks are paid again, and new findings can make it fail or read `unresolved`. It must run in a folder that holds run 14's review.md (kept in /tmp/gate2.9-run13/work and in gate-run14/), and any change to the four inputs or the review rules first needs a new provisional run
- **Branch/worktree:** gate-run14
- **Status:** blocked
- **Resolution:** owner reply 2026-12-23 ("Yes yes"): yes to one paid `--final` run (option B), as gate run 15; see audit/V-Qfwjo28Zg/regenerated-2.9l/gate-run15/

## D-281 | gate-run14 | 2026-12-25 22:56
- **Question:** The run 14 verdict is qualified (11 owner-asserted claims, 95 accepted omissions). The 2.9 ticket says no qualified result counts under criterion 2 without its own dated owner amendment, and none is recorded for 2.9l. Does a qualified pass count for this candidate?
- **Options:** A) Leave criterion 2 as it is; the qualified result does not count. B) The owner writes a dated amendment naming the 2.9l summary SHA-256, the verdict wording and the coverage evidence that count.
- **Default taken:** A (only the owner can amend a criterion)
- **Severity:** HIGH
- **Reversible:** yes
- **Blast radius:** even a confirmed final run does not reach criteria 6 and 7 without B. The coverage evidence B names cannot be `model-coverage-audit` for a result like this one, because model_coverage_complete is false
- **Branch/worktree:** gate-run14
- **Status:** blocked
- **Resolution:** owner reply 2026-12-23 ("Yes yes"): for 2.9l a final 'pass with N owner-asserted claims and M accepted omissions' counts as a pass for the 2.9 ticket (option B). Dated amendment in the 2.9 plan file, Implementation Notes; the owner named no coverage evidence

## D-290 | gate-run15 | 2026-12-26 11:11
- **Question:** Final gate run 15 on 2.9l gave `unresolved`: its own verdict was `fail` and it disagrees with run 14. The amendment of 2026-12-23 counts only a final qualified pass, so it does not apply. What happens to 2.9l next?
- **Options:** A) Stop here; V-Qfwjo28Zg stays blocked. B) Decide D-291 and D-292 first, then pay for a new provisional run and a new `--final` run. C) Stop gate runs on this video and decide separately what to do with an ungated or unconfirmed candidate.
- **Default taken:** A (one paid run was approved, with no retry; B and C need the owner)
- **Severity:** HIGH
- **Reversible:** yes
- **Blast radius:** V-Qfwjo28Zg stays blocked, videos/ unchanged. For B, changing the ledger or the decisions unbinds run 15, so one more `--final` run alone would read `unconfirmed`. A new pair can still disagree: runs 10 to 13 and 15 each reported 1 to 4 model omissions nobody had decided, including on unchanged text
- **Branch/worktree:** gate-run15
- **Status:** blocked

## D-291 | gate-run15 | 2026-12-26 11:11
- **Question:** c499 (ann-006, GSSG) failed again because the reviewer quoted 04:31:01-04:31:52, which ends with the same 'GSGS' caption the owner already reviewed but starts earlier than the three reviewed spans. How should it be settled?
- **Options:** A) Leave it failing. B) The owner approves this fourth span on ann-006; a later run can quote yet another span and fail again. C) Reword the claim in a new candidate so it states the caption reading beside GSSG; new SHA-256, all approvals bound again, the 2.9l amendment no longer applies. D) A separate change to scripts/owner_gate.py so that a review covers any quote of the same captions; needs owner review, and the changed rules need a new pair.
- **Default taken:** A (only the owner reviews a contradiction, and scripts/ is out of scope here)
- **Severity:** HIGH
- **Reversible:** yes
- **Blast radius:** while c499 fails, no run on 2.9l can pass. B changes the ledger hash only
- **Branch/worktree:** gate-run15
- **Status:** blocked

## D-292 | gate-run15 | 2026-12-26 11:11
- **Question:** Run 15 reports two model omissions with no owner decision: 01:15:55-01:16:08 (Thu Trang: doctors in Japan gave only nasal spray and painkillers, blood tests normal) and 04:12:21-04:12:39 (air trapping in COPD from bronchiectasis and emphysema; owner-A04 accepts it only up to 04:12:30). `accepted-omitted` or `to-add`?
- **Options:** A) Leave both undecided. B) `accepted-omitted` for both, as two new entries containing the full ranges. C) `to-add` for one or both, in a new candidate.
- **Default taken:** A (only the owner decides an omission)
- **Severity:** HIGH
- **Reversible:** yes
- **Blast radius:** an open omission is carried into every later run that starts from run 15's review.md and blocks it. B changes the decisions hash only. C changes the summary, so the approvals must be bound again and the 2.9l amendment no longer applies
- **Branch/worktree:** gate-run15
- **Status:** blocked

## D-293 | gate-run15 | 2026-12-26 11:11
- **Question:** The brief dates the owner's "Yes yes" to run 15 and the amendment 2026-12-23, but run 14, the run they answer, is recorded at 2026-12-25 22:56 (D-280). Which date is recorded?
- **Options:** A) 2026-12-23, as the brief states. B) The date the owner confirms, corrected in the plan file and the D-280 and D-281 resolutions.
- **Default taken:** A (the brief states the date explicitly)
- **Severity:** LOW
- **Reversible:** yes
- **Blast radius:** wording of the amendment and two resolutions only; no verdict depends on it
- **Branch/worktree:** gate-run15
- **Status:** built-on-default

## D-300 | gate-design-proposal | 2026-12-26 11:30
- **Question:** 15 gate runs on V-Qfwjo28Zg gave no final pass, because each audit reports different omissions and c499 is quoted differently each time it is reported. Which gate change, if any, should be built for very long videos?
- **Options:** A) A second release path: clean claims in two runs plus an owner-signed coverage review with a computed caption sample. B) A contradiction review tied to the disputed caption instead of the exact quote. C) The owner decides the omissions a pair found, and the decisions are applied to that pair offline. D) No change.
- **Default taken:** B and C, plus the caption sample from A as required coverage evidence, without A's release path (recommendation only; nothing is built)
- **Severity:** HIGH
- **Reversible:** yes
- **Blast radius:** docs/proposals/long-video-gate-release.md only. A build would change scripts/owner_gate.py, scripts/queue_state.py, scripts/review_summaries.py, scripts/draft_omissions.py and their tests, and needs owner review, its own story and a scope exception. D-291 option B alone would not be enough: a reviewed contradiction that only one run of a pair reports still reads `unresolved` (field `overrides`)
- **Branch/worktree:** gate-design-proposal
- **Status:** open
- **Resolution:** 2026-12-26, owner: "Accept as recommended" (B and C, plus the sample, no new release path); tickets 3.16-3.18, unblocked by the 2026-12-26 scope exception.

## D-301 | gate-design-proposal | 2026-12-26 11:30
- **Question:** 63 of the 105 caption decisions on 2.9l come from one blanket rule whose recorded reason is that run 8's audit found 0 important omissions. They cover 7,675 of 8,158 captions, and every fresh audit since run 8 has reported at least one omission. Does the owner still stand behind them?
- **Options:** A) Keep them as they are. B) Keep them, with an owner-read caption sample as the new reason. C) Withdraw them and review the captions again.
- **Default taken:** A (only the owner decides omissions; no entry was changed; the proposal recommends B)
- **Severity:** HIGH
- **Reversible:** yes
- **Blast radius:** segment coverage of V-Qfwjo28Zg reads complete because of these entries; withdrawing them reopens most caption gaps. No file changed
- **Branch/worktree:** gate-design-proposal
- **Status:** open
- **Resolution:** 2026-12-26, owner: B. The decisions stay and the owner-read caption sample (story 3.18) replaces run 8's result as their reason. No decision entry was edited.

## D-302 | gate-design-proposal | 2026-12-26 11:30
- **Question:** The brief dates the owner's choice to draft this proposal 2026-12-23, but run 15, which led to it, is recorded at 2026-12-26 11:11 (D-290). Which date is right?
- **Options:** A) Note the date as the brief states it and leave it out of the proposal. B) Record the date the owner confirms.
- **Default taken:** A (same kind of date conflict as D-293; nothing depends on it)
- **Severity:** LOW
- **Reversible:** yes
- **Blast radius:** none beyond this entry
- **Branch/worktree:** gate-design-proposal
- **Status:** built-on-default

## D-310 | po-gate-stories | 2026-12-26 12:00
- **Question:** The owner requires the coverage sample for every video over 2 hours, but the accepted proposal adds it to `release_publishable` only and leaves the plain-`pass` rule unchanged. Must a long video with a plain `pass` also have a sample?
- **Options:** A) Sample guards the owner-release path only. B) Also require it for a plain `pass` on a long video, which changes `queue_state.publishable`.
- **Default taken:** A (story 3.18 follows the proposal and records the gap)
- **Severity:** HIGH
- **Reversible:** yes
- **Blast radius:** under A, a long video with a plain `pass` publishes with no owner-read sample. Ticket text only; nothing is built
- **Branch/worktree:** po-gate-stories
- **Status:** built-on-default
- **Resolution:** 2026-12-26, owner replied "Ok with you" to the coordinator's proposal (read by the coordinator as approval): B. Story 3.18 amended.

## D-311 | po-gate-stories | 2026-12-26 12:00
- **Question:** Does the 2.9l amendment apply to a qualified pass reached under new gate rules, with omission decisions made after the pair (proposal open question 7, which has no recommendation)?
- **Options:** A) It does not apply until the owner says so. B) It applies to that exact summary.
- **Default taken:** A (only the owner amends 2.9; story 3.17 carries the question and does not amend it)
- **Severity:** HIGH
- **Reversible:** yes
- **Blast radius:** whether such a pass counts for V-Qfwjo28Zg under 2.9 criterion 2. No file changed
- **Branch/worktree:** po-gate-stories
- **Status:** open
- **Resolution:** 2026-12-26, owner replied "Ok with you" to the coordinator's proposal (read by the coordinator as approval): the amendment also covers a final qualified pass reached under the new gate rules. Recorded in story 3.17 and the epic Notes.

## D-312 | po-gate-stories | 2026-12-26 12:00
- **Question:** The proposal does not say how the 60-second quote limit, a video's length or the sample's signature are measured, or what an old contradiction review counts for. What should the stories require?
- **Options:** A) Quote: first to last caption start. Length: last caption start. Signature: owner-recorded dated file. Old review: not reviewed. B) The owner states other rules.
- **Default taken:** A (marked as assumptions in stories 3.16 and 3.18)
- **Severity:** NORMAL
- **Reversible:** yes
- **Blast radius:** wording of stories 3.16 and 3.18 only
- **Branch/worktree:** po-gate-stories
- **Status:** built-on-default
- **Resolution:** 2026-12-26, owner replied "Ok with you" to the coordinator's proposal (read by the coordinator as approval): the assumptions are accepted.

## D-320 | scope-3.16 | 2026-12-26 13:00
- **Question:** D-310 requires the sample for a plain `pass` on a video over 2 hours. The omega-3 summary (about 3.5 hours) is published on a plain `pass`, and the proposal said the new rules would withdraw no published summary. Is it exempt?
- **Options:** A) No exemption: it is not publishable after 3.18 merges until the owner signs its sample. B) Exempt summaries already published.
- **Default taken:** A (the owner's words are "every video over 2 hours")
- **Severity:** HIGH
- **Reversible:** yes
- **Blast radius:** story 3.18; publication of the omega-3 summary and the generated index and knowledge files that include it. Nothing changes until 3.18 is built
- **Branch/worktree:** scope-3.16
- **Status:** built-on-default

## D-321 | scope-3.16 | 2026-12-26 13:00
- **Question:** `tickets.py` has no command that clears a hold or edits an entry. How should 3.16-3.18 be unblocked?
- **Options:** A) Remove the `unknown` keys and the matching story-file lines by hand, then check with `tickets.py`. B) Leave them held.
- **Default taken:** A (the hold's only reason, the missing scope exception, is now recorded)
- **Severity:** LOW
- **Reversible:** yes
- **Blast radius:** `tickets.toml` and three story files
- **Branch/worktree:** scope-3.16
- **Status:** built-on-default

## D-330 | story-3.8b | 2026-12-26 20:44
- **Question:** Story 3.8 is already on main (`14f3a37`), but the ticket tree still listed it as ready because it had no plan file (D-015). How should this run record that it is done?
- **Options:** A) Add its plan file with status `built` and a short run result. B) Mark it `done`. C) Record it in the inbox only and leave the ticket in the backlog.
- **Default taken:** A (stops another dispatch; `done` is left to the owner's acceptance; D-015's limit on a plan file applied to the build diff)
- **Severity:** LOW
- **Reversible:** yes
- **Blast radius:** the 3.8 plan file and this entry; no code
- **Branch/worktree:** story-3.8b
- **Status:** built-on-default

## D-340 | story-3.16 | 2026-12-26 21:20
- **Question:** A contradiction review without the new fields (`term`, `captions`) must cover no finding (R8). Does the ledger still load?
- **Options:** A) Yes: the ledger is valid, the review covers nothing, and the claim's note says which fields are missing. B) No: every old review stops the run until the owner updates it.
- **Default taken:** A (R2 says "rejected" where it means that; R8 only says that no finding counts)
- **Severity:** NORMAL
- **Reversible:** yes
- **Blast radius:** `validate_ledger` in scripts/owner_gate.py. With A, an old review shows up only when a run reports a contradiction, so after the paid model calls
- **Branch/worktree:** story-3.16
- **Status:** built-on-default

## D-341 | story-3.16 | 2026-12-26 21:20
- **Question:** The words a run quotes can occur more than once in the time range it cites. Which place must hold a named caption?
- **Options:** A) Every place, or the finding is unreviewed. B) Any one place, or the first.
- **Default taken:** A (fails closed). One older gap remains: when the ordinary review cites no time, `review_summaries.py` picks the first place before the gate sees the finding, so the gate cannot tell that it was unclear. That file is outside this story
- **Severity:** NORMAL
- **Reversible:** yes
- **Blast radius:** `_match_review` in scripts/owner_gate.py. To clear such a finding, the owner names each caption that repeats the words
- **Branch/worktree:** story-3.16
- **Status:** built-on-default

## D-342 | story-3.16 | 2026-12-26 21:20
- **Question:** R11 blocks a release record that omits an overridden finding. What about a record with extra, repeated or changed findings, or with no list at all?
- **Options:** A) The list must match exactly, and may be absent only when the pair overrode nothing. B) Only a missing finding blocks. C) The list is always required, even when empty.
- **Default taken:** A (the same rule as the record's `owner_asserted` list; C would make every release record without overrides invalid)
- **Severity:** NORMAL
- **Reversible:** yes
- **Blast radius:** `release_publishable` in scripts/queue_state.py and the format of `owner-release.json`. No video has a release record today
- **Branch/worktree:** story-3.16
- **Status:** built-on-default

## D-343 | story-3.16 | 2026-12-26 21:20
- **Question:** A different contradiction quoted around a named caption also counts as reviewed, and the owner's reading of the overridden findings is the only safeguard. A finding from the whole-transcript check has only a quote and a time, so its text does not say what the model objected to. Is that enough?
- **Options:** A) Document it: the owner reads those captions in the transcript against the claim. B) Also ask the model for a one-line reason and store it, in a separate story, because it changes a paid prompt.
- **Default taken:** A (B is recommended as a follow-up before the next paid pair)
- **Severity:** HIGH
- **Reversible:** yes
- **Blast radius:** the owner's check before a release; B would change `ModelContradictionChecker` in scripts/owner_gate.py and make stored results stale
- **Branch/worktree:** story-3.16
- **Status:** built-on-default
- **Resolution:** 2026-12-27, owner replied "Ok follow your recommendation" to the coordinator's recommendation (read by the coordinator as a grant of the scope exception): B, as story 3.19, built before the next paid pair.

## D-344 | story-3.16 | 2026-12-26 21:20
- **Question:** `counts_under_criterion_2` does not check the rules version, so a confirmed result from older gate rules would still count under the 2.9 amendment. Should it?
- **Options:** A) Leave it: it neither reuses nor releases a result, which is what R12 covers, and only tests call it. B) Count only results under the current rules version.
- **Default taken:** A (older than this story; recorded as deferred in the plan)
- **Severity:** NORMAL
- **Reversible:** yes
- **Blast radius:** how a 2.9 result is counted. No stored result is confirmed today
- **Branch/worktree:** story-3.16
- **Status:** built-on-default

## D-350 | po-d343 | 2026-12-27 12:00
- **Question:** D-343 asks for the model's reason on a contradiction finding but not what the gate does with it. What should story 3.19 require when the reason is missing, and does code compare it?
- **Options:** A) A missing reason blocks the entry; the reason is shown and listed in the release record, never compared. B) A missing reason is only noted. C) The reason also takes part in matching a finding to the owner's review.
- **Default taken:** A (fails closed, as an unverifiable quote does; model wording varies between runs, so C would stop pairs confirming)
- **Severity:** NORMAL
- **Reversible:** yes
- **Blast radius:** wording of story 3.19, and the format of `owner-release.json` once built. No video has a release record today
- **Branch/worktree:** po-d343
- **Status:** built-on-default

## D-351 | story-3.17 | 2026-12-27 11:21
- **Question:** R1 says the provisional result must still be stored after the final run. Where?
- **Options:** A) `review-provisional.md` beside `review.md`, byte for byte, committed with it, its SHA-256 recorded in the final result. B) Inside the final `review.md`. C) Only in git history or the `--record-dir` folder.
- **Default taken:** A (R9 speaks of two stored results; B doubles a large file, and C is not there after a run with `--no-commit`)
- **Severity:** NORMAL
- **Reversible:** yes
- **Blast radius:** one more public file in a video folder after each compared final run. No publishing script reads it
- **Branch/worktree:** story-3.17
- **Status:** built-on-default

## D-352 | story-3.17 | 2026-12-27 11:21
- **Question:** The owner has accepted some omissions of a pair but others are still open. Does the offline step store that progress?
- **Options:** A) No: it refuses, lists what still blocks and writes nothing; the owner adds entries and runs it again on the same pair. B) Yes: it stores an unconfirmed result under the new decisions hash.
- **Default taken:** A (R8 and R9; with B, the pair to compare against would change at every step)
- **Severity:** NORMAL
- **Reversible:** yes
- **Blast radius:** `decide_pair` in scripts/owner_gate.py
- **Branch/worktree:** story-3.17
- **Status:** built-on-default

## D-353 | story-3.17 | 2026-12-27 11:21
- **Question:** R6 refuses a new entry that does not fully contain an omission of the pair. An omission's quote can also occur elsewhere, and the gate accepts the omission only when every place is decided. Are entries over those other places allowed?
- **Options:** A) Yes, over any place where the quote of a reported or carried omission occurs. B) No, only over the reported time; an omission with a repeated quote then always needs a new pair.
- **Default taken:** A (B would contradict R3, and `draft_omissions.py` already drafts entries for those places)
- **Severity:** NORMAL
- **Reversible:** yes
- **Blast radius:** `_check_new_entries` in scripts/owner_gate.py. Slightly wider than the wording of R6
- **Branch/worktree:** story-3.17
- **Status:** built-on-default

## D-354 | story-3.17 | 2026-12-27 11:21
- **Question:** Does this change need a new gate rules version, as story 3.16 did?
- **Options:** A) No: it stays `owner-gate-8`. B) Raise it to `owner-gate-9`.
- **Default taken:** A (no verdict or release rule changes, and the rules hash covers the gate code, so the step already refuses a pair stored before this change)
- **Severity:** NORMAL
- **Reversible:** yes
- **Blast radius:** a result confirmed under story 3.16's code would stay releasable. No stored result is confirmed today
- **Branch/worktree:** story-3.17
- **Status:** built-on-default

## D-355 | story-3.17 | 2026-12-27 11:21
- **Question:** R13 lists the omissions of earlier candidates for information. How does the draft command find them?
- **Options:** A) The user names the earlier `review.md` files with `--earlier`; without it nothing is listed. B) The command searches git history or the audit folders by itself.
- **Default taken:** A (earlier candidates are stored in folders that no script knows, and a search could silently miss one)
- **Severity:** NORMAL
- **Reversible:** yes
- **Blast radius:** `draft_omissions.py --model-omissions`; information on stderr only
- **Branch/worktree:** story-3.17
- **Status:** built-on-default

## D-356 | story-3.17 | 2026-12-27 11:21
- **Question:** How far does the offline step check that nobody edited the stored results before it confirms from them?
- **Options:** A) The provisional result by its SHA-256, and both results by recomputing them from their own decisions. An edit of a `review.md` field that decisions do not affect, or a consistent edit of several fields, is not detected. B) Also require that the stored `review.md` equals the version committed in git.
- **Default taken:** A (stored results are already trusted as committed, D3 in the gate code; B would stop the step after a run with `--no-commit`)
- **Severity:** HIGH
- **Reversible:** yes
- **Blast radius:** what a confirmed result proves. Someone who can edit `review.md` could already mark it confirmed by hand; the owner-release record is still required
- **Branch/worktree:** story-3.17
- **Status:** built-on-default
- **Resolution:** 2026-12-27, owner: "follow your recommendation" (relayed by the coordinator): B, on top of the checks in A. `--decide-pair` refuses, with nothing written, unless `review.md` is byte for byte the version committed in git at `HEAD`; after a run with `--no-commit` the result must be committed first. An edit that someone commits is still not always detected; git history shows it.

## D-357 | story-3.19 | 2026-12-27 18:26
- **Question:** Story 3.19 blocks a contradiction whose reason is missing, blank, not text or multi-line. What exactly counts as a usable one-line reason?
- **Options:** A) Text with at least one word and no line break anywhere, not even at the end; it is kept exactly as given. B) Also trim a line break at the end. C) Also refuse a vague reason, such as "N/A" or a copy of the quote, or a very long one.
- **Default taken:** A (B would change the model's text, which R2 forbids; C needs a judgment of meaning that code cannot make)
- **Severity:** NORMAL
- **Reversible:** yes
- **Blast radius:** `_usable_reason` in scripts/owner_gate.py. A vague reason passes, so the owner still reads the captions
- **Branch/worktree:** story-d343
- **Status:** built-on-default

## D-358 | story-3.19 | 2026-12-27 18:26
- **Question:** One contradiction quote without a usable reason stops the whole run, and nothing is stored. A `--final` run then pays for every model call again. Should the check first ask the model once more?
- **Options:** A) No: block at once, as for a quote that is not verbatim (D-350). B) Ask again once or twice when only the reason is unusable, then block, in a separate story, because it changes the paid-call loop in scripts/review_summaries.py.
- **Default taken:** A (it is what story 3.19 asks for; no real reply has been seen, so how often this happens is unknown)
- **Severity:** HIGH
- **Reversible:** yes
- **Blast radius:** the cost of the next paid pair, not its safety: every such case fails closed
- **Branch/worktree:** story-d343
- **Status:** built-on-default
- **Resolution:** 2026-12-27, owner replied "Ok" to the coordinator's recommendation (relayed by the coordinator): B, with exactly one more question, and in story 3.19 itself. It also covers a truncated or malformed reply. A second unusable reply blocks as before, replies are never merged, and a second reply that loses a contradiction of the first blocks. Built inside `ModelContradictionChecker` in scripts/owner_gate.py; scripts/review_summaries.py is unchanged.

## D-359 | story-3.19 | 2026-12-27 18:26
- **Question:** The model can answer "no contradiction" and still cite quotes. What happens when such a quote has no usable reason?
- **Options:** A) Nothing blocks; that quote is not stored, as an unverifiable one already is not. A stored outcome of either kind that holds a quote without a reason is not reused. B) Block the entry. C) Apply the reason rule only to outcomes that report a contradiction.
- **Default taken:** A (R3 names contradictions only, and these quotes are never used; checking every stored outcome is the stricter reading of R9)
- **Severity:** LOW
- **Reversible:** yes
- **Blast radius:** `check_asserted` and `_valid_outcome` in scripts/owner_gate.py
- **Branch/worktree:** story-d343
- **Status:** built-on-default

## D-360 | story-3.19 | 2026-12-27 18:26
- **Question:** In which language should the model write the reason?
- **Options:** A) Do not say, as for the finding text of the ordinary review. B) Ask for Vietnamese. C) Ask for English.
- **Default taken:** A (the story does not say; two runs in different languages still confirm, because reasons are never compared to decide a result)
- **Severity:** LOW
- **Reversible:** yes
- **Blast radius:** the contradiction prompt in scripts/owner_gate.py. Changing it later makes stored results stale, so choose before the next paid pair
- **Branch/worktree:** story-d343
- **Status:** built-on-default

## D-361 | story-3.19 | 2026-12-27 20:51
- **Question:** D-358 says the second reply may not lose a contradiction of the first. What counts as lost, when the first reply is malformed or the second quotes other words?
- **Options:** A) Strict: the first reply is compared only when its whole text is the requested format, complete or cut off; the second must then cite each of its quotes at the same place, and "no contradiction" is accepted only when the first is empty or clearly says the same. Any other first reply that could cite something blocks. B) Compare only the number of findings. C) Search any text for quotes and times.
- **Default taken:** A (fails closed; B lets one contradiction replace another, and two review rounds showed that C always misses some way of writing one). Two limits: an item that was begun but shows no word, or a reply of plain words only, just requires one more evidence item; and reasons are neither compared nor searched, so another objection on the same quote, or one mentioned only inside a reason, is not detected (D-343)
- **Severity:** HIGH
- **Reversible:** yes
- **Blast radius:** `_repeats_findings` in scripts/owner_gate.py. A second reply that quotes a little more or less blocks the run, and so does an oddly formatted first reply, after two paid questions. A reply that repeats a field now also counts as malformed
- **Branch/worktree:** story-d343
- **Status:** built-on-default

## D-362 | story-3.19 | 2026-12-27 20:51
- **Question:** What does the second question of D-358 say?
- **Options:** A) The first prompt, why the reply was rejected, and the rejected reply, with the request to repeat every contradiction with the same quote and time; the first prompt alone when that would pass the size limit. B) Always the first prompt alone.
- **Default taken:** A (D-361 needs the same quotes, and the ordinary review also says why it rejects a reply)
- **Severity:** NORMAL
- **Reversible:** yes
- **Blast radius:** a paid prompt in scripts/owner_gate.py. The model sees its own first answer, so the second is not an independent check
- **Branch/worktree:** story-d343
- **Status:** built-on-default

## D-363 | story-3.20 | 2027-01-01 12:00
- **Question:** The plan says a re-ask must not turn a finding into a dismissal, but not what a first reply that is cut off or unusable owes the second one for each quote, or what a reply of "no contradiction" may carry. What are the rules?
- **Options:** A) A quote of the first reply that says yes, or shows no verdict while the reply answers yes, must come back with yes; a quote that says no must come back with either verdict; a quote without a verdict under an answer of no asks nothing. A reply with a boolean-less verdict, or an answer of no beside a yes quote, is not asked again: check_asserted blocks it. Evidence given with an answer of no must be a list or null. B) Treat every quote without a verdict as yes. C) Ask again for every bad verdict.
- **Default taken:** A (the plan's Design Notes, R6 and R7; B would block `{"contradicts": false, "evidence": [{"quote": "men kh` which the existing test accepts; C contradicts R6)
- **Severity:** HIGH
- **Reversible:** yes
- **Blast radius:** `_why_ask_again`, `_repeats_findings`, `_well_formed` and the cut-reply grammar in scripts/owner_gate.py; a reply whose evidence is neither a list nor null under an answer of no now counts as malformed
- **Branch/worktree:** work/ticket-3-20-build
- **Status:** built-on-default

## D-364 | story-3.20 | 2027-01-01 12:00
- **Question:** R9 makes text after the JSON object malformed. The test helper `ModelChecker.reply` in tests/test_owner_gate.py appended "xong" to every reply, and two tests of story 3.19 expected a "no contradiction" reply with unverifiable or unreasoned items to be ignored. Which existing assertions change, beyond those the plan lists?
- **Options:** A) Drop the trailing word from the helper; turn the test that expected unverified items to be ignored under "no contradiction" into one that expects a block (owner decision of 2027-01-01); give the second reply of two 3.19 tests a "no" verdict instead of an answer of no beside a yes quote; replace the assertion that a reasonless quote under "no contradiction" decides nothing with one that a dismissed quote is no finding. B) Keep the old assertions and weaken the rules.
- **Default taken:** A (each change follows from R6, R7, R9 or the owner decision; logged in the plan's Plan Change Log as R12 asks)
- **Severity:** NORMAL
- **Reversible:** yes
- **Blast radius:** tests/test_owner_gate.py (`reply`, `test_no_contradiction_means_unverified_items_are_ignored`), tests/test_gate_contradiction_reason.py (two assertions)
- **Branch/worktree:** work/ticket-3-20-build
- **Status:** built-on-default

## D-365 | story-3.18 | 2027-01-01 22:10
- **Question:** The story calls the sample review "the owner's signed file" with the owner's name, a date and a result per window, but names no file, no fields and no result values. What are they?
- **Options:** A) `sample-review.json` in the video folder, shaped like `owner-release.json`: `recorded_by` must be `"owner"`, `recorded_at` a real YYYY-MM-DD, plus `summary_sha256`, `transcript_sha256` and `windows: [{window, range, result}]`; a result is `no-important-omission` or `important-omission`, nothing else. B) A free-text name field, any non-empty string. C) A cryptographic signature.
- **Default taken:** A (D-312 accepted "signed" as an owner-recorded, dated file like `owner-release.json`, and that file's owner field is `recorded_by == "owner"`; B would accept anyone's name and gives no stronger guarantee; C is excluded by the assumption). `captions` and `note` fields are printed or allowed but never compared
- **Severity:** NORMAL
- **Reversible:** yes
- **Blast radius:** `owner_gate.sample_review_problems`, the `--sample` draft, docs/review-summaries.md; a file the owner writes under another shape does not count
- **Branch/worktree:** work/ticket-3-21-long-video-release
- **Status:** built-on-default

## D-366 | story-3.18 | 2027-01-01 22:10
- **Question:** R1 and R2 say "60-second windows ordered by a hash of transcript, summary and window number", first 60. Which windows exist, what is the number, what is hashed, and what if fewer than 60 have captions?
- **Options:** A) Window n is seconds 60n to 60n+60 of the transcript; only windows that hold at least one caption with words exist (a silent window has nothing to read); the order key is SHA-256 of the text `<transcript sha256>:<summary sha256>:<n>` (lower-case hex digests, decimal n, UTF-8) read as hex; a transcript with fewer than 60 captioned windows gives all of them. B) Every window from 0 to the last, empty ones included (the proposal's 324 for 5.4 hours). C) A different separator or the raw bytes.
- **Default taken:** A (the proposal's 95% bounds assume windows the owner can read; an empty window would waste a slot of the 60 and the owner could sign it unread; the text form lets anyone recompute the order with `sha256sum`, checked by hand for one fixture)
- **Severity:** HIGH
- **Reversible:** yes
- **Blast radius:** `owner_gate.sample_windows`; the list for a real video differs from a count of 324 windows. Changing the key later changes every owner's sample
- **Branch/worktree:** work/ticket-3-21-long-video-release
- **Status:** built-on-default

## D-367 | story-3.18 | 2027-01-01 22:10
- **Question:** The assumption says length is "the start time of the transcript's last caption". Does a last line with no words (a silence marker) count, and is exactly 2 hours long?
- **Options:** A) Only a caption that holds words counts, as in the gate's own segments; over 7200 s is long, exactly 7200 s is not. B) Any timestamped line counts.
- **Default taken:** A (same definition of "caption" as `caption_lines`; the boundary follows "over 2 hours" and R10)
- **Severity:** LOW
- **Reversible:** yes
- **Blast radius:** `owner_gate.video_length`, `is_long_video`
- **Branch/worktree:** work/ticket-3-21-long-video-release
- **Status:** built-on-default

## D-368 | story-3.18 | 2027-01-01 22:10
- **Question:** R3 says the sample is "drafted", printing captions with blank owner fields, but not how. `draft_omissions.py` has one mode that writes a file and two that only print.
- **Options:** A) `draft_omissions.py --sample <video-dir>` prints a blank `sample-review.json` on stdout and writes no file, like `--model-omissions`; for a video of 2 hours or less it prints nothing and exits 1. B) Write the file, refusing to overwrite. C) Print only the window list.
- **Default taken:** A (a tool that wrote the file could be mistaken for one that recorded the owner's result; the blank draft cannot pass validation: two problems until the owner fills it in)
- **Severity:** LOW
- **Reversible:** yes
- **Blast radius:** scripts/draft_omissions.py, docs/review-summaries.md
- **Branch/worktree:** work/ticket-3-21-long-video-release
- **Status:** built-on-default

## D-369 | story-3.18 | 2027-01-01 22:10
- **Question:** With 3.18 the real omega-3 video (about 3.5 hours, plain pass) is not publishable until the owner signs its sample (D-320, default A), but README.md, `topics/`, and `knowledge-gpt/` still list it, so `tests/test_validate_summaries.py::RealVideos::test_real_unreviewed_summaries_are_not_in_any_generated_output` fails. What does the build do?
- **Options:** A) Run `generate_index.py` and `consolidate.py` in the working tree: the video leaves 11 tracked generated files (README index block, 8 topic pages, 2 knowledge-gpt files). B) Leave the generated files and that test as they are and report it; the owner regenerates at merge, or signs the sample first. C) Weaken the test.
- **Decided (2027-01-01, owner, chat: "A: regenerate now"):** A. The two generators were run in the working tree and the suite is green; the text below is the default the build first took.
- **Default taken:** B (regenerating withdraws published health content from the public index and the Custom GPT corpus, which is not in the scope exception; C hides a real mismatch). The supervisor did not answer the question in time. Until resolved the full suite has this one failure
- **Severity:** HIGH
- **Reversible:** yes
- **Blast radius:** README.md, topics/*.md, knowledge-gpt/*.md (unchanged by this build); one existing test stays red. Either the owner signs `sample-review.json` for the video, or runs the two generators, before merge
- **Branch/worktree:** work/ticket-3-21-long-video-release
- **Status:** resolved-by-owner (A)

## D-370 | story-3.18 | 2027-01-01 22:10
- **Question:** Does the build bump `RULES_VERSION` (`owner-gate-10`)? The sample is checked in `queue_state` and changes no stored result.
- **Options:** A) No bump. B) Bump to `owner-gate-11`.
- **Default taken:** A (a bump makes every stored result stale and moves two version-pin tests, for a change that alters no result). Note: `rules_hash` includes the SHA-256 of `owner_gate.py`, so any edit to that file already changes the rules hash of a new run and a stored result made before this build no longer matches it
- **Severity:** NORMAL
- **Reversible:** yes
- **Blast radius:** scripts/owner_gate.py `RULES_VERSION`; the V-Qfwjo28Zg results need a new run either way
- **Branch/worktree:** work/ticket-3-21-long-video-release
- **Status:** built-on-default

## D-371 | story-3.18 | 2027-01-01 22:10
- **Question:** Which existing tests change for the story? The release fixture of `OwnerRelease.build` has 5 captions and a short video needs no sample, so the long-video cases need a fixture with 70 more decided captions and failure inputs.
- **Options:** A) Add a `padding_decisions` hook on `tests/test_gate_reachable.Base` (returns `[]`), and the keyword arguments `checker`, `audit` and `extra_decisions` to `OwnerRelease.build`; no existing assertion changes. B) Copy `build` into a new class.
- **Default taken:** A (every existing test calls `build` as before; a copy would drift)
- **Severity:** LOW
- **Reversible:** yes
- **Blast radius:** tests/test_gate_reachable.py only; no assertion of an existing test is edited
- **Branch/worktree:** work/ticket-3-21-long-video-release
- **Status:** built-on-default

## D-372 | story-3.21 | 2027-01-01 23:30
- **Question:** R4 says the record names every owner-asserted claim, overridden finding, dismissed quote and accepted omission, but the story gives no field names and does not say what an "accepted omission" row is. What does the record hold?
- **Options:** A) `owner-release.json` with `route: "long-video-provisional"` and four lists: `owner_asserted` (as today), `overridden_findings` and `dismissed_quotes` (same row keys as the confirmed-pair record, with the result's own list as the source), and `accepted_omissions` with three row kinds: `captions` (a `gaps.decided` entry), `model-decision` (an accepted model-omission decision) and `reported-omission` (an omission the audit reported that a decision accepted, with the model's topic and quote). Rows are compared whole (`owner_gate.accepted_omission_key`); each list may be left out only when empty, except `owner_asserted`. B) Name only the decisions. C) Only the count in the verdict.
- **Default taken:** A (the verdict's "N accepted omissions" is a count of merged ranges, so it names nothing; the decisions are the owner's own words, and the reported omissions are the model's words that the decisions accept, which is what the owner has to read; the row format keeps the existing "none missing, extra, repeated or reworded" rule)
- **Severity:** HIGH
- **Reversible:** yes
- **Blast radius:** `owner_gate.open_items`, `queue_state.provisional_release_publishable`, docs/review-summaries.md. No tool prints the lists (the invariant says no tool fills in a record); the owner copies them from `review.md` by hand, which is long for a video with many caption decisions
- **Branch/worktree:** work/ticket-3-21-long-video-release
- **Status:** built-on-default

## D-373 | story-3.21 | 2027-01-01 23:30
- **Question:** R7 says a release on this route "reads" released by owner on a provisional pass, but nothing in the repository shows a release today, and `scripts/validate_summaries.py` is outside the 2027-01-01 scope exception. Where is it shown?
- **Options:** A) `queue_state.publication_basis(video_dir)` returns one of three labels (`pass`, `released by owner on a confirmed pair`, `released by owner on a provisional pass`) or None, and `publishable` is `publication_basis(...) is not None`; no script that prints it is changed. B) Also print it in `validate_summaries.py` and the generated pages. C) Store the label in the record.
- **Default taken:** A (B needs a wider exception; C would let the owner type any label, and R7 says the label follows from the route). The validator and the index still show a published video as `published`
- **Severity:** NORMAL
- **Reversible:** yes
- **Blast radius:** scripts/queue_state.py only; a later story must decide where the label is printed
- **Branch/worktree:** work/ticket-3-21-long-video-release
- **Status:** built-on-default

## D-374 | story-3.21 | 2027-01-01 23:30
- **Question:** R3 blocks on "any failing claim, concern or undecided omission". The existing release blocks only a material concern. Which applies on the route, and may the verdict be a plain `provisional pass` with no owner-asserted claim or accepted omission?
- **Options:** A) Any concern, of any severity, blocks on the route, as do a flagged claim, an open omission, a pending caption, a conflicting, changed or binding `to-add` decision and incomplete coverage; a plain `provisional pass` is accepted, with the lists empty. B) Only a material concern blocks. C) Require a qualified verdict.
- **Default taken:** A (R3 says "any concern"; a single unconfirmed run has no second opinion, so it is stricter; a plain `provisional pass` is the route's own definition and the open-item lists then just hold what the result carries). The confirmed-pair path keeps blocking only on material concerns
- **Severity:** NORMAL
- **Reversible:** yes
- **Blast radius:** `provisional_release_publishable` in scripts/queue_state.py
- **Branch/worktree:** work/ticket-3-21-long-video-release
- **Status:** built-on-default

## D-375 | story-3.21 | 2027-01-01 23:30
- **Question:** What happens to a record that carries the route when the stored result is a confirmed final pair, or to a provisional result with a record that has no route?
- **Options:** A) The route applies only to a provisional result and the confirmed-pair rules only to a confirmed final one, whatever the record's `route` says; a final result is never relabelled as provisional; a provisional result needs the route. B) A route field on a confirmed record turns the confirmed-pair checks off. C) Refuse such a record.
- **Default taken:** A (R8: nothing else loosened; the route field adds a path and takes none away; `release_publishable` ignores `route`)
- **Severity:** NORMAL
- **Reversible:** yes
- **Blast radius:** `publication_basis` order: plain pass, confirmed release, provisional release
- **Branch/worktree:** work/ticket-3-21-long-video-release
- **Status:** built-on-default

## D-376 | story-3.21 | 2027-01-01 23:30
- **Question:** The story's assumption says V-Qfwjo28Zg's provisional result must be rerun once because the decisions file changed. Is that the only reason, and does the release check tell an old result from a new one?
- **Options:** A) Record both facts: (1) `rules_hash` also includes the SHA-256 of `owner_gate.py` and `fidelity.py`, so any result stored before this build (run 14 and the earlier ones) carries another rules hash, and the gate would rerun and not skip it; (2) `queue_state` cannot recompute the rules hash (it needs the checker and the review rules), so the release check trusts the stored `rules_version` string and the four input hashes, as `release_publishable` already does, and cannot see a result made by older gate code that kept the same `RULES_VERSION`. B) Bump `RULES_VERSION` to make the check strict (stale results then fail the version test).
- **Default taken:** A (a bump is a gate-rule change the story does not ask for, and D-370 left the version alone; the rerun the owner must approve is needed either way, and the owner reads the result before signing)
- **Severity:** HIGH
- **Reversible:** yes
- **Blast radius:** no code change. A provisional result made under earlier code with `owner-gate-10` and unchanged inputs would pass the release check. The owner should rerun the provisional run after merging this build
- **Branch/worktree:** work/ticket-3-21-long-video-release
- **Status:** built-on-default
