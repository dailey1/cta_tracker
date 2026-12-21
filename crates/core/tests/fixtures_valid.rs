//! Fixtures are fake CTA responses. Everything but `malformed_*` must be valid JSON,
//! and the malformed ones must really be malformed (so error tests mean something).
mod common;

use common::{files_with_ext, fixture_dir, is_valid_json};

#[test]
fn fixtures_parse_as_intended() {
    let files = files_with_ext(&fixture_dir(), "json");
    assert!(files.len() >= 10, "expected the fixture set, found {}", files.len());
    for f in files {
        let name = f.file_name().and_then(|n| n.to_str()).unwrap_or_default().to_string();
        let ok = is_valid_json(&std::fs::read(&f).expect("read fixture"));
        if name.starts_with("malformed_") {
            assert!(!ok, "{name} should be malformed JSON");
        } else {
            assert!(ok, "{name} should be valid JSON");
        }
    }
}

#[test]
fn validator_sanity() {
    assert!(is_valid_json(br#"{"a":[1,-2.5e3,"x\n",true,null]}"#));
    assert!(!is_valid_json(br#"{"a":1,}"#));
    assert!(!is_valid_json(br#"{"a" 1}"#));
    assert!(!is_valid_json(br#"[1,2"#));
}
