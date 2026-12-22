//! Train placement on the schematic, using real station coordinates.
use cta_core::config::{FLASH_AT_STATION_MS, FLASH_MOVING_MS, IN_TRANSIT_DRAW_T};
use cta_core::geo::{bearing_deg, LatLon};
use cta_core::ids::{LineId, MapId, SegmentId};
use cta_core::network::station;
use cta_core::parse::positions::{Positions, Train};
use cta_core::placement::{place, Lane, PlaceError, TrainPlacement};
use cta_core::snapshot::build_snapshot;
use cta_core::style::{dot_style, flash_period_ms};
use cta_core::time::CtaTime;

const HOWARD: MapId = MapId(40900);
const JARVIS: MapId = MapId(41190);
const SOX_35TH: MapId = MapId(40190);
const RED_47TH: MapId = MapId(41230);
const RED_87TH: MapId = MapId(41430);
const RED_95TH: MapId = MapId(40450);
const GARFIELD_G: MapId = MapId(40510);
const KING_DRIVE: MapId = MapId(41140);
const G_51ST: MapId = MapId(40130);
const CLARK_LAKE: MapId = MapId(40380);
const STATE_LAKE: MapId = MapId(40260);
const CLINTON_GP: MapId = MapId(41160);

fn pos(id: MapId) -> LatLon {
    station(id).expect("station").pos()
}

/// A point `u` of the way from station `a` to station `b`.
fn between(a: MapId, b: MapId, u: f32) -> LatLon {
    let (a, b) = (pos(a), pos(b));
    LatLon { lat: a.lat + (b.lat - a.lat) * u, lon: a.lon + (b.lon - a.lon) * u }
}

fn now() -> CtaTime {
    CtaTime::parse("2026-12-21T14:05:00").unwrap()
}

fn train(line: LineId, next: MapId, p: Option<LatLon>, heading: Option<u16>) -> Train {
    Train {
        line,
        run: "900".into(),
        destination: "Test".into(),
        dir: 1,
        next_station: next,
        next_station_name: "Next".into(),
        predicted_at: now(),
        arrive_at: None,
        approaching: false,
        delayed: false,
        pos: p,
        heading,
    }
}

fn heading(from: MapId, to: MapId) -> Option<u16> {
    Some(bearing_deg(pos(from), pos(to)).round() as u16 % 360)
}

#[test]
fn in_transit_between_stations() {
    // Southbound Red between Sox-35th and 47th, 40% of the way.
    let t = train(LineId::Red, RED_47TH, Some(between(SOX_35TH, RED_47TH, 0.4)), heading(SOX_35TH, RED_47TH));
    match place(&t).expect("placed") {
        TrainPlacement::InTransit { segment, fraction, lane } => {
            assert_eq!(segment, SegmentId::new(LineId::Red, SOX_35TH, RED_47TH));
            assert!((fraction - 0.4).abs() < 0.02, "fraction {fraction}");
            // Sox-35th (40190) < 47th (41230): travelling a→b.
            assert_eq!(lane, Lane::Forward);
        }
        other => panic!("expected in transit, got {other:?}"),
    }
    // Same stretch northbound uses the other lane.
    let n = train(LineId::Red, SOX_35TH, Some(between(RED_47TH, SOX_35TH, 0.5)), heading(RED_47TH, SOX_35TH));
    assert_eq!(place(&n).unwrap().lane(), Lane::Reverse);
}

#[test]
fn fraction_grows_but_moving_train_is_drawn_at_midpoint_with_fixed_flash() {
    // Requirement changed (owner, rev 2): a moving train is drawn halfway
    // between its stations and pulses at one fixed rate. `fraction` is still
    // computed and must still grow as the train nears the next station.
    let mut last_f = -1.0;
    for u in [0.15, 0.3, 0.45, 0.6, 0.75, 0.88] {
        let t = train(LineId::Red, RED_47TH, Some(between(SOX_35TH, RED_47TH, u)), None);
        let pl = place(&t).unwrap();
        let TrainPlacement::InTransit { fraction, .. } = pl else { panic!("u={u}: {pl:?}") };
        assert!((0.0..=1.0).contains(&fraction));
        assert!(fraction > last_f, "fraction must increase: {fraction} after {last_f}");
        assert_eq!(pl.path_t(), IN_TRANSIT_DRAW_T, "u={u}: drawn at the midpoint");
        assert_eq!(dot_style(&pl, false).flash_ms, FLASH_MOVING_MS, "u={u}: fixed moving rate");
        last_f = fraction;
    }
    assert_eq!(IN_TRANSIT_DRAW_T, 0.5);
}

