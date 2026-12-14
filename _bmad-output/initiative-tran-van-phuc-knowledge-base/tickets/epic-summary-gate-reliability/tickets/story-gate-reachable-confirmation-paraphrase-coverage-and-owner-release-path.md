---
id: 3
type: story
title: "Gate: reachable strict confirmation, paraphrase coverage, and an owner-release path to publishable"
parent: epic-summary-gate-reliability
covers: [E3-R1, E3-R2]
after: [2]
refined: true
hitl: true
risk: high
---

# Gate: reachable strict confirmation, paraphrase coverage, and an owner-release path to publishable

## Description

Gate run 8 on V-Qfwjo28Zg (regenerated-2.9i, SHA `94e1357d…685fe8`) showed that the gate from stories 3.1 and 3.2 cannot reach a result the owner can act on:

- **Confirmation cannot be reached.** A final run is confirmed only when its `captions_covered`, computed gaps and every claim status match the provisional run exactly. Those depend on which quotes the model picks. On identical bytes (regenerated-2.6 runs 5 and 6), only 20 of 578 claims had the same evidence sets and 10 statuses differed. A mismatch reads `unresolved`, and that sticks.
- **Paraphrase counts as omission.** A caption counts as covered only when quoted word for word, so 96.9% of run 8's 4573 pending gaps are real content, most of it paraphrased. The gaps move from run to run with the quote choice.
- **Owner notes fail silently.** Claims carrying owner notes but no ledger entry fail run after run (c496, c536).
- **A qualified result can never be published.** `queue_state.publishable` accepts only a plain `pass`, and while the owner gate is active a plain `pass` cannot happen.

This story fixes the gate so that a strict, thorough confirmation can be reached, paraphrased content can be counted as covered in a way that can be audited, and an owner-released qualified result has one explicit path to `publishable`.

A person does these parts: the owner approves the plan gate, answers every escalation, fills in every omission decision, and records every release. The builder never decides for the owner.

## Requirements

1. **Confirmation binds to the exact inputs and compares outcomes against the transcript** (E3-R2)
   **Given** a provisional run and a final run bound to the same four input SHA-256 values (summary, transcript, ledger, decisions) and the same rules hash
   **When** they are compared
   **Then** every claim has been compared against the transcript in both runs (the final run reuses nothing), and each of these must agree exactly:
   - the plain verdict;
   - every claim's status;
   - the set of owner-asserted claims and their ledger refs;
   - overrides;
   - the set and severity of material concerns;
   - the model coverage audit's omissions, matched by time overlap;
   - the set of pending and undecided ranges after decisions;
   - `coverage_complete`.
   **And** a disagreement on any of them reads `unresolved`, as today, and every claim the two runs disagree on goes on the owner-decision list (requirement 2).
   **And** an owner-asserted claim rests on the owner's word: its transcript match is not compared or re-checked, and the whole-transcript contradiction check of story 3.1 stays as its safety net.
   **And** the comparison does not include values that depend only on which quote the model chose: the wording of evidence, and caption IDs inside a range that both runs cover. These are listed in the confirmation report as `informational_differences` and never hidden.
   **And** a test shows two runs with the same outcomes but different quote choices confirm, and two runs differing in any field above read `unresolved`.

2. **Claims the transcript does not match need an owner decision; `unresolved` clears through a fresh pair** (E3-R2)
   **Given** a claim that is not owner-asserted and whose transcript match fails (status other than `pass`) in either run, or on whose status the two runs disagree
   **When** the gate reports
   **Then** the report lists it under `owner_decisions_needed`: claim ID, text hash, each run's status, the finding, and the three choices: fix (change the summary), annotate (a dated ledger entry) or accept (a dated ledger entry, basis `audio-confirmed` or `approved-paraphrase`; owner decision 2026-12-08: accept is recorded as a ledger entry, so no new record format or verdict wording).
   **And** a result with a non-empty list never counts: it is not confirmed, not publishable and not eligible for the release path. It counts only when the run pair that establishes it has an empty list.
   **And** a decision is recorded only through the inputs (a changed summary or a ledger entry), so it changes an input hash, the old pair no longer binds, and the result is established by a fresh provisional run and a fresh final run on the new inputs, compared with each other.
   **And** on unchanged inputs, an `unresolved` result clears only when the owner authorises a new pair (`--new-pair` on the provisional run). The new pair is compared with each other, the new result records what it supersedes (verdict, list and the SHA-256 of the old `review.md`), and the old result stays in the record.
   **And** a final run alone still cannot clear `unresolved`, as story 3.2 E5 requires.

