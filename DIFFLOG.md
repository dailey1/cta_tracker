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
