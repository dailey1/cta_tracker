//! Key loading never echoes contents; options default to localhost:8080.
use std::path::PathBuf;

use cta_app::config::Options;
use cta_app::key::{ApiKey, KeyError};

const FAKE: &str = "FAKE_KEY_DO_NOT_USE";

fn temp_file(name: &str, contents: &str) -> PathBuf {
    let dir = std::env::temp_dir().join(format!("cta-app-test-{}-{name}", std::process::id()));
    std::fs::create_dir_all(&dir).unwrap();
    let p = dir.join("test.key");
    std::fs::write(&p, contents).unwrap();
    p
}

#[test]
fn loads_and_trims() {
    let p = temp_file("ok", &format!("{FAKE}\n"));
    let k = ApiKey::load(&p).expect("load");
    assert_eq!(format!("{k:?}"), "ApiKey(<redacted>)");
    assert_eq!(format!("{k}"), "<redacted>");
    assert!(!format!("{k:?}{k}").contains(FAKE));
}

#[test]
fn missing_empty_and_invalid() {
    let missing = std::env::temp_dir().join("cta-app-definitely-missing.key");
    assert_eq!(ApiKey::load(&missing).unwrap_err(), KeyError::Missing);
    assert_eq!(ApiKey::load(&temp_file("empty", "  \n")).unwrap_err(), KeyError::Empty);
    let invalid = temp_file("invalid", &format!("{FAKE} extra words"));
    let e = ApiKey::load(&invalid).unwrap_err();
    assert_eq!(e, KeyError::Invalid);
    assert!(!e.to_string().contains(FAKE), "error text must not echo the file");
}

#[test]
fn options() {
    let d = Options::parse(Vec::<String>::new()).unwrap();
    assert_eq!(d.addr().to_string(), "127.0.0.1:8080");
    assert_eq!(d.key_file, PathBuf::from("api.key"));
    let o = Options::parse(["--bind", "0.0.0.0", "--port", "9000", "--key-file", "/tmp/k"].map(String::from)).unwrap();
    assert_eq!(o.addr().to_string(), "0.0.0.0:9000");
    assert!(Options::parse(["--port", "x"].map(String::from)).is_err());
    assert!(Options::parse(["--bind", "localhost"].map(String::from)).is_err());
    assert!(Options::parse(["--port"].map(String::from)).is_err());
    assert!(Options::parse(["--wat"].map(String::from)).is_err());
}

#[test]
fn allow_host_option_repeats() {
    let o = cta_app::config::Options::parse(["--allow-host", "trainpi.local", "--allow-host", "trains.lan"].map(String::from)).unwrap();
    assert_eq!(o.allow_hosts, vec!["trainpi.local".to_string(), "trains.lan".to_string()]);
    assert!(cta_app::config::Options::parse(["--allow-host".to_string()]).is_err());
}
