//! Logging setup. HTTP client libraries log request lines (with the query
//! string, i.e. the key) at debug/trace level, so they are pinned to `warn`
//! whatever `RUST_LOG` says.
//!
//! EnvFilter lets a more specific directive win (`reqwest::connect=trace`
//! beats `reqwest=warn`), and span directives (`[span]=trace`) can enable
//! events from any crate. So `RUST_LOG` directives that mention a pinned
//! crate, or that select by span, are dropped before the pins are added.
use tracing_subscriber::EnvFilter;

pub const PINNED: &[&str] = &["hyper=warn", "hyper_util=warn", "reqwest=warn", "h2=warn", "rustls=warn"];

fn pinned_crates() -> impl Iterator<Item = &'static str> {
    PINNED.iter().filter_map(|d| d.split('=').next())
}

/// `RUST_LOG` with any directive that could re-enable client logs removed.
pub fn sanitize(env: &str) -> String {
    env.split(',')
        .map(str::trim)
        .filter(|d| !d.is_empty())
        .filter(|d| {
            let target = d.split(['=', '[']).next().unwrap_or("");
            let by_span = d.contains('[');
            let pinned = pinned_crates().any(|c| target == c || target.starts_with(&format!("{c}::")));
            !by_span && !pinned
        })
        .collect::<Vec<_>>()
        .join(",")
}

pub fn filter(env: Option<&str>) -> EnvFilter {
    let env = env.map(sanitize).filter(|e| !e.is_empty());
    let mut f = EnvFilter::new(env.as_deref().unwrap_or("info"));
    for d in PINNED {
        if let Ok(d) = d.parse() {
            f = f.add_directive(d);
        }
    }
    f
}

pub fn init() {
    let env = std::env::var("RUST_LOG").ok();
    tracing_subscriber::fmt().with_env_filter(filter(env.as_deref())).with_target(false).init();
}
