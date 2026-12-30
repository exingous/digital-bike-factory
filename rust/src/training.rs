//! A training, the same one in the terminal and on a web page (D-055). `learning.rs` is how the neural
//! network learns, `genetic.rs` how the genetic algorithm does. What both have in common is here.
//!
//! Playing takes nearly all the time, so many cores have to share it: threads on a computer, Web
//! Workers in a browser. That is why a training doesn't play by itself. It goes round like this:
//!
//! 1. `games` is how many games it needs now.
//! 2. `play` plays one of them. How it ends depends on its number alone, so any core can play any of
//!    them, in any order.
//! 3. `go_on` gets how all of them ended, learns from that, and then the training needs other games.
//!
//! A generation goes round twice. First comes a lesson on new training runs. Then it is judged on
//! tuning runs, always the same ones, so that the generations can be compared. No other run is ever
//! asked for in here, so a training never meets a test run.

use crate::factory::Factory;
use crate::luck::Luck;
use crate::made_up::{Kind, MadeUpRun, Pool, WEEKS, WORKING_DAYS};
use crate::rules::Rule;
use crate::training_file::FactoryToLearn;
use crate::value::Value;
use std::ops::Range;

/// How many a training gets if nobody says otherwise. Then both ways of learning play 54,000 weeks of
/// orders (D-037).
pub const GENERATIONS: u64 = 150;

/// The tuning runs that judge every generation, 641 to 674. Nobody was tuned on them.
pub const JUDGING_RUNS: Range<u64> = 641..675;

/// Tuning runs that nobody learned from or was picked on. So nobody had luck with them before.
pub const UNSEEN_RUNS: Range<u64> = 2601..2901;

/// What is kept of a game, in this order. Money and changes are those of one week with orders.
const KEPT: [&str; 5] = [
    "profit",
    "score",
    "on_time",
    "hours_in_factory",
    "colour_changes",
];
pub type Played = [f64; KEPT.len()];

/// What everybody plays for (D-046): the profit, by its place in `KEPT`. If they play for something else one
/// day, it changes here. The reports of Python ask for its name.
const AIM: usize = 0;
pub const AIM_NAME: &str = KEPT[AIM];
pub const NO_AIM: &str = "this factory file has no \"money\", so nobody can play for profit in it";

/// Somebody who plays, by the numbers of the network or of the candidate, and on which runs.
pub struct Player {
    pub numbers: Vec<f64>,
    pub runs: Vec<u64>,
}

/// What a way of learning must be able to do. A `trait` is a list of functions that a type promises to
/// have. Other languages call it an interface.
pub trait Learner: Send + Sync {
    /// What decides how it goes: `about` in the file of a training.
    fn about(&self) -> Value;

    /// Where it stands. With `about`, this is all it needs to go on. `now` in that file.
    fn now(&self) -> Value;

    /// Who plays what, so that there is something to learn from. Nobody, if this generation is only
    /// judged.
    fn lesson(&self, generation: u64) -> Vec<Player>;

    /// `worth` is what each player of that lesson earned, on average over its runs.
    fn learn(&mut self, generation: u64, worth: &[f64]);

    /// The numbers of whoever is judged for this generation.
    fn leader(&self) -> &[f64];

    /// How this generation stands in the file. `averages`: of its leader on the judging runs, see `KEPT`.
    fn generation(&self, averages: Value) -> Value;

    /// Whoever plays with these numbers.
    fn rule(&self, numbers: &[f64]) -> Result<Rule, String>;
}

pub struct Training {
    factory: FactoryToLearn,
    judging_runs: Vec<u64>,
    learner: Box<dyn Learner>, // a `Box<dyn ...>` holds any type that keeps the promise
    /// Where it stood after the last generation that is over.
    now: Value,
    generation: u64,
    is_judged: bool,
    /// Those who play now, and each game: the place of the player, and the run.
    players: Vec<Rule>,
    games: Vec<(usize, u64)>,
}

