//! What a web page sees. No rules here, only the passage.

use crate::durations;
use wasm_bindgen::prelude::*;

// `#[wasm_bindgen]` asks for the JavaScript that connects the function to the page.
// JavaScript calls it `minutesForJob`, as is usual there.
#[wasm_bindgen(js_name = minutesForJob)]
pub fn minutes_for_job(base_minutes: f64, speed: f64) -> Result<u32, JsError> {
    // An `Err(message)` from the rule becomes a JavaScript Error.
    durations::minutes_for_job(base_minutes, speed).map_err(|message| JsError::new(&message))
}
