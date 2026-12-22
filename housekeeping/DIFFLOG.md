# Diff log

One entry per commit, newest at the bottom. Each entry lists what was added,
what was checked/tested, and the plan for the next commit. Checkpoints are
tagged `cp-N`. To roll back to one: `git switch -c recover cp-N`.

---

## Checkpoint 0 (`f2c49e8`, tag `cp-0`): interview spec, agents, questions log
**Added**
- SPEC.md rewritten from the interview with testable acceptance criteria
  and open questions.
- Architect and code-reviewer agent definitions (`.claude/agents/`).
- questions.md, the running log of questions and defaults.

**Checked**: `cargo test` (no tests yet).

**Next**: architect roadmap, first-pass SVG map, test scaffolding.

---

## Checkpoint 1 (tag `cp-1`): network data + map v1, roadmap, test scaffolding
**Added**
- `tools/build_map.py`: the single source for the schematic layout. It
  resolves all 144 stations against the City of Chicago open-data stop list
  (`data/cta_l_stops.json`), so no station ids are typed from memory. It
  checks for unresolved names, duplicate placements and runs that aren't
  0/45/90°.
- `artifacts/map_v1.svg` (review copy), `artifacts/map_v1_preview.svg`
  (same map with static demo trains, flashing via SVG animation), and
  `crates/app/web/map.svg` (the copy the app will serve).
  - Transit-diagram style, not to scale. Off-white land, gray lake and
    river, each line drawn as two faded lanes, small gray labels, white
    station capsules at transfers.
  - Hidden per-segment lane paths (`seg-<line>-<a>-<b>-f|r`) and
    centerlines (`segc-…`) so dots and blockage overlays use the same
    geometry as the drawn lines.
- `data/network.json`: readable dump of lines, stations and 191 segments.
- ROADMAP.md: the architect's design and milestones (two changes, marked
  [changed]).
- TESTING.md: every SPEC criterion mapped to a test.
- 17 fake CTA fixtures (positions, arrivals, errors, malformed, alerts).
- `rust-toolchain.toml` (stable, clippy, rustfmt, thumbv7em target). The
  workspace resolver is now "3" to match edition 2024. Removed the stray
  `crates/core/.gitignore`.

**Tests added (in place)**
- `architecture_guards`: core is `#![no_std]`, with no std/network/file/clock use.
- `fixtures_valid`: fixtures are valid JSON, and the `malformed_*` ones
  really are malformed.
- `no_hardcoded_key`: scans the repo (never opens api.key) for
  `key=<value>` and 32-hex tokens. It includes a self-check that it catches
  a real-looking key.

**Checked**
- `cargo test` passes (6 tests).
- `cargo clippy --all-targets -- -D warnings` is clean.
- The thumbv7em build passes.
- Map rendered in headless Chrome and checked visually; label collisions
  fixed.

**Next (Checkpoint 2)**: core network model. The generator also writes
`crates/core/src/network_gen.rs`. Core gets `ids`, `network`, `geo` and
`time` (CtaTime, CST/CDT), with tests for counts, lookups and DST
boundaries.

---

## Checkpoint 2 (tag `cp-2`): core network model
(Checkpoint 1 is commit `33c8392`.)

**Added**
- `tools/rustgen.py`: the map generator now also writes
  `crates/core/src/network_gen.rs`. That's 8 lines, 144 stations
  (coordinates as exact integer microdegrees) and 191 segments, all from the
  same layout as the SVG.
- Core modules:
  - `ids`: `LineId`, `MapId`, `SegmentId`. Route-code parsing covers the
    Positions, Arrivals and Alerts spellings, including `Pexp`.
  - `network`: lookups for stations, lines, segments at a station, and
    whether a line serves a station.
  - `geo`: local-metre projection, distances, point-to-segment, bearings.
  - `time`: `CtaTime` parses both CTA formats. CST/CDT comes from the US
    DST rule, with no tz database and no clock.
  - `config`: all thresholds in one place.
- Core dependencies: `serde` (no_std, alloc) and `libm`.

**Tests added**
- `network.rs`, 8 tests: 144 stations sorted with plausible coordinates;
  segment counts per line; canonical segments; lookups; junction degrees
  (Green at Garfield, Pink at Clark/Lake, termini); route codes;
  inter-station distances.
- `time.rs`, 5 tests: both formats; garbage rejected; differences across
  midnight and year-end; DST boundaries for 2026, 2027 and 2028.
- Two geography expectations in the new tests were wrong and were corrected
  before the first commit. Howard–Jarvis is about 470 m, not 700+ m, and its
  bearing is south-east. The code was right both times.

**Checked**
- `cargo test` passes (19 tests).
- clippy with `-D warnings` is clean.
- The thumbv7em build passes.

**Next (Checkpoint 3)**: core parsing and error classes. That means
`request` (specs without the key), quirk-tolerant `parse` for positions,
arrivals and alerts, and `error` classification (timeout, network, HTTP,
CTA errCd, malformed, slow), with fixture tests for each quirk.

---

## Checkpoint 3 (tag `cp-3`): core parsing and error classes
(Checkpoint 2 is commit `ad01ca3`.)

**Added**
- `request`: `RequestSpec` for positions (all 8 lines in one call),
  arrivals (one station) and alerts.
  - Specs never contain the key. `Host::needs_key()` tells the transport
    whether to add it, and the Alerts API never gets it.
- `error`:
  - `TransportOutcome` is what the transport saw. Error text is never kept,
    because HTTP client errors embed the URL.
  - `ErrorClass` is one of timeout, network, http(code), cta(code) or
    malformed. It's safe to log and to send to the browser.
  - `Latency` flags a response as slow above 5 s.
- `parse`: quirk-tolerant typed parsers for positions, arrivals and alerts
  (serde + serde_json, no_std/alloc). They handle:
  - a single object instead of an array;
  - a missing `train`/`eta`/`Alert` key, which means empty, not an error;
  - numbers and booleans sent as strings (or not);
  - `#cdata-section` wrappers;
  - implausible 0,0 positions, which are dropped;
  - bad entries, which are skipped and counted.
- Removed the stray `tools/__pycache__` from git and ignored it.

