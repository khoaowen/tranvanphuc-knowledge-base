---
title: 'Gate: a contradiction review is tied to the disputed caption'
type: feature
ticket: '16'
created: '2026-12-26'
status: built
baseline_revision: '7b5fe6154578c0a6f75e9c03fc056b7ed369bb2e'
route: full
route_source: auto
risk: high
review: thorough
review_source: pinned
lenses_ran: [blind-hunter, edge-case-hunter, verification-gap, intent-alignment]
review_loop_iteration: 0
followup_review_recommended: false
context:
  - docs/proposals/long-video-gate-release.md
  - scripts/owner_gate.py
  - scripts/queue_state.py
  - docs/review-summaries.md
warnings: [oversized]
deferred:
  - summary: >-
      An ordinary-review contradiction whose words occur twice in its chunk is placed at the first occurrence when the model cites no timestamp.
    evidence: |-
      `_resolve_at` in review_summaries.py stores a computed timestamp, so the gate cannot see that the place was unclear. If the first occurrence is a named caption, the finding counts as reviewed. The model prompt asks for a timestamp in that case. Predates this story.
    location: >-
      scripts/review_summaries.py:154
    severity: low
  - summary: >-
      `counts_under_criterion_2` does not check the rules version of the result it counts.
    evidence: |-
      A confirmed result stored under an older rules version still counts under the 2.9 amendment. Only tests call the function today, and it neither reuses nor releases a result (R12). Predates this story.
    location: >-
      scripts/owner_gate.py:1597
    severity: low
  - summary: >-
      No document describes the whole `owner-release.json` record.
    evidence: |-
      docs/ describes only `overridden_findings`; the other required fields are in the `release_publishable` docstring. The gap dates from story 3.3.
    location: >-
      docs/review-summaries.md
    severity: low
  - summary: >-
      An overridden finding that also failed the attribution or qualification check raises no `asserted-claim-defect` caveat.
    evidence: |-
      `_asserted_defects` skips every item with `contradicts` set. The finding's text is still listed in `overridden_findings`, but not which checks failed. Predates this story.
    location: >-
      scripts/owner_gate.py:1688
    severity: low
---

<intent-contract>

## Intent

**Traces:** E3-R1, E3-R2; story R1-R13

**Problem:** An owner's contradiction review counts only for the exact words and time range it recorded, so a run that quotes another span around the same caption fails the claim again. `confirm_full` also blocks a pair when only one run reported a reviewed contradiction.

**Approach:** The review names the disputed term and the captions that hold it. A finding on the bound claim counts as reviewed when its quote holds a named caption in full and spans at most 60 seconds. Runs compare reviewed contradictions by claim, ledger entry and named caption; a one-run difference is information. The owner's release record must list the text of every overridden finding of either run.

## Boundaries & Constraints

**Always:**
- Only the owner writes or approves a contradiction review. No tool, message or draft fills in the term, the captions or the approval.
- Any doubt fails closed: the finding is unreviewed and the claim fails.
- One unreviewed finding fails the claim, whatever the other findings are.
- Synthetic fixtures only, built in the tests. No network or model calls.

**Never:**
- One review that covers every contradiction on a claim.
- Change `queue_state.current_review`, `queue_state.publishable`, `scripts/fidelity.py`, `scripts/review_summaries.py`, `scripts/draft_omissions.py`, `scripts/scan_secrets.py`, `.github/`, `videos/`, transcripts, audit records or V-Qfwjo28Zg decisions. No new release path.
- Decide omissions after a pair (story 3.17) or build the caption sample (story 3.18).
- Change an existing assertion not listed under "Existing tests changed (R13)" in Implementation Notes.

## I/O & Edge-Case Matrix

