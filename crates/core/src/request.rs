//! What to ask the CTA for. A `RequestSpec` deliberately has **no key**: the
//! transport (app or firmware) adds it at the last moment and must never
//! log the resulting URL.
use alloc::string::{String, ToString};
use alloc::vec;
use alloc::vec::Vec;

use crate::ids::{LineId, MapId};

/// Which CTA service a request goes to.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Host {
    /// Train Tracker API (needs the key).
    TrainTracker,
    /// Customer Alerts API (no key).
    Alerts,
}

impl Host {
    pub const fn base_url(self) -> &'static str {
        match self {
            Host::TrainTracker => "https://lapi.transitchicago.com",
            Host::Alerts => "https://www.transitchicago.com",
        }
    }

    /// Does the transport have to add the API key?
    pub const fn needs_key(self) -> bool {
        matches!(self, Host::TrainTracker)
    }
}

/// Endpoint name, safe to log.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Endpoint {
    Positions,
    Arrivals,
    Alerts,
}

impl Endpoint {
    pub const fn as_str(self) -> &'static str {
        match self {
            Endpoint::Positions => "positions",
            Endpoint::Arrivals => "arrivals",
            Endpoint::Alerts => "alerts",
        }
    }
}

/// A CTA request without credentials.
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct RequestSpec {
    pub endpoint: Endpoint,
    pub host: Host,
    pub path: &'static str,
    pub params: Vec<(&'static str, String)>,
}

/// Comma-separated route codes for all eight lines (`Red,Blue,Brn,...`).
fn all_routes() -> String {
    let mut s = String::new();
    for (i, l) in LineId::ALL.iter().enumerate() {
        if i > 0 {
            s.push(',');
        }
        s.push_str(l.as_str());
    }
    s
}

/// Live positions of every train on every line (one call).
pub fn positions() -> RequestSpec {
    RequestSpec {
        endpoint: Endpoint::Positions,
        host: Host::TrainTracker,
        path: "/api/1.0/ttpositions.aspx",
        params: vec![("rt", all_routes()), ("outputType", "JSON".to_string())],
    }
}

/// Predicted arrivals at one station (all lines and directions).
pub fn arrivals(station: MapId) -> RequestSpec {
    RequestSpec {
        endpoint: Endpoint::Arrivals,
        host: Host::TrainTracker,
        path: "/api/1.0/ttarrivals.aspx",
        params: vec![
            ("mapid", station.0.to_string()),
            ("max", "12".to_string()),
            ("outputType", "JSON".to_string()),
        ],
    }
}

/// Active alerts for the 'L' lines.
pub fn alerts() -> RequestSpec {
    RequestSpec {
        endpoint: Endpoint::Alerts,
        host: Host::Alerts,
        path: "/api/1.0/alerts.aspx",
        params: vec![
            // Purple Line Express alerts use their own route id.
            ("routeid", all_routes() + ",Pexp"),
            ("activeonly", "true".to_string()),
            ("outputType", "JSON".to_string()),
        ],
    }
}
