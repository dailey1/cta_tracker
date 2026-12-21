//! Guards for CLAUDE.md's architecture rules: core stays no_std with no I/O.
mod common;

use common::{crate_dir, files_with_ext};

/// Source text with `//` comments removed (so docs may mention forbidden words).
fn code_only(src: &str) -> String {
    src.lines()
        .map(|l| match l.find("//") {
            Some(i) => &l[..i],
            None => l,
        })
        .collect::<Vec<_>>()
        .join("\n")
}

#[test]
fn core_declares_no_std() {
    let lib = std::fs::read_to_string(crate_dir().join("src/lib.rs")).expect("lib.rs");
    assert!(lib.contains("#![no_std]"), "crates/core/src/lib.rs must declare #![no_std]");
}

#[test]
fn core_source_uses_no_std_io_network_or_clock() {
    const FORBIDDEN: &[&str] = &[
        "std::", "extern crate std", "TcpStream", "UdpSocket", "File::", "SystemTime",
        "Instant::", "reqwest", "ureq", "hyper", "tokio", "println!", "eprintln!",
    ];
    let files = files_with_ext(&crate_dir().join("src"), "rs");
    assert!(!files.is_empty());
    for f in files {
        let code = code_only(&std::fs::read_to_string(&f).expect("read source"));
        for bad in FORBIDDEN {
            assert!(!code.contains(bad), "{} uses forbidden `{bad}` (core must stay no_std, no I/O)", f.display());
        }
    }
}
