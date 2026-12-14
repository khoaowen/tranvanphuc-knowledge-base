---
title: 'Gate: reachable strict confirmation, paraphrase coverage, and an owner-release path to publishable'
type: 'feature'
ticket: '3'
created: '2026-12-08'
status: done
baseline_revision: 'dcd2c22'
route: 'full'
route_source: 'auto'
risk: 'high'
---

## Intent

Implement story 3.3 requirements 1-9 (refined 2026-12-08) in `scripts/owner_gate.py`, `scripts/review_summaries.py`, `scripts/draft_omissions.py`, `scripts/queue_state.py` (a new release-path function only) and tests, on synthetic fixtures only. No gate run on a real video, no change to `videos/`, transcripts, `scripts/fidelity.py` or any V-Qfwjo28Zg artifact.

## Decisions (owner, 2026-12-08, in the build session)

- Reading of "Strict compare with summary and transcript…" confirmed as written; the refined ticket was approved.
- "Accept" in the owner-decision list = a dated ledger entry (basis `audio-confirmed` or `approved-paraphrase`); no new record format or verdict wording.
- `tickets.toml` entry 3 wording corrected: both bases count on the owner's word.
- Time-window coverage never rescues a caption that a verified quote holds only in part (story 3.2 E4 stays); it covers untouched captions inside a passed claim's span only.

## Plan Change Log

- 2026-12-08: refinement commit `dcd2c22` (requirements 1 and 2 rewritten, `refined: true`).

## Review Triage Log

- 2026-12-08 build outcome (builder, before the independent review).
  - Changed: `scripts/owner_gate.py` (outcome-based `confirm_full` with `informational_differences` and `owner_decisions_needed`; `window_segments`/`coverage_basis` time-window coverage with 60 s per item; `summarised-by` disposition and `check_summarised_by`; 300 s `MAX_DECIDED_SECONDS`; `preflight` for unledgered owner notes; `apply(new_pair=)`, `supersedes`; `RULES_VERSION` owner-gate-4), `scripts/review_summaries.py` (preflight before any model call, `--new-pair`, `--record-dir` + `keep_record`), `scripts/draft_omissions.py` (grouping up to 300 s, `summarised_by_candidates`), `scripts/queue_state.py` (new `release_publishable`; `publishable` = plain pass OR release), `tests/test_gate_reachable.py` (52 new tests), `tests/test_owner_gate.py` (6 assertions updated to the new comparison: gaps/captions_covered no longer compared; a wide citation now covers by time window).
  - Verification: `python3 -m unittest discover tests`: 573 run, only `test_validate_summaries.RealVideos` fails (known). Baseline was 521 run, same single failure.
  - Mutation check in a temporary git worktree under /tmp (removed; `git worktree list` shows only the original two entries): 81 reverted fixes, 78 killed, 3 survivors that are equivalent mutants (see table).
