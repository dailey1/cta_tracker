# ROADMAP: CTA 'L' tracker

Written by the architect agent (2026-12-21) and saved by the main agent.
Main-agent changes to the architect's draft are marked **[changed]** with the
reason. Ground truth: CLAUDE.md, SPEC.md, questions.md. The per-commit
history is in DIFFLOG.md.

Every milestone ends in one commit named `Checkpoint N: <title>`, tagged
`cp-N`. A checkpoint is only made when all four checks pass:

    cargo test
    cargo clippy --all-targets -- -D warnings
    cargo build -p cta-core --target thumbv7em-none-eabihf
    cargo build -p cta-core --target riscv32imac-unknown-none-elf

**Soft restart:** `git checkout cp-N` to look around, or
`git switch -c recover cp-N` to keep working from the last good point.
Map redesigns (`artifacts/map_vN.svg`) may land at any time as
`Map vN: <what changed>` commits. They never block other work.

## 1. System design

### Data flow
    data/cta_l_stops.json (open data: ids, names, lat/lon)
            + layout in tools/build_map.py (schematic x/y, label hints)
            │
            └─ tools/build_map.py ──> data/network.json        (readable dump)
                                  ──> crates/core/src/network_gen.rs (static tables)
                                  ──> crates/app/web/map.svg   (served)
                                  ──> artifacts/map_vN.svg     (review copy)

    browser ──/api/snapshot──> app ──(cache miss)──> CTA
                                 │  bytes + elapsed
                                 v
                               core: classify → parse → place → map alerts → Snapshot
                                 │  serde_json (Snapshot)
                                 v
                              browser: positions dots on SVG lane paths by id

**[changed]** Instead of a `build.rs` that parses network.json, the one
generator writes the Rust tables directly into
`crates/core/src/network_gen.rs` (committed, marked "generated"). Reasons:
there's no JSON build-dependency for the microcontroller crate, the build is
simpler, and the same `map_contract` test still catches drift between the SVG
and the core tables. The generator validates the data itself (unique ids,
every station resolved from open data, only 0/45/90° runs) and fails loudly.

### SVG id contract (keeps lines and dots in agreement)
- Hidden lane path per segment and direction: `seg-<line>-<a>-<b>-f` (drawn
  a→b, offset to the right of a→b) and `seg-<line>-<a>-<b>-r` (b→a, offset
  to the right of b→a). Here `a < b` by map id.
- Hidden centerline per segment, `segc-<line>-<a>-<b>`, used to draw the
  dashed/hatched blockage overlay.
- **[cp-10]** Purple paths on the express stretch (Howard–Loop, visible and
  hidden) carry `class="pexp"`; the page fades them via `#line-P.pexp-off`.
  A static `#legend` group sits in the lake. The viewBox is fitted around
  all content with a 44-unit margin (map v3, `tools/layout_v3.py`).
- Station marker group: `st-<mapid>`, with `data-name` and `data-lines`.
  Station label: `lbl-<mapid>`.
- An in-transit dot goes at `getPointAtLength(fraction * length)` on the
  lane path. An at-station dot goes at the lane path's endpoint.
- The visible line art is drawn separately (one smooth path per route,
  two lanes), so shared track is never drawn twice.

### Rendering decision
A pre-rendered static SVG, inlined into `index.html` at load. The browser
only adds dots, classes and popups. Zoom and pan change the viewBox in plain
JS.

## 2. crates/core (no_std + alloc)
Dependencies: `serde` (no default features; derive + alloc), `serde_json`
(no default features; alloc), `libm`.

