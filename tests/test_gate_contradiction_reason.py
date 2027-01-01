"""Story 3.19: a finding of the whole-transcript contradiction check carries the model's stated reason. Synthetic text only,
no model calls: runs go through og.evaluate / og.finalize with stubbed or canned replies, and every release through
queue_state.release_publishable. The stored pair of story 3.17 is covered in test_gate_decide_pair.py."""
import copy
import itertools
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
import test_gate_contradiction_review as tcr  # noqa: E402
from test_gate_contradiction_review import (CAP_X, ON_BOTH, ON_X, ON_Y, OTHER, QUALIFIED, T, WIDE_X, X, Y, released,  # noqa: E402
                                            review, spoken)
from test_owner_gate import NFD, sha  # noqa: E402

SPELLING = "phụ đề ghi GSGS, không phải GSSG"  # the objection the owner reviewed
NEW = "người nói phủ nhận vai trò của men khử"  # another objection, quoted around the same caption
ABSENT = object()
# Every kind of line break str.splitlines knows, each also at the end of the text.
BREAKS = ("\n", "\r", "\r\n", "\v", "\f", "\x1c", "\x1d", "\x1e", "\x85", "\u2028", "\u2029")
UNUSABLE = {"missing": ABSENT, "null": None, "empty": "", "blank": " \t ", "wordless": " ?! — … ", "number": 5,
            "true": True, "list": [SPELLING], "object": {"text": SPELLING},
            **{f"break {b!r} inside": f"một{b}hai" for b in BREAKS}, **{f"break {b!r} at the end": f"một{b}" for b in BREAKS},
            "break at the start": f"\n{SPELLING}"}


def cite(found, reason=SPELLING, contradicts_claim=True):
    """One evidence item of the contradiction check, as the model states it."""
    item = {"quote": found[0], "timestamp": found[1], "reason": reason, "contradicts_claim": contradicts_claim}
    return {k: v for k, v in item.items() if v is not ABSENT}


class Replies(og.ContradictionChecker):
    """Answers entry a1 with the given evidence items, and every other entry with no contradiction."""

    def __init__(self, *items, contradicts=True):
        self.items, self.contradicts, self.calls = items, contradicts, []

    def check(self, claim_text, transcript_text, entry):
        self.calls.append(entry["id"])
        mine = entry["id"] == "a1" and self.items
        return {"contradicts": bool(mine) and self.contradicts, "evidence": copy.deepcopy(list(self.items)) if mine else [],
                "scope": "whole-transcript", "transcript_sha256": sha(transcript_text)}


class Case(tcr.Case):
    def setUp(self):
        super().setUp()
        self.setup_video(review())

    def run_items(self, *items, **kw):
        return self.run_gate(checker=Replies(*items), **kw)

    def pair_items(self, first, second, second_ordinary=None):
        """A provisional and a final run whose contradiction checks give these evidence items; stored like a real one."""
        provisional = self.run_items(*first)
        final = self.run_items(*second, final=True, previous=provisional, ordinary=second_ordinary)
        self.store(final)
        return provisional, final

    def errors(self, checker, **kw):
        with self.assertRaises(og.OwnerGateError) as ctx:
            self.run_gate(checker=checker, **kw)
        return ctx.exception.errors

    def assert_confirmed(self, final):
        self.assertTrue(final["confirmation"]["confirmed"], final["confirmation"])
        self.assertEqual((final["confirmation"]["unresolved"], final["verdict"]), ([], QUALIFIED))


class Asked(Case):
    """R1: the prompt."""

    def model(self, reply):
        prompts = []
        return og.ModelContradictionChecker(lambda p: prompts.append(p) or json.dumps(reply), 100_000, "m"), prompts

    def test_r1_the_prompt_asks_for_a_one_line_reason_with_each_piece_of_evidence(self):
        checker, prompts = self.model({"contradicts": False, "evidence": []})
        for claim in ("GSSG do chủ sở hữu duyệt.", "Câu khác."):
            checker.check(claim, T, {"id": "a1"})
        for prompt in prompts:
            asked = prompt.split(T)[1]  # after the transcript, so the words cannot come from it
            shape = asked[asked.index('{"contradicts"'):].replace("bool", "true")
            item, = json.loads(shape)["evidence"]
            self.assertEqual(set(item), {"quote", "timestamp", "reason", "contradicts_claim"})
            for words in ("every evidence item", "one line", "what in the quote contradicts the claim"):
                self.assertIn(words, asked)
        self.assertEqual(len(prompts), 2)

    def test_r2_r3_a_model_reply_goes_through_the_same_rules(self):
        checker, _ = self.model({"contradicts": True, "evidence": [cite(ON_X)]})
        self.assertEqual(self.run_gate(checker=checker)["overrides"][0]["evidence"][0]["reason"], SPELLING)
        checker, _ = self.model({"contradicts": True, "evidence": [cite(ON_X, ABSENT)]})
        self.assertIn("reason", self.errors(checker)[0]["error"])


