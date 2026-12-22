# Goal
A local web page showing a live map of every CTA 'L' train, drawn in a calm,
mostly colorless style inspired by `./artifacts/cta_map.png`.

The logic is written once in `core` so a future PCB/microcontroller display
can reuse it. `app` only moves bytes and draws the web page.

# Decisions (from interview with the Manager, 2026-12-21)
- **Lines:** all 8: Red, Blue, Brown, Green, Orange, Purple (incl. Purple
  Express when running), Pink, Yellow. Future stations (Red Line Extension)
  are not drawn.
- **Purpose:** the page is decorative. Looking calm and beautiful matters
  more than being highly informative.
- **Base map:** our own SVG, drawn as a typical transit diagram: simple,
  straight runs at 0/45/90°, evenly spaced stations, **not to scale**.
  It's laid out after the reference PNG. The Manager reviews the SVG
  whenever they're available. Work does **not** wait for that review. The
  fallback is dots over the PNG, at the Manager's choice. SVG is preferred.
- **Data:** CTA Train Tracker Positions API (all lines, one call), Arrivals
  API (per station, on demand), Customer Alerts API (service notices).
- **Polling is browser-driven:** the server calls the CTA only when an open,
  visible tab asks, and caches each answer.
- **Times** are always shown in Central time (America/Chicago), whatever
  timezone the viewer's computer is in.
- **No arrival history** is recorded or shown (default in use; reopened as
  questions.md Q22, since an earlier answer asked for "last 3").

# Architecture split
- **core (no_std + alloc).** Everything reusable by future firmware:
  - static station/line/segment model (stable CTA `mapid`/`stpid` ids, ordered
    stations per line and direction, lat/lon, SVG map coordinates)
  - building API query parameters (path + params, **without** the key)
  - parsing Positions, Arrivals and Alerts responses into typed structs
  - placing trains (at station vs in transit, segment, fraction, lane)
  - flash-rate and dot-style values
  - mapping alerts to station / segment / line status
  - staleness and error classification (current time is passed in as an
    argument; core never reads a clock)
- **app (std).** Transport and presentation only:
  - reading `api.key` at runtime and attaching it to outgoing requests
  - HTTP client with timeouts, caching, `/health`, logging
  - serving the page (SVG + JS/CSS) and JSON endpoints built from core types
  - Central-time formatting for display
  - **no** response parsing or placement logic

# Acceptance criteria

## Map look
- [ ] The map is an SVG drawn by us (no CTA artwork/logo embedded), in
      schematic transit-diagram style (0/45/90° runs, not to scale). The
      Manager reviews it when available, and other work goes ahead in the
      meantime.
- [ ] Land is a subtle off-white (not pure `#FFFFFF`). Water (Lake Michigan,
      river) is a light gray. No other fills use color.
- [ ] Each line is drawn in its official color at reduced opacity (faded).
      Train dots use the same hue at full opacity and are the most prominent
      color on screen.
- [ ] Each line is drawn as two parallel lanes, one per direction. A train
      travels on the lane to the **right** of its direction of travel.
- [ ] Station names are shown in small gray text. Line names appear at line
      ends.
- [ ] The map fits the browser window from 1280×800 to 3840×2160 and supports
      zoom and pan.

## Train dots
- [ ] **At station:** a train whose position is within 150 m of a station on
      its route is drawn as a full-size dot at that station, in its
      direction's lane.
- [ ] **In transit:** any other train is drawn as a smaller (≈70% radius)
      dot on the segment between its previous and next station, at the
      **midpoint** of the segment (drawing position `t` = 0.5, core
      `IN_TRANSIT_DRAW_T`). Core still computes `fraction` (progress along
      the segment), clamped to [0, 1] and not decreasing as the train gets
      closer to its next station; it is data, not the drawing position.
- [ ] Every dot pulses softly (a fade, not a hard blink) so an open tab is
      obviously live. Two fixed periods from core: stopped at a station
      3000 ms (`FLASH_AT_STATION_MS`), moving 1000 ms (`FLASH_MOVING_MS`).
      Phases are staggered per run so dots don't pulse in sync. With
      `prefers-reduced-motion` the pulse is off.
- [ ] **Direction:** a moving dot has a short comet tail in its line colour,
      drawn along its own lane path back toward where it came from (it
      follows curves, is capped to the track behind the dot, and is drawn
      under every dot). A stopped dot has a small nose on the side it will
      leave from. After a poll the tail fades out while the dot glides, then
      is redrawn at the new position and fades in.
- [ ] Direction/lane is derived from the train's position and heading
      relative to the line's geometry (`trDr` proved inconsistent between
      lines; see ROADMAP [changed] and questions.md Q21), and covered by tests
      for each line, including the Loop. The map's lane paths run in the
      direction of travel on the right-hand side (contract test).
- [ ] A train with `isDly=1` has a ring around its dot.
- [ ] A line with no trains (e.g. overnight) just shows no dots. That is not
      an error, and no banner appears.

## Popups
- [ ] Hovering a train dot shows: line, run number, destination, next
      station, and a delayed flag if `isDly=1`.
- [ ] Hovering a station shows: its name, the next 3 predicted arrivals (line,
      destination, time), and any active alert for that station. With no
      predictions it shows "No upcoming trains".
- [ ] Clicking a dot or station pins its popup. It stays until the user
      clicks outside it (or presses Esc). Hover popups vanish when the pointer
      leaves.
- [ ] Every popup with times shows them in Central time with a small note,
      "All times CST" or "All times CDT", matching the date shown.
- [ ] Opening a station popup triggers at most one Arrivals call per station
      per 30 s (server cache).

## Stoppages / blockages
- [ ] Only train-service alerts count; elevator, escalator and facility
      notices are ignored everywhere (Q9).