| Req | Reverted fix | Result | First failing test |
|---|---|---|---|
| 1 | verdict not compared | killed | test_every_outcome_field_makes_a_disagreement_unresolved |
| 1 | coverage_complete not compared | killed | test_every_outcome_field_makes_a_disagreement_unresolved |
| 1 | owner_asserted not compared | killed | test_every_outcome_field_makes_a_disagreement_unresolved |
| 1 | overrides not compared | killed | test_every_outcome_field_makes_a_disagreement_unresolved |
| 1 | material concerns not compared | killed | test_every_outcome_field_makes_a_disagreement_unresolved |
| 1 | model omissions not compared | killed | test_every_outcome_field_makes_a_disagreement_unresolved |
| 1 | omissions exact instead of overlap | killed | test_model_omissions_match_by_time_overlap_not_by_wording |
| 1 | undecided ranges not compared | killed | test_every_outcome_field_makes_a_disagreement_unresolved |
| 1 | claim statuses not compared | killed | test_every_outcome_field_makes_a_disagreement_unresolved |
| 1 | quote-choice compared (captions_covered) | killed | test_confirmation_compares_claim_statuses_and_captions_covered |
| 1 | informational differences hidden | killed | test_same_outcomes_with_different_quote_choices_confirm_and_are_reported |
| 2 | confirmed ignores owner list | killed | test_a_failing_claim_goes_on_the_owner_list_and_the_result_does_not_confirm |
| 2 | failing claim not listed | killed | test_a_failing_claim_goes_on_the_owner_list_and_the_result_does_not_confirm |
| 2 | disagreement not listed | killed | test_a_claim_that_passes_in_one_run_and_is_asserted_in_the_other_is_listed_as_a_disagreement |
| 2 | owner-asserted listed as mismatch | killed | test_owner_asserted_claims_are_not_listed_for_a_transcript_mismatch |
| 2 | finalize ignores unresolved diffs | killed | test_a_second_final_run_cannot_clear_unresolved |
| 2 | final alone clears unresolved | killed | test_a_final_run_alone_still_cannot_clear_unresolved |
| 2 | new-pair flag ignored | killed | test_a_fresh_pair_clears_unresolved_and_keeps_the_old_result_on_record |
| 2 | supersedes not recorded | killed | test_a_fresh_pair_clears_unresolved_and_keeps_the_old_result_on_record |
| 2 | final loses supersedes | killed | test_a_fresh_pair_clears_unresolved_and_keeps_the_old_result_on_record |
| 2 | new pair skipped as current | killed | test_new_pair_is_not_skipped_as_current |
| 2 | new-pair with final allowed | killed | test_new_pair_cannot_be_combined_with_final |
| 3 | window covers failing claims | killed | test_a_failing_claim_and_an_owner_asserted_claim_cover_nothing_by_window |
| 3 | limit not applied | killed | test_a_span_longer_than_the_limit_does_not_cover_beyond_it |
| 3 | limit applied to merged span, not per item | killed | test_the_limit_is_per_evidence_item |
| 3 | unverified evidence gives window | survived (equivalent: `segments` is non-empty only for counted evidence) |  |
| 3 | whole-word-less quote gives window | killed | test_a_quote_matching_no_whole_word_gives_no_window |
| 3 | window rescues partly-quoted caption | killed | test_the_window_never_rescues_a_caption_a_quote_holds_only_in_part |
| 3 | window needs wholly-inside caption: any overlap | survived (equivalent: captions are 1 s wide and spans whole seconds) |  |
| 3 | basis label always quote | killed | test_same_outcomes_with_different_quote_choices_confirm_and_are_reported |
| 3 | delta reuse ignores window | killed | test_a_delta_reuses_nothing_when_the_window_differs |
| 3 | delta touched ignores window change | killed | test_a_delta_reuses_nothing_when_the_window_differs |
| 4 | summarised-by claims not checked | killed | test_a_changed_claim_text_blocks |
| 4 | summarised-by hash not checked | killed | test_a_changed_claim_text_blocks |
| 4 | summarised-by failing claim allowed | killed | test_a_failing_claim_blocks |
| 4 | summarised-by does not cover | killed | test_a_valid_summarised_by_covers_the_range_and_is_shown_apart_from_accepted |
| 4 | summarised-by counts as accepted omission | killed | test_summarised_by_does_not_make_the_verdict_qualified_but_accepted_omitted_does |
| 4 | summarised-by claims not required | killed | test_the_decision_must_name_claims_and_their_hashes |
| 4 | summarised-by hashes not required | killed | test_the_decision_must_name_claims_and_their_hashes |
| 4 | summarised not coverage evidence | killed | test_it_counts_as_coverage_evidence_for_criterion_2 |
| 4 | summarised-by disposition unknown | killed | test_a_claim_the_runs_disagree_on_is_listed_with_both_statuses |
| 5 | no maximum on decided range | killed | test_a_range_over_the_maximum_is_rejected_naming_the_entry |
| 5 | maximum off by one | killed | test_a_range_over_the_maximum_is_rejected_naming_the_entry |
| 5 | helper does not group | killed | test_the_helper_adds_summarised_by_candidates_and_leaves_the_disposition_empty |
| 5 | helper does not cut long ranges | killed | test_the_helper_groups_adjacent_ranges_up_to_the_maximum_and_cuts_longer_ones |
| 5 | helper groups beyond maximum | killed | test_the_helper_groups_adjacent_ranges_up_to_the_maximum_and_cuts_longer_ones |
| 5 | no summarised-by candidates | killed | test_the_helper_adds_summarised_by_candidates_and_leaves_the_disposition_empty |
| 5 | candidates include failing claims | killed | test_the_helper_adds_summarised_by_candidates_and_leaves_the_disposition_empty |
| 5 | candidates ignore section | killed | test_the_helper_adds_summarised_by_candidates_and_leaves_the_disposition_empty |
| 6 | no preflight | killed | test_review_video_stops_before_any_model_call |
| 6 | preflight skips ledgered check (always error) | killed | test_a_ledgered_claim_passes |
| 6 | preflight ignores marker | killed | test_a_marked_claim_without_a_ledger_entry_stops_naming_claim_and_marker |
| 6 | marker list not configurable | killed | test_the_other_markers_and_a_configurable_list |
| 6 | preflight runs when not engaged | killed | test_nothing_happens_when_the_gate_is_not_engaged |
| 6 | one marker missing | killed | test_the_other_markers_and_a_configurable_list |
| 7 | hash not written | killed | test_review_md_is_kept_and_its_hash_written_into_record_md |
| 7 | review.md not kept | killed | test_review_md_is_kept_and_its_hash_written_into_record_md |
| 7 | run_batch does not keep | killed | test_run_batch_keeps_the_record_of_each_run |
| 7 | record overwritten | killed | test_review_md_is_kept_and_its_hash_written_into_record_md |
| 8 | publishable ignores release path | killed | test_a_confirmed_qualified_result_with_a_matching_release_is_publishable |
| 8 | release: summary hash unchecked | killed | test_every_binding_must_match |
| 8 | release: transcript hash unchecked | killed | test_changed_files_after_the_release_make_it_false |
| 8 | release: ledger hash unchecked | killed | test_every_binding_must_match |
| 8 | release: decisions hash unchecked | killed | test_every_binding_must_match |
| 8 | release: stored binding unchecked | killed | test_the_stored_review_must_carry_the_same_hashes_and_verdict |
| 8 | release: verdict unchecked | killed | test_every_binding_must_match |
| 8 | release: qualified shape unchecked | killed | test_provisional_unconfirmed_unresolved_never_release |
| 8 | release: owner/date unchecked | killed | test_the_release_must_be_dated_and_by_the_owner |
| 8 | release: provisional allowed | killed | test_provisional_unconfirmed_unresolved_never_release |
| 8 | release: confirmation unchecked | killed | test_provisional_unconfirmed_unresolved_never_release |
| 8 | release: owner list ignored | killed | test_provisional_unconfirmed_unresolved_never_release |
| 8 | release: coverage ignored | killed | test_provisional_unconfirmed_unresolved_never_release |
| 8 | release: material concern ignored | killed | test_a_failing_claim_or_a_material_concern_blocks |
| 8 | release: asserted claims list unchecked | killed | test_the_release_must_list_every_owner_asserted_claim_with_its_ledger_ref |
| 8 | release: ledger refs ignored in list | killed | test_a_confirmed_qualified_result_with_a_matching_release_is_publishable |
| 8 | release: failing claim allowed | killed | test_a_failing_claim_or_a_material_concern_blocks |
| 8 | release: ordinary evidence unchecked | killed | test_an_ordinary_claim_still_needs_verbatim_evidence_but_an_asserted_one_does_not |
| 8 | release: asserted claim re-checked against transcript | killed | test_a_confirmed_qualified_result_with_a_matching_release_is_publishable |
| 8 | release: plain pass path changed (current_review accepts qualified) | survived (equivalent: `completed_review` already rejects any verdict but pass|flag|fail; the plain path is shown unchanged by `git diff`) |  |
| 8 | release: review verdict mismatch allowed | killed | test_the_stored_review_must_carry_the_same_hashes_and_verdict |
| 8 | release: summary of review unchecked | killed | test_the_stored_review_must_carry_the_same_hashes_and_verdict |
  - Builder choices the owner may veto: flag names `--new-pair` and `--record-dir` (needs `--limit 1`); release record file `owner-release.json` (`recorded_by: owner`, `recorded_at`, the four hashes, `verdict`, `owner_asserted: [{claim_id, ledger_ref}]`); a release record that exists on disk is only honoured with the full set of checks of requirement 8.
  - Left open for the owner: (1) `RULES_VERSION` bump and the changed source hash make every stored gate review non-current (a new provisional + final pair is needed before any release; none was run); (2) `queue_state` now imports `owner_gate` (one-way, no cycle); (3) no release record, 2.9 amendment or gate run was made; (4) independent read-only review including the mutation check is recommended before acceptance (risk high).
