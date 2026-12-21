//! Request specs never carry the key; transport outcomes classify correctly.
use cta_core::config::SLOW_MS;
use cta_core::error::{classify, latency, ErrorClass, Latency, TransportOutcome};
use cta_core::ids::MapId;
use cta_core::request::{self, Endpoint, Host};

#[test]
fn request_specs_have_no_key() {
    for spec in [request::positions(), request::arrivals(MapId(40380)), request::alerts()] {
        for (k, v) in &spec.params {
            assert!(!k.eq_ignore_ascii_case("key"), "{:?} has a key param", spec.endpoint);
            assert!(!v.to_ascii_lowercase().contains("key"), "{:?} value mentions key", spec.endpoint);
        }
        assert!(spec.path.starts_with("/api/1.0/"));
        assert!(spec.params.iter().any(|(k, v)| *k == "outputType" && v == "JSON"));
    }
}

#[test]
fn request_specs_target_the_right_service() {
    let p = request::positions();
    assert_eq!((p.endpoint, p.host), (Endpoint::Positions, Host::TrainTracker));
    assert!(p.host.needs_key());
    assert!(p.params.contains(&("rt", "Red,Blue,Brn,G,Org,P,Pink,Y".to_string())));
    let a = request::arrivals(MapId(40380));
    assert!(a.params.contains(&("mapid", "40380".to_string())));
    let al = request::alerts();
    assert_eq!(al.host, Host::Alerts);
    assert!(!al.host.needs_key(), "the alerts API needs no key; don't send it there");
    assert!(Host::TrainTracker.base_url().starts_with("https://"));
    assert!(Host::Alerts.base_url().starts_with("https://"));
    assert_eq!(Endpoint::Arrivals.as_str(), "arrivals");
}

#[test]
fn transport_outcomes() {
    assert_eq!(classify(TransportOutcome::Response { status: 200, body: b"{}" }), Ok(&b"{}"[..]));
    assert_eq!(classify(TransportOutcome::Response { status: 500, body: b"oops" }), Err(ErrorClass::Http(500)));
    assert_eq!(classify(TransportOutcome::Response { status: 404, body: b"" }), Err(ErrorClass::Http(404)));
    assert_eq!(classify(TransportOutcome::TimedOut), Err(ErrorClass::Timeout));
    assert_eq!(classify(TransportOutcome::ConnectFailed), Err(ErrorClass::Network));
}

#[test]
fn error_names_are_stable() {
    assert_eq!(ErrorClass::Timeout.as_str(), "timeout");
    assert_eq!(ErrorClass::Http(503).as_str(), "http");
    assert_eq!(ErrorClass::Cta(101).as_str(), "cta");
    assert_eq!(ErrorClass::Malformed.as_str(), "malformed");
    assert_eq!(ErrorClass::Network.as_str(), "network");
}

#[test]
fn slow_threshold() {
    assert_eq!(latency(0), Latency::Ok);
    assert_eq!(latency(SLOW_MS), Latency::Ok);
    assert_eq!(latency(SLOW_MS + 1), Latency::Slow);
}