impl Training {
    /// `file` has the `about` and the `now` of a training, and `generations` are over in it. `Err`: it can't go
    /// on in this factory, and why.
    pub fn new(
        factory: FactoryToLearn,
        judging_runs: Vec<u64>,
        file: &Value,
        generations: u64,
    ) -> Result<Training, String> {
        if factory.numbers.money.is_none() {
            return Err(NO_AIM.into());
        }
        let learner = factory.learner_of(file)?;
        let mut training = Training {
            factory,
            judging_runs,
            now: learner.now(),
            learner,
            generation: generations,
            is_judged: false,
            players: Vec::new(),
            games: Vec::new(),
        };
        training.begin_generation()?;
        Ok(training)
    }

    pub fn games(&self) -> usize {
        self.games.len()
    }

    /// Who plays now: in a lesson so many, when the generation is judged one. Each of them has as many games as
    /// the others, one after the other.
    pub fn players(&self) -> usize {
        self.players.len()
    }

    /// Plays the game with this place, from 0.
    pub fn play(&self, place: usize) -> Result<Played, String> {
        let (player, run) = *self.games.get(place).ok_or("there is no such game now")?;
        let pool = if self.is_judged {
            Pool::Tuning
        } else {
            Pool::Training
        };
        self.factory.play(&self.players[player], pool, run)
    }

    /// `played` is how each game ended, in the order of their places. Gives the generation when it is
    /// over, as it stands in the file but for the `seconds`.
    pub fn go_on(&mut self, played: &[Played]) -> Result<Option<Value>, String> {
        if played.len() != self.games.len() {
            let (came, needed) = (played.len(), self.games.len());
            return Err(format!("{came} games were played, but {needed} are needed"));
        }
        // `NaN`, "not a number", would count as more than any profit. A web page has it where an answer
        // is missing.
        if let Some(place) = played
            .iter()
            .position(|game| !game.iter().all(|n| n.is_finite()))
        {
            return Err(format!(
                "game {place} ended with something that is not a number"
            ));
        }
        if self.is_judged {
            let over = self.learner.generation(averages(played));
            self.generation += 1;
            self.now = self.learner.now();
            self.begin_generation()?;
            return Ok(Some(over));
        }
        let runs_each = self.games.len() / self.players.len();
        let of_each = played.chunks(runs_each);
        let worth: Vec<f64> = of_each.map(|runs| average(runs, AIM)).collect();
        self.learner.learn(self.generation, &worth);
        self.begin_judging()?;
        Ok(None)
    }

    /// For the file. In the middle of a generation it still is what it was before it: whoever stops
    /// there plays this generation again, and learns from it only once.
    pub fn now(&self) -> Value {
        self.now.clone()
    }

    fn begin_generation(&mut self) -> Result<(), String> {
        let lesson = self.learner.lesson(self.generation);
        if lesson.is_empty() {
            return self.begin_judging();
        }
        self.is_judged = false;
        self.now_play(lesson)
    }

    fn begin_judging(&mut self) -> Result<(), String> {
        self.is_judged = true;
        self.now_play(vec![Player {
            numbers: self.learner.leader().to_vec(),
            runs: self.judging_runs.clone(),
        }])
    }

    fn now_play(&mut self, players: Vec<Player>) -> Result<(), String> {
        let rules = players.iter().map(|one| self.learner.rule(&one.numbers));
        self.players = rules.collect::<Result<_, _>>()?;
        let games_of =
            |(place, one): (usize, Player)| one.runs.into_iter().map(move |run| (place, run));
        self.games = players.into_iter().enumerate().flat_map(games_of).collect();
        Ok(())
    }
}

impl FactoryToLearn {
    /// How a run ends for whoever plays with this rule. No test run can be made here.
    pub fn play(&self, rule: &Rule, pool: Pool, run: u64) -> Result<Played, String> {
        let days = WEEKS * WORKING_DAYS;
        let made_up = MadeUpRun::new(&self.luck, pool, run, Kind::Normal, days, true)?;
        let mut played = made_up.start(Factory::new(self.numbers.clone())?)?;
        played.play(rule, None)?;
        let summary = played.summary().ok_or("a run without orders")?;
        let a_week = |of_the_run: f64| of_the_run / WEEKS as f64;
        Ok([
            a_week(summary.profit.ok_or("a run without money")?),
            summary.score,
            summary.on_time,
            summary.hours_in_factory,
            a_week(summary.colour_changes as f64),
        ])
    }

