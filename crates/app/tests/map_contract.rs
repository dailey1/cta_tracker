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

/// Map v5 (owner): streets and expressways are gone (they only make sense
/// drawn to scale), names included.
#[test]
fn served_map_has_no_streets() {
    for id in ["streets", "streetnames", "streetmask"] {
        assert!(!MAP.contains(&format!("id=\"{id}\"")), "map v5 must not contain #{id}");
    }
    assert!(ids_in(MAP, "street-").is_empty(), "no street-* paths");
    assert!(ids_in(MAP, "expy-").is_empty(), "no expy-* paths");
}

/// EXP-1 review: decoration must never plug into the page code, which finds
/// stations, labels, lanes and lines by class and id.
#[test]
fn decoration_cannot_reach_page_hooks() {
    for id in ["landmarks", "neighborhoods", "compass"] {
        let g = group(id);
        assert!(g.starts_with(&format!("<g id=\"{id}\" pointer-events=\"none\"")), "#{id} must have pointer-events none");
        assert!(!g.contains("class="), "#{id} must carry no class (app.js selects by class)");
        for p in ["st-", "lbl-", "seg-", "segc-", "line-"] {
            assert!(ids_in(g, p).is_empty(), "#{id} must not hold {p}* ids");
        }
        assert_eq!(MAP.matches(&format!("id=\"{id}\"")).count(), 1, "one #{id} group");
    }
}

/// Landmarks and neighbourhood names are drawn over the water but under
/// every line (and so under the stations, labels and trains).
#[test]
fn landmarks_and_neighborhoods_sit_between_the_water_and_the_lines() {
    let water = MAP.find("<g id=\"water\"").expect("#water");
    let first_line = MAP.find("id=\"line-").expect("a #line-* group");
    for id in ["neighborhoods", "landmarks"] {
        let at = MAP.find(&format!("<g id=\"{id}\"")).unwrap();
        assert!(water < at && at < first_line, "#{id} must come after #water and before the first #line-* group");
    }
    for key in ["wrigley-field", "rate-field", "soldier-field", "united-center", "navy-pier", "ohare", "midway"] {
        assert!(group("landmarks").contains(&format!("id=\"lm-{key}\"")), "#landmarks is missing lm-{key}");
    }
}

#[test]
fn map_has_a_compass() {
    let g = group("compass");
    assert!(g.contains(">N</text>"), "the compass shows N");
}

/// Owner: the airports are runway diagrams at one scale, O'Hare 8 runways,
/// Midway 5, so O'Hare is visibly the bigger airport.
#[test]
fn airports_are_runway_diagrams_and_ohare_is_bigger() {
    let footprint = |slug: &str| {
        let g = group(&format!("lm-{slug}"));
        let ids = ids_in(g, &format!("lm-{slug}-rwy-"));
        let pts: Vec<(f32, f32)> = ids.iter().flat_map(|id| path_points(id)).collect();
        let (x0, x1) = pts.iter().fold((f32::MAX, f32::MIN), |(a, b), p| (a.min(p.0), b.max(p.0)));
        let (y0, y1) = pts.iter().fold((f32::MAX, f32::MIN), |(a, b), p| (a.min(p.1), b.max(p.1)));
        (ids.len(), (x1 - x0) * (y1 - y0))
    };
    let (ohare_n, ohare_area) = footprint("ohare");
    let (midway_n, midway_area) = footprint("midway");
    assert_eq!(ohare_n, 8, "O'Hare has 8 runways");
    assert_eq!(midway_n, 5, "Midway has 5 runways");
    assert!(ohare_area > midway_area * 3.0, "O'Hare ({ohare_area}) must look much bigger than Midway ({midway_area})");
    assert!(!group("lm-ohare").contains("scale("), "no plane icon left at O'Hare");
}

/// Owner: Navy Pier is bigger and has its Ferris wheel.
#[test]
fn navy_pier_has_a_ferris_wheel() {
    let g = group("lm-navy-pier");
    assert!(g.contains("id=\"lm-navy-pier-ferris-wheel\""), "Navy Pier needs its Ferris wheel");
    assert!(group("lm-navy-pier-ferris-wheel").contains("<circle"), "the wheel is drawn");
}

