//! HTTP to the CTA. This is the **only** place the key is attached to a
//! request. Client errors are converted to a `Fetched` outcome immediately and
//! never formatted, because reqwest error messages contain the full URL.
use std::future::Future;
use std::pin::Pin;
use std::time::Duration;

use cta_core::config::TIMEOUT_MS;
use cta_core::request::RequestSpec;

use crate::key::ApiKey;

/// What came back, with the body owned.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum Fetched {
    Response { status: u16, body: Vec<u8> },
    TimedOut,
    ConnectFailed,
}

impl Fetched {
    /// Borrow as core's `TransportOutcome`.
    pub fn outcome(&self) -> cta_core::error::TransportOutcome<'_> {
        use cta_core::error::TransportOutcome as T;
        match self {
            Fetched::Response { status, body } => T::Response { status: *status, body },
            Fetched::TimedOut => T::TimedOut,
            Fetched::ConnectFailed => T::ConnectFailed,
        }
    }
}

pub type BoxFut<'a, T> = Pin<Box<dyn Future<Output = T> + Send + 'a>>;

/// Something that can fetch a CTA request. Tests use fakes.
pub trait Transport: Send + Sync + 'static {
    /// Returns the outcome and the elapsed time in milliseconds.
    fn fetch<'a>(&'a self, spec: &'a RequestSpec) -> BoxFut<'a, (Fetched, u32)>;
}

/// The real transport.
pub struct CtaHttp {
    client: reqwest::Client,
    key: ApiKey,
    /// Replaces `Host::base_url()` (tests point this at a local server).
    base_override: Option<String>,
}

impl CtaHttp {
    pub fn new(key: ApiKey) -> CtaHttp {
        CtaHttp::with_base(key, None)
    }

    pub fn with_base(key: ApiKey, base_override: Option<String>) -> CtaHttp {
        let client = reqwest::Client::builder()
            .connect_timeout(Duration::from_secs(5))
            .timeout(Duration::from_millis(u64::from(TIMEOUT_MS)))
            .user_agent("cta-l-tracker/0.1")
            // Never follow redirects: the key would be re-sent to wherever the
            // redirect points, and redirect handling logs full URLs.
            .redirect(reqwest::redirect::Policy::none())
            .build()
            .expect("HTTP client must build (TLS backend available)");
        CtaHttp { client, key, base_override }
    }

    fn url(&self, spec: &RequestSpec) -> Option<reqwest::Url> {
        let base = self.base_override.as_deref().unwrap_or(spec.host.base_url());
        let mut url = reqwest::Url::parse(base).ok()?.join(spec.path).ok()?;
        {
            let mut q = url.query_pairs_mut();
            if spec.host.needs_key() {
                q.append_pair("key", self.key.expose());
            }
            for (k, v) in &spec.params {
                q.append_pair(k, v);
            }
        }
        Some(url)
    }
}

impl Transport for CtaHttp {
    fn fetch<'a>(&'a self, spec: &'a RequestSpec) -> BoxFut<'a, (Fetched, u32)> {
        Box::pin(async move {
            let start = tokio::time::Instant::now();
            let fetched = match self.url(spec) {
                None => Fetched::ConnectFailed,
                Some(url) => match self.client.get(url).send().await {
                    // Never format `e`: it contains the URL (and so the key).
                    Err(e) if e.is_timeout() => Fetched::TimedOut,
                    Err(_) => Fetched::ConnectFailed,
                    Ok(resp) => {
                        let status = resp.status().as_u16();
                        match resp.bytes().await {
                            Ok(b) => Fetched::Response { status, body: b.to_vec() },
                            Err(e) if e.is_timeout() => Fetched::TimedOut,
                            Err(_) => Fetched::ConnectFailed,
                        }
                    }
                },
            };
            let ms = u32::try_from(start.elapsed().as_millis()).unwrap_or(u32::MAX);
            (fetched, ms)
        })
    }
}
