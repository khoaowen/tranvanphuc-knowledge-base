"""Story 3.20: each quote of the contradiction check carries its own verdict. A well-formed reply whose quotes all say no
is no contradiction, and every dismissed quote is listed in the report and in the release record. Synthetic text only, no
model calls: replies are canned, runs go through og.evaluate / og.finalize, releases through queue_state."""
import copy
import json
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))
import owner_gate as og  # noqa: E402
import queue_state  # noqa: E402
import test_gate_contradiction_reason as reason_tests  # noqa: E402
from test_gate_contradiction_reason import ABSENT, LATE, NEW, NOTHING, SPELLING, UNUSABLE, cite, said  # noqa: E402
from test_gate_contradiction_review import CAP_X, ON_X, ON_Y, OTHER, QUALIFIED, T  # noqa: E402
from test_owner_gate import sha  # noqa: E402

NO = False
WHY_NOT = "câu này chỉ nhắc lại thuật ngữ, không nói ngược với tóm tắt"
ANOTHER_WHY_NOT = "người nói chỉ giải thích thêm về thuật ngữ"
ENTRY = "ann-003"


def no(found, reason=WHY_NOT):
    """A quote whose own verdict says it does not contradict the claim."""
    return cite(found, reason, NO)


class Quotes(og.ContradictionChecker):
    """Answers the entry `ref` with this answer and these quotes, and every other entry with no contradiction."""

    def __init__(self, *items, contradicts=True, ref="a1"):
        self.items, self.contradicts, self.ref, self.calls = items, contradicts, ref, []

    def check(self, claim_text, transcript_text, entry):
        self.calls.append(entry["id"])
        mine = entry["id"] == self.ref and self.items
        return {"contradicts": bool(mine) and self.contradicts,
                "evidence": copy.deepcopy(list(self.items)) if mine else [], "scope": "whole-transcript",
                "transcript_sha256": sha(transcript_text)}


class Case(reason_tests.Case):
    def rows(self, gate):
        return [{k: r[k] for k in og.DISMISSED_KEYS} for r in gate["dismissed_quotes"]]

    def model(self, *replies, limit=100_000):
        """A model checker answering entry a1 with `replies` in turn, and entry a2 with no contradiction. Asking more
        often than there are replies fails the test. Returns the checker and the prompts sent for a1."""
        prompts, left = [], list(replies)

        def ask(prompt):
            if "Claim: Câu khác" in prompt:
                return NOTHING
            prompts.append(prompt)
            self.assertTrue(left, "the model was asked more often than the test allows")
            return left.pop(0)
        return og.ModelContradictionChecker(ask, limit, "m"), prompts

    def run_model(self, *replies, **kw):
        checker, prompts = self.model(*replies)
        return self.run_gate(checker=checker, **kw), prompts

    def blocked_model(self, text, *replies):
        """The run stops on entry a1 after exactly as many questions as there are replies."""
        checker, prompts = self.model(*replies)
        error, = self.errors(checker)
        self.assertEqual((error["ref"], len(prompts)), ("a1", len(replies)))
        self.assertIn(text, error["error"])

    def pair_with(self, first, second):
        provisional = self.run_gate(checker=first)
        final = self.run_gate(checker=second, final=True, previous=provisional)
        self.store(final)
        return provisional, final

    def listed(self, final):
        """The dismissed quotes of the confirmation, as the owner copies them into the release record."""
        return [{k: r[k] for k in og.DISMISSED_KEYS} for r in final["confirmation"]["dismissed_quotes"]]

    def release_with(self, final, rows, **over):
        return self.release(final, dismissed_quotes=rows, **over)

    def cached_outcome(self, gate):
        return next(o for o in gate["record"]["contradiction"].values() if o["evidence"])


class Asked(Case):
    """R1: the prompt."""

    def test_r1_the_prompt_asks_for_the_reason_and_then_a_yes_no_verdict_for_each_quote(self):
        checker, prompts = self.model(NOTHING)
        checker.check("GSSG do chủ sở hữu duyệt.", T, {"id": "a1"})
        asked = prompts[0].split(T)[1]  # after the transcript, so the words cannot come from it
        shape = asked[asked.index('{"contradicts"'):]
        self.assertLess(shape.index('"reason"'), shape.index('"contradicts_claim"'))  # the model reasons first
        item, = json.loads(shape.replace("bool", "true"))["evidence"]
        self.assertEqual(list(item), ["quote", "timestamp", "reason", "contradicts_claim"])
        for words in ("own verdict", "contradicts_claim: true", "false when it does not"):
            self.assertIn(words, asked)


