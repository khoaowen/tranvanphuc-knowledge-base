# Owner brief — gate run 10 (regenerated-2.9k)

Run 10 gave a provisional fail: no failing claim and no concern, but 4 undecided model omissions and 54 pending caption gaps. Record: `gate-run10/record.md`.

The recommendation column is a suggestion only. Nothing is decided: every `disposition`, `source`, `rationale` and `date` in `omissions-draft-run10.json` is blank, and `omissions-decided.json` is unchanged. Line numbers refer to `summary.md` in this folder. Descriptions come from the caption text, not from the audio.

## Model omissions (4)

| Draft id | Range (end-exclusive) | What the passage says | In the summary? | Recommendation (suggestion only) |
|---|---|---|---|---|
| model-001 | 00:48:17-00:48:23 | Ranks hydrogen peroxide second in danger, with another radical less dangerous. The caption wording is garbled. | No ranking of the second and third found; hydroxyl is named number 1. | Check the audio; `accepted-omitted` if the wording stays unclear |
| model-002 | 01:39:15-01:39:24 | The doctor relays bác Điểm saying their child now studies well, is alert and is not sleepy in class. | Not found in the student section (from line 232). | Owner's call; if added, keep it attributed as a relayed self-report |
| model-003 | 02:20:10-02:20:25 | People with trigeminal nerve pain avoid contact, cover up carefully and find life dreary. | Not found; line 357 covers triggers only. | Lean `to-add` |
| model-004 | 04:52:51-04:52:59 | Glutathione also gathers on the outer side to neutralise what leaks through. | Line 733 mentions the inner side of the mitochondrial membrane only. | Lean `to-add` |

## Caption gaps (54 pending, in 11 windows)

The draft `reviewed` entry for each window is wider than the pending gaps: it covers every neighbouring caption that no gap decision covers yet. Read the whole entry before deciding.

| Draft id | Entry range | Pending gaps | What the passage says | Summary | Recommendation (suggestion only) |
|---|---|---|---|---|---|
| reviewed-001 | 00:15:05-00:15:06 | 1 | A sentence fragment ("this is the component that causes"). | Section from line 55 | `reviewed` |
| reviewed-002 | 00:40:19-00:40:45 | 8 | Analogy of an unstable couple for an unstable oxygen radical. | The analogy was not found | `reviewed` if the analogy can be left out |
| reviewed-004 | 00:50:50-00:51:04 | 3 | Oxygen and ozone get into the membrane lipid. | Line 112 | `reviewed` |
| reviewed-005 | 01:00:56-01:01:17 | 3 | First defence step: the "sacrificial" group, including vitamin C and albumin. | Lines 135-138 | `reviewed` |
| reviewed-014 | 01:59:02-01:59:28 | 1 | The doctor says most doctors are good and capable. | Line 295 | `reviewed` |
| reviewed-018 | 02:34:49-02:35:07 | 8 | Knife, garlic or onion under the bed described as placebo for sleep paralysis. | Line 391 | `reviewed` |
| reviewed-021 | 02:50:21-02:50:34 | 5 | Keeping vitamin D in date and stored away from light. | Line 435 | `reviewed` |
| reviewed-022 | 02:54:17-02:55:36 | 17 | Bác Nghiên's letter: background, health history, thanks and greetings, then the start of the personal details. | Lines 439-440 (greetings left out) | `reviewed` |
| reviewed-026 | 03:21:06-03:23:14 | 3 | Reading of the TSAT and ferritin results. | Line 499 | `reviewed` |
| reviewed-031 | 04:39:33-04:40:01 | 4 | Why radicals bound to heavy metals are dangerous: insoluble, sticky, destructive. | Line 706 | `reviewed` |
| reviewed-032 | 04:45:14-04:45:21 | 1 | Tells chị Hằng that taking these components brought them out of depression. | Line 721 | `reviewed` |

## Other draft entries

`omissions-draft-run10.json` holds 36 entries: the 4 model omissions and 32 `reviewed` entries from `draft_omissions.py --reviewed`. The other 21 `reviewed` entries have no pending gap in run 10; run 10 happened to quote those captions, and a later run may not. Deciding them now avoids new gaps from them. This brief does not describe them, so read each one's `captions` first.

## Before deciding

- A `reviewed` entry is bound to the exact `summary.md`. If any omission is marked `to-add`, the summary has to change, and `reviewed` entries recorded before that edit stop applying. Make the addition first, then draft the `reviewed` entries again.
- A `to-add` or `accepted-omitted` on a model omission needs its own `model-omission` entry; a `reviewed` entry never decides it.
- Paste only filled-in entries into `omissions-decided.json`. A blank entry blocks the gate.
- Another paid gate run needs a separate yes.
