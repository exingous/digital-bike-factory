//! The expert rule: ATCS, "apparent tardiness cost with setups", from the literature. It gives
//! marks to every possible job and starts the one with the most.
//!
//! 1. Rush bikes and short jobs earn more.
//! 2. A bike that must move now to be on time comes first, one with time to spare can wait, and
//!    one that is already too late lets the others pass.
//! 3. A fast worker earns more, and a change of colour costs.
//!
//! The textbook multiplies its parts and knows nothing of workers. Here they are added up, as
//! logarithms: that gives the same order, and marks that can be shown.

use crate::choices::Trio;
use crate::factory::Factory;
use crate::facts::work_left;
use crate::floor::{Bike, Floor};
use crate::score::open_minutes_until;

/// How much each thing counts, in marks. Found by `bikefactory tune`, in `data/expert-rule.json`.
#[cfg_attr(feature = "python", derive(pyo3::FromPyObject), pyo3(from_item_all))]
pub struct ExpertSettings {
    /// Bikes wait between steps: the work left takes this many times its base minutes.
    pub work_takes_times: f64,
    /// Lost each time the job is about 2.7 times longer (one step of the natural logarithm).
    pub long_job_costs: f64,
    /// Lost for each opening hour that the bike can still wait and be on time.
    pub hour_to_spare_costs: f64,
    /// Won by a bike that has no time to spare, but can still be on time.
    pub must_go_now_wins: f64,
    /// Lost by a bike that a worker of speed 1.0 cannot finish on time any more, and once more if
    /// it would then win no point. Faster workers still save a few of these bikes.
    pub too_late_costs: f64,
    /// Lost for each minute of changing the colour.
    pub paint_change_minute_costs: f64,
    /// Won for each 0.1 of the worker's speed at this step.
    pub speed_wins: f64,
}

/// The place of the job with the most marks. Of equal ones, the bike that arrived first, then
/// the worker and the machine that come first in the factory file.
pub fn choose_job(
    settings: &ExpertSettings,
    factory: &Factory,
    floor: &Floor,
    trios: &[Trio],
) -> usize {
    let names = |trio: &Trio| (trio.bike, trio.worker, trio.machine);
    let mut best = 0;
    let mut most = f64::NEG_INFINITY; // so that the first trio beats it
    // Many trios in a row are about the same bike: its marks are worked out once.
    let mut bike = usize::MAX;
    let mut for_the_bike = 0.0;
    for (place, trio) in trios.iter().enumerate() {
        if trio.bike != bike {
            bike = trio.bike;
            for_the_bike = marks_of_bike(settings, factory, floor, &floor.bikes[bike]);
        }
        let marks = for_the_bike + marks_of_worker_and_machine(settings, factory, trio);
        if marks > most || (marks == most && names(trio) < names(&trios[best])) {
            best = place;
            most = marks;
        }
    }
    best
}

/// Points and length of the job, and how pressing it is.
fn marks_of_bike(settings: &ExpertSettings, factory: &Factory, floor: &Floor, bike: &Bike) -> f64 {
    let Some(work) = work_left(factory, bike) else {
        return 0.0; // cannot happen: a bike in a trio waits
    };
    let numbers = &factory.numbers;
    let points = numbers.score.points(bike.order.rush) as f64;
    // Opening minutes, below 0 after the deadline: the night doesn't count, like in the score.
    let open_until = |minute| open_minutes_until(minute, numbers.open_minutes) as f64;
    let time_left = open_until(bike.order.deadline) - open_until(floor.now);
    let to_spare = time_left - settings.work_takes_times * work.in_all;
    // Without any waiting, at speed 1.0. A few faster workers can still do better.
    let late_at_speed_1 = work.in_all - time_left;

    let pressing = if late_at_speed_1 >= (numbers.score.hours_late_to_win_nothing * 60) as f64 {
        -2.0 * settings.too_late_costs
    } else if late_at_speed_1 > 0.0 {
        -settings.too_late_costs
    } else if to_spare <= 0.0 {
        settings.must_go_now_wins
    } else {
        -settings.hour_to_spare_costs * to_spare / 60.0
    };
    // `ln` is the natural logarithm. A job never has 0 minutes left, whose logarithm is not a
    // number to count with.
    points.ln() - settings.long_job_costs * work.here.ln() + pressing
}

fn marks_of_worker_and_machine(settings: &ExpertSettings, factory: &Factory, trio: &Trio) -> f64 {
    let step = factory.numbers.machine_steps[trio.machine];
    let speed = factory.numbers.workers[trio.worker].speeds[step].unwrap_or(0.0);
    settings.speed_wins * 10.0 * speed
        - settings.paint_change_minute_costs * trio.paint_change_minutes as f64
}
