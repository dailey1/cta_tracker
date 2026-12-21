//! How a train dot looks. Kept in core so firmware (LEDs) and the web page
//! animate identically.
use serde::Serialize;

use crate::config::{FLASH_FAST_MS, FLASH_SLOW_MS};
use crate::placement::TrainPlacement;

/// Flash period for an in-transit dot: slow just after leaving a station,
/// speeding up steadily as it nears the next one.
pub fn flash_period_ms(fraction: f32) -> u16 {
    let f = if fraction.is_nan() { 0.0 } else { fraction.clamp(0.0, 1.0) };
    let span = f32::from(FLASH_SLOW_MS - FLASH_FAST_MS);
    (f32::from(FLASH_SLOW_MS) - span * f + 0.5) as u16
}

#[derive(Clone, Copy, Debug, PartialEq, Serialize)]
pub struct DotStyle {
    /// Radius relative to a full station dot.
    pub scale: f32,
    pub opacity: f32,
    /// `None` = solid (at a station).
    pub flash_ms: Option<u16>,
    /// Draw a ring (train reported delayed).
    pub ring: bool,
}

pub fn dot_style(p: &TrainPlacement, delayed: bool) -> DotStyle {
    match *p {
        TrainPlacement::AtStation { .. } => DotStyle { scale: 1.0, opacity: 1.0, flash_ms: None, ring: delayed },
        TrainPlacement::InTransit { fraction, .. } => DotStyle {
            scale: 0.7,
            opacity: 0.7,
            flash_ms: Some(flash_period_ms(fraction)),
            ring: delayed,
        },
    }
}
