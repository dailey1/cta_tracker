//! Tunable thresholds (SPEC.md; see housekeeping/questions.md Q3).

/// A train within this distance of a station is drawn *at* the station.
pub const AT_STATION_M: f32 = 150.0;
/// The at-station radius never exceeds this share of the segment length.
pub const AT_STATION_MAX_SHARE: f32 = 0.33;
/// A successful CTA response slower than this shows "CTA responding slowly".
pub const SLOW_MS: u32 = 5_000;
/// Total CTA request timeout (enforced by the transport).
pub const TIMEOUT_MS: u32 = 10_000;
/// Pulse period of a train stopped at a station (slow, calm: ~0.33 Hz).
pub const FLASH_AT_STATION_MS: u16 = 3_000;
/// Pulse period of a train between stations (quicker: 1 Hz).
pub const FLASH_MOVING_MS: u16 = 1_000;
/// Where an in-transit train is drawn along its lane path (0..=1): halfway
/// between its two stations, whatever its estimated `fraction`.
pub const IN_TRANSIT_DRAW_T: f32 = 0.5;
/// Trains whose prediction is older than this are hidden (ghost trains).
pub const STALE_TRAIN_S: i64 = 300;
/// Server cache lifetimes.
pub const POSITIONS_TTL_S: u32 = 15;
pub const ARRIVALS_TTL_S: u32 = 30;
pub const ALERTS_TTL_S: u32 = 300;
/// How long a failed CTA call is remembered (so waiting requests share it).
pub const FAIL_TTL_S: u32 = 10;
pub const ALERTS_FAIL_TTL_S: u32 = 60;
/// Global cap on arrivals calls (station popups), however many are hovered.
pub const ARRIVALS_PER_MINUTE: u32 = 45; // Q50: ~71k/day worst case
pub const ARRIVALS_BURST: u32 = 12;
/// Browser poll interval while visible.
pub const POLL_S: u32 = 15;
/// Arrivals shown in a station popup.
pub const ARRIVALS_SHOWN: usize = 3;
