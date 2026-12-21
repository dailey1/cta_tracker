//! The static 'L' network: lines, stations and the segments between them.
//! Data lives in the generated `network_gen` module.
use crate::geo::LatLon;
use crate::ids::{LineId, MapId, SegmentId};
use crate::network_gen::{LINES, SEGMENTS, STATIONS};

#[derive(Debug)]
pub struct LineInfo {
    pub id: LineId,
    pub name: &'static str,
    /// Official colour, 0xRRGGBB.
    pub color: u32,
    /// CTA route code for the Positions API (`rt=`).
    pub route: &'static str,
}

#[derive(Debug)]
pub struct StationInfo {
    pub id: MapId,
    pub name: &'static str,
    /// Latitude in microdegrees (exact, no float rounding in the table).
    pub lat_e6: i32,
    /// Longitude in microdegrees.
    pub lon_e6: i32,
    pub lines: &'static [LineId],
}

impl StationInfo {
    pub fn pos(&self) -> LatLon {
        LatLon { lat: self.lat_e6 as f32 / 1e6, lon: self.lon_e6 as f32 / 1e6 }
    }
}

#[derive(Debug)]
pub struct SegmentInfo {
    pub line: LineId,
    pub a: MapId,
    pub b: MapId,
}

impl SegmentInfo {
    pub fn id(&self) -> SegmentId {
        SegmentId { line: self.line, a: self.a, b: self.b }
    }
}

pub fn lines() -> &'static [LineInfo] {
    &LINES
}

pub fn line(id: LineId) -> &'static LineInfo {
    // LINES is generated in LineId::ALL order.
    &LINES[id as usize]
}

pub fn stations() -> &'static [StationInfo] {
    &STATIONS
}

pub fn station(id: MapId) -> Option<&'static StationInfo> {
    STATIONS.binary_search_by_key(&id, |s| s.id).ok().map(|i| &STATIONS[i])
}

pub fn segments() -> &'static [SegmentInfo] {
    &SEGMENTS
}

/// All segments of one line.
pub fn line_segments(line: LineId) -> impl Iterator<Item = &'static SegmentInfo> {
    SEGMENTS.iter().filter(move |s| s.line == line)
}

/// Segments of `line` that end at station `id`.
pub fn segments_at(line: LineId, id: MapId) -> impl Iterator<Item = &'static SegmentInfo> {
    line_segments(line).filter(move |s| s.a == id || s.b == id)
}

pub fn segment(id: SegmentId) -> Option<&'static SegmentInfo> {
    line_segments(id.line).find(|s| s.a == id.a && s.b == id.b)
}

/// Does `line` stop at station `id`?
pub fn serves(line: LineId, id: MapId) -> bool {
    station(id).is_some_and(|s| s.lines.contains(&line))
}
