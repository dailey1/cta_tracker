//! Service alerts → map status, with real station ids.
mod common;

use common::fixture;
use cta_core::ids::{LineId, MapId};
use cta_core::ids::SegmentId;
use cta_core::parse::alerts::parse_alerts;
use cta_core::parse::positions::parse_positions;
use cta_core::snapshot::{build_snapshot, build_snapshot_with};
use cta_core::status::{
    classify, is_pexp_segment, network_status, Kind, PexpBand, SegmentState, StationState, LONG_TERM_CLOSED, PEXP_HOLD_S,
};
use cta_core::time::CtaTime;

const HOWARD: MapId = MapId(40900);
const JARVIS: MapId = MapId(41190);
const MORSE: MapId = MapId(40100);
const LOYOLA: MapId = MapId(41300);
const STATE_LAKE: MapId = MapId(40260);
const WILSON: MapId = MapId(40540);
const SOUTH_BLVD: MapId = MapId(40840);
const BELMONT: MapId = MapId(41320);
const CLARK_LAKE: MapId = MapId(40380);

fn now() -> CtaTime {
    CtaTime::parse("2026-12-21T14:05:00").unwrap()
}

fn alert(impact: &str, headline: &str, sev: u8, routes: &[&str], stations: &[MapId], start: &str, end: Option<&str>) -> String {
    let mut svc: Vec<String> = routes
        .iter()
        .map(|r| format!(r#"{{"ServiceType":"R","ServiceId":"{r}","ServiceName":"{r} Line"}}"#))
        .collect();
    svc.extend(stations.iter().map(|m| format!(r#"{{"ServiceType":"T","ServiceId":"{}","ServiceName":"S"}}"#, m.0)));
    let end = end.map_or("null".to_string(), |e| format!("\"{e}\""));
    format!(
        r#"{{"AlertId":"1","Headline":"{headline}","ShortDescription":"x","Impact":"{impact}","SeverityScore":"{sev}",
           "MajorAlert":"0","EventStart":"{start}","EventEnd":{end},"ImpactedService":{{"Service":[{}]}}}}"#,
        svc.join(",")
    )
}

fn alerts(items: &[String]) -> Vec<u8> {
    format!(r#"{{"CTAAlerts":{{"TimeStamp":"20261221 14:05","ErrorCode":"0","Alert":[{}]}}}}"#, items.join(",")).into_bytes()
}

fn status_of(items: &[String]) -> cta_core::status::NetworkStatus {
    let a = parse_alerts(&alerts(items)).expect("parse");
    network_status(Some(&a), &now())
}

fn without_long_term(mut s: cta_core::status::NetworkStatus) -> cta_core::status::NetworkStatus {
    s.stations.retain(|e| !LONG_TERM_CLOSED.iter().any(|(m, _)| *m == e.station));
    s
}

#[test]
fn single_station_closure_is_ring_and_cross() {
    // Q35: a closure with an end date under 30 days keeps the dashed ✕ marker.
    let s = without_long_term(status_of(&[alert("Station Closure", "Jarvis Temporarily Closed", 39, &["Red"], &[JARVIS], "20261221 13:00", Some("20261221 18:00"))]));
    assert_eq!(s.stations.len(), 1);
    assert_eq!((s.stations[0].station, s.stations[0].state), (JARVIS, StationState::Closed));
    assert!(s.segments.is_empty() && s.banners.is_empty());
}

#[test]
fn delays_over_a_stretch_are_dashed_without_banner() {
    let s = without_long_term(status_of(&[alert("Significant Delays", "Delays between Howard and Morse", 50, &["Red"], &[HOWARD, JARVIS, MORSE], "20261221 13:00", None)]));
    let segs: Vec<_> = s.segments.iter().map(|x| (x.segment.as_str(), x.state)).collect();
    assert_eq!(segs, vec![("Red-40100-41190", SegmentState::Partial), ("Red-40900-41190", SegmentState::Partial)]);
    assert!(s.banners.is_empty(), "partial delays stay quiet: dashed only");
    assert!(s.stations.iter().all(|e| e.state == StationState::Notice), "stations get a popup note, no ✕");
}

#[test]
fn no_service_stretch_is_hatched_with_banner() {
    let s = without_long_term(status_of(&[alert("Service Suspension", "No trains between Howard and Loyola", 80, &["Red"], &[HOWARD, JARVIS, MORSE, LOYOLA], "20261221 13:00", None)]));
    assert_eq!(s.segments.len(), 3);
    assert!(s.segments.iter().all(|x| x.state == SegmentState::NoService));
    assert_eq!(s.banners.len(), 1);
    assert_eq!(s.banners[0].line, LineId::Red);
    let t = &s.banners[0].text;
    assert!(t.starts_with("Red Line: no service "), "{t}");
    assert!(t.contains("Howard") && t.contains("Loyola") && t.contains('\u{2194}'), "{t}");
}

#[test]
fn line_wide_alert_goes_to_banner_only_if_significant() {
    let minor = without_long_term(status_of(&[alert("Minor Delays", "Minor delays on the Blue Line", 25, &["Blue"], &[], "20261221 13:00", None)]));
    assert!(minor.banners.is_empty() && minor.segments.is_empty() && minor.stations.is_empty());
    let big = without_long_term(status_of(&[alert("Significant Delays", "Major delays on the Blue Line", 60, &["Blue"], &[], "20261221 13:00", None)]));
    assert_eq!(big.banners.len(), 1);
    assert_eq!(big.banners[0].text, "Blue Line: Major delays on the Blue Line");
    assert!(big.segments.is_empty(), "never guessed onto the map");
}

#[test]
fn elevator_alerts_are_dropped() {
    // Q9: not on the map, not in popups, not in the banner.
    let s = without_long_term(status_of(&[
        alert("Elevator Status", "Elevator at Howard Temporarily Out-of-Service", 10, &[], &[HOWARD], "20261221 13:00", None),
        alert("Elevator Status", "Elevator at Jarvis Temporarily Out-of-Service", 60, &["Red"], &[JARVIS], "20261221 13:00", None),
        alert("Accessibility", "Howard platform ramp closed", 50, &["Red"], &[HOWARD], "20261221 13:00", None),
        alert("Elevator Status", "Elevator outages on the Red Line", 70, &["Red"], &[], "20261221 13:00", None),
    ]));
    assert!(s.stations.is_empty() && s.segments.is_empty() && s.banners.is_empty(), "{s:?}");
}

#[test]
fn entrance_and_facility_notices_are_dropped() {
    let s = without_long_term(status_of(&[
        alert("Station Notice", "Thompson Center Entrance Opens", 20, &["Blue"], &[CLARK_LAKE], "20261221 13:00", None),
        alert("Station Closure", "Clark/Lake Lake St Entrance Closed", 39, &["Blue"], &[CLARK_LAKE], "20261221 13:00", None),
        alert("Customer Notice", "Belmont Stairway Work", 20, &["Red"], &[BELMONT], "20261221 13:00", None),
    ]));
    assert!(s.stations.is_empty() && s.banners.is_empty(), "{s:?}");
}

#[test]
fn facility_words_next_to_train_words_still_count() {
    // An entrance mentioned in a real train alert must not hide it.
    let a = alert("Station Closure", "Trains bypass Jarvis; entrance closed", 39, &["Red"], &[JARVIS], "20261221 13:00", Some("20261221 18:00"));
    let s = without_long_term(status_of(&[a]));
    assert_eq!(s.stations.len(), 1);
    assert_eq!(s.stations[0].state, StationState::Closed);
}

#[test]
fn closure_without_end_date_fades_only_after_30_days() {
    // Q47: no end date keeps the ✕ until the closure has been active 30 days.
    let s = without_long_term(status_of(&[
        alert("Station Closure", "Jarvis Temporarily Closed", 39, &["Red"], &[JARVIS], "20261221 13:00", None),
        alert("Station Closure", "Morse Closed", 39, &["Red"], &[MORSE], "20261121 13:00", None),
        alert("Station Closure", "Loyola Closed", 39, &["Red"], &[LOYOLA], "20261122 15:00", None),
    ]));
    let state = |m: MapId| s.stations.iter().find(|e| e.station == m).map(|e| e.state);
    assert_eq!(state(JARVIS), Some(StationState::Closed), "started an hour ago: ✕");
    assert_eq!(state(MORSE), Some(StationState::LongTerm), "active 30 days: faded");
    assert_eq!(state(LOYOLA), Some(StationState::Closed), "just under 30 days: still ✕");
}

#[test]
fn incident_without_end_date_keeps_the_cross() {
    // Q47 also covers incidents like "No trains at X due to police activity".
    let s = without_long_term(status_of(&[alert(
        "Service Suspension",
        "No trains at Jarvis due to police activity",
        80,
        &["Red"],
        &[JARVIS],
        "20261221 13:50",
        None,
    )]));
    assert_eq!((s.stations[0].station, s.stations[0].state), (JARVIS, StationState::Closed));
}

#[test]
fn closure_ending_30_days_out_fades_at_once() {
    let s = without_long_term(status_of(&[alert("Station Closure", "Jarvis closed for rebuilding", 39, &["Red"], &[JARVIS], "20261221 13:00", Some("20270125 00:00"))]));
    assert_eq!((s.stations[0].station, s.stations[0].state), (JARVIS, StationState::LongTerm));
}

#[test]
fn station_status_carries_the_alert_detail() {
    // Q48: the popup explains what is wrong, using CTA's short description.
    let s = without_long_term(status_of(&[alert("Significant Delays", "Delays at Howard", 50, &["Red"], &[HOWARD], "20261221 13:00", None)]));
    assert_eq!(s.stations[0].state, StationState::Unclear);
    assert_eq!(s.stations[0].detail, "x", "the fixture's ShortDescription");
}

#[test]
fn closure_of_30_days_or_more_is_long_term() {
    let s = without_long_term(status_of(&[
        alert("Station Closure", "Jarvis closed for 30 days", 39, &["Red"], &[JARVIS], "20261201 00:00", Some("20261231 00:00")),
        alert("Station Closure", "Morse closed for 29 days", 39, &["Red"], &[MORSE], "20261201 00:00", Some("20261230 00:00")),
    ]));
    let state = |m: MapId| s.stations.iter().find(|e| e.station == m).map(|e| e.state);
    assert_eq!(state(JARVIS), Some(StationState::LongTerm), "exactly 30 days counts as long-term");
    assert_eq!(state(MORSE), Some(StationState::Closed), "29 days is a short closure: ✕");
}

#[test]
fn unclear_train_alert_marks_only_named_stations() {
    let s = without_long_term(status_of(&[alert("Special Note", "Police activity near Jarvis", 30, &["Red"], &[JARVIS], "20261221 13:00", None)]));
    assert_eq!(s.stations.len(), 1);
    assert_eq!((s.stations[0].station, s.stations[0].state), (JARVIS, StationState::Unclear));
    assert_eq!(s.stations[0].headline, "Police activity near Jarvis");
    assert!(s.segments.is_empty() && s.banners.is_empty());
}

#[test]
fn delay_at_one_station_is_unclear_not_dashed() {
    // A partial alert whose stations don't form a stretch can't be drawn as
    // one: those stations get the amber ring.
    let s = without_long_term(status_of(&[alert("Minor Delays", "Delays at Howard", 30, &["Red"], &[HOWARD], "20261221 13:00", None)]));
    assert!(s.segments.is_empty());
    assert_eq!(s.stations.len(), 1);
    assert_eq!(s.stations[0].state, StationState::Unclear);
}

#[test]
fn unclear_notice_naming_no_line_is_dropped() {
    // Not a train-service alert: no 'L' route named and no train impact.
    let s = without_long_term(status_of(&[alert("Special Note", "Art installation at Howard", 10, &[], &[HOWARD], "20261221 13:00", None)]));
    assert!(s.stations.is_empty(), "{s:?}");
}

#[test]
fn future_and_expired_alerts_are_ignored() {
    let s = without_long_term(status_of(&[
        alert("Station Closure", "Jarvis closed next week", 39, &["Red"], &[JARVIS], "20261228 00:00", None),
        alert("Station Closure", "Morse was closed", 39, &["Red"], &[MORSE], "20261201 00:00", Some("20261210 00:00")),
    ]));
    assert!(s.stations.is_empty(), "{s:?}");
}

#[test]
fn state_lake_long_term_closure_and_no_alerts() {
    let s = network_status(None, &now());
    // Q6: long-term closures are drawn faded, not ✕.
    assert!(s.stations.iter().any(|e| e.station == STATE_LAKE && e.state == StationState::LongTerm));
    assert!(s.segments.is_empty() && s.banners.is_empty());
}

#[test]
fn station_states_serialize_for_the_page() {
    let j = |st: StationState| serde_json::to_value(st).unwrap();
    assert_eq!(j(StationState::Closed), "closed");
    assert_eq!(j(StationState::LongTerm), "long_term");
    assert_eq!(j(StationState::Unclear), "unclear");
    assert_eq!(j(StationState::Notice), "notice");
}

// ------------------------------------------------------------ Purple Express

#[test]
fn pexp_segments_are_purple_south_of_howard() {
    assert!(is_pexp_segment(SegmentId::new(LineId::P, HOWARD, WILSON)));
    assert!(is_pexp_segment(SegmentId::new(LineId::P, WILSON, BELMONT)));
    assert!(is_pexp_segment(SegmentId::new(LineId::P, STATE_LAKE, CLARK_LAKE)), "the Loop counts");
    assert!(!is_pexp_segment(SegmentId::new(LineId::P, HOWARD, SOUTH_BLVD)), "Evanston branch");
    assert!(!is_pexp_segment(SegmentId::new(LineId::Red, HOWARD, JARVIS)), "other lines never count");
}

fn lat_lon(m: MapId) -> (f64, f64) {
    let s = cta_core::network::station(m).unwrap();
    (f64::from(s.lat_e6) / 1e6, f64::from(s.lon_e6) / 1e6)
}

/// A Positions response with one Purple train halfway between `a` and `next`.
fn purple(tmst: &str, a: MapId, next: MapId) -> cta_core::parse::positions::Positions {
    let ((la, oa), (lb, ob)) = (lat_lon(a), lat_lon(next));
    let body = format!(
        r#"{{"ctatt":{{"tmst":"{tmst}","errCd":"0","errNm":null,"route":[{{"@name":"p","train":[{{"rn":"501","destSt":"30203",
        "destNm":"Loop","trDr":"5","nextStaId":"{}","nextStpId":"30000","nextStaNm":"N","prdt":"{tmst}","arrT":"{tmst}",
        "isApp":"0","isDly":"0","flags":null,"lat":"{:.6}","lon":"{:.6}","heading":"180"}}]}}]}}}}"#,
        next.0,
        (la + lb) / 2.0,
        (oa + ob) / 2.0
    );
    parse_positions(body.as_bytes()).expect("positions")
}