- 2026-12-09 Fix round 2 (builder). This follows the independent read-only review of `dcd2c22..2cb6cdb`, which ended "accept after fixes". The commit sits on top of `2cb6cdb`. Only the review items below were done.
  - M1 (requirement 1, same rules hash): done. `owner_gate.confirm_full` now also compares `record.rules_hash` of the two runs. A mismatch, or a hash missing on either side, is an unresolved difference under the field `rules_hash`. It is never ignored. The confirmation also reports `rules_hash`. Tests: different `review_rules` → not confirmed, with `rules_hash` as the only unresolved field; equal rules → confirmed; a missing hash on either side → unresolved; `finalize` with a stale-rules provisional run → `unresolved`, not confirmed.
  - M2 (requirement 7, record only a review that happened): done. `run_batch` calls `keep_record` only after `review_video` has produced a review in this run. A skipped, already-current video is not recorded. Each `record.md` line now reads ``- video `<id>`, verdict `<verdict>`: review.md SHA-256 `<hash>` …``. `check_record_dir` raises `ReviewError` when `record.md` already names a different video id. `run_batch` runs that check before any model call, and `keep_record` runs it again. The `--record-dir` help text says this. Tests: two videos, one already current, run with `limit=1` and `record_dir`; `record.md` has exactly one line, for the video that ran, and the kept `review.md` is that video's. A record folder that names another video fails with no model call. `keep_record` refuses a folder that belongs to another video.
  - M3 (real wiring end to end): done. New class `Wiring` goes through `review_video`, `run_batch` and `main` with a fake client. No test calls `og.apply`. The contradiction checker that the code builds is patched to the synthetic one, so no model is called. The class covers these cases:
    - An unresolved stored result is skipped without `--new-pair` (review_video, run_batch and main make no model call, and `review.md` stays byte-identical).
    - `main --new-pair` produces a fresh provisional run. Its `supersedes` holds the old verdict and the SHA-256 of the old `review.md`, and its delta is None.
    - A following `main --final` confirms, with verdict `pass`, and keeps `supersedes`.
    - `--new-pair` on a confirmed result changes nothing.
    - `--new-pair --final` → `SystemExit`.
    - `--record-dir` without `--limit 1`, or with `--limit 2` → `SystemExit`.
    - `record_dir` is passed through `main` and `run_batch`, and `record.md` is written.
