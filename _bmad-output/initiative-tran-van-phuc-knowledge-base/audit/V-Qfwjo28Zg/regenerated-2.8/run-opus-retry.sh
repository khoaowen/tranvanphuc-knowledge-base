#!/bin/bash
cd /home/openclaw/orca/workspaces/tranvanphuc-knowledge/lane-b-audit
R=_bmad-output/initiative-tran-van-phuc-knowledge-base/audit/V-Qfwjo28Zg/regenerated-2.8
for n in opus1 opus2; do rm -f $R/$n/exit-code; python3 scripts/review_summaries.py --videos-dir $R/$n/work --no-commit --provider claude --model opus --command "python3 $R/claude-json-wrapper.py" > $R/$n/run.log 2>&1; echo $? > $R/$n/exit-code; done
