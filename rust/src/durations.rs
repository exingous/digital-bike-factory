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
    ExactSpeed::new(speed)
        .and_then(|speed| divide_rounding_up(base_minutes as u128, speed))
        .ok_or_else(|| format!("speed {speed} is too extreme to give exact minutes"))
}

/// A speed as it is written, in whole numbers only: 1.2 is 12 / 10. Decimal arithmetic can be
/// off by a hair: 21 / 0.7 gives 30.000000000000004, which would round up to 31.
#[derive(Clone, Copy)]
pub struct ExactSpeed {
    digits: u128,
    scale: u128,
}

impl ExactSpeed {
    pub const ONE: ExactSpeed = ExactSpeed {
        digits: 1,
        scale: 1,
    };

    /// The answer is an `Option`: `Some(speed)`, or `None` if a number gets too big. Each `?`
    /// means "if this failed, stop here and answer None".
    pub fn new(speed: f64) -> Option<ExactSpeed> {
        let written = speed.to_string();
        let (whole, decimals) = written.split_once('.').unwrap_or((&written, ""));
        let digits = format!("{whole}{decimals}").parse().ok()?;
        let scale = 10_u128.checked_pow(decimals.len() as u32)?;
        Some(ExactSpeed { digits, scale })
    }
}

/// `base / speed`: 30 / 1.2 is 30 x 10 / 12.
pub fn divide_rounding_up(base: u128, speed: ExactSpeed) -> Option<u32> {
    let minutes = base.checked_mul(speed.scale)?.div_ceil(speed.digits);
    u32::try_from(minutes).ok()
}

/// The rest of a stopped job, for another worker: `minutes_left` at the speed `before` is
/// `minutes_left x before / after` at the speed `after`, rounded up. At the same speed that is
/// exactly `minutes_left`.
pub fn minutes_for_rest(minutes_left: u64, before: ExactSpeed, after: ExactSpeed) -> u64 {
    let work = u128::from(minutes_left) * before.digits * after.scale;
    work.div_ceil(before.scale * after.digits) as u64
}

/// The same where the rest is done in another kind of job (D-063): `minutes_left` were left of one
/// that takes `of` minutes at speed 1.0, and there all of it takes `all`. So half left is half.
pub fn minutes_for_share(
    minutes_left: u64,
    before: ExactSpeed,
    of: u64,
    after: ExactSpeed,
    all: u64,
) -> u64 {
    let work = u128::from(minutes_left) * before.digits * after.scale * u128::from(all);
    work.div_ceil(before.scale * after.digits * u128::from(of)) as u64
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
