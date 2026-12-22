//! Per-endpoint caches. The slot's lock is held across the fetch, so several
//! browser requests arriving together share one CTA call, success or failure.
//! Usable responses (as judged by the caller: a CTA error arrives as HTTP 200
//! with an error code, so status alone isn't enough) are kept for the full
//! TTL; failures are kept only briefly, so waiting requests share the failed
//! result instead of each retrying (N tabs never mean N × timeout).
use std::collections::HashMap;
use std::sync::Arc;
use std::time::Duration;

use tokio::sync::Mutex;
use tokio::time::Instant;

use crate::transport::Fetched;

#[derive(Clone)]
pub struct Entry {
    pub fetched: Arc<Fetched>,
    pub elapsed_ms: u32,
}

pub struct Slot {
    ttl: Duration,
    fail_ttl: Duration,
    /// (fetched at, entry, usable)
    inner: Mutex<Option<(Instant, Entry, bool)>>,
}

impl Slot {
    pub fn new(ttl_s: u32, fail_ttl_s: u32) -> Slot {
        Slot {
            ttl: Duration::from_secs(u64::from(ttl_s)),
            fail_ttl: Duration::from_secs(u64::from(fail_ttl_s)),
            inner: Mutex::new(None),
        }
    }

    /// The cached entry, if still fresh (without fetching).
    pub async fn peek_fresh(&self) -> Option<Entry> {
        let guard = self.inner.lock().await;
        match guard.as_ref() {
            Some((at, e, ok)) if at.elapsed() < if *ok { self.ttl } else { self.fail_ttl } => Some(e.clone()),
            _ => None,
        }
    }

    /// Cached entry if fresh, otherwise run `fetch` (once, even under
    /// concurrency) and cache the result: for the TTL if `usable` says so,
    /// otherwise for the short failure TTL.
    pub async fn get_or_fetch<F, Fut>(&self, fetch: F, usable: impl FnOnce(&Fetched) -> bool) -> Entry
    where
        F: FnOnce() -> Fut,
        Fut: std::future::Future<Output = (Fetched, u32)>,
    {
        let mut guard = self.inner.lock().await;
        if let Some((at, e, ok)) = guard.as_ref()
            && at.elapsed() < if *ok { self.ttl } else { self.fail_ttl }
        {
            return e.clone();
        }
        let (fetched, elapsed_ms) = fetch().await;
        let ok = usable(&fetched);
        let entry = Entry { fetched: Arc::new(fetched), elapsed_ms };
        *guard = Some((Instant::now(), entry.clone(), ok));
        entry
    }
}

/// A slot per key (arrivals: per station), created on first use.
pub struct Keyed<K> {
    ttl_s: u32,
    fail_ttl_s: u32,
    slots: Mutex<HashMap<K, Arc<Slot>>>,
}

impl<K: std::hash::Hash + Eq + Copy> Keyed<K> {
    pub fn new(ttl_s: u32, fail_ttl_s: u32) -> Keyed<K> {
        Keyed { ttl_s, fail_ttl_s, slots: Mutex::new(HashMap::new()) }
    }

    pub async fn slot(&self, k: K) -> Arc<Slot> {
        let mut m = self.slots.lock().await;
        m.entry(k).or_insert_with(|| Arc::new(Slot::new(self.ttl_s, self.fail_ttl_s))).clone()
    }
}

/// Global rate limit (token bucket): at most `burst` calls at once, refilled
/// at `per_minute`. Caps CTA arrivals calls however many stations are hovered
/// or however many devices use the page.
pub struct Bucket {
    per_minute: f64,
    burst: f64,
    state: std::sync::Mutex<(f64, Instant)>,
}

impl Bucket {
    pub fn new(per_minute: u32, burst: u32) -> Bucket {
        Bucket {
            per_minute: f64::from(per_minute),
            burst: f64::from(burst),
            state: std::sync::Mutex::new((f64::from(burst), Instant::now())),
        }
    }

    /// Take a token if one is available.
    pub fn try_take(&self) -> bool {
        let mut st = self.state.lock().unwrap_or_else(|p| p.into_inner());
        let now = Instant::now();
        let refill = now.duration_since(st.1).as_secs_f64() * self.per_minute / 60.0;
        st.0 = (st.0 + refill).min(self.burst);
        st.1 = now;
        if st.0 >= 1.0 {
            st.0 -= 1.0;
            true
        } else {
            false
        }
    }
}
