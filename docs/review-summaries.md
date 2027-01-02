# Summary fidelity review

Run `./review-summaries` locally after summaries exist. It invokes `claude -p` (subscription login, never CI); `REVIEW_SUMMARIES_CLAUDE` or `--claude-cmd` can select a compatible executable. `--model sonnet|haiku`, `--limit N`, `--max-retries N`, `--videos-dir PATH`, and `--no-commit` are supported. `--decide-pair VIDEO_DIR` runs no review; see "Deciding the omissions a pair found, without a new run". Each review is committed separately; rerunning skips structurally valid reviews bound to current exact `summary.md` bytes. `--limit` counts only newly completed reviews, not skips.

The reviewer works per claim, not per chunk. `fidelity.extract_claims()` deterministically splits the summary body (after the first `## ` heading; Q: lines, headings, disclaimer and metadata are context only) into sentence-level claims with stable IDs `c001…`. The transcript is split into timestamp-aligned overlapping chunks. Each chunk prompt lists all claims but shows only one slice, and the model reports only claims whose subject appears in that slice, as `in_slice` with `supported`, `attributed`, `qualifications_preserved`, `timestamp_correct`, `contradicts`, a `finding` (required when a check fails) and a verbatim Vietnamese quote. Claims a chunk does not discuss are `not_in_slice` and are never penalised there. Quotes must be verbatim transcript text (case, punctuation and `>>` ignored; a quote may span consecutive captions); quote timestamps are computed by the tool, never taken from the model. Invalid responses are retried (up to 5 times, with the error fed back). Validated chunk results are cached in `videos/<dir>/.review-progress.json` (gitignored, deleted on completion) so a rerun redoes only failed chunks.

Per-claim aggregation (`aggregate_claim`):

- `pass`: at least one chunk gives a supported, attributed, qualification-preserving, correctly timestamped verbatim quote, and no chunk with evidence contradicts it or reports a defect.
- `fail`: a contradiction, wrong attribution, hardened/dropped qualification or wrong timestamp in any chunk; evidence that never supports the claim; or **no evidence in any chunk** (missing evidence can never pass).
- `flag`: one slice calls the claim merely unsupported while another gives clean support (unresolved, needs a human).

Each chunk may also report localized `concerns` (minor → flag, material → fail) and `omitted_topics` (substantive source topics in that slice the summary does not cover). Instead of a per-chunk coverage flag there is one final whole-summary coverage audit call: it receives all candidate omissions plus the full claim list, dismisses topics the summary covers elsewhere (or small talk), and returns `coverage_complete` with the confirmed `omissions`. Any confirmed omission fails the review. Limitation: the audit only sees candidates the chunk reviewers proposed.

`review.md` stores JSON: `video_id`, `summary_sha256`, `verdict`, `chunks`, `claims` (each with `id`, `claim`, `section`, `status`, `supported`, `attributed`, `qualifications_preserved`, `timestamp`, `quote`, `evidence[]` of clean `{chunk,timestamp,quote}`, `issues[]`), `concerns`, `coverage_complete`, `omissions`. Verdict is `fail` for any failed claim, material concern, incomplete coverage or no claims; `flag` for any flagged claim or minor concern; else `pass`. Flag, fail, absent and stale reviews block publication; only a current-hash pass is publishable, and for a video over 2 hours only with the owner's signed coverage sample (see "Coverage sample of a long video"). `queue_state.completed_review()` separates structurally valid reviews bound to the exact current summary hash from `queue_state.current_review()`, which is strict publication eligibility. Completed fail/flag and incomplete-coverage reviews are retained and skipped on rerun, but malformed or stale records remain queued. Publication re-derives claims and requires a pass, complete coverage, no concerns/issues, verbatim timestamp-matching evidence, and evidence inside each claim's derived section window. Section ends use the nearest strictly later timestamp chronologically; repeated quotes are resolved at the occurrence overlapping the cited timestamp. A standalone validated `Đã gộp vào mục…` editorial cross-reference is omitted from claims; nearby medical assertions remain claims. The downstream validator/consolidation gate must call `queue_state.publishable(video_dir)` before publishing; no publishing path is implemented in this ticket. The review never edits `summary.md`.

## Owner decisions on model-coverage omissions

When a video has `annotations.json` or `omissions-decided.json`, an omission the coverage audit reports blocks the run until the owner decides it. Only the owner decides; no tool fills in a disposition, reason or date.

