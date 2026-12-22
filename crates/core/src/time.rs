//! CTA timestamps. Train Tracker and Customer Alerts send *naive Chicago local
//! time* (no offset). Core never reads a clock: "now" is always a CTA
//! timestamp passed in (e.g. the response's `tmst`).
use core::fmt;
use serde::{Serialize, Serializer};

/// A naive Central-time timestamp, to the second.
#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord, Hash)]
pub struct CtaTime {
    pub year: u16,
    pub month: u8,
    pub day: u8,
    pub hour: u8,
    pub minute: u8,
    pub second: u8,
}

/// Central Standard / Daylight Time.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize)]
pub enum Zone {
    #[serde(rename = "CST")]
    Cst,
    #[serde(rename = "CDT")]
    Cdt,
}

impl Zone {
    pub const fn as_str(self) -> &'static str {
        match self {
            Zone::Cst => "CST",
            Zone::Cdt => "CDT",
        }
    }
}

fn num(s: &[u8]) -> Option<u32> {
    if s.is_empty() || !s.iter().all(u8::is_ascii_digit) {
        return None;
    }
    Some(s.iter().fold(0u32, |n, d| n * 10 + u32::from(d - b'0')))
}

/// Days since 1970-01-01 for a proleptic Gregorian date (H. Hinnant's algorithm).
fn days_from_civil(y: i64, m: u32, d: u32) -> i64 {
    let y = if m <= 2 { y - 1 } else { y };
    let era = y.div_euclid(400);
    let yoe = y - era * 400;
    let mp = i64::from((m + 9) % 12);
    let doy = (153 * mp + 2) / 5 + i64::from(d) - 1;
    let doe = yoe * 365 + yoe / 4 - yoe / 100 + doy;
    era * 146_097 + doe - 719_468
}

fn days_in_month(y: u16, m: u8) -> u8 {
    match m {
        1 | 3 | 5 | 7 | 8 | 10 | 12 => 31,
        4 | 6 | 9 | 11 => 30,
        _ if (y.is_multiple_of(4) && !y.is_multiple_of(100)) || y.is_multiple_of(400) => 29,
        _ => 28,
    }
}

/// Day of month of the `n`th Sunday (1-based) of `month` in `year`.
fn nth_sunday(year: u16, month: u8, n: u8) -> u8 {
    // 1970-01-01 was a Thursday (weekday 4 with Sunday = 0).
    let first = days_from_civil(i64::from(year), u32::from(month), 1);
    let wd = (first + 4).rem_euclid(7) as u8;
    let first_sunday = 1 + (7 - wd) % 7;
    first_sunday + 7 * (n - 1)
}

impl CtaTime {
    /// Parse Train Tracker format `YYYY-MM-DDTHH:MM:SS`, or Alerts format
    /// `YYYYMMDD HH:MM` (seconds optional).
    pub fn parse(s: &str) -> Option<CtaTime> {
        let b = s.trim().as_bytes();
        let (y, mo, d, rest) = if b.len() >= 10 && b[4] == b'-' && b[7] == b'-' {
            (&b[0..4], &b[5..7], &b[8..10], &b[10..])
        } else if b.len() >= 8 {
            (&b[0..4], &b[4..6], &b[6..8], &b[8..])
        } else {
            return None;
        };
        let rest = match rest.first() {
            Some(b'T' | b' ') => &rest[1..],
            _ => return None,
        };
        if rest.len() < 5 || rest[2] != b':' {
            return None;
        }
        let (h, mi) = (&rest[0..2], &rest[3..5]);
        let sec = match &rest[5..] {
            [] => 0,
            [b':', s @ ..] if s.len() == 2 => num(s)?,
            _ => return None,
        };
        let t = CtaTime {
            year: u16::try_from(num(y)?).ok()?,
            month: u8::try_from(num(mo)?).ok()?,
            day: u8::try_from(num(d)?).ok()?,
            hour: u8::try_from(num(h)?).ok()?,
            minute: u8::try_from(num(mi)?).ok()?,
            second: u8::try_from(sec).ok()?,
        };
        let valid = (1..=12).contains(&t.month)
            && t.day >= 1
            && t.day <= days_in_month(t.year, t.month)
            && t.hour < 24
            && t.minute < 60
            && t.second < 60;
        valid.then_some(t)
    }

    /// Seconds since 1970-01-01T00:00:00 *in naive local time* (for differences only).
    pub fn naive_seconds(&self) -> i64 {
        days_from_civil(i64::from(self.year), u32::from(self.month), u32::from(self.day)) * 86_400
            + i64::from(self.hour) * 3_600
            + i64::from(self.minute) * 60
            + i64::from(self.second)
    }

    /// Seconds from `self` until `later` (negative if `later` is earlier).
    /// Off by an hour only across a DST change, which is acceptable for
    /// staleness and countdowns.
    pub fn seconds_until(&self, later: &CtaTime) -> i64 {
        later.naive_seconds() - self.naive_seconds()
    }

    /// CST or CDT for this local time. US rule since 2007: CDT from the 2nd
    /// Sunday in March 02:00 until the 1st Sunday in November 02:00. The
    /// repeated 01:00–01:59 hour in November is reported as CDT.
    pub fn zone(&self) -> Zone {
        let start = nth_sunday(self.year, 3, 2);
        let end = nth_sunday(self.year, 11, 1);
        let key = (self.month, self.day, self.hour);
        if key >= (3, start, 2) && key < (11, end, 2) { Zone::Cdt } else { Zone::Cst }
    }

    /// 12-hour clock time with `a`/`p`, no leading zero on the hour, seconds
    /// dropped (rounded down): `3:09p`, `12:00a` (midnight), `12:15p` (noon).
    pub fn clock12(&self) -> alloc::string::String {
        let h = match self.hour % 12 { 0 => 12, h => h };
        let ap = if self.hour < 12 { 'a' } else { 'p' };
        alloc::format!("{}:{:02}{}", h, self.minute, ap)
    }
}

impl fmt::Display for CtaTime {
    /// ISO-like `YYYY-MM-DDTHH:MM:SS` (naive Central time).
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(
            f,
            "{:04}-{:02}-{:02}T{:02}:{:02}:{:02}",
            self.year, self.month, self.day, self.hour, self.minute, self.second
        )
    }
}

impl Serialize for CtaTime {
    fn serialize<S: Serializer>(&self, s: S) -> Result<S::Ok, S::Error> {
        s.collect_str(self)
    }
}