class AllSayNo(Case):
    """R2 and R3: the ann-003 case, and the report."""

    def setUp(self):
        super().setUp()
        self.rename_entry("a1", ENTRY)
        self.quotes = [no(ON_X), no(OTHER, ANOTHER_WHY_NOT)]

    def rename_entry(self, old, new):
        path = self.dir / og.LEDGER_NAME
        ledger = json.loads(path.read_text(encoding="utf-8"))
        for entry in ledger["entries"]:
            entry["id"] = new if entry["id"] == old else entry["id"]
        path.write_text(json.dumps(ledger), encoding="utf-8")

    def test_r2_an_answer_of_yes_with_two_quotes_that_say_no_is_no_contradiction(self):
        checker = Quotes(*self.quotes, contradicts=True, ref=ENTRY)
        gate = self.run_gate(checker=checker)
        self.assertEqual((self.status(gate), gate["verdict"]), ("owner_asserted", f"provisional {QUALIFIED}"))
        self.assertEqual((gate["overrides"], gate["contradictions"]), ([], []))
        outcome = self.cached_outcome(gate)
        self.assertEqual((outcome["contradicts"], outcome["evidence"]), (False, self.quotes))

    def test_r2_the_reply_goes_through_the_model_checker_with_one_question(self):
        reply = said(*self.quotes)
        checker, prompts = self.model(reply)
        gate = self.run_gate(checker=checker)  # the entry is named ann-003, whose claim is the one asked about
        self.assertEqual((self.status(gate), len(prompts)), ("owner_asserted", 1))

    def test_r3_every_dismissed_quote_is_listed_with_its_time_and_reason(self):
        gate = self.run_gate(checker=Quotes(*self.quotes, ref=ENTRY))
        expected = [{"claim_id": "c002", "ledger_ref": ENTRY, "quote": q["quote"], "timestamp": q["timestamp"],
                     "reason": q["reason"]} for q in self.quotes]
        self.assertEqual(self.rows(gate), expected)
        self.assertEqual([{k: c[k] for k in og.DISMISSED_KEYS} for c in gate["caveats"] if c["kind"] == "dismissed-quote"],
                         expected)
        self.assertEqual(json.loads(json.dumps(gate))["dismissed_quotes"], gate["dismissed_quotes"])

    def test_r3_a_claim_nobody_dismissed_anything_on_lists_nothing(self):
        gate = self.run_gate(checker=Quotes(contradicts=False, ref=ENTRY))
        self.assertEqual(gate["dismissed_quotes"], [])
        self.assertFalse([c for c in gate["caveats"] if c["kind"] == "dismissed-quote"])

    def test_r3_a_reused_outcome_lists_the_same_quotes_without_a_new_question(self):
        first = self.run_gate(checker=Quotes(*self.quotes, ref=ENTRY))
        checker = Quotes(ref=ENTRY)
        again = self.run_gate(checker=checker, previous=json.loads(json.dumps(first)))
        self.assertEqual((checker.calls, self.rows(again)), ([], self.rows(first)))


