//! HTTP routes. Handlers fetch (through the cache), hand bytes to core, and
//! serialize core's view models. No parsing or placement happens here.
use std::sync::{Arc, Mutex};

use axum::extract::{Path, State};
use axum::http::{header, HeaderValue, StatusCode};
use axum::response::{Html, IntoResponse, Response};
use axum::routing::get;
use axum::{Json, Router};
use cta_core::config::{
    ALERTS_FAIL_TTL_S, ALERTS_TTL_S, ARRIVALS_BURST, ARRIVALS_PER_MINUTE, ARRIVALS_TTL_S, FAIL_TTL_S, POSITIONS_TTL_S,
};
use cta_core::error::{classify, ErrorClass};
use cta_core::ids::MapId;
use cta_core::network::station;
use cta_core::parse::alerts::parse_alerts;
use cta_core::parse::arrivals::parse_arrivals;
use cta_core::parse::positions::parse_positions;
use cta_core::request::{self, Endpoint, RequestSpec};
use cta_core::snapshot::{build_arrivals_view, build_snapshot_with};
use cta_core::status::{network_status, PexpBand};
use serde::Serialize;
use tracing::warn;

use crate::cache::{Bucket, Entry, Keyed, Slot};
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
    /// Class of the most recent positions failure (cleared on success).
    pub last_error: Option<&'static str>,
    /// Class of the most recent alerts failure (cleared on success).
    pub alerts_error: Option<&'static str>,
}

pub struct AppState {
    transport: Arc<dyn Transport>,
    positions: Slot,
    alerts: Slot,
    arrivals: Keyed<MapId>,
    arrivals_budget: Bucket,
    health: Mutex<Health>,
    /// When a Purple train was last seen south of Howard (core has no clock).
    pexp: Mutex<PexpBand>,
    index: String,
    /// Extra hostnames accepted in the Host header (IPs and localhost always are).
    allowed_hosts: Vec<String>,
}

impl AppState {
    pub fn new(transport: Arc<dyn Transport>) -> Arc<AppState> {
        AppState::with_hosts(transport, Vec::new())
    }

    pub fn with_hosts(transport: Arc<dyn Transport>, allowed_hosts: Vec<String>) -> Arc<AppState> {
        Arc::new(AppState {
            transport,
            positions: Slot::new(POSITIONS_TTL_S, FAIL_TTL_S),
            alerts: Slot::new(ALERTS_TTL_S, ALERTS_FAIL_TTL_S),
            arrivals: Keyed::new(ARRIVALS_TTL_S, FAIL_TTL_S),
            arrivals_budget: Bucket::new(ARRIVALS_PER_MINUTE, ARRIVALS_BURST),
            health: Mutex::new(Health { up: true, ..Health::default() }),
            pexp: Mutex::new(PexpBand::default()),
            index: INDEX_HTML.replace("<!--MAP-->", MAP_SVG),
            allowed_hosts: allowed_hosts.into_iter().map(|h| h.to_ascii_lowercase()).collect(),
        })
    }

    /// Host header check (defends against DNS rebinding): IP literals and
    /// `localhost` are fine; other names only if passed with `--allow-host`.
    fn host_ok(&self, host: Option<&str>) -> bool {
        let Some(host) = host else { return false };
        let host = host.trim().to_ascii_lowercase();
        let name = if let Some(rest) = host.strip_prefix('[') {
            rest.split(']').next().unwrap_or("")
        } else {
            host.rsplit_once(':').map_or(host.as_str(), |(h, p)| if p.chars().all(|c| c.is_ascii_digit()) { h } else { host.as_str() })
        };
        name == "localhost" || name.parse::<std::net::IpAddr>().is_ok() || self.allowed_hosts.iter().any(|a| a == name)
    }

    /// Fetch through `slot`; only responses that `parses` accepts are cached.
    async fn fetch(&self, slot: &Slot, spec: RequestSpec, parses: fn(&Fetched) -> bool) -> Entry {
        let t = self.transport.clone();
        slot.get_or_fetch(|| async move { t.fetch(&spec).await }, parses).await
    }

    /// Update health and log failures (endpoint name and error class only:
    /// never URLs or bodies). Only positions affect `last_ok`/`last_error`.
    fn record(&self, endpoint: Endpoint, r: Result<Option<String>, ErrorClass>) {
        if let Err(class) = r {
            warn!(endpoint = endpoint.as_str(), error = class.as_str(), "CTA request failed");
        }
        let mut h = self.health.lock().unwrap_or_else(|p| p.into_inner());
        match (endpoint, r) {
            (Endpoint::Positions, Ok(ts)) => {
                if ts.is_some() {
                    h.last_ok = ts;
                }
                h.last_error = None;
            }
            (Endpoint::Positions, Err(class)) => h.last_error = Some(class.as_str()),
            (Endpoint::Alerts, Ok(_)) => h.alerts_error = None,
            (Endpoint::Alerts, Err(class)) => h.alerts_error = Some(class.as_str()),
            (Endpoint::Arrivals, _) => {}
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
        .layer(axum::middleware::from_fn_with_state(state.clone(), check_host))
        .with_state(state)
}

async fn check_host(
    State(s): State<Arc<AppState>>,
    req: axum::extract::Request,
    next: axum::middleware::Next,
) -> Response {
    let host = req.headers().get(header::HOST).and_then(|h| h.to_str().ok());
    if s.host_ok(host) {
        next.run(req).await
    } else {
        (StatusCode::MISDIRECTED_REQUEST, "unknown host (start with --allow-host NAME to permit it)").into_response()
    }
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
    // Positions and alerts are fetched together, so a slow or dead Alerts API
    // never delays the trains by more than the positions call itself.
    let (e, a) = tokio::join!(
        s.fetch(&s.positions, request::positions(), |f| classify(f.outcome()).and_then(parse_positions).is_ok()),
        s.fetch(&s.alerts, request::alerts(), |f| classify(f.outcome()).and_then(parse_alerts).is_ok()),
    );
    match classify(e.fetched.outcome()).and_then(parse_positions) {
        Ok(p) => {
            // Alerts are optional decoration: a failure there never hides trains.
            let alerts = match classify(a.fetched.outcome()).and_then(parse_alerts) {
                Ok(list) => {
                    s.record(Endpoint::Alerts, Ok(None));
                    Some(list)
                }
                Err(class) => {
                    s.record(Endpoint::Alerts, Err(class));
                    None
                }
            };
            let status = network_status(alerts.as_ref(), &p.timestamp);
            let snap = {
                let mut band = s.pexp.lock().unwrap_or_else(|p| p.into_inner());
                build_snapshot_with(&p, e.elapsed_ms, status, &mut band)
            };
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
    let e = match slot.peek_fresh().await {
        Some(e) => e,
        None if !s.arrivals_budget.try_take() => {
            return api_json(StatusCode::TOO_MANY_REQUESTS, &serde_json::json!({ "error": "busy" }));
        }
        None => s.fetch(&slot, request::arrivals(id), |f| classify(f.outcome()).and_then(parse_arrivals).is_ok()).await,
    };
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
