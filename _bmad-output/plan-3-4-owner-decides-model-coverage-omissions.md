---
title: 'Gate: owner decisions on model-coverage omissions, stable across provisional and final runs'
type: feature
ticket: ''
created: '2026-12-16'
status: built
baseline_revision: 'ac2d39893d304a64191d77b50247909797872786'
route: full
route_source: auto
risk: high
review: quick
review_source: pinned
lenses_ran: [quick]
review_loop_iteration: 1
context:
  - '_bmad-output/initiative-tran-van-phuc-knowledge-base/tickets/epic-summary-gate-reliability/epic-summary-gate-reliability.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Traces:** E3-R2

**Problem:** An omission found by the model coverage audit sets `coverage_complete` false and no owner decision can change that: `omissions-decided.json` is reconciled only against computed caption gaps. Gate runs 1–9 for V-Qfwjo28Zg found 2, 3, 9, 6, 8, 3, 8, 0, 4 omissions, and `confirm_full` compares the raw sets, so whether a pair confirms also depends on what the model happened to report in each run.

**Approach:** Let the owner record a dated, reasoned `to-add` or `accepted-omitted` decision for a model omission, apply it identically in provisional and `--final` runs, and compute coverage and pair agreement from the decided state. Success signal: on synthetic fixtures, two runs that report different subsets of the same accepted omissions confirm as one qualified result, and an undecided or `to-add` omission in either run does not.

## Boundaries & Constraints

**Always:** Only the owner decides; code never fills in a disposition, reason or date. Raw model omissions stay in `review.md` unmodified. An accepted model omission makes the verdict qualified. Decisions stay bound to transcript evidence hashes; changed evidence is not applied. A final run reuses nothing.

**Owner decisions (2026-12-16):**
1. Scope exception granted for 3.4: `scripts/owner_gate.py`, `scripts/draft_omissions.py`, their tests and `docs/review-summaries.md`, synthetic fixtures only; recorded dated in the initiative file.
2. A model omission needs its own entry (`kind: model-omission`) whose range wholly contains it. Gap decisions never accept a model omission.
3. A new omission in the final run is cleared only by an owner decision, which changes the decisions hash and requires a fresh provisional + final pair (the 3.3 rule, unamended).
4. A `to-add` blocks, reported or not, until every caption in its range is covered by passing claims under the existing coverage rules, or the owner replaces it with a dated `accepted-omitted`.

**Never:** No paid or real gate run. No change under `videos/`, to transcripts, or to V-Qfwjo28Zg artifacts, decisions or 2.9. No change to `scripts/fidelity.py` or the plain-`pass` rule in `queue_state.current_review`. No fix for run-to-run drift of computed caption gaps (separate problem). No publishing or release record.

## I/O & Edge-Case Matrix

| ID | Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----|----------|---------------|----------------------------|----------------|
| E3-R2 | Accepted, re-reported | Same omission in both runs, range shifted but still inside the decision | Decided in both; pair confirms; qualified verdict | None |
| E3-R2 | Accepted, not re-reported | Reported in provisional only | No disagreement; decision stays recorded as not seen in the final | None |
| E3-R2 | To-add | Live `to-add` decision, model reports it | Coverage incomplete; listed as to-add | Run fails closed |
| E3-R2 | To-add, silent run | Live `to-add`, range not covered, model reports nothing | Coverage incomplete | Run fails closed |
| E3-R2 | To-add, done | Live `to-add`, every caption in range covered by passing claims | No longer blocks; shown as resolved | None |
| E3-R2 | Gap decision only | Omission inside an `accepted-omitted` gap range, no `model-omission` entry | Undecided | Run fails closed |
| E3-R2 | New in final | Final reports an omission with no decision | Not confirmed; listed for the owner | Fresh pair after the decision |
| E3-R2 | Partial overlap | Omission extends beyond the decided range | Undecided | Run fails closed |
| E3-R2 | Stale evidence | Decided segment hashes differ | Decision not applied; listed as changed evidence | Run fails closed |
| E3-R2 | Malformed | Missing reason, bad date, disposition other than the two | No decision applied | `OwnerGateError` naming the entry |

