//! What stands in the file of a training (D-055), and in which factory it can go on. The terminal and a web
//! page go on with each other's files, so both ask here. Text becomes `Value` and `Value` text outside:
//! Python and every browser can do that already.
//!
//! - `about`: what decides how it goes. All the rest follows from it.
//! - `now`: where it stands. With `about`, this is all that it needs to go on.
//! - `generations`: what has come out so far, one after the other, see `Learner::generation`. Whoever writes the
//!   file adds the `seconds` that each of them took: only a computer or a browser has a clock.

use crate::factory::FactoryNumbers;
use crate::facts;
use crate::fingerprint;
use crate::genetic::Evolution;
use crate::learning::LearningNetwork;
use crate::made_up::LuckNumbers;
use crate::training::Learner;
use crate::value::{Value, entries};

/// Which random numbers a training draws. Count this up when they change: a training that began with
/// others can't go on as if it had not been stopped. The first ones were those of Python.
const LUCK: u64 = 2;

/// The factory that somebody learns to run: its file, and what `numbers.rs` makes of it.
pub struct FactoryToLearn {
    pub file: Value,
    pub numbers: FactoryNumbers,
    pub luck: LuckNumbers,
}

impl FactoryToLearn {
    /// Which choices there are here beside the next job and the next repair. The kinds are in the order
    /// of this list: who_can.rs counts them so.
    pub fn choices_there(&self) -> [bool; facts::KINDS_OF_CHOICES] {
        let factory = &self.numbers;
        [
            factory.conversions.is_some(),
            factory.express_parts.is_some()
                || factory.mechanic_called_in.is_some()
                || factory.mechanic_stays.is_some(),
            factory.stock.is_some(),
            factory.large_machines.is_some(),
            factory.people_may_wait,
            self.luck.orders_vary.is_some(),
            factory.seasonal.is_some(),
            factory.lessons.is_some(),
            factory.bikes_may_wait_beside,
            factory.reputation.is_some(),
            (self.luck.orders_vary.as_ref()).is_some_and(|vary| vary.slow_wishes.is_some()),
        ]
    }

    /// The same as one number: whoever learns where there is one of the kinds also gets numbers for all
    /// those before it.
    pub fn kinds_of_choices(&self) -> usize {
        let there = self.choices_there();
        let last = there.iter().rposition(|&is_there| is_there);
        last.map_or(0, |place| place + 1)
    }

    /// The file of a training that has not begun yet.
    pub fn new_file(&self, learner: &dyn Learner) -> Result<Value, String> {
        Ok(entries! {
            "about": self.about(learner)?,
            "now": learner.now(),
            "generations": Vec::<Value>::new(),
        })
    }

    fn about(&self, learner: &dyn Learner) -> Result<Value, String> {
        if !self.file.has("new_orders") {
            let why = "so no days can be made up for it";
            return Err(format!("this factory file has no `new_orders`, {why}"));
        }
        let runs = fingerprint::of_runs(&self.luck, self.numbers.reputation.is_some())?;
        let facts = fingerprint::of_facts(self.kinds_of_choices());
        let factory = fingerprint::of_factory(&self.file);
        let about = learner.about().with("luck", LUCK);
        let about = about.with(fingerprint::FACTORY, factory);
        let about = about.with(fingerprint::FACTS, facts);
        Ok(about.with(fingerprint::RUNS, runs))
    }

    /// Whoever learns in this file. `Err`: the training can't go on in this factory, and why.
    pub fn learner_of(&self, file: &Value) -> Result<Box<dyn Learner>, String> {
        let (was, now) = (file.at("about"), file.at("now"));
        if !was.is_there() || !now.is_there() {
            return Err("this is not the file of a training".into());
        }
        let learner: Box<dyn Learner> = if now.has("candidates") {
            Box::new(Evolution::from_file(was, now)?)
        } else {
            Box::new(LearningNetwork::from_file(was, now)?)
        };
        let odd = differences(was, &self.about(&*learner)?);
        if odd.is_empty() {
            Ok(learner)
        } else {
            let why = odd.join(", and ");
            Err(format!("this training can't go on here: {why}"))
        }
    }
}

/// Why a training is not the wanted one, a sentence for each reason. Of both: what they are `about`.
pub fn differences(was: &Value, wanted: &Value) -> Vec<String> {
    let mut names = was.names();
    names.extend(wanted.names().iter().filter(|name| !was.has(name)));
    names.retain(|name| was.at(name) != wanted.at(name));
    if names.contains(&fingerprint::FACTORY) {
        // Then these two are mostly others too, which is no reason of its own.
        names.retain(|name| ![fingerprint::FACTS, fingerprint::RUNS].contains(name));
    }
    let sentence = |name: &&str| match *name {
        fingerprint::FACTORY => {
            "it learned in another factory, or something in this one has changed since".into()
        }
        fingerprint::FACTS => "it learned from other facts than the program shows today".into(),
        fingerprint::RUNS => "it played weeks that were made up in another way than today's".into(),
        "luck" => "it drew its random numbers in an earlier version of the program".into(),
        _ => {
            let [was, wanted] = [was, wanted].map(|about| in_words(about.at(name)));
            format!("{} is {was}, not {wanted}", name.replace('_', " "))
        }
    };
    names.iter().map(sentence).collect()
}

fn in_words(value: &Value) -> String {
    match value {
        Value::Text(text) => text.clone(),
        Value::Number(number) => number.to_string(),
        _ => "missing".into(),
    }
}
