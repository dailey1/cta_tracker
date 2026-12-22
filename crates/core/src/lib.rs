//! CTA 'L' tracker core.
//!
//! Everything reusable by the web app *and* future microcontroller firmware:
//! the static network model, request building (never the key), response
//! parsing, train placement, alert mapping and staleness rules. No networking,
//! files, clock or std: callers pass bytes and the current time in.
#![no_std]
extern crate alloc;

pub mod config;
pub mod error;
pub mod geo;
pub mod ids;
pub mod network;
mod network_gen;
pub mod parse;
pub mod placement;
pub mod request;
pub mod snapshot;
pub mod status;
pub mod style;
pub mod time;
