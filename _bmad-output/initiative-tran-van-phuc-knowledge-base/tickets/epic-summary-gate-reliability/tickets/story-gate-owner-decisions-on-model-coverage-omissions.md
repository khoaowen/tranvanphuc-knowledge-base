---
id: 4
type: story
title: "Gate: owner decisions on model-coverage omissions, stable across provisional and final runs"
parent: epic-summary-gate-reliability
covers: [E3-R2]
after: [3]
refined: true
hitl: true
risk: high
---

# Gate: owner decisions on model-coverage omissions, stable across provisional and final runs

## Description

An omission found by the model coverage audit sets `coverage_complete` false, and no owner decision can change that: `omissions-decided.json` is reconciled only against computed caption gaps. The number of omissions the audit reports changes from run to run, and pair confirmation compares the raw sets, so whether a pair confirms depends on what the model happened to report.

This story lets the owner decide a model omission, applies the decision identically in provisional and `--final` runs, and computes coverage and pair agreement from the decided state.

## Requirements

All under E3-R2. The plan `_bmad-output/plan-3-4-owner-decides-model-coverage-omissions.md` holds the full matrix.

1. **Given** a `kind: model-omission` entry in `omissions-decided.json` with disposition `accepted-omitted`, **when** a run reports an omission wholly inside its range, **then** the omission is decided and the verdict is qualified. A gap decision never accepts a model omission.
2. **Given** every model omission in both runs is validly accepted and nothing else blocks, **when** the pair is compared, **then** it confirms, also when the two runs report different subsets.
3. **Given** either run holds an undecided model omission, **then** the pair does not confirm and the omission's range and topic are listed for the owner. It is cleared only by an owner decision, which changes the decisions hash and needs a fresh provisional and final run.
4. **Given** a `to-add` decision, **then** it blocks, reported or not, until every caption in its range is covered by passing claims under the existing coverage rules, or the owner replaces it with a dated `accepted-omitted`.
5. **Given** a decision whose transcript evidence changed, **then** it is not applied and the run fails closed. A malformed entry raises an error naming the entry.

## Boundaries

- Synthetic fixtures only; no paid or real gate run.
- No change under `videos/`, to transcripts, to V-Qfwjo28Zg artifacts or decisions, or to 2.9.
- No change to `scripts/fidelity.py` or the plain-`pass` rule in `queue_state.current_review`.
- No fix for run-to-run drift of computed caption gaps.
- No publishing or release record.

## Notes

- Decision (2026-12-16, owner): scope exception granted for this story; recorded in the initiative file, "Scope exception extension — 2026-12-16".
- Decision (2026-12-16, owner): a model omission needs its own entry whose range wholly contains it.
- Decision (2026-12-16, owner): a new omission in the final run is cleared only by an owner decision and a fresh pair (the 3.3 rule, unamended).
- Decision (2026-12-16, owner): a `to-add` blocks, reported or not, until its range is covered by passing claims or the owner replaces it with a dated `accepted-omitted`.
