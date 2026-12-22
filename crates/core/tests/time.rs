use cta_core::time::{CtaTime, Zone};

fn t(s: &str) -> CtaTime {
    CtaTime::parse(s).unwrap_or_else(|| panic!("parse {s}"))
}

#[test]
fn parses_both_cta_formats() {
    let a = t("2026-12-21T14:05:09");
    assert_eq!((a.year, a.month, a.day, a.hour, a.minute, a.second), (2026, 12, 21, 14, 5, 9));
    let b = t("20261221 14:05");
    assert_eq!((b.hour, b.minute, b.second), (14, 5, 0));
    assert_eq!(a.to_string(), "2026-12-21T14:05:09");
}

#[test]
fn rejects_garbage() {
    for s in ["", "2026-12-21", "2026-13-01T00:00:00", "2026-02-30T00:00:00", "2026-12-21T24:00:00",
              "2026-12-21T12:60:00", "abcd-ef-ghTij:kl:mn", "2026-12-21X14:05:00", "2026-12-21T14:05:0"] {
        assert!(CtaTime::parse(s).is_none(), "{s:?} should not parse");
    }
    assert!(CtaTime::parse("2024-02-29T00:00:00").is_some(), "leap day");
}

#[test]
fn differences() {
    assert_eq!(t("2026-12-21T14:05:00").seconds_until(&t("2026-12-21T14:06:30")), 90);
    assert_eq!(t("2026-12-31T23:59:30").seconds_until(&t("2027-01-01T00:00:10")), 40);
    assert_eq!(t("2026-12-21T14:06:00").seconds_until(&t("2026-12-21T14:05:00")), -60);
}

#[test]
fn dst_boundaries_2026() {
    // 2026: CDT starts Sun Mar 8 02:00, ends Sun Nov 1 02:00.
    assert_eq!(t("2026-03-08T01:59:59").zone(), Zone::Cst);
    assert_eq!(t("2026-03-08T03:00:00").zone(), Zone::Cdt);
    assert_eq!(t("2026-07-04T12:00:00").zone(), Zone::Cdt);
    assert_eq!(t("2026-11-01T00:59:59").zone(), Zone::Cdt);
    assert_eq!(t("2026-11-01T02:00:00").zone(), Zone::Cst);
    assert_eq!(t("2026-12-21T14:05:00").zone(), Zone::Cst);
    assert_eq!(t("2026-01-15T08:00:00").zone(), Zone::Cst);
}

#[test]
fn dst_boundaries_other_years() {
    // 2027: Mar 14 / Nov 7.  2028: Mar 12 / Nov 5.
    assert_eq!(t("2027-03-14T01:00:00").zone(), Zone::Cst);
    assert_eq!(t("2027-03-14T02:30:00").zone(), Zone::Cdt);
    assert_eq!(t("2027-11-07T01:30:00").zone(), Zone::Cdt);
    assert_eq!(t("2027-11-07T02:00:00").zone(), Zone::Cst);
    assert_eq!(t("2028-03-11T12:00:00").zone(), Zone::Cst);
    assert_eq!(t("2028-03-12T02:00:00").zone(), Zone::Cdt);
    assert_eq!(t("2028-11-05T02:00:00").zone(), Zone::Cst);
    assert_eq!(Zone::Cdt.as_str(), "CDT");
}

#[test]
fn twelve_hour_clock_with_a_p() {
    assert_eq!(t("2026-12-21T15:09:59").clock12(), "3:09p", "pm, no leading zero, seconds rounded down");
    assert_eq!(t("2026-12-21T00:00:00").clock12(), "12:00a", "midnight");
    assert_eq!(t("2026-12-21T00:42:00").clock12(), "12:42a");
    assert_eq!(t("2026-12-21T12:15:00").clock12(), "12:15p", "noon");
    assert_eq!(t("2026-12-21T09:05:00").clock12(), "9:05a");
    assert_eq!(t("2026-12-21T11:59:59").clock12(), "11:59a");
    assert_eq!(t("2026-12-21T23:59:00").clock12(), "11:59p");
}
