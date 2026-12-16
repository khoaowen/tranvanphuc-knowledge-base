# Summary fidelity review

Run `./review-summaries` locally after summaries exist. It invokes `claude -p` (subscription login, never CI); `REVIEW_SUMMARIES_CLAUDE` or `--claude-cmd` can select a compatible executable. `--model sonnet|haiku`, `--limit N`, `--max-retries N`, `--videos-dir PATH`, and `--no-commit` are supported. Each review is committed separately; rerunning skips structurally valid reviews bound to current exact `summary.md` bytes. `--limit` counts only newly completed reviews, not skips.

The reviewer works per claim, not per chunk. `fidelity.extract_claims()` deterministically splits the summary body (after the first `## ` heading; Q: lines, headings, disclaimer and metadata are context only) into sentence-level claims with stable IDs `c001…`. The transcript is split into timestamp-aligned overlapping chunks. Each chunk prompt lists all claims but shows only one slice, and the model reports only claims whose subject appears in that slice, as `in_slice` with `supported`, `attributed`, `qualifications_preserved`, `timestamp_correct`, `contradicts`, a `finding` (required when a check fails) and a verbatim Vietnamese quote. Claims a chunk does not discuss are `not_in_slice` and are never penalised there. Quotes must be verbatim transcript text (case, punctuation and `>>` ignored; a quote may span consecutive captions); quote timestamps are computed by the tool, never taken from the model. Invalid responses are retried (up to 5 times, with the error fed back). Validated chunk results are cached in `videos/<dir>/.review-progress.json` (gitignored, deleted on completion) so a rerun redoes only failed chunks.

Per-claim aggregation (`aggregate_claim`):

- `pass`: at least one chunk gives a supported, attributed, qualification-preserving, correctly timestamped verbatim quote, and no chunk with evidence contradicts it or reports a defect.
- `fail`: a contradiction, wrong attribution, hardened/dropped qualification or wrong timestamp in any chunk; evidence that never supports the claim; or **no evidence in any chunk** (missing evidence can never pass).
- `flag`: one slice calls the claim merely unsupported while another gives clean support (unresolved, needs a human).

Each chunk may also report localized `concerns` (minor → flag, material → fail) and `omitted_topics` (substantive source topics in that slice the summary does not cover). Instead of a per-chunk coverage flag there is one final whole-summary coverage audit call: it receives all candidate omissions plus the full claim list, dismisses topics the summary covers elsewhere (or small talk), and returns `coverage_complete` with the confirmed `omissions`. Any confirmed omission fails the review. Limitation: the audit only sees candidates the chunk reviewers proposed.

`review.md` stores JSON: `video_id`, `summary_sha256`, `verdict`, `chunks`, `claims` (each with `id`, `claim`, `section`, `status`, `supported`, `attributed`, `qualifications_preserved`, `timestamp`, `quote`, `evidence[]` of clean `{chunk,timestamp,quote}`, `issues[]`), `concerns`, `coverage_complete`, `omissions`. Verdict is `fail` for any failed claim, material concern, incomplete coverage or no claims; `flag` for any flagged claim or minor concern; else `pass`. Flag, fail, absent and stale reviews block publication; only a current-hash pass is publishable. `queue_state.completed_review()` separates structurally valid reviews bound to the exact current summary hash from `queue_state.current_review()`, which is strict publication eligibility. Completed fail/flag and incomplete-coverage reviews are retained and skipped on rerun, but malformed or stale records remain queued. Publication re-derives claims and requires a pass, complete coverage, no concerns/issues, verbatim timestamp-matching evidence, and evidence inside each claim's derived section window. Section ends use the nearest strictly later timestamp chronologically; repeated quotes are resolved at the occurrence overlapping the cited timestamp. A standalone validated `Đã gộp vào mục…` editorial cross-reference is omitted from claims; nearby medical assertions remain claims. The downstream validator/consolidation gate must call `queue_state.publishable(video_dir)` before publishing; no publishing path is implemented in this ticket. The review never edits `summary.md`.

## Owner decisions on model-coverage omissions

When a video has `annotations.json` or `omissions-decided.json`, an omission the coverage audit reports blocks the run until the owner decides it. Only the owner decides; no tool fills in a disposition, reason or date.

**Recording a decision**

