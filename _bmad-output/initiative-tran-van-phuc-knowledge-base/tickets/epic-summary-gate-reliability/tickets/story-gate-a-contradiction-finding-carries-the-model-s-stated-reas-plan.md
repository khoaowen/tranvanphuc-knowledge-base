---
title: 'Gate: a contradiction finding carries the model''s stated reason'
type: feature
ticket: '19'
created: '2026-12-27'
status: built
baseline_revision: '577d6c26b20c40cbe00af204480312ebed67aa8d'
route: full
route_source: auto
risk: high
review: thorough
review_source: pinned
lenses_ran: [blind-hunter, edge-case-hunter, verification-gap, intent-alignment]
review_loop_iteration: 0
followup_review_recommended: false
context:
  - decisions/inbox.md
  - scripts/owner_gate.py
  - scripts/queue_state.py
  - docs/review-summaries.md
warnings: [oversized]
deferred: []
---

<intent-contract>

## Intent

**Traces:** E3-R1; story R1-R13

**Problem:** A finding of the whole-transcript contradiction check holds only a quote and a time. Since story 3.16 a different contradiction quoted around a named caption also counts as reviewed, and the owner cannot see from the finding that the objection is new (D-343).

**Approach:** The check asks the model for a one-line reason with each piece of evidence. The gate keeps it unchanged on the finding, shows it in the report, and requires it in the release record. A contradiction with a missing or malformed reason blocks the entry. No code compares reasons to decide a result.

## Boundaries & Constraints

**Always:**
- Story 3.16's matching rules, its 60-second limit and its comparison of reviewed contradictions by claim, ledger entry and named caption stay unchanged.
- Only the owner writes or approves a contradiction review or a release record. No tool fills either one in.
- Any doubt about a reason fails closed: the entry is blocked, never narrowed.
- Synthetic fixtures only, built in the tests. No network, paid run or model call.

**Never:**
- Change `queue_state.current_review`, `queue_state.publishable`, `scripts/fidelity.py`, `scripts/review_summaries.py`, `scripts/draft_omissions.py`, `scripts/scan_secrets.py`, `.github/`, `videos/`, transcripts, audit records or V-Qfwjo28Zg decisions. No new release path.
- Ask for, require or invent a reason on an ordinary-review finding: it already has its `finding` text.
- Build the caption sample (story 3.18).
- Change an existing assertion that is not listed under "Existing tests changed (R11)" in Implementation Notes.

## I/O & Edge-Case Matrix