#[test]
fn at_station_when_close() {
    // 20 m-ish from 47th (1% of a ~1.9 km segment) → at 47th.
    let t = train(LineId::Red, RED_47TH, Some(between(SOX_35TH, RED_47TH, 0.99)), heading(SOX_35TH, RED_47TH));
    match place(&t).unwrap() {
        TrainPlacement::AtStation { station, segment, lane } => {
            assert_eq!(station, RED_47TH);
            assert_eq!(segment, SegmentId::new(LineId::Red, SOX_35TH, RED_47TH));
            assert_eq!(lane, Lane::Forward);
        }
        other => panic!("{other:?}"),
    }
    assert_eq!(place(&t).unwrap().path_t(), 1.0, "dot at the arriving end of the lane");
}

#[test]
fn just_departed_is_still_at_previous_station() {
    // nextSta has already switched to 47th, but the train is at Sox-35th.
    let t = train(LineId::Red, RED_47TH, Some(between(SOX_35TH, RED_47TH, 0.02)), heading(SOX_35TH, RED_47TH));
    let pl = place(&t).unwrap();
    assert!(matches!(pl, TrainPlacement::AtStation { station: SOX_35TH, .. }), "{pl:?}");
    assert_eq!(pl.path_t(), 0.0);
}

#[test]
fn termini() {
    // Arriving at Howard (end of the Red Line).
    let a = train(LineId::Red, HOWARD, Some(between(JARVIS, HOWARD, 0.97)), heading(JARVIS, HOWARD));
    assert!(matches!(place(&a).unwrap(), TrainPlacement::AtStation { station: HOWARD, .. }));
    // Leaving 95th northbound: next is 87th, still at 95th.
    let d = train(LineId::Red, RED_87TH, Some(between(RED_95TH, RED_87TH, 0.03)), heading(RED_95TH, RED_87TH));
    assert!(matches!(place(&d).unwrap(), TrainPlacement::AtStation { station: RED_95TH, .. }));
}

#[test]
fn green_junction_picks_the_right_branch() {
    // Northbound from King Drive toward Garfield (three segments meet at Garfield).
    let t = train(LineId::G, GARFIELD_G, Some(between(KING_DRIVE, GARFIELD_G, 0.5)), heading(KING_DRIVE, GARFIELD_G));
    let pl = place(&t).unwrap();
    assert_eq!(pl.segment(), SegmentId::new(LineId::G, KING_DRIVE, GARFIELD_G));
    // From 51st instead → trunk segment.
    let u = train(LineId::G, GARFIELD_G, Some(between(G_51ST, GARFIELD_G, 0.5)), None);
    assert_eq!(place(&u).unwrap().segment(), SegmentId::new(LineId::G, G_51ST, GARFIELD_G));
}

#[test]
fn loop_segments_and_lanes() {
    // Pink eastbound along Lake St, Clark/Lake → State/Lake.
    let t = train(LineId::Pink, STATE_LAKE, Some(between(CLARK_LAKE, STATE_LAKE, 0.5)), heading(CLARK_LAKE, STATE_LAKE));
    let pl = place(&t).unwrap();
    let seg = SegmentId::new(LineId::Pink, CLARK_LAKE, STATE_LAKE);
    assert_eq!(pl.segment(), seg);
    // State/Lake (40260) < Clark/Lake (40380): travelling b→a.
    assert_eq!(pl.lane(), Lane::Reverse);
}

#[test]
fn heading_breaks_ties_at_a_junction_station() {
    // Pink sitting at Clark/Lake: Clinton–, State/Lake– and Washington/Wells–
    // Clark/Lake all meet here. Heading east means it arrived from Clinton.
    let at = Some(pos(CLARK_LAKE));
    let east = train(LineId::Pink, CLARK_LAKE, at, heading(CLINTON_GP, CLARK_LAKE));
    let pl = place(&east).unwrap();
    assert!(matches!(pl, TrainPlacement::AtStation { station: CLARK_LAKE, .. }));
    assert_eq!(pl.segment(), SegmentId::new(LineId::Pink, CLARK_LAKE, CLINTON_GP));
    // Heading west means it came from State/Lake.
    let west = train(LineId::Pink, CLARK_LAKE, at, heading(STATE_LAKE, CLARK_LAKE));
    assert_eq!(place(&west).unwrap().segment(), SegmentId::new(LineId::Pink, STATE_LAKE, CLARK_LAKE));
}

