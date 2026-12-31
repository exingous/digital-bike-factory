//! Orders go up and down, like in real life (D-072).
//!
//! `bikes_per_day` is only the average. Each run is in one season, each of its weeks brings more or
//! less than that by chance, and in a week some models are asked for more than others. All of it is
//! drawn before the run, with luck of its own: every method meets the same orders, and the breakdowns
//! and the sizes, dates and colours of the orders stay the ones of the run without all this.
//!
//! **What customers want can move slowly** (`slow_wishes`, D-080). Without it each week draws anew how
//! often each model is asked for, and no past week says anything about the next one. With it a week is
//! mostly like the last one, and some models have their own time of the year. So whoever looks at the
//! orders of the last weeks can guess the next ones better, and that is all the help there is.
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
    /// `None`: each week draws that anew.
    #[cfg_attr(feature = "python", pyo3(default))]
    pub slow_wishes: Option<SlowWishes>,
}

/// What customers want moves slowly, through the weeks and through the year.
#[cfg_attr(feature = "python", derive(pyo3::FromPyObject), pyo3(from_item_all))]
pub struct SlowWishes {
    /// So much of how far from usual a model was last week it still is this week. The rest is new.
    pub like_last_week_percent: u64,
    /// The week of the year, from 1, in which the season brings the most. It says at what time of the
    /// year a run is.
    pub busiest_week_of_the_year: u64,
    /// So many weeks before its own week of the year a model begins to be asked for more, and as many
    /// weeks after it that is over.
    pub weeks_before_and_after: u64,
    /// The models with their own time of the year: (model, (its week, so many times as often then)).
    pub times_of_the_year: Vec<(u64, (u64, f64))>,
}

/// What the orders of one week will be like. Nobody knows it before they come.
pub struct Demand {
    pub bikes: u64,
    /// How often each model is asked for, compared with the others. `None`: all are, equally.
    models: Option<Vec<f64>>,
}

impl OrdersVary {
    /// The season of a run of a few weeks: one for all of it. With slow wishes a run has a place in the
    /// year, and then it is the season of that place, as at the beginning of a long run.
    pub fn season(&self, whose: &str) -> u64 {
        if self.slow_wishes.is_some() {
            return self.season_of_the_year(whose, 0);
        }
        up_or_down(self.season_percent, &format!("season of {whose}"))
    }

    /// In a long run (D-077) the season goes through the year: one smooth year, as far up as down as
    /// `season_percent`, that begins at a moment of the year drawn for the run. `week` counts from 0.
    pub fn season_of_the_year(&self, whose: &str, week: u64) -> u64 {
        let years = moment_of_the_year(whose) + week as f64 / WEEKS_A_YEAR;
        let swing = libm::sin(std::f64::consts::TAU * years);
        (USUAL as f64 + self.season_percent as f64 * swing).round() as u64
    }

    /// `usual` bikes come in a usual week. `week` counts from 0.
    pub fn week(&self, season: u64, usual: u64, models: u64, whose: &str, week: u64) -> Demand {
        let busy = up_or_down(
            self.week_percent,
            &format!("demand of {whose}, week {week}"),
        );
        Demand {
            bikes: percent_of(usual, season * busy, 100 * 100).max(1),
            models: Some(self.how_often(models, whose, week)),
        }
    }

    /// How often each model is asked for in this week, compared with the others.
    fn how_often(&self, models: u64, whose: &str, week: u64) -> Vec<f64> {
        let slow = self.slow_wishes.as_ref();
        let keep = slow.map_or(0.0, |slow| slow.like_last_week_percent as f64 / 100.0);
        // So much that is new that, without the limit below, the wishes would stay as far from usual as
        // if all of it were new. The limit takes some of that away: a typical distance is 0.58 in the
        // first week, and about 0.50 from some months on. With nothing kept `anew` is 1, and the wishes
        // of a week are drawn exactly as without slow wishes.
        let anew = (1.0 - keep * keep).sqrt();
        // Of each model, how far from usual: -1 is as seldom as it gets, 1 as often. Each week follows
        // from the one before, so they are gone through from the first one on. That also makes a week
        // the same whatever the length of the run.
        let first = if slow.is_some() { 0 } else { week };
        let mut far = vec![0.0_f64; models as usize];
        for one in first..=week {
            let mut luck = Luck::of(&format!("models of {whose}, week {one}"));
            let (keep, anew) = if one == first {
                (0.0, 1.0)
            } else {
                (keep, anew)
            };
            for model in &mut far {
                let drawn = 2.0 * luck.share() - 1.0;
                *model = (keep * *model + anew * drawn).clamp(-1.0, 1.0);
            }
        }
        // As likely to be twice as often as half as often: 2 to the power of -1 to 1.
        let furthest = libm::log2(self.model_times);
        let mut how_often: Vec<f64> = far.iter().map(|far| libm::exp2(furthest * far)).collect();
        if let Some(slow) = slow {
            let now = slow.week_of_the_year(whose, week);
            for &(model, (its_week, times)) in &slow.times_of_the_year {
                how_often[model as usize] *= slow.at_this_time(now, its_week, times);
            }
        }
        how_often
    }
}

impl SlowWishes {
    /// Of week `week` of a run, which counts from 0. It can be below 1 or above 52: then it is one of
    /// the year before or after.
    fn week_of_the_year(&self, whose: &str, week: u64) -> f64 {
        // The swing of the season begins at its middle, a quarter of a year before it is at its highest.
        let after_the_middle = moment_of_the_year(whose) * WEEKS_A_YEAR + week as f64;
        self.busiest_week_of_the_year as f64 - WEEKS_A_YEAR / 4.0 + after_the_middle
    }

    /// How many times as often a model is asked for in week `now`, if its own week is `its_week` and it
    /// is `times` as often then. It goes up and down evenly, and is 1 far from its week.
    fn at_this_time(&self, now: f64, its_week: u64, times: f64) -> f64 {
        let apart = (now - its_week as f64).rem_euclid(WEEKS_A_YEAR);
        let apart = apart.min(WEEKS_A_YEAR - apart); // December is close to January
        let near = (1.0 - apart / self.weeks_before_and_after as f64).max(0.0);
        1.0 + (times - 1.0) * near
    }
}

/// At what moment of the year a run begins, from 0 up to 1.
fn moment_of_the_year(whose: &str) -> f64 {
    Luck::of(&format!("moment of the year of {whose}")).share()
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
