---
title: 'Gate: a contradiction reply that corrects itself is read as a dismissed finding, not blocked'
type: feature
ticket: '20'
created: '2027-01-01'
status: built
baseline_revision: 'e07586857f1b1842db76ae624960b4c29528cf59'
route: full
route_source: auto
risk: high
review: thorough
review_source: pinned
lenses_ran: [blind-hunter, edge-case-hunter, verification-gap, intent-alignment]
review_loop_iteration: 0
context:
  - decisions/inbox.md
  - scripts/owner_gate.py
  - scripts/queue_state.py
  - docs/review-summaries.md
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Traces:** E3-R1

**Problem:** The contradiction check can answer `contradicts: true` with quotes whose own reasons say they do not contradict. Story 3.19 then blocks the entry on every run, so V-Qfwjo28Zg 2.9l cannot finish a pair.

**Approach:** Each quote carries its own verdict. A well-formed reply whose quotes all say no is no contradiction, and every dismissed quote is listed in the report and in the release record.

## Boundaries & Constraints

**Always:** Story 3.16 matching, its 60-second limit and its comparison of reviewed contradictions are unchanged. Story 3.19 rules for a malformed or unusable first reply stay, except where R2 applies to a well-formed reply. Only the owner writes or approves a contradiction review or release record. Synthetic fixtures built in tests.

**Decision (2027-01-01, owner):** a dismissed quote that is not verbatim at its time, or has no usable reason, blocks the entry, as a contradicting quote does today (a missing reason is asked for once more first). This holds under top `false` too.

**Never:** No paid or real gate run, no model call in tests. No change to `videos/`, transcripts, audit files, `.github/`, `scripts/scan_secrets.py`, `scripts/fidelity.py`, `queue_state.current_review`, or V-Qfwjo28Zg decisions. No new release path.

## I/O & Edge-Case Matrix

| ID | Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----|----------|--------------|---------------------------|----------------|
| R1 | Prompt | Any claim | Asks a yes/no verdict per quote | No error expected |
| R2 | ann-003 | `true`, two quotes both verdict `false` | No contradiction; both listed | No error expected |
| R5 | One yes | Quotes `true` and `false` | `true` one handled as today; `false` one listed | No error expected |
| R6 | Bad verdict | Missing or non-boolean | Blocked, not re-asked | Gate error names entry |
| R7 | Mixed | Top `false`, a quote `true` | Blocked | Gate error names entry |
| R8 | Cut reply | Truncated, then full | One re-ask; replies never merged | Blocked if second loses a finding |
| R9 | Prose | JSON object then text | Malformed, as R8 | Blocked (first reply cannot be compared) |
| R4 | Release | Dismissed quote omitted or reworded | Not publishable | No error expected |
| R10, R11 | Old data | Cache without verdicts; old rules version | Not reused; not released | Fail closed |

</frozen-after-approval>

## Code Map

- `scripts/owner_gate.py`
  - `RULES_VERSION` (`owner-gate-9`); module docstring.
  - `ModelContradictionChecker.check` -- prompt and re-ask.
  - `_read_reply` -- takes first `{` to last `}`, so trailing prose passes today. Its repeated-key regex matches `contradicts`, so the per-quote key must differ.
  - `_why_ask_again` -- returns None for `contradicts: false`.
  - `_known_item`, `_read_begun`, `CUT_REASON`, `_read_first`, `_repeats_findings` -- reading of an unusable first reply; reject unknown fields, and `_read_first` returns early on top `false`.
  - `_valid_outcome`, `check_asserted` -- cached outcome; builds findings from every item when top is `true`.
  - `evaluate` (`facts`), `_apply_decisions`, `_caveats` -- report; `_replay` reuses `facts` from the stored gate.
  - `finding_key`, `overridden_findings`, `confirm_full` -- pattern to follow for the pair's dismissed list.
- `scripts/queue_state.py` -- `_overridden_findings_listed`, `release_publishable`.
- `tests/test_gate_contradiction_reason.py` -- `cite`, `Replies`, `said`; `tests/test_owner_gate.py` `Checker`.
- `docs/review-summaries.md` -- "The model's stated reason", "Reading the pair result", "Releasing".

## Tasks & Acceptance

**Execution:**
- [x] `scripts/owner_gate.py` -- prompt: item is `{quote, timestamp, reason, contradicts_claim}` -- R1
- [x] `scripts/owner_gate.py` -- reply reading: trailing text is malformed (a closing code fence is not text); first-reply parsers accept the new field, also when cut; block R6/R7 without re-ask -- R6-R9
- [x] `scripts/owner_gate.py` -- outcome `contradicts` = any quote `true`; findings from `true` quotes only; `dismissed_quotes` in gate, caveats and confirmation (union of both runs, with `reported_in`, not compared); `_valid_outcome` needs verdicts; `owner-gate-10` -- R2, R3, R5, R10, R11
- [x] `scripts/queue_state.py` -- release `dismissed_quotes` must equal the confirmation's list (claim, ledger ref, quote, time, reason), and the gate's own rows must be in it; key may be absent only in the record when the list is empty -- R4
- [x] `tests/test_gate_dismissed_quotes.py` (new) -- every matrix row, ann-003 fixture, the bullets in Design Notes
- [x] existing tests -- apply the changes listed below -- R12
- [x] `docs/review-summaries.md` -- per-quote verdict, dismissed list, release record

