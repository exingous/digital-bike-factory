//! Orders that never stop (D-077): a run of many weeks that ends on its last day, when the clock says so.
//!
//! - **Orders come until the end**, on every working day, also those that nobody could finish any more.
//!   How many, a curve says (`Curve`), and the season goes through the year (`seasons.rs`).
//! - **Nobody in the factory knows when it ends**, nor what the curve will do. Whoever chooses sees only
//!   what a day brings now, in `Floor::season`, and `NOBODY_KNOWS` where a short run has its end. So the
//!   first weeks of a run of 30 are the first weeks of a run of 20, choice for choice.
//! - **What is there on the last day** counts for what it is worth: see `money.rs`. No customers are
//!   taken off for the time after it, and a late bike costs its share of the week that the curve and
//!   the season bring: see `reputation.rs`.
//!
//! All of a week is drawn with luck of that week or in a row from the first one on, so a longer run begins
//! like a shorter one.

use crate::made_up::{Kind, LuckNumbers, MadeUpRun, Pool, WORKING_DAYS};
use crate::seasons::{Demand, USUAL};
use crate::world;

/// Three years.
pub const MOST_WEEKS: u64 = 156;
/// The most bikes a day that a curve can ask for: ten times the large factory.
const MOST_BIKES: u64 = 10_000;
/// In `Floor::orders_end` and `Floor::closes` of a long run: further away than anybody will ever get.
/// It is small enough to still count the opening minutes until then.
pub const NOBODY_KNOWS: u64 = u64::MAX / 4;

/// How many bikes a usual day brings: a few points (day, bikes), straight lines between them, and flat
/// before the first and after the last one. Days are working days, from 1.
#[derive(Debug)]
pub struct Curve(Vec<(u64, u64)>);

impl Curve {
    /// As many on every day.
    pub fn flat(bikes: u64) -> Curve {
        Curve(vec![(1, bikes)])
    }

    /// "day 1: 100, day 260: 150".
    pub fn read(text: &str) -> Result<Curve, String> {
        let mut points: Vec<(u64, u64)> = Vec::new();
        for said in text.split(',') {
            let said = said.trim();
            let wrong = || {
                format!(
                    "“{said}” is no point of a curve: write them like \"day 1: 100, day 260: 150\""
                )
            };
            let (day, bikes) = said.split_once(':').ok_or_else(wrong)?;
            let day = day.trim().strip_prefix("day ").ok_or_else(wrong)?;
            let day: u64 = day.trim().parse().map_err(|_| wrong())?;
            let bikes: u64 = bikes.trim().parse().map_err(|_| wrong())?;
            let after = points.last().map_or(0, |&(day, _)| day);
            if day <= after {
                return Err(format!(
                    "“{said}”: the days count from 1, and each point is later than the one before"
                ));
            }
            if !(1..=MOST_BIKES).contains(&bikes) {
                return Err(format!(
                    "“{said}”: a day brings from 1 to {MOST_BIKES} bikes"
                ));
            }
            points.push((day, bikes));
        }
        Ok(Curve(points))
    }

    /// On this day, to the nearest bike.
    pub fn on(&self, day: u64) -> u64 {
        let next = self.0.partition_point(|&(point, _)| point <= day);
        let Some(&(from, before)) = self.0.get(next.wrapping_sub(1)) else {
            return self.0[0].1; // before the first point
        };
        let Some(&(until, after)) = self.0.get(next) else {
            return before; // after the last one
        };
        let (way, all) = ((day - from) as i128, (until - from) as i128);
        let gone = (after as i128 - before as i128) * way;
        // Half a bike goes up.
        (before as i128 + (2 * gone + all).div_euclid(2 * all)) as u64
    }
}

impl MadeUpRun {
    /// So many weeks of orders, and then it is over. Else as `MadeUpRun::new`.
    ///
    /// `curve`: how many bikes a usual day brings. `None`: as many as the factory file says, always.
    pub fn long(
        numbers: &LuckNumbers,
        pool: Pool,
        number: u64,
        kind: Kind,
        weeks: u64,
        curve: Option<&Curve>,
        during_a_training: bool,
    ) -> Result<MadeUpRun, String> {
        if !(1..=MOST_WEEKS).contains(&weeks) {
            return Err(format!(
                "a run has from 1 to {MOST_WEEKS} weeks, not {weeks}"
            ));
        }
        pool.allows(number, during_a_training)?;
        let whose = pool.whose(number);
        Ok(MadeUpRun::all_weeks(numbers, whose, kind, weeks, curve))
    }

    /// A made-up future in which a director can try something out (`simulator/monday.rs`). Its luck is its
    /// own, so it tells nothing of what will really come. Whoever asks takes the seasons and the surprises
    /// out of `numbers`: nobody knows those to come.
    pub fn future(numbers: &LuckNumbers, weeks: u64, curve: Option<&Curve>) -> MadeUpRun {
        let whose = "a future that a director tries".to_string();
        MadeUpRun::all_weeks(numbers, whose, Kind::Normal, weeks, curve)
    }

    fn all_weeks(
        numbers: &LuckNumbers,
        whose: String,
        kind: Kind,
        weeks: u64,
        curve: Option<&Curve>,
    ) -> MadeUpRun {
        let flat = Curve::flat(numbers.bikes_per_day);
        let curve = curve.unwrap_or(&flat);
        let vary = numbers.orders_vary.as_ref();
        let season = |week| vary.map_or(USUAL, |vary| vary.season_of_the_year(&whose, week));
        // What a day of each week brings on its Monday, in percent of what the factory calls usual:
        // the season and the curve together. All of the factory reckons with it (`Floor::season`).
        let a_day = |week: u64| {
            let bikes = curve.on(week * WORKING_DAYS + 1);
            let usual = numbers.bikes_per_day;
            ((bikes * season(week) + usual / 2) / usual).max(1)
        };
        let demand = |week: u64| {
            let days = week * WORKING_DAYS + 1..=(week + 1) * WORKING_DAYS;
            let usual = days.map(|day| curve.on(day)).sum();
            vary.map_or(Demand::usual(usual), |vary| {
                vary.week(season(week), usual, numbers.models, &whose, week)
            })
        };
        let days = weeks * WORKING_DAYS;
        let mut run = MadeUpRun::drawn(numbers, kind, days, 0, whose.clone(), demand);
        let usual_day = |week| {
            let bikes = curve.on(week * WORKING_DAYS + 1);
            (bikes * season(week) + USUAL / 2) / USUAL
        };
        world::happen(&mut run, numbers, kind, weeks, usual_day, demand);
        run.season = a_day(0);
        run.seasons_of_weeks = Some((0..weeks).map(a_day).collect());
        run
    }
}

#[cfg(test)]
mod tests {
    use super::Curve;

    #[test]
    fn a_curve_goes_straight_from_point_to_point_and_is_flat_outside() {
        let curve = Curve::read("day 3: 100, day 7: 200, day 9: 150").unwrap();
        let days: Vec<u64> = (1..=11).map(|day| curve.on(day)).collect();
        assert_eq!(
            days,
            [100, 100, 100, 125, 150, 175, 200, 175, 150, 150, 150]
        );
        assert!(Curve::read("day 5: 100, day 5: 200").is_err());
        assert!(Curve::read("100 a day").is_err());
    }
}
