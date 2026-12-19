import argparse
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


if __name__ == "__main__":
    unittest.main()