| ID | Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----|----------|--------------|---------------------------|----------------|
| R1 | Prompt | Any claim sent to `ModelContradictionChecker` | The prompt's JSON format has `reason` in each evidence item and the text asks for one line saying what in the quote contradicts the claim | None |
| R2 | Reason stated | Evidence with a reason, also with outer spaces, accents or NFD text | The finding's `reason` is that exact string | None |
| R3 | No usable reason | Contradiction with a reason that is missing, null, empty, blank, wordless, a number, a list, or holds any line break | Entry blocked; the error names the ledger entry and says the reason is the problem | `OwnerGateError` |
| R3 | One of several | Two items, one without a usable reason | Entry blocked, not narrowed to the good item | `OwnerGateError` |
| R3 | No contradiction | `contradicts: false`, evidence without a reason | Not blocked; that evidence is not stored | None |
| R4 | Report | Reviewed finding; unreviewed finding | `reason` sits beside `quote` and `timestamp` in `overrides`, `owner_asserted[].overridden_contradictions`, the claim and the caveat (reviewed); in `contradictions` and the claim's `issues` (unreviewed) | None |
| R5 | Release | Confirmed pair; record drops, rewords or blanks one reason, or adds one to an ordinary finding | Not publishable; publishable when copied as stored | Blocks |
| R6 | Two reasons | Two runs, or one run twice, give one quote and time with different reasons | `overridden_findings` has one row per reason, each with its `reported_in`; the release needs both | Blocks if one is missing |
| R7 | Wording only | Two runs differ only in reason wording | `confirmed: true`, `unresolved: []`, no `informational_differences` row for it | None |
| R8 | Copied reason | Unreviewed quote whose reason equals the reviewed finding's | Unreviewed; claim fails; no release | Blocks |
| D-343 | Two objections | Two different contradictions quoted around one named caption | Both reviewed; the report and `overridden_findings` show two different reasons | None |
| R9 | Cached outcome | Cached outcome under the current rules whose evidence lacks a usable reason | Not reused: the checker is called again and `cached-outcome-rejected` is reported | None |
| R9 | Good cache | Cached outcome with a reason | Reused with no call; the finding has the same reason | None |
| R10 | Rules version | Result stored under `owner-gate-8` | Not returned by `current_review`, nothing reused, not released | Blocks |
| R12 | One more question | First reply truncated, malformed, or with a verbatim quote that has no usable reason; second reply usable | The second reply is used alone; two questions | None |
| R12 | Second unusable | Neither reply usable | Entry blocked with the error a single such reply gave before; two questions | `OwnerGateError` |
| R12 | Not asked again | Usable reply; quote not verbatim; contradiction with an empty evidence list | As before; one question | As before |
| R13 | Contradiction lost | The second reply repeats fewer or other contradictions, or finds none where the first may have found one; or the first cannot be read in full | Entry blocked | `OwnerGateError` |
| 3.17 | Decided pair | Stored pair with a reviewed contradiction, omissions accepted offline | Confirms; `overridden_findings` keeps the reasons of both runs | None |

</intent-contract>

## Code Map

- `scripts/owner_gate.py`
  - `RULES_VERSION` (:43) -> `owner-gate-9`.
  - `ContradictionChecker` (:632): the interface docstring lists the evidence fields; add `reason`.
  - `ModelContradictionChecker.check` (:662): the prompt. Largest real transcript is about 383,000 characters against the 400,000 limit, so a sentence is safe.
  - `_valid_outcome` (:685): cached-outcome check (R9).
  - `_found` (:699): builds the finding. `check_asserted` (:766-794) validates the reply, stores the outcome, builds findings. The model's evidence dicts are stored as given in the cache.
  - `_match_review` (:714) copies the finding with `{**found, ...}`; it reads only quote and timestamp (R8). Do not change it.
  - `evaluate` (:1850) builds a failed claim's `issues` from `{"finding": ..., **evidence}`, so `reason` flows through; caveats copy `evidence` too.
  - `finding_key` (:1332) and `overridden_findings` (:1338): the identity used by the pair list and by the release check. `finding` is optional there; `reason` follows the same pattern.
  - `_override_key` (:1310), `_reviewed_contradictions` (:1322), `_informational` (:1415): never compare a reason (R7). Leave them unchanged.
  - `_replay` / `_decide_pair` (:2022, :2179) recompute from stored facts and call `finalize`; nothing to change.
- `scripts/queue_state.py`: `_overridden_findings_listed` (:94) uses `owner_gate.finding_key`, so R5 follows from it. Only the docstring of `release_publishable` (:125-127) names the compared fields.
- `tests/test_gate_contradiction_review.py`: `Stub`, `Case` (`setup_video`, `run_gate`, `pair`, `release`), `released`: reuse from the new suite through `import test_gate_contradiction_review as ...`, never by importing a class that holds tests.
- `tests/test_owner_gate.py`: `Checker` (:38), the cached-outcome test (:889), `ModelContradictionChecker` tests (:937-968, :1366-1393). `tests/test_gate_decide_pair.py`: `CONTRADICTED` (:30).
- Read only: `scripts/fidelity.py` (`squash` keeps words only), `scripts/review_summaries.py`.

## Tasks & Acceptance

