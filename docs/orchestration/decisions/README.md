# Decision inbox format

Workers (`bmad-build-auto` sessions) append one entry per non-trivial decision to
`decisions/inbox.md`. They never wait for a human.

```markdown
## D-<NNN> | <story-key> | <YYYY-MM-DD HH:MM>
- **Question:** what was ambiguous or contradictory
- **Options:** A) ... B) ... C) ...
- **Default taken:** A (one-line reason)
- **Severity:** CRITICAL | HIGH | NORMAL | LOW
- **Reversible:** yes | no | costly
- **Blast radius:** files/modules/stories affected
- **Branch/worktree:** <branch>
- **Status:** open | blocked (story stopped) | built-on-default
```

## Severity policy

| Severity | Examples | Handling |
|---|---|---|
| CRITICAL | security, data loss, public API change, irreversible migration, spec contradiction | Stop the story, escalate immediately (do not wait for the batch) |
| HIGH | cross-story design choices, new dependency, schema change | Take the default, include in next digest |
| NORMAL | local design choice | Take the default, include in digest |
| LOW | naming, folder structure, anything a lint rule covers | Auto-decide, log only, excluded from the digest unless it recurs |

## Lifecycle

`open` -> digest -> `approved` | `challenged` -> `applied` | `superseded`.
Applied entries move to `decisions/archive/`.
