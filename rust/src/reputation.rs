//! Late orders cost reputation, and with it future orders (D-066).
//!
//! The reputation goes from 0 to 100 points, and changes once a week: on Monday morning, before
//! anybody orders. Each order has a number too, drawn before the run. It only comes if the reputation
//! is at least that high, so with 95 points 95% of the orders come. Every method meets the same orders
//! with the same numbers, and loses only those that it deserves to lose.

use crate::factory::{Factory, MINUTES_PER_DAY, Order};
use crate::floor::{Bike, BikeState, Floor};
use crate::made_up::WORKING_DAYS;
use crate::money::MoneyNumbers;
use crate::score::{Outcome, open_minutes_between};
use crate::seasons::USUAL;

pub const MINUTES_PER_WEEK: u64 = WORKING_DAYS * MINUTES_PER_DAY;
/// Then every customer orders.
pub const BEST: f64 = 100.0;

/// What anybody in the factory can count about this week, for whoever chooses. All 0 without the rule.
#[derive(Clone, Copy, Default)]
pub struct ThisWeek {
    /// Points below the best, since Monday morning.
    pub lost: f64,
    /// Bikes that were due this week and are late, out by now or not: share of the bikes of a usual week.
    pub late: f64,
    /// Due this week, not out yet and still in time: the same share.
    pub open: f64,
}

impl ThisWeek {
    /// `runs`: all unfinished bikes, in runs of equal ones, see `Floor::equal_runs`.
    pub fn count<'a>(
        factory: &Factory,
        floor: &Floor,
        runs: impl Iterator<Item = &'a [usize]>,
    ) -> ThisWeek {
        let Some(rules) = &factory.numbers.reputation else {
            return ThisWeek::default();
        };
        let (mut late, mut open) = (floor.out_late_this_week, 0_u64);
        let usual_week = rules.usual_week(floor.usual_week_percent());
        // Equal bikes are due at the same time.
        for equal in runs {
            let bike = &floor.bikes[equal[0]];
            if is_due_this_week(floor, bike) {
                let is_late = is_late(bike, floor.now, factory.numbers.open_minutes);
                *(if is_late { &mut late } else { &mut open }) += equal.len() as u64;
            }
        }
        ThisWeek {
            lost: BEST - floor.reputation,
            late: late as f64 / usual_week,
            open: open as f64 / usual_week,
        }
    }
}

/// Does this bike count for the reputation in the week that is going on?
pub fn is_due_this_week(floor: &Floor, bike: &Bike) -> bool {
    week_of(bike.order.deadline) == week_of(floor.now)
}

/// Out at this minute, or still in the factory then: is it late? The night doesn't count.
pub fn is_late(bike: &Bike, minute: u64, open_each_day: u64) -> bool {
    open_minutes_between(bike.order.deadline, minute, open_each_day) > 0
}

/// The part of the factory file about reputation, in points.
#[derive(Clone)]
#[cfg_attr(feature = "python", derive(pyo3::FromPyObject), pyo3(from_item_all))]
pub struct ReputationRules {
    pub starts_at: f64,
    /// After a week with as many late bikes as a usual week has bikes. Each late bike takes off the
    /// same part of this, however many were due: else being late is cheap in a week with many.
    pub falls_if_all_are_late: f64,
    /// After a week in which none was late.
    pub rises_if_none_is_late: f64,
    /// That are ordered with the best reputation.
    pub bikes_per_day: u64,
}

/// What is different in a long run (D-077, `long_run.rs`).
#[derive(Clone, Copy)]
pub struct LongRun<'a> {
    /// Its last closing. A bike that is not due before it is not late.
    pub closes: u64,
    /// What each of its weeks brings, see `Floor::season`.
    pub seasons_of_weeks: &'a [u64],
}

/// One week, as the report shows it.
pub struct Week {
    /// On Monday morning. It decides which orders of this week come.
    pub reputation: f64,
    /// So many bikes should have been out by a moment of this week, and so many of them were not.
    pub due: u64,
    /// The places of those in the day file.
    pub late: Vec<usize>,
    /// The bikes that were ordered. `None` after the last week that brings orders.
    pub ordered: Option<u64>,
    /// The bikes of the customers who went somewhere else. After the last week that brings orders: so
    /// many as would be missing in a usual week.
    pub stayed_away: f64,
    /// What those bikes would have left, in cents.
    pub lost: u64,
}

impl ReputationRules {
    /// The reputation on the Monday after a week with so many late bikes, when it was `before` on the
    /// Monday of that week. `level`: what a usual week was then, see `Floor::usual_week_percent`.
    pub fn after(&self, before: f64, late: u64, level: u64) -> f64 {
        if late == 0 {
            (before + self.rises_if_none_is_late).min(BEST)
        } else {
            let falls = self.falls_if_all_are_late * late as f64 / self.usual_week(level);
            (before - falls).max(0.0)
        }
    }

    /// What one late bike takes off in a run of some weeks, in points.
    pub fn costs_a_late_bike(&self) -> f64 {
        self.falls_if_all_are_late / self.usual_week(USUAL)
    }

