# Active work

Live only: what is happening right now. No history here. When an agent
finishes, its row is removed; the result goes to DIFFLOG.md, decisions to
questions.md, and the work itself to a commit (by the main agent only).

**Branch: `exp-1`** (experiment EXP-1; main stays at cp-10).

## Running

| Agent | Work | Status |
|---|---|---|
| Architect | Reviews map v4 (EXP-1): single source, crossroads, maintainability. Report only. | Running |
| Code reviewer | Reviews map v4: v1–v3 unchanged, id contract, page code can't hit new elements. Report only. | Running |

Map v4 (streets, landmarks, darker water) is built and merged into the
`exp-1` working tree; all checks pass (123 tests). Not yet committed.

## Next

Architect + code-reviewer check → main agent fixes and commits on `exp-1`
(EXP-1 prefix) → Manager reviews and decides whether to merge.

## Waiting on the Manager

Q55–Q60 (EXP-1 judgment calls) in questions.md; defaults in use.