#[test]
fn unplaceable_trains() {
    let unknown = train(LineId::Red, MapId(99999), Some(pos(HOWARD)), None);
    assert_eq!(place(&unknown), Err(PlaceError::UnknownStation));
    // Wrong line for the station (Blue doesn't serve Howard).
    let wrong = train(LineId::Blue, HOWARD, Some(pos(HOWARD)), None);
    assert_eq!(place(&wrong), Err(PlaceError::UnknownStation));
    let nowhere = train(LineId::Red, HOWARD, None, None);
    assert_eq!(place(&nowhere), Err(PlaceError::NoPosition));
}

#[test]
fn flash_periods_stopped_slower_than_moving() {
    // Requirement changed (owner, rev 2): two fixed rates replace the
    // 2000 -> 500 ms ramp. Stopped pulses slower than moving.
    assert_eq!(flash_period_ms(false), FLASH_AT_STATION_MS);
    assert_eq!(flash_period_ms(true), FLASH_MOVING_MS);
    const { assert!(FLASH_AT_STATION_MS > FLASH_MOVING_MS) };
    assert_eq!((FLASH_AT_STATION_MS, FLASH_MOVING_MS), (3_000, 1_000));
}

#[test]
fn dot_styles() {
    let seg = SegmentId::new(LineId::Red, SOX_35TH, RED_47TH);
    let at = TrainPlacement::AtStation { station: RED_47TH, segment: seg, lane: Lane::Forward };
    let s = dot_style(&at, false);
    assert_eq!((s.scale, s.opacity, s.flash_ms, s.ring), (1.0, 1.0, FLASH_AT_STATION_MS, false));
    let mv = TrainPlacement::InTransit { segment: seg, fraction: 0.2, lane: Lane::Forward };
    let m = dot_style(&mv, true);
    assert!(m.scale < 1.0 && m.opacity < 1.0 && m.ring);
    assert_eq!(m.flash_ms, FLASH_MOVING_MS);
    assert!(s.flash_ms > m.flash_ms, "stopped pulses slower than moving");
}

#[test]
fn snapshot_hides_stale_and_unplaceable_trains() {
    let mut fresh = train(LineId::Red, RED_47TH, Some(between(SOX_35TH, RED_47TH, 0.5)), None);
    fresh.run = "1".into();
    let mut stale = fresh.clone();
    stale.run = "2".into();
    stale.predicted_at = CtaTime::parse("2026-12-21T13:59:00").unwrap(); // 6 min old
    let mut lost = fresh.clone();
    lost.run = "3".into();
    lost.pos = None;
    let p = Positions { timestamp: now(), trains: vec![fresh, stale, lost], skipped: 2 };
    let s = build_snapshot(&p, 6_500, Default::default());
    assert_eq!(s.trains.len(), 1);
    assert_eq!(s.trains[0].run, "1");
    assert_eq!(s.trains[0].segment, "Red-40190-41230");
    // In transit at 50% geographically; drawn at the midpoint either way.
    assert_eq!(s.trains[0].t, 0.5);
    assert_eq!(s.trains[0].style.flash_ms, FLASH_MOVING_MS);
    assert_eq!(serde_json_value(&s)["trains"][0]["style"]["flash_ms"], 1000);
    assert_eq!(s.hidden, 4, "2 skipped by the parser + stale + no position");
    assert_eq!(serde_json_value(&s)["latency"], "slow");
    assert_eq!(serde_json_value(&s)["zone"], "CST");
}

#[test]
fn snapshot_of_empty_positions_is_fine() {
    let s = build_snapshot(&Positions { timestamp: now(), trains: vec![], skipped: 0 }, 100, Default::default());
    assert!(s.trains.is_empty());
    assert_eq!(s.hidden, 0);
}

fn serde_json_value<T: serde::Serialize>(v: &T) -> serde_json::Value {
    serde_json::to_value(v).expect("serialize")
}

const WASH_WABASH: MapId = MapId(41700);
const ADAMS_WABASH: MapId = MapId(40680);
const WASH_WELLS: MapId = MapId(40730);
const QUINCY: MapId = MapId(40040);

