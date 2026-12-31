# V-Qfwjo28Zg candidate 2.9l

`summary.md` is `../regenerated-2.9k/summary.md` plus two sentences, both from the owner decision (2026-12-23, gate run 10 brief) that these omissions are `to-add`:

- model-003 (02:20:10-02:20:25): how people with trigeminal nerve pain live, in the `[02:19:04]` section.
- model-004 (04:52:51-04:52:59): glutathione also gathers on the outer side of the mitochondrial membrane, in the `[04:50:35]` section.

SHA-256:

- 2.9l `summary.md`: `fbb4e1dd0a07fa2b46b778f4a6f1bc5d6f728f338e8509a597e70991c7b9fb13`
- 2.9k `summary.md` (source): `1b2ce6b1ba7e00979e5b51d275adf73089efcaf6efc13b938feb7076f9ca62e8`

Review entries bound to the 2.9k SHA-256 are void for this candidate. It was gated in runs 11 and 12 (`gate-run11/`, `gate-run12/`), both provisional fail. Run 13 (`gate-run13/`) stopped with an error and gave no verdict. Run 14 (`gate-run14/`) resumed it and gave `provisional pass with 11 owner-asserted claims and 95 accepted omissions`: provisional, not final, not applied. Run 15 (`gate-run15/`), the `--final` run, did not confirm it: verdict `unresolved` (its own verdict was `fail`: c499 and two undecided model omissions). Not a pass, not applied. V-Qfwjo28Zg stays blocked.

## Fresh-pair prep (2026-12-28, not gated)

- ann-006: a third-span contradiction review added for 04:31:01-04:31:52 (D-291 option B), entered by the agent on the owner's delegated confirmation. Ledger hash changed.
- omissions-decided.json: model-003 (01:15:55-01:16:09) and model-004 (04:12:21-04:12:40) `accepted-omitted` (D-292 option B), delegated acceptance, 119 decisions. Decisions hash changed.
- Runs 14 and 15 no longer match these inputs; a fresh provisional + `--final` pair is needed. No run authorised yet.
