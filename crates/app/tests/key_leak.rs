//! The real transport against a local fake CTA: the key is sent to the CTA
//! (in the query) but never appears in logs or in any response to the browser.
mod common;

use std::io::Write;
use std::sync::{Arc, Mutex};

use common::get;
use cta_app::key::ApiKey;
use cta_app::routes::{router, AppState};
use cta_app::transport::CtaHttp;
use tokio::io::{AsyncReadExt, AsyncWriteExt};

const FAKE: &str = "FAKE_KEY_DO_NOT_USE";

#[derive(Clone, Default)]
struct Buf(Arc<Mutex<Vec<u8>>>);

impl Write for Buf {
    fn write(&mut self, b: &[u8]) -> std::io::Result<usize> {
        self.0.lock().unwrap().extend_from_slice(b);
        Ok(b.len())
    }
    fn flush(&mut self) -> std::io::Result<()> {
        Ok(())
    }
}

/// A one-endpoint HTTP server that records request lines and always replies `status`.
async fn fake_cta(status: u16, body: &'static str) -> (String, Arc<Mutex<Vec<String>>>) {
    let listener = tokio::net::TcpListener::bind("127.0.0.1:0").await.unwrap();
    let base = format!("http://{}", listener.local_addr().unwrap());
    let seen = Arc::new(Mutex::new(Vec::new()));
    let seen2 = seen.clone();
    tokio::spawn(async move {
        loop {
            let Ok((mut sock, _)) = listener.accept().await else { return };
            let mut buf = vec![0u8; 8192];
            let n = sock.read(&mut buf).await.unwrap_or(0);
            let req = String::from_utf8_lossy(&buf[..n]).to_string();
            seen2.lock().unwrap().push(req.lines().next().unwrap_or("").to_string());
            let resp = format!(
                "HTTP/1.1 {status} X\r\ncontent-type: application/json\r\ncontent-length: {}\r\nconnection: close\r\n\r\n{body}",
                body.len()
            );
            let _ = sock.write_all(resp.as_bytes()).await;
        }
    });
    (base, seen)
}

fn capture() -> (Buf, tracing::subscriber::DefaultGuard) {
    let buf = Buf::default();
    let w = buf.clone();
    let sub = tracing_subscriber::fmt()
        .with_env_filter(cta_app::logging::filter(Some("trace")))
        .with_writer(move || w.clone())
        .with_ansi(false)
        .finish();
    (buf, tracing::subscriber::set_default(sub))
}

fn key() -> ApiKey {
    ApiKey::from_string(FAKE.to_string()).unwrap()
}

#[tokio::test]
async fn http_error_does_not_leak_key() {
    let (logs, _g) = capture();
    let (base, seen) = fake_cta(500, "{\"oops\":true}").await;
    let app = router(AppState::new(Arc::new(CtaHttp::with_base(key(), Some(base)))));

    let (st, body, _) = get(&app, "/api/snapshot").await;
    assert_eq!(st.as_u16(), 503);
    let (_, health, _) = get(&app, "/health").await;
    let (_, arr, _) = get(&app, "/api/arrivals/40380").await;

    let seen = seen.lock().unwrap().join("\n");
    assert!(seen.contains(&format!("key={FAKE}")), "transport must send the key to the CTA: {seen}");
    assert!(seen.contains("ttpositions.aspx") && seen.contains("ttarrivals.aspx"));

    let logs = String::from_utf8(logs.0.lock().unwrap().clone()).unwrap();
    assert!(logs.contains("CTA request failed"), "failure should be logged: {logs}");
    for text in [&logs, &body, &health, &arr] {
        assert!(!text.contains(FAKE), "key leaked: {text}");
        assert!(!text.contains("key="), "URL with key leaked: {text}");
        assert!(!text.contains("ttpositions.aspx?"), "full request URL leaked: {text}");
    }
}