**Changed existing assertions (R12):**
- Contradiction fixtures (`cite`, `Checker`, inline replies) gain `contradicts_claim` -- R6 blocks items without it.
- `test_r1_the_prompt_asks...` item key set gains `contradicts_claim` -- R1.
- `test_r3_without_a_contradiction_nothing_blocks...` stores `[cite(WIDE_X)]` from a `false` reply with unusable items; those items become verbatim dismissed quotes with reasons, and the unusable ones move to a blocking test (owner decision above).
- Pinned `owner-gate-9` in `test_gate_reachable`, `test_gate_contradiction_reason`, `test_gate_contradiction_review`, `test_gate_pending_pair`, `test_gate_quote_drift` becomes `owner-gate-10` -- R11.

**Acceptance Criteria:**
- R3: WHEN a claim has dismissed quotes, the system shall list each quote, time and reason in the report.
- R12: IF the build changes an existing assertion not listed above, THEN the system's plan shall add it with the reason.

## Implementation Notes

- `scripts/owner_gate.py`: `RULES_VERSION` is `owner-gate-10`. The item is `{quote, timestamp, reason, contradicts_claim}`; the prompt asks for the reason first. `_read_reply` decodes one object and treats any text after it (a closing fence aside) as malformed. `_evidence_problem` (used by `check_asserted` for every checker) checks each quote in the order: verbatim, boolean verdict, no yes-quote under an answer of no, usable reason. `_why_ask_again` asks again only for a missing reason. `check_asserted` returns `dismissed` as a sixth value; `evaluate` stores it as `dismissed_quotes`, `_caveats` lists one `dismissed-quote` per row, `confirm_full` carries the union with `reported_in` (`dismissed_quotes()`), never compared.
- `_read_first`, `_known_item` and `_read_begun` accept the new field, also cut. `_repeats_findings` applies the Design Notes: yes or no-verdict-under-yes must come back with `true`; a `false` quote must come back with either verdict; a no-verdict quote under an answer of no asks nothing.
- `scripts/queue_state.py`: `_dismissed_quotes_listed` (same shape as `_overridden_findings_listed`).
- `docs/review-summaries.md` and `decisions/inbox.md` (D-363, D-364).

## Plan Change Log

R12: existing assertions changed that the plan did not list, with the reason:

- `tests/test_owner_gate.py` `ModelChecker.reply` no longer appends "xong" after the JSON: text after the object is malformed (R9), so every reply of that helper would be re-asked and then blocked.
- `tests/test_owner_gate.py` `test_no_contradiction_means_unverified_items_are_ignored` becomes `test_an_unverified_item_blocks_also_when_the_answer_is_no_contradiction`: a dismissed quote that is not verbatim blocks, also under top `false` (owner decision).
- `tests/test_gate_contradiction_reason.py` `test_r12_a_usable_reply_is_never_asked_for_again`: the reasonless `true` quote under top `false` is now R7 (blocked); the case keeps its point with a dismissed quote.
- `tests/test_gate_contradiction_reason.py` `test_r13_a_malformed_first_reply_hides_nothing`: its second reply "no contradiction" carried a `true` quote (R7 blocks it first); it now carries a `false` quote, which is the finding turned into a dismissal the test is about.
- Renamed test `test_r10_..._owner_gate_8_...` to `..._owner_gate_9_...` and its mocked old version is `owner-gate-9` (R11, as the plan's pinned-version line implies).
- `test_gate_decide_pair.py`, `test_gate_reachable.py`, `test_owner_gate.py` inline replies and `Checker` gain `contradicts_claim` (listed).

## Review Triage Log

Lenses: blind-hunter, edge-case-hunter, verification-gap, intent-alignment (thorough). Verdict | route | evidence.

- medium | patch | Second reply `contradicts:false` with non-list `evidence` skipped `_repeats_findings` and `check_asserted` read it as no quotes (also for interface checkers). Fixed: `check_asserted` blocks non-list, non-null evidence; test added (edge-case #1, #5; verification-gap).
- low | patch | Re-ask text said "repeat every contradiction" though dismissed quotes must be repeated. Reworded to "every evidence item".
- low | patch | Test docstring said 2026-01-01 (owner decision is 2027-01-01); `_well_formed` docstring said "a list" for "list or null". Corrected.
- false | rejected | Re-ask after trailing text is futile (blind #1): R9 matrix row requires one re-ask, "as R8".
- low | rejected | Cut reply ending mid-verdict (`tr`), or a non-boolean yes in a cut reply, can be dismissed by the second reply (edge-case #3, #4): unlikely, fix adds guards.
- low | rejected | Prose before the object, overruled top-level yes leaves no trace, copy ergonomics, decision-log blast radius, docs wording, test line length, `_repeats_findings` readability: plan/intent give no defect in code or harm named.
- info | intent-alignment | Diff implements the per-quote-verdict reading; the live V-Qfwjo28Zg 2.9l outcome is not reachable offline (paid run excluded).

## Design Notes

A re-ask must not turn a finding into a dismissal. An item of an unusable first reply that says `true`, or shows no verdict, must be repeated with `true`. One that says `false` must be repeated with either verdict, so it stays listed. A `true` item counts even under top `false`.

Reason comes before the verdict in the item, so the model judges after it has reasoned.

Known limit (follows from R9 plus 3.19): a reply that appends "Correction: ..." after the JSON is still blocked. The fix relies on the model putting its verdict inside each item.

## Verification

**Commands:**
- `python3 -m unittest discover -s tests` -- expected: all pass offline
- revert `scripts/` and run `python3 -m unittest tests.test_gate_dismissed_quotes` -- expected: R2, R4, R7 cases fail
- scratch copy counting a `true` quote as dismissed -- expected: R5 test fails