class OneYes(Case):
    """R5: a quote that says yes is handled as today; one that says no is only listed."""

    def test_r5_a_reviewed_finding_beside_a_dismissed_quote(self):
        gate = self.run_gate(checker=Quotes(cite(ON_X), no(OTHER)))
        self.assert_reviewed(gate, CAP_X)
        self.assertEqual([e["quote"] for e in gate["overrides"][0]["evidence"]], [ON_X[0]])
        self.assertEqual([(r["quote"], r["timestamp"], r["reason"]) for r in gate["dismissed_quotes"]],
                         [(*OTHER, WHY_NOT)])

    def test_r5_an_unreviewed_finding_still_fails_the_claim_beside_a_dismissed_quote(self):
        gate = self.run_gate(checker=Quotes(no(ON_X), cite(OTHER, NEW)))
        self.assert_unreviewed(gate, "does not hold a caption")
        self.assertEqual([e["quote"] for e in gate["contradictions"][0]["evidence"]], [OTHER[0]])
        self.assertEqual([(r["quote"], r["reason"]) for r in gate["dismissed_quotes"]], [(ON_X[0], WHY_NOT)])

    def test_r5_the_order_of_the_quotes_changes_nothing(self):
        for items in ([cite(ON_X), no(OTHER)], [no(OTHER), cite(ON_X)]):
            with self.subTest(first=items[0]["contradicts_claim"]):
                gate = self.run_gate(checker=Quotes(*items))
                self.assert_reviewed(gate, CAP_X)
                self.assertEqual([r["quote"] for r in gate["dismissed_quotes"]], [OTHER[0]])

    def test_r5_a_dismissed_quote_is_not_a_reviewed_finding_and_a_yes_quote_is_not_dismissed(self):
        """The same quote with the two verdicts: only the yes one fails or is overridden."""
        self.assert_unreviewed(self.run_gate(checker=Quotes(cite(OTHER))), "does not hold a caption")
        gate = self.run_gate(checker=Quotes(no(OTHER)))
        self.assertEqual((self.status(gate), gate["contradictions"]), ("owner_asserted", []))

    def test_r5_a_pair_needs_the_overridden_finding_and_the_dismissed_quote_in_the_release(self):
        _, final = self.pair_with(Quotes(cite(ON_X), no(OTHER)), Quotes(cite(ON_X), no(OTHER)))
        self.assert_confirmed(final)
        rows = self.rows(final)
        self.assertTrue(self.release_with(final, rows))
        self.assertFalse(self.release_with(final, []))
        self.assertFalse(self.release(final, findings=[], dismissed_quotes=rows))


class BadVerdict(Case):
    """R6: a verdict that is missing or not a boolean blocks at once."""

    VERDICTS = {"missing": ABSENT, "null": None, "text true": "true", "text yes": "yes", "number 1": 1, "number 0": 0,
                "list": [True], "object": {"value": True}, "empty text": ""}

    def test_r6_the_reply_is_not_asked_again_and_the_entry_is_named(self):
        for name, verdict in self.VERDICTS.items():
            for top in (True, False):
                with self.subTest(name, top=top):
                    self.blocked_model("lack a verdict contradicts_claim that is true or false",
                                       said(cite(ON_X, SPELLING, verdict), contradicts=top))

    def test_r6_one_quote_without_a_verdict_blocks_the_whole_entry(self):
        for items in ([cite(ON_X), cite(OTHER, SPELLING, ABSENT)], [no(ON_X), cite(OTHER, SPELLING, "no")]):
            for final in (False, True):
                error, = self.errors(Quotes(*items), final=final)
                self.assertEqual(error["ref"], "a1")
                self.assertIn("1 of 2 cited items lack a verdict", error["error"])
                self.assertIn("not narrowed", error["error"])

    def test_r6_a_bad_verdict_blocks_before_a_missing_reason_is_asked_about(self):
        self.blocked_model("lack a verdict", said(cite(ON_X, ABSENT, ABSENT)))

    def test_r6_a_quote_that_is_not_verbatim_still_says_so_first(self):
        invented = ("câu bịa", "00:01:20")
        for top in (True, False):
            self.blocked_model("not verbatim", said(cite(invented, SPELLING, ABSENT), cite(ON_X), contradicts=top))


class Mixed(Case):
    """R7: the answer is no, but a quote says yes."""

    def test_r7_the_reply_is_not_asked_again_and_the_entry_is_named(self):
        for name, items in {"one yes": [cite(ON_X)], "a no and a yes": [no(ON_X), cite(OTHER)],
                            "yes and no reasons missing": [cite(ON_X, ABSENT)]}.items():
            with self.subTest(name):
                self.blocked_model("says there is no contradiction, but 1 of", said(*items, contradicts=False))

    def test_r7_an_interface_checker_is_held_to_the_same_rule(self):
        error, = self.errors(Quotes(cite(ON_X), contradicts=False))
        self.assertEqual(error["ref"], "a1")
        self.assertIn("no contradiction", error["error"])

    def test_r7_evidence_that_is_not_a_list_is_never_read_as_no_quotes(self):
        for name, evidence in {"object": cite(ON_X), "text": "câu", "number": 1}.items():
            bad = json.dumps({"contradicts": False, "evidence": evidence}, ensure_ascii=False)
            with self.subTest(name):
                self.blocked_model("not a list", bad, bad)  # asked once more; the second reply is no better

    def test_r7_an_interface_checker_with_evidence_that_is_not_a_list_blocks(self):
        class Bare(og.ContradictionChecker):
            def check(self, claim_text, transcript_text, entry):
                return {"contradicts": False, "evidence": cite(ON_X) if entry["id"] == "a1" else [], "scope": "whole-transcript",
                        "transcript_sha256": sha(transcript_text)}
        error, = self.errors(Bare())
        self.assertEqual(error["ref"], "a1")
        self.assertIn("not a list", error["error"])

    def test_r7_a_yes_answer_with_an_empty_evidence_list_still_blocks(self):
        self.blocked_model("without verbatim transcript evidence", said(contradicts=True))


