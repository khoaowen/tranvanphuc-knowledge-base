---
title: 'Gate: the owner decides the omissions a pair found, without a new run'
type: feature
ticket: '17'
created: '2026-12-27'
status: built
baseline_revision: '809cb7ec9918a37675dab5f9fd8eff6dae44e1c5'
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
  - scripts/review_summaries.py
  - scripts/draft_omissions.py
  - docs/review-summaries.md
warnings: [oversized]
deferred: []
---

<intent-contract>

## Intent

**Traces:** E3-R2; story R1-R13

**Problem:** Each new omission decision changes the decisions hash, so the gate needs two new paid runs, and those can report other omissions. The list of omissions to decide never ends.

**Approach:** A final run keeps the provisional result it was compared with. A new offline command applies the owner's new `accepted-omitted` model entries to the two stored results, repeats the comparison without a model call, and stores the final result only when the pair confirms. Any other outcome is a refusal that writes nothing.

## Boundaries & Constraints

**Always:**
- Only the owner fills `disposition`, `rationale` and `date`. Drafts leave them (and `source`) blank.
- The release rules do not change. A confirmed pair and an owner-release record stay required, and a final run stays required before anything counts as final.
- Any doubt refuses: a missing, unreadable or altered stored result, an input that changed, a result that cannot be reproduced.
- A refusal leaves every file byte for byte unchanged and prints the reason.
- Synthetic fixtures only, built in the tests. No network or model calls.

**Never:**
- Change `scripts/queue_state.py`, `scripts/fidelity.py`, `scripts/scan_secrets.py`, `.github/`, `videos/`, transcripts, audit records or V-Qfwjo28Zg decisions. No new release path.
- Build the caption coverage sample (story 3.18) or the model's reason on a contradiction (story 3.19).
- Store a partly decided pair, or rewrite the stored provisional result in the offline step.
- Change or weaken an existing test assertion. `test_the_decision_changes_the_hash_and_a_fresh_pair_confirms` stays valid as written.

## I/O & Edge-Case Matrix

| ID | Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----|----------|--------------|---------------------------|----------------|
| R1 | Final run over a provisional | `review_video(final=True)` with a bound provisional `review.md` | The provisional file's exact bytes are in `review-provisional.md`; the final gate records their SHA-256 | None |
| R1 | Final run with nothing to compare | No bound provisional result | No provisional file written, no SHA-256 recorded | None |
| R2 | No model call | Client and checker that raise on any call | The step completes and confirms | None |
| R3, R10 | Different omissions in each run | Every one accepted, no other blocker | Exit 0; `review.md` holds the confirmed final result, bound to the new decisions hash, with old hash, new hash and the added entries | None |
| R3 | No decisions file at pair time | Ledger only; the owner then creates the file with acceptances | Confirms; old hash is null | None |
| R4 | Changed input | Summary, transcript, ledger, review rules or model differ from the pair's | Exit 1 naming what changed | Refused |
| R5 | Other decision changes | An old entry edited, removed or reordered; another top-level key changed; a new caption-gap entry; no new entry | Exit 1 naming the entry or key | Refused |
| R6 | Unbounded entry | A new entry shorter than its omission, or over a place no omission of the pair occurs, even when all omissions are otherwise accepted | Exit 1 naming the entry | Refused |
| R6 | Repeated quote | An omission's quote also occurs elsewhere; new entries over each place | Allowed; confirms | None |
| R7 | `to-add` | One new entry is `to-add` | Exit 1; message says a new candidate and pair are needed | Refused |
| R8 | Other blocker | Failing claim, material concern in both runs, pending caption, undecided omission, unreviewed contradiction | Exit 1 listing the blockers | Refused |
| R9 | Any refusal | Every refused row here | All files in the folder unchanged; reason on stderr | Refused |
| R9 | Altered stored result | One byte changed in `review-provisional.md`; an omission deleted from the stored final gate; the provisional file missing | Exit 1 | Refused |
| R9, D-356 | `review.md` is not the committed version | It is untracked, only staged, or differs from the version at `HEAD`; no git repository; git cannot be run | Exit 1 with the reason | Refused |
| R9 | No usable pair | `review.md` absent, provisional, unconfirmed, stored before this story, or already confirmed | Exit 1 with the reason | Refused |
| R11 | Release | Confirmed by the step, no `owner-release.json`; then a full valid one | Not publishable; then publishable | Blocks |
| R12 | Draft from the pair | Omissions reported or carried in either run | One blank entry for each, unless an entry already contains it | Provisional file missing or altered: exit 1, no list |
| R13 | Earlier omissions | `--earlier <review.md>` for one or more earlier candidates | Listed on stderr for information; the JSON on stdout is unchanged | Unreadable, or another transcript: named, exit 1; entries still printed |

