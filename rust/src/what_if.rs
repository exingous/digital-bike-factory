//! What a bad day costs (D-041): the same runs are played as they are, and then with what the boss imagines
//! (`surprises.rs`), by each method. All else is the same, so the difference is what it costs.
//!
//! Like the search in `advice.rs` it doesn't play by itself, because many cores have to share that, in a web
//! page too: `games` is how many games it needs, `play` plays one of them, and `answer` gets how all of
//! them went.

use crate::advice::{Gain, a_year};
use crate::factory::{Factory, FactoryNumbers};
use crate::made_up::{Kind, LuckNumbers, MadeUpRun, Pool, WEEKS, WORKING_DAYS};
use crate::rules::Rule;
use crate::simulator::Simulation;
use crate::surprises::{self, Surprises};
use crate::value::{Value, entries};

/// The first tuning run. Nothing was ever tuned on them.
const FIRST_RUN: u64 = 40_001;

/// How a game went, see `MEASURES`.
pub type Weeks = [f64; 3];

/// The profit of a week. How many orders of a week were late: an order is if one of its bikes is. How many
/// bikes of 100 were on time.
const MEASURES: [&str; 3] = ["profit", "late_orders", "on_time"];

pub struct WhatIf {
    /// As it was read: the boss may have planned to buy, move or sell machines.
    file: Value,
    pub(crate) factory: FactoryNumbers,
    luck: LuckNumbers,
    pub(crate) rules: Vec<Rule>,
    surprises: Surprises,
    pub(crate) runs: Vec<u64>,
}

impl WhatIf {
    /// `factory` and `luck` are the numbers of this file. An error says which change can't be done, and why.
    pub fn new(
        file: Value,
        factory: FactoryNumbers,
        luck: LuckNumbers,
        rules: Vec<Rule>,
        changes: &[String],
        runs: usize,
    ) -> Result<WhatIf, String> {
        if changes.is_empty() {
            return Err("nothing changes, so there is nothing to compare".into());
        }
        if runs < 2 {
            return Err("one run alone has no margin of error: play 2 or more".into());
        }
        Ok(WhatIf {
            surprises: surprises::read(&file, changes, WEEKS * WORKING_DAYS)?,
            runs: a_year(&luck, FIRST_RUN, runs),
            file,
            factory,
            luck,
            rules,
        })
    }

    /// Of each rule all runs as they are, then all with the change.
    pub fn games(&self) -> usize {
        2 * self.rules.len() * self.runs.len()
    }

    /// Plays the game with this place, from 0.
    pub fn play(&self, place: usize) -> Result<Weeks, String> {
        let (part, run) = (place / self.runs.len(), self.runs[place % self.runs.len()]);
        let (rule, is_changed) = (&self.rules[part / 2], part % 2 == 1);
        let (weeks, _) = self.play_run(run, rule, self.factory.clone(), is_changed)?;
        Ok(weeks)
    }

    /// Any tuning run, in a factory that can have other numbers. `is_changed`: with what the boss imagines.
    pub(crate) fn play_run(
        &self,
        run: u64,
        rule: &Rule,
        factory: FactoryNumbers,
        is_changed: bool,
    ) -> Result<(Weeks, Simulation), String> {
        let days = WEEKS * WORKING_DAYS;
        // `true`: as in a training, no test run can be made here.
        let mut made_up = MadeUpRun::new(&self.luck, Pool::Tuning, run, Kind::Normal, days, true)?;
        if is_changed {
            made_up.surprise(&self.luck, self.surprises.clone());
        }
        let mut played = made_up.start_as_planned(Factory::new(factory)?, &self.file)?;
        played.play(rule, None)?;

        let (came, on_time) = (played.came(), played.on_time());
        let bikes = came.iter().filter(|&&came| came).count().max(1);
        let bikes_on_time = on_time.iter().filter(|&&yes| yes).count();
        let mut first = 0;
        let is_late = |quantity: usize| {
            let its_own = first..first + quantity;
            first += quantity;
            its_own.into_iter().any(|bike| came[bike] && !on_time[bike])
        };
        let orders = made_up.orders.iter().map(|order| order.quantity as usize);
        let late_orders = orders.map(is_late).filter(|&is_late| is_late).count();
        let weeks = [
            played.profit().ok_or("a run without money")? / WEEKS as f64,
            late_orders as f64 / WEEKS as f64,
            100.0 * bikes_on_time as f64 / bikes as f64,
        ];
        Ok((weeks, played))
    }

    /// `played` is how each game went, in the order of their places. For each rule and each of `MEASURES`:
    /// before, after, and the difference with its margin. Over endlessly many runs it would be within that,
    /// 95 times out of 100.
    pub fn answer(&self, played: &[Weeks]) -> Result<Value, String> {
        if played.len() != self.games() {
            let (came, needed) = (played.len(), self.games());
            return Err(format!("{came} games were played, but {needed} are needed"));
        }
        let runs = self.runs.len();
        let of_a_rule = |games: &[Weeks]| {
            let (before, after) = games.split_at(runs);
            let compared = MEASURES.iter().enumerate().map(|(place, name)| {
                let [before, after] =
                    [before, after].map(|games| games.iter().map(|it| it[place]).collect());
                (name.to_string(), compared(before, after))
            });
            Value::Entries(compared.collect())
        };
        let methods = played.chunks(2 * runs).map(of_a_rule);
        let in_words = self.surprises.in_words.iter();
        Ok(entries! {
            "changes": in_words.map(|it| Value::from(&**it)).collect::<Vec<_>>(),
            "methods": methods.collect::<Vec<_>>(),
            "runs": runs,
        })
    }
}

/// How many bikes were not done when they were due. Of a run that is over.
pub fn late_bikes(played: &Simulation) -> usize {
    let came = played.came().into_iter().zip(played.on_time());
    came.filter(|&(came, on_time)| came && !on_time).count()
}

/// One week of the website, played by one method with these sentences, or as it is without any: what it
/// earned, its late bikes, and the sentences again. The same run that a browser plays.
pub fn week_of_the_website(
    factory: FactoryNumbers,
    luck: &LuckNumbers,
    file: &Value,
    number: u64,
    changes: &[String],
    rule: &Rule,
) -> Result<(f64, usize, Vec<String>), String> {
    let days = WEEKS * WORKING_DAYS;
    let mut made_up = MadeUpRun::new(luck, Pool::Website, number, Kind::Normal, days, true)?;
    made_up.what_if(luck, file, changes)?;
    let mut played = made_up.start_as_planned(Factory::new(factory)?, file)?;
    played.play(rule, None)?;
    let profit = played.profit().ok_or("a run without money")?;
    let in_words = made_up.surprises.in_words.clone();
    Ok((profit, late_bikes(&played), in_words))
}

fn compared(before: Vec<f64>, after: Vec<f64>) -> Value {
    let average = |all: &[f64]| all.iter().sum::<f64>() / all.len() as f64;
    let Gain {
        average: difference,
        margin,
    } = Gain::not_rounded(&after, &before);
    entries! {
        "before": average(&before), "after": average(&after),
        "difference": difference, "margin": margin,
    }
}
