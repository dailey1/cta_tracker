//! Command-line options.
use std::net::{IpAddr, Ipv4Addr, SocketAddr};
use std::path::PathBuf;

#[derive(Debug, Clone, PartialEq)]
pub struct Options {
    pub bind: IpAddr,
    pub port: u16,
    pub key_file: PathBuf,
    /// Hostnames (besides IPs and `localhost`) the page may be opened by,
    /// e.g. `trainpi.local` on the LAN.
    pub allow_hosts: Vec<String>,
}

impl Default for Options {
    fn default() -> Self {
        Options { bind: IpAddr::V4(Ipv4Addr::LOCALHOST), port: 8080, key_file: PathBuf::from("api.key"), allow_hosts: Vec::new() }
    }
}

impl Options {
    pub fn addr(&self) -> SocketAddr {
        SocketAddr::new(self.bind, self.port)
    }

    /// Parse `--bind ADDR --port N --key-file PATH --allow-host NAME` (all
    /// optional; `--allow-host` may repeat).
    pub fn parse<I: IntoIterator<Item = String>>(args: I) -> Result<Options, String> {
        let mut o = Options::default();
        let mut it = args.into_iter();
        while let Some(a) = it.next() {
            let mut val = |name: &str| it.next().ok_or_else(|| format!("{name} needs a value"));
            match a.as_str() {
                "--bind" => o.bind = val("--bind")?.parse().map_err(|_| "--bind must be an IP address".to_string())?,
                "--port" => o.port = val("--port")?.parse().map_err(|_| "--port must be a number".to_string())?,
                "--key-file" => o.key_file = PathBuf::from(val("--key-file")?),
                "--allow-host" => o.allow_hosts.push(val("--allow-host")?),
                "-h" | "--help" => return Err(USAGE.to_string()),
                other => return Err(format!("unknown option {other}\n{USAGE}")),
            }
        }
        Ok(o)
    }
}

pub const USAGE: &str = "usage: cta-app [--bind 127.0.0.1] [--port 8080] [--key-file api.key] [--allow-host NAME]...";