| ID | Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----|----------|--------------|---------------------------|----------------|
| R1 | Valid review | `term`, `captions: [{timestamp, text}]`, owner approval bound to both hashes | Ledger valid | None |
| R1 | Incomplete new review | Only `term` or only `captions`; empty or wordless term; empty list; no valid approval | Ledger rejected, error names the entry | `OwnerGateError` |
| R2 | Bad name | No caption at that time; text is not the whole caption at that time; caption lacks the term as whole words | Ledger rejected | `OwnerGateError` |
| R3, R9 | Different spans | Two runs quote different spans, each holding a named caption, each at most 60 s (exactly 60 counts) | Both reviewed; pair confirms; no `overrides` in `unresolved` | None |
| R4 | Other claim | Finding on a claim bound to another entry, or to none | Not covered; that claim fails | Blocks |
| R5 | No named caption | Quote holds the caption only in part, or not at all; or the same words at another time | Unreviewed; claim fails | Blocks |
| R5 | Ambiguous place | Cited range holds several occurrences of the quote, one of them without a named caption | Unreviewed | Blocks |
| R6 | Too long | First to last caption start is 61 s or more | Unreviewed; claim fails | Blocks |
| R7 | Mixed | One reviewed and one unreviewed finding on a claim | Claim fails; pair does not confirm; no release | Blocks |
| R8 | Old review | Review with neither `term` nor `captions` | Ledger accepted as before, but no finding counts; the note says the review lacks the new fields | Blocks |
| R10 | One run only | Reviewed contradiction in the provisional run only, then in the final run only | Confirms; listed under `informational_differences` naming the run | None |
| R11 | Release omits a finding | Pair confirmed; the record misses one overridden finding's text, of the final or of the provisional run only | Not publishable; publishable when all are listed | Blocks |
| R11 | Edited result | Stored `confirmation.overridden_findings` missing, or lacking a finding the stored gate or claims carry | Not publishable | Blocks |
| R12 | Rules version | Result stored under `owner-gate-7` | Not returned by `current_review`, nothing reused, not released | Blocks |
| Blocks | Omission, input | With a reviewed contradiction in both runs: an undecided model omission; a `to-add`; summary, transcript, ledger or decisions edited after the pair | No confirmation (omission, `to-add`); no release (all) | Blocks |

</intent-contract>

## Code Map

- `scripts/owner_gate.py`
  - `RULES_VERSION` (:41) -> `owner-gate-8`. Add `REVIEW_QUOTE_LIMIT_SECONDS = 60` beside `WINDOW_LIMIT_SECONDS` with a comment (owner decision 2026-12-26).
  - `CaptionIndex` (:205): `match(quote, timestamp)` maps whole words of a quote to caption words, but returns only the first occurrence in the cited range. Factor out a method giving every occurrence in the cited range; keep `match`'s behaviour identical.
  - `segment_inventory` (:192) and `caption_lines` (:179): same order, one row per caption that holds words. Segment ids (`cap-000130`) are the stored identity of a named caption.
  - `validate_ledger` (:494): the `contradiction_review` block (:533-550). Its result key `reviewed` is read only by `check_asserted`.
  - `check_asserted` (:660): `covered = all(...)` (:720). `evidence_key` returning `None` (not verbatim at its time) stays unreviewed.
  - `_override_key` (:1223), `confirm_full` (:1342), `_informational` (:1289). `_informational` rows are appended only when there is something to say; existing tests assert the exact field list.
  - `evaluate` copies `overrides` evidence into `claims[].overridden_contradictions` and caveats, so annotations on the evidence items flow through.
- `scripts/queue_state.py` `release_publishable` (:94): add the check beside the `owner_asserted` one. The surrounding `except` already turns malformed data into `False`.
- `tests/test_gate_pending_pair.py`, `tests/test_gate_reachable.py` (`OwnerRelease.build/store/release`, :477): patterns for pair and release fixtures. `tests/test_owner_gate.py`: `Case`, `Checker`, `entry`, `ent`, `review_of` (:489).
- Read only: `scripts/fidelity.py` (`squash`, `resolve_quote`), `scripts/review_summaries.py:500-530` (what `review.md` stores).

## Tasks & Acceptance

**Execution:**
- [x] `scripts/owner_gate.py` -- validate the new review fields (R1, R2, R8), match findings to named captions (R3-R7), compare and report pairs (R9, R10), store both runs' overridden findings in the confirmation (R11), bump the version (R12)
- [x] `scripts/queue_state.py` -- `release_publishable` requires every overridden finding (R11); update its docstring
- [x] `tests/test_gate_contradiction_review.py` -- new suite: at least one test per matrix row, through `og.evaluate`/`og.finalize` and `queue_state.release_publishable`
- [x] `tests/test_owner_gate.py` -- `review_of` returns the new fields; the changes listed under R13
- [x] `tests/test_gate_reachable.py`, `tests/test_gate_quote_drift.py`, `tests/test_gate_pending_pair.py` -- current-version assertions to `owner-gate-8`
- [x] `docs/review-summaries.md` -- a section on contradiction reviews: the fields with an example, who writes them, when a finding counts, the known limit (another contradiction quoted around the same caption also counts), old reviews, how to read the pair result, and `overridden_findings` in `owner-release.json`

