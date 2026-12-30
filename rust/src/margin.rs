//! The margin of error of a difference, and when it is a tie. All ask here: `bikefactory compare` and
//! `judge`, the advice about machines, the what-ifs, what an absence costs, and the website.
//!
//! Two methods, or a factory with and without a change, play the same runs. Then the runs are subtracted one
//! by one: a hard week is hard for both, and that cancels out. What is left to doubt is how much the gap
//! itself changes from one run to the next. The long-run difference is within average ± margin, 95 times out
//! of 100.

/// Where 97.5% of a bell curve lie below: 2.5% are left out on each side.
const Z: f64 = 1.959963984540054;

/// How many standard errors make a 95% margin: 1.96 for endlessly many runs, 2.09 for 20. This is Student's
/// t: the fewer runs, the less their spread says, and the wider the margin. The usual series for it is exact
/// to 0.001 from 20 runs up, and 0.02 too narrow at 8.
fn margins_wide(runs: usize) -> f64 {
    let free = runs as f64 - 1.0;
    let (cubed, fifth) = (Z * Z * Z, Z * Z * Z * Z * Z);
    let second = (cubed + Z) / (4.0 * free);
    let third = (5.0 * fifth + 16.0 * cubed + 3.0 * Z) / (96.0 * free * free);
    Z + second + third
}

/// How far the average of these typically is from that of endlessly many: spread / √how many.
fn error(numbers: &[f64]) -> f64 {
    let how_many = numbers.len() as f64;
    let average = numbers.iter().sum::<f64>() / how_many;
    let squares = numbers.iter().map(|n| (n - average) * (n - average));
    (squares.sum::<f64>() / (how_many - 1.0) / how_many).sqrt()
}

/// The margin of the average of these gaps, one for each run.
pub fn of(gaps: &[f64]) -> f64 {
    margins_wide(gaps.len()) * error(gaps)
}

/// Student's t for a margin of 95%, by how many trainings there are of each method: 2 to 10 (D-037: 2.26 for
/// 10, 4.30 for 3).
const OF_TRAININGS: [f64; 9] = [12.71, 4.30, 3.18, 2.78, 2.57, 2.45, 2.36, 2.31, 2.26];

/// The margin for the average of several trainings (D-037): a next training could end better or worse, so it
/// covers that luck too. `gaps`: one for each run, of the averages. `mine` and `theirs`: the average of each
/// training. A method without several trainings, like the expert rule, comes as a single one.
pub fn of_trainings(gaps: &[f64], mine: &[f64], theirs: &[f64]) -> Result<f64, String> {
    let several: Vec<&[f64]> = [mine, theirs]
        .into_iter()
        .filter(|all| all.len() != 1)
        .collect();
    let trainings = several.first().map_or(1, |all| all.len());
    let t = match trainings {
        1 => Some(0.0),
        // `checked_sub`: nothing for 0, which is no number of trainings.
        _ => trainings
            .checked_sub(2)
            .and_then(|place| OF_TRAININGS.get(place).copied()),
    };
    let t = t.filter(|_| several.iter().all(|all| all.len() == trainings));
    let Some(t) = t else {
        return Err(
            "the margin of D-037 is for as many trainings of the one method as of the other, \
             2 to 10, or for a single one"
                .into(),
        );
    };
    let of_the_trainings = several
        .iter()
        .fold(0.0_f64, |sum, all| sum.hypot(error(all)));
    // 1.96, as D-037 fixed it before the results.
    Ok((1.96 * error(gaps)).hypot(t * of_the_trainings))
}

/// How many trainings there are a margin for: the first and the last.
pub const TRAININGS: (usize, usize) = (2, OF_TRAININGS.len() + 1);

/// What may be said of a difference: a gap within the margin could be luck. A tie is a tie.
pub fn verdict(average: f64, margin: f64) -> &'static str {
    if average.abs() <= margin {
        "tie"
    } else if average > 0.0 {
        "better"
    } else {
        "worse"
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    /// Student's t from a printed table: 2.093 for 20 runs, 1.968 for 300.
    #[test]
    fn a_difference_is_a_tie_until_it_is_larger_than_its_margin() {
        assert!((margins_wide(20) - 2.093).abs() < 0.001);
        assert!((margins_wide(300) - 1.968).abs() < 0.001);
        // Gaps of 1 and 3: the average is 2, its error is 1, and 2 runs say almost nothing.
        assert!(of(&[1.0, 3.0]) > 2.0);
        assert_eq!(
            [verdict(2.0, 2.0), verdict(3.0, 2.0), verdict(-3.0, 2.0)],
            ["tie", "better", "worse"]
        );
    }
}
