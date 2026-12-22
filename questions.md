# Questions & decisions log

Running log for the Manager, in two parts: **OPEN QUESTIONS** (each with the
default in use so work isn't blocked) and **CLOSED QUESTIONS** (answered, with
the answer). Questions are never deleted, only moved. Decisions, extra
features and the review queue follow.

**To check in without stopping me:** type a message (e.g. `back`) and press
Enter. Don't press Esc. Your message waits until my current step finishes.

## OPEN QUESTIONS

The default is what's built until you answer. To answer: tell me in chat
(e.g. `Q5: 100k/day`) or write it here; I'll move the question to CLOSED.

| # | Question | Default in use |
|---|----------|----------------|
| Q1 | How should shared track (the Loop: Brown/Orange/Pink/Purple/Green, and Red/Purple up north) be drawn? | Parallel bands like the CTA map, each band with its own 2 lanes. |
| Q2 | Can the Alerts API tell "single station" from "stretch" from "no service" reliably? | Use structured fields only. Anything unclear becomes a line-level banner note, not a map mark. |
| Q3 | Tuning thresholds: 150 m "at station", 5 s "slow", 10 s timeout, 2000→500 ms flash (flash part superseded by Q27: fixed rates now). | As listed. Revisit after seeing live data. |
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
| Q15 | Line-name labels ("Red Line" etc.) use the line's colour, faded. Strictly read, the spec says only lines and dots have colour. OK? | Each line's own colour, but darker, bigger and less faded (per your v1 review). Alternative: dark gray. |
| Q16 | Test fixtures use fake station ids (99xxx) for parsing tests. Placement tests will use real ids from the network. OK? (reviewer) | Yes. |
| Q17 | Alerts that name no stations (line-wide) only reach the banner if their severity is ≥ 40, CTA marks them major, or they say no service. Otherwise the map would show routine notices all day. OK? | Threshold 40. |
| Q18 | Closed stations: instead of a separate ring drawn around the station (clumsy around tall transfer capsules like State/Lake), the station marker itself becomes a hollow dashed outline with a small ✕. Same idea, cleaner look. OK? | Dashed outline + ✕. |
| Q19 | A rejected key (CTA error 101) shows the same full-screen "Connection to the CTA is down" screen, plus a small hint line "check api.key". Want a different screen for setup problems? | Same screen + hint. |
| Q20 | The minutes shown in the station popup ("3 min · 14:09") are rounded down from CTA's prediction, so "Due · 17:59" and "1 min · 17:59" can appear together. Round instead? | Round down (matches CTA's own signs). |
| Q21 | SPEC said lanes come from CTA's `trDr` field. The code uses the train's position + heading against the map geometry instead (`trDr` means different things on different lines, and the Loop breaks it). I reworded the SPEC criterion to match. OK? (architect + reviewer) | Geometry + heading; SPEC reworded. |
| Q23 | Station popups wait 250 ms of hovering before asking for arrivals, and the server allows at most 8 quick / 20 per minute arrivals calls overall (a "Busy, try again" note shows beyond that). Protects your daily CTA limit. OK? | 250 ms; 20/min, burst 8. |
| Q24 | The server now refuses requests whose Host header is an unknown name (protects against DNS-rebinding pages on the LAN). IP addresses and `localhost` always work; a name like `trainpi.local` needs `--allow-host trainpi.local`. OK for the Pi later? | Yes. |
| Q25 | Which microcontroller (and how much RAM) is the PCB planned around? Core builds for Cortex-M4F today but parses the full JSON in memory (~60 KB body + strings). (architect) | Assume ≥ 512 KB RAM (ESP32-S3 class); defer a streaming parser. |
| Q26 | For the PCB: LEDs per station, per segment-lane, or both? This decides the occupancy API core should grow. (architect) | Both. |
| Q27 | Flash rates: you asked for a slower flash at stations and a quicker one while moving (0.1 Hz was too slow). Exact rates? | 3 s cycle (~0.33 Hz) at a station, 1 s (1 Hz) moving; soft pulse, not hard blink. One-line change. |
| Q28 | "Darker for each of the dots in the station": I read this as the station markers (white circles) getting a darker outline. Did you mean train dots stopped at a station instead? | Darker station-marker outline. |
| Q29 | With moving trains drawn at the midpoint, two trains going opposite ways on the same stretch now sit side by side (one per lane). OK? | Keep: they're in separate lanes, so both stay visible. |
| Q30 | A train stopped at a terminus shows its nose pointing the way it arrived, though it will reverse. Worth special-casing? | Leave as is. |
| Q31 | Comet-tail length: about 4 dot radii (grows with zoom). Longer or shorter once you've seen it live? | ~4 dot radii. One-line change. |

