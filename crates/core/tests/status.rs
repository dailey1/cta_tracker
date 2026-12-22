//! Service alerts → map status, with real station ids.
mod common;

use common::fixture;
use cta_core::ids::{LineId, MapId};
use cta_core::parse::alerts::parse_alerts;
use cta_core::status::{classify, network_status, Kind, SegmentState, StationState, LONG_TERM_CLOSED};
use cta_core::time::CtaTime;

const HOWARD: MapId = MapId(40900);
const JARVIS: MapId = MapId(41190);
const MORSE: MapId = MapId(40100);
const LOYOLA: MapId = MapId(41300);
const STATE_LAKE: MapId = MapId(40260);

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
    let s = without_long_term(status_of(&[alert("Station Closure", "Jarvis Temporarily Closed", 39, &["Red"], &[JARVIS], "20261221 13:00", None)]));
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
fn elevator_alerts_are_popup_only() {
    let s = without_long_term(status_of(&[alert("Elevator Status", "Elevator at Howard Temporarily Out-of-Service", 10, &[], &[HOWARD], "20261221 13:00", None)]));
    assert_eq!(s.stations.len(), 1);
    assert_eq!(s.stations[0].state, StationState::Notice);
    assert!(s.segments.is_empty() && s.banners.is_empty());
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
    assert!(s.stations.iter().any(|e| e.station == STATE_LAKE && e.state == StationState::Closed));
    assert!(s.segments.is_empty() && s.banners.is_empty());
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