</intent-contract>

## Code Map

- `scripts/owner_gate.py`
  - `evaluate` (:1743): decisions touch only `model` (from `reconcile_model_omissions`), `coverage_complete`, the verdict and accepted count, `caveats`, `decisions_sha256` and `binding`. New model-omission entries change nothing in `gaps`, `mapping`, `claims`, `record` or `review_inputs_sha256`.
  - `reconcile_model_omissions` (:1062), `coverage_basis` (:279), `_contains` (:997, half-open entry over closed timestamp), `quote_locations` (:1003), `validate_decisions` (:814), `confirm_full` (:1465), `finalize` (:1529), `_caveats` (:1709), `_base_verdict` (:1672), `input_hashes` (:1655), `rules_hash` (:1194), `load_json` (:449), `sha256_json` (:88): reuse.
  - `finalize` overwrites the final gate's `verdict`, `unresolved`, `confirmation`, `owner_decisions_needed`, `pending_captions_needed`, `supersedes`, and `reported_in` in decision caveats. The provisional gate's own `supersedes` comes from `apply` and must be kept.
  - `confirm_full` says `confirmed: true` for two runs that agree on a `fail` caused by the same material concern or caption-gap conflict. The step must also require `coverage_complete` and a verdict that is not `fail`.
- `scripts/review_summaries.py`: `review_video` (:414, write at :532), `commit_review` (:537, commits only `review.md`), `gate_review_rules` (:328) and `contradiction_checker_for` (:351, builds a client, calls nothing), `main` (:655).
- `scripts/draft_omissions.py`: `_reported_omissions` (:138), `draft_model` (:151), `main` (:275).
- `tests/test_gate_model_omissions.py`: `Case`, `gap`, `model`, `omission`, `audit`, `Publication.store`, `OwnerReleaseWithModelOmission`. `tests/test_gate_reachable.py`: `OwnerRelease`. `tests/test_review_summaries.py`: fake clients.
- `scripts/queue_state.py` reads only `review.md`; no script globs a video folder's files, so a second file there is safe.

## Tasks & Acceptance

**Execution:**
- [x] `scripts/owner_gate.py` -- store a decisions snapshot in each gate; share the decision-dependent part of `evaluate` with a replay of a stored gate; add `decide_pair`, which returns the new review or raises `OwnerGateError` and never writes (R2-R10)
- [x] `scripts/review_summaries.py` -- keep the provisional result (R1); `--decide-pair VIDEO_DIR` (R2-R10); commit the provisional file with the review
- [x] `scripts/draft_omissions.py` -- draft from both stored results (R12); `--earlier` (R13)
- [x] `tests/test_gate_decide_pair.py` -- new suite: at least one test per matrix row, through the command line where a user would see the result
- [x] `tests/test_review_summaries.py`, `tests/test_draft_omissions.py`, `tests/test_gate_model_omissions.py`, `tests/test_gate_reachable.py` -- cases that fit there; no existing assertion changes
- [x] `docs/review-summaries.md` -- the command, its refusals, the kept file, `--earlier`, the order of steps; correct the sentences that say a decision always needs a fresh pair or that the final run destroys the provisional result

**Acceptance Criteria:**
- E3-R2: WHEN the new suite runs offline, the system shall pass every test.
- R5: WHEN only the check of old entries is removed, at least one R5 test shall fail.
- R6: WHEN only the containment check of new entries is removed, at least one R6 test shall fail.
- R9: WHEN the hash check of the provisional file and the replay check are both removed, the altered-result tests shall fail.
- R9, D-356: WHEN `review.md` is untracked or differs from the version committed at `HEAD`, the step shall refuse with the reason and write nothing; WHEN only this check is removed, its tests shall fail.
- E3-R2: WHEN a pair is replayed under its own decisions, the system shall reproduce both stored gates exactly.
- WHEN the full suite runs offline, the system shall pass every test.

## Implementation Notes

