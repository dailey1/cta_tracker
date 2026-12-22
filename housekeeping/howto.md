# How to view the live map on localhost

## 1. One-time setup

1. **Rust**: install from <https://rustup.rs> if `cargo --version` doesn't work.
   The repo's `rust-toolchain.toml` picks the right toolchain automatically.
2. **CTA API key**: apply for a free Train Tracker key at
   <https://www.transitchicago.com/developers/traintrackerapply/>.
3. **Put the key in `api.key`** at the repo root, on one line, with nothing
   else in the file:

   ```sh
   cd ~/Projects/cta_tracker
   printf '%s\n' 'PASTE-YOUR-KEY-HERE' > api.key
   ```

   `api.key` is in `.gitignore`. The app reads it when it starts, and it never
   appears in logs, URLs that get logged, or the browser.

## 2. Start the server

```sh
cd ~/Projects/cta_tracker
cargo run --release -p cta-app
```

The first build takes a minute or two. When you see

```
INFO CTA 'L' map at http://127.0.0.1:8080/
```

open **<http://127.0.0.1:8080/>** in your browser. Press **Ctrl-C** in the
terminal to stop the server.

Options:

| Option | Default | Use |
|---|---|---|
| `--port 9000` | `8080` | if 8080 is taken |
| `--key-file path/to/key` | `api.key` | key stored elsewhere |
| `--bind 0.0.0.0` | `127.0.0.1` | let other devices on your home network see it (e.g. the Raspberry Pi later). There's no login, so only do this on a network you trust. |
| `--allow-host trainpi.local` | (none) | open the page by a hostname rather than an IP address. IP addresses and `localhost` always work; other names are refused unless listed (repeatable). |

For example: `cargo run --release -p cta-app -- --port 9000`

## 3. Using the page

| Do | Result |
|---|---|
| Hover a train dot | line, run number, destination, next station, delayed flag |
| Hover a station | its lines, the next 3 arrivals, any train-service alert there |
| Click a dot or station | the popup stays until you click elsewhere or press **Esc** |
| Scroll | zoom around the cursor |
| Drag | pan |
| Double-click / **Reset view** | back to the whole map |

**What you're seeing**
- **Darker dot with a soft halo and a small pointer**: a train stopped at a
  station (slow pulse; the pointer shows its direction).
- **Brighter dot with a fading comet tail**: a train between stations, drawn
  halfway along (quicker pulse; the tail trails behind it). Dots glide to
  their new spot every 15 s.
- **Ring around a dot**: CTA reports that train as delayed.
- **Dashed stretch of line**: delays or reroutes there.
- **Hatched gray stretch, plus a banner at the top**: no service there.
- **Hollow dashed station with ✕**: station closed for now.
- **Faded station**: closed long-term (30+ days; State/Lake until 2029).
  A closure posted with no end date keeps the ✕ for its first 30 days.
- **Faint amber ring around a station**: a service alert mentions it; hover
  for the text.
- **Faded purple stretch Howard–Loop**: no Purple Express running.
- A small legend sits in the lake, lower right.
- **Lower-right corner**: when the data was last updated, in Central time
  (CST/CDT), whatever your computer's time zone.

**When something's wrong**
- **The whole map fades out with "Connection to the CTA is down"**: the CTA
  isn't answering, or it rejected the request. If it persists, see
  Troubleshooting below.
- **A banner says "Can't reach the local server"**: the server stopped. The
  last dots stay, dimmed. Start the server again and the page recovers by
  itself.
- **"CTA responding slowly"** (lower left): the data is fine, it just took
  more than 5 s.

The page only asks for data while its tab is visible. A hidden tab makes no
CTA requests.

## 4. Troubleshooting

| Message in the terminal | Fix |
|---|---|
| `API key file not found: api.key` | Create `api.key` (step 1.3), or run from the repo root |
| `API key file is empty` / `must contain only the key` | Put just the key on one line |
| `cannot listen on 127.0.0.1:8080` | Something else uses the port: add `-- --port 9000` |
| `WARN CTA request failed endpoint="positions" error="cta"` | The CTA refused the request: check that `api.key` holds a valid key and that today's calls are under the 100k/day limit. (The page only says the connection is down.) |
| `... error="timeout"` / `"network"` | No internet, or the CTA is down. The page retries every 30 s. |
| Browser shows `unknown host (start with --allow-host NAME ...)` | You opened it by a hostname: add `--allow-host thatname`, or use the IP address |
| Station popup says "Busy, try again in a moment" | Arrivals are rate-limited to protect your daily CTA quota; wait a few seconds |

Health check: <http://127.0.0.1:8080/health> shows whether the server is up
and when it last got good data.

## 5. For development

```sh
cargo test                                            # all tests (fake CTA data, no network, no key)
cargo clippy --all-targets -- -D warnings
cargo build -p cta-core --target thumbv7em-none-eabihf   # core still builds for the microcontroller
cargo build -p cta-core --target riscv32imac-unknown-none-elf  # ...and for the ESP32-C5
python3 tools/build_map.py --version 5                # after changing the map → served map.svg, core tables, artifacts/map_v5.svg
python3 tools/landmarks_v5.py --check                 # landmark catalogue: anchors and line coverage
python3 tools/neighborhoods_v5.py --check             # neighbourhood names: overlaps
```

Older drafts (`--version 1` to `4`) only rewrite their own `artifacts/map_vN.svg`;
they never replace the served map unless you add `--serve`.

**Roll back to a known-good checkpoint:** `git tag` lists `cp-0` … `cp-10` (EXP-1 lives on branch `exp-1`).
`git switch -c recover cp-6` starts a branch from that checkpoint. DIFFLOG.md
says what each checkpoint contains.