- 2026-12-09 Fix round 3 (builder). This follows the independent re-review of `2cb6cdb..68b2b98` ("accept after fixes") and the owner's decisions Q1–Q4. The commit sits on the current branch head, which contains `68b2b98`. Only the listed items were done; the story is NOT marked accepted; L3, L4 and L5 are not decided.
  - M-1: done. New test `test_a_contradicted_claim_is_not_reused_from_a_baseline_that_did_not_contradict_it` (same checker class in both runs, c001 `flag` with a counted quote at 00:00:10, ledger entry added between the runs, provisional delta run). It asserts c001 is not reused, `coverage_basis` is `{}` and `00:00:10-00:00:11` (cap-000010) is in `gaps.pending`. Removing `and not failed` at the reuse guard makes it fail.
  - M-2 and Q3/Q4: done. `check_record_dir` raises `ReviewError` before any model call when the path is not a directory, `record.md` is unreadable or not UTF-8, `record.md` names another video, or the folder already holds a `review.md`. `keep_record` turns `OSError` and `UnicodeError` into `ReviewError`. In `run_batch`, a `keep_record` failure after the review was written counts the video as failed, skips the commit and logs `<id>: review.md written but NOT recorded or committed (<reason>); record it by hand or delete review.md to rerun`. The batch does not crash. One existing 3.3 test (`test_review_md_is_kept_and_its_hash_written_into_record_md`) called `keep_record` twice into one folder; under Q4 the second call now raises, so I changed it to assert that. No 3.1 or 3.2 test was edited.
  - Q4 help text: `--record-dir` help and the `keep_record` docstring now say each run needs a new folder.
  - Q2: done in `queue_state.release_publishable`: a non-dict item in `review.concerns` is rejected, `confirmation.unresolved` must equal `[]`, and a material concern in `gate.concerns` is rejected (`gate.concerns` must be a list). One `ReleaseForgery` test each.
  - L-3: done. A forgery test removes only `confirmation.rules_hash`; a `confirm_full` test with the hash missing on both sides reads unresolved under `rules_hash`.
  - L-1 (optional): done. `check_record_dir` (and so `keep_record`) rejects a video id with a backtick, newline or carriage return; test added.
  - Q1: no change, as decided. No code hash was added.
  - Mutation check (temporary worktree under /tmp, removed; `git worktree list` shows only the two normal worktrees). Each mutation makes a new test fail: item 1 (drop `and not failed`), 2 (not-a-directory check, unreadable `record.md`, review.md refusal, `keep_record` wrapper, run_batch log/failed block, log text), 6 (backtick check), 4 (non-dict concern with the old isinstance filter restored, `unresolved` check, gate concerns), 5 (confirmation hash made tolerant of a missing value, `confirm_full` check for both missing). Note: with the not-a-directory check removed, a file path still fails through the `record.md` read error; the test pins the "not a directory" message so that mutation is killed too. A bare removal of the non-dict check (without restoring the filter) is not distinguishable, because `.get` on a non-dict raises and release_publishable catches it.
  - Full suite: `python3 -m unittest discover tests` ran 614 tests with 2 failures: `test_validate_summaries.RealVideos` (the allowed one) and `test_weekly_sync.SecretsTest.test_workflow_scopes_key_and_forbids_claude_and_raw_check`. Correction (2026-12-14): the second is NOT pre-existing for this story. It passes at `dcd2c22` and `68b2b98` and first fails at `57f99c9`, the merge of main into this branch: main had added `.github/workflows/codeql.yml` (`dec6bbd`), and the test expects exactly 3 workflow files (it finds 4). It also fails on `origin/main`. It is not caused by the story 3.3 code.
  - Not verified: the re-review's claims about code outside the listed items; no gate was run on a real video, no model call, no release record, no 2.9 amendment.

    New class `MutationGaps` adds these direct unit tests:
    - A flag claim gets no time window.
    - A summarised-by decision with `claims: []` and `claim_hashes: {}` is rejected ("needs claims").
    - Summarised-by ranges are not applied where decisions conflict.
    - `group_ranges` allows exactly 300 s and cuts 301 s. A 300 s range is not cut even when a caption runs past its end.
    - `candidates` honours the section end.
    - Preflight is case-insensitive and raises on ledger errors.
    - `supersedes` is set only over an unresolved result on the same inputs, and only with `new_pair`.
    - `current_review(new_pair=True)` bypasses only `unresolved`.
    - `RULES_VERSION` is pinned to `owner-gate-4`.
    - `confirm_full` treats the conflicts, to_add and changed_evidence ranges as undecided.
    - A single-run gate carries `owner_decisions_needed`, and `finalize` replaces it with the pair's list.
  - L1 (requirement 3, a contradicted claim covers no caption): done. `evaluate` passes `failed_ids` (the claims the contradiction check fails) to `claim_mapping`. For such a claim the evidence rows stay on record, but `covered_words` is `{}`, the time window is empty (`passed` is false), baseline reuse is skipped, and `coverage_excluded` says why. Test: a ledgered claim has a passing quote over 00:00:10–00:00:40, and a checker reports a contradiction with verbatim evidence. `coverage_basis` and `captions_covered` are then empty, and all three captions stay inside `gaps.pending`. No 3.1 or 3.2 test encoded the old behaviour: the whole suite passed unchanged after the fix, before any new test was added.
  - L2 (optional hardening of `release_publishable`): done, as a small change. `review["concerns"]` must be a list. The `owner_decisions_needed` key must be present, as a list, in both the gate and the confirmation. For the rules check the owner chose, in this session (2026-12-09), the option "gate stores rules_version". `evaluate` writes `rules_version = RULES_VERSION`. A release then requires `gate.rules_version == owner_gate.RULES_VERSION`, a string `record.rules_hash`, and `confirmation.rules_hash == record.rules_hash`. Forgery tests (`ReleaseForgery`) cover each check:
    - `concerns` set to a string, a dict or None.
    - `owner_decisions_needed` popped from the gate, then from the confirmation.
    - An old rules version.
    - No rules version.
    - No record rules hash.
    - No rules hash anywhere.
    - A confirmation under other rules.
  - Verification: `python3 -m unittest discover tests` ran 601 tests (573 before, so 28 new). Only `test_validate_summaries.RealVideos` fails (known).
  - Mutation check: a temporary worktree at `/tmp/lane-b-mut-r2` (detached at `2cb6cdb`, with the fixed files copied in). There were 43 mutations: every fix reverted, and every path a new test pins broken. Each mutation was checked with `tests.test_gate_reachable` and `tests.test_owner_gate`. 42 were caught by a new test. One survived, and it is equivalent: putting the material-concern scan back to `review.get("concerns") or []` cannot be reached, because the new list check runs first. Two survivors from the first pass were closed by stronger tests: the 300 s single range that a caption crosses, and "no rules hash anywhere". The worktree was then removed, and `git worktree list` shows only the original two entries.
