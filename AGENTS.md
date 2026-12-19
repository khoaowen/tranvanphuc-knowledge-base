<!-- bmad:context -->
<!-- Verified 2026-12-19 against fba2f52. Managed by bmad-project-context; edits inside this block are replaced on refresh. Keep anything you want preserved outside the markers. -->

## tranvanphuc-knowledge

Knowledge base distilled from Dr. Trần Văn Phúc's YouTube videos: Python 3.12 stdlib scripts, GitHub Actions, and a Custom GPT fed from `knowledge-gpt/`. Planning tickets live in `_bmad-output/initiative-tran-van-phuc-knowledge-base/` (epics under `tickets/`).

## Policy

- Never hand-edit `knowledge-gpt/`, `topics/*.md` except `topics/vocabulary.md`, or the README block between `<!-- index:start -->` and `<!-- index:end -->`. Run `python3 scripts/generate_index.py && python3 scripts/consolidate.py`.
- Never rewrite existing `videos/*/transcript.md` or `raw/*`. Source transcripts stay Vietnamese; docs, code and commits are English.
- Never push to main. `./weekly-sync` refuses main/master, so work on a feature branch and open a PR.
- The repo is public. Never commit credentials, and never add `.gitleaksignore`, baselines or allow-lists to silence the scan. Build synthetic test secrets at runtime. See `docs/security.md`.
- Changes to `scripts/scan_secrets.py` or any `.github/workflows/` file need owner review, because a PR runs its own copy of the gate.
- Never fill in owner decisions in `videos/*/omissions-decided.json` (`disposition`, `rationale`, `date`); only the owner decides. Draft blank entries with `python3 scripts/draft_omissions.py`.
- `./review-summaries` never edits `summary.md`; fix summaries in a separate change.
- Never put medical advice in summaries or docs. The disclaimer must stay on published pages.

## Where things are

- Pipeline logic is in `scripts/weekly_sync.py` and `scripts/owner_gate.py`; the flow is in `docs/weekly-sync.md`.
- Fidelity review is `./review-summaries` and `./review-batch`; see `docs/review-summaries.md`, including the owner-decision rules for omissions.
- Custom GPT upload and refresh: `docs/custom-gpt-setup.md`.

## Running and verifying

- Tests: `python3 -m unittest discover -s tests` (stdlib unittest, no pytest). It needs no network or secrets.
- Run `./weekly-sync` only from a feature branch and only when the owner asks. It prompts for the Gemini key and pushes.
- `./review-summaries` calls `claude -p` and runs locally only, never in CI.
- Secret scan: `python3 scripts/scan_secrets.py bootstrap`, then `... repository`. Exit 3 means findings, exit 4 means it could not certify.

## Conventions that differ from defaults

- A video's state is derived from its files (valid, not stale, hash-bound passing review), never from a status field. A committed summary is not a published one.
- Only the weekly job's `summarize` step receives `GEMINI_API_KEY`.

<!-- /bmad:context -->
