# Chicago 'L' live map

A calm, decorative live map of every CTA 'L' train, drawn as a simple transit
diagram (not to scale). It runs as a small local web server. Train dots sit
on the lines, flash faster as they approach the next station, and glide from
place to place. Closures and blockages from CTA service alerts show on the
map.

**To run it, see [howto.md](housekeeping/howto.md).** In short: put your CTA key in
`api.key`, run `cargo run --release -p cta-app`, and open
<http://127.0.0.1:8080/>.

## Layout

| Path | What |
|---|---|
| `crates/core` | `no_std` + `alloc` library: network model, request specs (never the key), quirk-tolerant CTA parsing, train placement, alert → status mapping, view models. No networking, files or clock, so it can be reused by future microcontroller/PCB firmware. |
| `crates/app` | `std` binary: loads `api.key`, talks HTTP to the CTA, caches, serves the page and JSON. No parsing or placement logic. |
| `crates/app/web` | The page: `index.html`, `app.js`, `app.css`, and `map.svg` (generated). |
| `tools/build_map.py` | **Single source of the schematic layout.** Writes the SVG, `data/network.json` and `crates/core/src/network_gen.rs`, so drawn lines and train dots always agree. |
| `data/cta_l_stops.json` | City of Chicago open-data list of 'L' stops (station ids, names, coordinates). |
| `artifacts/` | Reference map and map drafts for review (`map_vN.svg`, `map_vN_preview.svg` with demo trains). |

## How it works

    browser ──every 30 s (visible tab only)──> /api/snapshot
      app: cache (30 s positions, 5 min alerts; one CTA call shared by
           simultaneous requests) ──> CTA Train Tracker / Customer Alerts
      core: classify errors → parse → place each train on a segment
            (at station, or fraction + lane) → map alerts → Snapshot JSON
    browser: puts each dot on the exact SVG lane path it belongs to

The key is added to Train Tracker requests in exactly one function
(`crates/app/src/transport.rs`). HTTP client errors, which embed the URL, are
never formatted. HTTP client logging is pinned to `warn`, and tests check
that the key never reaches logs or responses.

## Checks

```sh
cargo test
cargo clippy --all-targets -- -D warnings
cargo build -p cta-core --target thumbv7em-none-eabihf
cargo build -p cta-core --target riscv32imac-unknown-none-elf
```

## Project documents

- [SPEC.md](SPEC.md): requirements and acceptance criteria
- [ROADMAP.md](housekeeping/ROADMAP.md): architecture and milestones
- [DIFFLOG.md](housekeeping/DIFFLOG.md): what each commit added and tested, and what comes next
- [TESTING.md](TESTING.md): acceptance criteria mapped to tests
- [questions.md](housekeeping/questions.md): open questions, defaults in use, and decisions
- [howto.md](housekeeping/howto.md): running and using the page

Station data: City of Chicago Data Portal. Train data: CTA Train Tracker and
Customer Alerts APIs. This project is not affiliated with the CTA.