**Tests added**
- `parse.rs`, 11 tests: every fixture, including single-object `train`,
  overnight empty route, delayed/approaching flags, real JSON numbers, bad
  entries skipped, CTA errCd 101/102, malformed and truncated bodies, HTML
  error pages, arrivals sorting and flags, the four alert shapes, and the
  alerts error code.
- `request_error.rs`, 5 tests: no key in any request spec, correct
  host/params, HTTP/timeout/network classification, stable error names, the
  slow threshold.

**Checked**
- `cargo test` passes (35 tests).
- clippy with `-D warnings` is clean.
- The thumbv7em build passes.

**Next (Checkpoint 4)**: core placement and snapshot.
- `placement`: at station or in transit, with fraction and lane, using
  geometry plus heading.
- `style`: flash period, dot size and opacity.
- Staleness (older than 300 s is hidden).
- `snapshot`: the JSON view model the browser draws from.
- Tests use real station coordinates.

---

## Checkpoint 4 (tag `cp-4`): core placement, lanes, flash, snapshot
(Checkpoint 3 is commit `7c8c062`.)

**Added**
- `placement`: works out where each train goes.
  - It picks the segment the train is on (nearest to its lat/lon). Near a
    station, where every segment touches, the train's heading decides.
  - **At station:** within 150 m of the next station, or of the previous
    one (CTA switches `nextSta` on departure).
  - **In transit:** `fraction = 1 − d(next)/d(prev,next)`, clamped to
    [0,1]. It only grows as the train approaches.
  - Lane is Forward/Reverse by direction of travel. `trDr` isn't needed,
    so the Loop works too.
- `style`: flash period 2000 → 500 ms. In-transit dots are 70% size and
  70% opacity. At-station dots are solid. Delayed trains get a ring.
- `snapshot`: what the browser receives.
  - `Snapshot` holds the trains (segment id, lane, position along the lane
    path, style), the CST/CDT zone, the slow flag and a hidden count.
  - Trains whose data is more than 300 s old are hidden as ghosts.
  - `ArrivalsView` holds the next 3 arrivals as `HH:MM` plus minutes. Past
    arrivals are dropped.
- Dev-dependencies: serde/serde_json with std, for tests only. The thumb
  build checks that the library doesn't depend on them.

**Tests added**
- `placement.rs`, 13 tests:
  - in transit, with both lanes;
  - fraction increasing and flash speeding up along a real segment;
  - at station when close, and just departed;
  - termini (Howard, 95th);
  - the Green junction at Garfield;
  - a Loop segment and its lane;
  - the heading tie-break at Clark/Lake;
  - unknown, wrong-line and no-position trains;
  - flash range, NaN and clamping;
  - dot styles;
  - snapshot hiding stale and unplaceable trains;
  - the overnight empty snapshot.
- `arrivals_view.rs`, 3 tests: next 3 soonest first, minutes, CST, real
  station name, empty list, past arrivals dropped.

**Checked**
- `cargo test` passes (51 tests).
- clippy with `-D warnings` is clean.
- The thumbv7em build passes.

**Next (Checkpoint 5)**: the app server.
- axum + tokio, and reqwest with rustls and timeouts.
- `ApiKey` with redacted Debug/Display, loaded at runtime.
- Transport behind a trait so tests can use fakes.
- TTL cache where concurrent requests share one CTA call.
- `/api/snapshot`, `/api/arrivals/{id}` and `/health`.
- Forced log filter, `--bind/--port`.
- Key-leak tests that use a fake key.

---

## Checkpoint 5 (tag `cp-5`): app server
(Checkpoint 4 is commit `704168b`.)

**Added** (crates/app, now a lib + binary)
- `key`: `ApiKey` is loaded at runtime from `api.key`, or from
  `--key-file`.
  - Debug/Display print `<redacted>`, and there's no Serialize.
  - Errors for a missing, empty, unreadable or invalid file name the
    problem, never the contents.
- `transport`: `CtaHttp` (reqwest + rustls, 5 s connect, 10 s total).
  - It's the only code that adds `key=`, and only for Train Tracker (never
    the Alerts API).
  - Client errors become `Fetched::{TimedOut, ConnectFailed}` immediately
    and are never formatted.
  - It sits behind a `Transport` trait so tests can use fakes.
- `cache`: one slot per endpoint (arrivals: one per station). The lock is
  held while fetching, so simultaneous browser requests share one CTA
  call.
- `routes`:
  - `/` serves the page with the map inlined, plus a Content-Security-Policy
    header.
  - `/app.js` and `/app.css`.
  - `/api/snapshot`.
  - `/api/arrivals/{mapid}`: unknown stations get a 404 without calling the
    CTA.
  - `/health`: up, last_ok, last_error.
  - When the CTA fails: 503 `{error:{kind,code}, last_ok}`.
- `logging`: hyper/reqwest/h2/rustls are pinned to `warn` whatever
  `RUST_LOG` says, because they log request lines that contain the key.
  Failures log only the endpoint name and error class.
- `config`: `--bind` (default 127.0.0.1), `--port` (8080), `--key-file`
  (api.key).
- Placeholder `web/index.html`, `app.js` and `app.css`. The real page comes
  in Checkpoint 6.

