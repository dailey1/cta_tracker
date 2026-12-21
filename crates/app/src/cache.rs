//! Per-endpoint caches. The slot's lock is held across the fetch, so several
//! browser requests arriving together share one CTA call. Only responses the
//! caller confirms as usable are cached (a CTA error arrives as HTTP 200 with
//! an error code, so status alone isn't enough); failures are retried on the
//! next request.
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
    inner: Mutex<Option<(Instant, Entry)>>,
}

impl Slot {
    pub fn new(ttl_s: u32) -> Slot {
        Slot { ttl: Duration::from_secs(u64::from(ttl_s)), inner: Mutex::new(None) }
    }

    /// Cached entry if fresh, otherwise run `fetch` (once, even under
    /// concurrency) and cache the result if `usable` says so.
    pub async fn get_or_fetch<F, Fut>(&self, fetch: F, usable: impl FnOnce(&Fetched) -> bool) -> Entry
    where
        F: FnOnce() -> Fut,
        Fut: std::future::Future<Output = (Fetched, u32)>,
    {
        let mut guard = self.inner.lock().await;
        if let Some((at, e)) = guard.as_ref()
            && at.elapsed() < self.ttl
        {
            return e.clone();
        }
        let (fetched, elapsed_ms) = fetch().await;
        let ok = usable(&fetched);
        let entry = Entry { fetched: Arc::new(fetched), elapsed_ms };
        if ok {
            *guard = Some((Instant::now(), entry.clone()));
        }
        entry
    }
}

/// A slot per key (arrivals: per station), created on first use.
pub struct Keyed<K> {
    ttl_s: u32,
    slots: Mutex<HashMap<K, Arc<Slot>>>,
}

impl<K: std::hash::Hash + Eq + Copy> Keyed<K> {
    pub fn new(ttl_s: u32) -> Keyed<K> {
        Keyed { ttl_s, slots: Mutex::new(HashMap::new()) }
    }

    pub async fn slot(&self, k: K) -> Arc<Slot> {
        let mut m = self.slots.lock().await;
        m.entry(k).or_insert_with(|| Arc::new(Slot::new(self.ttl_s))).clone()
    }
}
