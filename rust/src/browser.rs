//! What a web page sees. No rules here, only the passage.

use crate::durations;
use crate::network::{Network, Priorities};
use wasm_bindgen::prelude::*;

// `#[wasm_bindgen]` asks for the JavaScript that connects the function to the page.
// JavaScript calls it `minutesForJob`, as is usual there.
#[wasm_bindgen(js_name = minutesForJob)]
pub fn minutes_for_job(base_minutes: f64, speed: f64) -> Result<u32, JsError> {
    // An `Err(message)` from the rule becomes a JavaScript Error.
    durations::minutes_for_job(base_minutes, speed).map_err(|message| JsError::new(&message))
}

/// The score the network gives each option of one choice, see `Network::scores`. JavaScript gives
/// and gets each list as a `Float32Array`.
#[wasm_bindgen(js_name = networkScores)]
pub fn network_scores(
    numbers: &[f32],
    quick_orders: f32,
    save_paint: f32,
    are_repairs: bool,
    facts: &[f32],
) -> Result<Vec<f32>, JsError> {
    let priorities = Priorities {
        quick_orders,
        save_paint,
    };
    let network = Network::new(numbers, &priorities).map_err(|message| JsError::new(&message))?;
    Ok(network.scores(are_repairs, facts))
}
