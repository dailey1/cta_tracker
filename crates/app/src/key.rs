//! The CTA API key. Read at runtime from a file; never printed, logged,
//! serialized or sent to the browser.
use std::fmt;
use std::path::Path;

/// The key. `Debug`/`Display` are redacted and there is no `Serialize`.
#[derive(Clone)]
pub struct ApiKey(String);

impl ApiKey {
    /// For the transport only, at the moment a request is built.
    pub(crate) fn expose(&self) -> &str {
        &self.0
    }

    /// Build from a string (tests use `FAKE_KEY_DO_NOT_USE`).
    pub fn from_string(s: String) -> Result<ApiKey, KeyError> {
        let s = s.trim().to_string();
        if s.is_empty() {
            return Err(KeyError::Empty);
        }
        if s.chars().any(|c| c.is_whitespace() || c.is_control()) {
            return Err(KeyError::Invalid);
        }
        Ok(ApiKey(s))
    }

    /// Load from `path` (normally `api.key` in the working directory).
    pub fn load(path: &Path) -> Result<ApiKey, KeyError> {
        match std::fs::read_to_string(path) {
            Ok(s) => ApiKey::from_string(s),
            Err(e) if e.kind() == std::io::ErrorKind::NotFound => Err(KeyError::Missing),
            Err(_) => Err(KeyError::Unreadable),
        }
    }
}

impl fmt::Debug for ApiKey {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str("ApiKey(<redacted>)")
    }
}

impl fmt::Display for ApiKey {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str("<redacted>")
    }
}

/// Why the key couldn't be loaded. Messages never include file contents.
#[derive(Debug, PartialEq, Eq)]
pub enum KeyError {
    Missing,
    Unreadable,
    Empty,
    Invalid,
}

impl fmt::Display for KeyError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str(match self {
            KeyError::Missing => "API key file not found",
            KeyError::Unreadable => "API key file could not be read",
            KeyError::Empty => "API key file is empty",
            KeyError::Invalid => "API key file must contain only the key, on one line",
        })
    }
}

impl std::error::Error for KeyError {}
