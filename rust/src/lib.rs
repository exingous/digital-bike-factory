//! The part of the factory that runs both in Python and in the browser (D-020).
//!
//! The rules are in plain Rust files such as `durations.rs` and `simulator.rs`. `python.rs`
//! and `browser.rs` only pass numbers in and answers out: no rule is ever written there.

pub mod absence;
pub mod accounts;
pub mod advice;
pub mod beside;
pub mod buying;
pub mod call_in;
pub mod carts;
pub mod changes;
pub mod check;
pub mod choices;
pub mod conversion;
pub mod counted;
pub mod csv;
pub mod dates;
pub mod director;
pub mod director_opening;
pub mod durations;
pub mod edit;
pub mod expert;
pub mod express;
pub mod factory;
pub mod facts;
pub mod fingerprint;
pub mod floor;
pub mod format;
pub mod genetic;
pub mod hall;
pub mod hiring;
pub mod illness;
pub mod large;
pub mod lately;
pub mod later;
pub mod learned_speeds;
pub mod learning;
pub mod lessons;
pub mod long_run;
pub mod luck;
pub mod made_up;
pub mod map;
pub mod margin;
pub mod mechanics;
pub mod money;
pub mod needs;
pub mod network;
pub mod new_orders;
pub mod numbers;
pub mod open;
pub mod orders;
pub mod outlook;
pub mod past_jobs;
pub mod past_orders;
pub mod play_many;
pub mod published;
pub mod reputation;
pub mod rules;
pub mod score;
pub mod seasonal;
pub mod seasons;
pub mod simulator;
pub mod sooner;
pub mod stays;
pub mod stock;
pub mod surprises;
pub mod training;
pub mod training_file;
pub mod value;
pub mod waiting;
pub mod warehouse;
pub mod weeks;
pub mod weighted_sum;
pub mod what_if;
pub mod who_can;
pub mod why;
pub mod world;
pub mod years;

// `cfg` leaves a file out of the build unless its feature (see Cargo.toml) is switched on.
#[cfg(feature = "browser")]
mod browser;
#[cfg(feature = "browser")]
mod from_js;
#[cfg(feature = "python")]
mod python;
