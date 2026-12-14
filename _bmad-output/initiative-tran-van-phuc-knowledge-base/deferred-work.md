
- source_plan: `_bmad-output/initiative-tran-van-phuc-knowledge-base/tickets/epic-video-knowledge-pipeline/tickets/story-gemini-ci-summarizer-plan.md`
  summary: summarize.py does not retry transient 5xx/timeout errors; only 429 is backed off.
  evidence: plan specifies backoff for 429 only; a late 503 discards earlier map calls and wastes free-tier RPD.
- source_plan: `_bmad-output/initiative-tran-van-phuc-knowledge-base/tickets/epic-video-knowledge-pipeline/tickets/story-gemini-ci-summarizer-plan.md`
  summary: Reduce prompt has no size guard and no maxOutputTokens; long videos could exceed limits (unverified until live run).
  evidence: docs/summarizer-limits.md notes it; settle with the live seed measurement.

- source_plan: `_bmad-output/initiative-tran-van-phuc-knowledge-base/tickets/epic-video-knowledge-pipeline/tickets/story-ci-validator-and-publish-gate-plan.md`
  summary: Disclaimer banner is accepted anywhere in summary.md and compared to the summarize.py constant, not disclaimer.md.
  evidence: validate_summaries.py check is `DISCLAIMER_BANNER not in summary`; contract says directly under the header.
- source_plan: `_bmad-output/initiative-tran-van-phuc-knowledge-base/tickets/epic-video-knowledge-pipeline/tickets/story-ci-validator-and-publish-gate-plan.md`
  summary: A summary made only of "Đã gộp vào mục" stub sections passes the **Q: rule; sections after ## Glossary break section-body slicing.
  evidence: merged exemption is per section; bounds assume Glossary is last.
- source_plan: `_bmad-output/initiative-tran-van-phuc-knowledge-base/tickets/epic-video-knowledge-pipeline/tickets/story-ci-validator-and-publish-gate-plan.md`
  summary: --mark-stale marks only the first directory when two share a video_id.
  evidence: main() uses match[0].
- source_plan: `_bmad-output/initiative-tran-van-phuc-knowledge-base/tickets/epic-video-knowledge-pipeline/tickets/story-ci-validator-and-publish-gate-plan.md`
  summary: CI workflows do not run python unittest, so tests/ are not gated (wire in entry 11).
  evidence: grep for unittest/pytest in .github finds nothing.

- source_plan: `_bmad-output/initiative-tran-van-phuc-knowledge-base/tickets/epic-video-knowledge-pipeline/tickets/story-raw-caption-provenance-plan.md`
  summary: Backfill raw/ captions and provenance for videos fetched before the raw layer, then run `fetch_transcript.py --check` against their committed transcript.md.
  evidence: the story's scope forbids re-fetching existing videos. `--check videos/*/` currently reports both existing videos as "no raw captions".
- source_plan: `_bmad-output/initiative-tran-van-phuc-knowledge-base/tickets/epic-video-knowledge-pipeline/tickets/story-raw-caption-provenance-plan.md`
  summary: Wire `fetch_transcript.py --check` (and the unittest suite) into CI once existing videos are backfilled.
  evidence: no workflow runs the check today. Wiring it before the backfill would fail on the two existing videos.

## Deferred from: code review of story-raw-caption-provenance-plan (2026-10-20 re-review)

- Add an approved legacy-video raw-caption backfill procedure; the raw-caption story deliberately refuses automatic re-fetch of existing directories.

## Deferred: BMad pre-release spec migration

- source_plan: none
  summary: Revisit `bmad migrate method` for the remaining pre-release spec folders after the human accepts the hash-bound q7uDJG8YQ5c current-summary audit, before starting the next work item.
  evidence: BMad status reports installed modules and project scripts current at 6.13.0-next. Migration 1 (6 to 7, pre-release spec fold) still detects `spec-summary-source-audit/` and `spec-tran-van-phuc-kb/`; migration 2 (tickets-folder layout) detects no remaining work. The human chose to defer migration to preserve current audit evidence paths.
  status: done (2026-10-24: pre-release spec folders folded into the initiative; committed, no full backup by owner choice)
  next_action: At the audit acceptance handoff, remind the human and offer a read-only migration inventory and approval plan; do not execute the migration automatically.
  constraints: Preserve historical audit evidence; enumerate all evidence relocations and reference rewrites before approval. Reconcile the migration's standard commits/removals with the current no-commit and no-delete directions through explicit human approval. Do not remove retired global skills without separate approval; removal affects other projects.

- source_plan: none
  summary: Harden and document the owner's existing public ChatGPT search-knowledge plugin, using its current GitHub-backed read-only workflow rather than rebuilding a legacy Custom GPT.
  evidence: User chose pipeline secret-leak prevention first as a separately shippable security control; public plugin hardening remains required afterward. Preserve live main-branch discovery scoped to knowledge-gpt/, multilingual evidence retrieval, accurate timestamped citations, prompt-injection resistance, recurring localized medical disclaimer, emergency handling, read-only least-privilege tools and explicit access limits. Prompt scope is not an enforced GitHub authorization boundary; verify public distribution and connector permissions in the actual ChatGPT environment before claiming security. The supplied workflow permits user-requested scope expansion and does not explicitly require the full disclaimer at each health answer; these boundaries require review.

## Deferred from: code review of story-full-source-grounded-audit-of-v-qfwjo28zg-554-claims-plan (2026-11-06)
- c275/c279 speaker attribution (doctor vs host/Nhung) in additional-corrections.json: needs an audio check; human-decisions.md records it as reviewer-confirmed, unverified (would be medium).

## Deferred from: code review of story-gate-reachable-confirmation-paraphrase-coverage-and-owner-release-path-plan (2026-12-14)
- `tests/test_weekly_sync.py:684` (`SecretsTest.test_workflow_scopes_key_and_forbids_claude_and_raw_check`) expects 3 workflow files and finds 4 since the merge of main added `.github/workflows/codeql.yml`. The full suite therefore has a second failure besides `RealVideos`.
  owner: epic-video-knowledge-pipeline
