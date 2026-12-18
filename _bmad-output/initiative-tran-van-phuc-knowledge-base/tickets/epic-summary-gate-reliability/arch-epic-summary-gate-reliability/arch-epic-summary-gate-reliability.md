---
title: "Caption-gap decisions under quote drift (story 3.5)"
template: arch-epic
label: "Epic Technical Design"
version: 1.1.0
category: delivery
status: final
created: "2026-12-16"
updated: "2026-12-16"
sources:
  - ../epic-summary-gate-reliability.md
  - ../tickets/tickets.toml
  - ../tickets/story-gate-owner-decisions-on-model-coverage-omissions.md
  - ../../../../plan-3-4-owner-decides-model-coverage-omissions.md
  - ../../../initiative-tran-van-phuc-knowledge-base.md
  - ../../../audit/V-Qfwjo28Zg/regenerated-2.9i/gate-run8/record.md
  - ../../../audit/V-Qfwjo28Zg/regenerated-2.9i/gate-run8/review.md
  - ../../../audit/V-Qfwjo28Zg/regenerated-2.9j/gate-run9/record.md
  - ../../../audit/V-Qfwjo28Zg/regenerated-2.9j/gate-run9/review.md
  - ../../../audit/V-Qfwjo28Zg/regenerated-2.9j/omissions-decided.json
  - ../../../../../scripts/owner_gate.py
  - ../../../../../scripts/draft_omissions.py
  - ../../../../../scripts/review_summaries.py
  - ../../../../../scripts/queue_state.py
---

# Caption-gap decisions under quote drift (story 3.5)

## Table of Contents