class Kept(Case):
    """R2 and R4: the finding and the report."""

    def test_r2_the_finding_holds_the_exact_string_the_model_gave(self):
        for name, reason in {"plain": SPELLING, "outer spaces": f"  {SPELLING}\t ", "NFD": NFD(SPELLING), "one word": "sai",
                             "a number as text": "5", "markup": '>> **"GSGS"** \\n {x}'}.items():
            with self.subTest(name):
                gate = self.run_items(cite(ON_X, reason))
                self.assertEqual(gate["overrides"][0]["evidence"], [
                    {"source": "contradiction-check", "quote": ON_X[0], "timestamp": ON_X[1], "reason": reason,
                     "named_captions": [CAP_X]}])
                self.assertEqual(json.loads(json.dumps(gate))["overrides"][0]["evidence"][0]["reason"], reason)

    def test_r4_a_reviewed_finding_shows_its_reason_everywhere_it_is_reported(self):
        gate = self.run_items(cite(ON_X))
        self.assert_reviewed(gate, CAP_X)
        places = {
            "overrides": gate["overrides"][0]["evidence"],
            "owner_asserted": next(r for r in gate["owner_asserted"] if r["claim_id"] == "c002")["overridden_contradictions"],
            "claim": next(c for c in gate["claims"] if c["id"] == "c002")["overridden_contradictions"],
            "caveat": next(c for c in gate["caveats"] if c["kind"] == "overridden-contradiction")["evidence"]}
        for name, evidence in places.items():
            with self.subTest(name):
                self.assertEqual([(e["quote"], e["timestamp"], e["reason"]) for e in evidence], [(*ON_X, SPELLING)])

    def test_r4_an_unreviewed_finding_shows_its_reason_in_the_report_and_the_claims_issues(self):
        gate = self.run_items(cite(OTHER, NEW))
        self.assert_unreviewed(gate, "does not hold a caption")
        issues = next(c for c in gate["claims"] if c["id"] == "c002")["issues"]
        for name, item in (("contradictions", gate["contradictions"][0]["evidence"][0]), ("issues", issues[0])):
            with self.subTest(name):
                self.assertEqual((item["quote"], item["timestamp"], item["reason"]), (*OTHER, NEW))

    def test_the_owner_decision_list_gives_the_objection_of_either_source(self):
        raw = spoken(*OTHER)
        for name, gate, expected in (("contradiction check", self.run_items(cite(OTHER, NEW)), NEW),
                                     ("ordinary review", self.run_gate(ordinary={"c002": [raw]}), raw["finding"])):
            with self.subTest(name):
                needed, = gate["owner_decisions_needed"]
                self.assertEqual((needed["claim_id"], needed["findings"][0]), ("c002", expected))

    def test_an_ordinary_finding_is_never_given_or_asked_for_a_reason(self):
        raw = {**spoken(*ON_X), "reason": "không ai hỏi"}
        item, = self.run_gate(ordinary={"c002": [raw]})["overrides"][0]["evidence"]
        self.assertEqual((item["finding"], "reason" in item), (raw["finding"], False))


class NoReason(Case):
    """R3: a contradiction without a usable reason blocks its entry."""

    def test_r3_a_reason_that_is_not_one_line_of_text_blocks_and_names_the_entry(self):
        for name, reason in UNUSABLE.items():
            with self.subTest(name):
                error, = self.errors(Replies(cite(ON_X, reason)))
                self.assertEqual(error["ref"], "a1")
                self.assertIn("1 of 1 cited items lack a usable reason", error["error"])

    def test_r3_one_item_without_a_reason_blocks_the_whole_entry(self):
        good, bad = cite(ON_X), cite(OTHER, ABSENT)
        for items in ([good, bad], [bad, good]):
            for final in (False, True):
                error, = self.errors(Replies(*items), final=final)
                self.assertEqual(error["ref"], "a1")
                self.assertIn("1 of 2 cited items lack a usable reason", error["error"])
                self.assertIn("not narrowed", error["error"])

    def test_an_unverifiable_quote_is_still_reported_as_that(self):
        invented = ("câu bịa", "00:01:20")
        error, = self.errors(Replies(cite(invented, ABSENT)))
        self.assertIn("without verbatim transcript evidence", error["error"])
        error, = self.errors(Replies(cite(ON_X, ABSENT), cite(invented)))
        self.assertIn("1 of 2 cited items are not verbatim", error["error"])

    def test_r3_without_a_contradiction_nothing_blocks_and_the_dismissed_quotes_are_stored(self):
        dismissed = [cite(ON_X, SPELLING, False), cite(OTHER, "một hai", False), cite(WIDE_X, NEW, False)]
        checker = Replies(*dismissed, contradicts=False)
        gate = self.run_gate(checker=checker)
        self.assertEqual(gate["verdict"], f"provisional {QUALIFIED}")
        self.assertEqual((gate["overrides"], gate["contradictions"]), ([], []))
        stored = [e for outcome in gate["record"]["contradiction"].values() for e in outcome["evidence"]]
        self.assertEqual(stored, dismissed)
        again = Replies()  # so the stored outcome can always be reused
        self.run_gate(checker=again, previous=gate)
        self.assertEqual(again.calls, [])


