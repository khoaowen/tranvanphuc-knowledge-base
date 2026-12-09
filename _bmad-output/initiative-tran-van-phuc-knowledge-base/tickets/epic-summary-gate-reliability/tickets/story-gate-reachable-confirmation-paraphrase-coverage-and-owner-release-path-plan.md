---
title: 'Gate: reachable strict confirmation, paraphrase coverage, and an owner-release path to publishable'
type: 'feature'
ticket: '3'
created: '2026-12-08'
status: 'in-review'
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
