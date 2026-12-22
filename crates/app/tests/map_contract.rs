//! The served SVG and core's network tables must agree: every segment has
//! both lane paths and a centreline, every station has a marker and label,
//! and there is nothing extra. Catches a map that wasn't regenerated.
use std::collections::BTreeSet;

use cta_core::network;

const MAP: &str = include_str!("../web/map.svg");

fn ids_with_prefix(prefix: &str) -> BTreeSet<String> {
    let needle = format!("id=\"{prefix}");
    let mut out = BTreeSet::new();
    let mut rest = MAP;
    while let Some(i) = rest.find(&needle) {
        let after = &rest[i + 4..];
        let end = after.find('"').expect("closing quote");
        out.insert(after[..end].to_string());
        rest = &after[end..];
    }
    out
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