def said(*items, contradicts=True):
    return json.dumps({"contradicts": contradicts, "evidence": list(items)}, ensure_ascii=False)


NOTHING = said(contradicts=False)
LATE = (X, "00:05:00")  # the words of the reviewed caption, at a place the owner did not review


class AskedAgain(Case):
    """R12 and R13 (D-358): an unusable reply is asked for once more, and the second reply never loses a contradiction."""

    def ask(self, *replies, limit=100_000):
        """A model checker that answers entry a1 with `replies` in turn, and entry a2 with no contradiction. A question
        too many fails the test. Returns the checker and the prompts sent for a1."""
        prompts, left = [], list(replies)

        def ask(prompt):
            if "Claim: Câu khác" in prompt:
                return NOTHING
            prompts.append(prompt)
            self.assertTrue(left, "the model was asked more often than the test allows")
            return left.pop(0)
        return og.ModelContradictionChecker(ask, limit, "m"), prompts

    def assert_blocked(self, text, *replies):
        """The run stops on entry a1 after exactly as many questions as there are replies."""
        checker, prompts = self.ask(*replies)
        error, = self.errors(checker)
        self.assertEqual((error["ref"], len(prompts)), ("a1", len(replies)))
        self.assertIn(text, error["error"])

    def assert_evidence(self, expected, *replies):
        """The run evaluates, and the findings are exactly `expected`, from the last reply."""
        checker, prompts = self.ask(*replies)
        gate = self.run_gate(checker=checker)
        self.assertEqual(len(prompts), len(replies))
        rows = [e for r in gate["overrides"] + gate["contradictions"] for e in r["evidence"]]
        self.assertEqual([(e["quote"], e["timestamp"], e["reason"]) for e in rows], expected)
        return gate

    def test_r12_a_usable_reply_is_never_asked_for_again(self):
        self.assert_evidence([(*ON_X, SPELLING)], said(cite(ON_X)))
        self.assert_evidence([], NOTHING)
        self.assert_evidence([], said(cite(ON_X, contradicts_claim=False), contradicts=False))  # a dismissed quote is no finding

    def test_r12_the_second_reply_is_used_when_the_first_lacks_a_reason(self):
        for name, reason in UNUSABLE.items():
            with self.subTest(name):
                replies = said(cite(ON_X, reason)), said(cite(ON_X, NEW))
                if name in ("list", "object"):  # it could hold another contradiction
                    self.assert_blocked("does not repeat every contradiction", *replies)
                else:
                    self.assert_reviewed(self.assert_evidence([(*ON_X, NEW)], *replies), CAP_X)

    def test_r12_the_second_reply_is_used_when_the_first_is_truncated_or_malformed(self):
        whole = said(cite(ON_X))
        for name, first in {
                "empty": "", "blank": " \n", "cut in the reason": whole[:-20], "cut before the quote": whole[:whole.index(' "men')],
                "cut after the answer": '{"contradicts": true, "evid', "no JSON": "Không thể kết luận.",
                "a raw line break": whole.replace(SPELLING, "một\nhai"), "answer as text": whole.replace("true", '"true"'),
                "no answer": whole.replace('"contradicts": true, ', ""), "no evidence list": '{"contradicts": true}',
                "evidence is one object": json.dumps({"contradicts": True, "evidence": cite(ON_X)}),
                "one brace too many": whole + "}", "in a code fence": f"```json\n{whole[:-1]}\n```",
                "in a cut code fence": f"```JSON\n{whole[:-20]}", "cut after the reason": whole[:-3]}.items():
            with self.subTest(name):
                self.assert_evidence([(*ON_X, NEW)], first, said(cite(ON_X, NEW)))
        whole = said(cite(ON_Y))  # words that occur once, so they are known without their time
        for name, cut in (("after the quote", ', "time'), ("in the quote", "tái tạo")):
            with self.subTest(name):
                self.assert_evidence([(*ON_Y, NEW)], whole[:whole.index(cut)], said(cite(ON_Y, NEW)))

    def test_r12_the_second_reply_may_find_nothing_only_when_the_first_clearly_found_nothing(self):
        for first in ("", " \n", NOTHING[:-1], '{"contradicts": false, "evidence": [{"quote": "men kh'):
            with self.subTest(first):
                self.assert_evidence([], first, NOTHING)

    def test_r12_the_replies_are_never_merged(self):
        gate = self.assert_evidence([(*ON_X, NEW), (*OTHER, NEW)], said(cite(ON_X), cite(OTHER, ABSENT)),
                                    said(cite(ON_X, NEW), cite(OTHER, NEW)))
        self.assertNotIn(SPELLING, json.dumps([gate["contradictions"], gate["record"]], ensure_ascii=False))
        # Each reply has the reason the other lacks.
        self.assert_blocked("1 of 2 cited items lack a usable reason", said(cite(ON_X), cite(OTHER, ABSENT)),
                            said(cite(ON_X, ABSENT), cite(OTHER)))

    def test_r12_a_contradiction_only_the_second_reply_reports_is_kept(self):
        gate = self.assert_evidence([(*ON_X, SPELLING), (*OTHER, NEW)], said(cite(ON_X, ABSENT)),
                                    said(cite(ON_X), cite(OTHER, NEW)))
        self.assertEqual(self.status(gate), "fail")

    def test_r12_a_second_unusable_reply_blocks_with_the_error_of_a_first_one(self):
        bad, cut = said(cite(ON_X, ABSENT)), said(cite(ON_X))[:-5]
        self.assert_blocked("1 of 1 cited items lack a usable reason", bad, bad)
        self.assert_blocked("1 of 1 cited items lack a usable reason", cut, bad)
        self.assert_blocked("truncated or malformed reply", bad, cut)
        self.assert_blocked("truncated or malformed reply", cut, cut)
        self.assert_blocked("cannot qualify", bad, said(cite(ON_X)).replace("true", '"true"'))
        self.assert_blocked("without verbatim transcript evidence", bad, '{"contradicts": true}')
        self.assert_blocked("1 of 2 cited items are not verbatim", bad, said(cite(ON_X), cite(("câu bịa", "00:01:20"))))

    def test_r12_a_quote_that_is_not_verbatim_blocks_without_a_second_question(self):
        invented = cite(("câu bịa", "00:01:20"), ABSENT)
        self.assert_blocked("without verbatim transcript evidence", said(invented))
        self.assert_blocked("without verbatim transcript evidence", said())
        self.assert_blocked("1 of 2 cited items are not verbatim", said(cite(ON_X, ABSENT), invented))

    def test_r13_a_second_reply_that_loses_a_contradiction_blocks(self):
        lost = "does not repeat every contradiction"
        two = said(cite(ON_X), cite(OTHER, ABSENT))
        for name, second in {"none left": NOTHING, "one left": said(cite(ON_X)), "the other left": said(cite(OTHER)),
                             "one twice": said(cite(ON_X), cite(ON_X, NEW)), "one replaced": said(cite(ON_X), cite(ON_Y)),
                             "another range": said(cite(ON_X), cite(WIDE_X))}.items():
            with self.subTest(name):
                self.assert_blocked(lost, two, second)
        twice = said(cite(ON_X, ABSENT), cite(ON_X, NEW))  # two objections, one quote
        for second in (said(cite(ON_X)), said(cite(ON_X), cite(OTHER))):
            self.assert_blocked(lost, twice, second)
        self.assert_blocked(lost, said(cite(ON_X, ABSENT)), said(cite(LATE)))  # the same words elsewhere

    def test_r13_a_contradiction_readable_in_a_truncated_or_malformed_first_reply_is_not_lost(self):
        lost, one, two = "does not repeat every contradiction", said(cite(ON_X)), said(cite(ON_X), cite(OTHER))
        cut_quote = two[:two.index("dẫn sau")]
        for name, (first, second) in {
                "contradiction to none": (one[:-20], NOTHING), "only the answer": ('{"contradicts": true, "evid', NOTHING),
                "no JSON": ("Bản ghi nói ngược lại ở 00:01:20.", NOTHING), "answer as text": (one.replace("true", '"yes"'), NOTHING),
                "single quotation marks": ("{'contradicts': True, 'evidence': []}", NOTHING),
                "no and yes": (f"{NOTHING} {one}", NOTHING),
                "second item cut": (two[:-5], one), "second quote cut": (cut_quote, one),
                "second quote not begun": (two[:two.rindex(' "lời')], one),
                "second quote cut, another given": (cut_quote, said(cite(ON_X), cite(ON_Y))),
                "same words elsewhere": (one[:-5], said(cite((X, "00:05:00")))),
                "a quote that is not verbatim": (said(cite(("câu bịa", "00:01:20")))[:-5], one)}.items():
            with self.subTest(name):
                self.assert_blocked(lost, first, second)
        self.assert_evidence([(*ON_X, SPELLING), (*OTHER, SPELLING)], two[:-5], two)

    def test_r13_no_cut_hides_a_contradiction_that_was_begun(self):
        """Every cut, in every order of the fields: the claim must not pass on a reply that lost or moved a finding."""
        def cut(item, keys):
            return json.dumps({k: item[k] for k in keys}, ensure_ascii=False)
        for keys in itertools.permutations(("quote", "timestamp", "reason")):
            first, other, late = (cut(cite(found), keys) for found in (ON_X, OTHER, LATE))
            for before in ("", "Kết quả:\n", "```JSON\n", "\ufeff"):
                head = before + '{"contradicts": true, "evidence": ['
                for name, text, begun in (("lost", f"{head}{first}, {other}]}}", len(head + first) + 1),
                                          ("moved", f"{head}{late}]}}", len(head) + late.index(": ") + 4)):  # first letter
                    for end in range(begun, len(text)):
                        checker, _ = self.ask(text[:end], said(cite(ON_X)))
                        with self.subTest(name, keys=keys, text=text[:end]), self.assertRaises(og.OwnerGateError):
                            checker.check("GSSG", T, {"id": "a1"})

    def test_r12_a_cut_reply_is_completed_from_its_first_words_on(self):
        """Every cut of a reply in the requested form whose words occur once: the same finding is accepted again."""
        for text, second in ((said(cite(ON_X), cite(ON_Y)),) * 2, (said(cite(ON_Y)),) * 2):
            for end in range(len(text)):
                checker, prompts = self.ask(text[:end], second)
                with self.subTest(text=text[:end]):
                    whole_time = '"timestamp": "00:01:20"' in text[:end]
                    if text[:end].endswith(': "r') or "men" in text and end > text.index("men") and not whole_time:
                        continue  # one letter, or words that occur twice without their whole time
                    self.assertTrue(checker.check("GSSG", T, {"id": "a1"})["contradicts"])
                    self.assertEqual(len(prompts), 2)

    def test_r13_a_malformed_first_reply_hides_nothing(self):
        lost, second = "does not repeat every contradiction", said(cite(ON_X))
        late, both = said(cite(LATE)), said(cite(ON_X), cite(OTHER))
        wide = said(cite((X, "00:01:00-00:05:00"), ABSENT))  # two places, and the second reply names one
        for name, first in {
                "time not text": late.replace('"00:05:00"', "00:05:00"), "time in a list": late.replace('"00:05:00"', '["00:05:00"]')[:-1],
                "single quotation marks": both.replace('"', "'"), "bare field names": both.replace('"quote"', "quote"),
                "another case": both.replace('"quote"', '"Quote"')[:-1], "no quotation marks": both.replace('"', ""),
                "prose with a time": 'Có mâu thuẫn ở 00:02:00: "lời dẫn sau".', "prose with a quote": "Có mâu thuẫn: “lời dẫn sau”.",
                "two objects": f"{said(cite(ON_X))} {said(cite(OTHER))}", "evidence twice": said(cite(ON_X, ABSENT)).replace(
                    '"evidence"', f'"evidence": [{json.dumps(cite(OTHER))}], "evidence"'),
                "an ambiguous range": wide, "an ambiguous range, cut": wide[:-1],
                "single quotation marks, one item": second.replace('"', "'")}.items():
            with self.subTest(name):
                self.assert_blocked(lost, first, second)
        item = json.dumps(cite(OTHER), ensure_ascii=False)
        no_reason, cut = said(cite(ON_X, ABSENT)), said(cite(ON_X))[:-2]
        for name, first in {  # a second contradiction outside the evidence list, or written in another way
                "item after the object": f"{no_reason}, {item[:-1]}", "words after the object": f"{no_reason} Ở “lời dẫn sau” cũng vậy.",
                "words before the object": f"Ở 00:02:00 cũng vậy. {no_reason}", "another field": f'{no_reason[:-1]}, "more": [{item}]}}',
                "another field in the item": f'{no_reason[:-3]}, "more": "lời dẫn sau"}}]}}',
                "reason is a list with a time": said(cite(ON_X, ["ở 00:02:00 cũng vậy"])),
                "reason of two lines with a time": said(cite(ON_X, "sai\n00:02:00 cũng vậy")),
                "a field repeated in the item": said(cite(ON_X, ABSENT)).replace('{"quote"', f'{item[:-1]}, "quote"'),
                "item begun after plain words": f'Kết quả:\n{cut}, {{"', "item begun in a fence": f'```JSON\n{cut}, {{"',
                "evidence first": f'{{"evidence": [{json.dumps(cite(ON_X))}, {{"', "a marked time": "Mâu thuẫn ở 00:01:20 và câu “lời dẫn sau”.",
                "a time as 2m00s": "Mâu thuẫn ở 2m00s.", "other marks": "Mâu thuẫn: ‘lời dẫn sau’.",
                "unescaped marks, then an item": f'{cut[:-2]} "a" b"}}, {item}'}.items():
            with self.subTest(name):
                self.assert_blocked(lost, first, second)
        begun = cut[:cut.index(SPELLING)]  # up to the first letter of the reason
        for tail in ('ghi "GSGS", sai"}]} Câu “lời dẫn sau” cũng vậy.', 'ghi "GSGS", sai"}, "lời dẫn sau"]}',
                     'ghi "GSGS", sai"}], "more": ["lời dẫn sau"]}', 'sai", "text": "lời dẫn sau"', 'sai", "text": "lời dẫn sau',
                     "sai}, {'quote': 'lời dẫn sau', 'timestamp': '00:02:00'}]}", 'sai”}, {“quote”: “lời dẫn sau”}]}',
                     "sai}]} Ở 00:02:00 cũng vậy.", 'a" b" ở 00:02:00"}]}', 'sai”, “quote”: “lời dẫn sau',
                     'ghi "GSGS", sai"}]}', 'sai", "lời dẫn sau"}]}', 'sai", quote: "lời dẫn sau', 'sai", `quote`: `lời dẫn sau`',
                     'sai", "quote"： "lời dẫn sau', 'sai"\nlời dẫn sau cũng vậy', 'ghi "a" b", "quote" : "lời dẫn sau',
                     "sai', 'quote': 'lời dẫn sau", "sai’, ‘quote’ : ‘lời dẫn sau", "sai», «quote»: «lời dẫn sau"):
            with self.subTest(tail=tail):
                self.assert_blocked(lost, begun + tail, second)
                self.assert_blocked(lost, begun.replace("true", "false") + tail, NOTHING)
        for name, first in {
                "plain words after the object": f"{no_reason}\nCâu lời dẫn sau cũng vậy.", "plain words before it": f"Có hai mâu thuẫn:\n{no_reason}",
                "plain words with a caption": "Câu lời dẫn sau mâu thuẫn.", "rare marks": "Mâu thuẫn: 《lời dẫn》.",
                "field after a whole quote": f'{cut[:cut.index(", ")]}, "evidence": [{{"quote": "{Y}", "text": "lời',
                "text after the list": f'{cut[:-1]}}}] "lời dẫn sau"', "item is text": f'{cut}, "lời dẫn sau"',
                "fields of a listed item": f'{cut[:-1]}, "more": "lời dẫn sau"}}, {{"',
                "one object with another field": json.dumps({"contradicts": True, "evidence": {**cite(ON_X), "more": OTHER[0]}}),
                "reason is an object": said(cite(ON_X, {"quote": OTHER[0]}))}.items():
            with self.subTest(name):
                self.assert_blocked(lost, first, said(cite(ON_X), cite(ON_Y)))
        begun_quote = '{"contradicts": true, "evidence": [{"quote": "'
        for name, first, reply in (
                ("item begun after the object", f"{no_reason}]}}, {{", second), ("only a caption", "lời dẫn sau", second),
                ("no answer given", f'{{"contradicts": null, "evidence": [{item}]}}', NOTHING),
                ("a whole quote made wider", f'{begun_quote}rồi gsgs", "time', said(cite(ON_Y))),
                ("a quote without words", f'{begun_quote}?!", ', second)):
            with self.subTest(name):
                self.assert_blocked(lost, first, reply)
        # Words that occur once, whole or cut off, must be the words of an item, from its start.
        for name, text in (("whole quote", f'"{Y}", "time'), ("cut quote", '"gsgs được')):
            for other_item in (cite(ON_BOTH), cite(OTHER)):
                with self.subTest(name, other=other_item["quote"]):
                    self.assert_blocked(lost, f'{{"contradicts": true, "evidence": [{{"quote": {text}', said(other_item))
        wider = said(cite(ON_BOTH))  # a whole quote is not completed by a wider one
        for name, first in (("cut in the reason", cut[:-3]), ("cut in the range", cut[:cut.index('", "reason')] + "-")):
            with self.subTest(name):
                self.assert_blocked(lost, first, wider)
        self.assert_blocked(lost, cut[:cut.index('", "reason')] + "-", second)  # the range may hold the words twice
        self.assert_blocked(lost, no_reason, said(cite(ON_X, contradicts_claim=False), contradicts=False))
        other = f'"evidence": [{item}]}}'
        for name, first in {
                "a second answer": f'{NOTHING} {{"contradicts": "yes", {other}', "a second answer, cut": f'{NOTHING} {{"contradicts": tr',
                "answered twice": f'{{"contradicts": true, "contradicts": false, {other}',
                "a mixed answer": f'{{"contradicts": "false for the dose, true for the enzyme", {other}',
                "another field": f'{{"not_contradicts": false, {other}', "answer cut": '{"contradicts": fal',
                "another answer field": f'{NOTHING} {{"answer": "yes", {other}', "corrected in words, cut": f"Có mâu thuẫn. {NOTHING[:-1]}",
                "evidence twice": f'{{"contradicts": false, "evidence": [], {other}',
                "corrected in words": f"{NOTHING[:-2]}]}}, \"contradicts\": 1}} Có mâu thuẫn.", "evidence without an answer": f"{{{other[:-1]}}}}}",
                "a true answer in an item": f'{{"contradicts": false, "evidence": [{{"contradicts": true, {item[1:]}]}}',
                "a verdict as well":'{"contradicts": false, "verdict": "contradiction", "evid'}.items():
            with self.subTest(name):
                self.assert_blocked(lost, first, NOTHING)

    def test_r12_the_second_question_holds_the_first_and_the_rejected_reply_within_the_limit(self):
        bad = said(cite(ON_X, ABSENT))
        checker, prompts = self.ask(bad, said(cite(ON_X)))
        self.run_gate(checker=checker)
        self.assertTrue(prompts[1].startswith(prompts[0]))
        self.assertTrue(prompts[1].endswith(bad))
        self.assertIn("no usable reason", prompts[1][len(prompts[0]):])
        # Where only the first question fits, it is sent again unchanged: the transcript is never cut.
        for limit, same in ((len(prompts[1]), False), (len(prompts[1]) - 1, True)):
            checker, sent = self.ask(bad, said(cite(ON_X)), limit=limit)
            self.run_gate(checker=checker)
            self.assertEqual(sent, [prompts[0], prompts[0] if same else prompts[1]])