- The decision-dependent part of `evaluate` is now `_apply_decisions`, used by live runs and by `_replay`, so the two cannot drift apart. The output of `evaluate` gained one key, `decisions_snapshot`.
- No existing assertion changed. A first wording of a log message broke `test_a_keep_record_failure_is_failed_uncommitted_and_logged`; the message was restored and the new hint is a separate log line.
- The implementer also replayed every gate that the gate suites produce under its own decisions: 885 single gates and 231 compared finals were reproduced exactly.
- Review patches were applied in the main session, because the implementing subagent could only be continued in the background, which the workflow does not allow.
- D-351 to D-356 in `decisions/inbox.md` record the defaults taken. The owner resolved D-356 on 2026-12-27; see the Plan Change Log.

**Removed-check runs** (one check removed per scratch copy, `tests/test_gate_decide_pair.py` run in each; the unchanged control passes)

| Check removed | Failing tests |
|---|---|
| Old entries unchanged (R5) | 1 |
| Old entries all present (R5) | 2 |
| Other top-level keys unchanged (R5) | 1 |
| No new caption-gap entry (R5) | 1 |
| New entry contains an omission (R6) | 2 |
| Other places of a repeated quote allowed (R6) | 2 |
| `to-add` refused (R7) | 1 |
| Hash of the provisional file (R9) | 2 |
| Replay of the stored results (R9) | 4 |
| Hash and replay together (R9) | 8 |
| `review.md` is the committed version (R9, D-356) | 4, and 1 in `tests/test_review_summaries.py` |
| Rules hash (R4) | 1 |
| Summary, transcript, ledger hash, each alone (R4) | 1 each |
| Verdict is not `fail` (R8) | 1 |
| The comparison confirms (R8) | 1 |
| Defect caveats kept in the replay | 2 |
| Second check of the files before writing | 1 |
| Earlier provisional run read (R13) | 1 |

**High-risk check of the story** (edit the stored provisional result in a scratch copy): refused in every form tried in temporary folders: one byte changed, an omission removed, and an omission removed with the hash in `review.md` updated to match.

## Plan Change Log

- 2026-12-27, after the review pass: the owner resolved D-356 ("follow your recommendation"). `_check_committed` in `scripts/owner_gate.py` now refuses unless `review.md` is byte for byte the version committed at `HEAD`. It runs right after the stored pair is read, so every later check works on a committed result. `review-provisional.md` needs no check of its own: `review.md` holds its hash. The shared `step` helper of the new suite commits the folder first, so the older cases still reach the checks they test; no assertion changed. This addition did not get its own review pass.

## Review Triage Log

### 2026-12-27 — Review pass
- verdicts: 39 findings — high 0, medium 6, low 26, false 7, maybe-false 0
- findings (blind-hunter):
  - `[low]` `[patch]` Removing an `asserted-claim-defect` caveat from `review.md` is not detected — real; the docs claimed that only a consistent edit of every field escapes. Docs corrected; D-356 records the limit.
  - `[low]` `[patch]` Fields that decisions do not affect are compared only with themselves — same cause and fix as the row above.
  - `[low]` `[patch]` The step commits `review.md` but not `omissions-decided.json` — true of every review run; committing it is now a numbered step in the docs.
  - `[low]` `[reject]` The final result from before the step is lost if it was never committed — every run overwrites `review.md` the same way, the new result keeps both runs' content, and a guard would add logic.
  - `[low]` `[patch]` The "commit it by hand" messages leave out `review-provisional.md` — both messages now name it.
  - `[low]` `[patch]` `--provider` is described as part of the rules hash but is not — docs, help and refusal text corrected.
  - `[medium]` `[patch]` `--earlier` misses omissions that only an earlier provisional run reported — it now reads the kept provisional result beside the named file, and says "incomplete" when it cannot.
  - `[low]` `[reject]` `--earlier` is not processed when the draft itself is refused — the refusal is printed with exit 1, and the user reruns after fixing it.
  - `[low]` `[reject]` `--videos-dir` is ignored with `--decide-pair` — the option takes a folder path, and a wrong path is refused with the file name.
  - `[medium]` `[patch]` The replay tests have no defect caveat and no reviewed contradiction — both added, plus a release case.
  - `[low]` `[patch]` The docs leave out two refusals — added, each with its remedy.
  - `[low]` `[patch]` The old hash is also null for an empty `decisions` list — docs corrected.
  - `[low]` `[patch]` A leftover `review-provisional.md` is not explained — docs say how to recognise one.
  - `[low]` `[reject]` The plan's notes were empty — about this plan only; filled in now.
  - `[low]` `[patch]` The malformed-gate test checks only the exit code — it now also checks the message and that files are unchanged.
