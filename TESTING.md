# Test plan

Maps each SPEC.md acceptance criterion to its test. Planned by the code-reviewer
agent and kept up to date by the main agent.
Status: **in place** = runs in `cargo test` today · **planned** = scheduled
for the milestone shown (see ROADMAP.md) · **manual** = visual/browser check.

All tests use fake responses from `crates/core/tests/fixtures/`. No test
needs the network or reads `api.key`. Any key-like value in a test is
`FAKE_KEY_DO_NOT_USE`.

## Architecture & key safety
| Criterion | Test | Status |
|---|---|---|
| core is `#![no_std]` | core/tests/architecture_guards.rs `core_declares_no_std` | in place |
| core has no std / network / file / clock use | architecture_guards.rs `core_source_uses_no_std_io_network_or_clock` | in place |
| core builds for thumbv7em-none-eabihf | `cargo build -p cta-core --target thumbv7em-none-eabihf` (run at every checkpoint) | in place (command) |
| key never hardcoded/committed | app/tests/no_hardcoded_key.rs (scans repo, never opens api.key) | in place |
| fixtures are valid / intentionally malformed | core/tests/fixtures_valid.rs | in place |
| request specs never contain the key | core/tests/request.rs | planned (cp-3) |
| logs never contain key or full URL | app/tests/logging_no_key.rs (fake key through failing fake transport) | planned (cp-5) |
| no endpoint response contains the key | app/tests/endpoints_no_key.rs | planned (cp-5) |
| `ApiKey` Debug/Display redacted | app key unit tests | planned (cp-5) |
| missing/empty api.key → clear exit, no contents echoed | app/tests/key_loading.rs (temp files) | planned (cp-5) |
| app holds no parsing logic | review checklist + app depends on core parse API only | planned (review) |

## Parsing & errors (core)
| Criterion | Fixture(s) | Status |
|---|---|---|
| positions parse (multi-route, strings-as-numbers) | positions_normal.json | planned (cp-3) |
| `train` as single object | positions_single_train_object.json | planned (cp-3) |
| route without `train` (overnight) = empty, not error | positions_empty_route.json | planned (cp-3) |
| delayed / approaching flags | positions_delayed.json, positions_approaching.json | planned (cp-3) |
| arrivals parse; none → "No upcoming trains" | arrivals_normal.json, arrivals_none.json | planned (cp-3) |
| errCd ≠ 0 → `ErrorClass::Cta` | error_invalid_key.json, error_limit_exceeded.json | planned (cp-3) |
| malformed / truncated → `Malformed` | malformed_syntax.json, malformed_truncated.json | planned (cp-3) |
| timeout / HTTP 500 / network → own classes | synthetic `TransportOutcome` | planned (cp-3) |
| slow (> 5 s) flagged, success kept | synthetic elapsed | planned (cp-3) |

## Placement, style, time (core)
| Criterion | Status |
|---|---|
| within 150 m of station → AtStation (next and previous) | planned (cp-4) |
| in transit → segment + fraction ∈ [0,1], non-decreasing as train nears next | planned (cp-4) |
| lane = right of travel, incl. Loop and junctions (Green branches, Loop tails) | planned (cp-4) |
| flash period 2000 → 500 ms, monotonic | planned (cp-4) |
| delayed → ring; data older than 300 s hidden | planned (cp-4) |
| line with no trains → no dots, no error | planned (cp-4) |
| CST/CDT label by US DST rule (boundary dates) | planned (cp-2) |
| network tables: 144 stations, segment counts per line, lookups | planned (cp-2) |

## Alerts (core)
| Criterion | Fixture | Status |
|---|---|---|
| single station → closed (ring + ✕) | alerts_station_closed.json | planned (cp-7) |
| stretch → partial (dashed) | alerts_partial_delay_stretch.json | planned (cp-7) |
| no service → hatched + banner text | alerts_no_service.json | planned (cp-7) |
| route-only → line note, not guessed onto map | alerts_line_wide.json | planned (cp-7) |
| elevator alerts → popup only | alerts_elevator.json | planned (cp-7) |

## Server (app)
| Criterion | Status |
|---|---|
| binds 127.0.0.1:8080 by default; `--bind/--port` override | planned (cp-5) |
| `/health` JSON without key/URLs | planned (cp-5) |
| caches 30 s / 30 s / 5 min; concurrent requests → one CTA call | planned (cp-5) |
| no CTA call without a browser request | planned (cp-5) |
| CTA failure → 503 with error class | planned (cp-5) |
| every SVG lane path exists for every core segment (map contract) | planned (cp-6) |

## Browser (manual checklist, cp-6/cp-7)
- [ ] palette: off-white land, gray water, faded lines, bright dots
- [ ] at-station solid dot; in-transit smaller/dimmer, flashing faster near the next station
- [ ] hover popup; click pins; click-outside/Esc closes; "All times CST/CDT"
- [ ] tab hidden → polling stops; shown → immediate refresh
- [ ] CTA down → whole map faint + full-screen warning; server down → banner
- [ ] "Last updated" small translucent text bottom-right
- [ ] zoom/pan from 1280×800 to 4K
