//! Train Tracker `ttarrivals` responses (one station).
use alloc::string::String;
use alloc::vec::Vec;
use serde::{Deserialize, Serialize};

use super::{check_err_code, json, Loose, OneOrMany};
use crate::error::ErrorClass;
use crate::ids::{LineId, MapId};
use crate::time::CtaTime;

#[derive(Clone, Debug, PartialEq, Serialize)]
pub struct Arrival {
    pub station: MapId,
    pub station_name: String,
    pub line: LineId,
    pub run: String,
    pub destination: String,
    pub arrive_at: CtaTime,
    pub predicted_at: CtaTime,
    pub approaching: bool,
    /// Schedule-based (no live tracking for this train).
    pub scheduled: bool,
    pub delayed: bool,
    /// Fault: CTA flags the prediction as unreliable.
    pub fault: bool,
}

#[derive(Clone, Debug, PartialEq, Serialize)]
pub struct Arrivals {
    pub timestamp: CtaTime,
    /// Sorted by arrival time.
    pub list: Vec<Arrival>,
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
    eta: OneOrMany<RawEta>,
}

#[derive(Deserialize, Default)]
#[serde(rename_all = "camelCase", default)]
struct RawEta {
    sta_id: Loose,
    sta_nm: Loose,
    rn: Loose,
    rt: Loose,
    dest_nm: Loose,
    prdt: Loose,
    arr_t: Loose,
    is_app: Loose,
    is_sch: Loose,
    is_dly: Loose,
    is_flt: Loose,
}

pub fn parse_arrivals(body: &[u8]) -> Result<Arrivals, ErrorClass> {
    let env: Envelope = json(body)?;
    let c = env.ctatt;
    check_err_code(&c.err_cd)?;
    let timestamp = c.tmst.time().ok_or(ErrorClass::Malformed)?;
    let mut list: Vec<Arrival> = c
        .eta
        .0
        .iter()
        .filter_map(|e| {
            Some(Arrival {
                station: MapId(e.sta_id.u32()?),
                station_name: e.sta_nm.string(),
                line: LineId::from_route(e.rt.str())?,
                run: e.rn.string(),
                destination: e.dest_nm.string(),
                arrive_at: e.arr_t.time()?,
                predicted_at: e.prdt.time()?,
                approaching: e.is_app.flag(),
                scheduled: e.is_sch.flag(),
                delayed: e.is_dly.flag(),
                fault: e.is_flt.flag(),
            })
        })
        .collect();
    list.sort_by_key(|a| a.arrive_at);
    Ok(Arrivals { timestamp, list })
}

impl Arrival {
    /// Drop predictions for trains that have already arrived (more than a
    /// minute in the past relative to the response time).
    pub fn timestamp_ok(&self, now: &CtaTime) -> bool {
        now.seconds_until(&self.arrive_at) >= -60
    }
}