**Bug found by the new tests and fixed**: a CTA error (e.g. "daily limit
exceeded") arrives as HTTP 200, and the cache kept it for 30 s. The cache
now keeps only responses that core parses successfully. A regression test
was added.

**Tests added** (18 in the app)
- `key_and_options`: key loading and trimming; redacted Debug/Display;
  missing/empty/invalid errors don't echo the file; option defaults,
  overrides and bad values.
- `routes`, 11 tests (fake transport, paused clock):
  - snapshot JSON;
  - 30 s cache and refetch after it;
  - 6 concurrent requests make 1 CTA call;
  - no CTA calls without browser requests;
  - 503 with the class for http, timeout, network, cta and malformed;
  - errors not cached, including HTTP-200 CTA errors;
  - overnight empty snapshot is OK;
  - slow flag;
  - `/health` tracking;
  - per-station arrivals cache;
  - unknown station 404, bad id 400;
  - page and assets with CSP;
  - the page never calls the CTA.
- `key_leak`, 4 tests: the **real** transport against a local fake CTA
  server.
  - The key does reach the CTA in the query.
  - The key, `key=` and full request URLs never appear in logs (captured at
    `trace`) or in any response body.
  - Same for connection failures.
  - The Alerts host never gets the key.
  - The HTTP client log levels stay pinned even with
    `RUST_LOG=trace,reqwest=trace`.

**Checked**
- `cargo test` passes (69 tests).
- clippy with `-D warnings` is clean.
- The thumbv7em build passes.
- **Live smoke test**: ran the server locally with the real key (read at
  runtime, never opened by me).
  - `/api/snapshot` returned 98 trains on 7 lines (49 at stations, 49 in
    transit, 1 hidden) in 0.6 s.
  - `/api/arrivals/40380` returned Clark/Lake's next 3 arrivals in CST.
  - The server log contained no key or URLs.

**Next (Checkpoint 6)**: the live page.
- Draw dots on the SVG lane paths with flashing.
- Hover/pin popups, with next 3 arrivals for stations.
- Poll every 30 s, pausing while the tab is hidden.
- CTA-down full-screen fade with a warning; server-down banner; slow note.
- "Last updated" in the corner; zoom/pan.
- Map contract test (every core segment has its SVG lane paths).

---

## Checkpoint 6 (tag `cp-6`): live map page
(Checkpoint 5 is commit `8f85d1f`.)

**Added** (`crates/app/web/`)
- `index.html`: the map SVG is inlined by the server. The page also has a
  banner, a slow note, "Last updated", a reset-view button, the popup and
  the CTA-down overlay.
- `app.css`: calm palette, frosted popups and banner, the flash animation,
  and states for CTA down, server down and stale data. It respects
  "reduced motion".
- `app.js`:
  - **Dots**: placed on the exact SVG lane path with
    `getPointAtLength(t × length)`.
    - At a station: solid, full size, with a soft halo.
    - In transit: 70% size and dimmer, flashing at core's period (faster
      near the next station).
    - Delayed trains get a ring.
    - Trains **glide** to their new position on each update (1.6 s ease),
      and fade in and out as they appear and leave.
  - **Popups**: hover shows them; click pins them until you click outside or
    press Esc.
    - Trains show line, run, destination, next/current station,
      approaching and delayed.
    - Stations show line colour chips, the next 3 arrivals ("Due" / "N min",
      with HH:MM) and "All times CST/CDT".
    - All CTA text goes in via `textContent`, never `innerHTML`.
  - **Polling**: every 30 s while the tab is visible. Stops when hidden, and
    refreshes right away when shown.
  - **States**:
    - 503: the whole map fades very faint (blur and grayscale) behind
      "Connection to the CTA is down. Please try again later."
      - Invalid key (101) and daily limit (102) each get a hint line.
    - fetch fails: "Can't reach the local server — showing data from HH:MM
      CST", with the dots dimmed and frozen.
    - Slow: a small "CTA responding slowly" note.
  - **Zoom/pan**: mouse wheel zooms around the cursor, drag pans,
    double-click or "Reset view" goes back. Clamped.
- Map: the land and lake now run past the map edges to the window edges.
  The map in `artifacts/map_v1.svg` was regenerated (same design).
- Alert rendering hooks (`renderStatus`) are ready for Checkpoint 7.

**Tests added**
- `map_contract.rs`, 3 tests:
  - every core segment has both lane paths and a centreline in the served
    SVG, with nothing extra;
  - every station has a marker and a label;
  - the page hooks exist, and there are no demo trains in the served map.

**Checked**
- `cargo test` passes (72 tests).
- clippy with `-D warnings` is clean.
- The thumbv7em build passes.
- `node --check` passes on app.js.
- **Browser, against live CTA data**, using a small Chrome DevTools-protocol
  script (in the scratchpad, not committed):
  - 99 train dots drawn, "Last updated 17:57:59 CST";
  - hovering Clark/Lake showed its next 3 arrivals and "All times CST";
  - a clicked train stayed pinned after the mouse left;
  - Esc closed the popup;
  - wheel zoom worked and the reset button appeared;
  - with a fake key file, the CTA-down overlay appeared (CTA errCd 101).
  - Screenshots were checked by eye.
- Not automated: the tab-hidden pause and the server-down banner (on the
  manual list).

**Next (Checkpoint 7)**: alerts become blockages.
- Core `status` maps alerts to: station closed (ring + ✕), stretch partial
  (dashed), stretch no service (hatched + banner), line notes. Elevator
  alerts stay in the popup only.
- The app fetches alerts every 5 min (cached) and adds the status to the
  snapshot.

---

## Checkpoint 7 (tag `cp-7`): alerts → closures and blockages
(Checkpoint 6 is commit `da6a9e4`.)

**Added**
- Core `status`: turns service alerts into map status, using only the
  structured station/route lists. The alert text is used only to classify
  the kind of alert.
  - Closure → the station is closed. It's drawn as a hollow, dashed marker
    with a small ✕; this is the agreed "ring + ✕", adapted so it also works
    on tall transfer capsules.
  - Delays, reroutes, single-tracking or planned work over consecutive
    stations → that stretch is drawn **dashed**, with no banner.
  - No service / suspension over a stretch → **hatched**, plus a banner
    such as "Red Line: no service Howard ↔ Loyola". The ends of the stretch
    are found from the segment graph.
  - Elevator or escalator alerts → station popup only. Live data showed
    these are most active alerts.
  - Alerts that name no stations → a line note in the banner, only if the
    severity is ≥ 40, CTA marks it major, or it's a no-service alert.
    Nothing is ever guessed onto the map.
  - Future and expired alerts are ignored.
  - **State/Lake** stays marked closed long-term (closed until 2029, per your
    reference map), even without an alert (questions.md Q6 default).
- The snapshot now carries `status`. The app fetches alerts at most every 5
  min (cached). An alerts failure is logged and never hides trains.
- Page: hatched and dashed overlays and banner rows with a line swatch.
  Station popups list that station's alert headlines, with a "Closed" flag
  where it applies.

**Tests added**
- `core/tests/status.rs`, 8 tests with real station ids:
  - single closure;
  - dashed stretch with no banner;
  - no-service stretch with hatching and banner text;
  - line-wide alert goes to the banner only when significant;
  - elevator alerts are popup-only;
  - future and expired alerts are ignored;
  - State/Lake long-term closure;
  - fixture classification, where fake ids are never drawn.
