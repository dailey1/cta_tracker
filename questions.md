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
| Q9 | Elevator-outage alerts name single stations and are common. Should they mark the station on the map? (architect) | No. Popup only, otherwise the map fills with ✕ marks. |
| Q10 | Draw the Purple Express band all day, or only during rush hour? (architect) | Always drawn (faded). Dots appear only when trains run. |
| Q11 | Hide trains whose position data is more than 5 minutes old? (architect) | Yes, to avoid "ghost" trains. |
| Q12 | Is Python (standard library only) OK as a dev-only tool for generating the map? The app needs no Python to build or run. (architect) | Yes. The generated output is committed. |
| Q13 | Raspberry Pi later: build on the Pi or cross-compile? (architect) | Build on the Pi. Nothing needed now. |
| Q14 | The map is tall (portrait), like the real CTA diagram, so in a wide browser tab it sits in the middle with space on both sides. Keep it, or make a wider landscape version (Lake St / O'Hare stretched out)? | Keep portrait for v1. Zoom/pan helps. A landscape variant is possible later. |
| Q15 | Line-name labels ("Red Line" etc.) use the line's colour, faded. Strictly read, the spec says only lines and dots have colour. OK? | Coloured, faded (matches the faded lines). |
| Q16 | Test fixtures use fake station ids (99xxx) for parsing tests. Placement tests will use real ids from the network. OK? (reviewer) | Yes. |

## Decisions made (and why)

- 2026-12-21: The SVG review is non-blocking (Manager instruction). The first-pass
  map is built from a single network data file, so the drawn lines and the train dots
  always agree.
- 2026-12-21: Station list (names, map ids, line membership) taken from the City of
  Chicago open-data "CTA System Information – List of 'L' Stops" dataset, not
  typed from memory, to avoid made-up ids.
- 2026-12-21: "Last 3 arrivals" stays out. Your interview answer "do step 3" meant
  option 3, "Drop it". The architect misread this, and I've corrected it.
- 2026-12-21: The architect and reviewer agents ran read-only this session. Agent
  definitions only reload at session start, so the write access I added to their
  files will apply next session. I wrote ROADMAP.md, TESTING.md and the test
  scaffolding from their plans myself.
- 2026-12-21: I changed two architect proposals (details in ROADMAP.md
  "[changed]"): (1) no build.rs. The map generator writes core's Rust tables
  directly. (2) Train direction comes from geometry and heading, not the
  per-line `trDr` meaning, which can't be checked offline.

## Features I added beyond the spec

- `artifacts/map_vN_preview.svg`: the map with static demo trains (flashing)
  so you can judge the look without running anything.
- Chicago River drawn in the water colour, as a geographic cue (not in the
  spec, decorative). Easy to remove.
- Checkpoint tags (`cp-N`) on every milestone commit, for quick rollback.

## Manager review queue (look at these when you're back)

- [ ] First-pass schematic map: `artifacts/map_v1.svg`, plus
      `artifacts/map_v1_preview.svg` with demo trains. Open either in a browser.
      Critique, accept, or choose the PNG instead. Later versions will be
      `map_v2.svg`, …
- [ ] ROADMAP.md (by the architect)
- [ ] DIFFLOG.md (what each commit added and tested, and the next step)
