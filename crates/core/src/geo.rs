//! Small-area geometry. Chicago fits in a few dozen km, so an equirectangular
//! projection around downtown is accurate to well under a metre for our use.
use serde::Serialize;

/// Latitude/longitude in degrees.
#[derive(Clone, Copy, Debug, PartialEq, Serialize)]
pub struct LatLon {
    pub lat: f32,
    pub lon: f32,
}

const LAT0: f32 = 41.88;
const LON0: f32 = -87.63;
const M_PER_DEG_LAT: f32 = 111_045.0;
/// cos(41.88°) × metres per degree of longitude at the equator.
const M_PER_DEG_LON: f32 = 82_857.0;

/// Local planar coordinates in metres: x east, y north.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Xy {
    pub x: f32,
    pub y: f32,
}

impl LatLon {
    pub fn to_xy(self) -> Xy {
        Xy { x: (self.lon - LON0) * M_PER_DEG_LON, y: (self.lat - LAT0) * M_PER_DEG_LAT }
    }

    /// Plausible Chicago-area coordinates (rejects 0,0 and garbage).
    pub fn is_plausible(self) -> bool {
        (41.5..=42.3).contains(&self.lat) && (-88.2..=-87.4).contains(&self.lon)
    }
}

pub fn dist_m(a: LatLon, b: LatLon) -> f32 {
    let (a, b) = (a.to_xy(), b.to_xy());
    libm::hypotf(a.x - b.x, a.y - b.y)
}

/// Distance from `p` to segment `a`–`b`, and the projection parameter
/// `t` ∈ [0, 1] (0 at `a`, 1 at `b`).
pub fn point_segment(p: LatLon, a: LatLon, b: LatLon) -> (f32, f32) {
    let (p, a, b) = (p.to_xy(), a.to_xy(), b.to_xy());
    let (dx, dy) = (b.x - a.x, b.y - a.y);
    let len2 = dx * dx + dy * dy;
    let t = if len2 <= f32::EPSILON {
        0.0
    } else {
        (((p.x - a.x) * dx + (p.y - a.y) * dy) / len2).clamp(0.0, 1.0)
    };
    let (cx, cy) = (a.x + t * dx, a.y + t * dy);
    (libm::hypotf(p.x - cx, p.y - cy), t)
}

/// Compass bearing from `a` to `b` in degrees: 0 = north, 90 = east.
pub fn bearing_deg(a: LatLon, b: LatLon) -> f32 {
    let (a, b) = (a.to_xy(), b.to_xy());
    let deg = libm::atan2f(b.x - a.x, b.y - a.y).to_degrees();
    if deg < 0.0 { deg + 360.0 } else { deg }
}

/// Smallest absolute difference between two bearings, 0..=180.
pub fn bearing_diff(a: f32, b: f32) -> f32 {
    let d = libm::fabsf(a - b) % 360.0;
    if d > 180.0 { 360.0 - d } else { d }
}
