#!/usr/bin/env python3
"""Run a worker command; if it stops on a usage limit, wait for the reset and resume.

Lives OUTSIDE the Claude sessions (a stopped session cannot wait for itself).

  rate_limit_watchdog.py run --story S-2.6 --session-id <uuid> [--cwd DIR]
      [--events decisions/dispatch-events.jsonl] [--margin 300] [--max-waits 5]
      -- claude -p "<prompt>" --session-id <uuid>

First run: the command after `--` as given. After a limit stop the wrapper sleeps
until the parsed reset time (+ margin), then runs `claude --resume <session-id> -p
"Continue the interrupted task."` (override with --resume-cmd). A limit stop is NOT
a failure: it never counts toward retry budgets or model escalation.

Limit detection and reset parsing are heuristics: the exact message format is
unverified. Unparseable resets fall back to --fallback-wait seconds (default 5h).
Stdlib only. Exit: the worker's last exit code; 75 when --max-waits is exhausted.
"""

import argparse
import json
import re
import shlex
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

LIMIT_RE = re.compile(r"usage limit|limit reached|rate limit|out of (extra )?usage|hit your limit", re.I)
EPOCH_RE = re.compile(r"limit reached\s*\|\s*(\d{10})\b", re.I)
CLOCK_RE = re.compile(r"reset[s]?(?:\s+at)?\s+(\d{1,2})(?::(\d{2}))?\s*(am|pm)?\b", re.I)
EX_TEMPFAIL = 75


def is_limit(text):
    return bool(LIMIT_RE.search(text))


def parse_reset(text, now=None):
    """Return an aware UTC datetime for the reset, or None. `now` is aware UTC.

    Clock times without a timezone are taken as UTC-agnostic local wall time of
    the machine running the watchdog (assumption; unverified against real output).
    """
    now = now or datetime.now(timezone.utc)
    m = EPOCH_RE.search(text)
    if m:
        return datetime.fromtimestamp(int(m.group(1)), timezone.utc)
    m = CLOCK_RE.search(text)
    if not m:
        return None
    hour, minute, ampm = int(m.group(1)), int(m.group(2) or 0), (m.group(3) or "").lower()
    if ampm == "pm" and hour < 12:
        hour += 12
    if ampm == "am" and hour == 12:
        hour = 0
    if hour > 23 or minute > 59:
        return None
    local_now = now.astimezone()
    target = local_now.replace(hour=hour, minute=minute, second=0, microsecond=0)
    if target <= local_now:
        target += timedelta(days=1)
    return target.astimezone(timezone.utc)


def wait_seconds(text, margin, fallback, now=None):
    now = now or datetime.now(timezone.utc)
    reset = parse_reset(text, now)
    if reset is None:
        return fallback, False
    return max(0, (reset - now).total_seconds()) + margin, True


def log_event(path, **event):
    if not path:
        return
    event["at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("a", encoding="utf-8") as f:
        f.write(json.dumps(event) + "\n")


def run_once(cmd, cwd):
    """Run cmd, stream output through, return (exit_code, captured_text)."""
    proc = subprocess.Popen(cmd, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            text=True, errors="replace")
    lines = []
    for line in proc.stdout:
        sys.stdout.write(line)
        lines.append(line)
    return proc.wait(), "".join(lines)


def run(args, command, runner=run_once, sleeper=time.sleep):
    resume = shlex.split(args.resume_cmd) if args.resume_cmd else [
        "claude", "--resume", args.session_id, "-p", "Continue the interrupted task."]
    cmd, waits = command, 0
    while True:
        log_event(args.events, story=args.story, session=args.session_id, status="running")
        code, text = runner(cmd, args.cwd)
        if code == 0:
            log_event(args.events, story=args.story, session=args.session_id, status="finished")
            return 0
        if not is_limit(text):
            log_event(args.events, story=args.story, session=args.session_id, status="failed", exit=code)
            return code
        if waits >= args.max_waits:
            log_event(args.events, story=args.story, session=args.session_id, status="paused-rate-limit-gave-up")
            return EX_TEMPFAIL
        seconds, parsed = wait_seconds(text, args.margin, args.fallback_wait)
        log_event(args.events, story=args.story, session=args.session_id, status="paused-rate-limit",
                  wait_seconds=int(seconds), reset_parsed=parsed)
        sleeper(seconds)
        cmd, waits = resume, waits + 1


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="mode", required=True)
    r = sub.add_parser("run")
    r.add_argument("--story", required=True)
    r.add_argument("--session-id", required=True)
    r.add_argument("--cwd")
    r.add_argument("--events", default="decisions/dispatch-events.jsonl")
    r.add_argument("--margin", type=int, default=300)
    r.add_argument("--fallback-wait", type=int, default=5 * 3600)
    r.add_argument("--max-waits", type=int, default=5)
    r.add_argument("--resume-cmd")
    args, rest = ap.parse_known_args(argv)
    command = rest[1:] if rest[:1] == ["--"] else rest
    if not command:
        ap.error("missing worker command after --")
    return run(args, command)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
