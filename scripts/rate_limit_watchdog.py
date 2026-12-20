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
Final events carry `exit` and `outcome` = done|blocked|failed|paused-rate-limit.
failed = non-zero exit, or active run under --min-seconds (60) with no new commit;
blocked = output mentions CRITICAL/BLOCKED. Existing fields and statuses are unchanged.

  rate_limit_watchdog.py wait S-2.6 S-2.7 [--events F] [--timeout 3000] [--poll 15]
      Blocks until each story has a final event (or the timeout) and prints one line
      per story: `<story> <outcome> exit=<n> status=<s> session=<id>`. Exit 0 all done,
      1 any not done, 124 timeout with stories still pending.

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
EX_TIMEOUT = 124
MIN_RUN_SECONDS = 60
BLOCKED_RE = re.compile(r"\bCRITICAL\b|\bBLOCKED\b|(?i:status:\s*blocked)")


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


def git_head(cwd):
    """Current HEAD sha in cwd, or None when it cannot be determined."""
    try:
        r = subprocess.run(["git", "rev-parse", "HEAD"], cwd=cwd, capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.SubprocessError):
        return None
    return r.stdout.strip() if r.returncode == 0 and r.stdout.strip() else None


def classify(code, text, seconds, commits, min_seconds=MIN_RUN_SECONDS):
    """Outcome of a finished (non-limit) run: done | blocked | failed.

    failed  = non-zero exit, or a run under min_seconds that made no commits
              (commits is None when unknown: that rule is then skipped).
    blocked = the worker reported a CRITICAL/blocked decision.
    """
    if code != 0:
        return "failed"
    if BLOCKED_RE.search(text):
        return "blocked"
    if commits == 0 and seconds < min_seconds:
        return "failed"
    return "done"


def run(args, command, runner=run_once, sleeper=time.sleep, head=git_head, clock=time.monotonic):
    resume = shlex.split(args.resume_cmd) if args.resume_cmd else [
        "claude", "--resume", args.session_id, "-p", "Continue the interrupted task."]
    min_seconds = getattr(args, "min_seconds", MIN_RUN_SECONDS)
    cmd, waits, active = command, 0, 0.0
    head0 = head(args.cwd)
    ev = dict(story=args.story, session=args.session_id)

    def commit_count():
        """0 when HEAD did not move, 1 when it did, None when unknown."""
        if head0 is None:
            return None
        return 0 if head(args.cwd) == head0 else 1

    while True:
        log_event(args.events, status="running", **ev)
        t0 = clock()
        code, text = runner(cmd, args.cwd)
        active += clock() - t0
        if code == 0 or not is_limit(text):
            outcome = classify(code, text, active, commit_count(), min_seconds)
            log_event(args.events, status="finished" if code == 0 else "failed", exit=code,
                      outcome=outcome, duration_seconds=int(active), **ev)
            return code
        if waits >= args.max_waits:
            log_event(args.events, status="paused-rate-limit-gave-up", exit=code,
                      outcome="paused-rate-limit", **ev)
            return EX_TEMPFAIL
        seconds, parsed = wait_seconds(text, args.margin, args.fallback_wait)
        log_event(args.events, status="paused-rate-limit", exit=code, outcome="paused-rate-limit",
                  wait_seconds=int(seconds), reset_parsed=parsed, **ev)
        sleeper(seconds)
        cmd, waits = resume, waits + 1


FINAL_STATUSES = ("finished", "failed", "paused-rate-limit-gave-up")


def read_events(path):
    out = []
    try:
        lines = Path(path).read_text(encoding="utf-8").splitlines()
    except OSError:
        return out
    for line in lines:
        try:
            e = json.loads(line)
        except ValueError:
            continue
        if isinstance(e, dict):
            out.append(e)
    return out


def story_state(events, story, since=None):
    """(last event of the story at/after `since` (ISO string), is it final)."""
    mine = [e for e in events if e.get("story") == story and (not since or e.get("at", "") >= since)]
    if not mine:
        return None, False
    return mine[-1], mine[-1].get("status") in FINAL_STATUSES


def summary_line(story, last, final):
    if last is None:
        return "%s pending (no events)" % story
    if not final:
        return "%s pending status=%s" % (story, last.get("status"))
    return "%s %s exit=%s status=%s session=%s" % (
        story, last.get("outcome") or "unknown", last.get("exit", "?"), last.get("status"), last.get("session"))


def wait(args, sleeper=time.sleep, clock=time.monotonic, out=None):
    """Block until every story has a final event or the timeout passes; one line per story.

    Returns 0 when all are done, 1 when all are final but any is not done, 124 on timeout.
    """
    out = out or sys.stdout
    deadline = clock() + args.timeout
    while True:
        states = {s: story_state(read_events(args.events), s, args.since) for s in args.stories}
        pending = [s for s, (_, final) in states.items() if not final]
        if not pending or clock() >= deadline:
            break
        sleeper(args.poll)
    for s in args.stories:
        out.write(summary_line(s, *states[s]) + "\n")
    if pending:
        return EX_TIMEOUT
    return 0 if all(states[s][0].get("outcome") == "done" for s in args.stories) else 1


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
    r.add_argument("--min-seconds", type=int, default=MIN_RUN_SECONDS)
    w = sub.add_parser("wait", help="block until all stories reach a final event")
    w.add_argument("stories", nargs="+")
    w.add_argument("--events", default="decisions/dispatch-events.jsonl")
    w.add_argument("--timeout", type=int, default=3000)
    w.add_argument("--poll", type=int, default=15)
    w.add_argument("--since", help="ignore events older than this ISO timestamp")
    args, rest = ap.parse_known_args(argv)
    if args.mode == "wait":
        if rest:
            ap.error("unexpected arguments: %s" % " ".join(rest))
        return wait(args)
    command = rest[1:] if rest[:1] == ["--"] else rest
    if not command:
        ap.error("missing worker command after --")
    return run(args, command)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