class Reply(Case):
    """R9: text after the JSON object makes the reply malformed."""

    def test_r9_a_correction_after_the_object_is_malformed_and_cannot_be_compared(self):
        lost = "does not repeat every contradiction"
        first = said(cite(ON_X, SPELLING, True))
        for name, text in {"plain words": "\nCorrection: the quote above does not contradict the claim.",
                           "a second object": f"\n{said(no(ON_X), contradicts=False)}", "a dot": ".",
                           "a fence and words": "\n```\nThat was wrong."}.items():
            with self.subTest(name):
                self.blocked_model(lost, first + text, said(no(ON_X), contradicts=False))
                self.blocked_model(lost, first + text, said(cite(ON_X)))  # even when the second reply repeats it

    def test_r9_the_answer_of_dismissed_quotes_only_is_malformed_too_when_text_follows(self):
        self.blocked_model("does not repeat every contradiction", said(no(ON_X), contradicts=False) + " Xong.",
                           said(no(ON_X), contradicts=False))

    def test_r9_a_closing_code_fence_is_not_text(self):
        for name, wrap in {"json fence": "```json\n{}\n```", "plain fence": "```\n{}\n```", "words before": "Kết quả:\n{}",
                           "fence and a space": "```json\n{}\n``` \n", "no fence": "{}\n"}.items():
            with self.subTest(name):
                gate, prompts = self.run_model(wrap.replace("{}", said(no(ON_X), contradicts=False)))
                self.assertEqual((len(prompts), len(gate["dismissed_quotes"])), (1, 1))

    def test_r9_text_after_the_fence_is_text(self):
        self.blocked_model("does not repeat every contradiction",
                           "```json\n" + said(no(ON_X), contradicts=False) + "\n```\nxong", said(no(ON_X), contradicts=False))


class CutReply(Case):
    """R8: a truncated first reply is asked again once, the replies are never merged, and the second loses nothing."""

    LOST = "does not repeat every contradiction"

    def test_r8_a_cut_reply_gets_one_more_question_and_the_second_is_used_alone(self):
        whole = said(no(OTHER, ANOTHER_WHY_NOT), cite(ON_X))
        for name, cut in {"in the verdict": whole[:whole.rindex(', "contradicts_claim"')],
                          "after the first quote": whole[:whole.index(', {"quote"')],
                          "in the second reason": whole[:whole.index(SPELLING) + 5]}.items():
            with self.subTest(name):
                second = said(no(OTHER, WHY_NOT), cite(ON_X, NEW))
                gate, prompts = self.run_model(cut, second)
                self.assertEqual(len(prompts), 2)
                self.assert_reviewed(gate, CAP_X)
                self.assertEqual([r["reason"] for r in gate["dismissed_quotes"]], [WHY_NOT])
                self.assertNotIn(SPELLING, json.dumps(gate["record"], ensure_ascii=False))  # nothing of the first

    def test_r8_a_second_reply_that_loses_a_quote_blocks(self):
        whole = said(cite(ON_X), no(OTHER, ANOTHER_WHY_NOT))
        cut = whole[:whole.rindex("}")]  # the second quote is whole, with its verdict, and the list is not closed
        for name, second in {"the yes quote lost": said(no(OTHER)), "the no quote lost": said(cite(ON_X)),
                             "nothing left": NOTHING}.items():
            with self.subTest(name):
                self.blocked_model(self.LOST, cut, second)

    def test_r8_a_second_reply_may_repeat_a_no_quote_with_either_verdict(self):
        cut = said(no(ON_X), contradicts=False)[:-2]
        for name, second in {"no": said(no(ON_X, NEW), contradicts=False), "yes": said(cite(ON_X, NEW))}.items():
            with self.subTest(name):
                gate, prompts = self.run_model(cut, second)
                self.assertEqual(len(prompts), 2)
                self.assertEqual(len(gate["dismissed_quotes"]) + len(gate["overrides"]), 1)

    def test_r8_a_cut_reply_without_a_yes_quote_leaves_the_second_reply_free(self):
        for cut in (NOTHING[:-1], '{"contradicts": false, "evidence": [{"quote": "men kh'):
            with self.subTest(cut):
                gate, _ = self.run_model(cut, said(no(ON_X), contradicts=False))
                self.assertEqual(len(gate["dismissed_quotes"]), 1)

    def test_r8_a_cut_reply_is_never_merged_with_its_second_reply(self):
        whole = said(no(OTHER, ANOTHER_WHY_NOT), cite(ON_X, SPELLING))
        checker, _ = self.model(whole[:-5], said(no(OTHER, WHY_NOT), cite(ON_X, NEW)))
        gate = self.run_gate(checker=checker)
        self.assertEqual([r["reason"] for r in gate["dismissed_quotes"]], [WHY_NOT])
        self.assertNotIn(ANOTHER_WHY_NOT, json.dumps(gate, ensure_ascii=False))  # nothing of the first reply is kept

    def test_r8_a_second_reply_that_still_lacks_a_reason_blocks_after_two_questions(self):
        checker, prompts = self.model(said(cite(ON_X))[:-5], said(cite(ON_X, ABSENT)))
        error, = self.errors(checker)
        self.assertEqual((error["ref"], len(prompts)), ("a1", 2))
        self.assertIn("lack a usable reason", error["error"])


