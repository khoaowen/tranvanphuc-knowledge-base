Run gate #3 for ticket 2.9 (V-Qfwjo28Zg). The owner has said yes to this paid run. Run it once and record the result.
Repo: /home/openclaw/orca/workspaces/tranvanphuc-knowledge/lane-b-audit, branch khoaowen/lane-b-audit, HEAD f3a8e6e or later.
Base: _bmad-output/initiative-tran-van-phuc-knowledge-base/audit/V-Qfwjo28Zg (call it $A).

1. Check `sha256sum $A/regenerated-2.9b/summary.md` is 0b7541408fd215b71ff7a6964ecf5ddd87daa05c6991f910460c36aa73e6f476 and `git status` shows it committed and unchanged. If not, stop.
2. Make /tmp/gate2.9-run3/work/V-Qfwjo28Zg/ holding metadata.json and transcript.md copied from $A/regenerated-2.9/gate-run2/work/V-Qfwjo28Zg/ (transcript SHA-256 must be dedb6e4d414945da6e0c7895fbcdf5344d5c366305b1bcc7a034eb6cc59776e4), plus summary.md copied from $A/regenerated-2.9b/.
3. From the repo root run in the background: `python3 scripts/review_summaries.py --videos-dir /tmp/gate2.9-run3/work --no-commit > /tmp/gate2.9-run3/run.log 2>&1; echo $? > /tmp/gate2.9-run3/exit-code`. It takes about 1.5-2 hours; poll the exit-code file.
4. Read work/V-Qfwjo28Zg/review.md (JSON: verdict, claims, concerns, omissions, coverage_complete). Only the gate's verdict counts as pass or fail.
5. Copy run.log, exit-code and the work files into $A/regenerated-2.9b/gate-run3/ and write record.md like $A/regenerated-2.9/gate-run2/record.md: both SHA-256 values, verdict, counts, a table of failing claims, and a verdict per new-wording item (c314, c490, c530 edits).
6. Never touch videos/, scripts/, regenerated-2.8/ or regenerated-2.9/. Do not apply or unblock; those are separate owner yeses. If the verdict is pass, tell the owner and ask about applying to videos/ (criterion 6), then about unblocking (criterion 7), separately.
7. Add a one-line result to the Implementation Notes of the 2.9 plan (tickets/epic-summary-source-audit/tickets/story-the-owner-decides-…-plan.md), commit, and report.
