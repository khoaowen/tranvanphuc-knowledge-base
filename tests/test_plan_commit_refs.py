"""Advisory check: commits cited by a built or done plan are on origin/main.

A squash-merge leaves a plan citing commits that exist only on the deleted
story branch. Every backticked 7 to 40 character hex token in a plan whose
status is ``built`` or ``done`` counts as a cited commit, and each one that is
not an ancestor of ``origin/main`` (or does not resolve) is warned about. It
never fails on a finding, and it skips in a shallow clone or without
``origin/main``. Reads the repository through local git only; no network,
fetch, secrets or models.
"""

import os
import re
import subprocess
import sys
import tempfile
import unittest
import warnings
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

PLAN_PATTERNS = ("*-plan.md", "plan-*.md")
MAIN_REF = "origin/main"
FRONTMATTER_RE = re.compile(r"\A---[ \t]*\r?\n(.*?)^---[ \t]*\r?$", re.DOTALL | re.MULTILINE)
CITING_STATUS_RE = re.compile(
    r"^status:[ \t]*(['\"]?)(?:built|done)\1[ \t]*(?:#.*)?\r?$", re.MULTILINE
)
CITATION_RE = re.compile(r"`([0-9a-fA-F]{7,40})`")


def cited_commits(text):
    """Return the commits a plan cites, once each, in order. Empty unless built or done."""
    frontmatter = FRONTMATTER_RE.match(text)
    if not frontmatter or not CITING_STATUS_RE.search(frontmatter.group(1)):
        return []
    return list(dict.fromkeys(CITATION_RE.findall(text)))


def git_env():
    """The caller's environment without GIT_DIR-style variables, with no lazy fetch."""
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env["GIT_NO_LAZY_FETCH"] = "1"
    return env


def git(repo, *args, env=None):
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        env=env or git_env(),
        capture_output=True,
        text=True,
    )


def cannot_check(repo):
    """Return why ancestry cannot be judged in this repository, or None."""
    shallow = git(repo, "rev-parse", "--is-shallow-repository")
    if shallow.returncode != 0:
        return "not a git repository"
    if shallow.stdout.strip() != "false":
        return "shallow clone"
    if git(repo, "rev-parse", "--verify", "--quiet", f"{MAIN_REF}^{{commit}}").returncode != 0:
        return f"{MAIN_REF} does not resolve"
    return None


def is_on_main(repo, sha):
    return git(repo, "merge-base", "--is-ancestor", sha, MAIN_REF).returncode == 0


def unreachable_citations(repo):
    """Return (plan, sha) pairs under repo/_bmad-output whose sha is not on origin/main."""
    reason = cannot_check(repo)
    if reason:
        raise unittest.SkipTest(f"cannot check cited commits: {reason}")
    output = Path(repo) / "_bmad-output"
    plans = sorted({path for pattern in PLAN_PATTERNS for path in output.rglob(pattern)})
    findings = []
    for plan in plans:
        for sha in cited_commits(plan.read_text(encoding="utf-8")):
            if not is_on_main(repo, sha):
                findings.append((plan.relative_to(repo).as_posix(), sha))
    return findings


def advise(repo):
    """Warn for every unreachable citation in the repository. Never fails on one."""
    for plan, sha in unreachable_citations(repo):
        message = f"{plan}: cites commit {sha}, which is not an ancestor of {MAIN_REF}"
        print(f"ADVISORY plan commit ref: {message}", file=sys.stderr)
        warnings.warn(message, UserWarning, stacklevel=2)


def plan_text(status, body):
    header = "" if status is None else f"status: {status}\n"
    return f"---\ntitle: 'T'\n{header}---\n\n{body}\n"


