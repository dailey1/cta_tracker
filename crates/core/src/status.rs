//! Service alerts → what the map shows.
//!
//! Only train-service alerts count:
//!
//! - One station closed briefly     → dashed hollow marker + ✕.
//! - A long-term closure (no end date, or 30+ days; State/Lake) → station faded.
//! - A stretch with delays/reroute  → that stretch drawn dashed.
//! - A stretch with no service      → hatched + a banner ("Red Line: no service A ↔ B").
//! - A train alert naming stations whose impact can't be told → faint amber
//!   ring on those stations, headline in their popup.
//! - Elevator/accessibility and entrance/facility notices → dropped entirely.
//! - Anything that names no stations → a line note in the banner, if significant.
//!
//! Only the structured `ImpactedService` lists are trusted for *where*; the
//! CTA `Impact` category, then (conservatively) the headline, decide *what*.
//!
//! Also here: whether the Purple Express band (Howard–Loop) is in use.
use alloc::format;
use alloc::string::{String, ToString};
use alloc::vec::Vec;
use serde::Serialize;

use crate::ids::{LineId, MapId, SegmentId};
use crate::network::{self, line_segments, serves, station};
use crate::parse::alerts::{Alert, Alerts};
use crate::placement::TrainPlacement;
use crate::time::CtaTime;

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum StationState {
    /// Short closure: dashed hollow marker + ✕.
    Closed,
    /// Long-term closure (no end date, 30+ days, or `LONG_TERM_CLOSED`):
    /// marker and label faded into the background, no ✕.
    LongTerm,
    /// A train-service alert names this station but its impact can't be
    /// classified: faint amber ring, headline in the popup.
    Unclear,
    /// Popup text only (the station lies on a dashed/hatched stretch that
    /// already shows the problem).
    Notice,
}