</frozen-after-approval>

## Code Map

- `scripts/owner_gate.py` -- `validate_decisions` (~730): entry validation, reuse for the new entries. `reconcile` (~815): gap matching; model-omission entries must not leak into it, and gap entries must not accept model omissions. `evaluate` (~1332): `coverage_complete = model_audit["coverage_complete"] and segment_complete` is the line that makes model omissions undecidable. `_undecided` (~1025) and `confirm_full` (~1085, `model_omissions` compare ~1116): pair agreement. `qualified_verdict` (~1276), `_caveats` (~1303). `RULES_VERSION` (~41): bump, gate semantics change.
- `scripts/review_summaries.py` -- ~481-528: coverage audit and `owner_gate.apply` call; already passes raw omissions `{topic, quote, timestamp}`. Expected unchanged.
- `scripts/draft_omissions.py` -- `draft` refuses to touch an existing decisions file; needs a way to print blank model-omission entries for the owner to paste.
- `scripts/queue_state.py` -- `release_publishable` needs gate and review `coverage_complete` true plus a `QUALIFIED` verdict and current `RULES_VERSION`; reuse the existing "N accepted omissions" wording so it needs no change.
- `tests/test_gate_reachable.py` -- `Base.run_gate`, `Confirmation.pair`, `OwnerRelease` fixtures to reuse. Suite today: 625 tests, all pass.
- `parse_range` treats a single timestamp (`04:13:19`) as a one-second range.

## Tasks & Acceptance

**Execution:**
- [x] `_bmad-output/initiative-tran-van-phuc-knowledge-base/` -- add story 3.4 (story file + `tickets.toml` entry, after 3.3) and record the scope exception (owner decision 1) -- the epic requires both before code.
- [x] `tests/test_gate_model_omissions.py` -- failing synthetic tests for every matrix row, plus owner decisions 2–4.
- [x] `scripts/owner_gate.py` -- tracer: validate a model-omission decision and let one accepted omission make a final run qualified.
- [x] `scripts/owner_gate.py` -- widen: to-add, stale evidence, partial overlap, report/caveats, pair comparison on decided state, rules version bump.
- [x] `scripts/draft_omissions.py` -- emit blank entries for undecided model omissions from a stored review, never overwriting decisions.
- [x] `docs/review-summaries.md` -- how the owner records and reads these decisions.

**Acceptance Criteria:**
- E3-R2: WHEN every model omission in both runs is validly `accepted-omitted` and nothing else blocks, the system shall confirm the pair with a `pass with … accepted omission(s)` verdict.
- E3-R2: WHEN either run holds an undecided model omission, the system shall not confirm the pair and shall list that omission's range and topic for the owner.
- E3-R2: WHEN the report shows a model-omission decision, the system shall show its disposition, reason, date and which run reported it.
- E3-R2: WHEN no model-omission decision exists, the system shall fail on any model omission as it does today.
- E3-R2: WHEN a result has a plain `pass` path, the system shall not make it publishable through an accepted model omission without the existing owner-release record.

## Design Notes

Keep one decisions file: it is already hashed into the pair binding and the release record, so a second sidecar would duplicate both. A decision is matched to an omission by time containment, never by comparing topic or quote wording, which the model rephrases between runs.

The omission's `timestamp` alone does not locate it: `review_summaries.parse_coverage_audit` resolves the quote to its first substring match in the transcript. `owner_gate` must find every place the quote occurs (same normalisation as `fidelity.resolve_quote`, without editing that file) and accept the omission only if each occurrence is wholly inside a current `accepted-omitted` model decision; otherwise it stays open (`ambiguous-location` when the reported timestamp is contained but another occurrence is not) and the owner sees the other locations. The docs must say so.

An open omission persists. Once a run reports one, later runs on the same summary and transcript SHA-256 (whatever the decisions or ledger hash, including `--new-pair` and pairs after an unrelated decision) carry it and re-evaluate it with the same function, against the current decisions, as if reported. It is dropped only when current decisions accept it, or it was open only because of a `to-add` that is now resolved. A carried item that is still open is part of that run's own `model_omissions_needed`, `coverage_complete` and verdict, provisional runs included.