class ExtractionTest(unittest.TestCase):
    BODY = "Built as commits `e533c29` and `dcc0dd7`, then `e533c29` again."
    BOTH = ["e533c29", "dcc0dd7"]

    def test_built_and_done_plans_cite_each_token_once(self):
        for status in ("done", "built", "'done'", '"built"'):
            with self.subTest(status=status):
                self.assertEqual(cited_commits(plan_text(status, self.BODY)), self.BOTH)

    def test_the_word_commit_is_not_needed(self):
        text = plan_text("done", "See `e533c29`; `dcc0dd7`.")
        self.assertEqual(cited_commits(text), self.BOTH)

    def test_seven_and_forty_characters_are_tokens(self):
        long = "a1" * 20
        text = plan_text("done", f"`abcdef1` `{long}`")
        self.assertEqual(cited_commits(text), ["abcdef1", long])

    def test_other_or_no_status_cites_nothing(self):
        for status in ("in-progress", "draft", "blocked", "'ready'", "done-ish", None):
            with self.subTest(status=status):
                self.assertEqual(cited_commits(plan_text(status, self.BODY)), [])

    def test_no_frontmatter_cites_nothing(self):
        self.assertEqual(cited_commits(f"# Plan\n\nstatus: done\n\n{self.BODY}\n"), [])

    def test_status_outside_the_frontmatter_does_not_count(self):
        text = plan_text("draft", "status: done\n" + self.BODY + "\n\n---\n")
        self.assertEqual(cited_commits(text), [])

    def test_not_a_token(self):
        for body in (
            "`abcde1`",
            "`" + "a" * 41 + "`",
            "commit e533c29",
            "`git show e533c29`",
            "`e533c29..dcc0dd7`",
            "`e533c29…`",
            "`sha256:e533c29`",
        ):
            with self.subTest(body=body):
                self.assertEqual(cited_commits(plan_text("done", body)), [])


class TempRepoCase(unittest.TestCase):
    """A repository with one commit on origin/main and one only on a side branch."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.repo = self.tmp / "repo"
        self.repo.mkdir()
        self.run_git("init", "--quiet")
        self.first = self.commit("first")
        self.on_main = self.commit("second")
        self.run_git("update-ref", "refs/remotes/origin/main", self.on_main)
        self.run_git("checkout", "--quiet", "-b", "side")
        self.on_side = self.commit("side")

    def run_git(self, *args):
        env = git_env()
        env["GIT_CONFIG_GLOBAL"] = os.devnull
        env["GIT_CONFIG_NOSYSTEM"] = "1"
        identity = ("-c", "user.name=t", "-c", "user.email=t@example.invalid")
        result = git(self.repo, *identity, *args, env=env)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout.strip()

    def commit(self, message):
        self.run_git("commit", "--quiet", "--allow-empty", "-m", message)
        return self.run_git("rev-parse", "HEAD")

    def write_plan(self, name, status, *shas):
        path = self.repo / "_bmad-output" / "nested" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        body = " ".join(f"`{sha}`" for sha in shas)
        path.write_text(plan_text(status, body), encoding="utf-8")
        return path.relative_to(self.repo).as_posix()


class ReachabilityTest(TempRepoCase):
    def test_only_the_side_branch_commit_is_reported(self):
        plan = self.write_plan("story-x-plan.md", "done", self.first, self.on_main, self.on_side[:7])
        self.assertEqual(unreachable_citations(self.repo), [(plan, self.on_side[:7])])

    def test_both_file_name_patterns_are_read_once(self):
        ticket = self.write_plan("story-x-plan.md", "done", self.on_side)
        older = self.write_plan("plan-1-x.md", "built", self.on_side)
        both = self.write_plan("plan-2-x-plan.md", "done", self.on_side)
        self.write_plan("story-x.md", "done", self.on_side)
        self.assertEqual(
            unreachable_citations(self.repo),
            [(older, self.on_side), (both, self.on_side), (ticket, self.on_side)],
        )

    def test_a_token_that_names_no_object_is_reported(self):
        missing = "0" * 40
        plan = self.write_plan("story-x-plan.md", "done", missing)
        self.assertEqual(unreachable_citations(self.repo), [(plan, missing)])

    def test_findings_warn_and_do_not_fail(self):
        plan = self.write_plan("story-x-plan.md", "done", self.on_side)
        with self.assertWarns(UserWarning) as caught:
            advise(self.repo)
        for part in (plan, self.on_side):
            self.assertIn(part, str(caught.warning))

    def test_shallow_clone_is_skipped(self):
        clone = self.tmp / "shallow"
        self.run_git("clone", "--quiet", "--depth", "1", self.repo.as_uri(), str(clone))
        with self.assertRaisesRegex(unittest.SkipTest, "shallow clone"):
            advise(clone)

    def test_missing_origin_main_is_skipped(self):
        self.run_git("update-ref", "-d", "refs/remotes/origin/main")
        with self.assertRaisesRegex(unittest.SkipTest, "does not resolve"):
            advise(self.repo)


class RepositoryPlansTest(unittest.TestCase):
    def test_cited_commits_are_on_main(self):
        """Advisory: warns on an unreachable commit, never fails on one."""
        advise(ROOT)


if __name__ == "__main__":
    unittest.main()