| Item | Reverted fix / broken path | First new test that failed |
|---|---|---|
| M1 | rules_hash not compared | RulesHashConfirmation (3 tests) |
| M2 | skipped video recorded again | test_a_skipped_current_video_is_not_recorded |
| M2 | id/verdict dropped from the line | test_a_skipped_current_video_is_not_recorded, test_record_dir_is_passed_through_main_and_run_batch |
| M2 | other-video check removed (keep_record / run_batch) | test_keep_record_refuses_a_folder_of_another_video / test_a_record_dir_naming_another_video_fails_before_any_model_call |
| L1 | failed_ids not passed; quote coverage kept; window kept | test_a_contradicted_ledgered_claim_covers_nothing_by_quote_or_window (each) |
| L2 | concerns list, gate list, confirmation list, rules_version, record hash, confirmation hash, gate field | ReleaseForgery (each) |
| L2 | material scan back to `or []` | survived (equivalent) |
| M3 | flag window, empty claims, conflict, 300/301 s (3 variants), section end, preflight case, preflight ledger errors | MutationGaps (each) |
| M3 | supersedes over any verdict / other inputs; new_pair bypass widened / removed; RULES_VERSION; conflicts / to_add / changed_evidence; single-run list; finalize copy | MutationGaps and Wiring (each) |
| M3 | finalize drops supersedes; run_batch / review_video / main drop new_pair; run_batch freshness ignores new_pair; main drops record_dir; CLI checks removed (2) | Wiring (each) |
  - Run against `2cb6cdb`: the new test file was run against the unchanged `2cb6cdb` scripts, in the same worktree before it was removed. Results: 16 failures and 4 errors. The M1 tests (`RulesHashConfirmation`), the M2 tests (`KeptRecordOnlyForAReview`, and the record line in `Wiring`) and the L1 test (`ContradictedClaimCoverage`) all fail there, and so do the L2 forgery tests. The other M3 wiring tests pass there, because they pin behaviour that already existed.
  - Left to the owner, not decided here: L3, L4 and L5 from the review. No gate was run on a real video, no model was called, and no release record or 2.9 amendment was written. The plain-pass rule in `queue_state.current_review` is unchanged. The new `rules_version` gate field and the new `rules_hash` confirmation field mean that a stored owner-gate review made before this commit cannot be released until a new pair is run. It already needed one, because of the source-hash change. The story is not marked accepted. An independent reviewer repeats the review.
