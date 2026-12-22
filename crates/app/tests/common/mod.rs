//! Shared test helpers: a scriptable fake transport and request helpers.
#![allow(dead_code)]

use std::sync::atomic::{AtomicUsize, Ordering};
use std::sync::{Arc, Mutex};
use std::time::Duration;

use axum::body::Body;
use axum::http::{Request, StatusCode};
use axum::Router;
use cta_app::transport::{BoxFut, Fetched, Transport};
use cta_core::request::{Endpoint, RequestSpec};
use http_body_util::BodyExt;
use tower::ServiceExt;

pub type Reply = Box<dyn Fn(&RequestSpec) -> Fetched + Send>;

pub struct Fake {
    pub calls: AtomicUsize,
    pub reply: Mutex<Reply>,
    pub delay: Duration,
    pub elapsed_ms: u32,
    pub seen: Mutex<Vec<Endpoint>>,
}

impl Fake {
    pub fn new(reply: impl Fn(&RequestSpec) -> Fetched + Send + 'static) -> Arc<Fake> {
        Arc::new(Fake {
            calls: AtomicUsize::new(0),
            reply: Mutex::new(Box::new(reply)),
            delay: Duration::ZERO,
            elapsed_ms: 120,
            seen: Mutex::new(Vec::new()),
        })
    }
    pub fn slow(reply: impl Fn(&RequestSpec) -> Fetched + Send + 'static, delay: Duration) -> Arc<Fake> {
        Arc::new(Fake {
            calls: AtomicUsize::new(0),
            reply: Mutex::new(Box::new(reply)),
            delay,
            elapsed_ms: 120,
            seen: Mutex::new(Vec::new()),
        })
    }
    pub fn calls(&self) -> usize {
        self.calls.load(Ordering::SeqCst)
    }
    pub fn set_reply(&self, reply: impl Fn(&RequestSpec) -> Fetched + Send + 'static) {
        *self.reply.lock().unwrap() = Box::new(reply);
    }
}

impl Transport for Fake {
    fn fetch<'a>(&'a self, spec: &'a RequestSpec) -> BoxFut<'a, (Fetched, u32)> {
        Box::pin(async move {
            self.calls.fetch_add(1, Ordering::SeqCst);
            self.seen.lock().unwrap().push(spec.endpoint);
            if !self.delay.is_zero() {
                tokio::time::sleep(self.delay).await;
            }
            let r = (self.reply.lock().unwrap())(spec);
            (r, self.elapsed_ms)
        })
    }
}

pub fn ok(body: impl Into<Vec<u8>>) -> Fetched {
    Fetched::Response { status: 200, body: body.into() }
}

pub fn core_fixture(name: &str) -> Vec<u8> {
    let p = std::path::Path::new(env!("CARGO_MANIFEST_DIR")).join("../core/tests/fixtures").join(name);
    std::fs::read(p).expect("fixture")
}

/// One Red train between Sox-35th and 47th, positioned with real coordinates.
pub const POSITIONS_ONE_TRAIN: &str = r#"{"ctatt":{"tmst":"2026-12-21T14:05:00","errCd":"0","errNm":null,"route":[
 {"@name":"red","train":[{"rn":"812","destSt":"30089","destNm":"95th/Dan Ryan","trDr":"5","nextStaId":"41230",
  "nextStpId":"30238","nextStaNm":"47th","prdt":"2026-12-21T14:04:40","arrT":"2026-12-21T14:06:40","isApp":"0",
  "isDly":"0","flags":null,"lat":"41.8240","lon":"-87.6308","heading":"178"}]},
 {"@name":"pink"}]}}"#;

/// One active closure alert for Jarvis (Red Line).
pub const ALERTS_ONE_CLOSURE: &str = r#"{"CTAAlerts":{"TimeStamp":"20261221 14:05","ErrorCode":"0","ErrorMessage":null,"Alert":[
 {"AlertId":"1","Headline":"Jarvis Temporarily Closed","ShortDescription":"x","Impact":"Station Closure","SeverityScore":"39",
  "MajorAlert":"0","EventStart":"20261221 13:00","EventEnd":"20261221 18:00","ImpactedService":{"Service":[
   {"ServiceType":"R","ServiceId":"Red"},{"ServiceType":"T","ServiceId":"41190"}]}}]}}"#;

/// GET as a browser would send it (with a Host header).
pub async fn get(app: &Router, uri: &str) -> (StatusCode, String, axum::http::HeaderMap) {
    get_host(app, uri, Some("127.0.0.1:8080")).await
}

pub async fn get_host(app: &Router, uri: &str, host: Option<&str>) -> (StatusCode, String, axum::http::HeaderMap) {
    let mut req = Request::get(uri);
    if let Some(h) = host {
        req = req.header("host", h);
    }
    let resp = app.clone().oneshot(req.body(Body::empty()).unwrap()).await.unwrap();
    let status = resp.status();
    let headers = resp.headers().clone();
    let body = resp.into_body().collect().await.unwrap().to_bytes();
    (status, String::from_utf8_lossy(&body).into_owned(), headers)
}

pub fn json(s: &str) -> serde_json::Value {
    serde_json::from_str(s).unwrap_or_else(|e| panic!("not JSON ({e}): {s}"))
}
