//! Train Tracker `ttpositions` responses.
use alloc::string::String;
use alloc::vec::Vec;
use serde::{Deserialize, Serialize};

use super::{check_err_code, json, Loose, OneOrMany};
use crate::error::ErrorClass;
use crate::geo::LatLon;
use crate::ids::{LineId, MapId};
use crate::time::CtaTime;

/// One live train.
#[derive(Clone, Debug, PartialEq, Serialize)]
pub struct Train {
    pub line: LineId,
    /// Run number (unique per line while in service).
    pub run: String,
    pub destination: String,
    /// CTA `trDr` direction code (meaning varies by line; informational).
    pub dir: u8,
    pub next_station: MapId,
    pub next_station_name: String,
    /// When this prediction was generated.
    pub predicted_at: CtaTime,
    /// Predicted arrival at `next_station`.
    pub arrive_at: Option<CtaTime>,
    pub approaching: bool,
    pub delayed: bool,
    pub pos: Option<LatLon>,
    /// Compass heading, degrees (0 = north).
    pub heading: Option<u16>,
}

/// All live trains.
#[derive(Clone, Debug, PartialEq, Serialize)]
pub struct Positions {
    /// Response timestamp: the "now" for staleness checks.
    pub timestamp: CtaTime,
    pub trains: Vec<Train>,
    /// Entries dropped because a required field was missing or unknown.
    pub skipped: u16,
}

#[derive(Deserialize)]
struct Envelope {
    ctatt: Ctatt,
}

#[derive(Deserialize)]
#[serde(rename_all = "camelCase")]
struct Ctatt {
    #[serde(default)]
    tmst: Loose,
    #[serde(default)]
    err_cd: Loose,
    #[serde(default)]
    route: OneOrMany<RawRoute>,
}

#[derive(Deserialize)]
struct RawRoute {
    #[serde(rename = "@name", default)]
    name: Loose,
    #[serde(default)]
    train: OneOrMany<RawTrain>,
}

#[derive(Deserialize, Default)]
#[serde(rename_all = "camelCase", default)]
struct RawTrain {
    rn: Loose,
    dest_nm: Loose,
    tr_dr: Loose,
    next_sta_id: Loose,
    next_sta_nm: Loose,
    prdt: Loose,
    arr_t: Loose,
    is_app: Loose,
    is_dly: Loose,
    lat: Loose,
    lon: Loose,
    heading: Loose,
}

/// Parse a positions response body (HTTP 200).
pub fn parse_positions(body: &[u8]) -> Result<Positions, ErrorClass> {
    let env: Envelope = json(body)?;
    let c = env.ctatt;
    check_err_code(&c.err_cd)?;
    let timestamp = c.tmst.time().ok_or(ErrorClass::Malformed)?;
    let mut trains = Vec::new();
    let mut skipped: u16 = 0;
    for route in c.route.0 {
        let Some(line) = LineId::from_route(route.name.str()) else {
            skipped = skipped.saturating_add(u16::try_from(route.train.0.len()).unwrap_or(u16::MAX));
            continue;
        };
        for t in route.train.0 {
            match convert(line, &t) {
                Some(train) => trains.push(train),
                None => skipped = skipped.saturating_add(1),
            }
        }
    }
    Ok(Positions { timestamp, trains, skipped })
}

fn convert(line: LineId, t: &RawTrain) -> Option<Train> {
    let run = t.rn.string();
    if run.is_empty() {
        return None;
    }
    let pos = match (t.lat.f32(), t.lon.f32()) {
        (Some(lat), Some(lon)) => Some(LatLon { lat, lon }).filter(|p| p.is_plausible()),
        _ => None,
    };
    Some(Train {
        line,
        run,
        destination: t.dest_nm.string(),
        dir: t.tr_dr.u32().and_then(|d| u8::try_from(d).ok()).unwrap_or(0),
        next_station: MapId(t.next_sta_id.u32()?),
        next_station_name: t.next_sta_nm.string(),
        predicted_at: t.prdt.time()?,
        arrive_at: t.arr_t.time(),
        approaching: t.is_app.flag(),
        delayed: t.is_dly.flag(),
        pos,
        heading: t.heading.u32().and_then(|h| u16::try_from(h % 360).ok()),
    })
}
