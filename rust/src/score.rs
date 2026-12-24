//! The score of a run (D-027), and the other goals (D-033). The three numbers of the score come
//! from the factory file.

use crate::factory::MINUTES_PER_DAY;

#[cfg_attr(feature = "python", derive(pyo3::FromPyObject), pyo3(from_item_all))]
pub struct ScoreRules {
    /// Points for a rush order; any other order counts 1.
    pub rush_order_counts: u64,
    /// The share of its points that a late order can still win at most: 0.5 is half.
    pub late_order_wins: f64,
    /// That share melts away evenly until this many hours late, then it is 0.
    pub hours_late_to_win_nothing: u64,
}

/// How one order ended.
pub struct Outcome {
    pub rush: bool,
    /// Never for a refused order.
    pub finished: bool,
    pub minutes_late: u64,
}

impl Outcome {
    /// The only place that says what "on time" means: the score, the reports and the
    /// comparisons all ask here.
    pub fn on_time(&self) -> bool {
        self.finished && self.minutes_late == 0
    }
}

impl ScoreRules {
    pub fn points(&self, rush: bool) -> u64 {
        if rush { self.rush_order_counts } else { 1 }
    }
}

/// How long the factory has been open, from the first morning of the run until `minute`.
pub fn open_minutes_until(minute: u64, open_each_day: u64) -> u64 {
    let today = (minute % MINUTES_PER_DAY).min(open_each_day);
    minute / MINUTES_PER_DAY * open_each_day + today
}

/// How long the factory was open between two moments. Due at 23:50 and done at 08:10 the next day
/// is 20 minutes late: the night doesn't count.
pub fn open_minutes_between(from: u64, to: u64, open_each_day: u64) -> u64 {
    let open_until = |minute| open_minutes_until(minute, open_each_day);
    // `saturating_sub` stops at 0 instead of going below: early is not late.
    open_until(to).saturating_sub(open_until(from))
}

/// A run in a few numbers.
pub struct Summary {
    pub score: f64,
    /// Share of the accepted orders. Always said together with `refused`.
    pub on_time: f64,
    /// How long an accepted order was in the factory, on average, in hours that it was open.
    pub hours_in_factory: f64,
    pub colour_changes: usize,
    /// In the currency of the factory file (D-045), of a run that is over: see `Simulation::profit`.
    /// `None` if it has no money.
    pub profit: Option<f64>,
    pub refused: usize,
}

/// Points won out of 100 possible ones, or `None` without any order.
pub fn score(rules: &ScoreRules, outcomes: &[Outcome]) -> Option<f64> {
    let melts_over = rules.hours_late_to_win_nothing * 60;
    // Whole numbers until the last lines: adding decimals gives a slightly different sum in
    // another order, and the score must not depend on the order of the file.
    let mut possible = 0;
    let mut on_time = 0;
    let mut late = 0; // points x minutes that were left before winning nothing
    for outcome in outcomes {
        let points = rules.points(outcome.rush);
        possible += points;
        if outcome.on_time() {
            on_time += points;
        } else if outcome.finished {
            // One that is not finished wins nothing, even if it is not due yet.
            late += points * melts_over.saturating_sub(outcome.minutes_late);
        }
    }
    if possible == 0 {
        return None;
    }
    let won = on_time as f64 + rules.late_order_wins * late as f64 / melts_over as f64;
    Some(100.0 * won / possible as f64)
}
