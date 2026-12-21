//! Customer Alerts API (`alerts.aspx`) responses.
use alloc::string::String;
use alloc::vec::Vec;
use serde::{Deserialize, Serialize};

use super::{check_err_code, json, Loose, OneOrMany};
use crate::error::ErrorClass;
use crate::ids::{LineId, MapId};
use crate::time::CtaTime;

#[derive(Clone, Debug, PartialEq, Serialize)]
pub struct Alert {
    pub id: String,
    pub headline: String,
    pub short: String,
    /// CTA's impact category, e.g. "Station Closure", "Significant Delays".
    pub impact: String,
    /// 0–99, higher is more severe.
    pub severity: u8,
    pub major: bool,
    pub start: Option<CtaTime>,
    pub end: Option<CtaTime>,
    /// 'L' lines named in the alert.
    pub lines: Vec<LineId>,
    /// 'L' stations named in the alert, in the order given.
    pub stations: Vec<MapId>,
}

#[derive(Clone, Debug, PartialEq, Serialize)]
pub struct Alerts {
    pub timestamp: Option<CtaTime>,
    pub list: Vec<Alert>,
}

#[derive(Deserialize)]
struct Envelope {
    #[serde(rename = "CTAAlerts")]
    cta: Root,
}

#[derive(Deserialize)]
#[serde(rename_all = "PascalCase")]
struct Root {
    #[serde(default)]
    time_stamp: Loose,
    #[serde(default)]
    error_code: Loose,
    #[serde(default)]
    alert: OneOrMany<RawAlert>,
}

#[derive(Deserialize, Default)]
#[serde(rename_all = "PascalCase", default)]
struct RawAlert {
    alert_id: Loose,
    headline: Loose,
    short_description: Loose,
    impact: Loose,
    severity_score: Loose,
    major_alert: Loose,
    event_start: Loose,
    event_end: Loose,
    impacted_service: Impacted,
}

#[derive(Deserialize, Default)]
#[serde(rename_all = "PascalCase", default)]
struct Impacted {
    service: OneOrMany<RawService>,
}

#[derive(Deserialize, Default)]
#[serde(rename_all = "PascalCase", default)]
struct RawService {
    service_type: Loose,
    service_id: Loose,
}

pub fn parse_alerts(body: &[u8]) -> Result<Alerts, ErrorClass> {
    let env: Envelope = json(body)?;
    let r = env.cta;
    check_err_code(&r.error_code)?;
    let list = r
        .alert
        .0
        .iter()
        .map(|a| {
            let mut lines = Vec::new();
            let mut stations = Vec::new();
            for s in &a.impacted_service.service.0 {
                match s.service_type.str() {
                    "R" => {
                        if let Some(l) = LineId::from_route(s.service_id.str())
                            && !lines.contains(&l)
                        {
                            lines.push(l);
                        }
                    }
                    "T" => {
                        if let Some(id) = s.service_id.u32() {
                            stations.push(MapId(id));
                        }
                    }
                    _ => {}
                }
            }
            Alert {
                id: a.alert_id.string(),
                headline: a.headline.string(),
                short: a.short_description.string(),
                impact: a.impact.string(),
                severity: a.severity_score.u32().map_or(0, |s| s.min(99) as u8),
                major: a.major_alert.flag(),
                start: a.event_start.time(),
                end: a.event_end.time(),
                lines,
                stations,
            }
        })
        .collect();
    Ok(Alerts { timestamp: r.time_stamp.time(), list })
}
