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