**Acceptance Criteria:**
- E3-R1: WHEN `tests/test_gate_contradiction_review.py` runs offline, the system shall pass every test.
- E3-R2: WHEN the new matching is reverted to exact quote matching, the R3 and R10 tests shall fail.
- E3-R1: WHEN only the 60-second limit, or only the named-caption test, is removed, the R6 tests, or the R5 tests, shall fail.
- R13: WHEN an existing assertion changes, this plan shall list it with the reason.
- WHEN the full suite runs offline, the system shall pass every test.

## Implementation Notes

**Existing tests changed (R13)** — confirmed by the implementer; no other existing assertion changed.

| Test | Change | Reason |
|------|--------|--------|
| `test_owner_gate.OverrideBindsToOccurrence`, `ContradictionReview` and others through the helper `review_of` | Fixture only: the helper returns `term` and `captions` instead of `evidence`. Assertions unchanged. | R1, R8: a review without the new fields no longer covers anything |
| `test_owner_gate.NfdTranscript.test_nfd_transcript_gives_the_same_gate` | Fixture only: NFD text goes into the named caption instead of `evidence[0].quote`. Assertions unchanged. | R1 |
| `test_owner_gate...test_confirmation_compares_override_evidence_not_just_ids` | Rewritten and renamed `test_confirmation_compares_reviewed_contradictions_by_named_caption_not_by_quote`: one ledger names both captions, the runs quote different ones, and the pair now confirms (was: does not confirm, `overrides` in `unresolved`). Two runs under different ledgers still do not confirm, now because `binding` differs. | R9, R10; named in the story |
| `test_gate_reachable.MutationGaps.test_the_rules_version_is_pinned` (two assertions) | `owner-gate-7` -> `owner-gate-8` | R12 |
| `test_gate_quote_drift...test_r18_...` (last assertion) | `owner-gate-7` -> `owner-gate-8` | R12 |
| `test_gate_pending_pair.RulesVersion.test_r6_...` (last assertion) | `owner-gate-7` -> `owner-gate-8` | R12 |

**Revert checks** (one rule changed per scratch copy, new suite run in each; the unchanged control passed all 35 tests)

| Rule reverted | Failing tests |
|---|---|
| Quote must be exactly the named caption | 13, including the R3 and R3/R9 pair tests and R6 |
| Overrides compared by exact quote | 11, including R3/R9 and R10 |
| No 60-second limit | 1: the R6 test |
| No named-caption test | 7, including all three R5 place and caption tests and both R7 tests |
| One occurrence of a repeated quote is enough | 2, including the R5 ambiguous-place test |
| One reviewed finding is enough for the claim | 1: an R7 test |
| No release check | 5, all R11 |
| Caveats left out of the release check | 1: the R11 edited-list test |
| Findings on a failed claim left out of the pair list | 1: an R7 test |
| Old reviews not validated | 2: R1 and R8 |

**Review patches.** Applied in the main session, because the implementing subagent could only be continued in the background, which the workflow does not allow.

**Inbox.** D-340 to D-344 record the defaults taken.

## Plan Change Log

## Review Triage Log