- App `routes.rs`, 2 tests: an alert becomes station status and alerts are
  cached for 5 min; an alerts failure still returns trains.

**Checked**
- `cargo test` passes (82 tests).
- clippy with `-D warnings` is clean.
- The thumbv7em build passes.
- **Live**: real alerts parsed into 11 elevator/entrance notices (popup
  only) plus State/Lake closed. Nothing is blocked today.
- **Browser**: injected a pretend no-service stretch (Red Howard–Morse), a
  delay stretch (Blue Belmont–California) and a closure (Jarvis). Done in
  the browser only, for screenshots. Hatching, dashes, banner and closed
  marker all render as designed.

**Next (Checkpoint 8)**: README and howto.md, a full architect and
code-reviewer pass with fixes, and final polish. Then stop and wait for the
Manager.

---

## Checkpoint 8 (tag `cp-8`, also `v0.1`): review fixes, docs, first pass complete
(Checkpoint 7 is commit `1cb79fa`.)

**Reviews.** The architect and the code reviewer each did a full pass. Neither
found a critical issue or a CLAUDE.md violation. Everything they ranked
important is fixed below. Their open questions are Q21–Q26 in questions.md.

**Fixed: key safety**
- The HTTP client never follows redirects. A redirect would have re-sent
  the key elsewhere, and redirect handling logs full URLs.
- The log pin can no longer be bypassed. `RUST_LOG` directives that target
  hyper, reqwest, h2 or rustls sub-modules (e.g. `reqwest::connect=trace`),
  or that select by span, are dropped before the pins are added.
- The HTTP client fails loudly if it can't be built, instead of silently
  falling back to a client with no timeouts.

**Fixed: robustness**
- **Failed CTA calls are shared:** remembered for 10 s, or 60 s for alerts,
  so N tabs never mean N × 10 s timeouts in a row.
- **Positions and alerts are fetched in parallel**, so a dead Alerts API
  can't delay the trains.
- **Arrivals:** a global rate limit (burst 8, 20 a minute; the page says
  "Busy, try again" past that). Station popups wait 250 ms of hovering before
  asking.
- **Host-header check** against DNS rebinding once on the LAN. IPs and
  `localhost` are always fine; other names need `--allow-host NAME`.
- **`/health`** tracks alerts errors separately. An arrivals success no
  longer clears a positions error.

**Fixed: correctness**
- **Loop placement:** the at-station radius is capped at ⅓ of the segment, so
  250–400 m Loop hops still show moving, flashing trains.
- **Progress** is measured by projection onto the segment.
- **State/Lake** (closed): trains pass through it and are never shown
  stopped there.
- **Page:** the poll loop can't double up after a hide/show while a request
  is in flight. A popup closes if its train disappears. A pinned train
  popup refreshes with each update.
- **Alerts:** an odd `ImpactedService` shape no longer drops every alert.
  Purple Express alerts are requested.
- **Arrivals:** predictions the CTA flags as unreliable (`isFlt`) aren't
  shown.

**Docs**
- `howto.md`: run, use, troubleshoot.
- `README.md`.
- SPEC lane criterion reworded to geometry and heading (Q21).
- "No history" reopened as Q22 for you to confirm.
- TESTING.md updated.

**Tests added (+14, total 96)**
- 3 lane-contract and Loop-placement tests: every Loop line on each side, a
  short-segment transit stretch, and the State/Lake bypass.
- Alerts parse shapes and Pexp.
- `isFlt` hidden.
- Shared failures, dead alerts not delaying trains, Host check, arrivals rate
  limit, `--allow-host`.
- Log pin against sub-target and span directives; redirects not followed.

Two existing cache tests were changed on purpose, not weakened. They still
check that errors aren't cached for the 30 s success TTL, and now also check
that a failure is shared for 10 s and retried after.

**Checked**
- `cargo test`: 96 passed.
- clippy `-D warnings` clean; thumbv7em build OK; `node --check` OK.
- **Live, release build**, with a hostile
  `RUST_LOG=debug,reqwest::connect=trace,hyper_util::client=trace`:
  - 97 trains placed, 0 hidden;
  - unknown Host → 421;
  - the arrivals burst gave 8 × 200 then 429;
  - the log had 1 line, with no URL or key.
- **Headless Chrome:** 97 dots; 4 hide/show cycles during a poll gave no
  extra loops; the station popup appears after the hover delay with arrivals
  and a notice; no JS errors.

**Next.** First pass complete. I'm stopping here to wait for the Manager:
- review `artifacts/map_v1.svg`;
- answer the questions, especially Q22 (arrival history) and Q14 (map
  orientation).

Later candidates: the core occupancy API for the PCB (Q25/Q26), the Pi setup
(systemd unit with `--key-file`), and map v2 if wanted.

---

## Train dots rev 2 (merge `da2770f`; agent commit `e84205c`)
(Previous: cp-8 `8b55264`, then questions.md/CLAUDE.md housekeeping commits.)
Built by a parallel agent in its own worktree while map v2 is designed
separately. It works with any map that keeps the SVG id contract.