    /// What a week of this tuning run brings, by name: see `KEPT`.
    pub fn week(&self, rule: &Rule, run: u64) -> Result<Value, String> {
        Ok(averages(&[self.play(rule, Pool::Tuning, run)?]))
    }
}

/// What is kept of these games, on average, by name.
fn averages(played: &[Played]) -> Value {
    let of_each = (0..KEPT.len()).map(|kept| average(played, kept).into());
    let names = KEPT.map(String::from).into_iter();
    Value::Entries(names.zip(of_each).collect())
}

/// Of several trainings, the one that is published: the middle one by its profit, so neither a lucky nor an
/// unlucky one (D-037). Of an even number, the lower one of the two in the middle. `None`: there is none.
pub fn middle(profits: &[f64]) -> Option<usize> {
    let mut from_low_to_high: Vec<usize> = (0..profits.len()).collect();
    from_low_to_high.sort_by(|&one, &other| profits[one].total_cmp(&profits[other]));
    let half = profits.len().checked_sub(1)? / 2;
    Some(from_low_to_high[half])
}

/// The place of the generation whose leader is kept: the first one with the highest profit. `None`: there is
/// no generation yet.
pub fn best(profits: &[f64]) -> Option<usize> {
    let highest = profits.iter().copied().reduce(f64::max)?;
    profits.iter().position(|&profit| profit == highest)
}

/// A training hardly gets better any more when the last 30 generations have brought less than 1%. In 12 whole
/// trainings, 11 for points and one for profit, that was so after 46 to 129 generations, and at most 1.2% came after it.
const LATELY: usize = 30;
const HARDLY: f64 = 0.01;

/// Whether going on is still worth it. `None`: it is too early to say.
pub fn still_learns(profits: &[f64]) -> Option<bool> {
    let highest = |profits: &[f64]| profits.iter().copied().reduce(f64::max);
    let then = highest(&profits[..profits.len().checked_sub(LATELY)?])?;
    let now = highest(profits)?;
    Some(now - then >= HARDLY * now.abs())
}

/// The training runs of one generation. All the luck of a generation comes from its number, and not
/// from what was drawn before. So a training that was stopped goes on as if it had not been.
pub fn new_runs(whose: &str, generation: u64, weeks: u64) -> Vec<u64> {
    let mut luck = Luck::of(&format!("runs of generation {generation} of {whose}"));
    let runs = 0..weeks.div_ceil(WEEKS);
    runs.map(|_| luck.below(1_000_000_000)).collect()
}

/// So many decimals are enough, and can be read. They are also what plays, so the file holds exactly
/// what was judged. `+ 0.0` turns -0 into 0: a browser writes both as 0.
pub fn rounded(number: f64, decimals: u32) -> f64 {
    let times = f64::from(10_u32.pow(decimals));
    (number * times).round() / times + 0.0
}

/// A list of numbers from the file of a training.
pub fn numbers_in(list: &Value) -> Result<Vec<f64>, String> {
    let number = |value: &Value| match value {
        Value::Number(number) => Ok(*number),
        _ => Err("this is not the file of a training: a number is missing".to_string()),
    };
    list.list().iter().map(number).collect()
}

fn average(played: &[Played], kept: usize) -> f64 {
    let sum: f64 = played.iter().map(|game| game[kept]).sum();
    sum / played.len() as f64
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn going_on_is_worth_it_until_30_generations_have_brought_less_than_1_percent() {
        // From a loss of 9,000 to 1,000 of profit, 100 more in each generation. Then so much more in each.
        let and_then = |more: f64| -> Vec<f64> {
            let fast = (0..=100).map(|n| -9000.0 + 100.0 * f64::from(n));
            fast.chain((1..=30).map(|n| 1000.0 + more * f64::from(n)))
                .collect()
        };
        assert_eq!(still_learns(&and_then(5.0)[..30]), None);
        assert_eq!(still_learns(&and_then(5.0)[..31]), Some(true));
        assert_eq!(still_learns(&and_then(0.5)), Some(true)); // 15 more is 1.5%
        assert_eq!(still_learns(&and_then(0.3)), Some(false)); // 9 more is 0.9%
        assert_eq!(still_learns(&and_then(-20.0)), Some(false)); // the best one is kept
    }
}