**Recording a decision**

1. Print blank entries for the omissions the stored `review.md` reports (both runs of a pair) and that no entry covers yet: `python3 scripts/draft_omissions.py --model-omissions videos/<dir>`. It writes no file. For a pair it reads both stored results; when `review-provisional.md` is missing or altered it exits 1 and prints no list. To also see what earlier candidates' reviews reported, add `--earlier <review.md> [<review.md> ...]`: their omissions are listed on stderr for information only, and the JSON does not change. For the final result of an earlier pair it also reads the `review-provisional.md` beside it, and says so when that file is missing or altered. A file that cannot be read, or that was made for another transcript, is named and the exit code is 1, but the entries are still printed.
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
- A `to-add` records `summary_sha256`, the SHA-256 of the `summary.md` it was decided against (the draft command fills it in). While the summary is that file, byte for byte, the `to-add` blocks, reported or not and however widely a run quotes: nothing can have been added to a summary that did not change. A `to-add` with no `summary_sha256` blocks until you replace it with one that has it.
- After the summary has changed, the `to-add` blocks until every caption in its range is covered by claims that pass (by quote or time window) and also counts as covered over all claims: a caption that any claim quotes only in part is not covered by another claim's time window. An omission that was open because of the `to-add` stops blocking once the range is covered. To give up on it instead, replace it with a dated `accepted-omitted`. If the audit still reports an omission inside a `to-add` range that is already covered, that omission blocks until you replace the entry.
- An entry whose transcript evidence changed is not applied and blocks until you decide again. A malformed entry stops the run with an error naming it.

**Reading the result** (`owner_gate` in `review.md`)

