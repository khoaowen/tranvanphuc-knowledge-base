## D-001 | fix-weekly-sync-test | 2026-12-20 10:00
- **Question:** Commit e6f6a27 added lint-decisions.yml, so the workflow-list assertion in test_workflow_scopes_key_and_forbids_claude_and_raw_check fails. How should the test account for it?
- **Options:** A) Add the file to the expected list and add a dedicated posture test (no secrets, no GEMINI, no claude, read-only permissions) B) Only add the file name to the list C) Edit the workflow
- **Default taken:** A (keeps the "new workflow needs its posture checked" guarantee; owner approved as R-B; the workflow and scan_secrets.py stay untouched)
- **Severity:** HIGH
- **Reversible:** yes
- **Blast radius:** tests/test_weekly_sync.py only; relates to workflow gates, so the PR needs owner review
- **Branch/worktree:** fix-weekly-sync-test
- **Status:** built-on-default
