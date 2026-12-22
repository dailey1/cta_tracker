//! Server behaviour with a fake CTA: caching, errors, health, page.
mod common;

use std::sync::Arc;
use std::time::Duration;

use axum::http::StatusCode;
use common::*;
use cta_app::routes::{router, AppState};
use cta_app::transport::Fetched;
use cta_core::request::Endpoint;

fn app(fake: &Arc<Fake>) -> axum::Router {
    router(AppState::new(fake.clone()))
}

fn positions_and_alerts(spec: &cta_core::request::RequestSpec) -> Fetched {
    match spec.endpoint {
        Endpoint::Alerts => ok(ALERTS_ONE_CLOSURE),
        _ => ok(POSITIONS_ONE_TRAIN),
    }
}

fn positions_calls(fake: &Fake) -> usize {
    fake.seen.lock().unwrap().iter().filter(|e| **e == Endpoint::Positions).count()
}

#[tokio::test(start_paused = true)]
async fn snapshot_ok_and_cached_for_30s() {
    let fake = Fake::new(positions_and_alerts);
    let app = app(&fake);
    let (st, body, h) = get(&app, "/api/snapshot").await;
    assert_eq!(st, StatusCode::OK);
    assert_eq!(h.get("cache-control").unwrap(), "no-store");
    let v = json(&body);
    assert_eq!(v["trains"].as_array().unwrap().len(), 1);
    assert_eq!(v["trains"][0]["segment"], "Red-40190-41230");
    assert_eq!(v["trains"][0]["lane"], "f");
    assert_eq!(v["zone"], "CST");
    assert_eq!(v["latency"], "ok");

    get(&app, "/api/snapshot").await;
    assert_eq!(positions_calls(&fake), 1, "second request within 30 s is served from cache");
    tokio::time::advance(Duration::from_secs(31)).await;
    get(&app, "/api/snapshot").await;
    assert_eq!(positions_calls(&fake), 2, "after 30 s the CTA is asked again");
}

#[tokio::test(start_paused = true)]
async fn alerts_become_status_and_are_cached_for_5_minutes() {
    let fake = Fake::new(positions_and_alerts);
    let app = app(&fake);
    let v = json(&get(&app, "/api/snapshot").await.1);
    let closed: Vec<_> = v["status"]["stations"].as_array().unwrap().iter()
        .filter(|s| s["state"] == "closed").map(|s| s["station"].as_u64().unwrap()).collect();
    assert!(closed.contains(&41190), "Jarvis closure from the alert: {v}");
    let alerts_calls = || fake.seen.lock().unwrap().iter().filter(|e| **e == Endpoint::Alerts).count();
    assert_eq!(alerts_calls(), 1);
    tokio::time::advance(Duration::from_secs(61)).await;
    get(&app, "/api/snapshot").await;
    assert_eq!(alerts_calls(), 1, "alerts cached for 5 minutes");
    tokio::time::advance(Duration::from_secs(300)).await;
    get(&app, "/api/snapshot").await;
    assert_eq!(alerts_calls(), 2);
}

#[tokio::test]
async fn alerts_failure_never_hides_trains() {
    let fake = Fake::new(|spec| match spec.endpoint {
        Endpoint::Alerts => Fetched::TimedOut,
        _ => ok(POSITIONS_ONE_TRAIN),
    });
    let (st, body, _) = get(&app(&fake), "/api/snapshot").await;
    assert_eq!(st, StatusCode::OK);
    let v = json(&body);
    assert_eq!(v["trains"].as_array().unwrap().len(), 1);
    assert!(v["status"]["segments"].as_array().unwrap().is_empty());
}

#[tokio::test(start_paused = true)]
async fn concurrent_requests_share_one_cta_call() {
    let fake = Fake::slow(positions_and_alerts, Duration::from_secs(2));
    let app = app(&fake);
    let reqs = (0..6).map(|_| {
        let app = app.clone();
        tokio::spawn(async move { get(&app, "/api/snapshot").await.0 })
    });
    for r in reqs.collect::<Vec<_>>() {
        assert_eq!(r.await.unwrap(), StatusCode::OK);
    }
    assert_eq!(fake.calls(), 2, "one positions call and one alerts call for six requests");
}

#[tokio::test(start_paused = true)]
async fn no_cta_calls_without_browser_requests() {
    let fake = Fake::new(positions_and_alerts);
    let _app = app(&fake);
    tokio::time::advance(Duration::from_secs(600)).await;
    assert_eq!(fake.calls(), 0);
}

