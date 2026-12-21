//! Identifiers shared across the crate.
use core::fmt;
use serde::Serialize;

/// An 'L' line. Variant names match the ids used in the SVG map
/// (`seg-<line>-...`) and the CTA Arrivals API `rt` values.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash, PartialOrd, Ord, Serialize)]
pub enum LineId {
    Red,
    Blue,
    Brn,
    G,
    Org,
    P,
    Pink,
    Y,
}

impl LineId {
    pub const ALL: [LineId; 8] = [
        LineId::Red,
        LineId::Blue,
        LineId::Brn,
        LineId::G,
        LineId::Org,
        LineId::P,
        LineId::Pink,
        LineId::Y,
    ];

    /// The id as used in the SVG and the Arrivals API (`"Red"`, `"Brn"`, ...).
    pub const fn as_str(self) -> &'static str {
        match self {
            LineId::Red => "Red",
            LineId::Blue => "Blue",
            LineId::Brn => "Brn",
            LineId::G => "G",
            LineId::Org => "Org",
            LineId::P => "P",
            LineId::Pink => "Pink",
            LineId::Y => "Y",
        }
    }

    /// Parse a CTA route code, case-insensitively: Positions `@name` values
    /// (`red`, `brn`, `g`, ...), Arrivals `rt` values (`Red`, `Brn`, ...),
    /// and Alerts `ServiceId` values (`Red`, `Brn`, `Pexp` for Purple Express).
    pub fn from_route(s: &str) -> Option<LineId> {
        let eq = |t: &str| s.eq_ignore_ascii_case(t);
        Some(if eq("red") {
            LineId::Red
        } else if eq("blue") {
            LineId::Blue
        } else if eq("brn") || eq("brown") {
            LineId::Brn
        } else if eq("g") || eq("green") {
            LineId::G
        } else if eq("org") || eq("orange") {
            LineId::Org
        } else if eq("p") || eq("pexp") || eq("purple") {
            LineId::P
        } else if eq("pink") || eq("pnk") {
            LineId::Pink
        } else if eq("y") || eq("yellow") {
            LineId::Y
        } else {
            return None;
        })
    }
}

impl fmt::Display for LineId {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str(self.as_str())
    }
}

/// A CTA parent-station id (`map_id` / `staId`, 4xxxx).
#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash, PartialOrd, Ord, Serialize)]
#[serde(transparent)]
pub struct MapId(pub u32);

impl fmt::Display for MapId {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(f, "{}", self.0)
    }
}

/// A segment of track between two adjacent stations on one line; `a < b`.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash, PartialOrd, Ord, Serialize)]
pub struct SegmentId {
    pub line: LineId,
    pub a: MapId,
    pub b: MapId,
}

impl SegmentId {
    /// Build with the endpoints in canonical order.
    pub fn new(line: LineId, x: MapId, y: MapId) -> Self {
        if x <= y {
            SegmentId { line, a: x, b: y }
        } else {
            SegmentId { line, a: y, b: x }
        }
    }

    /// The other end of the segment, if `s` is one end.
    pub fn other(&self, s: MapId) -> Option<MapId> {
        if s == self.a {
            Some(self.b)
        } else if s == self.b {
            Some(self.a)
        } else {
            None
        }
    }
}

impl fmt::Display for SegmentId {
    /// Matches the SVG path id stem: `Red-40900-41190`.
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(f, "{}-{}-{}", self.line, self.a, self.b)
    }
}