#[derive(Clone, Debug, PartialEq, Serialize)]
pub struct StationStatus {
    pub station: MapId,
    pub state: StationState,
    pub headline: String,
    /// CTA's short description: what is wrong, shown under the headline in
    /// the station popup (Q48). Empty when CTA gives none.
    pub detail: String,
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

/// A closure lasting at least this long (start → end) is "long-term" (Q35).
pub const LONG_TERM_S: i64 = 30 * 86_400;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Kind {
    /// Elevator, escalator or accessibility notice: ignored.
    Elevator,
    /// Entrance, stairs, fare or other facility notice: ignored.
    Facility,
    NoService,
    Closure,
    Partial,
    Other,
}

impl Kind {
    /// Does this kind of alert affect trains (and so the map)?
    pub fn is_train_service(self) -> bool {
        !matches!(self, Kind::Elevator | Kind::Facility)
    }
}

const ELEVATOR_WORDS: &[&str] = &["elevator", "escalator", "accessib", "ada ", "wheelchair"];
const FACILITY_WORDS: &[&str] = &[
    "entrance", "exit ", "stair", "auxiliary", "farecard", "fare card", "ventra", "turnstile", "parking", "bike",
    "restroom", "washroom", "station hours",
];
/// Words that mean the trains themselves are affected; a facility word next to
/// one of these does not make the alert a facility notice.
const TRAIN_WORDS: &[&str] =
    &["train", "service", "bypass", "suspend", "delay", "reroute", "single track", "station closed", "station closure"];
const NO_SERVICE_WORDS: &[&str] = &["no service", "suspend", "suspension", "not running", "no trains"];
const CLOSURE_WORDS: &[&str] = &["closure", "closed", "bypass"];
const PARTIAL_WORDS: &[&str] = &["delay", "reroute", "single track", "slow zone", "service change", "planned work"];

pub fn classify(a: &Alert) -> Kind {
    let impact = a.impact.to_ascii_lowercase();
    let head = a.headline.to_ascii_lowercase();
    let has = |s: &str, words: &[&str]| words.iter().any(|w| s.contains(w));

    // 1. CTA's structured `Impact` category.
    if has(&impact, ELEVATOR_WORDS) {
        return Kind::Elevator;
    }
    // 2. Conservative headline checks for notices that aren't about trains.
    if has(&head, &["elevator", "escalator"]) && !has(&head, TRAIN_WORDS) {
        return Kind::Elevator;
    }
    if has(&head, FACILITY_WORDS) && !has(&head, TRAIN_WORDS) && !has(&impact, NO_SERVICE_WORDS) {
        return Kind::Facility;
    }
    // 3. Train impact: category first, then headline.
    for s in [&impact, &head] {
        if has(s, NO_SERVICE_WORDS) {
            return Kind::NoService;
        }
        if has(s, CLOSURE_WORDS) {
            return Kind::Closure;
        }
        if has(s, PARTIAL_WORDS) {
            return Kind::Partial;
        }
    }
    Kind::Other
}

/// Long-term (drawn faded) closures, Q35/Q47:
/// - with an end date: lasting `LONG_TERM_S` or more from its start (or from
///   `now` if CTA gives no start), so an end 30+ days out fades at once;
/// - with no end date: only once it has been active `LONG_TERM_S` (CTA posts
///   emergency closures and incidents without an end date; they keep the ✕).
pub fn is_long_term(a: &Alert, now: &CtaTime) -> bool {
    match a.end {
        // An end date we couldn't read is not "no end date": keep the ✕.
        None if a.end_unreadable => false,
        None => a.start.is_some_and(|s| s.seconds_until(now) >= LONG_TERM_S),
        Some(end) => a.start.unwrap_or(*now).seconds_until(&end) >= LONG_TERM_S,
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
    let add_station = |st: &mut NetworkStatus, station: MapId, state: StationState, headline: &str, detail: &str| {
        if let Some(e) = st.stations.iter_mut().find(|e| e.station == station && e.headline == headline) {
            if rank(state) > rank(e.state) {
                e.state = state;
            }
        } else {
            st.stations.push(StationStatus { station, state, headline: headline.to_string(), detail: detail.to_string() });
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
        if !kind.is_train_service() {
            continue;
        }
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

        let closed = if is_long_term(a, now) { StationState::LongTerm } else { StationState::Closed };
        for m in &named {
            let state = match kind {
                Kind::Closure => closed,
                Kind::NoService if !on_stretch.contains(m) => closed,
                _ if on_stretch.contains(m) => StationState::Notice,
                // Not a closure and not drawn as a stretch: the alert says
                // something is wrong here but not what (Q2/Q36). An "Other"
                // alert must name an 'L' route to count as train service.
                Kind::Other if a.lines.is_empty() => continue,
                _ => StationState::Unclear,
            };
            add_station(&mut st, *m, state, &a.headline, &a.short);
        }
    }

    for (m, why) in LONG_TERM_CLOSED {
        if !st.stations.iter().any(|e| e.station == *m && e.state == StationState::LongTerm) {
            add_station(&mut st, *m, StationState::LongTerm, why, "");
        }
    }
    st
}

/// Which state wins when one alert marks a station twice.
fn rank(s: StationState) -> u8 {
    match s {
        StationState::Notice => 0,
        StationState::Unclear => 1,
        StationState::Closed => 2,
        StationState::LongTerm => 3,
    }
}

// ------------------------------------------------------------ Purple Express

/// The band stays drawn this long after the last Purple train leaves the
/// Howard–Loop stretch (Q39).
pub const PEXP_HOLD_S: i64 = 10 * 60;

/// Howard: everything south of it on the Purple Line is the express stretch.
const HOWARD: MapId = MapId(40900);

/// Is this Purple Line segment south of Howard (the express trunk or the Loop)?
pub fn is_pexp_segment(seg: SegmentId) -> bool {
    if seg.line != LineId::P {
        return false;
    }
    let lat = |m: MapId| station(m).map(|s| s.lat_e6);
    match (lat(HOWARD), lat(seg.a), lat(seg.b)) {
        (Some(h), Some(a), Some(b)) => a.max(b) <= h,
        _ => false,
    }
}

/// Is any Purple train placed south of Howard right now? A train standing
/// *at* Howard doesn't count (Q39: "south of Howard"): a local Linden train
/// waiting there may be snapped onto the Howard–Wilson segment.
pub fn pexp_running<'a>(placed: impl IntoIterator<Item = &'a TrainPlacement>) -> bool {
    placed.into_iter().any(|p| {
        !matches!(p, TrainPlacement::AtStation { station, .. } if *station == HOWARD) && is_pexp_segment(p.segment())
    })
}

/// Remembers when a Purple train was last seen south of Howard, so the band
/// fades only `PEXP_HOLD_S` after the last one leaves. Core has no clock:
/// the caller keeps this between snapshots and passes each response's CTA
/// timestamp in.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct PexpBand {
    last_seen: Option<CtaTime>,
}

impl PexpBand {
    /// Record one snapshot; returns whether the band should be drawn.
    pub fn observe(&mut self, running: bool, now: CtaTime) -> bool {
        if running {
            // A late, older response must not shorten the hold.
            self.last_seen = Some(self.last_seen.map_or(now, |t| t.max(now)));
        }
        // `<=` also keeps it on if an older response arrives out of order.
        self.last_seen.is_some_and(|t| t.seconds_until(&now) <= PEXP_HOLD_S)
    }
}
