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

use crate::factory::{Factory, FactoryNumbers};
use crate::genetic::Evolution;
use crate::learning::LearningNetwork;
use crate::luck::Luck;
use crate::made_up::{Kind, LuckNumbers, MadeUpRun, Pool, WEEKS, WORKING_DAYS};
use crate::rules::Rule;
use crate::value::{Value, entries};
use std::ops::Range;

/// How many a training gets if nobody says otherwise. Then both ways of learning play 54,000 weeks of
/// orders (D-037).
pub const GENERATIONS: u64 = 150;

/// The tuning runs that judge every generation, 641 to 674. Nobody was tuned on them.
pub const JUDGING_RUNS: Range<u64> = 641..675;

/// Which random numbers a training draws. Count this up when they change: a training that began with
/// others can't go on as if it had not been stopped. The first ones were those of Python.
const LUCK: u64 = 2;

/// What is kept of a game, in this order. Money and changes are those of one week with orders.
const KEPT: [&str; 5] = [
    "profit",
    "score",
    "on_time",
    "hours_in_factory",
    "colour_changes",
];
pub type Played = [f64; KEPT.len()];

/// What everybody plays for (D-046): the profit, by its place in `KEPT`.
const AIM: usize = 0;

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

    /// Whoever plays with these numbers.
    fn rule(&self, numbers: &[f64]) -> Result<Rule, String>;
}

pub struct Training {
    factory: FactoryNumbers,
    luck: LuckNumbers,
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
    /// `file` has the `about` and the `now` of a training, and `generations` are over in it.
    pub fn new(
        factory: FactoryNumbers,
        luck: LuckNumbers,
        judging_runs: Vec<u64>,
        file: &Value,
        generations: u64,
    ) -> Result<Training, String> {
        if factory.money.is_none() {
            return Err(
                "this factory file has no \"money\", so nobody can play for profit in it".into(),
            );
        }
        let learner = learner_of(file)?;
        let mut training = Training {
            factory,
            luck,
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

    /// Plays the game with this place, from 0.
    pub fn play(&self, place: usize) -> Result<Played, String> {
        let (player, run) = *self.games.get(place).ok_or("there is no such game now")?;
        let pool = if self.is_judged {
            Pool::Tuning
        } else {
            Pool::Training
        };
        let days = WEEKS * WORKING_DAYS;
        let made_up = MadeUpRun::new(&self.luck, pool, run, Kind::Normal, days, true)?;
        let mut played = made_up.start(Factory::new(self.factory.clone())?)?;
        played.play(&self.players[player], None)?;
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

    /// `played` is how each game ended, in the order of their places. Gives the generation when it is
    /// over, for the file: its averages on the judging runs, and the `numbers` of whoever played them.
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
            let averages = (0..KEPT.len()).map(|kept| average(played, kept).into());
            let names = KEPT.map(String::from).into_iter();
            let mut over = Value::Entries(names.zip(averages).collect());
            over.add_if_there("numbers", Some(self.learner.leader()));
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

/// The file of a training that has not begun yet, but for what only the reader needs.
pub fn new_file(learner: &dyn Learner) -> Value {
    entries! { "about": about(learner), "now": learner.now() }
}

fn about(learner: &dyn Learner) -> Value {
    let mut about = learner.about();
    about.add_if_there("luck", Some(LUCK));
    about
}

fn learner_of(file: &Value) -> Result<Box<dyn Learner>, String> {
    let (was, now) = (file.at("about"), file.at("now"));
    let learner: Box<dyn Learner> = if now.has("candidates") {
        Box::new(Evolution::from_file(was, now)?)
    } else {
        Box::new(LearningNetwork::from_file(was, now)?)
    };
    for (name, today) in about(&*learner).entries() {
        if was.at(name) != today {
            return Err(format!(
                "this training can't go on: its \"{name}\" is from another version of the program"
            ));
        }
    }
    Ok(learner)
}

/// What there is to choose in a factory beside the next job and the next repair, as one number. The seven
/// kinds are in the order of this list. Whoever learns where there is one of them also gets numbers for
/// all those before it.
pub fn kinds_of_choices(factory: &FactoryNumbers, luck: &LuckNumbers) -> usize {
    let there = [
        factory.conversions.is_some(),
        factory.express_parts.is_some()
            || factory.mechanic_called_in.is_some()
            || factory.mechanic_stays.is_some(),
        factory.stock.is_some(),
        factory.large_machines.is_some(),
        factory.people_may_wait,
        luck.orders_vary.is_some(),
        factory.seasonal.is_some(),
    ];
    let last = there.iter().rposition(|&is_there| is_there);
    last.map_or(0, |place| place + 1)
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