- 2026-12-14 Owner decisions on L3, L4 and L5 (answered by the owner in this session). The labels are those of the first independent review (`dcd2c22..2cb6cdb`), whose report is not in the repo. No code was changed in this step; the story is NOT marked accepted.
  - L3 (a verdict with accepted omissions and no owner-asserted claims can never be released): **keep it blocked**. No change.
  - L4 (a ledger anchor covering part of a claim makes the whole claim owner-asserted, and the release record need not mention it): **require acknowledgement**. The release record must mark each partial claim as seen. Not yet implemented.
  - L5 (smaller points): **fix the decisions hash only**. A release record that omits `decisions_sha256` must be refused, also when there is no decisions file. Not yet implemented. The other two points stay as they are: the marker list stays configurable only through the `preflight(owner_markers=)` parameter, and the test folder name `gate-run9` stays.
- 2026-12-14 Fix round 4 (builder). Implements the 2026-12-14 owner decisions on L4 and L5 and the five Low findings from the re-review of `68b2b98..9646a37`. The commit sits on top of `9646a37`. The story is NOT marked accepted.
  - L4: `release_publishable` needs `"partial_seen": true` (exactly `true`) in the `owner_asserted` item of each partial claim. "Partial" is recomputed from the hash-bound `annotations.json` anchor, not read from the flag stored in `review.md`, using the new `owner_gate.is_partial` (also used by `validate_ledger`).
  - L5: a release record without a `decisions_sha256` key is refused; `null` is required when there is no decisions file. The other two L5 points are unchanged.
  - Findings: (1) `check_record_dir` turns `OSError`, including a permission error, into `ReviewError`; (2) `run_batch` stops after a failed record write (a failed pre-check before any model call still moves to the next video, as before); (3) the log message says to delete the video's `review.md` (path given) and rerun with a new `--record-dir`; (4) tests added for a dangling-symlink `review.md` and a video id containing `\r`; (5) the SecretsTest wording above is corrected.
  - `owner_gate.py` changed, so the gate source hash changed: a stored gate result is not reused by a delta run. `RULES_VERSION` was not bumped.
  - Verification: `python3 -m unittest discover tests` ran 620 tests (614 before) with the same 2 failures as round 3. Mutation check in a temporary worktree (removed): 9 reverted fixes, all killed by a new or updated test.
  - Not done: no gate run, no model call, no release record, no 2.9 amendment, no independent review of this round.
