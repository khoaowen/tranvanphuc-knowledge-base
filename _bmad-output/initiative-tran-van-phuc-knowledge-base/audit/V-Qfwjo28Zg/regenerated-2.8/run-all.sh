#!/bin/bash
# one stream per provider; runs within a stream are sequential
cd /home/openclaw/orca/workspaces/tranvanphuc-knowledge/lane-b-audit
R=_bmad-output/initiative-tran-van-phuc-knowledge-base/audit/V-Qfwjo28Zg/regenerated-2.8
run(){ n=$1; shift; python3 scripts/review_summaries.py --videos-dir $R/$n/work --no-commit "$@" > $R/$n/run.log 2>&1; echo $? > $R/$n/exit-code; }
( run opus1 --provider claude --model opus; run opus2 --provider claude --model opus ) &
( run codex1 --provider codex --model gpt-6.1-sol; run codex2 --provider codex --model gpt-6.1-sol ) &
wait
