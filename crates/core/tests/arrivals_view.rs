//! The station popup's "next 3 arrivals" view model.
mod common;

use common::fixture;
use cta_core::ids::{LineId, MapId};
use cta_core::parse::arrivals::parse_arrivals;
use cta_core::snapshot::build_arrivals_view;
use cta_core::time::Zone;

#[test]
fn next_three_soonest_first_in_central_time() {
    let a = parse_arrivals(&fixture("arrivals_normal.json")).expect("parse");
    let v = build_arrivals_view(&a, MapId(99010));
    assert_eq!(v.next.len(), 3, "at most three shown");
    assert_eq!(v.next[0].time, "2:06p");
    assert_eq!(v.next[0].minutes, 1);
    assert!(v.next[0].approaching);
    assert_eq!(v.next[1].time, "2:09p");
    assert_eq!(v.next[2].minutes, 9);
    assert!(v.next[2].delayed);
    assert_eq!(v.next[0].line, LineId::Red);
    assert_eq!(v.zone, Zone::Cst);
}

#[test]
fn real_station_gets_its_name_and_empty_list_is_fine() {
    let a = parse_arrivals(&fixture("arrivals_none.json")).expect("parse");
    let v = build_arrivals_view(&a, MapId(40380));
    assert_eq!(v.station_name, "Clark/Lake");
    assert!(v.next.is_empty());
}

#[test]
fn past_arrivals_are_dropped() {
    let body = br#"{"ctatt":{"tmst":"2026-12-21T14:05:00","errCd":"0","eta":[
      {"staId":"40380","staNm":"Clark/Lake","rn":"1","rt":"Blue","destNm":"O'Hare","prdt":"2026-12-21T14:00:00","arrT":"2026-12-21T14:02:00","isApp":"0","isSch":"0","isDly":"0","isFlt":"0"},
      {"staId":"40380","staNm":"Clark/Lake","rn":"2","rt":"Brn","destNm":"Kimball","prdt":"2026-12-21T14:04:00","arrT":"2026-12-21T14:07:00","isApp":"0","isSch":"0","isDly":"0","isFlt":"0"}]}}"#;
    let v = build_arrivals_view(&parse_arrivals(body).unwrap(), MapId(40380));
    assert_eq!(v.next.len(), 1);
    assert_eq!(v.next[0].line, LineId::Brn);
}

#[test]
fn unreliable_predictions_are_not_shown() {
    let body = String::from_utf8(fixture("arrivals_normal.json")).unwrap();
    // Flag every prediction as faulty: nothing should be listed.
    let flagged = body.replace("\"isFlt\": \"0\"", "\"isFlt\": \"1\"");
    assert_ne!(flagged, body, "fixture must carry isFlt flags");
    let a = parse_arrivals(flagged.as_bytes()).unwrap();
    let id = a.list[0].station;
    assert!(build_arrivals_view(&a, id).next.is_empty());
}

#[test]
fn arrival_times_are_12_hour() {
    let body = br#"{"ctatt":{"tmst":"2026-12-21T23:58:00","errCd":"0","eta":[
      {"staId":"40380","staNm":"Clark/Lake","rn":"1","rt":"Blue","destNm":"O'Hare","prdt":"2026-12-21T23:57:00","arrT":"2026-12-21T23:59:30","isApp":"0","isSch":"0","isDly":"0","isFlt":"0"},
      {"staId":"40380","staNm":"Clark/Lake","rn":"2","rt":"Brn","destNm":"Kimball","prdt":"2026-12-21T23:57:00","arrT":"2026-12-22T00:03:00","isApp":"0","isSch":"0","isDly":"0","isFlt":"0"}]}}"#;
    let v = build_arrivals_view(&parse_arrivals(body).unwrap(), MapId(40380));
    assert_eq!(v.next[0].time, "11:59p");
    assert_eq!(v.next[1].time, "12:03a", "past midnight");
}