fn no_trains(tmst: &str) -> cta_core::parse::positions::Positions {
    let body = format!(r#"{{"ctatt":{{"tmst":"{tmst}","errCd":"0","errNm":null,"route":[{{"@name":"p"}}]}}}}"#);
    parse_positions(body.as_bytes()).expect("positions")
}

#[test]
fn pexp_active_only_with_a_purple_train_south_of_howard() {
    let south = build_snapshot(&purple("2026-12-21T08:00:00", HOWARD, WILSON), 100, Default::default());
    assert_eq!(south.trains.len(), 1);
    assert!(south.pexp_active);
    let north = build_snapshot(&purple("2026-12-21T08:00:00", HOWARD, SOUTH_BLVD), 100, Default::default());
    assert_eq!(north.trains.len(), 1);
    assert!(!north.pexp_active, "Evanston-only Purple trains don't light the band");
    assert!(!build_snapshot(&no_trains("2026-12-21T08:00:00"), 100, Default::default()).pexp_active);
}

#[test]
fn pexp_band_fades_10_minutes_after_the_last_express() {
    assert_eq!(PEXP_HOLD_S, 600);
    let mut band = PexpBand::default();
    assert!(!build_snapshot_with(&no_trains("2026-12-21T07:00:00"), 100, Default::default(), &mut band).pexp_active, "off until seen");
    assert!(build_snapshot_with(&purple("2026-12-21T09:00:00", WILSON, BELMONT), 100, Default::default(), &mut band).pexp_active);
    for (t, on) in [("2026-12-21T09:05:00", true), ("2026-12-21T09:10:00", true), ("2026-12-21T09:10:01", false)] {
        let s = build_snapshot_with(&no_trains(t), 100, Default::default(), &mut band);
        assert_eq!(s.pexp_active, on, "at {t}");
    }
    // Back on as soon as another one runs.
    assert!(build_snapshot_with(&purple("2026-12-21T16:00:00", HOWARD, WILSON), 100, Default::default(), &mut band).pexp_active);
}

#[test]
fn pexp_band_needs_no_clock() {
    let mut b = PexpBand::default();
    let t = |s: &str| CtaTime::parse(s).unwrap();
    assert!(b.observe(true, t("2026-12-21T09:00:00")));
    assert!(b.observe(false, t("2026-12-21T08:59:00")), "an older response out of order keeps it on");
    assert!(!b.observe(false, t("2026-12-21T09:20:00")));
}

#[test]
fn fixture_shapes_classify() {
    let k = |f: &str| classify(&parse_alerts(&fixture(f)).unwrap().list[0]);
    assert_eq!(k("alerts_station_closed.json"), Kind::Closure);
    assert_eq!(k("alerts_partial_delay_stretch.json"), Kind::Partial);
    assert_eq!(k("alerts_no_service.json"), Kind::NoService);
    assert_eq!(k("alerts_elevator.json"), Kind::Elevator);
    // Fixture station ids are fake (99xxx): nothing may be drawn for them.
    let s = without_long_term(network_status(Some(&parse_alerts(&fixture("alerts_no_service.json")).unwrap()), &now()));
    assert!(s.segments.is_empty() && s.stations.is_empty());
    assert_eq!(s.banners.len(), 1, "no mappable stations → line note");
}

#[test]
fn unreadable_end_date_keeps_the_cross() {
    // Review cp-10: only a missing EventEnd means open-ended (Q35).
    let s = without_long_term(status_of(&[alert("Station Closure", "Jarvis Closed", 39, &["Red"], &[JARVIS], "20261221 13:00", Some("soon"))]));
    assert_eq!((s.stations[0].station, s.stations[0].state), (JARVIS, StationState::Closed));
}

#[test]
fn elevator_word_inside_a_train_headline_still_counts() {
    let s = without_long_term(status_of(&[alert(
        "Station Closure",
        "Trains bypass Jarvis; elevator also out",
        39,
        &["Red"],
        &[JARVIS],
        "20261221 13:00",
        Some("20261221 18:00"),
    )]));
    assert_eq!((s.stations[0].station, s.stations[0].state), (JARVIS, StationState::Closed));
}

#[test]
fn late_older_express_sighting_does_not_shorten_the_hold() {
    let mut b = PexpBand::default();
    let t = |s: &str| CtaTime::parse(s).unwrap();
    assert!(b.observe(true, t("2026-12-21T09:00:00")));
    assert!(b.observe(true, t("2026-12-21T08:55:00")), "late, older response");
    assert!(b.observe(false, t("2026-12-21T09:09:30")), "hold still counts from 09:00, not 08:55");
}

#[test]
fn purple_train_standing_at_howard_does_not_light_the_band() {
    // Architect review cp-10 (M1): a local waiting at Howard, facing north or
    // with no heading, may be snapped onto Howard–Wilson. Q39 says "south of".
    let (la, lo) = lat_lon(HOWARD);
    for heading in ["0", ""] {
        let body = format!(
            r#"{{"ctatt":{{"tmst":"2026-12-21T12:00:00","errCd":"0","errNm":null,"route":[{{"@name":"p","train":[{{"rn":"502","destSt":"30307",
            "destNm":"Linden","trDr":"1","nextStaId":"{}","nextStpId":"30000","nextStaNm":"Howard","prdt":"2026-12-21T12:00:00","arrT":"2026-12-21T12:00:00",
            "isApp":"1","isDly":"0","flags":null,"lat":"{la:.6}","lon":"{lo:.6}","heading":"{heading}"}}]}}]}}}}"#,
            HOWARD.0
        );
        let s = build_snapshot(&parse_positions(body.as_bytes()).expect("positions"), 100, Default::default());
        assert_eq!(s.trains.len(), 1, "heading {heading:?}");
        assert!(!s.pexp_active, "heading {heading:?}");
    }
}