### 2026-12-26 — Review pass
- verdicts: 28 findings — high 0, medium 4, low 20, false 4, maybe-false 0
- findings (blind-hunter):
  - `[medium]` `[patch]` A finding from the whole-transcript check has no explanation, so the owner may not see that the objection is new — real: that check returns only quote and time. The docs now say so and tell the owner to read the captions; asking the model for a reason would change a paid prompt, so that is D-343.
  - `[low]` `[patch]` An old approval can be reused when `term` and `captions` are added — real, and true of every ledger field. The docs now say the tool cannot tell.
  - `[low]` `[patch]` The claim note advises a new review even when none can help (over 60 s, not whole words) — note reworded to point at `unreviewed`; the docs say what to do.
  - `[low]` `[reject]` `owner_decisions_needed` does not show the `unreviewed` reason — the reason is in `contradictions` and the claim's `issues` in the same file; the three-item cut is older, and a fix adds logic.
  - `[low]` `[reject]` `preflight` does not warn about old reviews or unknown keys — R8 accepts old reviews, they fail closed, and `preflight` has no warning channel.
  - `[low]` `[patch]` The release check cannot detect a provisional-only finding edited out of `review.md` — real, because nothing else holds the finding. The docs now say this list is the only record. Stored results are trusted as committed (D3), so no further check.
  - `[low]` `[reject]` `supersedes` does not keep the old pair's overridden findings — only an `unresolved` pair is superseded, it can never be released, and git keeps it.
  - `[low]` `[defer]` `counts_under_criterion_2` ignores the rules version — real, but older than this story; D-344.
  - `[low]` `[reject]` Findings are compared as raw strings — the owner copies the stored text; a mismatch only refuses the release.
  - `[low]` `[reject]` A refused release gives no reason — true of every check in `release_publishable`; a diagnostic is a new surface.
  - `[low]` `[defer]` No document describes the whole `owner-release.json` — gap from story 3.3.
  - `[low]` `[defer]` A failed attribution or qualification on an overridden finding raises no caveat — older rule in `_asserted_defects`.
  - `[low]` `[reject]` Nothing limits how common the term or how many captions a review names — the owner lists each caption by hand, and the intent sets no limit.
  - `[low]` `[patch]` Verification gaps — the revert results are now recorded above. The writer part does not hold: `review_video` stores the gate dict unfiltered. A second overridden claim uses the same tuple key, which the "other claim" case checks.
- findings (edge-case-hunter):
  - `[low]` `[defer]` An ordinary-review quote with no cited time is placed at its first occurrence, which may be a named caption — real but older; the gate never sees that the place was unclear. Part of D-341.
  - `[low]` `[reject]` A second occurrence of the quote inside other words is ignored — needs a full caption to recur mid-word in the same cited range; the fix adds a second matcher.
  - `[low]` `[patch]` The release check skips the gate's caveats, which also carry overridden findings — check added, and the edited-list test covers it.
- findings (verification-gap):
  - `[medium]` `[patch]` The validation of an old review lost its tests when `review_of` changed format — added `test_r8_an_old_review_keeps_its_old_validation`.
  - `[low]` `[patch]` `informational_differences` says one run only when the other run reported the same finding on a claim that failed — `_reviewed_contradictions` now also reads `contradictions`; the R7 pair test checks it.
- findings (intent-alignment):
  - `[false]` `[reject]` The R9 comparison can no longer block — intended: R10 makes a one-run reviewed contradiction information.
  - `[medium]` `[patch]` Release text is thin for the contradiction check — same cause as the first blind-hunter row.
  - `[low]` `[patch]` Provisional findings rest on one stored list — same cause as the edited-out row above.
  - `[false]` `[reject]` R11 is stricter than its wording — a deliberate fail-closed choice, documented and tested (D-342).
  - `[false]` `[reject]` R5 is stricter than its wording — the matrix states it (D-341).
  - `[low]` `[reject]` The release assertions in the R4 to R8 tests also fail through the confirmation check — true; they prove the end result, and the R11 tests isolate the new check.
  - `[medium]` `[patch]` The named tests no longer use the old format — same cause as the verification-gap row.
  - `[false]` `[reject]` `test_gate_reachable.py` changes less than the story lists — the override and release cases are in the new suite.
  - `[low]` `[patch]` The high-risk reverts had no recorded result — recorded above.

## Design Notes

Ledger entry (the owner writes it):

```json
"contradiction_review": {
  "term": "GSGS",
  "captions": [{"timestamp": "04:31:52", "text": "<the caption's full words>"}],
  "approval": {"approved_by": "owner", "approved_at": "...", "summary_sha256": "...", "transcript_sha256": "..."}}
```