## CLOSED QUESTIONS

Questions are never deleted: once answered they move here with the answer.

| # | Question | Answer | Closed |
|---|----------|--------|--------|
| Q14 | The map is tall (portrait), like the real CTA diagram, so in a wide browser tab it sits in the middle with space on both sides. Keep it, or make a wider landscape version (Lake St / O'Hare stretched out)? | **Landscape.** Map v2 will be compact, landscape and NYC-subway-like (Manager review of v1). | 2026-12-21 |
| Q22 | In the interview you first asked for "last 3 / next 3" arrivals in the station popup, then answered "do step 3", which I read as "drop history". The reviewer flagged this as a possible conflict. Want the last 3 departures back? It would need the server to remember recent arrivals (in memory only, lost on restart). | **Next 3 only.** No arrival history. | 2026-12-21 |

## Decisions made (and why)

- 2026-12-21 (Manager review of v1): map v2 = compact, **landscape**, looser
  NYC-subway-like layout (curves allowed, not strict 45°), darker station names,
  bigger/darker line names, stronger water/land contrast, wider Chicago River,
  more line contrast, darker station markers. Train dots: two fixed flash rates
  (slower stopped, quicker moving); moving trains drawn at the **midpoint**
  between stations; direction shown by a **comet tail** (stopped trains: a small
  nose toward their next stop). Popups: next 3 arrivals only (Q22).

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
- Trains **glide** to their new position at each 30 s update, and fade in and out
  when they enter or leave service (decorative; respects "reduced motion").
- A soft **halo** behind at-station dots, so stopped trains read at a glance.
- **Reset view** button, shown only when zoomed or panned.
- Hint line on the CTA-down screen for "API key rejected" and "daily limit
  reached".
- Station popups list that station's notices (e.g. elevator out of service),
  because those are most of the CTA's live alerts.
- `/health` also reports the last successful data time and the last error class
  (positions and alerts separately).
- Review hardening (cp-8): CTA failures are shared for 10 s (alerts 60 s) instead
  of every tab retrying; positions and alerts are fetched in parallel; arrivals
  rate limit; Host-header check with `--allow-host`; HTTP redirects never
  followed; log pin can't be bypassed via `RUST_LOG` sub-targets; trains never
  shown stopped at closed State/Lake; unreliable (`isFlt`) predictions hidden.

## Manager review queue (look at these when you're back)

- [x] First-pass schematic map (reviewed 2026-12-21; v2 in progress): `artifacts/map_v1.svg`, plus
      `artifacts/map_v1_preview.svg` with demo trains. Open either in a browser.
      Critique, accept, or choose the PNG instead. Later versions will be
      `map_v2.svg`, …
- [ ] ROADMAP.md (by the architect)
- [ ] DIFFLOG.md (what each commit added and tested, and the next step)
- [ ] howto.md: run it (`cargo run --release -p cta-app`, then open http://127.0.0.1:8080/)
- [ ] Manual checks I couldn't automate: hide the tab for 30 s+ (polling should stop),
      and stop the server while the page is open (banner should appear, dots dim)
