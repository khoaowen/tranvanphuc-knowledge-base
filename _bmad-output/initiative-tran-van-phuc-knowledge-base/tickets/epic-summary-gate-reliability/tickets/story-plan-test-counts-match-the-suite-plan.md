---
title: "Plan test counts match the suite"
ticket: 8
status: built
---

## Auto Run Result

Status: built

Story 3.8 was already on main when this run started: commit `14f3a37` (2026-12-21) added `tests/test_plan_test_counts.py`. This run built nothing and only records that; no code review ran.

Checked on 2026-12-26: the advisory suite passes and warns that the 3.6 plan quotes 12 tests for `test_gate_pending_pair.py`, which has 16. That stale figure is retrospective action item 4, a separate docs change.
