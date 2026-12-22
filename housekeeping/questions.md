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
| Q61 | (EXP-1 architect) Wrigley Field sits level with Wilson, not Addison (Red). Move it next to Addison, even if it has to go on the east side of the Red Line? | Yes, move it. → Done: level with Addison, just east of its label (no room west: Purple/Brown fill it). |
| Q62 | (EXP-1 architect) Cicero Ave runs straight south and misses Midway, though Midway is on Cicero. Add a jog so it passes Midway? | Yes. → Done: Cicero jogs along the Stevenson, then runs south through Midway. |
| Q63 | (EXP-1 architect) Michigan Ave ends like a hook near Chicago Ave. Run it up to meet Lake Shore Dr at Oak St? Halsted north to North/Clybourn too? | Michigan yes; Halsted no (more clutter on the north side). → Done: Michigan meets Lake Shore Dr north of Chicago Ave. |
| Q64 | (EXP-1 architect) The Kennedy is drawn on the south-west side of the Blue Line all the way in (really it crosses to the east side near Logan Square), to keep it clear of station labels. Accept? | Accept (decorative map). |
| Q65 | (EXP-1 architect) Before merging exp-1 into main: make streets and landmarks follow the stations automatically (so they can't drift), split the street code into its own file, and make the map build fail on overlaps instead of warning? | Yes. → Done on exp-1: streets/landmarks are anchored to stations (`through` / `near`), street code is in tools/mapdeco.py, and the build fails if a street misses its station or a landmark overlaps anything. Merge is your call. |

## CLOSED QUESTIONS

Questions are never deleted: once answered they move here with the answer.

| # | Question | Answer | Closed |
|---|----------|--------|--------|
| Q1 | How should shared track (the Loop: Brown/Orange/Pink/Purple/Green, and Red/Purple up north) be drawn? | yes, use this parallel bands, with all of them with their respective colors. | 2026-12-21 |
| Q2 | Can the Alerts API tell "single station" from "stretch" from "no service" reliably? | yes, if you know there is an error, but cant distinguish what it actually is, then just put it on the stations you know for sure have an error. → To do: mark stations named by an unclear service alert (see Q36 for the visual). | 2026-12-21 |
| Q4 | Raspberry Pi on the home LAN: OK with no login, or restrict (allowed-IP list)? | for now no login | 2026-12-21 |
| Q6 | State/Lake (closed until 2029): mark closed from a static flag or only from alerts? | if api is showing long term closures, then have those stations be faded in the background → To do: long-term closures drawn faded instead of ✕ (definition: Q35). | 2026-12-21 |
| Q7 | What will the future PCB need from core (LED per station, per segment, per line)? | pcb will have a per station LED, for each direction → Feeds the PCB occupancy API (Q38). | 2026-12-21 |
| Q8 | You asked for the reviewer file at `.claude/agents/code-reviewer`. I kept the `.md` extension (`code-reviewer.md`) because Claude Code only loads agent files ending in `.md`. OK? | yes okay to keep .md, ill be more descriptive in the future to ensure no ambiguity | 2026-12-21 |
| Q9 | Elevator-outage alerts name single stations and are common. Should they mark the station on the map? (architect) | elevator outages can be ignored, only worried about train service alerts. → To do: drop elevator alerts entirely (also from popups). | 2026-12-21 |
| Q10 | Draw the Purple Express band all day, or only during rush hour? (architect) | default answer is perfect, fade when not in use, bring back up when active. → To do: fade the Purple Express (Howard–Loop) band when no express trains are running. | 2026-12-21 |
| Q11 | Hide trains whose position data is more than 5 minutes old? (architect) | yes default is good | 2026-12-21 |
| Q12 | Is Python (standard library only) OK as a dev-only tool for generating the map? The app needs no Python to build or run. (architect) | yes python is okay to use for supporting work. | 2026-12-21 |
| Q13 | Raspberry Pi later: build on the Pi or cross-compile? (architect) | right now, not worried about RPI | 2026-12-21 |
| Q14 | The map is tall (portrait), like the real CTA diagram, so in a wide browser tab it sits in the middle with space on both sides. Keep it, or make a wider landscape version (Lake St / O'Hare stretched out)? | **Landscape.** Map v2 will be compact, landscape and NYC-subway-like (Manager review of v1). | 2026-12-21 |
| Q15 | Line-name labels ("Red Line" etc.) use the line's colour, faded. Strictly read, the spec says only lines and dots have colour. OK? | i like the line name being the same color | 2026-12-21 |
| Q16 | Test fixtures use fake station ids (99xxx) for parsing tests. Placement tests will use real ids from the network. OK? (reviewer) | good idea | 2026-12-21 |
| Q17 | Alerts that name no stations (line-wide) only reach the banner if their severity is ≥ 40, CTA marks them major, or they say no service. Otherwise the map would show routine notices all day. OK? | im good with it | 2026-12-21 |
| Q18 | Closed stations: instead of a separate ring drawn around the station (clumsy around tall transfer capsules like State/Lake), the station marker itself becomes a hollow dashed outline with a small ✕. Same idea, cleaner look. OK? | good with it | 2026-12-21 |
| Q19 | A rejected key (CTA error 101) shows the same full-screen "Connection to the CTA is down" screen, plus a small hint line "check api.key". Want a different screen for setup problems? | dont say check api.key, just have it say connection to the cta is down. → To do: remove the key/limit hint lines; just "Connection to the CTA is down". | 2026-12-21 |
| Q20 | The minutes shown in the station popup ("3 min · 14:09") are rounded down from CTA's prediction, so "Due · 17:59" and "1 min · 17:59" can appear together. Round instead? | round down. also, everything be in 12-hr time, not 24hr. include a p or an a for pm and am. → To do: all times in 12-hour with a/p (e.g. 3:09p), popups and "Last updated". | 2026-12-21 |
| Q21 | SPEC said lanes come from CTA's `trDr` field. The code uses the train's position + heading against the map geometry instead (`trDr` means different things on different lines, and the Loop breaks it). I reworded the SPEC criterion to match. OK? (architect + reviewer) | yea SPEC changing is okay | 2026-12-21 |
| Q22 | In the interview you first asked for "last 3 / next 3" arrivals in the station popup, then answered "do step 3", which I read as "drop history". The reviewer flagged this as a possible conflict. Want the last 3 departures back? It would need the server to remember recent arrivals (in memory only, lost on restart). | **Next 3 only.** No arrival history. | 2026-12-21 |
| Q24 | The server now refuses requests whose Host header is an unknown name (protects against DNS-rebinding pages on the LAN). IP addresses and `localhost` always work; a name like `trainpi.local` needs `--allow-host trainpi.local`. OK for the Pi later? | for now, not worried because only doing local host, can discuss how to build out in the future. | 2026-12-21 |
| Q25 | Which microcontroller (and how much RAM) is the PCB planned around? Core builds for Cortex-M4F today but parses the full JSON in memory (~60 KB body + strings). (architect) | will use a ESP32-C5 probably, should not need anything from the artifacts/ folder nor the app folder → Follow-up: Q37 (RISC-V build check). | 2026-12-21 |
| Q26 | For the PCB: LEDs per station, per segment-lane, or both? This decides the occupancy API core should grow. (architect) | two per each of them, for each direction as well. → Feeds the PCB occupancy API (Q38). | 2026-12-21 |
| Q27 | Flash rates: you asked for a slower flash at stations and a quicker one while moving (0.1 Hz was too slow). Exact rates? | cycle time is good. | 2026-12-21 |
| Q28 | "Darker for each of the dots in the station": I read this as the station markers (white circles) getting a darker outline. Did you mean train dots stopped at a station instead? | the respective color is darker. → To do: train dots stopped at a station drawn in a darker shade of their line colour. | 2026-12-21 |
| Q29 | With moving trains drawn at the midpoint, two trains going opposite ways on the same stretch now sit side by side (one per lane). OK? | yea for now okay, might change in the future. | 2026-12-21 |
| Q30 | A train stopped at a terminus shows its nose pointing the way it arrived, though it will reverse. Worth special-casing? | leave as is for now | 2026-12-21 |
| Q31 | Comet-tail length: about 4 dot radii (grows with zoom). Longer or shorter once you've seen it live? | leave for now | 2026-12-21 |
| Q35 | (from Q6) What counts as a "long-term" closure, drawn faded rather than ✕? | yes, 30+ days should be long term → To do: alerts with no end date or lasting 30+ days (plus State/Lake) draw the station faded. | 2026-12-21 |
| Q36 | (from Q2) How should a station with an unclear service alert look (CTA says something's wrong there, but not what)? | yes, a small faint amber ring, so that the user isnt distracted by it as it is an uclear error, text in popup. → To do: faint amber ring + alert text in popup. | 2026-12-21 |
| Q38 | (from Q7/Q26) PCB LEDs: two per station and two per segment, one per direction. At transfer stations (e.g. Clark/Lake, 6 lines) is it one LED pair for the whole station or a pair per line? And single-colour or RGB (line colour)? | for now i will plan for RGB, and will need a driver for that as well, but lets put that on the roadmap file, in a section that is titled - 'TRANSFERING TO HARDWARE' → Done: section added to housekeeping/ROADMAP.md. | 2026-12-21 |
| Q3 | Tuning thresholds (flash rates now settled in Q27): 150 m "at station" (capped at ⅓ of short segments), 5 s "slow CTA" note, 10 s request timeout. Any to change after seeing it live? | fine for now | 2026-12-21 |
| Q5 | What is your key's daily API limit? **You: 100k/day.** Let's discuss the refresh rate (current 30 s) and what we can raise it to; see chat. | this is fine for now. → To do: positions refresh 30 s → 15 s. | 2026-12-21 |
| Q23 | Station popups wait 250 ms of hovering before asking for arrivals, and the server allows at most 8 quick / 20 per minute arrivals calls overall (a "Busy, try again" note shows beyond that). Protects your daily CTA limit. OK? **You: revisit with the 100k/day limit.** | this is fine for now. → To do: arrivals limit 20/min burst 8 → 60/min burst 12; keep the 250 ms hover delay. | 2026-12-21 |
| Q32 | Map v2 lines are at .62 opacity (v1 was .42). Too strong next to the train dots? (map agent) | see my note 2, lets try those changes → To do: wider tracks, bigger train dots clearly bolder than the tracks (map v3). | 2026-12-21 |
| Q33 | "Merchandise Mart" is shortened to "Merch. Mart" on v2 to fit. OK? (map agent) | i like it | 2026-12-21 |
| Q34 | The lake area on the right of v2 is empty. Put a small legend there later (stopped / moving / delayed / closed)? (map agent) | lets incorporate it very basically for now → To do: small, basic legend in the lake area (stopped / moving / closed / alert). | 2026-12-21 |
| Q37 | (from Q25) The ESP32-C5 is RISC-V, but the required embedded build check (CLAUDE.md) targets ARM Cortex-M (thumbv7em). **You: explain what compiling to RISC-V needs.** Tried it 2026-12-21: core builds for riscv32imac-unknown-none-elf with no code changes (explained in chat). Add it to the checks (edits CLAUDE.md and rust-toolchain.toml)? | yes → Done: riscv32imac-unknown-none-elf added to CLAUDE.md checks, rust-toolchain.toml, pre-commit hook, TESTING.md, README, howto, reviewer agent. | 2026-12-21 |
| Q39 | (from Q10) When is the Purple Express "active"? CTA reports express runs as ordinary Purple trains. | your suggestions are fine → default adopted: Band shows when any Purple train is placed south of Howard (on the Red/Purple trunk or the Loop); fades 10 min after the last one leaves. | 2026-12-21 |
| Q40 | (from Q34) What goes in the basic legend? | your suggestions are fine → default adopted: Five rows: moving train, stopped train, closed station, unclear alert (amber ring), no service (hatched). Small, grey text, lower right in the lake. | 2026-12-21 |
| Q41 | Before I commit the wave as checkpoint cp-10: run the architect and code-reviewer agents over it (they report only, never commit)? | your suggestions are fine → default adopted: Yes, then you check it live before the tag. | 2026-12-21 |
| Q42 | (page agent) The CTA-down screen now shows only "Connection to the CTA is down" as the heading, but still has one plain sentence under it ("Live train data isn't available right now…") and a small "Last good data: 3:09p" line. Keep those two, or heading only? | keep both, i like the last known state time | 2026-12-21 |
| Q43 | (page agent) Normal refresh is now 15 s; after a failed refresh the page waits 30 s before retrying. Keep 30 s while the CTA is down? | this is fine | 2026-12-21 |
| Q44 | (page agent) "Last updated" now reads "3:09p" with no seconds, matching the 12-hour style. OK? | yes, this is good | 2026-12-21 |
| Q45 | (map agent) Legend dots are slightly smaller than the live train dots (4.2 vs 4.8) to keep the legend calm. Match them? | this is fine, they don't need to perfectly match, we can adjust in the future if needed. | 2026-12-21 |
| Q46 | (map agent) The wider river now just touches the Grand and Merch. Mart station markers (true to life: the Mart sits on the river). Add a little clearance? | this is fine that its touching | 2026-12-21 |
| Q47 | (alerts agent, refines Q35) CTA emergency closures (e.g. "Jarvis Temporarily Closed" for police activity) usually have **no end date**. Under "no end date = long-term" they would draw faded, quieter than a short closure. Count a no-end-date closure as long-term only once it has been active 30+ days, and show the ✕ until then?  The code reviewer flagged the same for incidents ("No trains at X due to police activity"), which also come with no end date. | yea, if there is no end date then just 30 days, but if it says an end date that is 30+ days out then gray it out → Done: no end date fades only after 30 days active; an end date 30+ days from start (or from now) fades at once. | 2026-12-21 |
| Q48 | (alerts agent) A delay alert naming single stations that don't form a stretch (e.g. "Delays at Howard") gets the faint amber ring. OK? | yes, explain in the pop up what the error is. → Done: popup shows CTA's short description under the headline. | 2026-12-21 |
| Q49 | (alerts agent) Long-term closed stations (marker and label) are drawn at 22% opacity. OK, or adjust after seeing it live? | lets raise it to 30%, 22% is a little too faded → Done: 30%. | 2026-12-21 |
| Q50 | (architect) Correction to my Q5/Q23 table: at 60 arrivals/min, the absolute worst case (someone hovering new stations nonstop for 24 h) is about 92.5k calls/day (86.4k arrivals + 5.8k positions + 0.3k alerts), close to the 100k limit. I had wrongly put it at ~35k. Real use is a few hundred arrivals a day. Keep 60/min, or lower to 45/min (~71k worst case)? | this is fine → Done: 45/min, burst 12. | 2026-12-21 |
| Q51 | (EXP-1) Where should the streets/landmarks experiment live? | Branch exp-1 (Recommended). → Done: branch `exp-1` off cp-10; all commits prefixed EXP-1. | 2026-12-21 |
| Q52 | (EXP-1) Which streets to draw? | key ~12 + expressways, have the expressways be a slightly darker shade then the roads → Michigan, Lake Shore Dr, State, Madison, Halsted, Ashland, Western, Cicero, Roosevelt, North, Chicago, Irving Park, Belmont + Kennedy, Dan Ryan, Eisenhower, Stevenson (darker grey). | 2026-12-21 |
| Q53 | (EXP-1) Labels for streets and landmarks? | Small grey labels (Recommended). White Sox park labelled "Rate Field" (its name since 2024). | 2026-12-21 |
| Q54 | (EXP-1) How far to take it while you are away? | send it all the way, finish it to completion how you decide, then we can take it another way if we need. | 2026-12-21 |
| Q55 | (EXP-1) The map is shifted sideways in places (the Orange and Pink Lines are drawn east/west of true), so Western, Ashland and Halsted take a short jog along a crossing road to still pass their named stations. OK, or prefer straight diagonals? | Closed: superseded by map v5 (streets removed, owner). Manager: close unless relevant. (default was: Short jogs (diagonals looked like extra streets).) | 2026-12-22 |
| Q56 | (EXP-1) Wrigley Field only fits without touching a line about 25 units north of Addison (Red), level with Wilson, between the Brown and Purple/Red Lines. OK? | Closed: superseded by map v5 (Wrigley now level with Addison, see Q61). Manager: close unless relevant. (default was: Yes; it reads as "by Addison/Wrigleyville".) | 2026-12-22 |
| Q57 | (EXP-1) The airport planes have no text of their own, because the end stations are already named O'Hare and Midway. OK? | Closed: superseded by map v5 (planes replaced by runway diagrams on squircles). Manager: close unless relevant. (default was: Yes, no extra label.) | 2026-12-22 |
| Q58 | (EXP-1) To give Soldier Field land east of Lake Shore Dr, a small Museum Campus / Northerly Island landfill was added to the shoreline. OK? | Closed: superseded by map v5 (Museum Campus / Northerly Island redrawn as lakefront land in plain land colour, owner). Manager: close unless relevant. (default was: Yes (true to life).) | 2026-12-22 |
| Q59 | (EXP-1) Irving Park Rd stops at Ashland, Roosevelt stops at the Pink Line and Halsted starts at the Eisenhower, to keep landmarks on the right side of streets and the map calm. State St is under the Red Line subway, so only its label shows. OK? | Closed: superseded by map v5 (streets removed, owner). Manager: close unless relevant. (default was: Yes.) | 2026-12-22 |
| Q60 | (EXP-1) Street names are small (about 7.5 px at full view) and light grey, so they stay quiet. Bigger? | Closed: superseded by map v5 (streets removed, owner). Manager: close unless relevant. (default was: Keep; adjust after you see it.) | 2026-12-22 |
| Q66 | (EXP-1 review) The "Sears Tower" label reads left of the icon, across the South Branch onto the west bank (as the Washington/Wells and Quincy/Wells labels do). Between the river and the Loop there is room for the icon but not for horizontal text unless the Clinton stations (Green, Blue) move west, which changes station geometry. Keep it, or move Clinton west to fit the label on the east bank? | Good as is (Manager): keep the label left, across the river. (default was: Keep (icon on the correct side; label like its neighbours).) | 2026-12-22 |
| Q67 | (EXP-1 review) "THE LOOP" is now the title's second tier and also the faint neighbourhood name in the Loop. Keep both? | Good as is (Manager): keep both the title tier and the neighbourhood name. (default was: Keep both (one is the heading, one names the place).) | 2026-12-22 |
| Q68 | (EXP-1 review) Q55-Q60 are about map v4 (streets, plane icons, the old landfill), which v5 replaced. Close them as "superseded by map v5"? | Close unless relevant (Manager): Q55-Q60 closed as superseded by map v5. (default was: Yes, close them (moved to CLOSED, not deleted).) | 2026-12-22 |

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
  reached". **Superseded by Q19 (removed in cp-10).**
- Station popups list that station's notices (e.g. elevator out of service),
  because those are most of the CTA's live alerts. **Superseded by Q9: elevator
  and facility notices are dropped (cp-10); popups show train-service alerts only.**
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
- [x] ROADMAP.md (by the architect)
- [x] DIFFLOG.md (what each commit added and tested, and the next step)
- [x] howto.md: run it (`cargo run --release -p cta-app`, then open http://127.0.0.1:8080/)
- [x] Manual checks I couldn't automate: hide the tab for 30 s+ (polling should stop),
      and stop the server while the page is open (banner should appear, dots dim)
