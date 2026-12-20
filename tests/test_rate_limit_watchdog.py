import argparse
import contextlib
import io
import json
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import rate_limit_watchdog as w  # noqa: E402

NOW = datetime(2026, 1, 5, 12, 0, tzinfo=timezone.utc)


def args(**kw):
    base = dict(story="S-1", session_id="sid", cwd=None, events=None, margin=300,
                fallback_wait=18000, max_waits=2, resume_cmd=None)
    base.update(kw)
    return argparse.Namespace(**base)


class Fake:
    def __init__(self, results):
        self.results, self.cmds, self.sleeps = list(results), [], []

    def runner(self, cmd, cwd):
        self.cmds.append(cmd)
        return self.results.pop(0)

    def sleeper(self, s):
        self.sleeps.append(s)


class Detect(unittest.TestCase):
    def test_limit_detected(self):
        self.assertTrue(w.is_limit("Claude usage limit reached. Your limit will reset at 3pm"))
        self.assertFalse(w.is_limit("AssertionError: test failed"))

    def test_epoch(self):
        reset = w.parse_reset("Claude AI usage limit reached|1767614400", NOW)
        self.assertEqual(reset, datetime.fromtimestamp(1767614400, timezone.utc))

    def test_clock_is_in_future(self):
        reset = w.parse_reset("limit reached, resets at 3pm", NOW)
        self.assertGreater(reset, NOW)
        self.assertEqual(reset.astimezone().hour, 15)

    def test_unparseable(self):
        self.assertIsNone(w.parse_reset("limit reached, try later", NOW))
        self.assertIsNone(w.parse_reset("resets at 25:00", NOW))

    def test_wait_adds_margin_and_falls_back(self):
        s, ok = w.wait_seconds("limit reached|%d" % (NOW.timestamp() + 600), 300, 999, NOW)
        self.assertEqual((s, ok), (900, True))
        self.assertEqual(w.wait_seconds("usage limit", 300, 999, NOW), (999, False))


class Loop(unittest.TestCase):
    def test_success_no_wait(self):
        f = Fake([(0, "ok")])
        self.assertEqual(w.run(args(), ["w"], f.runner, f.sleeper), 0)
        self.assertEqual(f.sleeps, [])

    def test_real_failure_not_retried(self):
        f = Fake([(1, "AssertionError")])
        self.assertEqual(w.run(args(), ["w"], f.runner, f.sleeper), 1)
        self.assertEqual(len(f.cmds), 1)

    def test_limit_waits_then_resumes(self):
        f = Fake([(1, "usage limit reached"), (0, "done")])
        self.assertEqual(w.run(args(), ["w"], f.runner, f.sleeper), 0)
        self.assertEqual(f.sleeps, [18000])
        self.assertEqual(f.cmds[1][:3], ["claude", "--resume", "sid"])

    def test_custom_resume_cmd(self):
        f = Fake([(1, "usage limit"), (0, "")])
        w.run(args(resume_cmd="echo go"), ["w"], f.runner, f.sleeper)
        self.assertEqual(f.cmds[1], ["echo", "go"])

    def test_gives_up(self):
        f = Fake([(1, "usage limit")] * 5)
        self.assertEqual(w.run(args(max_waits=1), ["w"], f.runner, f.sleeper), w.EX_TEMPFAIL)
        self.assertEqual(len(f.sleeps), 1)

    def test_events_logged_and_not_failure(self):
        with tempfile.TemporaryDirectory() as d:
            ev = str(Path(d) / "sub" / "e.jsonl")
            f = Fake([(1, "usage limit"), (0, "")])
            w.run(args(events=ev), ["w"], f.runner, f.sleeper)
            statuses = [json.loads(x)["status"] for x in Path(ev).read_text().splitlines()]
            self.assertEqual(statuses, ["running", "paused-rate-limit", "running", "finished"])


class Clock:
    def __init__(self, step):
        self.t, self.step = 0.0, step

    def __call__(self):
        v = self.t
        self.t += self.step
        return v


def events_of(path):
    return [json.loads(x) for x in Path(path).read_text().splitlines()]