3. **Time-window coverage by default** (E3-R2)
   **Given** a claim that passed, with verified evidence spanning `start–end`
   **When** coverage is calculated
   **Then** every caption that lies wholly inside that span counts as covered. The span is merged from the evidence timestamps of that claim, and only from verified, in-window evidence.
   **And** a span longer than a configured limit (initially 60 s per evidence item) does not cover beyond the limit. That part stays a gap.
   **And** captions covered by a failing claim, or by an owner-asserted claim with no transcript support, are not covered.
   **And** each caption's report says whether it is covered by a word-for-word quote or by a time window.

4. **The `summarised-by` disposition** (E3-R2)
   **Given** a gap the owner judges to be summarised by named claims
   **When** `omissions-decided.json` records the disposition `summarised-by` with claim IDs, the claim text hashes, a rationale and a date
   **Then** the range counts as covered and is shown as such, separately from `accepted-omitted`.
   **And** it is invalid, and blocks, if a named claim does not exist, if its text hash changed, or if the claim is failing.
   **And** `summarised-by` does not make the verdict qualified. `accepted-omitted` still does.

5. **Decided ranges are bounded** (E3-R2)
   **Given** an omission decision
   **When** it is validated
   **Then** a range longer than a configured maximum (initially 300 s) is rejected with an error naming the entry.
   **And** the draft helper (`draft_omissions.py`) groups adjacent pending ranges up to that maximum and adds `summarised-by` candidates: claims whose sections hold the range. The disposition stays empty.

6. **Unledgered owner notes are caught before any paid model call** (E3-R1)
   **Given** a claim that contains an owner or reviewer marker (initially "theo chủ sở hữu", "xác nhận của người duyệt", "người duyệt xác nhận"; the list is configurable)
   **When** the gate starts with the owner gate active
   **Then** it stops before any model call if that claim has no ledger entry, naming the claim and the marker.

7. **Every run's record is kept** (E3-R1, E3-R2)
   **Given** any gate run
   **When** it finishes
   **Then** its `review.md` is kept under the run's record folder with its SHA-256 written into `record.md` (run 7's was lost).

8. **The owner-release path to `publishable`** (E3-R1; amends the owner decision of 2026-11-27, see Notes)
   **Given** a result that is final and confirmed, with the verdict `pass with N owner-asserted claims and M accepted omissions`
   **When** `queue_state.publishable` is asked
   **Then** it returns true only if all of these hold:
   - a dated owner release record exists for that video, naming the summary SHA-256, the transcript SHA-256, the ledger SHA-256, the decisions SHA-256 and the exact verdict;
   - every hash matches the current files and the stored review;
   - the release record lists every owner-asserted claim by ID and ledger ref.
   **And** an owner-asserted claim counts on the owner's word, whatever its basis (`audio-confirmed` or `approved-paraphrase`). Its transcript support is not checked again (owner decision 2026-12-06, which replaces the 2026-11-27 rule).
   **And** a provisional, `unconfirmed` or `unresolved` verdict, or any failing claim or material concern, makes `publishable` false.
   **And** the plain-`pass` path in `queue_state.current_review` is unchanged. The release path is a separate, named function.
   **And** the release record never calls the result a "pass". It names the qualified verdict as the gate gave it.

9. **Every change is proven** (E3-R1, E3-R2)
   **Given** each requirement above
   **When** its fix is reverted in a temporary worktree (removed afterwards)
   **Then** at least one test fails.
   **And** fixtures use synthetic text only, never V-Qfwjo28Zg text.
   **And** `python3 -m unittest discover tests` fails only `RealVideos` (known).

## Boundaries

- Never touch `videos/`, transcripts or V-Qfwjo28Zg artifacts; never run a gate on a real video; never write a release record for a real video.
- Never record a 2.9 criterion 2 amendment or any 2.9 decision; 2.9 stays as written.
- Never change the plain-`pass` rule in `queue_state.current_review`.
- Never stage files outside this story's scope, push, or rebase or amend earlier commits.
- Never choose for the owner. Where a decision is missing or instructions conflict, stop and escalate.
- Implementation starts only after the owner records a scope exception for `scripts/owner_gate.py`, `scripts/review_summaries.py`, `scripts/draft_omissions.py`, `scripts/queue_state.py` and their tests, and amends the epic (see Notes).

