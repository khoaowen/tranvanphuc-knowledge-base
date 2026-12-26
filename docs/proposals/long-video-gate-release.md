# Proposal: a gate that can finish on very long videos

Status: **proposal, not built.** It changes no script, no video and no decision, and it does not unblock V-Qfwjo28Zg.

**Owner review is required.** Every option changes gate code in `scripts/`, which decides what gets published, so nothing here may be built or merged without the owner's review. This follows the owner-review policy in `AGENTS.md`. That policy names `scripts/scan_secrets.py` and the workflow files; this proposal applies the same rule to the publish gate, whose omission decisions `AGENTS.md` already reserves for the owner. The initiative also excludes review tooling from its scope, so the build needs its own story and a dated scope exception, as stories 3.3 to 3.6 did.

Nothing here is medical advice. The gate checks a summary against the captions; it does not check whether what the video says is medically right.

## Summary

V-Qfwjo28Zg has had 15 gate runs and no final pass. On the current candidate, the claims are stable. Two things are not: which omissions the model happens to report, and which words it quotes for one contradiction the owner has already settled.

The recommendation is three changes together:

1. **Option B:** tie a contradiction review to the disputed caption, not to the exact quote.
2. **Option C:** let the owner decide the omissions a pair of runs found, and apply those decisions to that same pair without new model calls.
3. **The coverage sample from option A:** the owner reads a fixed, computed sample of the captions, because the model's audit is weak evidence of coverage.

The recommendation does not include option A's new release path. The existing owner-release path would stay the only one for qualified results.

## The problem

The video is 5.4 hours long: 8,158 captions, about 67,500 words, 11 review chunks. A full run with the current 11-entry ledger makes at least 23 model calls: 11 chunk reviews, 1 coverage audit and 11 contradiction checks.

### Results of runs 10 to 15

