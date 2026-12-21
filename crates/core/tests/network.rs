//! The generated network tables (tools/build_map.py → network_gen.rs).
use cta_core::geo::{bearing_deg, dist_m};
use cta_core::ids::{LineId, MapId, SegmentId};
use cta_core::network::{self, line_segments, segments_at, serves, station};

const HOWARD: MapId = MapId(40900);
const CLARK_LAKE: MapId = MapId(40380);
const GARFIELD_G: MapId = MapId(40510);

#[test]
fn all_stations_present_and_sorted() {
    let st = network::stations();
    assert_eq!(st.len(), 144);
    assert!(st.windows(2).all(|w| w[0].id < w[1].id), "stations must be sorted by id");
    for s in st {
        assert!(s.pos().is_plausible(), "{} has implausible coordinates", s.name);
        assert!(!s.lines.is_empty(), "{} serves no line", s.name);
    }
}

#[test]
fn segment_counts_per_line() {
    // Linear lines: stations - 1. Loop lines: tail + 2 links into the Loop + 8 around it.
    let expect = [
        (LineId::Red, 32),
        (LineId::Blue, 32),
        (LineId::Brn, 28),
        (LineId::G, 30),
        (LineId::Org, 17),
        (LineId::P, 27),
        (LineId::Pink, 23),
        (LineId::Y, 2),
    ];
    for (line, n) in expect {
        assert_eq!(line_segments(line).count(), n, "{line}");
    }
    assert_eq!(network::segments().len(), 191);
}

#[test]
fn segments_are_canonical_and_reference_served_stations() {
    for s in network::segments() {
        assert!(s.a < s.b, "{} not canonical", s.id());
        assert!(serves(s.line, s.a) && serves(s.line, s.b), "{} endpoint not served", s.id());
    }
}

#[test]
fn lookups() {
    let howard = station(HOWARD).expect("Howard");
    assert_eq!(howard.name, "Howard");
    for l in [LineId::Red, LineId::P, LineId::Y] {
        assert!(serves(l, HOWARD), "Howard should serve {l}");
    }
    assert!(!serves(LineId::Blue, HOWARD));
    assert!(station(MapId(99999)).is_none());
    assert_eq!(network::line(LineId::Brn).name, "Brown");
    assert_eq!(network::line(LineId::Pink).route, "pink");
    for (i, l) in network::lines().iter().enumerate() {
        assert_eq!(l.id, LineId::ALL[i], "LINES must be in LineId::ALL order");
    }
}

#[test]
fn junctions_have_expected_degree() {
    // Green splits at Garfield into the Ashland/63rd and Cottage Grove branches.
    assert_eq!(segments_at(LineId::G, GARFIELD_G).count(), 3);
    // Pink reaches Clark/Lake from Clinton and around the Loop both ways.
    assert_eq!(segments_at(LineId::Pink, CLARK_LAKE).count(), 3);
    // Termini have one neighbour.
    assert_eq!(segments_at(LineId::Y, HOWARD).count(), 1);
    assert_eq!(segments_at(LineId::Red, HOWARD).count(), 1);
}

#[test]
fn segment_id_helpers() {
    let s = SegmentId::new(LineId::Red, MapId(41190), HOWARD);
    assert_eq!((s.a, s.b), (HOWARD, MapId(41190)));
    assert_eq!(s.other(HOWARD), Some(MapId(41190)));
    assert_eq!(s.other(MapId(1)), None);
    assert_eq!(s.to_string(), "Red-40900-41190");
    assert!(network::segment(s).is_some(), "Howard–Jarvis is a Red segment");
}

#[test]
fn route_codes_parse() {
    for l in LineId::ALL {
        assert_eq!(LineId::from_route(network::line(l).route), Some(l));
        assert_eq!(LineId::from_route(l.as_str()), Some(l));
    }
    assert_eq!(LineId::from_route("Pexp"), Some(LineId::P));
    assert_eq!(LineId::from_route("bus"), None);
}

#[test]
fn geometry_is_sane() {
    let howard = station(HOWARD).unwrap().pos();
    let jarvis = station(MapId(41190)).unwrap().pos();
    let d = dist_m(howard, jarvis);
    // Howard (7600 N) to Jarvis (7400 N) is about 0.3 mi.
    assert!((400.0..600.0).contains(&d), "Howard–Jarvis {d} m");
    // Jarvis is south-east of Howard (the Red Line bends toward the lake there).
    let b = bearing_deg(howard, jarvis);
    assert!((110.0..170.0).contains(&b), "bearing {b}");
    // Every segment is a plausible inter-station distance.
    for s in network::segments() {
        let d = dist_m(station(s.a).unwrap().pos(), station(s.b).unwrap().pos());
        assert!((150.0..7_000.0).contains(&d), "{} is {d} m", s.id());
    }
}