- [ ] A station closed by an alert is drawn as a hollow dashed marker with a
      small ✕ (Q18). Its popup says why.
- [ ] A long-term closure is drawn faded into the background instead
      (Q6/Q35/Q47): an end date 30+ days from its start, or no end date and
      active for 30+ days, plus State/Lake. No-end-date closures and
      incidents keep the ✕ until then.
- [ ] A station named by a service alert that can't be classified gets a
      small, faint amber ring; its popup gives the headline and CTA's short
      description of what is wrong (Q2/Q36/Q48).
- [ ] The Purple Express band (Howard to the Loop) fades when no express
      train has run for 10 minutes (Q10/Q39).
- [ ] A stretch with partial blockage / major delays (alert covering a range
      of stations) is drawn **dashed**.
- [ ] A stretch with no service / complete blockage is drawn **hatched and
      greyed out**, and a short banner names it, e.g. "Red Line: no service
      Howard ↔ Belmont".
- [ ] An alert that can't be tied to specific stations is shown as a
      line-level note in the banner, not guessed onto the map.
- [ ] Core tests cover the mapping from alert to station, segment and line
      for each of the cases above.

## Refresh
- [ ] While the tab is visible, the page asks the server for positions every
      15 s (Q5).
- [ ] When the tab is hidden (`visibilitychange`), polling stops. When it is
      shown again, the page refreshes right away and resumes the 15 s cycle.
- [ ] Server caches: positions 15 s, arrivals per station 30 s, alerts 5 min.
      The server makes no CTA calls when no page is asking.
- [ ] "Last updated 3:09p CST/CDT" (12-hour with a/p, Q20) appears in small, translucent text in
      the lower-right corner, and updates only on successful data.

## Failure behavior
- [ ] **CTA down or error:** a CTA timeout (10 s), HTTP error, non-zero
      `errCd`, or unparseable body makes the whole map fade to very faint.
      A full-screen overlay says "Connection to CTA is down. Please try again
      later." Polling continues, and the overlay clears on the next success.
- [ ] **CTA slow:** a successful response that took longer than 5 s shows a
      small, unobtrusive "CTA responding slowly" note until a fast response
      arrives.
- [ ] **Local server unreachable:** a banner says "Can't reach local server
      — showing data from 3:09p CST". The last dots stay, dimmed and frozen,
      and the page retries every 30 s.
- [ ] Each failure type has a distinct message. Tests prove core classifies
      timeout, HTTP error, CTA `errCd`, and malformed body correctly.

## Server
- [ ] Binds to `127.0.0.1:8080` by default. The bind address and port can
      be set at startup (needed later for the Raspberry Pi on the home LAN).
- [ ] `GET /health` returns 200 with JSON: server up, time of last
      successful CTA call, and last error class. It never includes the key
      or request URLs.
- [ ] Errors are logged with their class and the endpoint name only. Logs
      never contain the key or a full request URL (test: capture logs during
      a failing fake request and assert the fake key string is absent).
- [ ] The key is read from `api.key` at runtime. If the file is missing or
      empty, the server exits with a clear message that doesn't echo any
      contents.
- [ ] The browser never receives the key. The page only talks to our server
      (test: no endpoint response contains the fake key).

## Quality
- [ ] Tests use fake CTA responses only (fixtures). They cover parsing,
      placement, lanes, flash rate, alerts mapping, and error cases.
- [ ] `cargo test`, `cargo clippy --all-targets -- -D warnings`, and
      `cargo build -p cta-core --target thumbv7em-none-eabihf` all pass.
- [ ] `app` contains no parsing or placement logic.
- [ ] README explains setup: getting a key, creating `api.key`, running,
      changing the bind address.

# Milestones
1. Station/line model + first-pass schematic SVG (Manager reviews it
   whenever available, without blocking later milestones).
2. Parsing + placement + flash/lane logic in core, with fixture tests.
3. App: key loading, HTTP, caching, `/health`, logging.
4. Page: live dots, popups, refresh/pause, failure overlays.
5. Alerts → blockage rendering.
6. README, final checks.

# Out of scope
Accounts, deployment tooling, buses, arrival history, persisting data to disk,
PCB/firmware work (core only has to stay reusable for it), Red Line Extension
stations.

# Open questions
See also `housekeeping/questions.md`, the running log of questions and decisions.

1. **Shared track and the Loop.** Brown, Orange, Pink, Purple and Green share
   the Loop, and Red/Purple share track up north. Should shared stretches be
   drawn as parallel bands (like the CTA map, each with 2 lanes)? Lane
   direction on the Loop is tricky because trains go around it one way.
   *Default: parallel bands, lanes by each train's `trDr`.*
2. **Alert structure.** The Alerts API lists affected routes/stations, but
   whether it can reliably tell "single station" from "stretch" from "no
   service" needs checking against real alerts.
   *Default: use the structured fields only, and fall back to a line-level
   banner.*
3. **Thresholds to tune:** 150 m "at station" radius, 5 s "slow", 10 s
   timeout, 3000/1000 ms (stopped/moving) pulse periods. These may need adjusting after seeing
   live data.
4. **Raspberry Pi on the LAN.** Once it's reachable by other devices, is
   that OK with no login, or should it be restricted (e.g. allowed-IP list)?
5. **API daily limit.** Confirm the limit on your key. The plan uses about
   2,900 positions calls/day at most if a tab is visible 24/7, plus arrivals
   on demand.
6. **State/Lake** (closed until 2029). Should it be drawn as closed from
   the static model, or only when an alert says so?
   *Default: from alerts, falling back to a static "closed" flag.*
7. **Future PCB.** What will it need from core (e.g. one LED per station
   per line, or per segment)? Station/segment ids are kept stable so this can
   be added later.