    /// How many bikes a week brings with the best reputation, at this level in percent of
    /// `bikes_per_day`.
    fn usual_week(&self, level: u64) -> f64 {
        (WORKING_DAYS * self.bikes_per_day * level) as f64 / USUAL as f64
    }

    /// Every week of a run that is over, and more of them until every bike was due and the reputation
    /// is back at its best. The first `with_orders` weeks bring orders.
    ///
    /// A long run is over with its last week of orders, so no week after that is listed, and no
    /// customers are taken off for it: what a bad reputation costs is in the sales of its weeks. Else
    /// the last weeks, which nobody can know to be the last, would count for far more than the others.
    pub fn weeks(
        &self,
        bikes: &[&Bike],
        with_orders: u64,
        long: Option<LongRun>,
        money: &MoneyNumbers,
        open_each_day: u64,
    ) -> Vec<Week> {
        let due_until = long.map_or(u64::MAX, |long| long.closes);
        // Sorted by week once: looking through all bikes for each week takes long in a long run.
        let due_by_then = bikes.iter().copied();
        let due_by_then = due_by_then.filter(|bike| bike.order.deadline < due_until);
        let due_in_week = by_week(due_by_then, |order| order.deadline);
        let ordered_in_week = by_week(bikes.iter().copied(), |order| order.release);
        let last_due = (due_in_week.len() as u64).checked_sub(1);
        let mut weeks = Vec::new();
        let mut reputation = self.starts_at;
        for week in 0.. {
            let is_back = Some(week) > last_due && reputation >= BEST;
            if week >= with_orders && (long.is_some() || is_back) {
                break;
            }
            let (due, late) = due_in(week, of(&due_in_week, week), open_each_day);
            let is_with_orders = week < with_orders;
            let (gone, ordered): (Vec<&Bike>, Vec<&Bike>) =
                of(&ordered_in_week, week).partition(|bike| bike.state == BikeState::NeverCame);
            let stayed_away = if is_with_orders {
                gone.len() as f64
            } else {
                self.usual_week(USUAL) * (BEST - reputation) / BEST
            };
            let seasons = long.map(|long| long.seasons_of_weeks);
            let level = seasons.and_then(|seasons| seasons.get(week as usize).copied());
            let next = self.after(reputation, late.len() as u64, level.unwrap_or(USUAL));
            weeks.push(Week {
                reputation,
                due,
                late,
                ordered: is_with_orders.then_some(ordered.len() as u64),
                stayed_away,
                lost: (stayed_away * a_bike_leaves(money)).round() as u64,
            });
            reputation = next;
        }
        weeks
    }
}

/// Of one of the weeks of `by_week`, also of one after the last.
fn of<'w, 'a>(weeks: &'w [Vec<&'a Bike>], week: u64) -> impl Iterator<Item = &'a Bike> + 'w {
    let bikes = weeks.get(week as usize);
    bikes.into_iter().flatten().copied()
}

/// The bikes of each week, by a moment of their order. The last list is of the last week that has one.
fn by_week<'a>(
    bikes: impl Iterator<Item = &'a Bike>,
    moment: impl Fn(&Order) -> u64,
) -> Vec<Vec<&'a Bike>> {
    let mut weeks: Vec<Vec<&Bike>> = Vec::new();
    for bike in bikes {
        let week = week_of(moment(&bike.order)) as usize;
        weeks.resize_with(weeks.len().max(week + 1), Vec::new);
        weeks[week].push(bike);
    }
    weeks
}

/// How many bikes were due in this week, which is over, and the places in the day file of those that were
/// late. An order that never came was never due.
pub fn due_in<'a>(
    week: u64,
    bikes: impl Iterator<Item = &'a Bike>,
    open_each_day: u64,
) -> (u64, Vec<usize>) {
    let is_due =
        |bike: &&Bike| week_of(bike.order.deadline) == week && bike.state != BikeState::NeverCame;
    let (mut due, mut late) = (0, Vec::new());
    for bike in bikes.filter(is_due) {
        due += 1;
        if !was_on_time(bike, open_each_day) {
            late.push(bike.number);
        }
    }
    (due, late)
}

/// What an average bike leaves after its material, in cents. Each model is ordered as often as the
/// others: see `made_up.rs`.
pub fn a_bike_leaves(money: &MoneyNumbers) -> f64 {
    let sum = |amounts: &[u64]| amounts.iter().sum::<u64>() as f64;
    let left = sum(&money.prices) - sum(&money.materials);
    left.max(0.0) / money.prices.len() as f64
}

/// 0 is the first one of the run.
fn week_of(minute: u64) -> u64 {
    minute / MINUTES_PER_WEEK
}

fn was_on_time(bike: &Bike, open_each_day: u64) -> bool {
    let BikeState::Finished { minute } = bike.state else {
        return false;
    };
    let outcome = Outcome {
        rush: bike.order.rush,
        finished: true,
        minutes_late: open_minutes_between(bike.order.deadline, minute, open_each_day),
    };
    outcome.on_time()
}