class NotTurnedIntoADismissal(Case):
    """Design notes: a re-ask must not turn a finding into a dismissal."""

    LOST = "does not repeat every contradiction"

    def test_a_cut_quote_that_says_yes_must_come_back_with_yes(self):
        whole = said(cite(ON_X))
        for name, cut in {"verdict cut": whole[:whole.rindex("contradicts_claim") + 8],
                          "verdict whole": whole[:whole.rindex("}")],
                          "before the verdict": whole[:whole.rindex(', "contradicts_claim"')],
                          "in the reason": whole[:whole.index(SPELLING) + 5]}.items():
            with self.subTest(name):
                self.blocked_model(self.LOST, cut, said(no(ON_X), contradicts=False))
                self.blocked_model(self.LOST, cut, said(no(ON_X)))  # the answer yes does not save it
                gate, prompts = self.run_model(cut, said(cite(ON_X, NEW)))
                self.assertEqual((len(prompts), len(gate["overrides"])), (2, 1))

    def test_a_quote_that_shows_no_verdict_under_an_answer_of_yes_must_come_back_with_yes(self):
        item = {k: v for k, v in cite(ON_X).items() if k != "contradicts_claim"}
        cut = json.dumps({"contradicts": True, "evidence": [item]}, ensure_ascii=False)[:-2]
        self.blocked_model(self.LOST, cut, said(no(ON_X), contradicts=False))
        self.assertEqual(len(self.run_model(cut, said(cite(ON_X)))[0]["overrides"]), 1)

    def test_a_yes_quote_counts_also_when_the_cut_reply_answered_no(self):
        whole = said(cite(ON_X), contradicts=False)
        cut = whole[:whole.rindex("}")]
        self.blocked_model(self.LOST, cut, NOTHING)
        self.blocked_model(self.LOST, cut, said(no(ON_X), contradicts=False))
        self.assertEqual(len(self.run_model(cut, said(cite(ON_X, NEW)))[0]["overrides"]), 1)

    def test_a_quote_with_no_verdict_under_an_answer_of_no_asks_nothing_of_the_second_reply(self):
        item = {k: v for k, v in cite(ON_X).items() if k != "contradicts_claim"}
        cut = json.dumps({"contradicts": False, "evidence": [item]}, ensure_ascii=False)[:-2]
        gate, prompts = self.run_model(cut, NOTHING)
        self.assertEqual((len(prompts), gate["dismissed_quotes"]), (2, []))

    def test_a_no_quote_must_stay_listed(self):
        cut = said(no(ON_X, ABSENT), contradicts=False)  # no reason: asked again, and must be repeated
        self.blocked_model(self.LOST, cut, NOTHING)
        self.blocked_model(self.LOST, cut, said(no(OTHER), contradicts=False))
        gate, _ = self.run_model(cut, said(no(ON_X, NEW), contradicts=False))
        self.assertEqual([r["reason"] for r in gate["dismissed_quotes"]], [NEW])

    def test_the_same_words_elsewhere_do_not_stand_for_a_dismissed_quote(self):
        cut = said(no(ON_X, ABSENT), contradicts=False)
        self.blocked_model(self.LOST, cut, said(no(LATE), contradicts=False))

    def test_two_quotes_of_one_place_need_two_in_the_second_reply(self):
        first = said(cite(ON_X, ABSENT), no(ON_X, NEW))
        self.blocked_model(self.LOST, first, said(cite(ON_X)))
        self.blocked_model(self.LOST, first, said(no(ON_X, NEW)))
        gate, _ = self.run_model(first, said(cite(ON_X), no(ON_X, NEW)))
        self.assertEqual((len(gate["overrides"][0]["evidence"]), len(gate["dismissed_quotes"])), (1, 1))