**Added (Manager's v1 review, items 4 and 5)**
- **Two fixed pulse rates:** 3 s at a station (~0.33 Hz) and 1 s while moving
  (1 Hz). The constants are `FLASH_AT_STATION_MS` and `FLASH_MOVING_MS` in
  core config. It's a soft fade rather than a hard blink. Each train's start
  point in the cycle comes from its run number, so 100+ dots don't strobe in
  sync. The pulse is off with reduced motion, and paused while the server is
  down.
- **Moving trains are drawn at the midpoint** of their segment
  (`IN_TRANSIT_DRAW_T = 0.5`). Core still computes and serves `fraction`.
- **Comet tail:** a tapered streak in the line colour along the dot's own lane
  path, about 4 dot radii long. It curves with the track and points back the
  way the train came. It fades out while the dot glides, then redraws at the
  new position.
- **Nose:** stopped trains get a small triangle pointing their direction of
  travel.

**Tests:** 97 pass.
- Changed because the requirement changed: the flash period tests now check
  the two fixed rates instead of a rate that sped up near the station.
- The fraction test still checks that `fraction` grows, and now also checks
  that the drawn position is 0.5.
- New: in the snapshot, moving trains get t = 0.5 and a stopped train keeps
  t = 1.0.

**Checked**
- clippy clean; thumbv7em build OK; `node --check` OK.
- The agent's live headless-Chrome run: 57–58 trains, every moving train had
  a 1 s pulse and a tail, every stopped train had a 3 s pulse and a nose.
  Tails stayed attached after a poll 36 s later, and there were no JS errors.
- I reviewed the screenshots after the merge.

**Next:** merge map v2 (agent still working), then a full visual check of
both together.

---

## Checkpoint 9 (tag `cp-9`): map v2, landscape and NYC-style, merged with train dots rev 2
(Previous: dots merge `da2770f`, DIFFLOG `450523f`, map refactor merge `93c3b91`.)
Built by a parallel agent. I merged its committed refactor and copied its
uncommitted v2 files into the main checkout, then regenerated them there.
The output matched. `network_gen.rs` and the topology are unchanged (144
stations, 191 segments).

**Added (Manager's v1 review, items 1, 2, 3, 6 and 7)**
- `tools/layout_v1.py`: the v1 layout moved out, byte-identical with
  `--version 1`.
- `tools/maplayout.py`: shared helpers.
- `tools/layout_v2.py`: the **new landscape layout**.
  - `build_map.py` gains `--layout N` and `--out DIR`.
- **v2 look:**
  - 1451×907 viewBox (about 1.6:1).
  - Loosely geographic, with free angles and smooth bends.
  - Downtown is enlarged (Loop 244×160, ring bands at pitch 10).
  - The north and south tails are compressed.
  - Purple Express runs alongside Red from Howard to Belmont.
- **Colour and type:**
  - Water `#A9D3EE` against land `#F6F4EF`.
  - Chicago River 11 wide (main stem, North and South Branches).
  - Lines at opacity .62 (was .42), 3.1-wide lanes.
  - Station outlines `#3A3A3A`.
  - Station labels `#454545`, 9.5 px, weight 500.
  - Line names 13 px, bold, full colour.
- `artifacts/map_v2.svg` and `map_v2_preview.svg`; the app now serves v2. v1
  artifacts unchanged.

**Checked**
- `cargo test`: 97 passed (including all 4 map-contract tests: ids, lane
  direction, right-hand side).
- clippy clean; thumbv7em build OK.
- **Live, headless Chrome, 1440×900:** 54 trains drawn on v2 with pulses,
  tails and noses; the station popup works; no JS errors.

**Known nits (from the agent)**
- A small stub where Orange and Pink meet the rounded Loop corners.
- "Merchandise Mart" is shortened to "Merch. Mart".

**Process note:** before the owner's new rule reached it, the map agent
symlinked `api.key` into its worktree for the commit hook. It was later
denied deleting the link. The link is still in that worktree, which I've
left in place for the owner to decide (see chat).

**Next:** the owner reviews v2 live; then answers to the open questions.

## Housekeeping: docs folder, hardware roadmap, Q35/Q36/Q38 closed

**Added / changed**
- New `housekeeping/` folder: `ROADMAP.md`, `DIFFLOG.md`, `howto.md` and
  `README.md` moved in (git renames, history kept). Links and references
  updated in README, TESTING.md, the agent definitions and the missing-key
  log hint in `crates/app/src/main.rs`.
- `housekeeping/active-work.md`: running and planned agents with status.
- ROADMAP §6 "TRANSFERRING TO HARDWARE": ESP32-C5, RGB LEDs and driver,
  occupancy API, LED map, firmware crate, risks.
- questions.md: Q35 (30+ days = long term), Q36 (faint amber ring), Q38
  (RGB, on roadmap) closed; Q37 updated.

**Checked**
- `cta-core` builds for `riscv32imac-unknown-none-elf` with no changes
  (target installed locally; not yet a required check).
- `cargo test`, clippy, thumbv7em build (below).

**Next:** the owner settles Q3, Q5/Q23, Q32–Q34, Q37; then the next wave
(map v3, page, alerts) starts.

## Housekeeping 2: README back at top level, RISC-V check, all questions closed

**Changed**
- `README.md` moved back to the repo root so GitHub shows it; links point
  into `housekeeping/`.
- Q37: `riscv32imac-unknown-none-elf` (ESP32-C5) is now a required check:
  CLAUDE.md, `rust-toolchain.toml`, pre-commit hook, TESTING.md, README,
  howto, ROADMAP, code-reviewer agent.
- questions.md: Q3, Q5, Q23, Q32, Q33, Q34, Q37 closed. None open.
- `active-work.md` is now live-only (no history).

**Checked:** `cargo test`, clippy, thumbv7em and riscv32imac builds (pre-commit hook).

**Next:** the next wave (map, page, alerts agents) on the owner's go.

## Housekeeping 3: questions.md moved, single committer, old worktree removed

- `questions.md` → `housekeeping/questions.md`; references updated (CLAUDE.md,
  SPEC, README, agents, config.rs comment).
- CLAUDE.md rule: only the main agent (system architect) commits; sub-agents
  report back and never commit (owner decision).
- Old map-agent worktree and branch `worktree-agent-aac4f3b4be193fe79`
  removed (its work was merged at cp-9; this also removed its `api.key` link).

**Checked:** pre-commit hook (tests, clippy, thumbv7em, riscv32imac).

## Checkpoint 10: map v3, page polish, alert states

Three parallel agents (map, page, alerts); merged, reviewed by the architect
and code-reviewer (report only), fixed and committed by the main agent.

**Map v3** (`tools/layout_v3.py`, served)
- Water `#93BCDA` (darker, kept greyer than the Blue Line); river 17 wide
  (was 11), main stem moved so it shows between Lake St and Grand.
- Tracks: lane offset 2.9, stroke 3.8 (were 2.4 / 3.1); band pitch 12.
- viewBox fitted around all content with a 44-unit margin on every side.
- Basic legend in the lake (Q34/Q40); `class="pexp"` on Purple paths
  Howard–Loop, with a contract test.

**Page**
- Train dots r 4.8 with a dark edge (Q32); stopped dots a darker shade of
  the line colour (OKLab, Q28).
- 12-hour times with a/p everywhere, `CtaTime::clock12` in core (Q20).
- CTA-down screen: no key/limit hints (Q19); keeps the last-good time (Q42).
- Refresh 15 s (Q5); arrivals 45/min burst 12 (Q23/Q50).

**Alerts**
- Elevator, escalator and facility notices dropped everywhere (Q9).
- Station states `closed` (✕), `long_term` (faded 30%, Q6/Q35/Q47/Q49),
  `unclear` (faint amber ring, Q2/Q36), `notice`; popups show CTA's short
  description (Q48).
- Purple Express band fades 10 min after the last express (Q10/Q39);
  `PexpBand` hold kept by the app, CTA timestamps only.

**Review fixes**
- A Purple train standing at Howard no longer lights the band (architect M1;
  test fails without the fix).
- Late, older Purple sightings can't shorten the hold; unreadable EventEnd
  keeps the ✕; an elevator word inside a train headline no longer drops the
  alert; rate-limit test runs on a paused clock.
- Docs: README, SPEC, howto, ROADMAP (cp-9/cp-10 rows, alert mapping, Purple
  Express rule, four checks); two superseded feature notes marked in
  questions.md.

**Tests changed (owner decisions):** cache 30→15 s, rate limit (45, 12),
times "14:09"→"2:09p", Jarvis fixtures got end dates, elevator test expects
a drop, State/Lake is LongTerm, no-end-date closure fades only after 30 days.

**Checked:** 121 tests, clippy clean, thumbv7em and riscv32imac builds,
`node --check`.

**Carried forward (ROADMAP):** pexp flag into generated data; one snapshot
builder; DST skew in the Purple Express hold (negligible).

## EXP-1 start: branch exp-1

- Experiment EXP-1 (streets and landmarks, darker water) runs on branch
  `exp-1` off cp-10; main is untouched. Every EXP-1 commit message starts
  with `EXP-1`. To drop the experiment: don't merge the branch.
- questions.md: Q51–Q54 (EXP-1 setup) recorded; Manager review queue ticked.

## EXP-1: map v4, streets, landmarks, darker water

**Added** (`tools/layout_v4.py`, `tools/mapgeom.py`, `tools/build_map.py`)
- Water `#81A9C9` (was `#93BCDA`), still grey-blue against the Blue Line;
  lake text `#3B6A91`.
- `#streets` under everything: Michigan, Lake Shore Dr, State, Madison,
  Halsted, Ashland, Western, Cicero, Roosevelt, North, Chicago, Irving Park,
  Belmont (`#DAD6CD`, 1.7 wide) and the Kennedy, Dan Ryan, Eisenhower,
  Stevenson (`#CBC6BA`, 3.0 wide). Each runs through the stations named for
  it; streets are masked under all text; water sits on top of them.
- `#landmarks` in grey `#9B9890` with 7 px labels: Wrigley Field and Rate
  Field (diamonds), Soldier Field (field, on new Museum Campus land), United
  Center (arena), Navy Pier (a land strip into the lake), O'Hare and Midway
  (same plane, O'Hare 1.5×).
- Street names placed automatically, clear of labels, markers, lanes and
  water. `map.svg` is now v4; v1–v3 regenerate byte-identical;
  network_gen.rs and network.json unchanged.

**Tests:** `streets_sit_under_the_lines_and_ignore_the_pointer`,
`landmarks_are_inert_and_under_the_lines` (map contract, 8/8).

**Checked:** 123 tests, clippy clean, thumbv7em + riscv32imac builds,
regenerating v4 reproduces the committed files exactly.

**Judgment calls for the owner:** Q55–Q60. Reviews pending.

## EXP-1: review fixes (pass 1)

- Code review: no critical findings. Fixed: generator no longer crashes for
  a layout with streets but no landmarks/expressways; deterministic tie order
  in street-label placement (v4 output unchanged); contract test
  `decoration_cannot_reach_page_hooks` (no classes or page ids inside
  #streets/#landmarks, street names stay inside #streets, the street mask is
  used once and only there); clearer assertions; one shared id scanner.
- `.gitignore`: `.DS_Store`, `.claude/worktrees/`.
- Architect review: geography and single-source items logged as Q61–Q65;
  a second map pass is running for them.

**Checked:** 124 tests, clippy, both embedded builds; v4 regenerates
identically.

## EXP-1: map pass 2 (single source, strict build, geography)

- Streets and landmarks now follow the stations: `at("Name|Line")`,
  `line_run()`, each street lists the stations it passes (`through`), each
  landmark its anchor (`near`, dx, dy). The Kennedy and Stevenson are offsets
  of the Blue and Orange Lines; the shoreline comes from the lake outline.
- `tools/mapdeco.py` (new) holds the street/landmark code; station label
  geometry has one source (`label_pos`). `layout_v4.py` imports v3 and
  overrides only what changes (476 → 309 lines).
- Strict build: v4 fails (exit 1, nothing written) if a street misses a
  station, a landmark drifts from its anchor or overlaps a station, label,
  lane or text, or a street name has no room. `--lenient` for drafts.
- Geography: Wrigley Field level with Addison (Red); Cicero passes Midway;
  Michigan meets Lake Shore Dr; United Center east of Damen. Calmer Circle
  Interchange (flat Roosevelt, Dan Ryan at right angles, Stevenson ends at
  the merge). Street names drawn above the water, own inert group.
- Tests: O'Hare plane bigger than Midway's; Wrigley level with Addison;
  Cicero passes Midway and Michigan meets Lake Shore; United Center placement.
  `decoration_cannot_reach_page_hooks` made stricter for the separate
  #streetnames group (no classes or hook ids, own pointer-events none, drawn
  after the water and before the lines, no text left in #streets).

**Checked:** 128 tests, clippy, both embedded builds; v1–v4 regenerate
byte-identical; network tables unchanged.

**Next:** the Manager reviews exp-1 (Q55–Q65) and decides on merging.

## Map v5 (in progress): landmark catalogue and icons

- `tools/icons.py`: 21 simple one-colour icon kinds (ballpark, stadium,
  arena, museum, zoo, park, university, tower, theatre, aquarium,
  planetarium, fountain, monument, temple, conservatory, Ferris wheel,
  beach, market, gate, house, bean); `--sheet` writes a contact sheet.
- `tools/landmarks_v5.py`: 31 landmarks anchored to stations, covering every
  line and branch, with drop priorities for crowded areas; `--check`
  verifies anchors and coverage. Not yet drawn on the map (the map v5 agent
  is integrating them).

## Map v5 (in progress): neighbourhood names

- `tools/neighborhoods_v5.py`: 25 neighbourhood names (Skokie, Evanston,
  Rogers Park, Uptown, Lakeview, Lincoln Park, Wicker Park, Garfield Park,
  Pilsen, Bridgeport, Bronzeville, Woodlawn, …), anchored to stations, big
  (18) and very faint (13% opacity); `--check` tests overlaps against the
  map. Placement was tuned on the v4 geometry; to be re-checked on v5 when
  the map agent integrates it.

## Map v5 (in progress): neighbourhood names, owner revisions

- Heavier, different face for neighbourhood names (Avenir Next / Futura,
  weight 800, 11% opacity, tighter tracking so widths are unchanged), so they
  read as a separate background layer from the station names.
- Names that repeat a station name are back: Rosemont, Jefferson Park, Logan
  Square, Chinatown (29 names in all). Avondale and Wicker Park moved to make
  room.
- Names may sit behind station labels, markers and train lines (owner: they
  live in the background); the check still keeps them off the water, the
  title/legend, landmarks and each other.

**Checked:** `neighborhoods_v5.py --check`: 29 names, 0 problems; preview
render on the v4 map (station names stay readable).

## Map v5: landmarks, runways, Navy Pier, neighbourhoods, compass (exp-1)

Built by three parallel agents (map base, landmarks, neighbourhoods), merged
by the main agent. `tools/layout_v5.py` + `tools/mapdeco_v5.py`; the app now
serves v5. v1–v4 regenerate unchanged; network tables unchanged.

- Streets and expressways removed (owner: only makes sense to scale).
- Landmarks darker and bolder (#77736B, 9 px labels; darker ink on water):
  28 of the 31 catalogue entries drawn (Adler Planetarium, North Park Univ.
  and Chinatown gate left out for room).
- Navy Pier: 124 long with a rounded end and a Ferris wheel.
- Soldier Field on the mainland; the peninsula is gone, shoreline natural.
- Airports as runway diagrams at one scale: O'Hare 8 runways, Midway 5.
- Station labels can flip sides (`LABEL_SIDE`, plus automatic flip when a
  landmark covers one); none needed in the final layout.
- Compass on the lake, top right; subtitle "THE LOOP & BEYOND · LIVE TRAIN
  MAP".
- Line titles: Yellow and Orange moved onto land, Brown away from Montrose
  (Blue); strict check that titles stay off water and labels.
- Neighbourhood names drawn faint under the lines (allowed behind labels and
  lines, per owner); Rosemont moved clear of O'Hare's runways.
- Strict build fails on overlaps among landmarks, runways, pier, names,
  labels, lanes, titles, water and frame (`--lenient` for drafts).

**Tests:** map contract 15: street tests replaced by `served_map_has_no_streets`
(owner removed streets); plane test replaced by runway counts (8/5, O'Hare
footprint > 3× Midway); new compass, Ferris wheel, Soldier Field mainland and
layering tests; decoration hook test now covers landmarks, neighbourhoods
and compass.

**Checked:** 130 tests, clippy, both embedded builds, strict v5 build.

**Not done yet (next session):** architect + code-reviewer pass; landmark
icons may sit on faint neighbourhood names in ~20 places (busy around
Uptown/Edgewater/Lincoln Park); Chinatown gate redraw (Chinese style) and
put back; icons could be larger; Orange Line title spot is acceptable, not
ideal.

## Map revision (owner notes, 2026-12-22): Chinatown gate redrawn

- `tools/icons.py` `gate`: redrawn as a Chinese paifang (Chicago's Chinatown
  Gate on Wentworth): small upper roof with upswept tips on a short neck,
  wide main roof with flaring eaves, lintel with a central name plaque,
  two pillars on plinths. Same box (-0.5, -0.42, 0.5, 0.44), same stroke and
  tint as the other icons. Not on the map yet (Chinatown is still in
  LM_DROP); the landmarks agent puts it back.

**Checked:** contact sheet and 16/24/48 renders; strict v5 build (map
unchanged, gate not drawn yet); clippy; tests (pre-commit).

## Map revision: neighbourhood names horizontal and wrapped

- `tools/neighborhoods_v5.py`: every name horizontal (rotation removed; an
  `angle` now raises). Two-word names wrap onto two lines via tspans,
  centred on the anchor; the overlap box is the upright multi-line box.
- All 29 names re-placed: Rogers Park/Edgewater/Uptown west of the Red/Purple
  line, Avondale/Logan Square/Wicker Park in the open land west of the Blue
  diagonal, Lincoln Park under the Zoo, West Loop between Pink and
  Quincy/Wells, The Loop between Art Institute and Buckingham Fountain.
- `--check` now defaults to layout 5 and also checks v5 decoration (runways,
  Navy Pier, frame); landmark icons may still sit on names.

**Checked:** `neighborhoods_v5.py --check` 29 names / 0 problems; strict v5
build; tests, clippy, both embedded builds.

## Map revision: Navy Pier at the owner's size; Museum Campus and Burnham Harbor

Owner sketch for size, real geography for shape (pier agent + main agent).

- Navy Pier complex on the river's north bank: land-colour pier (30 thick,
  to x 425) with a wider round head; Polk Bros Park (green) at the land end;
  Milton Lee Olive Park (green) to the north across a water inlet, out to
  ~40% of the pier, with Ohio Street Beach (sand) at its south-west corner.
  Ferris wheel 26, a third of the way out; "Navy Pier" label on the pier.
- Museum Campus (reverses v5's "natural shoreline" for this area, owner
  request): Solidarity Dr causeway to the Adler round point, Northerly Island
  (green, sand beach, lagoon), Burnham Harbor labelled on the water
  (quiet two-row water label).
- Adler Planetarium back on the map at the round point (label right,
  `label_gap` per landmark, new optional key in mapdeco_v5).
- New colours, lakefront only: park green #DCE4CF, sand #EDE1BF.
- `check_lakefront` replaces the pier check (land end on land, reaches the
  lake, clear of labels/lanes/titles/compass/river/frame; harbor label on
  open water); lakefront land counts as land; neighbourhood names keep off it.

**Tests:** map contract +2 (`navy_pier_is_a_long_pier_with_its_parks`,
`museum_campus_has_northerly_island_and_burnham_harbor`); none removed.
**Checked:** 132 tests, clippy, both embedded builds, strict v5 build,
neighbourhood and landmark checks.

## Map revision: bigger landmarks, fewer of them, airport squircles, Chinatown back

- `LM_SIZE_SCALE` 1.6 (icons ~18-21 units, were 11-13); labels 10 px (were
  9), weight 400; ink a touch darker (#6E6A62 icons, #67635B labels).
  Labels switch to on-water ink only when a row is mostly on water.
- Dropped for room (owner: drop the less common ones, keep every stadium):
  North Park Univ., Buckingham Fountain, Montrose Beach, Logan Sq. Monument,
  Garfield Park Conservatory, F.L. Wright Home, Douglass Park, Mexican Art
  Museum, IIT. Kept 22, including Wrigley, Rate Field, Soldier Field, United
  Center. Holocaust Museum kept (Yellow's only landmark), moved west of the
  North Branch. Blue (O'Hare branch) counts as covered by the O'Hare runway
  diagram (`AIRPORT_COVER`); `--check` now also tests the drawn set.
- Chinatown back with the new paifang gate, south-west of Cermak-Chinatown
  under Halsted (Orange); Rate Field below it. Soldier Field south of the
  causeway by Burnham Harbor; two-row labels for Field Museum, Soldier Field,
  MSI.
- Airports: runways unchanged, on a light-grey (#E3E0D9) squircle (quarter
  superellipses, n = 5) padded around the runways; checked as part of the
  airport. Midway anchor moved 4 units so its squircle clears Little Village.

**Tests:** map contract +1 (`airports_sit_on_a_lighter_squircle`); none removed.
**Checked:** 133 tests, clippy, both embedded builds, strict v5 build (v1-v4
unchanged), landmark and neighbourhood checks.

## Map revision: three-tier title

- Owner: title "Chicago 'L'" (unchanged, 34), then "THE LOOP" at subtitle
  size (15), then "LIVE TRAIN MAP" smaller (9). "& Beyond" removed.
  New optional `TAGLINE` in the layout, drawn by build_map and included in
  mapdeco_v5's fixed-text overlap check. v1-v4 unchanged.

**Checked:** strict v5 build, 133 tests.

## Map revision: lakefront round 2 (owner feedback)

- Navy Pier complex is one connected landmass like real maps: broad base at
  the shore (pier root + Polk Bros area, a little south of the pier),
  Milton Lee Olive Park as a trapezoid to the north (diagonal west edge from
  the Ohio Street Beach corner, flat north, straight east, out to ~44% of the
  pier), a rectangular slip between it and the pier, closed at its west end.
  Pier body 21 thick with a 32-wide round head; Ferris wheel on the pier root.
- No green or sand anywhere (owner): all lakefront land is the map land
  colour; park/beach/lagoon shapes and colours removed.
- Northerly Island is one stretch (lagoon removed); causeway 12 thick (was 8),
  Adler point radius 13.

**Tests:** pier/campus contract tests updated to the owner's decisions
(beach and lagoon parts no longer required, `!contains("lagoon")`, all
lakefront fills must be land colour); still 133.
**Checked:** 133 tests, clippy, both embedded builds, strict v5 build,
landmark and neighbourhood checks.

## Map revision: Ferris wheel out on the pier; Sears Tower on the right bank

- Ferris wheel moved out along the pier next to "Navy Pier" (x 332, label
  centred at 377); it overhangs the water a little (owner: fine) and is
  drawn darker (#5A564F, optional per-icon ink in mapdeco_v5.icon_svg).
- "Willis Tower" renamed "Sears Tower" (owner); slug `sears-tower`.
  Now on the east bank, between the river and the Loop's Wells St side,
  between Washington/Wells and Quincy/Wells (Wacker & Adams), label left.
- River: v5 overrides v3's RIVER with the confluence and South Branch 5 units
  further west (centre -143, was -138) to make room; still clear of Clinton
  (Green, Blue) and Grand (Blue). Pilsen nudged 3 units west to keep its gap.
  Station geometry and core tables unchanged.

**Checked:** 133 tests, clippy, both embedded builds, strict v5 build (v1-v4
unchanged), landmark and neighbourhood checks.

## EXP-1 review: architect + code-reviewer, reconciled and fixed

Both reviews: nothing blocking; key safety, no_std, page hooks and
reproducibility hold. They agreed on the fallbacks, the stale neighbourhood
check, the served-map trap, stale prose and missing tests; the code-reviewer
also found three real generator bugs.

- Pier head corners were off by one (sharp NE, big round SE): fixed to a
  symmetric round east end; `rounded_closed` now raises on a radius/corner
  count mismatch.
- The Ferris wheel and "Navy Pier" were never checked against each other
  (same tag): explicit check added (verified it fires).
- Landmark labels could sit on neighbourhood names (only icons were meant
  to): now checked in the build and in `neighborhoods_v5.py --check`; Uptown,
  Albany Park, Garfield Park, West Loop and Bronzeville nudged clear.
- `neighborhoods_v5.py --check` used a stale "navy pier" prefix: now uses the
  lakefront tags, same rules as the build (gaps still 3 vs 2).
- Import fallbacks and stand-in icons/catalogues removed: a broken import
  fails the build (output was byte-identical, so they were dead).
- `build_map.py`: only `SERVED_VERSION` (5) writes map.svg, network.json and
  network_gen.rs; older drafts write artifacts only unless `--serve`.
  howto.md updated (v5 commands, checkpoint list).
- Stale prose fixed (natural shoreline, Adler, Chinatown, Willis, dead
  `NAVY_PIER` dict); `esc` escapes `"`.
- Tests: +6 from the code-reviewer (title tiers, Sears Tower east of the
  river, wheel by its name, horizontal names, Chinatown, squircle lighter);
  land-colour test reads the map's own land fill. None removed.
- ROADMAP (architect): EXP-1 row, v5 id contract, planned cp-11 merge
  milestone, cleanup list with status.
- Q66-Q68 opened for the Manager.

**Checked:** 139 tests, clippy, both embedded builds, strict v5 build, v1-v4
artifacts unchanged, landmark and neighbourhood checks.
