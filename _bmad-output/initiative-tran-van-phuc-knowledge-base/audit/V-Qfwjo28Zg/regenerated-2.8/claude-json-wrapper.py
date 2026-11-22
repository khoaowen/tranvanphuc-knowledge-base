#!/usr/bin/env python3
"""Calls `claude` with the same args; strips only text outside the outermost {...} of the model reply.
Raw replies are appended to raw-replies.jsonl next to this file. Content is never altered."""
import json, subprocess, sys, os
here = os.path.dirname(os.path.abspath(__file__))
p = subprocess.run(["claude"] + sys.argv[1:], input=sys.stdin.read(), capture_output=True, text=True)
out = p.stdout
try:
    d = json.loads(out)
    raw = str(d.get("result", ""))
    s, e = raw.find("{"), raw.rfind("}")
    changed = s != -1 and e > s and raw[s:e + 1] != raw
    with open(os.path.join(here, "raw-replies.jsonl"), "a") as f:
        f.write(json.dumps({"changed": changed, "head": raw[:80], "tail": raw[-40:], "cost": d.get("total_cost_usd")}, ensure_ascii=False) + "\n")
    if changed:
        d["result"] = raw[s:e + 1]
        out = json.dumps(d, ensure_ascii=False)
except ValueError:
    pass
sys.stdout.write(out); sys.stderr.write(p.stderr); sys.exit(p.returncode)
