//! Parsing fake CTA responses, including every known quirk.
mod common;

use common::fixture;
use cta_core::error::ErrorClass;
use cta_core::ids::{LineId, MapId};
use cta_core::parse::alerts::parse_alerts;
use cta_core::parse::arrivals::parse_arrivals;
use cta_core::parse::positions::parse_positions;

#[test]
fn positions_normal_multi_route() {
    let p = parse_positions(&fixture("positions_normal.json")).expect("parse");
    assert_eq!(p.timestamp.to_string(), "2026-12-21T14:05:00");
    assert_eq!(p.trains.len(), 4);
    assert_eq!(p.skipped, 0);
    let t = &p.trains[0];
    assert_eq!(t.line, LineId::Red);
    assert_eq!(t.run, "9901");
    assert_eq!(t.destination, "Fakeville");
    assert_eq!(t.dir, 1);
    assert_eq!(t.next_station, MapId(99010));
    assert_eq!(t.heading, Some(358));
    let pos = t.pos.expect("pos");
    assert!((pos.lat - 41.9).abs() < 1e-4 && (pos.lon + 87.63).abs() < 1e-4);
    assert!(!t.approaching && !t.delayed);
    // Green's `train` was a single object, not an array.
    assert!(p.trains.iter().any(|t| t.line == LineId::G && t.run == "9921"));
}

#[test]
fn positions_single_train_object() {
    let p = parse_positions(&fixture("positions_single_train_object.json")).expect("parse");
    assert_eq!(p.trains.len(), 1);
    assert_eq!(p.trains[0].line, LineId::Y);
}

#[test]
fn positions_route_without_train_key_is_empty_not_error() {
    let p = parse_positions(&fixture("positions_empty_route.json")).expect("overnight is not an error");
    assert!(p.trains.is_empty());
    assert_eq!(p.skipped, 0);
}

#[test]
fn positions_flags() {
    let d = parse_positions(&fixture("positions_delayed.json")).expect("parse");
    assert!(d.trains[0].delayed);
    assert_eq!(d.trains[0].line, LineId::Org);
    let a = parse_positions(&fixture("positions_approaching.json")).expect("parse");
    assert!(a.trains[0].approaching);
    assert_eq!(a.trains[0].line, LineId::Brn);
}

#[test]
fn positions_accept_real_numbers_and_skip_bad_entries() {
    // Numbers instead of strings, a train with no next station, an unknown
    // route, and a train at 0,0 (position dropped, train kept).
    let body = br#"{"ctatt":{"tmst":"2026-12-21T14:05:00","errCd":0,"errNm":null,"route":[
        {"@name":"red","train":[
            {"rn":901,"destNm":"Howard","trDr":1,"nextStaId":40900,"nextStaNm":"Howard",
             "prdt":"2026-12-21T14:04:30","arrT":"2026-12-21T14:06:30","isApp":1,"isDly":0,
             "lat":42.01,"lon":-87.67,"heading":350},
            {"rn":"902","destNm":"Howard","trDr":"1","nextStaNm":"?",
             "prdt":"2026-12-21T14:04:30","arrT":"2026-12-21T14:06:30","isApp":"0","isDly":"0"},
            {"rn":"903","destNm":"95th","trDr":"5","nextStaId":"40450","nextStaNm":"95th",
             "prdt":"2026-12-21T14:04:30","arrT":"2026-12-21T14:06:30","isApp":"0","isDly":"0",
             "lat":"0","lon":"0","heading":"180"}]},
        {"@name":"bus9","train":[{"rn":"1"}]}]}}"#;
    let p = parse_positions(body).expect("parse");
    assert_eq!(p.trains.len(), 2);
    assert_eq!(p.skipped, 2);
    assert!(p.trains[0].approaching);
    assert_eq!(p.trains[0].run, "901");
    assert_eq!(p.trains[1].pos, None, "0,0 is not a Chicago position");
}

#[test]
fn cta_error_codes() {
    assert_eq!(parse_positions(&fixture("error_invalid_key.json")), Err(ErrorClass::Cta(101)));
    assert_eq!(parse_positions(&fixture("error_limit_exceeded.json")), Err(ErrorClass::Cta(102)));
    assert_eq!(parse_arrivals(&fixture("error_invalid_key.json")), Err(ErrorClass::Cta(101)));
}