class DismissedQuoteIsChecked(Case):
    """The owner decision of 2027-01-01: a dismissed quote that is not verbatim, or lacks a usable reason, blocks."""

    def test_a_dismissed_quote_that_is_not_verbatim_blocks_and_is_not_asked_again(self):
        invented = no(("câu bịa", "00:01:20"))
        self.blocked_model("not verbatim transcript text", said(invented, contradicts=False))
        self.blocked_model("without verbatim transcript evidence", said(invented, contradicts=True))
        for top in (True, False):
            with self.subTest(top=top):
                self.blocked_model("not verbatim transcript text", said(no(ON_X), invented, contradicts=top))
        self.blocked_model("not verbatim transcript text", said(no(ON_X), no((ON_X[0], "00:05:30")), contradicts=False))

    def test_an_interface_checker_cannot_slip_an_unverified_dismissed_quote_through(self):
        error, = self.errors(Quotes(no(("câu bịa", "00:01:20")), contradicts=False))
        self.assertEqual(error["ref"], "a1")
        self.assertIn("1 of 1 cited items are not verbatim", error["error"])

    def test_a_dismissed_quote_without_a_usable_reason_is_asked_about_once_more(self):
        for name, reason in UNUSABLE.items():
            for top in (True, False):
                with self.subTest(name, top=top):
                    first = said(no(ON_X, reason), contradicts=top)
                    second = said(no(ON_X, NEW), contradicts=top)
                    if name in ("list", "object"):  # it could hold another contradiction
                        self.blocked_model("does not repeat every contradiction", first, second)
                        continue
                    gate, prompts = self.run_model(first, second)
                    self.assertEqual(len(prompts), 2)
                    self.assertEqual([r["reason"] for r in gate["dismissed_quotes"]], [NEW])

    def test_a_dismissed_quote_still_without_a_reason_after_the_second_question_blocks(self):
        bad = said(no(ON_X, ABSENT), contradicts=False)
        self.blocked_model("1 of 1 cited items lack a usable reason", bad, bad)
        self.blocked_model("1 of 1 cited items lack a usable reason", said(no(ON_X), contradicts=False)[:-5], bad)

    def test_one_dismissed_quote_without_a_reason_blocks_the_whole_entry(self):
        for final in (False, True):
            error, = self.errors(Quotes(cite(ON_X), no(OTHER, ABSENT)), final=final)
            self.assertEqual(error["ref"], "a1")
            self.assertIn("1 of 2 cited items lack a usable reason", error["error"])

    def test_the_reason_of_a_dismissed_quote_is_kept_exactly(self):
        for reason in (SPELLING, f"  {WHY_NOT}\t ", "sai", "5", '>> **"GSGS"** \\n {x}'):
            with self.subTest(reason):
                gate = self.run_gate(checker=Quotes(no(ON_X, reason), contradicts=False))
                self.assertEqual([r["reason"] for r in gate["dismissed_quotes"]], [reason])