- findings (edge-case-hunter):
  - `[medium]` `[patch]` `--earlier` and an earlier provisional run — same cause as the blind-hunter row.
  - `[low]` `[reject]` `--earlier` with a refused draft — same as the blind-hunter row.
  - `[low]` `[patch]` The batch message after a failed record leaves out the provisional file — same cause as the messages row.
  - `[low]` `[reject]` A lone surrogate escape in the decisions file raises `UnicodeEncodeError` after the model calls — an owner would not write one, one in a rationale already failed before this change when the result is written, and the fix adds a guard.
- findings (verification-gap):
  - `[medium]` `[patch]` No replay test holds a defect on an owner-asserted claim — added to the replay table and to a confirmed pair.
  - `[medium]` `[patch]` No test decides and releases a pair with a reviewed contradiction — added, reported by the provisional run only.
  - `[low]` `[patch]` The "runs disagree" and caption-gap refusal lines are unchecked — two tests added.
  - `[low]` `[patch]` No test checks that the command line commits by default — added.
- findings (intent-alignment):
  - `[false]` `[reject]` Earlier omissions are listed only with `--earlier` — R13 applies when they are given, and no script knows where earlier candidates are stored (D-355).
  - `[medium]` `[patch]` An earlier pair is read on one side only — same cause as the blind-hunter row.
  - `[false]` `[reject]` R6 is wider than its wording — deliberate; R3 needs it for repeated quotes (D-353).
  - `[low]` `[reject]` An omission over 300 seconds cannot be decided — existing rule of story 3.4, documented and named by the draft command.
  - `[false]` `[reject]` R4 also refuses another model or retry limit — they are part of the gate rules.
  - `[false]` `[reject]` The provisional file keeps the old decisions hash — it is the evidence of what was compared.
  - `[low]` `[reject]` The default client built by `main` is not exercised for this command — its constructor only stores its arguments.
  - `[low]` `[patch]` One refusal loop checks only the exit code — same as the malformed-gate row.
  - `[false]` `[reject]` The "no release" checks see an old blocked verdict — they prove the end result the story asks for.
  - `[low]` `[patch]` A `to-add` already in the pair's file has no direct test — added.
  - `[low]` `[patch]` Committing is not tested through `main` — same as the verification-gap row.
  - `[false]` `[reject]` A result with no owner-asserted claim cannot be released — older release rule that this story must not change.
  - `[low]` `[reject]` No removed-check results recorded — about this plan only; recorded above.
  - `[low]` `[reject]` The high-risk check is not recorded — about this plan only; recorded above.
  - `[low]` `[patch]` An edited provisional result with its hash updated is tested only with a file that is not JSON — test added; the replay check refuses it.
  - `[false]` `[reject]` Most new cases are in a new test file — the named files also have cases; placement changes no behaviour.

## Design Notes

- **Kept file:** `review-provisional.md` beside `review.md`, exact bytes, written just before the final `review.md` and only when the final gate has a `confirmation`. The final gate records `provisional_sha256`. A leftover file from an older pair is harmless: the step starts from `review.md`.
- **Snapshot:** the gate stores `decisions_snapshot`: `{"entries": [{"id", "sha256"}, ...], "rest_sha256"}`, hashing each raw entry and the other top-level keys with `sha256_json`. No file counts as `{}`. The new file must hold the old entries, same hashes and order, once the added ones are taken out; new entries may sit anywhere.
- **Order in `decide_pair`:** stored pair and its hash -> `review.md` is the version committed at `HEAD` (D-356) -> rules -> inputs -> decisions file and snapshot -> replay under the old entries -> `to-add` and other new kinds -> containment -> apply, `finalize`, check. The first failure raises.
- **Replay:** one function recomputes a stored gate under a list of decisions. Under the old entries it must equal the stored gate (compare after a JSON round trip), for the provisional and, through `finalize`, for the final. The top-level `verdict`, `claims`, `coverage_complete`, `omissions` and `concerns` of each review must equal its gate's. This catches hand edits and any drift from `evaluate`. Pass the stored `model_omissions_open` as `carried`, so `after_resolution` survives. Stored results are otherwise trusted as committed (D3): a committed, consistent edit of every field of the final result is not detectable, and git records it.
- **Containment (R6):** an entry is allowed when it contains, for some omission either run reported or carries, its timestamp or any other place its quote occurs. The gate needs entries at all those places (`ambiguous-location`), and the draft already offers them.
- **Stored on success (R10):** `owner_gate.decided_after_pair`: `decisions_sha256_before`, `decisions_sha256_after`, `added` (the full raw entries), `final_review_sha256` (the final result as it was before the step). Top-level `verdict` and `coverage_complete` follow the gate.
- **All or nothing:** a pair that would still not confirm is refused, so the owner can add entries and run the step again on the same pair.
- **Command:** `./review-summaries --decide-pair videos/<dir>` with the same `--model` and `--max-retries` as the runs, since they are part of the rules hash (the provider is not); the refusal message says so. It rejects `--final`, `--new-pair`, `--limit` and `--record-dir`. It commits like a normal review unless `--no-commit`. Before writing, check again that the inputs did not change.
- **Rules version:** stays `owner-gate-8`. The rules hash already covers this module's code, so older pairs are refused.