#[test]
fn malformed_bodies() {
    for f in ["malformed_syntax.json", "malformed_truncated.json"] {
        assert_eq!(parse_positions(&fixture(f)), Err(ErrorClass::Malformed), "{f}");
        assert_eq!(parse_arrivals(&fixture(f)), Err(ErrorClass::Malformed), "{f}");
        assert_eq!(parse_alerts(&fixture(f)), Err(ErrorClass::Malformed), "{f}");
    }
    assert_eq!(parse_positions(b""), Err(ErrorClass::Malformed));
    assert_eq!(parse_positions(b"<html>502 Bad Gateway</html>"), Err(ErrorClass::Malformed));
    assert_eq!(parse_positions(br#"{"ctatt":{"errCd":"0"}}"#), Err(ErrorClass::Malformed), "no timestamp");
    assert_eq!(parse_positions(br#"{"ctatt":{"tmst":"x","errCd":"zz"}}"#), Err(ErrorClass::Malformed));
}

#[test]
fn arrivals_sorted_with_flags() {
    let a = parse_arrivals(&fixture("arrivals_normal.json")).expect("parse");
    assert_eq!(a.list.len(), 4);
    assert!(a.list.windows(2).all(|w| w[0].arrive_at <= w[1].arrive_at));
    assert!(a.list[0].approaching);
    assert!(a.list[2].delayed);
    assert!(a.list[3].scheduled);
    assert_eq!(a.list[0].line, LineId::Red);
    assert_eq!(a.list[0].station, MapId(99010));
}

#[test]
fn arrivals_none() {
    let a = parse_arrivals(&fixture("arrivals_none.json")).expect("parse");
    assert!(a.list.is_empty());
    let missing = parse_arrivals(br#"{"ctatt":{"tmst":"2026-12-21T14:05:00","errCd":"0","errNm":null}}"#)
        .expect("no eta key is empty");
    assert!(missing.list.is_empty());
}

#[test]
fn alerts_shapes() {
    let c = parse_alerts(&fixture("alerts_station_closed.json")).expect("parse");
    assert_eq!(c.list.len(), 1);
    let a = &c.list[0];
    assert_eq!(a.impact, "Station Closure");
    assert_eq!(a.lines, vec![LineId::Red]);
    assert_eq!(a.stations, vec![MapId(99010)]);
    assert_eq!(a.severity, 39);
    assert_eq!(a.start.map(|t| t.to_string()).as_deref(), Some("2026-12-21T13:00:00"));
    assert_eq!(a.end, None);

    let s = parse_alerts(&fixture("alerts_partial_delay_stretch.json")).expect("parse");
    assert_eq!(s.list[0].stations.len(), 3);

    // Service given as a single object, not an array.
    let w = parse_alerts(&fixture("alerts_line_wide.json")).expect("parse");
    assert_eq!(w.list[0].lines, vec![LineId::Blue]);
    assert!(w.list[0].stations.is_empty());

    let e = parse_alerts(&fixture("alerts_elevator.json")).expect("parse");
    assert_eq!(e.list[0].impact, "Elevator Status");

    let none = parse_alerts(&fixture("alerts_none.json")).expect("no Alert key is empty");
    assert!(none.list.is_empty());
}

#[test]
fn alerts_error_code() {
    let body = br#"{"CTAAlerts":{"TimeStamp":"20261221 14:05","ErrorCode":"50","ErrorMessage":"Bad request"}}"#;
    assert_eq!(parse_alerts(body), Err(ErrorClass::Cta(50)));
}

#[test]
fn alerts_with_odd_impacted_service_keep_the_rest() {
    let body = br#"{"CTAAlerts":{"TimeStamp":"20261221 14:05","ErrorCode":"0","Alert":[
      {"AlertId":"1","Headline":"A","Impact":"Delays","ImpactedService":"none"},
      {"AlertId":"2","Headline":"B","Impact":"Delays","ImpactedService":null},
      {"AlertId":"3","Headline":"C","Impact":"Delays","ImpactedService":{"Service":{"ServiceType":"R","ServiceId":"Red"}}}]}}"#;
    let a = cta_core::parse::alerts::parse_alerts(body).expect("one odd alert must not sink the response");
    assert_eq!(a.list.len(), 3);
    assert!(a.list[0].lines.is_empty() && a.list[1].lines.is_empty());
    assert_eq!(a.list[2].lines, vec![cta_core::ids::LineId::Red]);
}

#[test]
fn alerts_request_includes_purple_express() {
    let spec = cta_core::request::alerts();
    let routes = &spec.params.iter().find(|(k, _)| *k == "routeid").unwrap().1;
    assert!(routes.split(',').any(|r| r == "Pexp"), "{routes}");
}
