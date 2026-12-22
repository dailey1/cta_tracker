//! Where to draw a train on the schematic.
//!
//! The map isn't to scale, so a train's *geographic* progress between two
//! stations is measured in metres and then applied as a fraction along the
//! drawn segment. Direction comes from geometry (which segment the train is
//! on) and, near a station where that is ambiguous, from the train's heading.
//! The CTA `trDr` code is not needed, which keeps this working on every line,
//! the Loop included.
use serde::Serialize;

use crate::config::{AT_STATION_M, AT_STATION_MAX_SHARE, IN_TRANSIT_DRAW_T};
use crate::geo::{bearing_deg, bearing_diff, dist_m, point_segment, LatLon};
use crate::ids::{MapId, SegmentId};
use crate::network::{segments_at, serves, station, SegmentInfo};
use crate::parse::positions::Train;

/// Which lane of a segment: `Forward` = travelling from `a` to `b`.
/// Each lane is drawn to the right of its direction of travel.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize)]
pub enum Lane {
    #[serde(rename = "f")]
    Forward,
    #[serde(rename = "r")]
    Reverse,
}

impl Lane {
    fn travelling(seg: SegmentId, from: MapId) -> Lane {
        if from == seg.a { Lane::Forward } else { Lane::Reverse }
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Serialize)]
#[serde(tag = "kind", rename_all = "snake_case")]
pub enum TrainPlacement {
    /// Stopped at (or within `AT_STATION_M` of) `station`. `segment`/`lane`
    /// say which lane end the dot sits on.
    AtStation { station: MapId, segment: SegmentId, lane: Lane },
    /// Between stations. `fraction` runs 0 (just left) → 1 (arriving).
    InTransit { segment: SegmentId, fraction: f32, lane: Lane },
}

impl TrainPlacement {
    pub fn segment(&self) -> SegmentId {
        match *self {
            TrainPlacement::AtStation { segment, .. } | TrainPlacement::InTransit { segment, .. } => segment,
        }
    }

    pub fn lane(&self) -> Lane {
        match *self {
            TrainPlacement::AtStation { lane, .. } | TrainPlacement::InTransit { lane, .. } => lane,
        }
    }

    /// Where to draw the dot along the lane path in its drawing direction,
    /// 0..=1 (the lane path is drawn in the direction of travel). A moving
    /// train is drawn at the midpoint (`IN_TRANSIT_DRAW_T`), not at its
    /// estimated `fraction`, which stays available as data.
    pub fn path_t(&self) -> f32 {
        match *self {
            TrainPlacement::InTransit { .. } => IN_TRANSIT_DRAW_T,
            TrainPlacement::AtStation { station, segment, lane } => {
                let arriving_end = match lane {
                    Lane::Forward => segment.b,
                    Lane::Reverse => segment.a,
                };
                if station == arriving_end { 1.0 } else { 0.0 }
            }
        }
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum PlaceError {
    /// `nextStaId` isn't a station this line serves.
    UnknownStation,
    /// No usable latitude/longitude.
    NoPosition,
}

struct Candidate {
    seg: SegmentId,
    prev: MapId,
    prev_pos: LatLon,
    /// Distance from the train to the segment (straight line), metres.
    off_track: f32,
}

pub fn place(t: &Train) -> Result<TrainPlacement, PlaceError> {
    let next = t.next_station;
    if !serves(t.line, next) {
        return Err(PlaceError::UnknownStation);
    }
    let next_pos = station(next).ok_or(PlaceError::UnknownStation)?.pos();
    let p = t.pos.ok_or(PlaceError::NoPosition)?;

    let candidate = |s: &SegmentInfo| -> Option<Candidate> {
        let seg = s.id();
        let prev = seg.other(next)?;
        let prev_pos = station(prev)?.pos();
        let (off_track, _) = point_segment(p, prev_pos, next_pos);
        Some(Candidate { seg, prev, prev_pos, off_track })
    };

    let d_next = dist_m(p, next_pos);
    // Generous first check (any adjoining segment); refined per segment below.
    let near_next = d_next <= AT_STATION_M && !is_bypassed(next);
    // Near the station every adjoining segment is "close", so let the heading
    // decide which way the train is arriving from; otherwise use geometry.
    let best = segments_at(t.line, next).filter_map(candidate).min_by(|x, y| {
        let score = |c: &Candidate| match (near_next, t.heading) {
            (true, Some(h)) => bearing_diff(f32::from(h), bearing_deg(c.prev_pos, next_pos)),
            _ => c.off_track,
        };
        score(x).total_cmp(&score(y))
    });
    let Some(c) = best else {
        return Err(PlaceError::UnknownStation);
    };
    let lane = Lane::travelling(c.seg, c.prev);

    let len = dist_m(c.prev_pos, next_pos).max(1.0);
    // On short segments (the Loop is ~250-400 m) a fixed radius would leave
    // no in-transit stretch at all: cap it at a third of the segment.
    let radius = AT_STATION_M.min(len * AT_STATION_MAX_SHARE);
    if d_next <= radius && !is_bypassed(next) {
        return Ok(TrainPlacement::AtStation { station: next, segment: c.seg, lane });
    }
    if dist_m(p, c.prev_pos) <= radius && !is_bypassed(c.prev) {
        // CTA switches nextSta as a train departs, so it's still at `prev`.
        return Ok(TrainPlacement::AtStation { station: c.prev, segment: c.seg, lane });
    }
    // Progress along the segment: projection onto prev→next (robust to
    // off-track GPS near either end), falling back to straight-line distance.
    let (_, t_proj) = point_segment(p, c.prev_pos, next_pos);
    let fraction = if t_proj.is_finite() { t_proj } else { 1.0 - d_next / len }.clamp(0.0, 1.0);
    Ok(TrainPlacement::InTransit { segment: c.seg, fraction, lane })
}

/// Stations trains pass without stopping (long-term closures): a train is
/// never drawn as stopped there.
fn is_bypassed(m: MapId) -> bool {
    crate::status::LONG_TERM_CLOSED.iter().any(|(c, _)| *c == m)
}
