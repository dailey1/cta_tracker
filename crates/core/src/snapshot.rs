//! View models serialized to the browser. The app adds nothing to these.
use alloc::string::String;
use alloc::vec::Vec;
use serde::Serialize;

use crate::config::{ARRIVALS_SHOWN, STALE_TRAIN_S};
use crate::error::{latency, Latency};
use crate::ids::{LineId, MapId};
use crate::network::station;
use crate::parse::arrivals::Arrivals;
use crate::parse::positions::{Positions, Train};
use crate::placement::{place, TrainPlacement};
use crate::status::{pexp_running, NetworkStatus, PexpBand};
use crate::style::{dot_style, DotStyle};
use crate::time::{CtaTime, Zone};

/// One train, ready to draw.
#[derive(Clone, Debug, PartialEq, Serialize)]
pub struct TrainView {
    pub line: LineId,
    pub run: String,
    pub destination: String,
    pub next_station: String,
    pub delayed: bool,
    pub approaching: bool,
    /// SVG path id stem, e.g. `Red-40900-41190`; the lane path is
    /// `seg-<segment>-<lane>`.
    pub segment: String,
    pub lane: crate::placement::Lane,
    /// Drawing position along the lane path, 0..=1 (0.5 while in transit).
    pub t: f32,
    /// Set when the train is at a station.
    pub at_station: Option<MapId>,
    pub style: DotStyle,
}

#[derive(Clone, Debug, PartialEq, Serialize)]
pub struct Snapshot {
    pub timestamp: CtaTime,
    pub zone: Zone,
    pub latency: Latency,
    pub trains: Vec<TrainView>,
    /// Trains not drawn: unknown station, no position or stale data.
    pub hidden: u16,
    /// Closures, blockages and notices from service alerts.
    pub status: NetworkStatus,
    /// Draw the Purple Express (Howard–Loop) band at full strength? False
    /// fades it: no Purple train south of Howard for `PEXP_HOLD_S`.
    pub pexp_active: bool,
}

/// Is this train's prediction too old to trust (a "ghost")?
pub fn is_stale(t: &Train, now: &CtaTime) -> bool {
    t.predicted_at.seconds_until(now) > STALE_TRAIN_S
}

/// Snapshot with no memory between calls: `pexp_active` reflects this
/// response only. Use [`build_snapshot_with`] to hold the band for
/// `PEXP_HOLD_S` after the last express train.
pub fn build_snapshot(p: &Positions, elapsed_ms: u32, status: NetworkStatus) -> Snapshot {
    build_snapshot_with(p, elapsed_ms, status, &mut PexpBand::default())
}

/// As [`build_snapshot`], updating the caller-kept Purple Express state.
pub fn build_snapshot_with(p: &Positions, elapsed_ms: u32, status: NetworkStatus, pexp: &mut PexpBand) -> Snapshot {
    let mut placements = Vec::with_capacity(p.trains.len());
    let mut hidden = p.skipped;
    let mut trains = Vec::with_capacity(p.trains.len());
    for t in &p.trains {
        let placed = if is_stale(t, &p.timestamp) { None } else { place(t).ok() };
        let Some(pl) = placed else {
            hidden = hidden.saturating_add(1);
            continue;
        };
        if t.line == LineId::P {
            placements.push(pl);
        }
        trains.push(TrainView {
            line: t.line,
            run: t.run.clone(),
            destination: t.destination.clone(),
            next_station: t.next_station_name.clone(),
            delayed: t.delayed,
            approaching: t.approaching,
            segment: alloc::format!("{}", pl.segment()),
            lane: pl.lane(),
            t: pl.path_t(),
            at_station: match pl {
                TrainPlacement::AtStation { station, .. } => Some(station),
                TrainPlacement::InTransit { .. } => None,
            },
            style: dot_style(&pl, t.delayed),
        });
    }
    let pexp_active = pexp.observe(pexp_running(&placements), p.timestamp);
    Snapshot {
        timestamp: p.timestamp,
        zone: p.timestamp.zone(),
        latency: latency(elapsed_ms),
        trains,
        hidden,
        status,
        pexp_active,
    }
}

#[derive(Clone, Debug, PartialEq, Serialize)]
pub struct ArrivalView {
    pub line: LineId,
    pub destination: String,
    /// 12-hour Central time with a/p, e.g. `3:09p` (Q20).
    pub time: String,
    /// Whole minutes from the response timestamp (0 = due).
    pub minutes: i64,
    pub approaching: bool,
    pub delayed: bool,
    pub scheduled: bool,
}

#[derive(Clone, Debug, PartialEq, Serialize)]
pub struct ArrivalsView {
    pub station: MapId,
    pub station_name: String,
    pub timestamp: CtaTime,
    pub zone: Zone,
    /// The next few arrivals (at most `ARRIVALS_SHOWN`), soonest first.
    pub next: Vec<ArrivalView>,
}

pub fn build_arrivals_view(a: &Arrivals, id: MapId) -> ArrivalsView {
    let next = a
        .list
        .iter()
        .filter(|x| x.station == id && x.timestamp_ok(&a.timestamp))
        // CTA flags predictions it can't trust (isFlt); don't show them.
        .filter(|x| !x.fault)
        .take(ARRIVALS_SHOWN)
        .map(|x| ArrivalView {
            line: x.line,
            destination: x.destination.clone(),
            time: x.arrive_at.clock12(),
            minutes: (a.timestamp.seconds_until(&x.arrive_at) / 60).max(0),
            approaching: x.approaching,
            delayed: x.delayed,
            scheduled: x.scheduled,
        })
        .collect();
    ArrivalsView {
        station: id,
        station_name: station(id).map_or_else(String::new, |s| String::from(s.name)),
        timestamp: a.timestamp,
        zone: a.timestamp.zone(),
        next,
    }
}