class Pair(Case):
    """R5 to R7, and the case D-343 describes."""

    def test_r5_the_release_record_must_hold_each_reason_as_stored(self):
        _, final = self.pair_items([cite(ON_X)], [cite(ON_X)], {"c002": [spoken(*ON_X)]})
        self.assert_confirmed(final)
        checked, ordinary = released(final)
        self.assertEqual((checked["reason"], "reason" in ordinary), (SPELLING, False))
        self.assertTrue(self.release(final, [checked, ordinary]))
        without = {k: v for k, v in checked.items() if k != "reason"}
        for name, bad in {"dropped": [without, ordinary], "null": [{**without, "reason": None}, ordinary],
                          "blank": [{**without, "reason": ""}, ordinary], "reworded": [{**without, "reason": NEW}, ordinary],
                          "one more space": [{**without, "reason": f"{SPELLING} "}, ordinary],
                          "other Unicode form": [{**without, "reason": NFD(SPELLING)}, ordinary],
                          "a list": [{**without, "reason": [SPELLING]}, ordinary],
                          "moved to finding": [{**without, "finding": SPELLING}, ordinary],
                          "added to an ordinary finding": [checked, {**ordinary, "reason": SPELLING}],
                          "blank on an ordinary finding": [checked, {**ordinary, "reason": ""}]}.items():
            with self.subTest(name):
                self.assertFalse(self.release(final, bad))

    def test_r5_a_reason_dropped_from_the_stored_list_does_not_publish(self):
        _, final = self.pair_items([cite(ON_X)], [cite(ON_X)])
        self.assertTrue(self.release(final))
        gate = json.loads(json.dumps(final))
        del gate["confirmation"]["overridden_findings"][0]["reason"]
        self.store(gate)
        self.assertFalse(self.release(gate, released(gate)))  # the result itself still carries the reason

    def test_r6_every_distinct_reason_is_listed_and_the_release_needs_each(self):
        for name, first, second, expected in (
                ("two runs", [cite(ON_X)], [cite(ON_X, NEW)], [(SPELLING, ["provisional"]), (NEW, ["final"])]),
                ("one run twice", [cite(ON_X), cite(ON_X, NEW)], [cite(ON_X)],
                 [(SPELLING, ["provisional", "final"]), (NEW, ["provisional"])]),
                ("the same reason", [cite(ON_X)], [cite(ON_X)], [(SPELLING, ["provisional", "final"])])):
            with self.subTest(name):
                _, final = self.pair_items(first, second)
                self.assert_confirmed(final)
                rows = final["confirmation"]["overridden_findings"]
                self.assertEqual([(r["reason"], r["reported_in"]) for r in rows], expected)
                self.assertEqual({(r["quote"], r["timestamp"]) for r in rows}, {ON_X})
                full = released(final)
                self.assertTrue(self.release(final, full))
                for n in range(len(full)):
                    self.assertFalse(self.release(final, full[:n] + full[n + 1:]))

    def test_r7_runs_that_differ_only_in_reason_wording_confirm_with_no_difference_listed(self):
        _, final = self.pair_items([cite(ON_X)], [cite(ON_X, NEW)])
        self.assert_confirmed(final)
        self.assertEqual(final["confirmation"]["informational_differences"], [])

    def test_r8_a_reason_copied_from_the_reviewed_finding_covers_nothing(self):
        items = [cite(ON_X), cite(OTHER, SPELLING)]
        gate = self.run_items(*items)
        self.assertEqual((self.status(gate), gate["overrides"]), ("fail", []))
        reviewed, copied = gate["contradictions"][0]["evidence"]
        self.assertEqual((reviewed["named_captions"], copied["reason"]), ([CAP_X], SPELLING))
        self.assertIn("does not hold a caption", copied["unreviewed"])
        self.assertNotIn("named_captions", copied)
        _, final = self.pair_items(items, items)
        self.assertFalse(final["confirmation"]["confirmed"])
        self.assertFalse(self.release(final))

    def test_d343_two_objections_around_one_caption_are_both_reviewed_and_told_apart(self):
        items = [cite(ON_X), cite(WIDE_X, NEW)]
        provisional, final = self.pair_items(items, items)
        for gate in (provisional, final):
            self.assertEqual(self.status(gate), "owner_asserted")
            self.assertEqual([(e["reason"], e["named_captions"]) for e in gate["overrides"][0]["evidence"]],
                             [(SPELLING, [CAP_X]), (NEW, [CAP_X])])
        self.assert_confirmed(final)
        self.assertEqual([r["reason"] for r in final["confirmation"]["overridden_findings"]], [SPELLING, NEW])
        self.assertTrue(self.release(final))