- 2026-12-14 Owner decisions on L3, L4 and L5, asked again and confirmed (answered by the owner in this session). No decision changed. No code was changed in this step; the story is NOT marked accepted.
  - L3: **keep blocked**.
  - L4: **keep the acknowledgement** (`"partial_seen": true` for each partial claim), implemented in `f8c9b6c`.
  - L5: **keep as is**: the decisions hash is required (implemented in `f8c9b6c`); the other two points are unchanged.
- 2026-12-14 Review patches after fix round 4 (builder, a later session). The five `patch` items under "Code Review" were already in the working tree, uncommitted; this session checked them and committed them without changing any of them. The story is NOT marked accepted.
  - Verified, all five applied: (1) failed-record message, `scripts/review_summaries.py` `run_batch`; (2) writability pre-check, `check_record_dir`; (3) `test_every_partial_claim_must_be_marked_as_seen`; (4) the 2026-12-14 line in the story ticket's Notes; (5) the `release_publishable` docstring. The statements in (4) and (5) match `owner_gate.input_hashes` and `owner_gate.is_partial`.
  - Verified by reading the code, not by running it: the reason for patch 1. With no stored `review.md`, `owner_gate.finalize` reads a final run as `unconfirmed`, and `owner_gate.apply` records no `supersedes`.
  - `python3 -m unittest discover tests` ran 622 tests with 2 failures: `test_validate_summaries.RealVideos` and `test_weekly_sync.SecretsTest` (the deferred item).
  - Mutation check in a temporary worktree (removed): the old message, the removed writability check, and one `partial_seen` covering every partial claim each made the matching test fail. With the `HEAD` test file, no test caught the `partial_seen` mutant. Patches 4 and 5 are text only and have no test.
  - Not verified: the five rejected items; who ran the code review; no gate run, no model call, no release record, no 2.9 amendment, no independent review of these patches.
