//! Service alerts → what the map shows.
//!
//! - One station closed           → ring + ✕ on the station.
//! - A stretch with delays/reroute → that stretch drawn dashed.
//! - A stretch with no service     → hatched + a banner ("Red Line: no service A ↔ B").
//! - Elevator outages              → station popup only (no map mark).
//! - Anything that names no stations → a line note in the banner, if significant.
//!
//! Only the structured `ImpactedService` lists are trusted; free text is used
//! only to classify the kind of alert.
use alloc::format;
use alloc::string::{String, ToString};
use alloc::vec::Vec;
use serde::Serialize;

use crate::ids::{LineId, MapId, SegmentId};
use crate::network::{self, line_segments, serves, station};
use crate::parse::alerts::{Alert, Alerts};
use crate::time::CtaTime;

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum StationState {
    /// Drawn with a ring + ✕.
    Closed,
    /// Shown in the station popup only.
    Notice,
}

#[derive(Clone, Debug, PartialEq, Serialize)]
pub struct StationStatus {
    pub station: MapId,
    pub state: StationState,
    pub headline: String,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum SegmentState {
    /// Dashed: running, but delayed / single-tracking / rerouted.
    Partial,
    /// Hatched: no trains.
    NoService,
}

#[derive(Clone, Debug, PartialEq, Serialize)]
pub struct SegmentStatus {
    /// SVG id stem, e.g. `Red-40900-41190`.
    pub segment: String,
    #[serde(skip)]
    pub id: SegmentId,
    pub state: SegmentState,
}

#[derive(Clone, Debug, PartialEq, Serialize)]
pub struct Banner {
    pub line: LineId,
    pub text: String,
}

#[derive(Clone, Debug, Default, PartialEq, Serialize)]
pub struct NetworkStatus {
    pub stations: Vec<StationStatus>,
    pub segments: Vec<SegmentStatus>,
    pub banners: Vec<Banner>,
}

/// Unmappable alerts reach the banner only at or above this severity (or if
/// CTA marks them major), so routine notices don't clutter the map.
pub const BANNER_MIN_SEVERITY: u8 = 40;

/// Stations known to be closed long-term even if no alert is active.
/// State/Lake: closed for reconstruction until 2029 (per the CTA system map).
pub const LONG_TERM_CLOSED: &[(MapId, &str)] = &[(MapId(40260), "Closed for reconstruction")];

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Kind {
    Elevator,
    NoService,
    Closure,
    Partial,
    Other,
}

pub fn classify(a: &Alert) -> Kind {
    let impact = a.impact.to_ascii_lowercase();
    let head = a.headline.to_ascii_lowercase();
    let any = |words: &[&str]| words.iter().any(|w| impact.contains(w) || head.contains(w));
    if any(&["elevator", "escalator"]) {
        Kind::Elevator
    } else if any(&["no service", "suspend", "suspension", "not running", "no trains"]) {
        Kind::NoService
    } else if any(&["closure", "closed", "bypass"]) {
        Kind::Closure
    } else if any(&["delay", "reroute", "single track", "slow zone", "service change", "planned work"]) {
        Kind::Partial
    } else {
        Kind::Other
    }
}

fn is_active(a: &Alert, now: &CtaTime) -> bool {
    a.start.is_none_or(|s| s <= *now) && a.end.is_none_or(|e| e >= *now)
}

/// Lines the alert applies to: those named, else every line serving a named station.
fn alert_lines(a: &Alert) -> Vec<LineId> {
    if !a.lines.is_empty() {
        return a.lines.clone();
    }
    let mut out = Vec::new();
    for s in &a.stations {
        if let Some(info) = station(*s) {
            for l in info.lines {
                if !out.contains(l) {
                    out.push(*l);
                }
            }
        }
    }
    out
}

/// Segments of `line` with both ends among `stations`.
fn stretch(line: LineId, stations: &[MapId]) -> Vec<SegmentId> {
    line_segments(line)
        .filter(|s| stations.contains(&s.a) && stations.contains(&s.b))
        .map(|s| s.id())
        .collect()
}

/// The two ends of a stretch: named stations touched by exactly one of its
/// segments (falls back to first/last named).
fn ends(segs: &[SegmentId], named: &[MapId]) -> (MapId, MapId) {
    let degree = |m: MapId| segs.iter().filter(|s| s.a == m || s.b == m).count();
    let mut e = named.iter().copied().filter(|m| degree(*m) == 1);
    match (e.next(), e.next()) {
        (Some(x), Some(y)) => (x, y),
        _ => (named[0], named[named.len() - 1]),
    }
}

fn name(m: MapId) -> &'static str {
    station(m).map_or("?", |s| s.name)
}

pub fn network_status(alerts: Option<&Alerts>, now: &CtaTime) -> NetworkStatus {
    let mut st = NetworkStatus::default();
    let add_station = |st: &mut NetworkStatus, station: MapId, state: StationState, headline: &str| {
        if let Some(e) = st.stations.iter_mut().find(|e| e.station == station && e.headline == headline) {
            if state == StationState::Closed {
                e.state = StationState::Closed;
            }
        } else {
            st.stations.push(StationStatus { station, state, headline: headline.to_string() });
        }
    };
    let add_segment = |st: &mut NetworkStatus, id: SegmentId, state: SegmentState| {
        match st.segments.iter_mut().find(|e| e.id == id) {
            Some(e) => {
                if state == SegmentState::NoService {
                    e.state = SegmentState::NoService;
                }
            }
            None => st.segments.push(SegmentStatus { segment: format!("{id}"), id, state }),
        }
    };

    for a in alerts.map(|x| x.list.as_slice()).unwrap_or_default() {
        if !is_active(a, now) {
            continue;
        }
        let kind = classify(a);
        let named: Vec<MapId> = a.stations.iter().copied().filter(|m| station(*m).is_some()).collect();
        let lines = alert_lines(a);

        if named.is_empty() {
            if a.major || a.severity >= BANNER_MIN_SEVERITY || kind == Kind::NoService {
                for l in &lines {
                    st.banners.push(Banner { line: *l, text: format!("{} Line: {}", network::line(*l).name, a.headline) });
                }
            }
            continue;
        }

        let mut on_stretch: Vec<MapId> = Vec::new();
        if matches!(kind, Kind::NoService | Kind::Partial) {
            for l in &lines {
                let on_line: Vec<MapId> = named.iter().copied().filter(|m| serves(*l, *m)).collect();
                let segs = stretch(*l, &on_line);
                if segs.is_empty() {
                    continue;
                }
                let state = if kind == Kind::NoService { SegmentState::NoService } else { SegmentState::Partial };
                for s in &segs {
                    add_segment(&mut st, *s, state);
                    for m in [s.a, s.b] {
                        if !on_stretch.contains(&m) {
                            on_stretch.push(m);
                        }
                    }
                }
                if kind == Kind::NoService {
                    let (x, y) = ends(&segs, &on_line);
                    st.banners.push(Banner {
                        line: *l,
                        text: format!("{} Line: no service {} \u{2194} {}", network::line(*l).name, name(x), name(y)),
                    });
                }
            }
        }

        for m in &named {
            let state = match kind {
                Kind::Closure => StationState::Closed,
                Kind::NoService if !on_stretch.contains(m) => StationState::Closed,
                _ => StationState::Notice,
            };
            add_station(&mut st, *m, state, &a.headline);
        }
    }

    for (m, why) in LONG_TERM_CLOSED {
        if !st.stations.iter().any(|e| e.station == *m && e.state == StationState::Closed) {
            add_station(&mut st, *m, StationState::Closed, why);
        }
    }
    st
}