class Pair(Case):
    """R3 and R4: the confirmation and the release record."""

    def setUp(self):
        super().setUp()
        self.a, self.b = no(ON_X, WHY_NOT), no(OTHER, ANOTHER_WHY_NOT)

    def confirmed(self, first, second):
        provisional, final = self.pair_with(Quotes(*first, contradicts=False), Quotes(*second, contradicts=False))
        self.assert_confirmed(final)
        return provisional, final

    def test_r3_the_confirmation_lists_the_quotes_of_both_runs_with_the_runs_that_reported_them(self):
        _, final = self.confirmed([self.a, self.b], [self.a, no(ON_Y, NEW)])
        rows = final["confirmation"]["dismissed_quotes"]
        self.assertEqual([(r["quote"], r["reason"], r["reported_in"]) for r in rows],
                         [(ON_X[0], WHY_NOT, ["provisional", "final"]), (OTHER[0], ANOTHER_WHY_NOT, ["provisional"]),
                          (ON_Y[0], NEW, ["final"])])
        self.assertEqual({k for r in rows for k in r}, {*og.DISMISSED_KEYS, "reported_in"})

    def test_r3_a_quote_given_two_reasons_has_one_row_per_reason(self):
        _, final = self.confirmed([self.a], [no(ON_X, NEW)])
        self.assertEqual([r["reason"] for r in final["confirmation"]["dismissed_quotes"]], [WHY_NOT, NEW])

    def test_runs_that_dismiss_different_quotes_still_confirm_and_differ_in_nothing_listed(self):
        _, final = self.confirmed([self.a], [self.b])
        self.assertEqual(final["confirmation"]["informational_differences"], [])
        self.assertEqual(len(final["confirmation"]["dismissed_quotes"]), 2)

    def test_r4_the_release_record_must_list_every_dismissed_quote_as_stored(self):
        _, final = self.confirmed([self.a, self.b], [self.a, no(ON_Y, NEW)])
        rows = self.listed(final)
        self.assertEqual(len(rows), 3)
        self.assertTrue(self.release_with(final, rows))
        self.assertTrue(self.release_with(final, [{**r, "reported_in": ["final"]} for r in rows]))  # extra fields are not compared
        self.assertTrue(self.release_with(final, list(reversed(rows))))
        for n in range(len(rows)):
            with self.subTest(omitted=n):
                self.assertFalse(self.release_with(final, rows[:n] + rows[n + 1:]))
        for name, field, value in (("reason reworded", "reason", f"{WHY_NOT}."), ("reason dropped", "reason", None),
                                   ("quote reworded", "quote", f"{ON_X[0]} nữa"), ("time changed", "timestamp", "00:05:00"),
                                   ("another claim", "claim_id", "c001"), ("another entry", "ledger_ref", "a2"),
                                   ("a list as the reason", "reason", [WHY_NOT])):
            with self.subTest(name):
                self.assertFalse(self.release_with(final, [{**rows[0], field: value}, *rows[1:]]))
        self.assertFalse(self.release_with(final, rows + [rows[0]]))
        self.assertFalse(self.release_with(final, rows + [{**rows[0], "quote": "câu thêm"}]))
        without = {k: v for k, v in rows[0].items() if k != "reason"}
        self.assertFalse(self.release_with(final, [without, *rows[1:]]))

    def test_r4_the_key_may_be_absent_only_when_nothing_was_dismissed(self):
        _, final = self.confirmed([self.a], [self.a])
        self.assertFalse(self.release(final, dismissed_quotes="ABSENT"))
        self.assertFalse(self.release_with(final, []))
        _, none = self.pair_with(Quotes(cite(ON_X), contradicts=True), Quotes(cite(ON_X), contradicts=True))
        self.assert_confirmed(none)
        self.assertEqual(none["confirmation"]["dismissed_quotes"], [])
        self.assertTrue(self.release(none, dismissed_quotes="ABSENT"))
        self.assertTrue(self.release_with(none, []))
        self.assertFalse(self.release_with(none, [{"claim_id": "c002", "ledger_ref": "a1", "quote": ON_X[0],
                                                   "timestamp": ON_X[1], "reason": WHY_NOT}]))

    def test_r4_a_list_the_stored_confirmation_lacks_or_shortens_does_not_publish(self):
        _, final = self.confirmed([self.a, self.b], [self.a, self.b])
        rows = self.listed(final)
        self.assertTrue(self.release_with(final, rows))
        for name, tamper in {"no list": lambda c: c.pop("dismissed_quotes"), "not a list": lambda c: c.update(dismissed_quotes={}),
                             "one quote missing": lambda c: c["dismissed_quotes"].pop(),
                             "one quote reworded": lambda c: c["dismissed_quotes"][0].update(reason="khác")}.items():
            with self.subTest(name):
                gate = json.loads(json.dumps(final))
                tamper(gate["confirmation"])
                self.store(gate)
                self.assertFalse(self.release_with(gate, rows))
                self.assertFalse(self.release_with(gate, [r for r in rows[:1]]))
        self.store(final)

    def test_r4_the_result_itself_must_not_carry_a_quote_the_stored_list_lacks(self):
        _, final = self.confirmed([self.a, self.b], [self.a, self.b])
        gate = json.loads(json.dumps(final))
        gate["dismissed_quotes"].append({**gate["dismissed_quotes"][0], "quote": "câu thêm"})
        self.store(gate)
        self.assertFalse(self.release_with(gate, self.rows(final)))
        gate = json.loads(json.dumps(final))
        gate["caveats"].append({"kind": "dismissed-quote", **gate["dismissed_quotes"][0], "reason": "khác"})
        self.store(gate)
        self.assertFalse(self.release_with(gate, self.rows(final)))

    def test_r4_the_overridden_finding_list_is_still_needed_beside_the_dismissed_one(self):
        _, final = self.pair_with(Quotes(cite(ON_X), self.b), Quotes(cite(ON_X), self.b))
        self.assert_confirmed(final)
        rows = self.listed(final)
        self.assertTrue(self.release_with(final, rows))
        self.assertFalse(self.release(final, findings=[], dismissed_quotes=rows))


