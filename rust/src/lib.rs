//! The part of the factory that runs both in Python and in the browser (D-020).
//!
//! The rules are in plain Rust files such as `durations.rs`. `python.rs` and `browser.rs`
//! only pass numbers in and answers out: no rule is ever written there.

pub mod durations;

// `cfg` leaves a file out of the build unless its feature (see Cargo.toml) is switched on.
#[cfg(feature = "browser")]
mod browser;
#[cfg(feature = "python")]
mod python;