- [Context and inherited spine](#context-and-inherited-spine): the question, what binds it
- [Codebase grounding](#codebase-grounding): verified cause, the 41 gaps, two further defects
- [Story seam contracts](#story-seam-contracts): the three options compared, scope-exception files
- [Data schema and migrations](#data-schema-and-migrations): decision entries, the existing 63
- [Component and state flows](#component-and-state-flows): how a caption is settled under option 2
- [AI and probabilistic boundaries](#ai-and-probabilistic-boundaries): what the model may and may not move
- [Invariants and decisions](#invariants-and-decisions): AD-1 to AD-3
- [Spine impact and deferred](#spine-impact-and-deferred): what is left to the build
- [Open questions](#open-questions): one, for 3.5 refinement

## Context and inherited spine

Question: how does an owner's caption-gap decision keep holding when a later run over the same transcript picks different evidence quotes?

**Decided (owner, 2026-12-16):**

1. **Option 2**: a new owner decision bound to the summary and to the captions the owner reviewed, plus the two fixes every option needs (AD-1, AD-2).
2. **The `to-add` fix (AD-1) is part of 3.5**, not a story of its own.
3. **The 63 existing ranges stay as they are** for V-Qfwjo28Zg, including the captions that were covered when they were drawn. The 260 captions accepted that way between runs 8 and 9 are recorded under [Drift runs both ways](#drift-runs-both-ways) and are not reopened.

These are design decisions. They are not a scope exception: nothing here is authorized for implementation.

Standalone for this story; there is no parent `arch-spine`. Binding inputs:

- [Epic](../epic-summary-gate-reliability.md): reproducible coverage (E3-R2), owner assertions kept distinct (E3-R1).
- [Story 3.4](../tickets/story-gate-owner-decisions-on-model-coverage-omissions.md): model-omission decisions, already on `main` (`35a3626`). It explicitly excludes this drift.
- [Initiative Boundaries](../../../initiative-tran-van-phuc-knowledge-base.md#boundaries): review tooling changes need a dated scope exception per story. None exists for 3.5.

Operational boundary: synthetic fixtures only. No gate run, no change to real artifacts or decisions.

## Codebase grounding

### How a caption becomes a gap

`owner_gate.coverage_basis` counts a caption as covered when verified quotes hold all its words, or when it lies in the first 60 s of a passed claim's evidence span and no quote touches it in part. `computed_gaps` is everything else. `reconcile` then subtracts decided time ranges from the gaps. So a decision only matters where the current run's quotes happen to leave a gap.

### The cause, reproduced

The record's explanation is correct. Checked offline on the two stored `review.md` files and the committed decisions, using the functions on `main`:

| Check | Result |
|---|---|
| Recompute run 9's covered captions and gaps from its stored mapping | Identical to the stored values |
| Reconcile run 9's gaps against the 63 decisions | The same 61 pending ranges (70 captions) |
| State of those 70 captions in run 8 | All 70 fully covered by quotes, so none was a gap when the ranges were drawn |
| Claim text, run 8 vs run 9 (IDs shifted after c089) | 588 of 589 claims identical |
| Run 9 with only c046's quote replaced by its run 8 quote | 61 pending falls to 20 |
| Run 9 with the quotes of all 14 claims that held the 70 replaced | 61 pending falls to **0** |

Run 8 ran on pre-3.3 code (`a90a789`, no time-window coverage), so the two runs also differ in rules. That is not the cause: time-window coverage only adds coverage, and the last row accounts for all 61.

### The 41 gaps at 00:38:04–00:40:17

One claim, one quote. c046 is a single sentence, passed in both runs, with identical text:

> Nó có vẻ bề ngoài yên ổn vì đã cân bằng điện tích, nhưng bên trong là một cặp không bền vững, nên có thể dễ dàng phân ly.

| | Run 8 | Run 9 |
|---|---|---|
| c046's quote near here | 00:38:04–00:40:48, 569 words, 165 s | 00:40:16–00:40:50, 120 words, 35 s |
| Captions covered in 00:38:04–00:40:17 | 60 of 60 | 11 of 60 |

In run 8, one sentence quoted 2 min 45 s of transcript, so all of it counted as covered: the wound-cleaning passage, a retelling of how H₂O₂ forms, and the introduction of the hydroxyl radical. Some of that is carried by neighbouring claims (c047, c049); much of it is analogy and repetition. The draft ranges stopped at 00:38:03 and resumed at 00:40:48, exactly around this quote. **The owner was never asked about these captions.** Run 9 blocking on them is the gate working as written.

This matters for the choice: a fix that makes run 8's coverage stick would have accepted those 49 uncovered-in-run-9 captions on the strength of a one-sentence claim and a lucky quote.

### Drift runs both ways

| Between run 8 and run 9 | Captions |
|---|---|
| Covered, then uncovered | 330 of 3,009 (11%) |
| of which outside every decided range, so **blocking** | 70 |
| of which inside a decided range, so **accepted with no signal** | 260 |
| Uncovered, then covered | 355 |

The visible failure is the 70. The 260 are the same event landing inside a range the owner had already accepted. After the 63 decisions, 413 captions remain outside every range and are covered only because run 9 happened to quote them. At an 11% flip rate, deciding today's 70 and re-running should be expected to produce a new batch of pending gaps.

### Two defects that deciding more captions will not fix

Both reproduced with `owner_gate.evaluate` on a 9-caption synthetic transcript: same summary bytes, same decisions, only the quote changed.

1. **A pair cannot confirm even with zero pending in both runs.** The accepted count in the verdict is the number of *gap-and-decision intersections*, and `confirm_full` compares the verdict. One run read `pass with 2 accepted omissions`, the other `pass with 1 accepted omission`: not confirmed, sole difference `verdict`. On run 9 the count is 4,496, and swapping c046's quote alone moves it to 4,498. By code reading, the `to_add`, `conflicts` and `changed_evidence` ranges in `_undecided` are gap intersections too and can differ the same way.
2. **A `to-add` is cleared by a wider quote.** With a narrow quote the `to-add` blocked. With a wide quote on the same, unedited summary it cleared and the verdict was a plain `pass`, `coverage_complete` true. This breaks the must-hold "a to-add decision still blocks until covered" on today's `main`.

## Story seam contracts

### The options

1. **Freeze coverage.** The owner approves one run's covered-caption map for an exact summary and transcript. Later runs compute gaps from that map and not from their own quotes.
2. **Reviewed-content decision** (chosen). Coverage keeps moving. A new disposition, `reviewed`, says: "I read these captions against this summary and accept how it treats them, included or left out." It settles its captions whether or not a run covers them, and dies when the summary or the captions change.
3. **Widen the existing decisions** (the third option). No new disposition. A helper drafts `accepted-omitted` ranges over every caption not yet inside a decision, covered or not, and the owner accepts them. Only the two fixes change gate behaviour.

### Compared

| | 1. Freeze coverage | 2. Reviewed-content decision | 3. Widen existing decisions |
|---|---|---|---|
| **Risk of accepting an omission that should block** | **High.** Makes one run's over-broad quote permanent. c046 is the live example. Nobody has read the 3,000+ captions being frozen as covered. | **Medium-low.** Accepts only captions in a range the owner signed, for that summary. Residual: an owner who bulk-accepts without reading. | **Medium-high.** Same as 2 today, but `accepted-omitted` is not bound to the summary: a later edit that deletes content inside a range passes the caption check. |
| **Owner effort, V-Qfwjo28Zg** | Deciding the frozen run's gaps (70 more if run 9 is frozen). Honest approval of the map would mean reading 3,034 covered captions. | One sitting: 30 blocks, 483 captions, about 3,900 words. | Same 30 blocks. |
| **Owner effort after a summary edit** | Re-approve a new map. | Re-review the `reviewed` ranges. A build could narrow this later. | None, which is the risk. |
| **Pair confirmation** | Gap ranges identical by construction. Needs AD-2. | Once every caption is inside a decision, quote choice cannot create a pending gap. Needs AD-1 and AD-2. | Same as 2. |
| **Do the 63 decisions survive?** | As gap decisions, yes. They do not close the frozen run's 70. | **Yes, unedited.** New entries are added beside them. | **Yes, unedited.** |
| **Truthfulness of the record** | Records "covered" for content no one checked. | Records what happened: the owner reviewed it. | Labels 413 currently covered captions "accepted-omitted", which is false for many. |
| **Size of the change** | Largest: new bound artifact, a way to approve it, pair and release binding. | Medium: one disposition, one hash binding, draft helper. | Smallest: draft helper plus the two fixes. |

A cheaper-looking variant, deciding only the 70 as they appear, is not an option of its own: it needs no new code for the decisions and does not converge, because the other 413 stay exposed to the same 11% drift.

### Why option 2

The summary and transcript are fixed across a pair. Whether the summary treats a passage acceptably is a fact about those two files; which quote a model picked is not. Option 2 attaches the owner's decision to the first thing. Option 1 attaches it to the second and then freezes it. Option 3 gets the same convergence for less code, and pays with a false label and a decision that outlives the summary it was made about. Choose 3 if you expect no further edits to summaries after gap review and want the smallest diff.

None of the three promises that a real pair confirms. Claim statuses and model omissions can still differ between runs; 3.5 only removes caption-quote choice as a reason.

### Files a 3.5 scope exception would name

| File | Opt 1 | Opt 2 | Opt 3 | For |
|---|---|---|---|---|
| `scripts/owner_gate.py` | yes | yes | yes | AD-1, AD-2, and the option itself |
| `scripts/draft_omissions.py` | no | yes | yes | Draft entries for captions outside every decision |
| `scripts/review_summaries.py` | likely | no | no | Option 1 needs a way to approve and load the frozen map; 2 and 3 fit the existing `owner_gate.apply` call |
| New `tests/test_gate_quote_drift.py` | yes | yes | yes | Synthetic fixtures for every must-hold |
| `tests/test_owner_gate.py`, `tests/test_gate_reachable.py`, `tests/test_gate_model_omissions.py` | yes | yes | yes | Existing assertions on accepted counts, `to-add` and pair agreement will move with AD-1 and AD-2 |
| `docs/review-summaries.md` | yes | yes | yes | How the owner records and reads the decision |

Not needed by 2 or 3: `scripts/fidelity.py`, `scripts/queue_state.py`. The verdict keeps the `N accepted omission(s)` wording that `queue_state.QUALIFIED` matches.

## Data schema and migrations

One file as today, `omissions-decided.json`, already hashed into the pair binding and the release record. Option 2 adds one disposition to it:

- `disposition: "reviewed"`, with the existing `range`, `source`, `rationale`, `date`, `evidence.segments`, plus `summary_sha256`.
- No `kind`, so `reconcile_model_omissions` never sees it. That keeps the 3.4 separation in both directions.

Migration: none. The 63 entries stay valid byte for byte. The gate never converts an `accepted-omitted` into a `reviewed`. Bump `RULES_VERSION`, so no stored result is reused under the new rules. Rollback: older code rejects the unknown disposition with `OwnerGateError`, which fails closed.

## Component and state flows

How one caption is settled under option 2. Every path that is not explicitly settled blocks.

```mermaid
flowchart TD
    C[Caption] --> S{Inside a decision whose<br/>caption hashes changed?}
    S -- yes --> B1[Block: changed evidence]
    S -- no --> K{Decisions on it<br/>disagree?}
    K -- yes --> B2[Block: conflict]
    K -- no --> T{to-add, not yet released?}
    T -- yes --> B3[Block: to-add]
    T -- no --> R{reviewed, and summary SHA matches?}
    R -- yes --> OK1[Settled, qualified]
    R -- no --> A{accepted-omitted or<br/>valid summarised-by?}
    A -- yes --> OK2[Settled as today]
    A -- no --> Q{Covered by this run?}
    Q -- yes --> OK3[Covered]
    Q -- no --> B4[Block: pending]
```

*Only the last question depends on the quotes a run picked.*

## AI and probabilistic boundaries

| Model output may change | Model output must not change |
|---|---|
| Which undecided captions are covered in this run | Whether a decided caption is settled |
| Evidence wording, time-window coverage | The accepted count in the verdict |
| Claim statuses and reported model omissions (handled by existing rules and 3.4) | Whether a `to-add` blocks, while the summary is unchanged |

Verification is deterministic and needs no model call: each fixture evaluates one transcript and one decisions file twice with different stubbed quotes. Minimum fixtures:

1. Different quotes, all captions settled: same verdict, pair confirms.
2. A never-decided caption uncovered in either run: blocks, pair does not confirm.
3. `to-add` with a narrow and then a wide quote, same summary: blocks both times.
4. Changed caption text under a decision: not applied, blocks, whatever the quotes.
5. `reviewed` with a different summary SHA: not applied.
6. A gap or `reviewed` entry over a model omission, and a model entry over a gap: neither settles the other.
7. Every caption covered by quotes while decisions exist: verdict stays qualified, never a plain `pass`.

## Invariants and decisions

Settled with the owner's choice of option 2 on 2026-12-16. AD-1 and AD-2 are the two defect fixes; AD-3 is option 2 itself.

### AD-1 — A to-add is not released by quote choice

- **Binds:** `reconcile`, `evaluate`, caption-gap `to-add` entries.
- **Prevents:** an owner's "this must be added" turning into a plain `pass` because a model quoted more widely.
- **Rule:** WHILE the summary SHA-256 equals the one the `to-add` was recorded against, the gate shall block on the `to-add`. After the summary changes, the existing coverage rule decides. IF a `to-add` records no summary SHA-256, THEN the gate shall block until the owner replaces the entry.
- **Why:** nothing can have been added to a summary that did not change.

### AD-2 — Decision-derived outputs are computed from decisions

- **Binds:** the accepted count, `qualified_verdict`, `_undecided`, `confirm_full`.
- **Prevents:** two runs with the same decisions failing to confirm on a count or a range boundary.
- **Rule:** The gate shall compute the accepted count and all decided, `to-add`, conflict and changed-evidence ranges from the decision ranges, without intersecting them with the run's gaps. WHERE any live accepting decision exists, the gate shall return a qualified verdict, including when the run covers every caption.

### AD-3 — A reviewed decision settles content for one summary

- **Binds:** `validate_decisions`, `reconcile`, `draft_omissions`.
- **Prevents:** both the run-9 failure and a review outliving the summary it was made against.
- **Rule:** WHILE its `summary_sha256` and every caption hash match, a `reviewed` decision shall settle each caption in its range regardless of coverage. Only the owner fills in disposition, rationale and date. A `reviewed` decision never settles a model omission.

## Spine impact and deferred

No parent spine to update.

Before a build can start: a dated 3.5 scope exception in the initiative file, and a refined story file for entry 5. Entry 5's `unknown` field in `tickets.toml` is answered by this document and can be replaced at refinement.

Left to `bmad-build`: draft-helper output format, report layout, error wording, whether a summary edit can carry over `reviewed` ranges it did not touch.

## Open questions

1. **Does the model-omission `to-add` from 3.4 need the AD-1 rule?** Not blocking this design. Owner decides, at 3.5 refinement. It also resolves on coverage by passing claims, so it looks exposed to the same wide quote; not reproduced here. Changing it would amend 3.4's owner decision 4.
