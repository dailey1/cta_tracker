//! CLAUDE.md: the API key is never hardcoded or committed. This scans the repo text
//! (never opening api.key) for `key=<value>` / `"key":"<value>"` with a real-looking
//! value, and for bare 32-hex-digit tokens (the shape of a CTA key).
use std::path::{Path, PathBuf};

const FAKE: &str = "FAKE_KEY_DO_NOT_USE";
const SKIP_DIRS: &[&str] = &["target", ".git", "node_modules"];
const TEXT_EXT: &[&str] = &["rs", "toml", "md", "json", "html", "js", "css", "svg", "py", "txt", "sh", "yml", "yaml"];

fn repo_root() -> PathBuf {
    Path::new(env!("CARGO_MANIFEST_DIR")).join("..").join("..")
}

fn text_files(dir: &Path, out: &mut Vec<PathBuf>) {
    for entry in std::fs::read_dir(dir).expect("read_dir") {
        let p = entry.expect("entry").path();
        let name = p.file_name().and_then(|n| n.to_str()).unwrap_or_default();
        if name == "api.key" || name.ends_with(".key") {
            continue; // never open the real key
        }
        if p.is_dir() {
            if !SKIP_DIRS.contains(&name) {
                text_files(&p, out);
            }
        } else if p.extension().and_then(|e| e.to_str()).is_some_and(|e| TEXT_EXT.contains(&e)) {
            out.push(p);
        }
    }
}

fn value_after(s: &str) -> &str {
    let s = s.trim_start_matches(['"', '\'', ' ']);
    let end = s.find(|c: char| !(c.is_ascii_alphanumeric() || c == '_' || c == '-')).unwrap_or(s.len());
    &s[..end]
}

fn findings(text: &str) -> Vec<String> {
    let mut bad = Vec::new();
    let lower = text.to_ascii_lowercase();
    // Patterns are built at runtime so this file doesn't match itself.
    let pats = [concat!("ke", "y="), concat!("\"ke", "y\":")];
    for pat in pats {
        let mut from = 0;
        while let Some(i) = lower[from..].find(pat) {
            let at = from + i + pat.len();
            let v = value_after(&text[at..]);
            if !(v.is_empty() || v == FAKE || v.len() < 12) {
                bad.push(format!("{pat}{v}"));
            }
            from = at;
        }
    }
    // Bare 32-hex tokens (exactly 32, bounded by non-hex).
    let b = text.as_bytes();
    let mut i = 0;
    while i < b.len() {
        if b[i].is_ascii_hexdigit() {
            let s = i;
            while i < b.len() && b[i].is_ascii_hexdigit() {
                i += 1;
            }
            let tok = &text[s..i];
            if i - s == 32 && tok.bytes().any(|c| c.is_ascii_digit()) && tok.bytes().any(|c| c.is_ascii_alphabetic()) {
                bad.push(format!("32-hex token {}…", &tok[..4]));
            }
        } else {
            i += 1;
        }
    }
    bad
}

#[test]
fn repo_contains_no_hardcoded_key() {
    let mut files = Vec::new();
    text_files(&repo_root(), &mut files);
    assert!(files.len() > 5, "scan found too few files: {}", files.len());
    let mut problems = Vec::new();
    for f in files {
        let Ok(text) = std::fs::read_to_string(&f) else { continue };
        for p in findings(&text) {
            problems.push(format!("{}: {p}", f.display()));
        }
    }
    assert!(problems.is_empty(), "possible hardcoded key:\n{}", problems.join("\n"));
}

#[test]
fn scanner_catches_examples() {
    let hex32 = "0123456789abcdef".repeat(2);
    let real_looking = format!("{}{hex32}", concat!("?ke", "y="));
    assert!(!findings(&real_looking).is_empty());
    assert!(findings(&format!("{}{FAKE}", concat!("ke", "y="))).is_empty());
    assert!(findings(&format!("checksum = \"{}\"", "0123456789abcdef".repeat(4))).is_empty());
}