A `to-add` caption counts as covered only if it is covered both by `coverage_basis` over the full mapping (which refuses time-window coverage for a caption some verified quote holds in part) and by `coverage_basis` over the passing claims' rows.

A `RULES_VERSION` bump means no stored result (including run 9) is reusable or releasable under the new code.

## Implementation Notes

- Loop 2 starts from the iteration-0 patch. Open omissions are stored per run as `owner_gate.model_omissions_open` and read back from the stored `review.md`; `owner_gate.quote_locations` does the all-occurrences lookup.
- A result stored before this story has no open list: every omission it reported is carried as open.
- A carried omission now makes both runs `fail` themselves, so a silent `--new-pair` reads `fail` and not confirmed (iteration 0 read `unresolved` through a `model_omissions_carried` difference, which is gone).
- Verified: 685 tests pass (625 + 60), plus a synthetic provisional / `--final` / draft / decide / fresh-pair run through `review_summaries.main` with a fake client.

## Plan Change Log

### 2026-12-16 -- loop 1 (bad_plan)

- Trigger: review found an undecided omission dropped when any decision changed the decisions hash, carried items never re-evaluated (blocking a resolved `to-add`) and missing from a provisional run's own result, an omission auto-accepted through a repeated quote, and a `to-add` resolving on a caption the full coverage rules call uncovered.
- Amended: Design Notes (quote-occurrence check, persistence and re-evaluation of open omissions, `to-add` coverage basis). Code and tests reverted for re-derivation.
- Known-bad state avoided: a pair confirming while an omission the owner never decided exists, and a resolved `to-add` blocking forever.
- KEEP: the previous implementation is saved as a patch at /tmp/claude-1001/-home-openclaw--openclaw-workspace-projects-tranvanphuc-knowledge/4ade6f17-3968-4c81-b2dc-410167f496ed/scratchpad/impl-3-4-iter0.patch and applies to the baseline with `git apply`. Start from it and change only what the amended Design Notes require, adding a failing test for each of the five triggers. Keep: `kind: model-omission` validation, the separation from gap decisions, `owner-gate-5`, accepted count as merged union of accepted ranges, `reported-after-to-add`, pair report with `reported_in`, `--model-omissions` print-only draft helper, the docs section, and all 46 tests. The initiative, ticket and story files are already done and were not reverted.

## Review Triage Log

- high, bad_plan -- carried omission dropped on unrelated decision: `_carried_omissions` returned `[]` whenever any of the four input hashes differed, so an undecided Y vanished once the owner decided X and the audit stayed silent on Y.
- medium, bad_plan -- resolved `to-add` blocked by carried item: carried items were re-added without evaluation against current decisions, so `confirm_full` read unresolved after the range was fully covered.
- high, bad_plan -- `to-add` resolves on uncovered caption: filtering the mapping to pass rows removed a flag claim's partial quote, which is what makes `coverage_basis` refuse time-window coverage for that caption.
- high, bad_plan -- auto-accept through repeated quote: confirmed by the implementer's reproduction; the timestamp is the first match of the quote and containment used only that.
- medium, bad_plan -- provisional run omits carried items: `model_omissions_carried` was attached after `evaluate`, so a provisional run could read `provisional pass with ...` and list nothing while the pair was bound to fail.

- high, patch -- (pass 2) carried omission dropped under a new covered `to-add`: `resolved_since` was true for any stored status other than `reported-after-to-add`, including `undecided`.
- medium, patch -- (pass 2) omission reported after resolution dropped after a status flip: the after-resolution fact lived only in `status`, which `keep()` overwrote with `to-add` for one unresolved run.
- low, patch -- (pass 2) docs ordering: `draft()` refuses when the decisions file exists, and the new docs told the owner to create it before drafting gap entries.

## Verification

**Commands:**
- `python3 -B -m unittest discover tests` -- expected: all pass; no network or model calls.
- `git status --short -- videos/ '_bmad-output/**/audit/V-Qfwjo28Zg/'` -- expected: empty.
