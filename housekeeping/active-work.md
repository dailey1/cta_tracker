# Active work

Live only: what is happening right now. No history here. When an agent
finishes, its row is removed; the result goes to DIFFLOG.md, decisions to
questions.md, and the work itself to a commit (by the main agent only).

**Branch: `exp-1`** (experiment EXP-1; main stays at cp-10).

## Running

| Agent | Work | Status |
|---|---|---|
| Map base (v5) | Remove streets; bolder, darker landmark style; longer Navy Pier with Ferris wheel; Soldier Field on the mainland; runway diagrams (O'Hare 8, Midway 5); station labels can flip sides; compass; "The Loop" in the title; Yellow and Orange line names moved off the water, Brown line name away from Montrose (Blue); renders landmarks and neighbourhood names. | Running |

Landmark catalogue + icons (`e7aae3c`) and neighbourhood names (`453d3d4`)
are committed; the map base agent is combining them.

## Next

Map base agent integrates the landmarks and neighbourhood files → architect
+ code reviewer → fixes → commit on `exp-1` → Manager reviews.

## Waiting on the Manager

- Review EXP-1 and decide on the merge.
- Q55–Q65 (EXP-1 judgment calls) in questions.md; what is built is listed in each.