- `model_coverage.omissions`: what the audit reported, unmodified. `model_coverage_complete` is the audit's own answer; `coverage_complete` is the result after decisions.
- `model_decisions.decisions` and the `model-omission-decision` caveats: each decision's disposition, reason, date, `state` (`accepted`, `to-add`, `resolved`, `changed-evidence`) and the omissions reported inside it.
- `confirmation.model_omission_decisions` (final run): the same, with `state` per run and `reported_in` naming the runs that reported it; `[]` or one name means it was not seen in the other run, which is not a disagreement.
- `model_omissions_needed` (a single run) and `confirmation.model_omissions_needed` (a pair): what you still have to decide, with range, topic, status and run. A pair does not confirm while this list is non-empty.
- `confirmation.pending_captions_needed` (a pair, copied to the final result as `pending_captions_needed`): every caption range that either run leaves pending (no live decision settles it and the run's quotes do not cover it), each with `pending_in` naming the runs that leave it pending (`provisional`, `final` or both). Ranges are split at every boundary of either run, so `pending_in` holds for every caption in a row and no caption appears in two rows. Any pending caption in either run blocks confirmation, even when both runs leave the same caption pending and otherwise agree. The list never changes a run's verdict and is not an `unresolved` field. A final result with no bound provisional run to compare with (`unconfirmed`), or one that carries an earlier `unresolved`, still has `pending_captions_needed`, listing that run's own pending ranges with `pending_in: ["final"]`; a missing key never means nothing is pending. When `--new-pair` replaces an `unresolved` result, its `supersedes` record keeps the old result's `pending_captions_needed` next to its `owner_decisions_needed`. To clear the list, decide the range in `omissions-decided.json` (see below) or fix the summary, then run a fresh pair. `python3 scripts/draft_omissions.py` drafts entries only for the final run's pending ranges; a range pending only in the provisional run needs a fresh pair, or a hand-written entry if it is still pending then.
- `model_omissions_open`: the omissions this run leaves open. An open omission persists: every later run on the same summary and transcript carries it (`carried: true`), provisional runs included, and counts it in its own `coverage_complete` and verdict, whether or not the audit reports it again. Changing the ledger, deciding something else or running `--new-pair` does not clear it; an `accepted-omitted` entry that covers it (or a `to-add` that has since been resolved) does. In a pair's list, run `earlier` marks an omission neither run reported itself.
- Any change to the decisions file changes its hash. If all you added is `accepted-omitted` entries for omissions the stored pair found, apply them to that pair with `--decide-pair` (next section). After any other change, run a fresh provisional run and then a fresh `--final` run.

## Deciding the omissions a pair found, without a new run

A fresh pair can report other omissions, so deciding and rerunning may never end. `--decide-pair` applies your new acceptances to the two results already stored and compares them again. It calls no model.

**Order of steps**

1. Run the provisional run, then the `--final` run. The final run keeps the provisional result it was compared with, byte for byte, in `videos/<dir>/review-provisional.md`; `owner_gate.provisional_sha256` in `review.md` records its hash. Both files are committed; after a run with `--no-commit`, commit both yourself before step 3. Do not edit either one. A `review-provisional.md` whose SHA-256 is not the one in `review.md` is left over from an older pair and means nothing.
2. If the pair does not confirm, print the blank entries (`draft_omissions.py --model-omissions`, above), fill them in and add them to `omissions-decided.json`. Change nothing else in the file; new entries may sit anywhere in the list.
3. Run the step with the same `--model` and `--max-retries` as the two runs, because they are part of the review rules: `./review-summaries --decide-pair videos/<dir>`.
4. Commit `omissions-decided.json`. The step does not, and the confirmed result counts only together with that exact file.
5. Release the confirmed result with `owner-release.json` as usual. The step adds no other way to publish.

Do not start a normal run between steps 2 and 3: the changed decisions file makes it a new, paid provisional run, which replaces the final result in `review.md`.

When the pair confirms, the step writes the final result to `review.md` and commits it (not with `--no-commit`). `owner_gate.decided_after_pair` records the old and new decisions hash (`decisions_sha256_before`, null when there was no decisions file or its `decisions` list was empty, and `decisions_sha256_after`), the entries you added (`added`) and the SHA-256 of the final result before the step (`final_review_sha256`). `review-provisional.md` does not change.

**Refusals**

Anything else is refused: exit code 1, the reason on stderr, and no file changed. You can correct the cause and run the step again on the same pair, unless the reason asks for a fresh one. It refuses when:

- there is no pair to decide: `review.md` is missing or provisional, was not compared with a provisional run, is already confirmed, or was stored before this step existed;
- `review.md` is not, byte for byte, the version committed in git at `HEAD`: it is untracked, only staged, or modified since, the folder is not in a git repository, or git cannot be run. Restore the committed version, or, if the file is the unedited result of the `--final` run, commit it with `review-provisional.md`;
- `review-provisional.md` is missing or altered, or a stored result cannot be reproduced from its own decisions (someone edited it);
- the summary, transcript, ledger, review rules, model or gate code changed since the pair, or the two runs recorded different decisions files: run a fresh pair;
- a file of the pair changed while the step ran: run the step again;
- an old entry was edited, removed or moved, another top-level key of the decisions file changed, or there is no new entry;
- a new entry is not an `accepted-omitted` `model-omission` entry. A `to-add` changes the summary, so it needs a new candidate and a new pair; a new caption-gap entry needs a fresh pair;
- a new entry does not wholly contain an omission that the pair reported or carried. An entry over another place where that omission's quote occurs is allowed;
- the pair still does not confirm: an omission is undecided, a claim fails, a contradiction is not reviewed, a concern is material, or a caption is pending. The message lists every blocker.

**Known limits:** the step covers only what the two runs reported or carried; an omission neither run reported stays unseen. An edit of `review.md` that was not committed is always refused, but the step trusts what is committed. If someone commits an edited `review.md`, the step finds inconsistent edits, not every edit: a field that the decisions do not affect (for example an `asserted-claim-defect` caveat), or a consistent edit of several fields, is taken as stored. Git history shows such a commit, so check `git log -p -- videos/<dir>/review.md` if in doubt. `review-provisional.md` is bound by the hash in `review.md`.

## Owner decisions on caption gaps

A caption gap is transcript text that a run's evidence quotes do not cover. Which captions those are changes from run to run, because the model picks different quotes. Entries without `kind` in `omissions-decided.json` decide captions, and a decision holds whichever quotes a later run picks.

**Dispositions**

- `reviewed`: "I read these captions against this summary and accept how it treats them, included or left out." Bound to the summary (`summary_sha256`) and to the captions (`evidence.segments`); it stops applying when either changes. Counts as an accepted omission in the verdict.
- `accepted-omitted`: "These captions are left out, and that is fine." Bound to the captions only, so it keeps applying after a summary edit. Counts as an accepted omission. The gate never turns one into a `reviewed`.
- `summarised-by`: the named claims (`claims`, `claim_hashes`) already say this. Settles the captions without qualifying the verdict.
- `to-add`: the summary must say this. Bound to the summary like a model-omission `to-add`: with the recorded `summary_sha256` unchanged, or with none recorded, it blocks even when a run quotes every caption in the range. After the summary changes, coverage decides: captions the run does not cover are pending, captions it covers do not block.
- `covered`: a note only. It settles nothing; an uncovered caption under it stays pending.

**Recording a `reviewed` decision**

1. Print blank entries for every caption no gap entry covers yet, quoted by a run or not: `python3 scripts/draft_omissions.py --reviewed videos/<dir>`. It writes no file and needs no `review.md`. Ranges break at each decided caption and at 300 s. An existing entry that settles nothing (a `covered` note, a `to-add` recorded against an earlier summary, a `reviewed` of another summary, an entry whose captions changed) still keeps its captions out of the drafts; the command names each one on stderr. To review those captions, delete the named entry and rerun: a `reviewed` written by hand over a `covered` or `to-add` entry is a conflict. A `to-add` that still blocks is not named; leave it in place.
2. Read each entry's `captions` against the current `summary.md`. Narrow or split a range if you accept only part of it; its `range` and `evidence.segments` must still hold exactly the same captions. What you do not accept, leave out or record as `to-add`.
3. Fill in `disposition` (`reviewed`), `source`, `rationale` and `date` (`YYYY-MM-DD`), and paste the entries into the `decisions` list of `videos/<dir>/omissions-decided.json`. Keep `summary_sha256` as printed. `captions` is for reading only. A blank entry blocks the gate until it is filled in.

```json
{"id": "reviewed-001", "range": "00:38:04-00:40:17", "summary_sha256": "<sha256 as drafted>",
 "disposition": "reviewed", "source": "owner", "rationale": "analogy and repetition of what section 4 says", "date": "2026-12-16",
 "evidence": {"segments": {"cap-002284": "<sha256 as drafted>"}}}
```

A `reviewed` entry never decides a model-coverage omission; an omission the audit reports there still needs its own `model-omission` entry.

**Reading the result** (`owner_gate.gaps` in `review.md`)

- `decided`: the `accepted-omitted` and `reviewed` entries that apply, each with its `disposition`, range and caption text, whether or not this run left those captions uncovered. `accepted_ranges` is those ranges merged. The N in `pass with N accepted omissions` is the number of ranges left after merging them with the ranges of the accepted `model-omission` entries (`model_decisions.accepted_ranges`), so it can differ from the length of `accepted_ranges`; it comes from the decisions, so two runs with the same decisions report the same N. A run that quotes every caption is still qualified while such an entry applies.
- `not_applied` (caveat `review-not-applied`): `reviewed` entries made against another summary. Their captions are pending wherever this run does not cover them.
- `pending`: captions this run does not cover and no decision settles. These block.
- `changed_evidence`: entries whose captions changed. These block, whatever the run quotes.
- `conflicts`: two applying entries with different dispositions over the same time. These block, whatever the run quotes; fix or delete one of them.
- `to_add`: `to-add` entries that block by themselves. `to_add_released` (caveat `to-add-released`): `to-add` entries recorded against an earlier summary, now left to the coverage rule. A released one still conflicts with an acceptance over the same captions.
- `unused_decisions`: entries over captions this run happened to cover. Informational; do not delete them for that, since the next run may not cover those captions.

**After a summary edit**

- `accepted-omitted` entries still apply; re-read them if the edit touched what they rely on.
- `reviewed` entries no longer apply. Any byte change counts, including one unrelated to their range. `draft_omissions.py --reviewed` leaves their captions out and names them: delete the named entries, rerun the command, and review the new drafts.
- A `to-add` is now decided by coverage. If the edit was not the addition it asked for, replace it with a new `to-add` carrying the new `summary_sha256`; otherwise a wide quote can clear it. Until you delete or replace it, `draft_omissions.py --reviewed` names it and drafts nothing over its range; if the addition was made and you want to review those captions, delete it and rerun the command.
- Then run a fresh provisional run and a fresh `--final` run.

## Owner reviews of a contradiction

An owner-asserted claim (an entry in `annotations.json`) fails when a run reports that the transcript contradicts it. When the captions themselves are wrong, for example they read "GSGS" where the speaker says GSSG, the owner records a `contradiction_review` in that entry. The review is tied to the disputed captions, so it holds whichever words around them a later run quotes.

Only the owner writes or approves a review. No tool fills in the term, the captions or the approval, and none may.

```json
"contradiction_review": {
  "term": "GSGS",
  "captions": [{"timestamp": "00:01:20", "text": "<the caption's full words>"}],
  "approval": {"approved_by": "owner", "approved_at": "2026-12-26T10:00:00Z",
               "summary_sha256": "<sha256 of summary.md>", "transcript_sha256": "<sha256 of transcript.md>"}}
```

- `term`: the disputed words as the captions write them.
- `captions`: every caption you reviewed that holds the term. `timestamp` is the caption's own start (`HH:MM:SS`, not a range) and `text` is the whole caption; case and punctuation do not matter. The term must occur in it as whole words, in order and next to each other.
- `approval`: dated, timestamped and bound to both hashes, like the approval of the entry itself.

A review with a missing field, a caption that is not in the transcript at that time, or a caption that does not hold the term stops the run with an error naming the entry.

**When a finding counts as reviewed**

All of these must hold; any doubt leaves the finding unreviewed:

- it is on the claim this ledger entry is bound to;
- its quote is verbatim at its cited time and holds at least one named caption in full. The same words at another time do not count, and when the quote occurs more than once in the cited range, every occurrence must hold a named caption;
- its quote spans at most 60 seconds, from the start of the first caption it touches to the start of the last.

One unreviewed finding fails the claim, even when its other findings are reviewed. In `review.md`, a reviewed finding has `named_captions` and an unreviewed one has `unreviewed` with the reason. No review can cover a quote over 60 seconds, or one that does not match whole words: fix the claim, or run a fresh pair, which may quote less.

**The model's stated reason**

The whole-transcript check must give a `reason` with each quote: one line, in the model's own words, saying what in the quote contradicts the claim, or why it does not. The gate keeps it unchanged beside `quote` and `timestamp`, on reviewed and unreviewed findings, wherever `review.md` shows the finding. For a claim you still have to decide, `findings` in `owner_decisions_needed` also gives it. A finding of the ordinary review has its `finding` text instead, and no `reason`.

- When a contradiction has a verbatim quote whose reason is missing, has no words or holds a line break, or when the reply is truncated or malformed (also when it repeats a field), the check asks the model once more, and never a third time for that entry in the run. This is one more paid call with the whole transcript.
  - The second reply is used alone. The two replies are never merged.
  - The second reply must repeat every contradiction of the first, with the same quote at the same place. It may add others. If it repeats fewer, or answers "no contradiction" when the first reply did not clearly say the same, the run stops: the first reply may have found something real.
  - A first reply that is cut off still counts as far as it goes: a quote that is cut off must be completed, and a quote whose time is missing must occur only once in the transcript. When an item was begun but shows no word yet, the second reply only has to give one more item, so the tool cannot tell whether it is the same one.
  - A first reply with anything else in it, such as another field, words around the JSON object, other quotation marks, unescaped quotation marks inside a reason, or a list as the reason, cannot be compared. The run then stops even when the second reply is usable. A first reply of plain words only, such as a refusal, is allowed when it repeats no three words in a row from the transcript; the second reply must then report a contradiction.
  - Text inside a reason is not searched, so a second contradiction that the first reply mentions only there is not noticed.
  - A quote that is not verbatim, or a contradiction with an empty evidence list, stops the run at once, without a second question.
- When the second reply is not usable either, the run stops with an error naming the ledger entry. The entry is not narrowed to the other quotes. The run stores no result: a `--final` run then pays for every model call again, while a provisional run keeps its finished chunk reviews.
- The reason decides nothing: it is not used to match a finding to your review, and two runs that word it differently can still confirm.

**The verdict of each quote**

Each quote also carries its own yes/no verdict, `contradicts_claim`, given after its reason so that the model has reasoned first. The item is `{quote, timestamp, reason, contradicts_claim}`.

- Only a quote whose verdict is `true` is a finding, handled as described above. A quote whose verdict is `false` is a **dismissed quote**: it never fails a claim and needs no review of yours, but the gate lists it. The entry's answer `contradicts` is `true` only when at least one quote says `true`. A reply that answers `true` while every quote says `false` is no contradiction, so the claim is not blocked (story 3.20).
- Every quote must be verbatim at its time, have a usable reason and a verdict that is exactly `true` or `false`, whatever the answer is. One quote that is not, blocks the entry and names it; nothing is narrowed. A missing reason is asked for once more, as above. A missing or non-boolean verdict is not: the run stops at once.
- An answer of "no contradiction" beside a quote whose verdict is `true` stops the run at once too, without a second question. The entry is named.
- Text after the JSON object (a closing code fence is not text) makes the reply malformed, so it is asked again once, and the first reply then cannot be compared: the run stops when the second reply is usable. This holds even if the text is a correction of the reply, so a model that first says yes and then corrects itself in words is blocked. The verdict has to be inside each item.
- A second question must not turn a finding into a dismissal. When the first reply is cut off or malformed but readable as far as it goes, a quote that said `true`, or that shows no verdict while the answer is yes, must come back with `true`. A quote that said `false` must come back too, with either verdict, so that it stays listed. A quote with no verdict under an answer of no asks nothing. A `true` quote counts even under an answer of no.
- Each dismissed quote is listed in the report: `owner_gate.dismissed_quotes` (claim, ledger entry, quote, time and the model's reason, as stored) and one `dismissed-quote` caveat per quote. A result stored under an earlier rules version, or a cached outcome without verdicts, is not reused.

**Known limit:** the tool cannot compare meanings, so a different contradiction quoted around the same caption also counts as reviewed. That is why the release record must list the text of every overridden finding: read each one before you release, and look for a `reason` or `finding` that is not the objection you reviewed. The reason is the model's own statement and may be wrong or vague, so still read those captions in the transcript against the claim.

**Old reviews:** a review with only `evidence` and neither `term` nor `captions` is still accepted, but it covers nothing. The claim's note says which fields are missing; the owner must add them with a new approval (the tool cannot tell a new approval from the old one). A new review may keep `evidence`; it is checked but not used for matching. Changing the ledger changes its hash, so then run a fresh pair.

**Reading the pair result** (`owner_gate.confirmation` in `review.md`)

- Two runs are compared by claim, ledger entry and named caption, not by quote. A reviewed contradiction that only one run reported does not block; it is listed in `informational_differences` as `reviewed_contradictions`, under `only_in_provisional` or `only_in_final`.
- `overrides` in `unresolved` means an override names no caption. It always blocks.
- `overridden_findings` lists every distinct finding the reviews overrode in either run: `claim_id`, `ledger_ref`, `quote`, `timestamp`, `finding` (when the ordinary review gave one), `reason` (when the whole-transcript check reported it), `named_captions` and `reported_in` (`provisional`, `final` or both). A quote and time given with two different reasons, by two runs or within one, has one row per reason; read those rows closely, because the second reason may be a new objection. The release record is checked against this list, not against `review-provisional.md`.

- `dismissed_quotes` lists every distinct quote the contradiction check dismissed in either run: `claim_id`, `ledger_ref`, `quote`, `timestamp`, `reason` and `reported_in` (`provisional`, `final` or both). A quote given two different reasons has one row per reason. The list is for you to read: the two runs are not compared on it, and runs that dismiss different quotes can still confirm.

**Releasing:** `owner-release.json` must have its own `overridden_findings` list with every one of those findings, none missing, extra or repeated:

```json
"overridden_findings": [
  {"claim_id": "c002", "ledger_ref": "a1", "quote": "<as stored>", "timestamp": "00:01:20", "reason": "<as stored>"},
  {"claim_id": "c002", "ledger_ref": "a1", "quote": "<as stored>", "timestamp": "00:01:20", "finding": "<as stored>"}]
```

Copy `reason` and `finding` exactly as stored, and leave either one out only where the stored finding has none. Other fields may be copied along; they are not compared. The list may be absent only when the pair overrode nothing.

It must also have a `dismissed_quotes` list with every dismissed quote of the confirmation, none missing, extra, repeated or reworded, so that you have read what the check set aside. Each row needs `claim_id`, `ledger_ref`, `quote`, `timestamp` and `reason`, exactly as stored; other fields may be copied along and are not compared. A quote that is omitted or reworded keeps the video unpublishable. The key may be absent only when the confirmation lists none.

```json
"dismissed_quotes": [
  {"claim_id": "c002", "ledger_ref": "a1", "quote": "<as stored>", "timestamp": "00:02:00", "reason": "<as stored>"}]
```

## Coverage sample of a long video

The model's audit is weak evidence that a long summary covers its video. A video **over 2 hours** is therefore published only with the owner's signed reading of 60 computed caption windows, whether it is released by the owner (`owner-release.json`) or has a plain `pass`. This is an added condition on those two ways to publish, not a third one: `queue_state.publishable` and `queue_state.release_publishable` both require it, and every other condition stays as it was.

- **Long:** the transcript's last caption that holds words starts after 02:00:00 (second 7200). A video of exactly 2 hours or less needs no sample review.
- **The sample:** window *n* is seconds 60*n* to 60*n*+60 of the transcript. Only windows that hold at least one caption with words exist. Each window's order key is the SHA-256 of the text `<transcript sha256>:<summary sha256>:<n>` (the two lower-case hex digests of the exact `transcript.md` and `summary.md` bytes, and *n* in decimal), read as hex. The sample is the 60 windows with the smallest keys, in that order (all of them if fewer than 60 have captions). Nobody chooses the windows, the same files always give the same list, and another summary gives another order. You can recompute a key with `printf '%s' "<transcript sha>:<summary sha>:<n>" | sha256sum`.
- **Reading it:** `python3 scripts/draft_omissions.py --sample videos/<dir>` prints a blank `sample-review.json` with each window's captions. It writes no file, and for a video of 2 hours or less it prints nothing and exits 1. Read each window against `summary.md`.
- **Signing it:** only the owner records the result of a window, the signature and the date. No tool fills them in. Paste the draft into `videos/<dir>/sample-review.json`, then fill in:

```json
{"summary_sha256": "<as drafted>", "transcript_sha256": "<as drafted>",
 "recorded_by": "owner", "recorded_at": "2027-01-05",
 "windows": [{"window": 83, "range": "01:23:00-01:24:00", "result": "no-important-omission", "captions": ["..."]}]}
```

  `result` is `no-important-omission` or `important-omission`. `recorded_by` must be `owner` and `recorded_at` a real date, as in `owner-release.json`; this is an owner-recorded, dated file, not a cryptographic signature. `captions` and any other extra field are for reading and are not compared.

**The video is not publishable when** the file is missing or unreadable; it is bound to another summary or transcript hash (any edit to either file after signing); it lacks `recorded_by: "owner"` or a real `recorded_at`; a window has no result or any result other than the two above; its window list differs from the computed one in any way (a window swapped, removed, repeated, added or reordered, or another number or range); or it records one `important-omission`.

**A miss forces a new candidate.** The sample review belongs to one summary. After an `important-omission`, fix the summary in a new candidate: its hash gives another window order, so it needs its own sample review.

The sample bounds the chance of an unseen important omission only if you notice one when you read its window. With 60 of 324 windows (the 5.4-hour video) and no miss found, at most about 14 windows (4.3%) could still hold one, at 95% confidence (`docs/proposals/long-video-gate-release.md`).

**Effect on a published summary:** a video over 2 hours that is already published on a plain `pass` (the omega-3 video, about 3.5 hours) stops being publishable until its sample review is signed. The generated index, topic pages and `knowledge-gpt/` are regenerated from `queue_state.publishable`; do not edit them by hand (`python3 scripts/generate_index.py && python3 scripts/consolidate.py`).

## Releasing a long video on a provisional pass

A video with a confirmed final pair is released as before. Some long videos never reach one, because a full run reports other omissions than the provisional run did. For a video **over 2 hours** the owner can instead release a single **provisional pass**: the stored `review.md` of a provisional run (`owner_gate.provisional` true, verdict `provisional pass ...`). The gate never calls that result confirmed. It is shown as **"released by owner on a provisional pass"** (`queue_state.publication_basis`), never as `confirmed` or `pass`. Short videos, a plain `pass` and a confirmed pair keep their rules; this is a route of `owner-release.json`, not a separate file.

Only the owner writes or approves the record. No tool fills it in.

**The video is publishable on this route only when all of these hold:**

- it is over 2 hours, and its sample review is valid and signed (see "Coverage sample of a long video"). The route never replaces the sample;
- `videos/<dir>/review.md` holds a provisional result under the current rules version with no failing or flagged claim, no concern of any severity, no undecided or open omission, no pending caption, no conflicting, changed or `to-add` decision, and `coverage_complete` true; every claim that is not owner-asserted still has verbatim transcript evidence;
- `owner-release.json` has `"route": "long-video-provisional"`, `recorded_by: "owner"`, a real `recorded_at`, the result's exact `verdict` and the current `summary_sha256`, `transcript_sha256`, `ledger_sha256` and `decisions_sha256` (`null` when there is no such file). The result's own binding must hold the same four hashes, so a change to the summary, transcript, ledger or decisions file after the run makes the result stale: run the provisional run again;
- the record names **every** open item of the result, none missing, extra, repeated or reworded. Copy each row as it is stored in `review.md` (under `owner_gate`), and leave a list out only when the result has none (`owner_asserted` is always a list):

| Record list | Copy from `owner_gate` | Row fields |
| --- | --- | --- |
| `owner_asserted` | `owner_asserted` | `claim_id`, `ledger_ref`; add `"partial_seen": true` to a claim whose anchor covers only part of it |
| `overridden_findings` | each `evidence` item of `overrides` | `claim_id`, `ledger_ref`, `quote`, `timestamp`, and `finding` or `reason` exactly as stored (leave out the one the item has none of) |
| `dismissed_quotes` | `dismissed_quotes` | `claim_id`, `ledger_ref`, `quote`, `timestamp`, `reason` |
| `accepted_omissions` | `gaps.decided`, `model_decisions.decisions` (state `accepted`) and `model_decisions.accepted_omissions` | see below |

An accepted omission is one of three rows: `{"kind": "captions", "decision", "disposition", "range", "rationale"}` for each entry of `gaps.decided` (`range` is the stored list); `{"kind": "model-decision", "decision", "disposition", "range", "rationale"}` for each `model_decisions.decisions` entry in state `accepted` (its `reason` is the row's `rationale`; `range` is the stored text); and `{"kind": "reported-omission", "topic", "quote", "timestamp"}` for each omission the audit reported that a decision accepted. Other fields may be copied along and are not compared.

```json
{"route": "long-video-provisional", "recorded_by": "owner", "recorded_at": "2027-01-06",
 "verdict": "provisional pass with 2 owner-asserted claims and 2 accepted omissions",
 "summary_sha256": "<sha256>", "transcript_sha256": "<sha256>", "ledger_sha256": "<sha256>", "decisions_sha256": "<sha256>",
 "owner_asserted": [{"claim_id": "c002", "ledger_ref": "a1"}],
 "overridden_findings": [{"claim_id": "c002", "ledger_ref": "a1", "quote": "<as stored>", "timestamp": "00:01:20", "reason": "<as stored>"}],
 "dismissed_quotes": [{"claim_id": "c003", "ledger_ref": "a2", "quote": "<as stored>", "timestamp": "00:02:00", "reason": "<as stored>"}],
 "accepted_omissions": [
   {"kind": "captions", "decision": "d1", "disposition": "accepted-omitted", "range": ["00:01:00-00:05:01"], "rationale": "<as decided>"},
   {"kind": "model-decision", "decision": "m1", "disposition": "accepted-omitted", "range": "00:02:00-00:02:01", "rationale": "<as decided>"},
   {"kind": "reported-omission", "topic": "<as stored>", "quote": "<as stored>", "timestamp": "00:02:00"}]}
```

A record that is unsigned or undated, lacks the route, or whose result is final, stale, failing or carries a concern or an undecided omission does not release the video. A record that lists the same items but belongs to a confirmed final pair is judged by the confirmed-pair rules above and is labelled as such. Checking a release calls no model and needs no network.

**What it is worth:** the release rests on one provisional run, the owner's own reading of each named item and the signed sample. It does not rest on a second run agreeing with the first, so an omission that neither a run nor the sample shows stays unseen. The known limit of a reviewed contradiction (the tool cannot compare meanings) holds here too: read each overridden finding and dismissed quote in the transcript before you sign.

Model-based fidelity judgments are not a substitute for human medical or editorial review. The software verifies record structure, evidence quote presence and hash freshness, not semantic entailment; Claude may miss issues. Usage-limit messages stop the batch and report the reset hint while preserving already committed reviews.

**Stale results.** The route trusts the `rules_version` stored in the result, not the code that produced it. After any change to `scripts/owner_gate.py`, run a fresh provisional run before you sign a record for this route; a result made by older code under the same version is not detected.