#[test]
fn every_loop_line_gets_segment_and_lane_on_each_side() {
    // (line, from, to): one hop on each side of the Loop, both directions where the line runs both.
    let hops = [
        (LineId::Brn, CLARK_LAKE, WASH_WELLS),   // west side, Brown runs counter-clockwise (south on Wells)
        (LineId::Brn, WASH_WABASH, ADAMS_WABASH),
        (LineId::Org, ADAMS_WABASH, WASH_WABASH), // east side north
        (LineId::Org, WASH_WELLS, QUINCY),
        (LineId::P, QUINCY, WASH_WELLS),
        (LineId::P, ADAMS_WABASH, WASH_WABASH),
        (LineId::G, ADAMS_WABASH, WASH_WABASH),
        (LineId::G, WASH_WABASH, ADAMS_WABASH),
        (LineId::Pink, WASH_WELLS, CLARK_LAKE),
    ];
    for (line, from, to) in hops {
        let t = train(line, to, Some(between(from, to, 0.5)), heading(from, to));
        let pl = place(&t).unwrap_or_else(|e| panic!("{line:?} {from:?}->{to:?}: {e:?}"));
        assert_eq!(pl.segment(), SegmentId::new(line, from, to), "{line:?} {from:?}->{to:?}");
        let expect = if from.0 < to.0 { Lane::Forward } else { Lane::Reverse };
        assert_eq!(pl.lane(), expect, "{line:?} {from:?}->{to:?}");
        assert!(matches!(pl, TrainPlacement::InTransit { .. }), "mid-segment is in transit: {line:?} {pl:?}");
    }
}

#[test]
fn short_loop_segments_still_have_an_in_transit_stretch() {
    // Clark/Lake → Washington/Wells is ~414 m; 253 m Clark/Lake–State/Lake is shorter still.
    // With a fixed 150 m radius, the middle ~40% would be the only in-transit part;
    // the radius is capped at a third of the segment, and fraction keeps moving.
    let mut last = -1.0;
    for u in [0.36, 0.45, 0.55, 0.64] {
        let t = train(LineId::Brn, WASH_WELLS, Some(between(CLARK_LAKE, WASH_WELLS, u)), heading(CLARK_LAKE, WASH_WELLS));
        match place(&t).unwrap() {
            TrainPlacement::InTransit { fraction, .. } => {
                assert!(fraction > last, "fraction must grow: {fraction} after {last}");
                last = fraction;
            }
            other => panic!("u={u}: expected in transit, got {other:?}"),
        }
    }
}

#[test]
fn trains_are_never_drawn_stopped_at_closed_state_lake() {
    // Right beside State/Lake, heading on to Washington/Wabash (eastbound on Lake).
    let t = train(LineId::Brn, WASH_WABASH, Some(between(STATE_LAKE, WASH_WABASH, 0.05)), heading(STATE_LAKE, WASH_WABASH));
    let pl = place(&t).unwrap();
    assert!(matches!(pl, TrainPlacement::InTransit { .. }), "passes through, doesn't stop: {pl:?}");
    // Approaching State/Lake as nextSta.
    let t = train(LineId::G, STATE_LAKE, Some(between(CLARK_LAKE, STATE_LAKE, 0.97)), heading(CLARK_LAKE, STATE_LAKE));
    assert!(matches!(place(&t).unwrap(), TrainPlacement::InTransit { .. }));
}

#[test]
fn snapshot_draws_moving_trains_at_midpoint_and_stopped_trains_at_their_station() {
    // Early in the segment (20%), not at the midpoint geographically.
    let mut early = train(LineId::Red, RED_47TH, Some(between(SOX_35TH, RED_47TH, 0.2)), heading(SOX_35TH, RED_47TH));
    early.run = "1".into();
    let mut late = train(LineId::Red, RED_47TH, Some(between(SOX_35TH, RED_47TH, 0.8)), heading(SOX_35TH, RED_47TH));
    late.run = "2".into();
    let mut stopped = train(LineId::Red, RED_47TH, Some(between(SOX_35TH, RED_47TH, 0.99)), heading(SOX_35TH, RED_47TH));
    stopped.run = "3".into();
    let p = Positions { timestamp: now(), trains: vec![early, late, stopped], skipped: 0 };
    let s = build_snapshot(&p, 100, Default::default());
    assert_eq!(s.trains.len(), 3);
    assert_eq!((s.trains[0].t, s.trains[0].at_station), (0.5, None));
    assert_eq!((s.trains[1].t, s.trains[1].at_station), (0.5, None));
    assert_eq!((s.trains[2].t, s.trains[2].at_station), (1.0, Some(RED_47TH)), "at-station placement unchanged");
    assert_eq!(s.trains[2].style.flash_ms, FLASH_AT_STATION_MS);
}