## Verification

**Commands:**
- `python3 -m unittest discover -s tests -p 'test_gate_*.py'`, then `test_owner_gate.py`, `test_review_summaries.py`, `test_draft_omissions.py` the same way -- expected: all pass
- `python3 -m unittest discover -s tests` -- expected: all pass (898 at the baseline). Run it as independent `-p` parts, at most 4 at once; together they must cover every `tests/test_*.py`
- `git status --short videos/ .github/ scripts/scan_secrets.py scripts/fidelity.py scripts/queue_state.py` -- expected: empty
- `python3 scripts/lint_decisions.py decisions/inbox.md --base origin/main` -- expected: clean

**Manual checks:**
- In a scratch copy outside the repository, remove one check at a time (snapshot, containment, `to-add`, provisional hash, replay, rules hash, each input hash, the verdict check) and record which tests fail.
- In a scratch copy, edit the stored provisional result and confirm that the step does not confirm.

## Auto Run Result

Status: built

**Summary.** A final run now keeps the provisional result it was compared with, in `review-provisional.md`. After the owner adds `accepted-omitted` entries for the omissions the pair found, `./review-summaries --decide-pair videos/<dir>` applies them to the two stored results and compares them again, with no model call. It stores the final result only when the pair confirms; anything else is refused with the reasons and writes nothing. `draft_omissions.py` drafts from both stored results and lists earlier candidates' omissions with `--earlier`. The release rules are unchanged. Merging needs owner review.

**Files changed**
- `scripts/owner_gate.py`: decisions snapshot in each gate, `_apply_decisions` shared by runs and replays, `decide_pair`.
- `scripts/review_summaries.py`: keeps and commits the provisional result; the `--decide-pair` command.
- `scripts/draft_omissions.py`: drafts from the pair; `--earlier`.
- `tests/test_gate_decide_pair.py`: new suite, 60 tests, in temporary git repositories.
- `tests/test_review_summaries.py`, `tests/test_draft_omissions.py`, `tests/test_gate_model_omissions.py`, `tests/test_gate_reachable.py`: added cases only.
- `docs/review-summaries.md`: new section, "Deciding the omissions a pair found, without a new run".
- `decisions/inbox.md`: D-351 to D-356.

**Review.** Thorough, four lenses, 39 findings: 0 high, 6 medium, 26 low, 7 false. Patched: 22 findings (6 medium, 16 low). By entry, 3 were medium: the incomplete `--earlier` list and two missing test cases. Deferred: none. Rejected: 17, each with its reason in the triage log.

**Follow-up review recommended:** false. Three medium entries were patched, but two only added tests, which passed on the unchanged gate code, and the third affects information on stderr. No specific unverified risk remains to name.

**Verification**
- Full suite, in five parts after the D-356 change: 972 tests, all pass, none skipped (898 at the baseline).
- Removed-check runs: 20 cases, each with at least one failing test; the unchanged control passes.
- `lint_decisions.py --base origin/main`: no errors; 11 warnings about older entries, against the local copy of `origin/main`.
- `videos/`, `.github/`, `scripts/scan_secrets.py`, `scripts/fidelity.py` and `scripts/queue_state.py` are unchanged.
- No real gate run and no model call. The `./review-summaries` shell wrapper itself was not run; the tests call its Python entry point.

**Residual risks**
- Results stored before this change have no kept provisional result and other gate code, so they need one more fresh paid pair before the step can be used.
- Starting a normal run after adding decisions, instead of `--decide-pair`, begins a new paid provisional run and replaces the final result. The docs warn about it; nothing blocks it.
- A hand edit of `review.md` that is not committed is refused. One that someone commits is not always detected; git history shows it (D-356, resolved).
- An omission that neither run reported stays unseen until story 3.18 adds the caption sample.
