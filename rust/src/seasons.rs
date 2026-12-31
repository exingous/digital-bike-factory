//! Orders go up and down, like in real life (D-072).
//!
//! `bikes_per_day` is only the average. Each run is in one season, each of its weeks brings more or
//! less than that by chance, and in a week some models are asked for more than others. All of it is
//! drawn before the run, with luck of its own: every method meets the same orders, and the breakdowns
//! and the sizes, dates and colours of the orders stay the ones of the run without all this.
//!
//! **Who knows what.** Everybody in a factory knows what season it is: `Floor::season`. How many bikes
//! a week brings, and of which models, only the orders tell when they come. Nothing else of this
//! file reaches the floor.

use crate::luck::Luck;

/// A season is what it brings in percent of what is usual: 130 is a busy one. This is one like any
/// other, and the only one where orders don't go up and down.
pub const USUAL: u64 = 100;
const WEEKS_A_YEAR: f64 = 52.0;

/// The part of the factory file about it. Up and down are equally far, so the average stays
/// `bikes_per_day`.
#[cfg_attr(feature = "python", derive(pyo3::FromPyObject), pyo3(from_item_all))]
pub struct OrdersVary {
    /// A season brings up to so many percent more or less than usual, a week up to so many more or
    /// less than its season.
    pub season_percent: u64,
    pub week_percent: u64,
    /// In a week a model is asked for up to so many times as often as usual, or as seldom.
    pub model_times: f64,
}

/// What the orders of one week will be like. Nobody knows it before they come.
pub struct Demand {
    pub bikes: u64,
    /// How often each model is asked for, compared with the others. `None`: all are, equally.
    models: Option<Vec<f64>>,
}

impl OrdersVary {
    pub fn season(&self, whose: &str) -> u64 {
        up_or_down(self.season_percent, &format!("season of {whose}"))
    }

    /// In a long run (D-077) the season goes through the year: one smooth year, as far up as down as
    /// `season_percent`, that begins at a moment of the year drawn for the run. `week` counts from 0.
    pub fn season_of_the_year(&self, whose: &str, week: u64) -> u64 {
        let begins = Luck::of(&format!("moment of the year of {whose}")).share();
        let years = begins + week as f64 / WEEKS_A_YEAR;
        let swing = libm::sin(std::f64::consts::TAU * years);
        (USUAL as f64 + self.season_percent as f64 * swing).round() as u64
    }

    /// `usual` bikes come in a usual week. `week` counts from 0.
    pub fn week(&self, season: u64, usual: u64, models: u64, whose: &str, week: u64) -> Demand {
        let busy = up_or_down(
            self.week_percent,
            &format!("demand of {whose}, week {week}"),
        );
        let mut luck = Luck::of(&format!("models of {whose}, week {week}"));
        // As likely to be twice as often as half as often: 2 to the power of -1 to 1.
        let furthest = libm::log2(self.model_times);
        let mut how_often = |_| libm::exp2(furthest * (2.0 * luck.share() - 1.0));
        Demand {
            bikes: percent_of(usual, season * busy, 100 * 100).max(1),
            models: Some((0..models).map(&mut how_often).collect()),
        }
    }
}

impl Demand {
    /// Every week the same, and all models equally.
    pub fn usual(bikes: u64) -> Demand {
        Demand {
            bikes,
            models: None,
        }
    }

    /// Which of so many models the next customer wants. Takes one number of the luck in both cases, so
    /// all that is drawn after it stays the same.
    pub fn model(&self, models: u64, luck: &mut Luck) -> usize {
        let Some(how_often) = &self.models else {
            return luck.below(models) as usize;
        };
        let mut place = luck.share() * how_often.iter().sum::<f64>();
        for (model, often) in how_often.iter().enumerate() {
            if place < *often {
                return model;
            }
            place -= often;
        }
        how_often.len() - 1 // only if the last digits of the sum were rounded
    }
}

/// What is so much in a usual season, in this one.
pub fn in_season(usual: u64, season: u64) -> u64 {
    percent_of(usual, season, USUAL)
}

fn percent_of(amount: u64, percent: u64, of: u64) -> u64 {
    (amount * percent + of / 2) / of
}

/// Any whole percentage as far from 100 as this, or closer.
fn up_or_down(percent: u64, name: &str) -> u64 {
    Luck::of(name).between(USUAL - percent, USUAL + percent)
}
