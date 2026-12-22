//! How a train dot looks. Kept in core so firmware (LEDs) and the web page
//! animate identically.
use serde::Serialize;

use crate::config::{FLASH_AT_STATION_MS, FLASH_MOVING_MS};
use crate::placement::TrainPlacement;

/// Pulse period: a slow pulse while stopped at a station, a quicker one
/// while moving. Fixed rates, so a glance tells stopped from moving and the
/// open page always looks live.
pub fn flash_period_ms(moving: bool) -> u16 {
    if moving { FLASH_MOVING_MS } else { FLASH_AT_STATION_MS }
}

#[derive(Clone, Copy, Debug, PartialEq, Serialize)]
pub struct DotStyle {
    /// Radius relative to a full station dot.
    pub scale: f32,
    pub opacity: f32,
    /// Pulse period in milliseconds (every train pulses).
    pub flash_ms: u16,
    /// Draw a ring (train reported delayed).
    pub ring: bool,
}

pub fn dot_style(p: &TrainPlacement, delayed: bool) -> DotStyle {
    match *p {
        TrainPlacement::AtStation { .. } => {
            DotStyle { scale: 1.0, opacity: 1.0, flash_ms: flash_period_ms(false), ring: delayed }
        }
        TrainPlacement::InTransit { .. } => {
            DotStyle { scale: 0.7, opacity: 0.7, flash_ms: flash_period_ms(true), ring: delayed }
        }
    }
}
