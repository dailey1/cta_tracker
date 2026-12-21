# Questions & decisions log

Running log for the Manager. Newest entries at the bottom of each section.
Each open question has the **default I'm going with** so work isn't blocked.
Answer inline (or tell me in chat) and I'll update the work.

**To check in without stopping me:** type a message (e.g. `back`) and press
Enter. Don't press Esc. Your message waits until my current step finishes.

## Open questions (default in use until you answer)

| # | Question | Default in use |
|---|----------|----------------|
| Q1 | How should shared track (the Loop: Brown/Orange/Pink/Purple/Green, and Red/Purple up north) be drawn? | Parallel bands like the CTA map, each band with its own 2 lanes. |
| Q2 | Can the Alerts API tell "single station" from "stretch" from "no service" reliably? | Use structured fields only. Anything unclear becomes a line-level banner note, not a map mark. |
| Q3 | Tuning thresholds: 150 m "at station", 5 s "slow", 10 s timeout, 2000→500 ms flash. | As listed. Revisit after seeing live data. |
| Q4 | Raspberry Pi on the home LAN: OK with no login, or restrict (allowed-IP list)? | Localhost only for now. The bind address can be changed, with no auth. |
| Q5 | What is your key's daily API limit? | Assumed ~50k/day. The plan uses ≤ ~2.9k positions calls/day plus on-demand arrivals. |
| Q6 | State/Lake (closed until 2029): mark closed from a static flag or only from alerts? | Alerts first, plus a static "closed" flag as fallback. |
| Q7 | What will the future PCB need from core (LED per station, per segment, per line)? | Keep stable station/segment ids. No PCB-specific API yet. |
| Q8 | You asked for the reviewer file at `.claude/agents/code-reviewer`. I kept the `.md` extension (`code-reviewer.md`) because Claude Code only loads agent files ending in `.md`. OK? | Kept `.md`. |

## Decisions made (and why)

- 2026-12-21: The SVG review is non-blocking (Manager instruction). The first-pass
  map is built from a single network data file, so the drawn lines and the train dots
  always agree.
- 2026-12-21: Station list (names, map ids, line membership) taken from the City of
  Chicago open-data "CTA System Information – List of 'L' Stops" dataset, not
  typed from memory, to avoid made-up ids.

## Features I added beyond the spec

_(none yet)_

## Manager review queue (look at these when you're back)

- [ ] First-pass schematic SVG map (path will be listed here once drafted).
- [ ] ROADMAP.md (by the architect).