| Module | Contents |
|---|---|
| `ids` | `LineId`, `MapId(u32)`, `SegmentId { line, a, b }` |
| `network` + `network_gen` | static stations, lines, segments, lookups |
| `geo` | local-meters projection (fixed cos 41.88°), distance, point-to-segment, bearing |
| `time` | `CtaTime` parsing (naive Central), seconds between, `zone_label` CST/CDT by the US rule |
| `config` | thresholds: 150 m, 5 s slow, 10 s timeout, flash 2000→500 ms, stale train 300 s, cache TTLs |
| `request` | `RequestSpec` for positions / arrivals / alerts. **Never contains the key.** |
| `parse` | quirk-tolerant deserializers: one-or-many, string numbers, missing `train` |
| `error` | `TransportOutcome`, `ErrorClass { Timeout, Network, Http, Cta, Malformed }`, `Latency { Ok, Slow }` |
| `placement` | `TrainPlacement { AtStation, InTransit { segment, fraction, lane } }` |
| `style` | flash period, dot style |
| `status` | alerts → station / segment / line status |
| `snapshot` | `Snapshot` view model (Serialize), `ArrivalsView` |

### Placement algorithm **[changed]**
The architect proposed per-`trDr` stop patterns. The meaning of `trDr` for
each line can't be checked offline, so the direction comes from geometry and
heading instead. That works on every line, including the Loop, and needs no
per-line direction data:
1. Candidate segments are this line's segments that touch `nextStaId`. Unknown
   station → train skipped (counted).
2. If the train is within 150 m of `next` (or of the far end of the
   nearest candidate segment, since CTA updates nextSta on departure) →
   `AtStation`. The lane comes from comparing the train's `heading` with the
   segment's bearing.
3. Otherwise `prev` = the candidate segment's other end that the train is
   nearest to (point-to-segment distance). Then
   `fraction = clamp(1 − d(train,next)/d(prev,next), 0, 1)`, which never
   decreases as the train approaches. The lane is `Forward` if prev→next = a→b.
4. Flash period = 2000 − 1500·fraction ms. Delayed → ring. Data older than
   300 s → hidden.

