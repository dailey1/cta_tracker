//! Parsing CTA JSON. The responses have quirks that typed parsers trip on:
//! - a list with one element is sent as a bare object (`"train": {...}`),
//! - an empty list is omitted entirely (no `"train"` key overnight),
//! - every number and boolean is a string (`"isApp": "1"`).
//!
//! The helpers here absorb those so the typed structs stay simple.
pub mod alerts;
pub mod arrivals;
pub mod positions;

use alloc::string::{String, ToString};
use alloc::vec::Vec;
use core::fmt;
use core::marker::PhantomData;

use serde::de::{self, Deserialize, Deserializer, MapAccess, SeqAccess, Visitor};

use crate::error::ErrorClass;
use crate::time::CtaTime;

/// Zero, one or many `T`: accepts an array, a single object, or null.
#[derive(Debug)]
pub(crate) struct OneOrMany<T>(pub Vec<T>);

impl<T> Default for OneOrMany<T> {
    fn default() -> Self {
        OneOrMany(Vec::new())
    }
}

impl<'de, T: Deserialize<'de>> Deserialize<'de> for OneOrMany<T> {
    fn deserialize<D: Deserializer<'de>>(d: D) -> Result<Self, D::Error> {
        struct V<T>(PhantomData<T>);
        impl<'de, T: Deserialize<'de>> Visitor<'de> for V<T> {
            type Value = OneOrMany<T>;
            fn expecting(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
                f.write_str("an object, an array of objects, or null")
            }
            fn visit_seq<A: SeqAccess<'de>>(self, mut seq: A) -> Result<Self::Value, A::Error> {
                let mut v = Vec::new();
                while let Some(x) = seq.next_element()? {
                    v.push(x);
                }
                Ok(OneOrMany(v))
            }
            fn visit_map<A: MapAccess<'de>>(self, map: A) -> Result<Self::Value, A::Error> {
                let one = T::deserialize(de::value::MapAccessDeserializer::new(map))?;
                Ok(OneOrMany(alloc::vec![one]))
            }
            fn visit_unit<E: de::Error>(self) -> Result<Self::Value, E> {
                Ok(OneOrMany(Vec::new()))
            }
            fn visit_none<E: de::Error>(self) -> Result<Self::Value, E> {
                Ok(OneOrMany(Vec::new()))
            }
            fn visit_some<D2: Deserializer<'de>>(self, d: D2) -> Result<Self::Value, D2::Error> {
                d.deserialize_any(self)
            }
        }
        d.deserialize_any(V(PhantomData))
    }
}

/// A scalar the CTA may send as string, number, bool or null.
#[derive(Debug, Default, Clone)]
pub(crate) struct Loose(pub Option<String>);

impl Loose {
    pub fn str(&self) -> &str {
        self.0.as_deref().unwrap_or("").trim()
    }
    pub fn flag(&self) -> bool {
        matches!(self.str(), "1" | "true" | "True")
    }
    pub fn u32(&self) -> Option<u32> {
        self.str().parse().ok()
    }
    pub fn f32(&self) -> Option<f32> {
        self.str().parse().ok()
    }
    pub fn time(&self) -> Option<CtaTime> {
        CtaTime::parse(self.str())
    }
    pub fn string(&self) -> String {
        self.str().to_string()
    }
}

impl<'de> Deserialize<'de> for Loose {
    fn deserialize<D: Deserializer<'de>>(d: D) -> Result<Self, D::Error> {
        struct V;
        impl<'de> Visitor<'de> for V {
            type Value = Loose;
            fn expecting(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
                f.write_str("a string, number, boolean or null")
            }
            fn visit_str<E: de::Error>(self, v: &str) -> Result<Loose, E> {
                Ok(Loose(Some(v.to_string())))
            }
            fn visit_string<E: de::Error>(self, v: String) -> Result<Loose, E> {
                Ok(Loose(Some(v)))
            }
            fn visit_u64<E: de::Error>(self, v: u64) -> Result<Loose, E> {
                Ok(Loose(Some(v.to_string())))
            }
            fn visit_i64<E: de::Error>(self, v: i64) -> Result<Loose, E> {
                Ok(Loose(Some(v.to_string())))
            }
            fn visit_f64<E: de::Error>(self, v: f64) -> Result<Loose, E> {
                Ok(Loose(Some(v.to_string())))
            }
            fn visit_bool<E: de::Error>(self, v: bool) -> Result<Loose, E> {
                Ok(Loose(Some(if v { "1" } else { "0" }.to_string())))
            }
            fn visit_unit<E: de::Error>(self) -> Result<Loose, E> {
                Ok(Loose(None))
            }
            fn visit_none<E: de::Error>(self) -> Result<Loose, E> {
                Ok(Loose(None))
            }
            fn visit_some<D2: Deserializer<'de>>(self, d: D2) -> Result<Loose, D2::Error> {
                d.deserialize_any(self)
            }
            // Some CTA text fields are wrapped as {"#cdata-section": "..."}.
            fn visit_map<A: MapAccess<'de>>(self, mut map: A) -> Result<Loose, A::Error> {
                let mut out = None;
                while let Some((k, v)) = map.next_entry::<String, Loose>()? {
                    if k == "#cdata-section" {
                        out = v.0;
                    }
                }
                Ok(Loose(out))
            }
        }
        d.deserialize_any(V)
    }
}

/// Parse JSON into `T`, mapping syntax/shape errors to `Malformed`.
pub(crate) fn json<'a, T: Deserialize<'a>>(body: &'a [u8]) -> Result<T, ErrorClass> {
    serde_json::from_slice(body).map_err(|_| ErrorClass::Malformed)
}

/// Check a CTA error code: "0" (or absent) is success.
pub(crate) fn check_err_code(code: &Loose) -> Result<(), ErrorClass> {
    match code.str() {
        "" | "0" => Ok(()),
        s => match s.parse::<u16>() {
            Ok(n) => Err(ErrorClass::Cta(n)),
            Err(_) => Err(ErrorClass::Malformed),
        },
    }
}
