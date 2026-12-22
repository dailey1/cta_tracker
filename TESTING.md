# Test plan

Maps each SPEC.md acceptance criterion to its test. Planned by the code-reviewer
agent and kept up to date by the main agent.
Status: **in place** = runs in `cargo test` today · **planned** = scheduled
for the milestone shown (see housekeeping/ROADMAP.md) · **manual** = visual/browser check.

All tests use fake responses from `crates/core/tests/fixtures/`. No test
needs the network or reads `api.key`. Any key-like value in a test is
`FAKE_KEY_DO_NOT_USE`.

## Architecture & key safety
| Criterion | Test | Status |
|---|---|---|
| core is `#![no_std]` | core/tests/architecture_guards.rs `core_declares_no_std` | in place |
| core has no std / network / file / clock use | architecture_guards.rs `core_source_uses_no_std_io_network_or_clock` | in place |
| core builds for thumbv7em-none-eabihf | `cargo build -p cta-core --target thumbv7em-none-eabihf` (run at every checkpoint) | in place (command) |
| core builds for riscv32imac-unknown-none-elf (ESP32-C5, Q37) | `cargo build -p cta-core --target riscv32imac-unknown-none-elf` (run at every checkpoint) | in place (command) |
| key never hardcoded/committed | app/tests/no_hardcoded_key.rs (scans repo, never opens api.key) | in place |
| fixtures are valid / intentionally malformed | core/tests/fixtures_valid.rs | in place |
| request specs never contain the key | core/tests/request_error.rs | in place |
| logs never contain key or full URL | app/tests/key_leak.rs (real transport → local fake CTA, logs captured at trace) | in place |
| no endpoint response contains the key | app/tests/key_leak.rs | in place |
| `ApiKey` Debug/Display redacted | app/tests/key_and_options.rs | in place |
| missing/empty api.key → clear error, no contents echoed | app/tests/key_and_options.rs (temp files) | in place |
| app holds no parsing logic | review checklist + app depends on core parse API only | in place (architect + reviewer pass, cp-8) |

## Parsing & errors (core)
| Criterion | Fixture(s) | Status |
|---|---|---|
| positions parse (multi-route, strings-as-numbers) | positions_normal.json | in place (parse.rs / request_error.rs) |
| `train` as single object | positions_single_train_object.json | in place (parse.rs / request_error.rs) |
| route without `train` (overnight) = empty, not error | positions_empty_route.json | in place (parse.rs / request_error.rs) |
| delayed / approaching flags | positions_delayed.json, positions_approaching.json | in place (parse.rs / request_error.rs) |
| arrivals parse; none → "No upcoming trains" | arrivals_normal.json, arrivals_none.json | in place (parse.rs / request_error.rs) |
| errCd ≠ 0 → `ErrorClass::Cta` | error_invalid_key.json, error_limit_exceeded.json | in place (parse.rs / request_error.rs) |
| malformed / truncated → `Malformed` | malformed_syntax.json, malformed_truncated.json | in place (parse.rs / request_error.rs) |
| timeout / HTTP 500 / network → own classes | synthetic `TransportOutcome` | in place (parse.rs / request_error.rs) |
| slow (> 5 s) flagged, success kept | synthetic elapsed | in place (parse.rs / request_error.rs) |

## Placement, style, time (core)
| Criterion | Status |
|---|---|
| within 150 m of station → AtStation (next and previous) | in place (placement.rs) |
| in transit → segment + fraction ∈ [0,1], non-decreasing as train nears next | in place (placement.rs) |
| in transit drawn at midpoint (`t` = 0.5) whatever the fraction; at-station `t` unchanged (0/1) | in place (placement.rs) |
| lane = right of travel, incl. Loop and junctions (Green branches, Loop tails) | in place (placement.rs) |
| pulse period: stopped 3000 ms, moving 1000 ms (stopped slower), in style + snapshot JSON | in place (placement.rs) |
| delayed → ring; data older than 300 s hidden | in place (placement.rs) |
| line with no trains → no dots, no error | in place (placement.rs) |
| CST/CDT label by US DST rule (boundary dates) | in place (network.rs / time.rs) |
| network tables: 144 stations, segment counts per line, lookups | in place (network.rs / time.rs) |

## Alerts (core)
| Criterion | Fixture | Status |
|---|---|---|
| single station → closed (ring + ✕) | alerts_station_closed.json | in place (core/tests/status.rs) |
| stretch → partial (dashed) | alerts_partial_delay_stretch.json | in place (core/tests/status.rs) |
| no service → hatched + banner text | alerts_no_service.json | in place (core/tests/status.rs) |
| route-only → line note, not guessed onto map | alerts_line_wide.json | in place (core/tests/status.rs) |
| elevator alerts → popup only | alerts_elevator.json | in place (core/tests/status.rs) |

## Server (app)
| Criterion | Status |
|---|---|
| binds 127.0.0.1:8080 by default; `--bind/--port` override | in place (routes.rs / key_and_options.rs) |
| `/health` JSON without key/URLs | in place (routes.rs / key_and_options.rs) |
| caches 30 s / 30 s / 5 min; concurrent requests → one CTA call | in place (routes.rs / key_and_options.rs) |
| no CTA call without a browser request | in place (routes.rs / key_and_options.rs) |
| CTA failure → 503 with error class | in place (routes.rs / key_and_options.rs) |
| every SVG lane path exists for every core segment (map contract) | in place (app/tests/map_contract.rs) |
| lane paths run with travel (`-f` a→b, `-r` b→a) on the right-hand side | in place (map_contract.rs) |
| a failed CTA call is shared by waiting requests (10 s; alerts 60 s); dead alerts never delay trains | in place (routes.rs) |
| arrivals globally rate-limited (burst 8, 20/min); cached stations still served | in place (routes.rs) |
| unknown Host header → 421; IPs/localhost/`--allow-host` names accepted | in place (routes.rs, key_and_options.rs) |
| redirects never followed; log pin survives `RUST_LOG` sub-target/span directives | in place (key_leak.rs) |

## Core additions (cp-8)
| Criterion | Status |
|---|---|
| every Loop line (Brn/Org/P/G/Pink) gets the right segment + lane | in place (placement.rs) |
| short Loop segments keep an in-transit stretch (radius ≤ ⅓ segment) | in place (placement.rs) |
| trains never shown stopped at closed State/Lake | in place (placement.rs) |
| odd `ImpactedService` shapes keep the other alerts; Purple Express alerts requested | in place (parse.rs) |
| `isFlt` predictions not shown | in place (arrivals_view.rs) |

## Browser (checked in headless Chrome via a CDP script against live data, cp-6)
- [x] palette: off-white land, gray water, faded lines, bright dots
- [x] at-station full dot pulsing 3 s with a nose toward its exit; in-transit smaller dot at the segment midpoint pulsing 1 s with a comet tail back along its lane; phases staggered; tails follow trains after a poll (rev 2, CDP check: 57 trains, 0 mismatches, no JS errors)
- [x] hover popup; click pins; click-outside/Esc closes; "All times CST/CDT"
- [~] tab hidden → polling stops; shown → immediate refresh (cp-8: simulated hide/show ×4 while a poll was in flight → no extra poll loops; a real hidden tab not checked)
- [x] CTA down → whole map faint + full-screen warning; server down → banner
- [x] "Last updated" small translucent text bottom-right
- [x] zoom/pan from 1280×800 to 4K

Not yet automated in the browser: tab-hidden pause (code path reviewed), the
server-down banner (needs the server killed mid-session). Both are on the
manual list for the Manager.
