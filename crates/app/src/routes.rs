//! HTTP routes. Handlers fetch (through the cache), hand bytes to core, and
//! serialize core's view models. No parsing or placement happens here.
use std::sync::{Arc, Mutex};

use axum::extract::{Path, State};
use axum::http::{header, HeaderValue, StatusCode};
use axum::response::{Html, IntoResponse, Response};
use axum::routing::get;
use axum::{Json, Router};
use cta_core::config::{ALERTS_TTL_S, ARRIVALS_TTL_S, POSITIONS_TTL_S};
use cta_core::error::{classify, ErrorClass};
use cta_core::ids::MapId;
use cta_core::network::station;
use cta_core::parse::alerts::parse_alerts;
use cta_core::parse::arrivals::parse_arrivals;
use cta_core::parse::positions::parse_positions;
use cta_core::request::{self, Endpoint, RequestSpec};
use cta_core::snapshot::{build_arrivals_view, build_snapshot};
use cta_core::status::network_status;
use serde::Serialize;
use tracing::warn;

use crate::cache::{Entry, Keyed, Slot};
use crate::transport::{Fetched, Transport};

const INDEX_HTML: &str = include_str!("../web/index.html");
const MAP_SVG: &str = include_str!("../web/map.svg");
const APP_JS: &str = include_str!("../web/app.js");
const APP_CSS: &str = include_str!("../web/app.css");
const CSP: &str = "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; \
                   connect-src 'self'; frame-ancestors 'none'; base-uri 'none'";

#[derive(Default, Clone, Serialize)]
pub struct Health {
    pub up: bool,
    /// CTA timestamp of the last successful positions response.
    pub last_ok: Option<String>,
    /// Class of the most recent failure (cleared on success).
    pub last_error: Option<&'static str>,
}

pub struct AppState {
    transport: Arc<dyn Transport>,
    positions: Slot,
    alerts: Slot,
    arrivals: Keyed<MapId>,
    health: Mutex<Health>,
    index: String,
}

impl AppState {
    pub fn new(transport: Arc<dyn Transport>) -> Arc<AppState> {
        Arc::new(AppState {
            transport,
            positions: Slot::new(POSITIONS_TTL_S),
            alerts: Slot::new(ALERTS_TTL_S),
            arrivals: Keyed::new(ARRIVALS_TTL_S),
            health: Mutex::new(Health { up: true, ..Health::default() }),
            index: INDEX_HTML.replace("<!--MAP-->", MAP_SVG),
        })
    }

    /// Fetch through `slot`; only responses that `parses` accepts are cached.
    async fn fetch(&self, slot: &Slot, spec: RequestSpec, parses: fn(&Fetched) -> bool) -> Entry {
        let t = self.transport.clone();
        slot.get_or_fetch(|| async move { t.fetch(&spec).await }, parses).await
    }

    fn record(&self, endpoint: Endpoint, r: Result<Option<String>, ErrorClass>) {
        let mut h = self.health.lock().unwrap_or_else(|p| p.into_inner());
        match r {
            Ok(ts) => {
                if let Some(ts) = ts {
                    h.last_ok = Some(ts);
                }
                h.last_error = None;
            }
            Err(class) => {
                // Endpoint name and error class only: never URLs or bodies.
                warn!(endpoint = endpoint.as_str(), error = class.as_str(), "CTA request failed");
                h.last_error = Some(class.as_str());
            }
        }
    }

    fn last_ok(&self) -> Option<String> {
        self.health.lock().unwrap_or_else(|p| p.into_inner()).last_ok.clone()
    }
}

pub fn router(state: Arc<AppState>) -> Router {
    Router::new()
        .route("/", get(index))
        .route("/app.js", get(|| async { asset(APP_JS, "text/javascript; charset=utf-8") }))
        .route("/app.css", get(|| async { asset(APP_CSS, "text/css; charset=utf-8") }))
        .route("/api/snapshot", get(snapshot))
        .route("/api/arrivals/{mapid}", get(arrivals))
        .route("/health", get(health))
        .with_state(state)
}

fn asset(body: &'static str, ctype: &'static str) -> Response {
    ([(header::CONTENT_TYPE, ctype), (header::CACHE_CONTROL, "no-cache")], body).into_response()
}

async fn index(State(s): State<Arc<AppState>>) -> Response {
    let mut r = Html(s.index.clone()).into_response();
    r.headers_mut().insert(header::CONTENT_SECURITY_POLICY, HeaderValue::from_static(CSP));
    r.headers_mut().insert(header::CACHE_CONTROL, HeaderValue::from_static("no-cache"));
    r
}

#[derive(Serialize)]
struct ApiError {
    error: ErrorClass,
    last_ok: Option<String>,
}

fn api_json<T: Serialize>(status: StatusCode, v: &T) -> Response {
    let mut r = (status, Json(v)).into_response();
    r.headers_mut().insert(header::CACHE_CONTROL, HeaderValue::from_static("no-store"));
    r
}

fn unavailable(s: &AppState, error: ErrorClass) -> Response {
    api_json(StatusCode::SERVICE_UNAVAILABLE, &ApiError { error, last_ok: s.last_ok() })
}

async fn snapshot(State(s): State<Arc<AppState>>) -> Response {
    let e = s.fetch(&s.positions, request::positions(), |f| classify(f.outcome()).and_then(parse_positions).is_ok()).await;
    let result = classify(e.fetched.outcome()).and_then(parse_positions);
    match result {
        Ok(p) => {
            // Alerts are optional decoration: a failure there never hides trains.
            let a = s.fetch(&s.alerts, request::alerts(), |f| classify(f.outcome()).and_then(parse_alerts).is_ok()).await;
            let alerts = match classify(a.fetched.outcome()).and_then(parse_alerts) {
                Ok(list) => Some(list),
                Err(class) => {
                    warn!(endpoint = Endpoint::Alerts.as_str(), error = class.as_str(), "CTA request failed");
                    None
                }
            };
            let status = network_status(alerts.as_ref(), &p.timestamp);
            let snap = build_snapshot(&p, e.elapsed_ms, status);
            s.record(Endpoint::Positions, Ok(Some(snap.timestamp.to_string())));
            api_json(StatusCode::OK, &snap)
        }
        Err(class) => {
            s.record(Endpoint::Positions, Err(class));
            unavailable(&s, class)
        }
    }
}

async fn arrivals(State(s): State<Arc<AppState>>, Path(id): Path<u32>) -> Response {
    let id = MapId(id);
    if station(id).is_none() {
        return api_json(StatusCode::NOT_FOUND, &serde_json::json!({ "error": "unknown_station" }));
    }
    let slot = s.arrivals.slot(id).await;
    let e = s.fetch(&slot, request::arrivals(id), |f| classify(f.outcome()).and_then(parse_arrivals).is_ok()).await;
    match classify(e.fetched.outcome()).and_then(parse_arrivals) {
        Ok(a) => {
            s.record(Endpoint::Arrivals, Ok(None));
            api_json(StatusCode::OK, &build_arrivals_view(&a, id))
        }
        Err(class) => {
            s.record(Endpoint::Arrivals, Err(class));
            unavailable(&s, class)
        }
    }
}

async fn health(State(s): State<Arc<AppState>>) -> Response {
    let h = s.health.lock().unwrap_or_else(|p| p.into_inner()).clone();
    api_json(StatusCode::OK, &h)
}