### Alert mapping
Only structured `ImpactedService` entries are used. **[cp-10]** Elevator,
escalator and facility alerts are dropped everywhere (Q9). Station states:
`closed` (dashed ✕), `long_term` (faded at 30%: an end date 30+ days from start, or no end date
and active 30+ days, plus
static State/Lake; Q6/Q35), `unclear` (faint amber ring + headline in the
popup with CTA's short description; Q2/Q36/Q48), `notice` (popup only, for stations on a drawn stretch). A
run of consecutive stations → partial (dashed) or no service (hatched +
banner). Line-wide alerts go in the banner by the Q17 rule.

### Purple Express band **[cp-10]**
Lit while a Purple train is placed south of Howard (not standing at Howard),
held 10 min after the last one by CTA timestamps (Q10/Q39). The hold state
(`PexpBand`) is kept by the caller, so core has no clock. Follow-ups: put a
per-segment `pexp` flag into the generated data (the LED map will need it;
today the map class and core's latitude rule are kept equal by a contract
test), and merge `build_snapshot` / `build_snapshot_with` into one builder.

## 3. crates/app (std)
axum + tokio, reqwest (rustls, connect 5 s / total 10 s), tracing.
- `key`: `ApiKey` newtype with redacting Debug/Display and no Serialize.
  Missing or empty `api.key` → exit with a message that never shows contents.
- `transport`: the only place `key=` is added. Errors become
  `TransportOutcome` immediately and are never formatted (reqwest errors
  include the URL).
- `cache`: one mutex-guarded slot per endpoint, so concurrent requests share
  one CTA call. Polling is browser-driven.
- `routes`: `/`, static assets, `/api/snapshot`, `/api/arrivals/{mapid}`,
  `/health`. CTA failure → 503 `{error, last_ok}`.
- Logging filter forces `hyper=warn,reqwest=warn` whatever `RUST_LOG` says.

## 4. Milestones

| # | Goal | Exit criteria | Tag |
|---|---|---|---|
| 0 | Spec, agents, questions log | done | `cp-0` |
| 1 | Network data + first schematic map | all 8 lines + Purple Express from open-data ids; generator validates; SVG follows the id contract; palette per SPEC; roadmap; toolchain file; 3 checks pass | `cp-1` |
| 2 | Core static model | generated tables compile; tests: counts per line, lookups, unknown id, DST, CtaTime; thumb build | `cp-2` |
| 3 | Core parsing + errors | fixture tests incl. single-object `train`, missing `train`, string numbers, `errCd≠0`, malformed, HTTP 500, timeout; request specs contain no key | `cp-3` |
| 4 | Core placement + snapshot | at-station / in-transit / monotonic fraction / junction / Loop / terminal / flash / stale tests | `cp-4` |
| 5 | App server | fake-transport tests: TTL cache, single-flight, no calls without requests, 503 classes, /health, missing key, key-leak tests, `--bind/--port` | `cp-5` |
| 6 | Live page | map contract test; dots on lanes; popups (hover / pin / Esc), next 3 arrivals, CST/CDT note; visibility pause; CTA-down fade + overlay; slow note; server-down banner; zoom/pan | `cp-6` |
| 7 | Alerts → blockages | core status tests; ring + ✕, dashed, hatched + banner | `cp-7` |
| 8 | Polish + docs | README, howto.md, architect + reviewer pass clean | `cp-8`, `v0.1` |
| 9 | Map v2 + train dots rev 2 | landscape NYC-style map; comet tails, two flash rates, midpoint drawing | `cp-9` |
| 10 | Map v3 + page polish + alert states | 4 checks pass; map contract incl. pexp tag + legend; status tests (elevator dropped, long_term/closed/unclear/notice, Purple Express hold); 12-hour clock tests; routes assert 15 s refresh and 45/min burst 12 | `cp-10` |

Milestones 2–4 depend only on fixtures. Milestone 6 needs a map that follows
the id contract, not an approved one.

## 5. Risks
- **Key leaks** through transport error text or dependency debug logs →
  errors are never formatted, the log filter is forced, and leak tests run
  with a fake key.
- **CTA JSON quirks** → quirk deserializers, with a fixture for each.
- **SVG/data drift** → the contract test runs in `cargo test`.
- **Alert Impact strings unverified** → structured fields only. Anything
  unknown becomes a line note.
- **Microcontroller heap** (positions JSON is ~60 KB) is acceptable for now.
  Streaming parse is a later option.

## 6. TRANSFERRING TO HARDWARE

Planned, not started. Decisions so far come from questions.md (Q7, Q25, Q26,
Q37, Q38).

- **Board:** ESP32-C5 (probably), RISC-V `riscv32imac-unknown-none-elf`.
  `cta-core` already builds for it unchanged (checked 2026-12-21). Firmware
  needs nothing from `artifacts/` or `crates/app`.
- **LEDs:** RGB. Two per station and two per segment, one per direction.
  Transfer-station layout (one pair per station or per line) to settle when
  the board is drawn.
- **Steps, in order:**
  1. RISC-V target added to the required checks (Q37, done 2026-12-21).
  2. Core occupancy API: for each station and segment, per direction, which
     line's train (if any) is there. Pure function of a placed snapshot, so
     the web page and the board show the same thing. Tested on the host.
  3. LED map: a generated table from station/segment + direction to LED
     index, made by `tools/build_map.py` (same single source as the SVG).
  4. RGB LED driver (e.g. WS2812-style chain over the RMT/SPI peripheral, or
     an I²C/SPI LED driver chip; chosen with the PCB). Line colours from the
     same palette as the map.
  5. Firmware crate (`crates/firmware`, `no_std`, esp-hal): Wi-Fi, HTTPS to
     the CTA, key in flash storage (never in source), poll, parse with core,
     drive LEDs.
- **Risks:** RAM for the ~60 KB positions JSON plus TLS buffers (a streaming
  parse may be needed); HTTPS certificate handling on the device; keeping the
  key off the source tree on the board too.

## 7. Experiments

| Campaign | Branch | What | Revert point |
|---|---|---|---|
| EXP-1 | `exp-1` | Map v4: streets (13 + 4 expressways), landmarks, darker water. Streets and landmarks are anchored to stations (`through=[...]`, `near=...`) in `tools/layout_v4.py`; drawing and checks in `tools/mapdeco.py`. `build_map.py --version 4` fails if a street misses a named station or a landmark overlaps anything (`--lenient` for drafts). | `cp-10` (main) |

Exit criteria for merging an experiment: the four checks, the map builds with
no problems in strict mode, network tables unchanged, Manager sign-off.