#[tokio::test]
async fn connection_failure_does_not_leak_key() {
    let (logs, _g) = capture();
    // Bind then drop to get a port that refuses connections.
    let port = std::net::TcpListener::bind("127.0.0.1:0").unwrap().local_addr().unwrap().port();
    let app = router(AppState::new(Arc::new(CtaHttp::with_base(key(), Some(format!("http://127.0.0.1:{port}"))))));
    let (st, body, _) = get(&app, "/api/snapshot").await;
    assert_eq!(st.as_u16(), 503);
    assert_eq!(common::json(&body)["error"]["kind"], "network");
    let logs = String::from_utf8(logs.0.lock().unwrap().clone()).unwrap();
    assert!(!logs.contains(FAKE) && !logs.contains("key="), "{logs}");
}

#[tokio::test]
async fn alerts_host_never_gets_the_key() {
    use cta_app::transport::Transport;
    let (base, seen) = fake_cta(200, "{}").await;
    let t = CtaHttp::with_base(key(), Some(base));
    let _ = t.fetch(&cta_core::request::alerts()).await;
    let seen = seen.lock().unwrap().join("\n");
    assert!(seen.contains("alerts.aspx"));
    assert!(!seen.contains(FAKE), "alerts API needs no key: {seen}");
}

#[test]
fn http_client_logs_stay_pinned_to_warn() {
    let sub = tracing_subscriber::fmt().with_env_filter(cta_app::logging::filter(Some("trace,reqwest=trace,hyper=trace"))).finish();
    tracing::subscriber::with_default(sub, || {
        assert!(!tracing::enabled!(target: "reqwest::connect", tracing::Level::DEBUG));
        assert!(!tracing::enabled!(target: "hyper::proto", tracing::Level::TRACE));
        assert!(tracing::enabled!(target: "hyper", tracing::Level::WARN));
        assert!(tracing::enabled!(target: "cta_app", tracing::Level::DEBUG));
    });
}

#[test]
fn log_pin_survives_sub_target_and_span_directives() {
    for env in [
        "reqwest::connect=trace",
        "hyper_util::client=trace",
        "info,reqwest::async_impl::client=trace,hyper::proto::h1=trace",
        "[request]=trace",
        "reqwest[conn]=trace",
        "h2::codec=trace,rustls::client=debug",
    ] {
        let sub = tracing_subscriber::fmt().with_env_filter(cta_app::logging::filter(Some(env))).finish();
        tracing::subscriber::with_default(sub, || {
            use tracing::Level;
            assert!(!tracing::enabled!(target: "reqwest", Level::DEBUG), "{env}");
            assert!(!tracing::enabled!(target: "reqwest::connect", Level::DEBUG), "{env}");
            assert!(!tracing::enabled!(target: "reqwest::async_impl::client", Level::TRACE), "{env}");
            assert!(!tracing::enabled!(target: "hyper_util::client", Level::DEBUG), "{env}");
            assert!(!tracing::enabled!(target: "hyper::proto::h1", Level::TRACE), "{env}");
            assert!(!tracing::enabled!(target: "h2::codec", Level::DEBUG), "{env}");
            assert!(!tracing::enabled!(target: "rustls::client", Level::DEBUG), "{env}");
            assert!(tracing::enabled!(target: "reqwest::connect", Level::WARN), "{env}: warnings still shown");
        });
    }
    assert_eq!(cta_app::logging::sanitize("debug,reqwest::connect=trace,cta_app=trace"), "debug,cta_app=trace");
}

#[tokio::test]
async fn redirects_are_not_followed() {
    use cta_app::transport::{Fetched, Transport};
    let (base, seen) = fake_cta(302, "").await;
    let t = CtaHttp::with_base(key(), Some(base));
    let r = t.fetch(&cta_core::request::positions()).await;
    assert!(matches!(r.0, Fetched::Response { status: 302, .. }), "redirect surfaced, not followed");
    assert_eq!(seen.lock().unwrap().len(), 1, "only one request made");
}