1. Print blank entries for the omissions the stored `review.md` reports (both runs of a pair) and that no entry covers yet: `python3 scripts/draft_omissions.py --model-omissions videos/<dir>`. It writes no file.
2. Read the topic, quote and captions, widen or merge ranges if you want, and paste the entries into the `decisions` list of `videos/<dir>/omissions-decided.json`. If the file does not exist and caption gaps are still undecided, first run `python3 scripts/draft_omissions.py videos/<dir>` to draft the gap entries (it refuses to run once the file exists) and paste into the file it writes; create the file by hand as `{"decisions": [...]}` only when no gap draft is needed. A blank entry blocks the gate until it is filled in.
3. Fill in `disposition`, `source`, `rationale` (the reason) and `date` (`YYYY-MM-DD`). `topic`, `quote` and `captions` are for reading only.

```json
{"id": "model-001", "kind": "model-omission", "range": "00:12:30-00:13:05",
 "disposition": "accepted-omitted", "source": "owner", "rationale": "a personal aside", "date": "2026-12-16",
 "evidence": {"segments": {"cap-000750": "<sha256 as drafted>"}}}
```

**Rules**

- `disposition` is `accepted-omitted` or `to-add`, nothing else.
- An entry decides an omission only when its range wholly contains the omission. The audit's `timestamp` is only the first place the omission's quote occurs in the transcript, so the gate looks for every place the quote occurs and accepts the omission only when each one is wholly inside an `accepted-omitted` entry. If the reported place is decided but another is not, the status is `ambiguous-location` and `other_locations` lists the places still open: read them and add an entry for each one you accept (the draft command prints them). A quote that cannot be found in the transcript stays open. Ranges are end-exclusive and at most 300 s; an omission over 300 s cannot be decided with one entry. Topic and quote wording are never compared, so one entry also accepts any other omission the model reports inside its range.
- Entries without `kind` decide caption gaps. They never accept a model omission, and a `model-omission` entry never accepts a caption gap; a passage that is both needs both entries.
- `accepted-omitted` makes the verdict qualified (`pass with N accepted omissions`), whether or not a given run reports the omission. Publishing still needs the owner-release record.
- `to-add` blocks, reported or not, until every caption in its range is covered by claims that pass (by quote or time window) and also counts as covered over all claims: a caption that any claim quotes only in part is not covered by another claim's time window. An omission that was open because of the `to-add` stops blocking once the range is covered. To give up on it instead, replace it with a dated `accepted-omitted`. If the audit still reports an omission inside a `to-add` range that is already covered, that omission blocks until you replace the entry.
- An entry whose transcript evidence changed is not applied and blocks until you decide again. A malformed entry stops the run with an error naming it.

**Reading the result** (`owner_gate` in `review.md`)

- `model_coverage.omissions`: what the audit reported, unmodified. `model_coverage_complete` is the audit's own answer; `coverage_complete` is the result after decisions.
- `model_decisions.decisions` and the `model-omission-decision` caveats: each decision's disposition, reason, date, `state` (`accepted`, `to-add`, `resolved`, `changed-evidence`) and the omissions reported inside it.
- `confirmation.model_omission_decisions` (final run): the same, with `state` per run and `reported_in` naming the runs that reported it; `[]` or one name means it was not seen in the other run, which is not a disagreement.
- `model_omissions_needed` (a single run) and `confirmation.model_omissions_needed` (a pair): what you still have to decide, with range, topic, status and run. A pair does not confirm while this list is non-empty.
- `model_omissions_open`: the omissions this run leaves open. An open omission persists: every later run on the same summary and transcript carries it (`carried: true`), provisional runs included, and counts it in its own `coverage_complete` and verdict, whether or not the audit reports it again. Changing the ledger, deciding something else or running `--new-pair` does not clear it; an `accepted-omitted` entry that covers it (or a `to-add` that has since been resolved) does. In a pair's list, run `earlier` marks an omission neither run reported itself.
- Any change to the decisions file changes its hash, so after deciding, run a fresh provisional run and then a fresh `--final` run.

Model-based fidelity judgments are not a substitute for human medical or editorial review. The software verifies record structure, evidence quote presence and hash freshness, not semantic entailment; Claude may miss issues. Usage-limit messages stop the batch and report the reset hint while preserving already committed reviews.
