//! CTA 'L' tracker web app: loads the key, talks to the CTA, serves the page.
//! All parsing and placement logic lives in `cta-core`; this crate only moves
//! bytes and serializes core's view models.
pub mod cache;
pub mod config;
pub mod key;
pub mod logging;
pub mod routes;
pub mod transport;
