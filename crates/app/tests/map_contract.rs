//! The served SVG and core's network tables must agree: every segment has
//! both lane paths and a centreline, every station has a marker and label,
//! and there is nothing extra. Catches a map that wasn't regenerated.
use std::collections::BTreeSet;

use cta_core::network;

const MAP: &str = include_str!("../web/map.svg");

fn ids_with_prefix(prefix: &str) -> BTreeSet<String> {
    ids_in(MAP, prefix)
}

#[test]
fn every_segment_has_lane_paths_and_nothing_extra() {
    let mut expect_lanes = BTreeSet::new();
    let mut expect_center = BTreeSet::new();
    for s in network::segments() {
        let stem = s.id().to_string();
        expect_lanes.insert(format!("seg-{stem}-f"));
        expect_lanes.insert(format!("seg-{stem}-r"));
        expect_center.insert(format!("segc-{stem}"));
    }
    assert_eq!(ids_with_prefix("seg-"), expect_lanes, "lane paths differ from core segments: re-run tools/build_map.py");
    assert_eq!(ids_with_prefix("segc-"), expect_center);
}

#[test]
fn every_station_has_marker_and_label() {
    let expect_st: BTreeSet<String> = network::stations().iter().map(|s| format!("st-{}", s.id)).collect();
    let expect_lbl: BTreeSet<String> = network::stations().iter().map(|s| format!("lbl-{}", s.id)).collect();
    assert_eq!(ids_with_prefix("st-"), expect_st);
    assert_eq!(ids_with_prefix("lbl-"), expect_lbl);
}

#[test]
fn map_has_page_hooks_and_no_demo_trains() {
    for id in ["cta-map", "trains", "status", "segments", "stations", "labels", "line-Red", "hatch"] {
        assert!(MAP.contains(&format!("id=\"{id}\"")), "map is missing #{id}");
    }
    assert!(!MAP.contains("demo-trains"), "the served map must not contain demo trains");
}

/// Points of a path's `d` (pairs of numbers, in order; good for M/L/Q).
fn path_points(id: &str) -> Vec<(f32, f32)> {
    let needle = format!("id=\"{id}\" d=\"");
    let i = MAP.find(&needle).unwrap_or_else(|| panic!("no path {id}")) + needle.len();
    let d = &MAP[i..i + MAP[i..].find('"').unwrap()];
    let nums: Vec<f32> = d
        .split(|c: char| c.is_ascii_alphabetic() || c == ' ' || c == ',')
        .filter(|s| !s.is_empty())
        .map(|s| s.parse().unwrap_or_else(|_| panic!("{id}: bad number {s}")))
        .collect();
    nums.chunks(2).map(|c| (c[0], c[1])).collect()
}

fn dist(a: (f32, f32), b: (f32, f32)) -> f32 {
    (a.0 - b.0).hypot(a.1 - b.1)
}

/// Lane paths run in the direction of travel (`-f`: a→b, `-r`: b→a) and sit
/// to the right of it. JS walks trains along the path from its start, so a
/// redesign that flips or mirrors a lane would put dots on the wrong side or
/// glide them backwards.
#[test]
fn lane_paths_run_with_travel_and_sit_on_the_right() {
    for s in network::segments() {
        let stem = s.id().to_string();
        let c = path_points(&format!("segc-{stem}"));
        let (c0, c1, cz, cy) = (c[0], c[1], c[c.len() - 1], c[c.len() - 2]);
        for (suffix, start, next, end) in [("f", c0, c1, cz), ("r", cz, cy, c0)] {
            let lane = path_points(&format!("seg-{stem}-{suffix}"));
            let (l0, lz) = (lane[0], lane[lane.len() - 1]);
            assert!(dist(l0, start) < dist(l0, end), "seg-{stem}-{suffix} must start at its departure end");
            assert!(dist(lz, end) < dist(lz, start), "seg-{stem}-{suffix} must end at its arrival end");
            // Right of travel in SVG coordinates (y down): normal (-dy, dx).
            let (dx, dy) = (next.0 - start.0, next.1 - start.1);
            let side = (l0.0 - start.0) * -dy + (l0.1 - start.1) * dx;
            assert!(side > 0.0, "seg-{stem}-{suffix} must be offset to the right of travel (side {side})");
        }
    }
}

/// Purple Express contract: the page fades the Howard-to-Loop stretch when no
/// express trains run, so every Purple path there (visible lanes in
/// `#line-P`, hidden lane paths and centrelines) carries `class="pexp"`, and
/// nothing on the Linden–Howard local stretch does.
#[test]
fn purple_express_stretch_is_tagged_pexp_and_only_south_of_howard() {
    use cta_core::ids::{LineId, MapId};

    // Visible line art: some #line-P lanes are pexp, some (Linden–Howard) are not.
    let start = MAP.find("id=\"line-P\"").expect("#line-P group");
    let group = &MAP[start..start + MAP[start..].find("</g>").expect("end of #line-P")];
    assert!(group.contains("class=\"lane pexp\""), "#line-P has no pexp lanes");
    assert!(group.contains("class=\"lane\""), "#line-P local (Linden–Howard) lanes must not be pexp");
    for other in ["line-Red", "line-Brn", "line-Y"] {
        let s = MAP.find(&format!("id=\"{other}\"")).unwrap();
        let g = &MAP[s..s + MAP[s..].find("</g>").unwrap()];
        assert!(!g.contains("pexp"), "#{other} must not carry pexp");
    }

    // Hidden segment paths: tagged exactly when both ends are at or south of Howard.
    let howard = network::station(MapId(40900)).expect("Howard");
    assert_eq!(howard.name, "Howard");
    let south = |id: MapId| network::station(id).expect("station").lat_e6 <= howard.lat_e6;
    let (mut tagged, mut local) = (0, 0);
    for s in network::line_segments(LineId::P) {
        let stem = s.id().to_string();
        let express = south(s.a) && south(s.b);
        for id in [format!("segc-{stem}"), format!("seg-{stem}-f"), format!("seg-{stem}-r")] {
            let has = MAP.contains(&format!("class=\"pexp\" id=\"{id}\""));
            assert!(MAP.contains(&format!("id=\"{id}\"")), "missing {id}");
            assert_eq!(has, express, "{id}: pexp must be {express} (north of Howard is never pexp)");
        }
        if express { tagged += 1 } else { local += 1 }
    }
    assert!(tagged > 0 && local > 0, "expected both express ({tagged}) and local ({local}) Purple segments");
    assert!(!MAP.contains("class=\"pexp\" id=\"seg-Red") && !MAP.contains("class=\"pexp\" id=\"seg-Brn"));
}