/// Owner (2026-12-22): each runway diagram sits on a lighter grey squircle,
/// drawn first (under the runways) and enclosing every runway with room.
#[test]
fn airports_sit_on_a_lighter_squircle() {
    for slug in ["ohare", "midway"] {
        let g = group(&format!("lm-{slug}"));
        let apron_at = g.find(&format!("id=\"lm-{slug}-apron\"")).unwrap_or_else(|| panic!("lm-{slug} has no apron"));
        let rwy_at = g.find(&format!("id=\"lm-{slug}-rwy-")).expect("runways");
        assert!(apron_at < rwy_at, "the {slug} apron must be drawn under its runways");
        let apron = path_points(&format!("lm-{slug}-apron"));
        assert!(apron.len() >= 40, "the {slug} apron is a smooth squircle, not a box");
        let (ax0, ay0, ax1, ay1) = bbox(&apron);
        let rwys: Vec<(f32, f32)> = ids_in(g, &format!("lm-{slug}-rwy-")).iter().flat_map(|id| path_points(id)).collect();
        let (rx0, ry0, rx1, ry1) = bbox(&rwys);
        assert!(ax0 < rx0 - 2.0 && ay0 < ry0 - 2.0 && ax1 > rx1 + 2.0 && ay1 > ry1 + 2.0,
                "the {slug} apron must enclose its runways with padding");
    }
}

fn bbox(pts: &[(f32, f32)]) -> (f32, f32, f32, f32) {
    pts.iter().fold((f32::MAX, f32::MAX, f32::MIN, f32::MIN), |(a, b, c, d), p| {
        (a.min(p.0), b.min(p.1), c.max(p.0), d.max(p.1))
    })
}

/// Owner (2026-12-22): Navy Pier at the size of the owner's sketch, shaped
/// like the real thing: a long straight pier with a wider head, growing out
/// of a broad base (pier root, Polk Bros Park), Milton Lee Olive Park north
/// of it across a slip, one connected landmass in the plain land colour
/// (round 2: no park green or sand; Ohio Street Beach is just Olive Park's
/// south-west corner, no separate shape).
#[test]
fn navy_pier_is_a_long_pier_with_its_parks() {
    let g = group("lm-navy-pier");
    for part in ["pier", "polk-bros-park", "olive-park"] {
        assert!(g.contains(&format!("id=\"lm-navy-pier-{part}\"")), "Navy Pier is missing {part}");
    }
    let (px0, py0, px1, py1) = bbox(&path_points("lm-navy-pier-pier"));
    let (w, h) = (px1 - px0, py1 - py0);
    assert!(w > 200.0, "Navy Pier must reach far into the lake ({w} long)");
    assert!(h > 25.0 && w > 5.0 * h, "Navy Pier must be a thick but clearly long body ({w} x {h})");
    let (ox0, _, ox1, oy1) = bbox(&path_points("lm-navy-pier-olive-park"));
    assert!(oy1 < py0, "Olive Park must lie north of the pier, across an inlet");
    assert!(ox1 < px0 + 0.6 * w && ox1 > ox0, "Olive Park must stop well short of the pier head");
    assert!(g.contains(">Navy Pier</text>"), "the pier is labelled");
    assert_lakefront_is_plain_land("lm-navy-pier-land");
}

/// Owner (round 2): every lakefront land shape is the plain map land colour.
fn assert_lakefront_is_plain_land(id: &str) {
    let g = group(id);
    let fills: Vec<&str> = g.split("fill=\"").skip(1).map(|t| &t[..t.find('"').unwrap()]).collect();
    assert!(fills.contains(&"#F6F4EF"), "#{id} draws land");
    assert!(fills.iter().all(|f| *f == "#F6F4EF" || *f == "none"), "#{id}: only the land colour ({fills:?})");
}