class OldData(Case):
    """R10 and R11: what was stored without verdicts, or under an older rules version, is not trusted."""

    def first(self):
        return self.run_gate(checker=Quotes(cite(ON_X), no(OTHER)))

    def assert_not_reused(self, tamper):
        old = json.loads(json.dumps(self.first()))
        tamper(self.cached_outcome(old))
        checker = Quotes(cite(ON_X, NEW), no(OTHER, WHY_NOT))
        gate = self.run_gate(checker=checker, previous=old)
        self.assertEqual(checker.calls, ["a1"])
        self.assertEqual(gate["delta"]["contradiction_checks"], {"checked": ["a1"], "reused": ["a2"], "invalidated": ["a1"]})
        self.assertIn({"kind": "cached-outcome-rejected", "ledger_refs": ["a1"]}, gate["caveats"])
        self.assertEqual([e["reason"] for e in gate["overrides"][0]["evidence"]], [NEW])

    def test_r10_a_cached_outcome_without_verdicts_is_not_reused(self):
        self.assert_not_reused(lambda o: [e.pop("contradicts_claim") for e in o["evidence"]])

    def test_r10_a_cached_outcome_with_one_verdict_missing_or_not_boolean_is_not_reused(self):
        for value in (ABSENT, None, "true", 1):
            with self.subTest(value):
                self.assert_not_reused(lambda o: o["evidence"][1].pop("contradicts_claim") if value is ABSENT
                                       else o["evidence"][1].update(contradicts_claim=value))

    def test_r10_a_cached_answer_that_disagrees_with_its_verdicts_is_not_reused(self):
        self.assert_not_reused(lambda o: o.update(contradicts=False))
        old = self.run_gate(checker=Quotes(no(ON_X), no(OTHER), contradicts=True))
        old = json.loads(json.dumps(old))
        self.cached_outcome(old)["contradicts"] = True
        checker = Quotes(no(ON_X), no(OTHER))
        self.run_gate(checker=checker, previous=old)
        self.assertEqual(checker.calls, ["a1"])

    def test_r10_a_cached_outcome_with_verdicts_is_reused_with_its_dismissed_quotes(self):
        first = self.first()
        checker = Quotes()
        gate = self.run_gate(checker=checker, previous=json.loads(json.dumps(first)))
        self.assertEqual((checker.calls, self.rows(gate)), ([], self.rows(first)))
        self.assert_reviewed(gate, CAP_X)

    def test_r11_a_result_stored_under_owner_gate_9_is_not_current_not_reused_and_not_released(self):
        current = lambda: og.current_review(self.dir, "rules-1", Quotes(), final=True)  # noqa: E731
        with mock.patch.object(og, "RULES_VERSION", "owner-gate-9"):
            _, old = self.pair_with(Quotes(no(ON_X), contradicts=False), Quotes(no(ON_X), contradicts=False))
            self.assertIsNotNone(current())
            self.assertTrue(self.release_with(old, self.rows(old)))  # everything else about it is in order
        self.assertEqual(old["rules_version"], "owner-gate-9")
        self.assertIsNone(current())
        self.assertFalse(queue_state.publishable(self.dir))
        checker = Quotes(no(ON_X), contradicts=False)
        again = self.run_gate(checker=checker, previous=old)
        self.assertEqual((again["rules_version"], again["delta"]["reuse_blocked"]), ("owner-gate-10", "review rules changed"))
        self.assertEqual(checker.calls, ["a1", "a2"])

    def test_r11_the_rules_version_is_owner_gate_10(self):
        self.assertEqual(og.RULES_VERSION, "owner-gate-10")


if __name__ == "__main__":
    unittest.main()
