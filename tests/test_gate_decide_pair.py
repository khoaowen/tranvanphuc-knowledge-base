"""Story 3.17: the owner decides the omissions a stored pair found, with no new run. Synthetic text only: the pair is made
through the command line with canned replies, and the step itself runs with clients that raise on any call."""
import contextlib
import io
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))
import draft_omissions  # noqa: E402
import owner_gate as og  # noqa: E402
import queue_state  # noqa: E402
import review_summaries  # noqa: E402

T = ("[00:00:10] một hai ba\n[00:00:20] bốn năm sáu\n[00:01:00] chuyện bên lề\n[00:01:05] kể thêm nữa\n"
     "[00:02:00] lời khuyên khác\n[00:03:00] câu lặp lại\n[00:04:00] câu lặp lại\n[00:05:10] bảy tám chín\n")
SHORT_T = "[00:00:10] một hai ba\n[00:00:20] bốn năm sáu\n[00:05:10] bảy tám chín\n"  # the claims quote all of it
S = ("## [00:00:00] Một\n- Một hai ba.\n- Câu hai chủ sở hữu.\n- Bốn năm sáu.\n## [00:05:00] Hai\n- Bảy tám chín.\n")
STORY = {"topic": "chuyện bên lề", "quote": "chuyện bên lề kể thêm nữa"}  # 00:01:00-00:01:05
ADVICE = {"topic": "lời khuyên", "quote": "lời khuyên khác"}  # 00:02:00
REPEATED = {"topic": "câu lặp", "quote": "câu lặp lại"}  # 00:03:00 and 00:04:00
CLEAN = {"contradicts": False, "evidence": []}
CONTRADICTED = {"contradicts": True, "evidence": [
    {"quote": "bốn năm sáu", "timestamp": "00:00:20", "reason": "nói sáu, không phải hai",
     "contradicts_claim": True}]}
REWORDED = {"contradicts": True, "evidence": [
    {"quote": "bốn năm sáu", "timestamp": "00:00:20", "reason": "số được đọc khác với tóm tắt",
     "contradicts_claim": True}]}
VERDICT = "pass with 1 owner-asserted claims and 1 accepted omission"  # every accepted range lies inside g1's


def entry(did, rng, transcript=T, **over):
    """An owner's model-omission acceptance, or with kind=None a caption-gap one."""
    lo, hi = og.parse_range(rng)
    out = {"id": did, "kind": "model-omission", "range": rng, "disposition": "accepted-omitted", "source": "owner",
           "rationale": "a side story", "date": "2026-12-27",
           "evidence": {"segments": {k: v["sha256"] for k, v in og.segment_inventory(transcript).items()
                                     if lo <= v["start"] < hi}}, **over}
    return {k: v for k, v in out.items() if v is not None}


GAPS = entry("g1", "00:01:00-00:04:01", kind=None, rationale="captions off topic")
M_STORY, M_ADVICE = entry("m1", "00:01:00-00:01:06"), entry("m2", "00:02:00-00:02:01")


def git(folder, *argv):
    done = subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", "-c", "commit.gpgsign=false",
                           "-c", "core.autocrlf=false", *argv], cwd=folder, capture_output=True, text=True)
    if done.returncode:
        raise AssertionError(f"git {argv[0]}: {done.stderr}")


def commit(folder):
    """Commit everything in the temporary repository that holds `folder`."""
    git(folder, "add", "-A", ":/")
    git(folder, "commit", "-q", "--allow-empty", "-m", "x")


class Client:
    """Canned review replies: each claim quotes itself, and the audit reports `omissions`."""

    def __init__(self, *omissions, missing=(), concerns=(), defect=False, model="model-a"):
        self.omissions, self.missing, self.concerns, self._model = omissions, missing, concerns, model
        self.defect = defect  # the review finds a wrong attribution on the owner-asserted claim

    def __call__(self, prompt):
        if "<candidates>" in prompt:
            return json.dumps({"coverage_complete": not self.omissions, "omissions": list(self.omissions)})
        part = prompt.split("<timestamped_transcript>")[1].casefold()
        claims = []
        for cid, text in re.findall(r"^\[(c\d{3})\] (.*)\.$", prompt, re.M):
            if text.casefold() in part and cid not in self.missing:
                claims.append({"id": cid, "status": "in_slice", "supported": True, "attributed": True,
                               "qualifications_preserved": True, "contradicts": False, "finding": "", "quote": text})
            elif cid == "c002" and self.defect:
                claims.append({"id": cid, "status": "in_slice", "supported": True, "attributed": False,
                               "qualifications_preserved": True, "contradicts": False, "finding": "a guest said it",
                               "quote": "một hai ba"})
            else:
                claims.append({"id": cid, "status": "not_in_slice"})
        return json.dumps({"claims": claims, "concerns": list(self.concerns), "omitted_topics": []}, ensure_ascii=False)


class Forbidden:
    """The client of the offline step: the same review rules as `Client`, but any call fails the test."""

    def __init__(self, model="model-a"):
        self._model = model

    def __call__(self, prompt):
        raise AssertionError("the offline step called a model")


