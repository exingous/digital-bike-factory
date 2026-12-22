//! How long a job takes.

/// Whole minutes for a job: base minutes / worker speed, rounded up (D-009).
///
/// The answer is a `Result`: either `Ok(minutes)` or `Err(message)`. Rust has no
/// exceptions, and the caller cannot forget the error case.
///
/// `base_minutes` is a decimal number (`f64`) on purpose. JavaScript has no whole numbers:
/// if we asked for one, the browser would silently turn -5 into 4294967291 and 2.5 into 2.
pub fn minutes_for_job(base_minutes: f64, speed: f64) -> Result<u32, String> {
    let is_whole = base_minutes.fract() == 0.0;
    if !is_whole || base_minutes < 1.0 || base_minutes > f64::from(u32::MAX) {
        return Err(format!(
            "base minutes must be a whole number from 1 up, got {base_minutes}"
        ));
    }
    if !speed.is_finite() || speed <= 0.0 {
        return Err(format!("speed must be a number above 0, got {speed}"));
    }
    divide_rounding_up(base_minutes as u128, speed)
        .ok_or_else(|| format!("speed {speed} is too extreme to give exact minutes"))
}

/// `base / speed` in whole numbers only, because decimal arithmetic can be off by a hair:
/// 21 / 0.7 gives 30.000000000000004, which would round up to 31.
///
/// The speed is taken as it is written: 1.2 is 12 / 10, so 30 / 1.2 is 30 x 10 / 12.
///
/// The answer is an `Option`: `Some(minutes)`, or `None` if a number gets too big. Each `?`
/// means "if this failed, stop here and answer None".
fn divide_rounding_up(base: u128, speed: f64) -> Option<u32> {
    let written = speed.to_string();
    let (whole, decimals) = written.split_once('.').unwrap_or((&written, ""));
    let digits: u128 = format!("{whole}{decimals}").parse().ok()?;
    let scale = 10_u128.checked_pow(decimals.len() as u32)?;
    let minutes = base.checked_mul(scale)?.div_ceil(digits);
    u32::try_from(minutes).ok()
}

// Only compiled by `cargo test`.
#[cfg(test)]
mod tests {
    use super::minutes_for_job;

    #[test]
    fn a_job_takes_base_time_over_speed_rounded_up() {
        assert_eq!(minutes_for_job(30.0, 1.2), Ok(25)); // exactly 25
        assert_eq!(minutes_for_job(21.0, 0.7), Ok(30)); // exactly 30
        assert_eq!(minutes_for_job(20.0, 1.2), Ok(17)); // 16.67
        assert_eq!(minutes_for_job(35.0, 0.8), Ok(44)); // 43.75
    }
}
