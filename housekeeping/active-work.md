# Active work

Live only: what is happening right now. No history here. When an agent
finishes, its row is removed; the result goes to DIFFLOG.md, decisions to
questions.md, and the work itself to a commit (by the main agent only).

**Branch: `exp-1`** (experiment EXP-1; main stays at cp-10).

## Running

| Agent | Work | Status |
|---|---|---|
| Neighbourhoods | Map v6 pass: all names horizontal; two-word names wrap to two lines | running (worktree) |
| Landmarks | Bigger icons/labels, drop minor ones (keep every stadium), airport runways on a light-grey squircle, Chinatown back on the map | running (worktree) |
| Chinatown gate | Redraw the `gate` icon in a Chinese paifang style | running (worktree) |
| Navy Pier | Pier size + surrounding-land style hybrid | waiting on the Manager (reference images) |

Map v5 is committed on `exp-1` and served by the app on that branch (130
tests). Main is still at cp-10.

## Next

1. Architect + code-reviewer pass on map v5.
2. Declutter where landmark icons sit on neighbourhood names (Uptown,
   Edgewater, Lincoln Park); redraw the Chinatown gate and put it back;
   consider larger icons; better Orange Line title spot.

## Waiting on the Manager

- Look at map v5 on `exp-1` and decide on the merge.
- Q55–Q65 (EXP-1 judgment calls) in questions.md; what is built is listed in each.