class Case(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        git(tmp.name, "init", "-q")
        self.videos = Path(tmp.name) / "videos"
        self.dir = self.make("2026-12-27-v")

    def make(self, name, transcript=T):
        folder = self.videos / name
        folder.mkdir(parents=True)
        (folder / "summary.md").write_text(S, encoding="utf-8")
        (folder / "metadata.json").write_text('{"video_id": "v"}', encoding="utf-8")
        self.put_transcript(folder, transcript)
        return folder

    def put_transcript(self, folder, transcript):
        """The transcript, and a ledger bound to it that makes c002 owner-asserted."""
        (folder / "transcript.md").write_text(transcript, encoding="utf-8")
        shas = {"summary_sha256": og.sha256_bytes(S.encode()), "transcript_sha256": og.sha256_bytes(transcript.encode())}
        (folder / og.LEDGER_NAME).write_text(json.dumps({**shas, "entries": [
            {"id": "a1", "anchor": "Câu hai chủ sở hữu.", "transcript_ref": "00:00:10-00:00:21",
             "rationale": {"basis": "audio-confirmed", "text": "owner listened"},
             "approval": {"approved_by": "owner", "approved_at": "2026-12-27T09:00:00Z", **shas}}]}), encoding="utf-8")

    def review_contradiction(self):
        """The owner's review of the contradiction that CONTRADICTED reports."""
        path = self.dir / og.LEDGER_NAME
        ledger = json.loads(path.read_text(encoding="utf-8"))
        ledger["entries"][0]["contradiction_review"] = {
            "term": "năm", "captions": [{"timestamp": "00:00:20", "text": "bốn năm sáu"}],
            "approval": ledger["entries"][0]["approval"]}
        path.write_text(json.dumps(ledger), encoding="utf-8")

    def decide(self, *entries, **top):
        (self.dir / og.DECISIONS_NAME).write_text(json.dumps({**top, "decisions": list(entries)}), encoding="utf-8")

    def main(self, *argv, client, checker=None):
        """(exit code, stdout, stderr) of ./review-summaries. `checker` answers the contradiction check; without one a
        call to it fails the test."""
        def ask(prompt):
            if checker is None:
                raise AssertionError("the offline step called the contradiction checker")
            return json.dumps(checker)
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.object(review_summaries, "_contradiction_client", lambda client: ask), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = review_summaries.main(["--no-commit", *argv], client=client)
        return code, out.getvalue(), err.getvalue()

    def run_one(self, client, *argv, checker=CLEAN):
        code, _, err = self.main("--videos-dir", str(self.videos), *argv, client=client, checker=checker)
        self.assertEqual(code, 0, err)
        return self.stored()

    def pair(self, provisional=(), final=(), checkers=(CLEAN, CLEAN), **kw):
        """Both runs through the command line. `provisional` and `final` are the omissions each audit reports."""
        first = self.run_one(Client(*provisional, **kw), checker=checkers[0])
        self.assertTrue(first["owner_gate"]["provisional"])
        return first, self.run_one(Client(*final, **kw), "--final", checker=checkers[1])

    def usual_pair(self):
        """Each run reports another omission, and only the caption gaps are decided."""
        self.decide(GAPS)
        first, final = self.pair([STORY], [ADVICE])
        self.assertEqual(final["verdict"], og.UNRESOLVED)
        return first, final

    def stored(self, name="review.md"):
        return json.loads((self.dir / name).read_text(encoding="utf-8"))

    def step(self, *argv, client=None, committed=True):
        """The offline step. Unless `committed` is False, the folder is first committed as it is, so an edited result
        also reaches the checks that come after the comparison with git."""
        if committed:
            commit(self.dir)
        return self.main("--decide-pair", str(self.dir), *argv, client=client or Forbidden())

    def files(self):
        return {p.name: p.read_bytes() for p in self.dir.iterdir()}

    def confirm(self):
        code, out, err = self.step()
        self.assertEqual((code, err), (0, ""))
        self.assertIn("confirms", out)
        return self.stored()

    def refused(self, *reasons, client=None, argv=(), committed=True):
        """The step exits 1, says why on stderr and leaves every file as it was; the video cannot be released."""
        before = self.files()
        code, out, err = self.step(*argv, client=client, committed=committed)
        self.assertEqual((code, out), (1, ""))
        self.assertIn("refused, nothing written", err)
        for reason in reasons:
            self.assertIn(reason, err)
        self.assertEqual(self.files(), before)
        if (self.dir / "review.md").exists() and og.previous_gate(self.dir):
            self.release()
            self.assertFalse(queue_state.publishable(self.dir))
            (self.dir / queue_state.RELEASE_NAME).unlink()
        return err

    def release(self, **over):
        gate = og.previous_gate(self.dir)
        hashes = og.input_hashes(self.dir, (self.dir / "summary.md").read_bytes(), (self.dir / "transcript.md").read_bytes())
        (self.dir / queue_state.RELEASE_NAME).write_text(json.dumps({
            "recorded_by": "owner", "recorded_at": "2026-12-27", "verdict": gate["verdict"], **hashes,
            "owner_asserted": [{"claim_id": "c002", "ledger_ref": "a1"}], **over}), encoding="utf-8")


class KeptProvisional(Case):
    """R1."""

    def test_the_final_run_keeps_the_exact_provisional_bytes_and_their_hash(self):
        self.decide(GAPS)
        self.run_one(Client(STORY))
        before = (self.dir / "review.md").read_bytes()
        final = self.run_one(Client(ADVICE), "--final")
        self.assertEqual((self.dir / og.PROVISIONAL_NAME).read_bytes(), before)
        self.assertEqual(final["owner_gate"]["provisional_sha256"], og.sha256_bytes(before))

    def test_a_final_run_with_nothing_to_compare_keeps_and_records_nothing(self):
        self.decide(GAPS)
        final = self.run_one(Client(STORY), "--final")
        self.assertEqual(final["verdict"], og.UNCONFIRMED)
        self.assertNotIn("provisional_sha256", final["owner_gate"])
        self.assertFalse((self.dir / og.PROVISIONAL_NAME).exists())

    def test_a_provisional_run_on_other_decisions_is_not_kept(self):
        self.decide(GAPS)
        self.run_one(Client(STORY))
        self.decide(GAPS, M_STORY)
        final = self.run_one(Client(STORY), "--final")
        self.assertEqual(final["verdict"], og.UNCONFIRMED)
        self.assertNotIn("provisional_sha256", final["owner_gate"])
        self.assertFalse((self.dir / og.PROVISIONAL_NAME).exists())


class Confirms(Case):
    """R2, R3, R10. `step` runs with a client and a contradiction checker that raise on any call."""

    def test_different_omissions_in_each_run_confirm_once_every_one_is_accepted(self):
        _, final = self.usual_pair()
        old_bytes, kept = (self.dir / "review.md").read_bytes(), (self.dir / og.PROVISIONAL_NAME).read_bytes()
        self.decide(GAPS, M_STORY, M_ADVICE)
        after = og.sha256_bytes((self.dir / og.DECISIONS_NAME).read_bytes())
        done = self.confirm()
        gate = done["owner_gate"]
        self.assertTrue(gate["confirmation"]["confirmed"])
        self.assertEqual((done["verdict"], gate["verdict"]), (VERDICT, VERDICT))
        self.assertTrue(done["coverage_complete"] and gate["coverage_complete"] and gate["final"])
        self.assertNotIn("unresolved", gate)
        self.assertEqual(gate["binding"]["decisions_sha256"], after)
        self.assertEqual(gate["decided_after_pair"], {
            "decisions_sha256_before": final["owner_gate"]["binding"]["decisions_sha256"],
            "decisions_sha256_after": after, "added": [M_STORY, M_ADVICE],
            "final_review_sha256": og.sha256_bytes(old_bytes)})
        self.assertEqual((self.dir / og.PROVISIONAL_NAME).read_bytes(), kept)
        self.assertEqual(done["omissions"], final["omissions"])  # what the audit reported stays on record

    def test_the_result_is_what_a_pair_run_with_these_decisions_would_have_stored(self):
        self.usual_pair()
        self.decide(GAPS, M_STORY, M_ADVICE)
        done = self.confirm()
        (self.dir / "review.md").unlink()
        _, fresh = self.pair([STORY], [ADVICE])
        del done["owner_gate"]["decided_after_pair"]
        for result in (done, fresh):
            del result["owner_gate"]["provisional_sha256"]
        self.assertEqual(done, fresh)

    def test_the_result_is_current_so_no_later_run_repeats_it(self):
        self.usual_pair()
        self.decide(GAPS, M_STORY, M_ADVICE)
        self.confirm()
        before = self.files()
        for argv in ((), ("--final",)):
            self.assertEqual(self.main("--videos-dir", str(self.videos), *argv, client=Forbidden())[0], 0)
        self.assertEqual(self.files(), before)

    def test_new_entries_may_sit_anywhere_and_one_may_cover_two_omissions(self):
        self.usual_pair()
        self.decide(entry("m1", "00:01:00-00:02:01"), GAPS)
        self.assertEqual([e["id"] for e in self.confirm()["owner_gate"]["decided_after_pair"]["added"]], ["m1"])

    def test_without_a_decisions_file_at_pair_time_the_old_hash_is_null(self):
        self.put_transcript(self.dir, SHORT_T)
        self.pair([], [{"topic": "x", "quote": "bốn năm sáu"}])
        self.decide(entry("m1", "00:00:20-00:00:21", SHORT_T))
        gate = self.confirm()["owner_gate"]
        self.assertIsNone(gate["decided_after_pair"]["decisions_sha256_before"])
        self.assertEqual(gate["verdict"], VERDICT)

    def test_an_omission_carried_from_an_earlier_run_is_decided_too(self):
        self.usual_pair()
        self.run_one(Client(), "--new-pair")
        final = self.run_one(Client(), "--final")
        self.assertEqual([o["carried"] for o in final["owner_gate"]["model_omissions_open"]], [True, True])
        self.assertEqual(final["omissions"], [])
        self.decide(GAPS, M_ADVICE)
        self.refused("omission 00:01:00-00:01:05 (chuyện bên lề), earlier run: undecided")
        self.decide(GAPS, M_STORY, M_ADVICE)
        done = self.confirm()
        self.assertEqual(done["owner_gate"]["supersedes"], final["owner_gate"]["supersedes"])

    def test_a_refused_pair_is_decided_later_with_more_entries(self):
        self.usual_pair()
        self.decide(GAPS, M_STORY)
        self.refused("omission 00:02:00 (lời khuyên), final run: undecided")
        self.decide(GAPS, M_STORY, M_ADVICE)
        self.confirm()

    def test_every_place_of_a_repeated_quote_can_be_decided(self):
        self.decide(GAPS)
        self.pair([REPEATED], [])
        first, second = entry("m1", "00:03:00-00:03:01"), entry("m2", "00:04:00-00:04:01")
        self.decide(GAPS, first)
        self.refused("ambiguous-location; also decide 00:04:00")
        self.decide(GAPS, first, second)
        self.confirm()


class ChangedInput(Case):
    """R4."""

    def setUp(self):
        super().setUp()
        self.usual_pair()
        self.decide(GAPS, M_STORY, M_ADVICE)

    def test_a_changed_file_is_named(self):
        for name in ("summary.md", "transcript.md", og.LEDGER_NAME):
            with self.subTest(name):
                path = self.dir / name
                before = path.read_bytes()
                path.write_bytes(before + b"\n")
                self.refused(f"{name}: it changed since the pair")
                path.write_bytes(before)
        (self.dir / og.LEDGER_NAME).unlink()
        self.refused(f"{og.LEDGER_NAME}: it changed since the pair")

    def test_other_review_rules_or_another_model_are_refused(self):
        self.refused("--model and --max-retries", client=Forbidden("model-b"))
        self.refused("rules: ", argv=("--max-retries", "2"))
        for name, value in (("RULES_VERSION", "owner-gate-99"), ("CONTRADICTION_MODEL", "another-model")):
            with self.subTest(name), mock.patch.object(og, name, value):
                self.refused("rules: ")
        with mock.patch.object(og, "_source_hash", lambda: "0" * 64):
            self.refused("rules: ")
        self.confirm()  # nothing else was in the way

    def test_a_file_that_changes_while_the_step_runs_is_not_bound_to(self):
        real = og.decide_pair
        for name in ("summary.md", "transcript.md", og.LEDGER_NAME, og.DECISIONS_NAME, "review.md", og.PROVISIONAL_NAME):
            with self.subTest(name):
                path = self.dir / name
                before = path.read_bytes()

                def late(*args):
                    result = real(*args)
                    path.write_bytes(before + b" ")
                    return result
                with mock.patch.object(og, "decide_pair", late):
                    code, _, err = self.step()
                self.assertEqual(code, 1)
                self.assertIn("changed while the step ran", err)
                self.assertEqual(path.read_bytes(), before + b" ")
                path.write_bytes(before)
        self.confirm()


class OnlyNewAcceptances(Case):
    """R5: the old file plus new accepted-omitted model entries, and nothing else."""

    OLD = entry("m0", "00:03:00-00:04:01")

    def setUp(self):
        super().setUp()
        self.decide(GAPS, self.OLD, note="owner")
        self.pair([STORY], [ADVICE])

    def test_the_same_entries_with_only_additions_confirm(self):
        self.decide(GAPS, self.OLD, M_STORY, M_ADVICE, note="owner")
        self.confirm()

    def test_an_edited_old_entry_is_named(self):
        for name, edited in {
                "reason": {**self.OLD, "rationale": "another reason"}, "a note field": {**self.OLD, "topic": "x"},
                "evidence": {**self.OLD, "evidence": {**self.OLD["evidence"], "note": "x"}},
                "range": entry("m0", "00:03:00-00:03:01"), "disposition": {**self.OLD, "disposition": "to-add"},
                "blanked": {**self.OLD, "disposition": ""}}.items():
            with self.subTest(name):
                self.decide(GAPS, edited, M_STORY, M_ADVICE, note="owner")
                self.refused("m0: this entry was edited since the pair")
        self.decide({**GAPS, "source": "x"}, self.OLD, M_STORY, M_ADVICE, note="owner")
        self.refused("g1: this entry was edited since the pair")

    def test_a_removed_renamed_or_repeated_old_entry_is_named(self):
        self.decide(GAPS, M_STORY, M_ADVICE, note="owner")
        self.refused("m0: this entry was removed since the pair")
        self.decide(GAPS, {**self.OLD, "id": "m9"}, M_STORY, M_ADVICE, note="owner")
        self.refused("m0: this entry was removed since the pair")
        self.decide(GAPS, self.OLD, self.OLD, M_STORY, M_ADVICE, note="owner")
        self.refused("m0: duplicate decision id")

    def test_a_reordered_old_entry_is_named(self):
        self.decide(self.OLD, GAPS, M_STORY, M_ADVICE, note="owner")
        self.refused("m0: this entry was moved")

    def test_another_top_level_key_is_refused(self):
        for name, top in (("changed", {"note": "x"}), ("removed", {}), ("added", {"note": "owner", "more": 1})):
            with self.subTest(name):
                self.decide(GAPS, self.OLD, M_STORY, M_ADVICE, **top)
                self.refused("a top-level key other than `decisions`", ", ".join(sorted(top)) or "none")

    def test_two_runs_that_saw_different_decisions_files_are_refused(self):
        """A file with an empty `decisions` list binds like no file, so its other keys can differ inside a pair."""
        self.put_transcript(self.dir, SHORT_T)
        for name in ("review.md", og.DECISIONS_NAME):
            (self.dir / name).unlink()
        self.run_one(Client())
        self.decide(note="x")
        self.run_one(Client({"topic": "x", "quote": "bốn năm sáu"}), "--final")
        self.decide(entry("m1", "00:00:20-00:00:21", SHORT_T), note="x")
        self.refused("the two runs did not record the same decisions file")

    def test_a_new_caption_gap_entry_is_named(self):
        self.decide(GAPS, self.OLD, M_STORY, M_ADVICE, entry("g2", "00:01:00-00:01:06", kind=None), note="owner")
        self.refused("g2: a new caption-gap entry")

    def test_no_new_entry_is_refused(self):
        self.refused("no new entry")
        (self.dir / og.DECISIONS_NAME).unlink()
        self.refused("m0: this entry was removed since the pair")

    def test_an_unfilled_draft_or_a_broken_file_is_refused(self):
        self.decide(GAPS, self.OLD, M_STORY, {**M_ADVICE, "disposition": "", "date": ""}, note="owner")
        self.refused("m2: disposition must be one of", "m2: missing or invalid date")
        for text in ("not json", "[]", '{"decisions": 1}', '{"note": "owner"}'):
            with self.subTest(text):
                (self.dir / og.DECISIONS_NAME).write_text(text, encoding="utf-8")
                self.refused()


class BoundedEntries(Case):
    """R6."""

    def setUp(self):
        super().setUp()
        self.usual_pair()

    def test_an_entry_shorter_than_its_omission_is_named(self):
        self.decide(GAPS, entry("m1", "00:01:00-00:01:05"), M_ADVICE)
        self.refused("m1: range 00:01:00-00:01:05 does not wholly contain any omission")

    def test_an_extra_entry_that_holds_no_omission_is_named_even_when_all_others_are_accepted(self):
        for rng in ("00:03:00-00:04:01", "00:01:00-00:01:05", "00:00:20-00:00:21"):
            with self.subTest(rng):
                self.decide(GAPS, M_STORY, M_ADVICE, entry("m3", rng))
                self.refused(f"m3: range {rng} does not wholly contain any omission")

    def test_an_extra_entry_over_another_place_of_a_repeated_quote_is_allowed(self):
        (self.dir / "review.md").unlink()
        self.pair([REPEATED], [REPEATED, ADVICE])
        self.decide(GAPS, M_ADVICE, entry("m3", "00:03:00-00:03:01"), entry("m4", "00:04:00-00:04:01"))
        self.confirm()


class Blocked(Case):
    """R7 and R8: every omission is decided, and something else still blocks."""

    def test_a_to_add_needs_a_new_candidate(self):
        self.usual_pair()
        self.decide(GAPS, M_STORY, {**M_ADVICE, "disposition": "to-add"})
        self.refused("m2: to-add", "a new candidate and a new pair")

    def test_a_failing_claim(self):
        self.decide(GAPS, entry("g2", "00:00:20-00:00:21", kind=None))
        self.pair([STORY], [ADVICE], missing=("c003",))
        self.decide(GAPS, entry("g2", "00:00:20-00:00:21", kind=None), M_STORY, M_ADVICE)
        self.refused("claim c003: transcript match fails")

    def test_a_material_concern_in_both_runs(self):
        self.decide(GAPS)
        self.pair([STORY], [ADVICE], concerns=[{"severity": "material", "finding": "sai số", "quote": "một hai ba"}])
        self.decide(GAPS, M_STORY, M_ADVICE)
        self.refused("material concern at 00:00:10, provisional run: sai số", "final run: sai số")

    def test_a_pending_caption(self):
        gaps = entry("g1", "00:02:00-00:04:01", kind=None)
        self.decide(gaps)
        self.pair([STORY], [ADVICE])
        self.decide(gaps, M_STORY, M_ADVICE)
        self.refused("pending captions 00:01:00-00:01:01 (provisional and final run)")

    def test_conflicting_caption_gap_decisions(self):
        old = [GAPS, entry("g2", "00:02:00-00:02:01", kind=None, disposition="reviewed",
                           summary_sha256=og.sha256_bytes(S.encode()))]
        self.decide(*old)
        self.pair([STORY], [ADVICE])
        self.decide(*old, M_STORY, M_ADVICE)
        self.refused("conflicts at 00:02:00-00:02:01")

    def test_an_undecided_omission(self):
        self.usual_pair()
        self.decide(GAPS, M_ADVICE)
        self.refused("omission 00:01:00-00:01:05 (chuyện bên lề), provisional run: undecided")

    def test_an_unreviewed_contradiction_in_either_run(self):
        for name, checkers in (("both", (CONTRADICTED, CONTRADICTED)), ("provisional", (CONTRADICTED, CLEAN)),
                               ("final", (CLEAN, CONTRADICTED))):
            with self.subTest(name):
                (self.dir / "review.md").unlink(missing_ok=True)
                self.decide(GAPS)
                self.pair([STORY], [ADVICE], checkers)
                self.decide(GAPS, M_STORY, M_ADVICE)
                self.refused("claim c002: owner-asserted claim contradicted by the transcript")

    def test_a_disagreement_that_no_other_blocker_explains_is_named(self):
        self.decide(GAPS)
        self.run_one(Client(STORY))
        minor = {"severity": "minor", "finding": "nhỏ", "quote": "một hai ba"}
        self.run_one(Client(ADVICE, concerns=[minor]), "--final")
        self.decide(GAPS, M_STORY, M_ADVICE)
        self.assertEqual(self.refused("the runs disagree on verdict").count("\n- "), 1)

    def test_a_comparison_that_does_not_confirm_is_refused_whatever_the_verdict(self):
        real = og.confirm_full
        with mock.patch.object(og, "confirm_full", lambda *runs: {**real(*runs), "confirmed": False}):
            self.usual_pair()
            self.decide(GAPS, M_STORY, M_ADVICE)
            self.refused(f"the final verdict is '{VERDICT}'")
        self.confirm()

    def test_decisions_of_the_pair_that_block_by_themselves(self):
        stale = {"segments": {"cap-000020": "0" * 64}}
        cases = {"(m0), final run: to-add": entry("m0", "00:03:00-00:04:01", disposition="to-add"),
                 "to-add at 00:00:10-00:00:11": entry("g2", "00:00:10-00:00:11", kind=None, disposition="to-add"),
                 "changed-evidence at 00:00:20-00:00:21": entry("g2", "00:00:20-00:00:21", kind=None, evidence=stale)}
        for reason, old in cases.items():
            with self.subTest(reason):
                (self.dir / "review.md").unlink(missing_ok=True)
                self.decide(GAPS, old)
                self.pair([STORY], [ADVICE])
                self.decide(GAPS, old, M_STORY, M_ADVICE)
                self.refused(reason)

    def test_an_entry_whose_captions_changed(self):
        self.usual_pair()
        stale = {**M_ADVICE, "evidence": {"segments": {"cap-000120": "0" * 64}}}
        self.decide(GAPS, M_STORY, stale)
        self.refused("final run: changed-evidence")


class AlteredResult(Case):
    """R9: a stored result that is not what the runs wrote is never decided."""

    def setUp(self):
        super().setUp()
        self.usual_pair()

    def rewrite(self, change, name="review.md"):
        data = self.stored(name)
        change(data)
        (self.dir / name).write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    def test_one_changed_byte_in_the_provisional_result(self):
        self.decide(GAPS, M_STORY, M_ADVICE)
        path = self.dir / og.PROVISIONAL_NAME
        data = path.read_bytes()
        at = data.index(b'"status": "pass"') + len(b'"status": "')
        path.write_bytes(data[:at] + b"q" + data[at + 1:])
        self.refused(f"{og.PROVISIONAL_NAME}: ")

    def test_an_omission_removed_from_the_provisional_result(self):
        self.decide(GAPS, M_ADVICE)  # the provisional run's omission is left undecided

        def change(data):
            gate = data["owner_gate"]
            data["omissions"], gate["model_omissions_open"] = [], []
            gate["model_coverage"].update(coverage_complete=True, omissions=[])
        self.rewrite(change, og.PROVISIONAL_NAME)
        self.refused(f"{og.PROVISIONAL_NAME}: ")

    def test_an_omission_removed_from_the_provisional_result_with_its_hash_updated(self):
        self.decide(GAPS, M_ADVICE)  # the provisional run's omission is left undecided

        def change(data):
            data["omissions"], gate = [], data["owner_gate"]
            gate["model_omissions_open"], gate["model_omissions_needed"] = [], []
            gate["model_coverage"].update(coverage_complete=True, omissions=[])
        self.rewrite(change, og.PROVISIONAL_NAME)
        sha = og.sha256_bytes((self.dir / og.PROVISIONAL_NAME).read_bytes())
        self.rewrite(lambda d: d["owner_gate"].update(provisional_sha256=sha))
        self.refused("cannot be reproduced")

    def test_a_missing_or_unreadable_provisional_result(self):
        self.decide(GAPS, M_STORY, M_ADVICE)
        path = self.dir / og.PROVISIONAL_NAME
        path.write_text("not json", encoding="utf-8")
        self.refused("SHA-256 differs")
        self.rewrite(lambda d: d["owner_gate"].update(provisional_sha256=og.sha256_bytes(b"not json")))
        self.refused("holds no owner_gate result")
        path.unlink()
        self.refused("cannot be read")

    def test_an_omission_deleted_from_the_stored_final_gate(self):
        self.decide(GAPS, M_STORY)  # the final run's omission is left undecided

        def coverage(data):
            data["owner_gate"]["model_coverage"]["omissions"] = []

        def everywhere(data):
            coverage(data)
            data["omissions"], data["owner_gate"]["model_omissions_open"] = [], []
            data["owner_gate"]["model_coverage"]["coverage_complete"] = True
        for change in (coverage, everywhere):
            with self.subTest(change.__name__):
                before = (self.dir / "review.md").read_bytes()
                self.rewrite(change)
                self.refused("cannot be reproduced")
                (self.dir / "review.md").write_bytes(before)

    def test_any_other_edit_of_the_stored_final_result(self):
        self.decide(GAPS, M_STORY, M_ADVICE)
        cases = {
            "claims": lambda d: d["claims"][0].update(status="flag"),
            "coverage_complete": lambda d: d.update(coverage_complete=0),
            "concerns": lambda d: d["concerns"].append({"severity": "minor"}),
            "summary_sha256": lambda d: d.update(summary_sha256="0" * 64),
            "owner_gate.confirmation": lambda d: d["owner_gate"]["confirmation"].update(overridden_findings=[{}]),
            "owner_gate.caveats": lambda d: d["owner_gate"]["caveats"].pop(),
            "owner_gate.coverage_basis": lambda d: d["owner_gate"]["mapping"][0].update(covered_words={}),
        }
        before = (self.dir / "review.md").read_bytes()
        for name, change in cases.items():
            with self.subTest(name):
                self.rewrite(change)
                self.refused("review.md: the stored result cannot be reproduced", name)
                (self.dir / "review.md").write_bytes(before)
        self.confirm()

    def test_no_usable_pair(self):
        self.decide(GAPS, M_STORY, M_ADVICE)
        final = (self.dir / "review.md").read_bytes()
        for key in ("provisional_sha256", "decisions_snapshot"):  # a pair stored before this story
            self.rewrite(lambda d: d["owner_gate"].pop(key))
            self.refused("before this step existed")
            (self.dir / "review.md").write_bytes(final)
        (self.dir / "review.md").write_bytes((self.dir / og.PROVISIONAL_NAME).read_bytes())
        self.refused("it holds a provisional result")
        for text in ("not json", "[]", '{"verdict": "pass"}'):
            (self.dir / "review.md").write_text(text, encoding="utf-8")
            self.refused("no owner_gate result")
        for broken in ("record", "binding", "gaps", "mapping"):
            (self.dir / "review.md").write_bytes(final)
            self.rewrite(lambda d: d["owner_gate"].update({broken: None}))
            self.refused()
        (self.dir / "review.md").unlink()
        self.refused("cannot read the stored final result")

    def test_an_unconfirmed_final_result(self):
        self.decide(GAPS, M_STORY)
        (self.dir / "review.md").unlink()
        self.assertEqual(self.run_one(Client(ADVICE), "--final")["verdict"], og.UNCONFIRMED)
        self.decide(GAPS, M_STORY, M_ADVICE)
        self.refused("was not compared with a provisional run")

    def test_an_already_confirmed_pair(self):
        self.decide(GAPS, M_STORY, M_ADVICE)
        self.confirm()
        before = self.files()
        code, _, err = self.step()
        self.assertEqual(code, 1)
        self.assertIn("already confirmed", err)
        self.assertEqual(self.files(), before)


class CommittedResult(Case):
    """D-356: review.md must be, byte for byte, the version committed in git at HEAD."""

    NONE = "review.md: it has no version committed in git at HEAD"
    DIFFERS = "review.md: it differs from the version committed in git at HEAD"

    def setUp(self):
        super().setUp()
        self.usual_pair()
        self.path = self.dir / "review.md"

    def accept(self):
        self.decide(GAPS, M_STORY, M_ADVICE)

    def edit(self):
        """An edit that the replay cannot see, because no decision affects the field."""
        data = self.stored()
        data["owner_gate"]["record"]["note"] = "edited by hand"
        self.path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    def test_the_committed_result_is_decided_whatever_else_is_not_committed(self):
        commit(self.dir)
        self.accept()
        (self.dir / "notes.txt").write_text("untracked", encoding="utf-8")
        code, _, err = self.step(committed=False)
        self.assertEqual((code, err), (0, ""))
        self.assertEqual(self.stored()["verdict"], VERDICT)

    def test_an_untracked_result_is_refused(self):
        self.accept()
        self.refused(self.NONE, committed=False)  # the repository has no commit at all
        git(self.dir, "commit", "-q", "--allow-empty", "-m", "x")
        self.refused(self.NONE, committed=False)
        git(self.dir, "add", "review.md")
        self.refused(self.NONE, committed=False)  # staged is not committed
        self.confirm()

    def test_a_modified_result_is_refused_although_it_can_be_reproduced(self):
        commit(self.dir)
        self.accept()
        before = self.path.read_bytes()
        self.edit()
        self.refused(self.DIFFERS, committed=False)
        git(self.dir, "add", "review.md")
        self.refused(self.DIFFERS, committed=False)
        self.path.write_bytes(before + b"\n")  # the same JSON, one byte longer
        self.refused(self.DIFFERS, committed=False)
        self.path.write_bytes(before)
        self.assertEqual(self.step(committed=False)[0], 0)

    def test_only_the_comparison_with_git_sees_such_an_edit(self):
        self.accept()
        self.edit()
        self.confirm()  # committed with the edit, so git history shows it

    def test_an_older_committed_version_does_not_count(self):
        commit(self.dir)
        before = self.path.read_bytes()
        self.edit()
        commit(self.dir)
        self.path.write_bytes(before)
        self.accept()
        self.refused(self.DIFFERS, committed=False)

    def test_no_repository_or_no_git_is_refused(self):
        self.accept()
        commit(self.dir)
        with mock.patch.object(og.subprocess, "run", side_effect=FileNotFoundError("git")):
            self.refused("review.md: git cannot be run", committed=False)
        root = self.videos.parent
        (root / ".git").rename(root / "not-git")
        with mock.patch.dict("os.environ", {"GIT_CEILING_DIRECTORIES": str(root.parent)}):
            self.refused(self.NONE, committed=False)


class Replay(Case):
    """A pair replayed under its own decisions reproduces both stored gates exactly."""

    def test_both_stored_gates_are_reproduced(self):
        to_add = entry("m5", "00:03:00-00:04:01", disposition="to-add", summary_sha256="0" * 64)
        minor = [{"severity": "minor", "finding": "nhỏ", "quote": "một hai ba"}]
        cases = {"undecided": ([GAPS], {}), "accepted": ([GAPS, M_STORY], {}), "to-add": ([GAPS, to_add], {}),
                 "pending captions": ([M_STORY], {}), "a failing claim": ([GAPS], {"missing": ("c003",)}),
                 "a minor concern": ([GAPS], {"concerns": minor}),
                 "a contradiction": ([GAPS], {"checkers": (CLEAN, CONTRADICTED)}),
                 "a defect on an owner-asserted claim": ([GAPS], {"defect": True}),
                 "a reviewed contradiction": ([GAPS], {"checkers": (CONTRADICTED, CLEAN)})}
        for name, (decisions, kw) in cases.items():
            with self.subTest(name):
                (self.dir / "review.md").unlink(missing_ok=True)
                if name == "a reviewed contradiction":
                    self.review_contradiction()
                self.decide(GAPS, note="an earlier decisions file")
                # An earlier run: the pair carries its omission and reuses its mapping and its contradiction check.
                self.run_one(Client(REPEATED), checker=kw.get("checkers", (CLEAN,))[0])
                self.decide(*decisions)
                first, final = self.pair([STORY], [ADVICE], **kw)
                self.assertTrue(first["owner_gate"]["delta"]["mapping"]["reused"])
                self.assertIn("carried", json.dumps(final["owner_gate"]["model_omissions_open"]))
                self.assertEqual(bool(first["owner_gate"]["overrides"]), name == "a reviewed contradiction")
                self.assertEqual("asserted-claim-defect" in {c["kind"] for c in final["owner_gate"]["caveats"]},
                                 name == "a defect on an owner-asserted claim")
                segments = og.segment_inventory(T)
                held = {"decisions": decisions}
                args = (og.validate_decisions(held, segments), final["owner_gate"]["binding"]["decisions_sha256"],
                        og.decisions_snapshot(held), segments, T, review_summaries.determine_verdict)
                one = og._replay(first["owner_gate"], *args)
                two = og._replay(final["owner_gate"], *args, one)
                self.assertEqual(json.loads(json.dumps(one)), first["owner_gate"])
                self.assertEqual(json.loads(json.dumps(two)), final["owner_gate"])


class Release(Case):
    """R11: the release rules are the existing ones."""

    def test_a_pair_the_step_confirmed_still_needs_the_owner_release_record(self):
        self.usual_pair()
        self.decide(GAPS, M_STORY, M_ADVICE)
        self.confirm()
        self.assertFalse(queue_state.publishable(self.dir))
        self.release()
        self.assertTrue(queue_state.publishable(self.dir))
        self.decide(GAPS, M_STORY, M_ADVICE, note="edited later")
        self.assertFalse(queue_state.publishable(self.dir))

    def test_a_contradiction_only_the_provisional_run_reported_must_be_in_the_release_record(self):
        self.review_contradiction()
        self.decide(GAPS)
        self.pair([STORY], [ADVICE], (CONTRADICTED, CLEAN), defect=True)
        self.decide(GAPS, M_STORY, M_ADVICE)
        finding, = self.confirm()["owner_gate"]["confirmation"]["overridden_findings"]
        self.assertEqual((finding["claim_id"], finding["reported_in"]), ("c002", ["provisional"]))
        self.release()
        self.assertFalse(queue_state.publishable(self.dir))
        self.release(overridden_findings=[finding])
        self.assertTrue(queue_state.publishable(self.dir))

    def test_the_reasons_both_runs_gave_for_a_reviewed_contradiction_survive_the_step(self):
        """Story 3.19: the step replays the stored findings, so the release still needs each run's own reason."""
        self.review_contradiction()
        self.decide(GAPS)
        self.pair([STORY], [ADVICE], (CONTRADICTED, REWORDED))
        self.decide(GAPS, M_STORY, M_ADVICE)
        findings = self.confirm()["owner_gate"]["confirmation"]["overridden_findings"]
        self.assertEqual([(f["reason"], f["reported_in"]) for f in findings],
                         [(CONTRADICTED["evidence"][0]["reason"], ["provisional"]),
                          (REWORDED["evidence"][0]["reason"], ["final"])])
        for name, listed, publishable in (("both", findings, True), ("one missing", findings[:1], False),
                                          ("other missing", findings[1:], False),
                                          ("no reason", [{**findings[0], "reason": None}, findings[1]], False)):
            with self.subTest(name):
                self.release(overridden_findings=listed)
                self.assertEqual(queue_state.publishable(self.dir), publishable)


class DraftFromThePair(Case):
    """R12, R13, from the pair to the confirmed result."""

    def draft(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = draft_omissions.main(["--model-omissions", str(self.dir), *argv])
        return code, out.getvalue(), err.getvalue()

    def test_the_drafts_of_both_runs_block_until_filled_in_and_then_confirm(self):
        self.usual_pair()
        code, out, _ = self.draft()
        entries = json.loads(out)
        self.assertEqual((code, [e["range"] for e in entries]), (0, ["00:01:00-00:01:06", "00:02:00-00:02:01"]))
        self.assertEqual({e[k] for e in entries for k in ("disposition", "source", "rationale", "date")}, {""})
        self.decide(GAPS, *entries)
        self.refused("model-001: disposition", "model-002: disposition")
        filled = {"disposition": "accepted-omitted", "source": "owner", "rationale": "aside", "date": "2026-12-27"}
        self.decide(GAPS, *({**e, **filled} for e in entries))
        self.confirm()
        self.assertEqual(json.loads(self.draft()[1]), [])  # every omission of the pair is decided now

    def test_the_kept_provisional_result_is_read_itself(self):
        """An omission that review.md does not name is still drafted when the provisional result reports it."""
        self.usual_pair()
        data = self.stored()
        for block in (data["owner_gate"], data["owner_gate"]["confirmation"]):
            block["model_omissions_needed"] = []
        (self.dir / "review.md").write_text(json.dumps(data), encoding="utf-8")
        self.assertEqual([e["topic"] for e in json.loads(self.draft()[1])], ["chuyện bên lề", "lời khuyên"])

    def test_a_missing_or_altered_provisional_result_gives_no_list(self):
        self.usual_pair()
        path = self.dir / og.PROVISIONAL_NAME
        path.write_bytes(path.read_bytes() + b" ")
        code, out, err = self.draft()
        self.assertEqual((code, out), (1, ""))
        self.assertIn("SHA-256 differs", err)
        path.unlink()
        code, out, err = self.draft()
        self.assertEqual((code, out), (1, ""))
        self.assertIn(og.PROVISIONAL_NAME, err)

    def test_earlier_omissions_are_listed_and_never_drafted(self):
        self.decide(GAPS)
        self.run_one(Client(REPEATED))
        earlier = self.videos.parent / "earlier-review.md"
        (self.dir / "review.md").rename(earlier)
        self.usual_pair()
        plain, listed = self.draft(), self.draft("--earlier", str(earlier))
        self.assertEqual((listed[0], listed[1]), (0, plain[1]))
        self.assertIn("for information only", listed[2])
        self.assertIn("00:03:00 câu lặp: 'câu lặp lại'", listed[2])

    def test_both_runs_of_an_earlier_pair_are_listed(self):
        self.decide(GAPS, entry("m0", "00:03:00-00:04:01"))
        self.pair([REPEATED], [])  # accepted, and only the earlier provisional run reported it
        earlier = self.videos.parent / "earlier"
        earlier.mkdir()
        for name in ("review.md", og.PROVISIONAL_NAME):
            (self.dir / name).rename(earlier / name)
        self.usual_pair()
        code, _, err = self.draft("--earlier", str(earlier / "review.md"))
        self.assertEqual(code, 0)
        self.assertIn("00:03:00 câu lặp", err)
        self.assertNotIn("incomplete", err)
        (earlier / og.PROVISIONAL_NAME).unlink()
        code, _, err = self.draft("--earlier", str(earlier / "review.md"))
        self.assertEqual(code, 0)
        self.assertIn("incomplete: the provisional result of this pair is missing", err)


if __name__ == "__main__":
    unittest.main()