## References

- parent — `../epic-summary-gate-reliability.md`, Requirements, Done when, Boundaries and Notes (2026-11-27 decisions)
- source — story 3.1 plan, Review Triage Log; story 3.2 (E5, E6)
- evidence — `../../../audit/V-Qfwjo28Zg/regenerated-2.9i/gate-run8/record.md` and `review.md`
- evidence — `../../../audit/V-Qfwjo28Zg/regenerated-2.6/gate-run5/` and `gate-run6/` (identical bytes, divergent results)
- context — 2.9 story, Notes (run 8)

## Notes

- Decision (2026-12-06, owner): fix the gate before any further run on V-Qfwjo28Zg; no gate run 9 on 2.9i is authorised by this.
- Decision (2026-12-06, owner): confirmation must be "strict and thorough".
- Decision (2026-12-08, owner, verbatim): "Strict compare with summary and transcript, when transcript is not matched that will need owner decision." Reading for refinement: confirmation binds strictly to the exact summary and transcript bytes, and every claim is compared against the transcript. Where a claim's transcript match fails, or the two runs disagree about it, the gate does not stop at a sticky `unresolved`: it lists that claim as needing an owner decision (fix, annotate, or accept, dated), and the result counts only after every listed item is decided. Requirements 1 and 2 are rewritten to this at refinement; **the builder confirms this reading with the owner before building.**
- Confirmed (2026-12-08, owner): the reading above, as written, plus: owner-corrected claims are not listed for a transcript mismatch (they rest on the owner's word; the contradiction check stays as the safety net), and "accept" is recorded as a dated ledger entry (basis `audio-confirmed` or `approved-paraphrase`), not as a new record or verdict wording. Both bases count for the release path; the older `tickets.toml` wording "audio-confirmed only" is corrected to match.
- Design choice at refinement (builder; owner may veto when accepting 3.3): requirement 7 is built as `--record-dir DIR` on `scripts/review_summaries.py`, which copies the run's `review.md` into DIR and writes its SHA-256 into DIR/record.md.
- Decision (2026-12-06, owner): paraphrase coverage uses both time-window coverage by default and a `summarised-by` disposition (requirements 3 and 4). The 60 s and 300 s limits are confirmed by the owner (2026-12-08).
- Decision (2026-12-06, owner): the publishable path is included in this story. **This amends the owner decision of 2026-11-27** ("that work needs its own ticket and scope exception"): it is now this ticket. It still needs a scope exception. The other part of that decision ("an approved paraphrase with no transcript support never qualifies") is replaced by the decision of 2026-12-06 below.
- Resolved (2026-12-08, owner): the epic is amended so that requirement 8 is in scope (see the epic's Notes). The scope exception for this story is recorded in the initiative file, "Scope exception extension — 2026-12-08".
- Decision (2026-12-06, owner): the transcript is sometimes wrong. A claim the owner has corrected rests on the owner's word and is not checked against the transcript again; that includes `approved-paraphrase`. This replaces the 2026-11-27 rule that an approved paraphrase never qualifies. No third "supported elsewhere" basis is needed.
- Decision (2026-12-06, owner): the whole-transcript contradiction check of story 3.1 stays as a safety net for owner-asserted claims: it blocks only when the transcript appears to contradict the claim and the owner has not reviewed that contradiction in the ledger. It is not a support check.
- Superseded by the decision above (kept for the record): the owner decided on 2026-11-24 to keep the c474 (Hải Dương / Hưng Yên) and c536 ("bố chồng") notes as reliable source; that wording decision stands. Both notes are backed by the transcript, but at a different point from the claim (Hưng Yên at 02:54:22, Hải Dương at 04:15:00; "bố chồng" at 01:11:52–01:11:57). ann-003 labels c474 `approved-paraphrase`, and c536 has no ledger entry. Requirement 8 treats `approved-paraphrase` as never publishable, so a third basis may be needed for a claim supported elsewhere in the transcript, with the citation checked verbatim. **Open: the owner decides whether to add that basis.**
- Risk: a qualified release can carry unsupported medical content to the public. Beyond the criteria, an independent read-only review checks the work, including a mutation check.
- Decision (2026-12-14, owner), what an `owner-release.json` also needs under requirement 8: the `owner_asserted` item of every claim whose ledger anchor covers only part of it carries `"partial_seen": true`; and `decisions_sha256` is always written, as `null` when there is no decisions file or its `decisions` list is empty.