/// Owner (2026-12-22): the Museum Campus lakefront like the real thing: a
/// causeway out to the Adler point, Northerly Island south of it, and the
/// water between the island and the mainland labelled Burnham Harbor.
/// Round 2: the island is one stretch of land (no lagoon), plain land colour.
#[test]
fn museum_campus_has_northerly_island_and_burnham_harbor() {
    let g = group("lm-museum-campus");
    for part in ["causeway", "adler-point", "northerly-island"] {
        assert!(g.contains(&format!("id=\"lm-museum-campus-{part}\"")), "Museum Campus is missing {part}");
    }
    assert!(g.contains("data-name=\"Burnham Harbor\"") && g.contains("BURNHAM") && g.contains("HARBOR"),
            "Burnham Harbor is labelled");
    let (ix0, iy0, _, iy1) = bbox(&path_points("lm-museum-campus-northerly-island"));
    let soldier = icon_center("soldier-field");
    assert!(ix0 > soldier.0 + 40.0, "Northerly Island must lie east of Soldier Field, across the harbor");
    assert!(iy0 < soldier.1 && soldier.1 < iy1, "the island must run past Soldier Field, north to south");
    let (_, cy0, _, _) = bbox(&path_points("lm-museum-campus-causeway"));
    assert!(cy0 > icon_center("shedd-aquarium").1, "the causeway runs east south of Shedd");
    assert!(!g.contains("lagoon"), "owner: no water inside Northerly Island");
    assert_lakefront_is_plain_land("lm-museum-campus-land");
}

/// Number after `key="` in `tag` (an SVG element's text).
fn attr(tag: &str, key: &str) -> f32 {
    let needle = format!(" {key}=\"");
    let i = tag.find(&needle).unwrap_or_else(|| panic!("no {key} in {tag}")) + needle.len();
    let v = &tag[i..i + tag[i..].find('"').unwrap()];
    v.parse().unwrap_or_else(|_| panic!("{key}: bad number {v}"))
}

/// Centre of the station marker for `name` served by exactly `lines`
/// (as in `data-lines`, e.g. "Red" or "G Pink").
fn station_center(name: &str, lines: &str) -> (f32, f32) {
    let needle = format!("data-name=\"{name}\" data-lines=\"{lines}\">");
    let i = MAP.find(&needle).unwrap_or_else(|| panic!("no station {name} ({lines})"));
    let r = i + MAP[i..].find("<rect class=\"st\"").expect("a capsule marker");
    let tag = &MAP[r..r + MAP[r..].find("/>").unwrap()];
    (attr(tag, "x") + attr(tag, "width") / 2.0, attr(tag, "y") + attr(tag, "height") / 2.0)
}

/// Centre of a landmark icon: icons are drawn as `translate(x y) scale(s)`.
fn icon_center(slug: &str) -> (f32, f32) {
    let g = group(&format!("lm-{slug}"));
    let i = g.find("translate(").unwrap_or_else(|| panic!("#lm-{slug} has no icon")) + 10;
    let v: Vec<f32> = g[i..i + g[i..].find(')').unwrap()].split(' ').map(|n| n.parse().unwrap()).collect();
    (v[0], v[1])
}

/// Q61: Wrigley Field sits beside Addison (Red), level with it.
#[test]
fn wrigley_field_is_level_with_addison_red() {
    let addison = station_center("Addison", "Red");
    let c = icon_center("wrigley-field");
    assert!((c.1 - addison.1).abs() < 8.0, "Wrigley ({c:?}) must be level with Addison Red ({addison:?})");
    assert!(dist(c, addison) < 70.0, "Wrigley ({c:?}) must be next to Addison Red ({addison:?})");
}

/// United Center is between Damen and Ashland (Green), south of the Green Line.
#[test]
fn united_center_is_between_damen_and_ashland() {
    let (cx, cy) = icon_center("united-center");
    let (damen, ashland) = (station_center("Damen", "G"), station_center("Ashland", "G Pink"));
    assert!(damen.0 < cx && cx < ashland.0, "United Center x {cx} must be between Damen {damen:?} and Ashland {ashland:?}");
    assert!(cy > damen.1 + 20.0, "United Center ({cy}) must be south of the Green Line ({})", damen.1);
}

/// Owner (v5): Soldier Field is on the mainland: south of Roosevelt, east of
/// the Green Line, and not on the lake.
#[test]
fn soldier_field_is_on_the_mainland_south_of_roosevelt() {
    let (cx, cy) = icon_center("soldier-field");
    let roosevelt = station_center("Roosevelt", "G Org Red");
    assert!(cy > roosevelt.1, "Soldier Field ({cy}) must be south of Roosevelt ({roosevelt:?})");
    assert!(cx > roosevelt.0, "Soldier Field must be east of the Green Line");
    let water = group("water");
    assert_eq!(water.matches("fill=\"#F6F4EF\"").count(), 0, "no landfill peninsula drawn in #water");
}