- **Named caption:** a single `HH:MM:SS` stamp plus the caption's whole text, compared with `squash(norm(...))`. The text tells apart captions that share a second and makes a shifted time an error. If two captions share both, both are named. The term must occur in the caption as whole words, in order.
- **Old review (R8):** a review with neither key keeps its old validation (`evidence` verbatim, approval) and never covers a finding. If a new review also has `evidence`, that is still validated but plays no part in matching.
- **Matching:** first `evidence_key` must hold (verbatim at its cited time). Then take every whole-word occurrence of the quote in the cited range; each one must hold at least one named caption in full and span at most 60 s (latest minus earliest start of the captions it touches). Zero occurrences is unreviewed. A repeated quote whose place is unclear therefore never borrows the review of another place.
- **Stored evidence items:** a reviewed one gets `named_captions` (sorted segment ids); an unreviewed one gets a short `unreviewed` reason, so the owner sees why. The claim-level `note` keeps the text "new or different" for new-format reviews.
- **Pair comparison:** key is `(claim_id, ledger_ref, named caption)`. Keys in one run only go to one `informational_differences` row, `{"field": "reviewed_contradictions", "only_in_provisional": [...], "only_in_final": [...]}`. An override with no evidence, or with an item that names no caption, is not a reviewed contradiction: `overrides` still reads unresolved. That keeps the `overrides` case of `test_every_outcome_field_makes_a_disagreement_unresolved` unchanged.
- **Release:** `confirmation.overridden_findings` lists each distinct finding of either run: `claim_id`, `ledger_ref`, `quote`, `timestamp`, `finding` (when the ordinary review gave one), `named_captions`, `reported_in`. The final run overwrites `review.md`, so this list is the only place the provisional run's findings survive. The release record's `overridden_findings` must match it exactly on claim, entry, quote, timestamp and finding: none missing, none extra, none twice. The key may be absent from the release only when the list is empty; a confirmation without the list never releases. Every finding in the gate's `overrides` and in the claims' `overridden_contradictions` must be in the stored list. Compare as sets of tuples, not sorted lists: `finding` can be `None`, and sorting `None` against text raises.

## Verification

**Commands:**
- `python3 -m unittest discover -s tests -p 'test_gate_*.py'` and `python3 -m unittest discover -s tests -p 'test_owner_gate.py'` -- expected: all pass
- `python3 -m unittest discover -s tests` -- expected: all pass (863 at the baseline, 179 s in one process). It is slow, so run it as independent parts at the same time, by `-p` pattern, at most 4 at once (about 3 GB of memory is free); the parts together must cover every `tests/test_*.py`
- `git status --short videos/ .github/ scripts/scan_secrets.py scripts/fidelity.py scripts/review_summaries.py scripts/draft_omissions.py` -- expected: empty
- `python3 scripts/lint_decisions.py decisions/inbox.md --base origin/main` -- expected: clean

**Manual checks:**
- In a scratch copy outside the repository, revert one rule at a time (exact quote matching, the 60-second limit, the named-caption test, the one-run-only rule, the release check) and record which tests fail.

## Auto Run Result

Status: built

**Summary.** An owner's contradiction review now names the disputed term and the captions that hold it. A finding on that claim counts as reviewed when its quote holds a named caption in full and spans at most 60 seconds. Two runs may quote different spans, or only one may report the contradiction, and the pair still confirms. `owner-release.json` must list every overridden finding of both runs. The rules version is `owner-gate-8`. Merging needs owner review.

**Files changed**
- `scripts/owner_gate.py`: review fields, matching, pair comparison, `confirmation.overridden_findings`, rules version.
- `scripts/queue_state.py`: `release_publishable` requires the overridden findings.
- `tests/test_gate_contradiction_review.py`: new suite, 35 tests.
- `tests/test_owner_gate.py`, `tests/test_gate_reachable.py`, `tests/test_gate_quote_drift.py`, `tests/test_gate_pending_pair.py`: only the changes in the R13 table.
- `docs/review-summaries.md`: new section, "Owner reviews of a contradiction".
- `decisions/inbox.md`: D-340 to D-344.

**Review.** Thorough, four lenses, 28 findings. Patched: 8 entries (2 medium, 6 low). Deferred: 4 low, all older than this story, in the frontmatter. Rejected: 12, each with its reason in the triage log.

**Follow-up review recommended:** false. Two medium entries were patched, but one added documentation and the other added tests, and no specific unverified risk remains to name.

**Verification**
- Full suite in five parallel parts: 243 + 240 + 105 + 123 + 187 = 898 tests, all pass (863 at the baseline).
- Revert checks: ten rules, each with at least one failing test; the unchanged control passes.
- `lint_decisions.py --base origin/main` exits 0, against the local copy of `origin/main`.
- `videos/`, `.github/`, `scripts/scan_secrets.py`, `scripts/fidelity.py`, `scripts/review_summaries.py` and `scripts/draft_omissions.py` are unchanged.
- No real gate run and no model call.

**Residual risks**
- A different contradiction quoted around a named caption also counts as reviewed (accepted in the story). For findings of the whole-transcript check the owner has no explanation to read (D-343).
- Every result stored under `owner-gate-7` is stale. Each real review needs the owner's `term`, `captions` and approval, then a new paid pair.