- 2026-12-14 Accepted by the owner ("Accept and merge", in this session). Status set to `done`. The review patches in `dbe1b1e` had no independent review. Acceptance releases nothing: no gate run, no release record and no 2.9 amendment. Merging this branch into main adds a second failing test there, `test_validate_summaries.RealVideos` (the blocked V-Qfwjo28Zg summary from story 2.7).

## Code Review

### 2026-12-14

**Code review complete** of `9646a37..f8c9b6c` (fix round 4). 0 `decision-needed`, 5 `patch`, 1 `defer`, 5 rejected.

- [x] [Review][Patch] The failed-record message says to delete the video's `review.md`. Following it makes a rerun of `--final` read `unconfirmed`, and clears an `unresolved` block without `--new-pair` or a `supersedes` record (medium) [scripts/review_summaries.py:630]
- [x] [Review][Patch] A read-only record folder passes `check_record_dir`, so the paid review runs before the record write fails (medium) [scripts/review_summaries.py:550]
- [x] [Review][Patch] No release test has two partial claims, so one `partial_seen` covering all of them would not be caught (medium) [tests/test_gate_reachable.py:531]
- [x] [Review][Patch] The `partial_seen` and `decisions_sha256` release rules are not in the story ticket; an owner following it would write a record that is refused (low) [story-gate-reachable-confirmation-paraphrase-coverage-and-owner-release-path.md, Notes]
- [x] [Review][Patch] The docstring says `decisions_sha256` is null when there is no decisions file; it is also null when the file's `decisions` list is empty (low) [scripts/queue_state.py:98]
- [x] [Review][Defer] The full suite has a second failing test: `SecretsTest` expects 3 workflow files and finds 4 [tests/test_weekly_sync.py:684] — deferred: pre-existing, came in with the merge of main (`codeql.yml`), not this diff

Rejected:
- Batch continues after a commit failure or a folder-wide pre-check failure (low): only extra log lines and no paid call; the other case is unchanged, documented pre-check behaviour.
- Records are kept only with `--record-dir` (false): recorded design choice in the ticket Notes, unchanged by this diff.
- Omission-only verdicts can never be released (false): owner decision L3 keeps them blocked.
- `partial_seen` is not in the story text, as a code defect (false): owner decision L4; the documentation side is patch 4.
- The "no decisions file" test hand-edits the stored binding (low): test technique only, and a fix would add a new fixture path.