#[test]
fn map_has_legend() {
    assert!(MAP.contains("<g id=\"legend\" pointer-events=\"none\""), "map is missing the static #legend");
}

/// The text of `<g id="{id}" ...>...</g>`, nested groups included. Counts
/// `<g ` openings only: the generator never writes a bare `<g>`.
fn group(id: &str) -> &'static str {
    let start = MAP.find(&format!("<g id=\"{id}\"")).unwrap_or_else(|| panic!("map is missing #{id}"));
    let mut depth = 0usize;
    let mut i = start;
    loop {
        let open = MAP[i..].find("<g ").map(|k| i + k);
        let close = MAP[i..].find("</g>").map(|k| i + k).expect("unclosed <g>");
        match open {
            Some(o) if o < close => {
                depth += 1;
                i = o + 3;
            }
            _ => {
                depth -= 1;
                i = close + 4;
                if depth == 0 {
                    return &MAP[start..i];
                }
            }
        }
    }
}

fn ids_in(text: &str, prefix: &str) -> BTreeSet<String> {
    let needle = format!("id=\"{prefix}");
    let mut out = BTreeSet::new();
    let mut rest = text;
    while let Some(i) = rest.find(&needle) {
        let after = &rest[i + 4..];
        let end = after.find('"').expect("closing quote");
        out.insert(after[..end].to_string());
        rest = &after[end..];
    }
    out
}

fn set(ids: &[&str]) -> BTreeSet<String> {
    ids.iter().map(|s| s.to_string()).collect()
}

/// EXP-1: quiet background streets and expressways. They are decoration:
/// no pointer events, and drawn before (under) every train line.
#[test]
fn streets_sit_under_the_lines_and_ignore_the_pointer() {
    assert!(MAP.contains("<g id=\"streets\" pointer-events=\"none\""), "#streets must have pointer-events none");
    let streets_at = MAP.find("<g id=\"streets\"").unwrap();
    let first_line = MAP.find("id=\"line-").expect("a #line-* group");
    assert!(streets_at < first_line, "#streets must come before the first #line-* group (underneath it)");

    let g = group("streets");
    assert_eq!(
        ids_in(g, "street-"),
        set(&[
            "street-michigan", "street-lake-shore", "street-state", "street-madison", "street-halsted",
            "street-ashland", "street-western", "street-cicero", "street-roosevelt", "street-north",
            "street-chicago", "street-irving-park", "street-belmont",
        ]),
        "#streets must hold exactly the 13 owner-approved streets"
    );
    assert_eq!(
        ids_in(g, "expy-"),
        set(&["expy-kennedy", "expy-dan-ryan", "expy-eisenhower", "expy-stevenson"]),
        "#streets must hold the 4 expressways"
    );
    assert_eq!(ids_in(MAP, "street-").len(), 13, "street-* ids outside #streets");
    assert_eq!(ids_in(MAP, "expy-").len(), 4, "expy-* ids outside #streets");
}

/// EXP-1 review: decoration must never plug into the page code, which finds
/// stations, labels, lanes and lines by class and id, and the street mask
/// must never hide a station or train.
#[test]
fn decoration_cannot_reach_page_hooks() {
    for id in ["streets", "landmarks"] {
        let g = group(id);
        assert!(!g.contains("class="), "#{id} must carry no class (app.js selects by class)");
        for p in ["st-", "lbl-", "seg-", "segc-", "line-"] {
            assert!(ids_in(g, p).is_empty(), "#{id} must not hold {p}* ids");
        }
    }
    assert!(group("streets").contains("id=\"streetnames\""), "street names stay inside #streets (inherit pointer-events none)");
    assert_eq!(MAP.matches("url(#streetmask)").count(), 1, "the street mask is used once");
    assert!(group("streets").contains("url(#streetmask)"), "the street mask is only used inside #streets");
}

/// EXP-1: grey landmark icons (ballparks, Soldier Field, United Center, Navy
/// Pier, both airports). Decoration too: no pointer events, under the lines.
#[test]
fn landmarks_are_inert_and_under_the_lines() {
    assert!(MAP.contains("<g id=\"landmarks\" pointer-events=\"none\""), "#landmarks must have pointer-events none");
    let at = MAP.find("<g id=\"landmarks\"").unwrap();
    assert!(at < MAP.find("id=\"line-").unwrap(), "#landmarks must come before the first #line-* group");
    assert_eq!(
        ids_in(group("landmarks"), "lm-"),
        set(&[
            "lm-wrigley-field", "lm-rate-field", "lm-soldier-field", "lm-united-center", "lm-navy-pier",
            "lm-ohare", "lm-midway",
        ]),
        "#landmarks must hold exactly these icons"
    );
}
