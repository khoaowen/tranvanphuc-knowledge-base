---
epic: epic-summary-gate-reliability
date: 2026-12-18
verdict: accepted-with-open-items
criteria: declared
headless: false
---

# Retrospective: Summary gate reliability

## Epic summary

Epic file: [epic-summary-gate-reliability.md](epic-summary-gate-reliability.md). Requirements E3-R1 and E3-R2, with a `Done when` and the owner amendments of 2026-11-28 and 2026-12-08 in Notes.

| Ticket | Handle | status / state |
| --- | --- | --- |
| 3.1 | Gate honours owner-asserted annotations and decided omissions | done / done |
| 3.2 | Gate fix round, third-review findings E1-E6 | done / done |
| 3.3 | Reachable strict confirmation, paraphrase coverage, owner-release path | done / done |
| 3.4 | Owner decisions on model-coverage omissions | done / done |
| 3.5 | Owner caption-gap decisions hold under quote drift | **built** / review |

`pending_tickets` is empty: 3.5 is at `built`, which counts as finished by the build but not yet called done. It is the only ticket not at `done`.

**Ranges** (all baselines are on `HEAD`'s history; order oldest first; the last range is inferred, ending at `6364f7c`):

- 3.1: `2866b57e..dd911914`, 15 commits, 78 files
- 3.2: `dd911914..dcd2c22`, 12 commits, 22 files
- 3.3: `dcd2c22..35a3626~1`, 27 commits, 7 merges (6 measured), 37 files
- 3.4: `35a3626~1..67bd787`, 8 commits, 2 merges, 24 files. 3.4's plan records no `baseline_revision`, so this range is inferred from the commit subjects and the 3.5 baseline.
- 3.5: `67bd787..6364f7c`, 1 commit, 9 files

**Trace** (`tickets.py trace`): no uncovered IDs, no dangling covers, no OKRs or invariants declared. `plan_coverage` reports E3-R1 and E3-R2 missing from the plans of 3.1, 3.2 and 3.3 (3.3 flagged `legacy_done`). 3.4 has no entry because its plan is a stub (see F2). 3.5's plan restates its IDs.

**Evidence inventory.** Read: the epic file, `tickets.toml`, the 3.5 story and plan in full, the 3.4 plan (a stub), the trace, `git_evidence.py` for each range, and the test runs. Not read in full: the 3.1, 3.2 and 3.3 stories and plans (about 450 lines of plans). Missing: session logs, a previous retrospective (epic 2 has none), and run folders (none exist in this epic folder).

## Findings

**F1: Pair confirmation agrees when both runs leave the same caption pending (medium, defer).**
Source: [3.5 plan, Review Triage Log](tickets/story-gate-owner-caption-gap-decisions-hold-when-a-run-maps-eviden-plan.md) and Implementation Notes. Two runs that both leave one caption pending read `confirmed: true` on a shared `fail`. Rule 3.3's `confirm_full` is unchanged from main, and a stricter version broke 9 tests outside AD-1/AD-2. The result stays a `fail` with incomplete coverage, so it cannot publish. The matrix row for R4 is met only for the "uncovered in one run, covered in the other" case. This touches E3-R2's "confirmed by one full run" and needs an owner decision.

**F2: 3.4's plan is a five-line stub (low, accept with note).**
Source: [3.4 plan](tickets/story-gate-owner-decisions-on-model-coverage-omissions-plan.md). It has frontmatter only, with no intent block, verification or review log. The design lives in the architecture document ([arch-epic-summary-gate-reliability.md](arch-epic-summary-gate-reliability/arch-epic-summary-gate-reliability.md)) and in `_bmad-output/plan-3-4-owner-decides-model-coverage-omissions.md` (128 lines, added in commit range 3.4). The story file carries the requirements. I could not check 3.4's review history from its own plan.

**F3: Plans 3.1, 3.2 and 3.3 do not restate E3-R1/E3-R2 (low, accept).**
Source: trace `plan_coverage`. The coverage gap is a traceability gap, not a behavior gap.

**F4: 3.5 changes 3.4's `to-add` rule, with a known limit (low, accept).**
Source: [epic Notes, 2026-12-16](epic-summary-gate-reliability.md) and 3.5 Design Notes. A model-omission `to-add` now stops blocking only after the summary hash changes. Any byte change to the summary, even an unrelated one, returns a `to-add` to the coverage rule. The owner decided this on 2026-12-16. Plan lists each changed 3.4-era assertion in Implementation Notes, so nothing was silently weakened.

**F5: `owner_gate.py` is now a 1,789-line module (low, defer).**
Source: `scripts/owner_gate.py` at `HEAD`, with churn from each range (net +1,184 in 3.1, +119 in 3.2, +234 in 3.3, +216 in 3.4, +36 in 3.5). One module holds validation, reconciliation, pair confirmation and queue-state output. `tests/test_owner_gate.py` is 2,314 lines. No ticket asked for a split, and the plans deliberately kept the changes inside it (3.5 "Never" list). Worth a refactor ticket if the gate grows again.

**F6: Range attribution is noisy for 3.1-3.3 (info).**
Source: `git_evidence.py` output. The 3.1 range includes `_bmad/scripts/config_utils.py`, `setup.py` and `knowledge.py` churn from a BMad refresh. The 3.2 range includes a 412,863-line audit artifact (`gate-run8/review.md`). I counted gate files only when judging growth.

**F7: 3.5 got a `quick` review only (medium, defer).**
Source: 3.5 plan frontmatter (`review: quick`, `lenses_ran: [quick]`, `risk: high`). The plan's own revert checks cover R2, R3, R4, R9 and R20 and the review log shows three triaged findings (one defer, two patches). I did not run the `bmad-review` code lenses over the epic diff, so the cross-ticket boundaries in `owner_gate.py` were not independently reviewed here. Scope narrowed.

## Behavior verification

Exercised offline on `HEAD` (`6364f7c`, working tree clean):

- `python3 -m unittest discover -s tests -p 'test_gate_quote_drift.py'`: 32 tests, OK.
- `python3 -m unittest discover -s tests`: 731 tests, OK (148.7 s). This matches the 731 the 3.5 plan reports (687 before, plus 44).
- `git diff --stat 67bd787 HEAD` over `videos`, `scripts/fidelity.py`, `scripts/queue_state.py` and `scripts/review_summaries.py`: empty. The 3.5 boundary held.
- `RULES_VERSION = "owner-gate-6"` at `scripts/owner_gate.py:41`, as planned.

Not exercised: a real or paid gate run, a 2.9 rerun, or the R19 documentation read, which the story assigns to the owner.

## Previous-retro follow-through

There is no previous retrospective file: the epic before this one (`epic-summary-source-audit`) has none, and epic 1 has none either. So there was nothing to follow through on. This is a missing file, not a list of settled items.

## Action items

1. **Owner decision on F1.** Decide whether two runs that leave the same caption pending may still read `confirmed: true`. Owner: owner, via Sofia (`bmad-agent-po`). Proposed work, not applied: a story that tightens `confirm_full` and updates the 9 affected tests.
2. **Run the full code-review lenses on 3.5 if the owner wants more than the quick pass** (F7). Owner: owner, then Amelia (`bmad-agent-dev`). Proposed, not applied.
3. **Close 3.5 as done and the epic** after the owner's confirmation. Owner: Sofia. This retrospective writes no status.
4. **Spec reconciliation, proposed:** none required. The two owner amendments of 2026-11-28 and 2026-12-08 already sit in the epic Notes. The literal `Done when` sentence "A qualified result cannot authorize release" still reads as in the original, with the 3.3 release path as the amended exception. Sofia may add a pointer from that sentence to the amendment.
5. **Optional:** a refactor ticket for `owner_gate.py` (F5), and a plan for 3.4 that points to its design documents (F2). Owner: Sofia.

## Decision records

No decision passed the test. The hard-to-reverse choices (AD-1, AD-2, AD-3 and the 2026-12-16 owner decisions) already sit in the architecture document and the epic Notes, so I propose no new `adr-*.md` file.

## Acceptance verdict

**accepted-with-open-items**, criteria **declared**.

- `Done when`, first bullet: met. The tickets' acceptance checks (the named suites, 731 tests passing) establish evidence labels (3.1), reproducible coverage and omission dispositions (3.1, 3.4, 3.5), and pair confirmation on synthetic fixtures (3.3, 3.5).
- `Done when`, second bullet: met as amended. A qualified result can become publishable only through the dated, hash-bound owner release record of 3.3 (epic Notes, 2026-12-08). No other path authorizes release, and no 2.9 rerun was needed.
- E3-R1: covered by 3.1 to 3.3. E3-R2: covered by 3.1 to 3.5. Trace shows no uncovered IDs.
- Open items: F1 (deferred, owner decision), F7 (deferred). F2 to F6 are accepted or informational.
- 3.5 is at `built` and still has to be marked done. The machine verdict is not `rejected` because every ticket is finished by the build.

## Open questions

- Should the owner tighten pair confirmation so a shared pending caption cannot confirm (F1)?
- Is the `quick` review of 3.5 enough for a `high` risk gate change (F7)?

## Assumptions

None. This was an interactive run, but no going-in concerns were offered, so none weighted the analysis.
