//! Logging setup. HTTP client libraries log request lines (with the query
//! string, i.e. the key) at debug/trace level, so they are pinned to `warn`
//! whatever `RUST_LOG` says.
use tracing_subscriber::EnvFilter;

pub const PINNED: &[&str] = &["hyper=warn", "hyper_util=warn", "reqwest=warn", "h2=warn", "rustls=warn"];

pub fn filter(env: Option<&str>) -> EnvFilter {
    let mut f = EnvFilter::new(env.unwrap_or("info"));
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
