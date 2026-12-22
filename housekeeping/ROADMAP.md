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
            + tools/layout_vN.py (schematic x/y, label hints, palette, water)
            + map v5 decoration (EXP-1): tools/mapdeco_v5.py draws and checks
              tools/landmarks_v5.py, tools/neighborhoods_v5.py, tools/icons.py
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
- **[EXP-1, map v5]** Decoration lives in three inert groups, `#neighborhoods`,
  `#landmarks` (airports, Navy Pier, Museum Campus, icons; ids `lm-*`) and
  `#compass`, each with `pointer-events="none"`, no `class` and no page-hook
  id prefix (`st-`, `lbl-`, `seg-`, `segc-`, `line-`). Neighbourhoods and
  landmarks sit after `#water` and before the first `#line-*`. Every
  decoration is anchored to a station (`near="Name|Line"` + dx/dy), never a
  raw coordinate, except the lakefront land (Navy Pier, Museum Campus), which
  is anchored to the drawn shore. The strict build fails on overlaps.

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
| 11 | *(planned)* Merge EXP-1: map v5 into main | 4 checks pass; `build_map.py --version 5` strict build clean and reproduces the committed map.svg/network_gen.rs exactly; network tables byte-identical to cp-10; no file under `crates/core` or `crates/app/src` changed by EXP-1; architect should-fix items closed (see §7); stale Q55–Q60 closed as moot (streets removed); Manager sign-off | `cp-11` |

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
| EXP-1 | `exp-1` | Started as map v4 (streets, landmarks, darker water; `tools/layout_v4.py`, `tools/mapdeco.py`, kept only so v4 regenerates). Now **map v5**, served: no streets (owner); `tools/layout_v5.py` (frame, river shift, lakefront, airports, title tiers, landmark adjustments), `tools/mapdeco_v5.py` (placement, drawing, strict checks), catalogues `tools/landmarks_v5.py` (22 of 31 drawn, all stadiums) and `tools/neighborhoods_v5.py` (29 horizontal names), `tools/icons.py`. Lakefront land (Navy Pier complex, Museum Campus, Northerly Island) in plain land colour; airports on squircles; Sears Tower east of the river. Map contract: 24 tests in `crates/app/tests/map_contract.rs`. | `cp-10` (main) |

Exit criteria for merging an experiment: the four checks, the map builds with
no problems in strict mode, network tables unchanged, Manager sign-off.

**EXP-1 cleanup before merge (architect review, 2026-12-22; status after the main agent's fix pass):**
1. **Done.** Remove the import fallbacks and stand-ins now that the catalogues exist
   (`mapdeco_v5.py` icon/neighbourhood stubs, `layout_v5.py` catalogue
   stubs): a broken import must fail the build, not draw a different map.
2. **Partly done** (prefix fixed; both checks now test landmark labels; gaps still differ, 3 vs 2). One overlap check for neighbourhood names (the build's), not two that
   disagree (`neighborhoods_v5.check` has its own gaps and a stale
   `"navy pier"` prefix).
3. **Done.** Stale docstrings/notes that contradict owner decisions ("natural
   shoreline", Adler "not a peninsula", `NAVY_PIER` wheel spec, Willis).
4. **Done** (code-reviewer added 6). Contract tests for the owner's latest decisions (Sears Tower east of the
   river, names horizontal, title tiers, wheel out on the pier), land colour
   read from `#land` instead of a literal.
5. **Done** (`SERVED_VERSION`, `--serve`). `build_map.py` writes `crates/app/web/map.svg` only for the served
   version, so regenerating an old draft can't replace the served map;
   howto.md's map command updated.

**After merge:** fold `LM_ADJUST` into `landmarks_v5.py` (one place per
landmark position); move the shared geometry helpers v5 borrows from
`mapdeco.py` (v4 streets) into `mapgeom.py`; drop the `fill`/`outer` fields
of lakefront shapes that only existed for green/sand.
