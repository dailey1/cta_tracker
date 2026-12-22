use std::sync::Arc;

use cta_app::config::Options;
use cta_app::key::ApiKey;
use cta_app::routes::{router, AppState};
use cta_app::transport::CtaHttp;
use tracing::{error, info};

#[tokio::main]
async fn main() {
    let opts = match Options::parse(std::env::args().skip(1)) {
        Ok(o) => o,
        Err(msg) => {
            eprintln!("{msg}");
            std::process::exit(2);
        }
    };
    cta_app::logging::init();
    let key = match ApiKey::load(&opts.key_file) {
        Ok(k) => k,
        Err(e) => {
            // Names the file and the problem; never its contents.
            error!("{e}: {} (see housekeeping/howto.md)", opts.key_file.display());
            std::process::exit(1);
        }
    };
    let state = AppState::with_hosts(Arc::new(CtaHttp::new(key)), opts.allow_hosts.clone());
    let addr = opts.addr();
    let listener = match tokio::net::TcpListener::bind(addr).await {
        Ok(l) => l,
        Err(e) => {
            error!("cannot listen on {addr}: {e}");
            std::process::exit(1);
        }
    };
    info!("CTA 'L' map at http://{addr}/");
    let shutdown = async {
        let _ = tokio::signal::ctrl_c().await;
    };
    if let Err(e) = axum::serve(listener, router(state)).with_graceful_shutdown(shutdown).await {
        error!("server error: {e}");
    }
}