class Outcome(unittest.TestCase):
    def go(self, results, heads, step=120, **kw):
        heads = list(heads)
        with tempfile.TemporaryDirectory() as d:
            ev = str(Path(d) / "e.jsonl")
            f = Fake(results)
            code = w.run(args(events=ev, **kw), ["w"], f.runner, f.sleeper,
                         head=lambda cwd: heads.pop(0), clock=Clock(step))
            return code, events_of(ev)

    def test_done_records_exit_and_outcome(self):
        code, evs = self.go([(0, "all good")], ["a", "b"])
        self.assertEqual(code, 0)
        self.assertEqual((evs[-1]["status"], evs[-1]["exit"], evs[-1]["outcome"]), ("finished", 0, "done"))
        self.assertEqual(evs[-1]["story"], "S-1")
        self.assertEqual(evs[-1]["session"], "sid")

    def test_nonzero_exit_is_failed(self):
        code, evs = self.go([(2, "boom")], ["a", "b"])
        self.assertEqual(code, 2)
        self.assertEqual((evs[-1]["status"], evs[-1]["exit"], evs[-1]["outcome"]), ("failed", 2, "failed"))

    def test_short_run_without_commits_is_failed(self):
        code, evs = self.go([(0, "ok")], ["a", "a"], step=5)
        self.assertEqual(code, 0)
        self.assertEqual((evs[-1]["status"], evs[-1]["outcome"]), ("finished", "failed"))

    def test_short_run_with_commits_is_done(self):
        _, evs = self.go([(0, "ok")], ["a", "b"], step=5)
        self.assertEqual(evs[-1]["outcome"], "done")

    def test_long_run_without_commits_is_done(self):
        _, evs = self.go([(0, "ok")], ["a", "a"], step=300)
        self.assertEqual(evs[-1]["outcome"], "done")

    def test_unknown_head_skips_short_run_rule(self):
        _, evs = self.go([(0, "ok")], [None], step=5)
        self.assertEqual(evs[-1]["outcome"], "done")

    def test_critical_report_is_blocked(self):
        _, evs = self.go([(0, "Stopped: CRITICAL decision logged")], ["a", "a"], step=5)
        self.assertEqual((evs[-1]["status"], evs[-1]["outcome"]), ("finished", "blocked"))

    def test_lowercase_blocked_prose_is_not_blocked(self):
        _, evs = self.go([(0, "unblocked the blocked path")], ["a", "b"])
        self.assertEqual(evs[-1]["outcome"], "done")

    def test_rate_limit_events_have_outcome(self):
        code, evs = self.go([(1, "usage limit")] * 3, ["a"], max_waits=1)
        self.assertEqual(code, w.EX_TEMPFAIL)
        self.assertEqual([e["status"] for e in evs],
                         ["running", "paused-rate-limit", "running", "paused-rate-limit-gave-up"])
        self.assertEqual(evs[-1]["outcome"], "paused-rate-limit")
        self.assertEqual(evs[1]["outcome"], "paused-rate-limit")

    def test_duration_counts_active_time_across_resume(self):
        _, evs = self.go([(1, "usage limit"), (0, "ok")], ["a", "a"], step=20)
        self.assertEqual(evs[-1]["duration_seconds"], 40)
        self.assertEqual(evs[-1]["outcome"], "failed")


class Wait(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = str(Path(self.tmp.name) / "e.jsonl")

    def put(self, *evs):
        with open(self.path, "a") as f:
            for e in evs:
                f.write(json.dumps(e) + "\n")

    def wargs(self, stories, **kw):
        base = dict(stories=stories, events=self.path, timeout=100, poll=10, since=None)
        base.update(kw)
        return argparse.Namespace(**base)

    def do(self, stories, sleeper=lambda s: None, **kw):
        out = io.StringIO()
        code = w.wait(self.wargs(stories, **kw), sleeper=sleeper, clock=Clock(1), out=out)
        return code, out.getvalue().splitlines()

    def test_all_done_one_line_each(self):
        self.put({"story": "A", "session": "s1", "status": "finished", "exit": 0, "outcome": "done"},
                 {"story": "B", "session": "s2", "status": "failed", "exit": 3, "outcome": "failed"})
        code, lines = self.do(["A", "B"])
        self.assertEqual(code, 1)
        self.assertEqual(lines, ["A done exit=0 status=finished session=s1",
                                 "B failed exit=3 status=failed session=s2"])

    def test_exit_zero_when_all_done(self):
        self.put({"story": "A", "status": "finished", "exit": 0, "outcome": "done"})
        self.assertEqual(self.do(["A"])[0], 0)

    def test_blocks_until_final_event_appears(self):
        self.put({"story": "A", "status": "running"})
        polls = []

        def sleeper(s):
            polls.append(s)
            if len(polls) == 2:
                self.put({"story": "A", "status": "finished", "exit": 0, "outcome": "done"})

        code, lines = self.do(["A"], sleeper=sleeper)
        self.assertEqual((code, len(polls)), (0, 2))
        self.assertTrue(lines[0].startswith("A done"))

    def test_paused_is_not_final_but_gave_up_is(self):
        self.put({"story": "A", "status": "paused-rate-limit", "outcome": "paused-rate-limit"})
        code, lines = self.do(["A"], timeout=5)
        self.assertEqual((code, lines), (w.EX_TIMEOUT, ["A pending status=paused-rate-limit"]))
        self.put({"story": "A", "status": "paused-rate-limit-gave-up", "outcome": "paused-rate-limit"})
        code, lines = self.do(["A"])
        self.assertEqual(code, 1)
        self.assertIn("A paused-rate-limit", lines[0])

    def test_timeout_reports_pending_and_finished(self):
        self.put({"story": "A", "status": "finished", "exit": 0, "outcome": "done"})
        code, lines = self.do(["A", "B"], timeout=5)
        self.assertEqual(code, w.EX_TIMEOUT)
        self.assertEqual(lines[1], "B pending (no events)")
        self.assertTrue(lines[0].startswith("A done"))

    def test_missing_file_and_bad_lines(self):
        code, lines = self.do(["A"], timeout=3)
        self.assertEqual(code, w.EX_TIMEOUT)
        with open(self.path, "a") as f:
            f.write("not json\n")
        self.put({"story": "A", "status": "finished", "exit": 0, "outcome": "done"})
        self.assertEqual(self.do(["A"])[0], 0)

    def test_since_ignores_stale_events(self):
        self.put({"story": "A", "status": "finished", "exit": 0, "outcome": "done", "at": "2026-01-01T00:00:00+00:00"})
        code, _ = self.do(["A"], timeout=3, since="2026-02-01T00:00:00+00:00")
        self.assertEqual(code, w.EX_TIMEOUT)

    def test_cli_wait(self):
        self.put({"story": "A", "status": "finished", "exit": 0, "outcome": "done"})
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = w.main(["wait", "A", "--events", self.path, "--timeout", "1"])
        self.assertEqual((code, out.getvalue()), (0, "A done exit=0 status=finished session=None\n"))


if __name__ == "__main__":
    unittest.main()