| Run | Candidate | Verdict | Claims: pass / owner-asserted / fail | Omissions reported | Of those, undecided | Pending caption gaps |
|---|---|---|---|---|---|---|
| 10 | 2.9k | provisional fail | 581 / 11 / 0 | 4 | 4 | 54 |
| 11 | 2.9l | provisional fail | 583 / 11 / 0 | 1 | 1 | 37 |
| 12 | 2.9l | provisional fail | 583 / 10 / 1 (c499) | 2 | 1 | 0 |
| 13 | 2.9l | none (error) | 583 / 11 / 0 (offline replay) | 5 | 4 | 0 |
| 14 | 2.9l | provisional qualified pass | 583 / 11 / 0 | 5 (run 13's audit, reused) | 0 | 0 |
| 15, final | 2.9l | `unresolved` (own verdict `fail`) | 583 / 10 / 1 (c499) | 4 | 2 | 0 |

Sources: `record.md` in `regenerated-2.9k/gate-run10/` and `regenerated-2.9l/gate-run11/` to `gate-run15/`, under `_bmad-output/initiative-tran-van-phuc-knowledge-base/audit/V-Qfwjo28Zg/`; decisions D-190 to D-293 in `decisions/inbox.md`.

### What is stable

- **Claims.** The same 583 of 594 claims pass in runs 11, 12, 14 and 15. The other 11 are owner-asserted. The only one that ever fails is c499.
- **Caption decisions.** Since run 12, owner decisions cover all 8,158 captions, so no caption gap is pending, whatever the model quotes.

### What is not stable: omissions

- Every fresh audit in runs 10 to 13 and 15 reported 1 to 4 omissions nobody had decided. Run 14 reported none only because it reused run 13's audit.
- Runs 11, 12, 13 and 15 audited **the same text** and reported 12 omissions at 10 different places. Only 2 of the 10 were reported by more than one of these audits.
- Most are repeats from earlier candidates. Of the 10 places, 9 overlap an omission in an earlier stored review of this video, and so do both undecided omissions of run 15. Few new places are appearing, but any one run shows only a few of the known ones.
- Repeats still block when the edges move. Run 15 quoted 04:12:21–04:12:39, and the owner's decision ends at 04:12:30.

This cannot settle by repetition. Each new decision changes the hash of the decisions file, so the gate requires a new pair of runs, and those runs can report other omissions.

### What is not stable: claim c499

The captions read "GSGS" where the summary says GSSG. The owner confirmed GSSG by ear.

- Runs 8, 12 and 15 reported this difference. Runs 9, 10, 11 and 13 did not. So the claim does not fail in every run, but nobody can predict when it will.
- Each report quoted a different span: 04:31:42–04:31:58, 04:31:42–04:31:52 and 04:31:01–04:31:52. A review counts only for the exact words and time range, so run 15's quote did not match any of the three reviewed spans.
- All six stored reports of this difference, from any candidate, contain the same caption: 04:31:52.

**Approving more spans does not fix this.** The final comparison (`confirm_full`) also requires both runs to override the same contradiction with the same quote. If one run reports "GSGS" and the other does not, the pair reads `unresolved` even when the owner has approved the span. This was checked on patched copies of the stored results of runs 14 and 15, with both omissions accepted:

| c499 in the patched pair | Result |
|---|---|
| "GSGS" reported and owner-reviewed in the final run only | `unresolved`; the only difference is `overrides` |
| Not reported in either run | confirmed |

So option B of D-291 alone would not have been enough.

### A weak point in the present coverage evidence

Of the 105 caption decisions, 63 come from one blanket rule and cover 7,675 captions, 94% of the video. Their recorded reason is that run 8's audit found 0 important omissions. Every fresh audit since then has found at least one. All 10 places above lie inside those blanket decisions.

The caption decisions therefore rest on the same unstable audit. A fix that only makes the gate finish would leave that unchanged, which is why the recommendation includes a sample the owner reads.

### Why it matters beyond this video

All three videos with a transcript are long: 5.4, 5.3 and 3.5 hours. The 5.3-hour one (no. 137, CoQ10) has no summary yet and is likely to meet the same problem.

## Option A: owner release on clean claims plus a signed coverage review

A second release path. The owner can release a summary without a confirmed pair when both hold:

- two full, independent runs on the same inputs have no failing claim and no material concern;
- the owner signs a coverage review, bound to the summary and transcript hashes, that covers:
  - every omission any run has reported on the video, each with a decision;
  - a **computed sample** of the captions. Split the transcript into 60-second windows (324 here), order them by a hash of transcript, summary and window number, and take the first 60. Nobody can choose the windows, and anyone can recompute them.

What the sample shows, if the owner finds nothing important missing in it:

| Windows read | Approximate words | Windows that could still hold an important omission (95% confidence) |
|---|---|---|
| 30 of 324 | 6,250 | at most 29 (9.0%) |
| 60 of 324 | 12,500 | at most 14 (4.3%) |
| 100 of 324 | 20,800 | at most 8 (2.5%) |

This assumes the owner notices an important omission when reading its window.

- **Pros:** coverage rests on a repeatable human check, not on what a model happened to report. It does not depend on the audit settling.
- **Cons:** most reading for the owner. It adds a second path to publication, with its own record format. It still needs option B, because c499 can fail either run.
- **Risk to the publish gate: high.** `queue_state.publishable` would return true for a result that is `unresolved` or unconfirmed. Today `test_provisional_unconfirmed_unresolved_never_release` forbids exactly that, and it would have to be weakened.
- **Scripts:** `queue_state.py` (new release function), `owner_gate.py` (sample and review validation), `draft_omissions.py` (print the sample).
- **Tests:** `test_gate_reachable.py` (`OwnerRelease`, `ReleaseForgery`), `test_owner_gate.py`, `test_draft_omissions.py`, `test_validate_summaries.py`, `test_end_to_end.py`.

## Option B: a contradiction review tied to the disputed caption

The owner's `contradiction_review` names the disputed term and the captions that hold it, for example "GSGS" at 04:31:52 and 04:31:55. A finding counts as reviewed when all of these hold:

- it is on the claim the ledger entry is bound to;
- its quote is verbatim and contains at least one named caption in full, at that place in the transcript;
- its quote is no longer than a fixed limit. The proposal is 60 seconds; run 15's quote was 51.

The final comparison then compares reviewed contradictions by claim, ledger entry and named captions. One that only one run reported is listed as information, as accepted omissions already are. An unreviewed contradiction still fails the claim.

The simpler variant, one review that covers **any** contradiction on the claim, is not recommended. A later finding that the claim is wrong for another reason would be overridden without the owner seeing it.

- **Pros:** small. It removes the c499 failure and the hidden `overrides` mismatch, for every video.
- **Cons:** does nothing about omissions. Existing reviews need the new field, which only the owner can approve.
- **Risk to the publish gate: low to medium.** A different contradiction quoted around the same caption would also count as reviewed, because the tool cannot compare meanings. To limit this, the release record must list the text of every overridden finding, so the owner reads each one before release.
- **Scripts:** `owner_gate.py` (`validate_ledger`, `check_asserted`, `_override_key`, `confirm_full`, `RULES_VERSION`), `queue_state.py` (`release_publishable` also requires the overridden findings).
- **Tests:** `test_owner_gate.py`: `test_confirmation_compares_override_evidence_not_just_ids` changes. `test_a_different_contradiction_needs_a_new_review` and `test_review_of_the_same_words_elsewhere_does_not_override` must keep passing. Also `test_gate_reachable.py` (override comparison, release, version pin) and `test_gate_quote_drift.py` (version pin).

## Option C: coverage bounded by the omissions a pair found

After a provisional and a final run, the owner decides every omission that either run reported or carried over. A new offline step then applies those decisions to the two stored results and repeats the comparison, with no model call. The list is finite, because no new audit runs.

The step refuses unless all of these hold:

- summary, transcript, ledger and gate rules are unchanged since the pair;
- the decisions file is the pair's file plus new `accepted-omitted` entries for model omissions, and nothing else has changed;
- each new entry fully contains an omission that the pair reported or carried.

A `to-add` decision changes the summary, so it still needs a new candidate and a new pair. A failing claim, a material concern or a pending caption still blocks. The result records the old and new decisions hashes and the added entries.

- **Pros:** ends the loop directly. The confirmed pair and the owner-release record stay mandatory. It saves the two paid runs that each round of decisions costs today.
- **Cons:** the provisional result must be kept, because a final run overwrites `review.md`. It is bounded by what two runs saw, and one audit shows only a few of the known omissions.
- **Risk to the publish gate: medium.** The release rules do not change, but a confirmed result could include decisions made after the runs. An omission neither run reported stays unseen, which is also true today.
- **Scripts:** `owner_gate.py` (the offline step, reusing `reconcile_model_omissions` and `confirm_full`), `review_summaries.py` (a command for it, keeping the provisional result), `draft_omissions.py` (draft from the pair, and list omissions from earlier candidates for information).
- **Tests:** `test_gate_model_omissions.py` (new cases, and `test_the_decision_changes_the_hash_and_a_fresh_pair_confirms` stays valid), `test_gate_reachable.py`, `test_review_summaries.py`, `test_draft_omissions.py`.

## Comparison

| | A: new release path | B: disputed caption | C: decide after the pair |
|---|---|---|---|
| Fixes the c499 failures | no | yes | no |
| Stops the omission loop | yes | no | yes |
| Coverage evidence beyond the model audit | yes, the sample | no | no |
| Keeps "only a confirmed pair can be released" | **no** | yes | yes |
| Risk to the publish gate | high | low to medium | medium |

## Recommendation

Build **B and C, and require A's sample** as coverage evidence. Do not build A's separate release path.

- B and C remove the two causes of run 15's `unresolved` result. In the patched-copy check above, the pair confirmed once c499 matched and both omissions were accepted.
- Only the sample adds evidence that does not come from the model audit. The sample review would be a signed file, bound to the summary and transcript hashes, that `release_publishable` requires for long videos.
- The plain-`pass` rule in `queue_state.current_review` stays as it is.

Suggested order: B first, since it is small and useful alone; then C; then the sample. Each is tested on synthetic fixtures only. The tests must show that a new contradiction, an undecided omission, a `to-add`, a changed input and an edited sample each still block release.

### What this means for V-Qfwjo28Zg

- Run 15's result stands. New gate rules make all stored gate results stale, so runs 14 and 15 cannot be reused. A new pair, two paid runs, would need its own owner yes.
- D-291 (c499) and D-292 (two omissions) still need the owner's decisions.
- Applying the summary and unblocking the video remain separate owner decisions (criteria 6 and 7 of ticket 2.9).
- No folder in `videos/` has a ledger, decisions file or release record today, so the new rules would not withdraw any published summary.

## Open questions for the owner

1. **Direction (D-300):** do you accept B, C and the sample, or do you prefer another combination?
2. **Blanket caption decisions (D-301):** the 63 entries rest on run 8's result of 0 omissions, which later runs did not repeat. Do you still stand behind them, or should the sample replace that reason? The recommendation is to let the sample replace it.
3. **Sample size:** 30, 60 or 100 windows? The proposal is 60, about 12,500 words for this video.
4. **Which videos need the sample:** the proposal is every video over 2 hours, which today means all three with a transcript.
5. **A miss in the sample:** should one important omission always force a new candidate and a new sample? The proposal is yes.
6. **Quote limit in option B:** is 60 seconds right? A tighter limit would have rejected run 15's 51-second quote; a wider one raises the chance of covering a different contradiction.
7. **The 2.9l amendment:** it counts a final qualified pass for this exact summary. Does it still apply to a pass reached under new gate rules, with decisions made after the pair?

## Out of scope

- Run 13 was lost to one malformed reply in a contradiction check. The gate retries malformed chunk reviews and audits, but not that check. This deserves a small separate fix.
- Better prompts or a different audit model might report omissions more consistently. No evidence here shows that they would, and they would not remove the need for a bound.

## How the numbers were made

- Run results come from the `record.md` files and the stored `review.md` files. Run 13 has no `review.md`; its audit is the one stored with run 14.
- Two omissions count as the same place when their time ranges overlap. The earlier reviews are the 20 stored ones on candidates before 2.9l. Run 7 kept no review file, so its 8 omissions are not included.
- Words are whitespace-separated caption words, as the gate counts them. The sample bounds assume windows drawn at random without replacement.