#[tokio::test]
async fn failures_are_503_with_class_and_not_cached() {
    let fake = Fake::new(|_| Fetched::Response { status: 500, body: b"oops".to_vec() });
    let app = app(&fake);
    let (st, body, _) = get(&app, "/api/snapshot").await;
    assert_eq!(st, StatusCode::SERVICE_UNAVAILABLE);
    let v = json(&body);
    assert_eq!(v["error"]["kind"], "http");
    assert_eq!(v["error"]["code"], 500);
    assert!(v["last_ok"].is_null());
    get(&app, "/api/snapshot").await;
    assert_eq!(positions_calls(&fake), 2, "errors are retried, not cached");

    fake.set_reply(|_| Fetched::TimedOut);
    assert_eq!(json(&get(&app, "/api/snapshot").await.1)["error"]["kind"], "timeout");
    fake.set_reply(|_| Fetched::ConnectFailed);
    assert_eq!(json(&get(&app, "/api/snapshot").await.1)["error"]["kind"], "network");
    fake.set_reply(|_| ok(core_fixture("error_invalid_key.json")));
    let v = json(&get(&app, "/api/snapshot").await.1);
    assert_eq!((v["error"]["kind"].as_str(), v["error"]["code"].as_u64()), (Some("cta"), Some(101)));
    fake.set_reply(|_| ok(core_fixture("malformed_truncated.json")));
    assert_eq!(json(&get(&app, "/api/snapshot").await.1)["error"]["kind"], "malformed");
}

#[tokio::test]
async fn overnight_empty_is_ok() {
    let fake = Fake::new(|_| ok(core_fixture("positions_empty_route.json")));
    let (st, body, _) = get(&app(&fake), "/api/snapshot").await;
    assert_eq!(st, StatusCode::OK);
    assert!(json(&body)["trains"].as_array().unwrap().is_empty());
}

#[tokio::test]
async fn slow_cta_is_flagged() {
    let fake = Arc::new(Fake { elapsed_ms: 7_000, ..Arc::try_unwrap(Fake::new(|_| ok(POSITIONS_ONE_TRAIN))).ok().unwrap() });
    let v = json(&get(&app(&fake), "/api/snapshot").await.1);
    assert_eq!(v["latency"], "slow");
}

#[tokio::test]
async fn health_tracks_last_ok_and_last_error() {
    let fake = Fake::new(|_| ok(POSITIONS_ONE_TRAIN));
    let app = app(&fake);
    let v = json(&get(&app, "/health").await.1);
    assert_eq!(v["up"], true);
    assert!(v["last_ok"].is_null() && v["last_error"].is_null());
    assert_eq!(fake.calls(), 0, "/health never calls the CTA");

    get(&app, "/api/snapshot").await;
    let v = json(&get(&app, "/health").await.1);
    assert_eq!(v["last_ok"], "2026-12-21T14:05:00");

    tokio::time::sleep(Duration::from_millis(1)).await;
    let fake2 = Fake::new(|_| Fetched::TimedOut);
    let app2 = router(AppState::new(fake2));
    get(&app2, "/api/snapshot").await;
    assert_eq!(json(&get(&app2, "/health").await.1)["last_error"], "timeout");
}

#[tokio::test(start_paused = true)]
async fn arrivals_per_station_with_own_cache() {
    let fake = Fake::new(|spec| {
        assert_eq!(spec.endpoint, Endpoint::Arrivals);
        ok(core_fixture("arrivals_none.json"))
    });
    let app = app(&fake);
    let (st, body, _) = get(&app, "/api/arrivals/40380").await;
    assert_eq!(st, StatusCode::OK);
    let v = json(&body);
    assert_eq!(v["station_name"], "Clark/Lake");
    assert!(v["next"].as_array().unwrap().is_empty());
    get(&app, "/api/arrivals/40380").await;
    assert_eq!(fake.calls(), 1, "same station cached");
    get(&app, "/api/arrivals/40900").await;
    assert_eq!(fake.calls(), 2, "different station fetched");
}

#[tokio::test]
async fn arrivals_unknown_station_is_404_without_cta_call() {
    let fake = Fake::new(|_| ok("{}"));
    let app = app(&fake);
    assert_eq!(get(&app, "/api/arrivals/12345").await.0, StatusCode::NOT_FOUND);
    assert_eq!(get(&app, "/api/arrivals/notanumber").await.0, StatusCode::BAD_REQUEST);
    assert_eq!(fake.calls(), 0);
}

#[tokio::test]
async fn page_and_assets() {
    let fake = Fake::new(|_| ok("{}"));
    let app = app(&fake);
    let (st, body, h) = get(&app, "/").await;
    assert_eq!(st, StatusCode::OK);
    assert!(body.contains("id=\"cta-map\""), "map SVG is inlined");
    assert!(!body.contains("<!--MAP-->"));
    assert!(h.get("content-security-policy").unwrap().to_str().unwrap().contains("default-src 'self'"));
    assert_eq!(get(&app, "/app.js").await.0, StatusCode::OK);
    assert_eq!(get(&app, "/app.css").await.0, StatusCode::OK);
    assert_eq!(get(&app, "/nope").await.0, StatusCode::NOT_FOUND);
    assert_eq!(fake.calls(), 0, "serving the page never calls the CTA");
}

#[tokio::test(start_paused = true)]
async fn cta_error_bodies_are_not_cached_even_though_http_200() {
    let fake = Fake::new(|_| ok(core_fixture("error_limit_exceeded.json")));
    let app = app(&fake);
    get(&app, "/api/snapshot").await;
    fake.set_reply(positions_and_alerts);
    let (st, _, _) = get(&app, "/api/snapshot").await;
    assert_eq!(st, StatusCode::OK, "recovers on the next request");
    assert_eq!(positions_calls(&fake), 2);
}
