---
title: 'Code review: Gate: a pending caption in either run blocks pair confirmation'
ticket: '6'
ref: '3.6'
plan: story-gate-a-pending-caption-in-either-run-blocks-pair-confirmatio-plan.md
reviewed: '2026-12-20'
diff: 'main...story-3.6 (merge-base 6332f8e; commits e533c29, dcc0dd7)'
review: thorough
lenses_ran: [blind-hunter, edge-case-hunter, verification-gap, intent-alignment]
failed_layers: []
---

# Code review: story 3.6, a pending caption in either run blocks pair confirmation

## Code Review

### 2026-12-20

**Code review complete.** 4 `decision-needed`, 4 `patch`, 1 `defer`, 13 rejected.

This was a thorough review of a high-risk gate change. Four independent reviewers worked in parallel:
- blind hunter (diff only);
- edge-case hunter;
- verification-gap reviewer (against the story's requirements);
- intent-alignment auditor.

Every finding was checked against the code. The plan's earlier review used only the quick lens. This report is the thorough pass that the plan's residual risks asked for.

**The core rule holds.** `confirm_full` blocks confirmation whenever either run has a pending caption, and that covers R1 and R2. The new list is reported (R3). Settled pairs still confirm (R4). Verdicts are not touched (R5). Results stored under `owner-gate-6` are not reused (R6). The seven changed tests are listed in the plan with reasons (R7, R8). No finding shows a pair confirming when it should not, and none shows a verdict changing.

**Test state at review time (offline):** `python3 -m unittest discover -s tests` ran 764 tests with 1 failure. That failure is `test_weekly_sync.SecretsTest.test_workflow_scopes_key_and_forbids_claude_and_raw_check`, which already failed at the baseline (decision inbox D-003) and was not touched. This matches the plan.

**Not applied in this run:** this was a report-only review, so no source, test, plan or docs file was edited. The `patch` items below are unchecked and still need someone to apply them.

**Follow-up 2026-12-20 (owner-approved):** F5–F8 applied; F1 resolved with option (a) (decision inbox D-009) and pinned by a new test; F4 resolved with option (a), body unchanged. F2 and F3 resolved with option (a), owner-approved 2026-12-20, each pinned by new tests. F9 is settled: the owner confirmed D-002 on 2026-12-20 (decision inbox D-002).

#### By severity

| Severity | Finding | Route |
|---|---|---|
| medium | F1: a caption pending in both runs can show up in two rows, each naming only one run (captions exactly 1 s apart) | decision-needed |
| low | F2: `pending_captions_needed` is missing from unconfirmed final results and from final results that carry an earlier `unresolved` | decision-needed |
| low | F3: the `supersedes` record leaves out `pending_captions_needed` | decision-needed |
| low | F4: a test name no longer fits: `test_neither_the_provisional_nor_the_confirmed_final_run_reads_pass` | decision-needed |
| low | F5: the R5 test compares against a mocked switch and can pass without testing anything | patch |
| low | F6: the docs tell the owner to decide a range that `draft_omissions.py` never drafts | patch |
| low | F7: the plan contradicts itself | patch |
| low | F8: the committed proposed-test-changes patch has already been applied, and nothing says so | patch |
| unverified (medium if true) | F9: the only record of the owner's approval of the seven test changes was written by the worker | defer |

#### Decision needed

- [x] [Review][Decision] **F1 (medium): ranges are grouped by their exact text, so `pending_in` can be wrong for touching captions** [scripts/owner_gate.py:1313]
  - **What goes wrong.** `pending_captions_needed` keys rows by the exact range string. Each caption segment is `[at, at+1)` (`scripts/owner_gate.py:200`), and `merge()` joins ranges that touch (`:105-112`, `:406`). So when captions sit exactly one second apart and the two runs cover different subsets, the same caption ends up inside differently shaped gaps.
  - **Shown with the real functions** (read-only, nothing changed): provisional gaps `[(130,131),(131,132)]` and final gaps `[(130,131)]`, passed through `reconcile`, give the pending lists `['00:02:10-00:02:12']` and `['00:02:10-00:02:11']`. `pending_captions_needed` then returns:
    - `{"range": "00:02:10-00:02:11", "pending_in": ["final"]}`
    - `{"range": "00:02:10-00:02:12", "pending_in": ["provisional"]}`

    Caption 00:02:10 is pending in **both** runs, but no row says so. The first row's `pending_in: ["final"]` is simply wrong for that caption.
  - **What still works.** Confirmation still blocks, because the list is non-empty, and the pair also reads `unresolved`, because the `undecided_ranges` strings differ. So R1 and R2 hold.
  - **What breaks.** The owner-facing list, which R3 requires, misstates which runs left the caption pending. That contradicts the new `docs/review-summaries.md` bullet ("each with `pending_in` naming the runs that leave it pending"). No test pins this behaviour (blind hunter), so a later change could make it worse without any test failing.
  - **Why not rejected again.** The earlier quick review rejected this finding as low. It is graded medium here because the field shown to the owner is wrong, not just harder to read. Rarity does not lower severity.
  - **Options:**
    - (a) Split every pending range at each boundary from either run, so each row is a maximal sub-range with one exact `pending_in` set. The example becomes `00:02:10-00:02:11` with both runs and `00:02:11-00:02:12` with `provisional`. Add a test that pins it.
    - (b) Group overlapping ranges into one combined row whose `pending_in` is every run that overlaps it. This is simpler, but it overstates `pending_in` for the part only one run leaves pending.
    - (c) Keep exact-string grouping. Document in `docs/review-summaries.md` that touching captions can produce overlapping rows with partial `pending_in`, and add a test that pins the current output.
  - **Recommended: (a).** It is the only option where every row's `pending_in` is true for every caption in it. It uses the existing `merge`/`subtract` helpers, it keeps the output shape, and `confirmed` does not change. It does replace the plan's Design Note choice of string comparison, which is why the owner decides.

- [x] [Review][Decision] **F2 (low): `pending_captions_needed` exists only on a final result that has a bound provisional run** [scripts/owner_gate.py:1394]
  - `finalize` copies the list only in the bound-provisional branch. Two kinds of final result never get the key:
    - an `unconfirmed` final result (no bound provisional run), at `:1412-1415`;
    - a final result that carries an earlier `unresolved`, at `:1405-1411`.
  - In both cases `owner_decisions_needed` is present, because `evaluate` writes it for single runs at `:1702`. So "key absent" can be mistaken for "nothing pending".
  - No code reads the key today. `queue_state` gates on `confirmed`, so publishing is not affected.
  - **Options:**
    - (a) Write `pending_captions_needed(("final", full_gate))` on the other two paths, matching `owner_decisions_needed`.
    - (b) State in the docs and the `finalize` docstring that the key exists only when a bound provisional run was compared.
  - **Recommended: (a).** A missing key then never stands in for "none", which matches the rule `queue_state` applies to `owner_decisions_needed` ("an absent key is not an empty list").

- [x] [Review][Decision] **F3 (low): the `supersedes` record leaves out the new list** [scripts/owner_gate.py:1764]
  - When `--new-pair` replaces an `unresolved` result, `apply` records the old result's `unresolved` and `owner_decisions_needed`, but not its `pending_captions_needed`. The audit record of what the fresh pair replaced is now missing the new blocking reason. The old result can still be recovered through `review_sha256` and git history.
  - **Options:**
    - (a) Add `"pending_captions_needed": previous_gate.get("pending_captions_needed") or []` to the record.
    - (b) Leave it as it is. The earlier quick review rejected this because adding the key changes the shape of the record.
  - **Recommended: (a).** It is one line, matches its sibling key, and makes the record complete. The owner decides because it changes a stored record's shape.

- [x] [Review][Decision] **F4 (low): a test name contradicts its assertions** [tests/test_owner_gate.py:2180]
  - `CitedOccurrence.test_neither_the_provisional_nor_the_confirmed_final_run_reads_pass` now asserts `assertFalse(final["confirmation"]["confirmed"])` (`:2186`), plus a shared pending row (`:2187-2188`). Its name still calls the final run "confirmed". The assertions are right; only the name is wrong.
  - The plan lists the rename only as a suggestion for the owner, with no tracked follow-up. Changing an existing test is owner-scoped under the story Notes and the plan's **Never** boundary.
  - **Options:**
    - (a) Rename it, for example to `test_neither_run_reads_pass_and_a_caption_pending_in_both_blocks_confirmation`, with the body unchanged.
    - (b) Keep the name and add a comment.
    - (c) Leave it as it is.
  - **Recommended: (a).** A pure rename touches no assertion or fixture, and it removes a name that tells a reader the opposite of what the test checks.

#### Patch (not applied in this run)

- [x] [Review][Patch] **F5 (low): make the R5 test prove its mock took effect** [tests/test_gate_pending_pair.py:136]
  - `test_r5_each_run_verdict_equals_the_verdict_with_the_check_reverted` compares verdicts and `unresolved` with and without `pending_captions_needed` patched to `[]`. It never compares `confirmed`. If `confirm_full` stopped calling the patched name, both sides would be identical and the test would still pass.
  - It also compares against the current code with the check switched off, not against the baseline (intent-alignment reading E2).
  - **Fix:** for the R1 case, assert `old_final["confirmation"]["confirmed"] is True` and `final["confirmation"]["confirmed"] is False`. Optionally, pin the expected baseline verdict strings for each case.

- [x] [Review][Patch] **F6 (low): say in the docs which pending ranges get a drafted entry** [docs/review-summaries.md:49]
  - The new bullet tells the owner to "decide the range in `omissions-decided.json`". But `scripts/draft_omissions.py:105` drafts entries only from the stored (final) gate's `gaps.pending`. A row whose `pending_in` is `["provisional"]` gets no draft. Such a pair also reads `unresolved` under 3.3, so a fresh pair re-evaluates it.
  - **Fix:** one sentence in the bullet. `python3 scripts/draft_omissions.py` drafts the final run's pending ranges. A range pending only in the provisional run needs a fresh pair, or a hand-written entry if it is still pending then.
  - `draft_omissions.py` itself stays untouched, because it is out of the story's scope.

- [x] [Review][Patch] **F7 (low): bring the plan's stale text in line with the final state** [story-gate-a-pending-caption-in-either-run-blocks-pair-confirmatio-plan.md:94]
  - Implementation Notes still say "uncommitted" and "763 tests (11 new), 8 failures" (`:94`), but the final state is 764 tests, 12 new and 1 failure.
  - The heading "(R7, owner decides; left unchanged)" (`:102`) is out of date, because the seven tests were changed.
  - The task at `:82` ("then leave the tests unchanged") is ticked next to the task that applied the patch.
  - Verification `:166` lists a `git status` check that was never run (it was denied). `videos/` was not diffed.
  - The frontmatter says `risk: high`, `review: quick` and `followup_review_recommended: false`. Residual Risks says only one quick lens ran. This report is that follow-up.
  - **Fix:** edit those lines only. The intent section stays as it is.

- [x] [Review][Patch] **F8 (low): mark the proposed patch file as already applied** [story-gate-a-pending-caption-in-either-run-blocks-pair-confirmatio-proposed-test-changes.patch:1]
  - The `.patch` beside the plan is kept as the record of what the owner approved, but its changes are already in `tests/` (commit `dcc0dd7`). Applying it again fails, and nothing in the file says it is a historical record.
  - **Fix:** add a leading note before the first `diff` line, which `git apply` and `patch` ignore. The note says the patch was applied in `dcc0dd7` and is kept only as the D-002 record.

#### Deferred

- [x] [Review][Defer] **F9 (unverified, medium if true): the owner's approval of the seven test changes is recorded only in text the worker wrote** [decisions/inbox.md:14] — deferred: maybe-false.
  - The story Notes require the owner to decide before any existing test changes.
  - The only evidence in the diff is the D-002 `Resolution` field and the plan's change log, and both were written by the build session. The diff cannot show that the owner made the decision.
  - **What would settle it:** the owner confirms the D-002 resolution (R-A, apply the patch to the seven tests). The confirmation belongs in the next decision digest or in an owner-authored commit.
  - It was not added to `_bmad-output/deferred-work.md`, because this run was limited to one new report file. It is recorded here instead.

#### Rejected

- **False** (the claim does not hold in the code):
  - "A single run never lists its pending captions." Every run already carries `gaps.pending` and an `uncovered-pending` caveat (`scripts/owner_gate.py:1700`, `:1703`; `tests/test_owner_gate.py:2171-2175`).
  - "The publish gate does not check the new list." `queue_state.release_publishable` requires `confirmation.confirmed is True` (`scripts/queue_state.py:146`), which already includes the pending term. It also requires `coverage_complete`.
  - "The owner workflow ignores pending captions."
    - `draft_omissions.py:105` does draft from `gaps.pending`.
    - A caption that a later run's quotes cover counts as covered, by the 3.5 definition, so confirmation changing between pairs is by design.
    - The duplicate-row part of this finding is F1.
  - "The other blocking terms' tests lost isolation." The `assertFalse(confirmed)` cases in `tests/test_gate_model_omissions.py` record `gap()` over `00:02:00-00:02:06` with the `ALL` quotes, so nothing is pending. The verification-gap lens checked the remaining suites.
  - "Shared `conflicts`, `to_add` or `changed_evidence` ranges with nothing pending still confirm on a `fail`." R4 requires a confirm when every caption is settled or covered and the runs agree. Those ranges come only from decision ranges, so they are equal in both runs (`scripts/owner_gate.py:844-846`). Release still needs a QUALIFIED verdict (`scripts/queue_state.py:118`).
  - "Deciding a pending range as `to-add` empties the list, so the pair confirms on a `fail`." `to-add` is not in `ACCEPTING` (`scripts/owner_gate.py:52`), so uncovered `to-add` captions stay pending (`:874-885`).
  - "The revert check is manual, not encoded." The R1 tests assert `confirmed: false` with an empty `unresolved`. The R2 isolation check asserts `confirmed: false` with every other list empty. Both fail when the term is removed.
  - "The rules-version pins break R8." R6 requires the bump, and the plan's **Never** boundary explicitly allows "the two rules-version pins that R6 moves".
  - "Naming the runs `provisional`/`final` instead of `delta`/`full` diverges from the intent." The existing owner lists already use `provisional`/`final` (`owner_decisions_needed`, `scripts/owner_gate.py:1369`).
  - "Files outside the intent's surface." They are not prohibited, and the orchestration README requires inbox entries.
- **Low** (not worth fixing):
  - "The decision inbox is ambiguous." D-002's `open` status is already raised with the owner as D-007. The A/B label overlap is explained inline in the Resolution. D-007 being stamped one minute before D-006 is cosmetic.
  - "R2's new term decides the outcome only in a mocked state." This is inherent: any difference in what one run leaves pending also changes `_undecided` (`scripts/owner_gate.py:1357`). The plan discloses it, and the only fix would change the 3.3 rule.
  - "Two failing-claim tests in `test_gate_reachable` now also pass through the pending term." `Direct.test_a_failing_claim_still_stops_confirmation_when_nothing_is_pending` compensates for it, and changing those tests is owner-scoped.