class Cached(Case):
    """R9 and R10."""

    def test_r9_a_cached_outcome_without_a_usable_reason_is_not_reused(self):
        first = self.run_items(cite(ON_X))
        for contradicts in (True, False):
            for name, reason in UNUSABLE.items():
                with self.subTest(name, contradicts=contradicts):
                    old = copy.deepcopy(first)
                    outcome = next(o for o in old["record"]["contradiction"].values() if o["contradicts"])
                    outcome.update(contradicts=contradicts, evidence=[cite(ON_X, reason)])
                    checker = Replies(cite(ON_X, NEW))
                    gate = self.run_gate(checker=checker, previous=old)
                    self.assertEqual(checker.calls, ["a1"])
                    self.assertIsNone(gate["delta"]["reuse_blocked"])  # the rules are the same; only this outcome is bad
                    self.assertEqual(gate["delta"]["contradiction_checks"],
                                     {"checked": ["a1"], "reused": ["a2"], "invalidated": ["a1"]})
                    self.assertIn({"kind": "cached-outcome-rejected", "ledger_refs": ["a1"]}, gate["caveats"])
                    self.assertEqual(gate["overrides"][0]["evidence"][0]["reason"], NEW)

    def test_r9_a_cached_outcome_with_a_reason_is_reused_with_that_reason(self):
        first, checker = self.run_items(cite(ON_X, f" {SPELLING}")), Replies(cite(ON_X, NEW))
        gate = self.run_gate(checker=checker, previous=json.loads(json.dumps(first)))
        self.assertEqual((checker.calls, gate["delta"]["contradiction_checks"]["reused"]), ([], ["a1", "a2"]))
        self.assertEqual(gate["overrides"], first["overrides"])
        self.assertEqual(gate["overrides"][0]["evidence"][0]["reason"], f" {SPELLING}")

    def test_r10_a_result_stored_under_owner_gate_9_is_not_current_not_reused_and_not_released(self):
        current = lambda: og.current_review(self.dir, "rules-1", Replies(), final=True)  # noqa: E731
        with mock.patch.object(og, "RULES_VERSION", "owner-gate-9"):
            _, old = self.pair_items([cite(ON_X)], [cite(ON_X)])
            self.assertIsNotNone(current())
            self.assertTrue(self.release(old))  # everything else about it is in order
        self.assertEqual(old["rules_version"], "owner-gate-9")
        self.assertIsNone(current())
        self.assertFalse(queue_state.publishable(self.dir))
        checker = Replies(cite(ON_X))
        again = self.run_gate(checker=checker, previous=old)
        self.assertEqual((again["rules_version"], again["delta"]["reuse_blocked"]), ("owner-gate-10", "review rules changed"))
        self.assertEqual(again["delta"]["mapping"]["reused"], [])
        self.assertEqual(checker.calls, ["a1", "a2"])


if __name__ == "__main__":
    unittest.main()
