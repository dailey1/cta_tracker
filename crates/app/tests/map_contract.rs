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