**Execution:**
- [x] `scripts/owner_gate.py` -- ask for the reason (R1), validate it on fresh and cached outcomes (R3, R9), carry it on the finding (R2, R4), add it to `finding_key` and `overridden_findings` (R5, R6), bump the version (R10)
- [x] `scripts/queue_state.py` -- docstring only: the record is compared on the reason too
- [x] `tests/test_gate_contradiction_reason.py` -- new suite: at least one test per matrix row, through `og.evaluate`/`og.finalize`, `ModelContradictionChecker` with a fake `ask`, and `queue_state.release_publishable`
- [x] `tests/test_gate_contradiction_review.py`, `tests/test_owner_gate.py`, `tests/test_gate_decide_pair.py`, `tests/test_gate_reachable.py`, `tests/test_gate_quote_drift.py`, `tests/test_gate_pending_pair.py` -- fixtures give a reason; current-version assertions to `owner-gate-9`; the 3.17 row in `test_gate_decide_pair.py`
- [x] `docs/review-summaries.md` -- "Owner reviews of a contradiction": what the reason is and where it appears, the known limit (the model's own words, may be wrong; still read the captions), a missing reason stops the run, `reason` in `overridden_findings` and in the `owner-release.json` example

**Acceptance Criteria:**
- E3-R1: WHEN `tests/test_gate_contradiction_reason.py` runs offline, the system shall pass every test.
- E3-R1: WHEN the reason is no longer carried, or no longer validated, or is left out of `finding_key`, the R2, R3 or R5 tests shall fail.
- R11: WHEN an existing assertion changes, this plan shall list it with the reason.
- WHEN the full suite runs offline, the system shall pass every test.

## Implementation Notes

**Existing tests changed (R11)** — confirmed by the build, with one row added (`ContradictedClaimCoverage`).

| Test | Change | Reason |
|------|--------|--------|
| `test_owner_gate.Checker`, `test_gate_contradiction_review.Stub`, `test_gate_decide_pair.CONTRADICTED`, the first reply in the `ModelContradictionChecker` test at `test_owner_gate.py:961` | Fixture only: evidence gets a `reason`. Assertions unchanged. | R3: a contradiction without a reason now blocks |
| `test_gate_reachable.ContradictedClaimCoverage.Contradicts` | Fixture only: evidence gets a `reason`. Assertions unchanged. | R3; missing from the expected list |
| `test_owner_gate...test_cached_contradiction_outcomes_are_verified_before_reuse` ("bad evidence" case), `test_owner_gate.ContradictionNeverDropped.Mixed` | Fixture only, added in review: the invented quotes get a `reason`. Assertions unchanged. | Without one, the new reason rule rejects them too, and the tests would no longer check the quotes |
| `test_gate_contradiction_review.released` | Fixture only: the helper also copies `reason` | R5 |
| `test_gate_contradiction_review.Release.test_r11_the_confirmation_lists_each_distinct_finding_of_either_run` | Expected rows from the contradiction check also hold `reason` | R6 |
| `owner-gate-8` assertions in `test_gate_contradiction_review`, `test_gate_quote_drift`, `test_gate_pending_pair`, `test_gate_reachable` (two) | `owner-gate-8` -> `owner-gate-9` | R10 |

**Rules reverted one at a time** — in a scratch copy, running `test_gate_contradiction_reason`, `test_gate_contradiction_review` and `test_gate_decide_pair`. The unchanged copy passes.

| Rule reverted | Failing tests |
|------|--------|
| Reason asked in the prompt (JSON format, or the sentence) | R1 prompt test |
| Reason carried on the finding | 13, including the R2, R4, R5, R6 and D-343 tests |
| Fresh validation | 4: three R3 tests and the model-reply test |
| Cached validation | R9 test of an unusable reason |
| Reason in `finding_key` (the release check) | 4: both R5 tests, the R6 test and the 3.17 test |
| Reason in `overridden_findings` | 12, including the R5, R6, D-343 and 3.17 tests |
| Rules version | 2: the R10 test and `test_r12_...` in `test_gate_contradiction_review` |

After the review patches, two rules were removed again, in memory: without the reason in `finding_key`, both R5 tests and the R6 test fail; without the verbatim check on cached quotes, the cached-outcome test in `test_owner_gate.py` fails.

**Review patches.** Applied in the main session, because the implementing subagent could only be continued in the background, which the workflow does not allow.

**Inbox.** D-357 to D-360 record the defaults taken.

## Plan Change Log

### 2026-12-27 — D-358 resolved: one more question (R12, R13)
- Trigger: the owner replied "Ok" to the coordinator's recommendation on D-358, after the story was built.
- Change: `ModelContradictionChecker.check` asks once more when the reply is truncated or malformed, or a verbatim quote has no usable reason. The second reply is used alone and must repeat every contradiction of the first (`_repeats_findings`). R3 now applies to the second reply.
- The retry is in `scripts/owner_gate.py`, not in `scripts/review_summaries.py`, so the boundary on that file holds. Waiting after a rate limit still happens there, inside each question.
- `RULES_VERSION` stays `owner-gate-9`: no result is stored under it, and the rules hash covers the gate code.
- The first reply is compared only when its whole text is the requested format, complete or cut off (`_read_first`); any other text that could cite something blocks after the second question.
- A reply that repeats a field, or gives its answer or its evidence list again after the object, now counts as malformed. Before, `json.loads` kept only the last one.
- No existing assertion changed (R11). D-361 and D-362 record the defaults taken.

## Review Triage Log

### 2026-12-27 — Review pass
- verdicts: 27 findings — high 0, medium 2, low 21, false 4, maybe-false 0
- findings (blind-hunter):
  - `[low]` `[reject]` A raw line break inside the JSON reply is reported as a malformed reply, not as a bad reason — true, but such a reply is not valid JSON; the entry is still blocked and named. Accepting it would loosen the parser for quotes too.
  - `[low]` `[patch]` One unusable reason discards a paid run, with no retry — the story asks for the block (R3, D-350), and a retry would change `review_summaries.py`. The docs now state the cost; D-358 asks the owner.
  - `[low]` `[reject]` A reason with an unpaired surrogate passes and then fails when `review.md` is written — nothing is stored, so it fails closed; the ordinary `finding` text has the same limit, and the fix adds a guard for a reply never seen.
  - `[low]` `[reject]` Control and bidirectional characters are accepted — very unlikely from this model, and the fix adds a character policy.
  - `[low]` `[reject]` "N/A" or the prompt's placeholder counts as a reason — the story accepts that a reason may be vague; D-357.
  - `[low]` `[reject]` No length limit — the intent sets none; D-357.
  - `[low]` `[reject]` The prompt names no language — the ordinary review's prompt names none either; D-360.
  - `[low]` `[reject]` The prompt does not mention escaping quotation marks — it asks for JSON, which requires it, as it already did for quotes.
  - `[false]` `[reject]` The prompt asks for a reason even without a contradiction — whatever the model does then has no effect: that evidence decides nothing, and an item without a reason is dropped.
  - `[low]` `[reject]` The new error does not name the bad item — same form as the existing message for quotes that are not verbatim; the owner's next step is the same.
  - `[low]` `[reject]` Release does not notice a reason removed everywhere, or a provisional-only one removed from the stored list — needs a hand edit of `review.md`; stored results are trusted as committed (D3, D-356), as decided in story 3.16.
  - `[low]` `[reject]` `overridden_findings` rows have no `source` — a row with a reason comes from the check and one without from the ordinary review; a new field is more format to keep.
  - `[low]` `[reject]` The objection the owner first reviewed is not recorded — true of the review format of story 3.16, and R8 says the reason decides nothing; the entry's own rationale is shown beside the finding.
  - `[low]` `[patch]` Two reasons for one quote are not pointed out — the docs now tell the owner to read such rows closely.
  - `[false]` `[reject]` The plan's records are incomplete — they are filled in at the end of the build; no defect in the code.
- findings (edge-case-hunter):
  - `[low]` `[reject]` Unpaired surrogate — same as the blind-hunter row.
  - `[low]` `[patch]` `owner_decisions_needed` shows only "contradicted by the transcript" — it now shows the reason, as it already showed the ordinary review's wording; test added.
  - `[medium]` `[patch]` The forged cached outcome in `test_owner_gate.py` has no reason, so the test no longer checks the quote — reason added; the test fails again when the quote check is removed.
  - `[low]` `[reject]` Release accepts a stored row without a reason — same as the blind-hunter row on removed reasons.
- findings (verification-gap):
  - `[medium]` `[patch]` Cached quotes are no longer checked by any test — same cause and fix as the edge-case row.
  - `[low]` `[patch]` `ContradictionNeverDropped.Mixed` has the same weakness — reasons added to its fixture.
  - `[low]` `[patch]` `owner_decisions_needed` lacks the reason — same as the edge-case row.
- findings (intent-alignment):
  - `[low]` `[patch]` One owner-facing list has no reason — same as the edge-case row.
  - `[false]` `[reject]` A blocked entry gives no report — intended: D-350 asks for the same handling as an unverifiable quote.
  - `[low]` `[reject]` Telling two objections apart is left to the owner — stated in the story and required by R8.
  - `[low]` `[reject]` No real model reply was tested — the story forbids it; listed under residual risks.
  - `[false]` `[reject]` The change is slightly wider than the letter of R3, R6 and R9 — each case fails closed or lists more, is tested, and is in the matrix.

### 2026-12-27 — Review of the second question (R12, R13)
- Four passes by an independent reviewer in a fresh context (the second and fourth passes were new reviewers); each ran canned reply pairs against the real gate. No model call.
- Pass 1: `[high]` `[patch]` three ways in which a cut-off or malformed first reply lost a contradiction, and `[medium]` `[patch]` two more (an ambiguous range, a loose "no contradiction").
- Pass 2: `[high]` `[patch]` variants of the same findings still passed, because the reader searched any text for quotes and times. It was replaced by an allow-list: the whole first reply must be the requested format.
- Pass 3: `[high]` `[patch]` text after an unreadable reason, and `[medium]` `[patch]` words around the object, were not read. Words around the object now block, and so does a list or an object as the reason.
- Pass 4: `[medium]` `[patch]` text after a properly closed reason was accepted. The last lenient pattern was deleted; a reason with unescaped quotation marks now blocks. `[low]` `[patch]` wording about an empty evidence list. The pairs of every pass that lost a contradiction are now tests, or are covered by the every-cut test.
- `[low]` `[reject]` A reply that is not text raises another exception: the client always returns text, and nothing passes.
- `[low]` `[reject]` Needless blocks, such as a second reply that quotes a little more: safe direction (D-361).
- Not reviewed again: the deletion in pass 4, which can only block more.

## Design Notes

- **Usable reason:** a string that holds at least one word (`squash(norm(reason))` is not empty) and no line break of any kind (`str.splitlines` rules). Outer spaces are allowed and kept. One helper serves the fresh and the cached check.
- **Order of errors:** the two existing messages about quotes that are not verbatim stay first and unchanged; the new one says how many of the cited items lack a one-line reason.
- **No contradiction:** the check already keeps only verifiable evidence there. Evidence without a usable reason is dropped the same way, so the outcome stored in the cache is always reusable and R9 can apply to every outcome.
- **Identity:** `finding_key` returns `(claim, entry, quote, timestamp, finding, reason)`, with `None` for an absent `finding` or `reason`. It compares the raw strings: the owner copies the stored text.
- **Where the reason is not:** `named_captions` matching, `reviewed_contradictions` and `informational_differences`. Both wordings are already listed in `overridden_findings`.
- **Finding shape:** `{"source": "contradiction-check", "quote": ..., "timestamp": ..., "reason": "<one line>"}`.

## Verification

**Commands:**
- `python3 -m unittest discover -s tests -p 'test_gate_*.py'` and `python3 -m unittest discover -s tests -p 'test_owner_gate.py'` -- expected: all pass
- `python3 -m unittest discover -s tests` -- expected: all pass. Slow and memory-heavy, so run it in parts by `-p` pattern; the parts together must cover every `tests/test_*.py`
- `git status --short videos/ .github/ scripts/scan_secrets.py scripts/fidelity.py scripts/review_summaries.py scripts/draft_omissions.py` -- expected: empty
- `python3 scripts/lint_decisions.py decisions/inbox.md --base origin/main` -- expected: exit 0

**Manual checks:**
- In a scratch copy outside the repository, revert one rule at a time (reason asked, reason carried, fresh validation, cached validation, reason in `finding_key`, reason in `overridden_findings`, version) and record which tests fail. Dropping the reason from the release check must fail the R5 test (story, high-risk check).

## Auto Run Result

Status: built

**Summary.** The whole-transcript contradiction check now asks the model for a one-line reason with each quote. The gate keeps that reason unchanged on the finding, in the report and in `confirmation.overridden_findings`, and `owner-release.json` must repeat it exactly. When a quote lacks a usable reason, or the reply is truncated or malformed, the model is asked once more (D-358). A second unusable reply, or one that loses a contradiction of the first, blocks the entry. The reason never decides whether a finding is reviewed or whether a pair confirms. The rules version is `owner-gate-9`. Merging needs owner review.

**Files changed**
- `scripts/owner_gate.py`: prompt, the second question and its comparison with the first reply, reason check on fresh and cached outcomes, finding identity, pair list, owner decision list, rules version.
- `scripts/queue_state.py`: docstring only; the release check uses the finding identity above.
- `tests/test_gate_contradiction_reason.py`: new suite, 34 tests (14 of them for R12 and R13).
- `tests/test_gate_decide_pair.py`: one new test (a stored pair keeps both reasons) and a fixture.
- `tests/test_owner_gate.py`, `tests/test_gate_contradiction_review.py`, `tests/test_gate_reachable.py`, `tests/test_gate_quote_drift.py`, `tests/test_gate_pending_pair.py`: only the changes in the R11 table.
- `docs/review-summaries.md`: the reason, the cost of a blocked run, and the release record.
- `decisions/inbox.md`: D-357 to D-362; D-358 resolved.

**Review.** Thorough, four lenses, 27 findings. Patched: 5 entries (1 medium, 4 low), covering 8 findings. Deferred: none. Rejected: 19 findings, each with its reason in the triage log.

**Follow-up review recommended:** false. One medium entry was patched, a test fixture, and no high one.

**Verification**
- Full suite in five parts, after the second question was added: 80 + 356 + 202 + 165 + 204 = 1007 tests, all pass. The parts cover every `tests/test_*.py`.
- Each of the seven rules fails at least one test when it is removed; the unchanged control passes.
- `lint_decisions.py --base origin/main` reports no error, only warnings about resolved entries that are still in the inbox.
- `videos/`, `.github/`, `scripts/scan_secrets.py`, `scripts/fidelity.py`, `scripts/review_summaries.py` and `scripts/draft_omissions.py` are unchanged.
- No real gate run and no model call.

**Residual risks**
- No real reply to the new prompt has been seen. If the second reply is not usable either, or quotes other words than the first, the run stops and stores nothing; a `--final` run is then paid for again (D-358, D-361).
- The second question shows the model its first reply, so it is not an independent check (D-362). A contradiction that was cut off before its first word, or that is mentioned only inside a reason, can be missed (D-361).
- The reason is the model's own statement and may be vague or wrong. The owner still reads the captions.
- Every result stored under `owner-gate-8` is stale, so the next pair must be a new one.
