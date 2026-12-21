//! Turning transport results into a small, loggable error vocabulary.
use serde::Serialize;

use crate::config::SLOW_MS;

/// What the transport saw. The transport converts its own errors into this
/// *immediately* and never formats them (HTTP client errors embed the URL,
/// which contains the key).
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum TransportOutcome<'a> {
    Response { status: u16, body: &'a [u8] },
    TimedOut,
    ConnectFailed,
}

/// Why data couldn't be used. Safe to log and to send to the browser.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize)]
#[serde(tag = "kind", content = "code", rename_all = "snake_case")]
pub enum ErrorClass {
    /// No response within the timeout.
    Timeout,
    /// Could not connect (DNS, TLS, refused, offline).
    Network,
    /// Non-200 HTTP status.
    Http(u16),
    /// CTA answered with a non-zero `errCd` / `ErrorCode`.
    Cta(u16),
    /// Body was not the JSON we expect.
    Malformed,
}

impl ErrorClass {
    /// Short stable name for logs and `/health`.
    pub const fn as_str(self) -> &'static str {
        match self {
            ErrorClass::Timeout => "timeout",
            ErrorClass::Network => "network",
            ErrorClass::Http(_) => "http",
            ErrorClass::Cta(_) => "cta",
            ErrorClass::Malformed => "malformed",
        }
    }
}

/// Body of a successful (HTTP 200) response, or the error class.
pub fn classify(outcome: TransportOutcome<'_>) -> Result<&[u8], ErrorClass> {
    match outcome {
        TransportOutcome::Response { status: 200, body } => Ok(body),
        TransportOutcome::Response { status, .. } => Err(ErrorClass::Http(status)),
        TransportOutcome::TimedOut => Err(ErrorClass::Timeout),
        TransportOutcome::ConnectFailed => Err(ErrorClass::Network),
    }
}

/// Was a successful response slow enough to mention?
#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum Latency {
    Ok,
    Slow,
}

pub fn latency(elapsed_ms: u32) -> Latency {
    if elapsed_ms > SLOW_MS { Latency::Slow } else { Latency::Ok }
}
