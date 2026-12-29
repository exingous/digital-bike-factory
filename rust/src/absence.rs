//! What it means for the factory when one person is ill for some days, or is gone for good (D-064): what that
//! costs, who can take over, which steps few people know, and which lesson helps most.
//!
//! **Nobody is judged here.** The words are about steps that depend on few people, and what to do about it.
//! So three things are left out on purpose:
//! - An absence that doesn't clearly cost anything only says so, and how much it could be at most. Never that
//!   the factory would earn more without somebody.
//! - The wage of whoever is gone still counts as paid, because whoever comes instead is paid too. So one sees
//!   what the work is worth, and not what somebody costs.
//! - Of all the lessons that are tried only the best one is named.
//!
//! **What it costs**: the same runs are played with and without this person (`what_if.rs`). Whoever is ill is
//! missing in the second week. Whoever is gone is missing from the first morning on. A factory that still has
//! time until the orders are due pays more days of wages and rent for the same bikes, so also counted is how
//! long it needs until the last one is done.
//!
//! **Which lesson helps**: only for a step that nobody or one other person of the shift knows then. Somebody
//! of the same shift is taken to know that step from the first day on, as slowly as after the last lesson
//! (`lessons.rs`), and the same runs are played without the missing person. The lessons themselves are
//! not played: they have to be over before. As in `advice.rs`, some runs choose the best lesson, and others
//! say how much it helps: whoever tries 20 things finds a lucky one.

use crate::advice::{Gain, a_year};
use crate::check::is_ordinary;
use crate::made_up::WEEKS;
use crate::numbers::seasonal_people;
use crate::rules::Rule;
use crate::score::open_minutes_until;
use crate::training_file::FactoryToLearn;
use crate::value::{Value, entries};
use crate::what_if::WhatIf;

/// A step depends on few people if no more of a shift know it.
const FEW: usize = 2;

/// The first tuning run that chooses a lesson. Nothing was ever tuned on them.
const FIRST_CHOOSING_RUN: u64 = 50_001;

/// How a game went, for each week of orders: the profit, how many orders were late, and how many working days
/// it took until the last bike was done.
pub type Went = [f64; 3];
const PROFIT: usize = 0;
const LATE_ORDERS: usize = 1;
const DAYS_NEEDED: usize = 2;

/// It takes long enough with so many.
const MOST_LESSONS: usize = 20;

/// Working days. Longer than any run.
const FOR_GOOD: u64 = 1000;

/// What one can say without playing: which steps this person knows and who of the same shift can take over
/// each of them, and the steps of the shift that few know. `None`: nobody has this name.
pub fn skills(file: &Value, name: &str) -> Option<Value> {
    let is_mechanic = !file.at("workers").has(name);
    let person = match is_mechanic {
        true => file.at("mechanics").at(name),
        false => file.at("workers").at(name),
    };
    let shift = person.at("shift").text();
    if shift.is_empty() {
        return None;
    }
    let others = |mut all: Vec<&str>| -> Vec<Value> {
        all.retain(|one| *one != name);
        all.into_iter().map(Value::from).collect()
    };
    let steps = file.at("steps").texts().into_iter();
    let who_knows = |step| (step, who_knows(file, shift, step));
    let own = steps.clone().map(who_knows);
    let own = own.filter(|(_, all)| all.contains(&name));
    let own = own.map(|(step, all)| entries! { "step": step, "can_take_over": others(all) });
    let few = steps.map(who_knows).filter(|(_, all)| all.len() <= FEW);
    let few = few.map(|(step, all)| {
        let all = all.into_iter().map(Value::from);
        entries! { "step": step, "people": all.collect::<Vec<_>>() }
    });
    let mut mechanics = file.at("mechanics").names();
    mechanics.retain(|one| file.at("mechanics").at(one).at("shift").text() == shift);
    Some(entries! {
        "name": name, "shift": shift, "is_mechanic": is_mechanic,
        "steps": own.collect::<Vec<_>>(),
        "other_mechanics": if is_mechanic { others(mechanics) } else { Vec::new() },
        "few_know": few.collect::<Vec<_>>(),
    })
}

/// In the order of the file.
fn who_knows<'a>(file: &'a Value, shift: &str, step: &str) -> Vec<&'a str> {
    let people = file.at("workers").entries().iter();
    let of_the_shift = people.filter(|(_, it)| it.at("shift").text() == shift);
    let know = of_the_shift.filter(|(_, it)| it.at("speed").has(step));
    know.map(|(name, _)| &**name).collect()
}

struct Lesson {
    /// Their places in the factory file.
    learner: usize,
    step: usize,
}

/// One absence, with one method in charge. It doesn't play by itself, like `Advice`: `games` is how many it
/// needs now, `play` plays one of them, and `go_on` gets how all of them went. That is so three times: what
/// it costs, which lesson is best, and how much that one helps.
pub struct Absence {
    file: Value,
    what_if: WhatIf,
    /// `None`: for good.
    days: Option<u64>,
    /// Of `lessons` in a factory file.
    lesson_rules: Value,
    lessons: Vec<Lesson>,
    choosing: Vec<u64>,
    now: Now,
    /// How the runs that judge went without the person.
    without: Vec<Went>,
    answer: Value,
}

enum Now {
    Costs,
    Chooses,
    /// The place in `lessons`.
    Judges(usize),
    IsOver,
}

impl Absence {
    /// `usual_lessons`: how lessons are where the file says nothing about them. `runs`: how many judge. A
    /// fourth as many choose a lesson.
    pub fn new(
        factory: FactoryToLearn,
        rule: Rule,
        usual_lessons: Value,
        name: &str,
        days: Option<u64>,
        runs: usize,
    ) -> Result<Absence, String> {
        let FactoryToLearn {
            file,
            numbers,
            luck,
        } = factory;
        let skills = skills(&file, name).ok_or(format!("nobody here is called '{name}'"))?;
        let sentence = match days {
            Some(days) => format!("day 6: {name} is ill for {days} days"),
            None => format!("day 1: {name} is ill for {FOR_GOOD} days"),
        };
        let lesson_rules = match file.at("lessons") {
            Value::Nothing => usual_lessons,
            own => own.clone(),
        };
        Ok(Absence {
            choosing: a_year(&luck, FIRST_CHOOSING_RUN, runs.div_ceil(4).max(2)),
            lessons: lessons_to_try(&file, name, &skills),
            what_if: WhatIf::new(file.clone(), numbers, luck, vec![rule], &[sentence], runs)?,
            answer: entries! {
                "days": days, "runs": runs,
                "lessons_needed": lesson_rules.at("lessons_needed").whole(),
            },
            file,
            days,
            lesson_rules,
            now: Now::Costs,
            without: Vec::new(),
        })
    }

    /// How many it needs now. 0: it is over.
    pub fn games(&self) -> usize {
        match self.now {
            Now::Costs => 2 * self.what_if.runs.len(),
            // The first ones are without any lesson.
            Now::Chooses => (1 + self.lessons.len()) * self.choosing.len(),
            Now::Judges(_) => self.what_if.runs.len(),
            Now::IsOver => 0,
        }
    }

    /// Plays the game with this place, from 0.
    pub fn play(&self, place: usize) -> Result<Went, String> {
        let judging = &self.what_if.runs;
        let (lesson, run, is_missing) = match self.now {
            // All with this person, then all without.
            Now::Costs => {
                let is_missing = place >= judging.len();
                (None, judging[place % judging.len()], is_missing)
            }
            Now::Chooses => {
                let runs = &self.choosing;
                let (which, run) = (place / runs.len(), runs[place % runs.len()]);
                (which.checked_sub(1), run, true)
            }
            Now::Judges(best) => (Some(best), judging[place], true),
            Now::IsOver => return Err("all games were played".into()),
        };
        let mut factory = self.what_if.factory.clone();
        if let Some(Lesson { learner, step }) = lesson.map(|which| &self.lessons[which]) {
            let speed = self.lesson_rules.at("first_speed").number();
            factory.workers[*learner].speeds[*step] = Some(speed);
        }
        let open = factory.open_minutes;
        let rule = &self.what_if.rules[0];
        let (weeks, run) = self.what_if.play_run(run, rule, factory, is_missing)?;
        let [profit, late_orders, _] = weeks;
        // A bike that is never finished counts until the end of the run.
        let bikes = run.came().into_iter().zip(run.finish_minutes());
        let that_came = bikes.filter(|(came, _)| *came);
        let last = that_came.map(|(_, finished)| finished.unwrap_or(run.floor().closes));
        let minutes = open_minutes_until(last.max().unwrap_or(0), open);
        let days = minutes as f64 / open as f64 / WEEKS as f64;
        Ok([profit, late_orders, days])
    }

    /// `played` is how each game went, in the order of their places. Gives all that is known by then: first
    /// what it costs, and at the end which lesson helps.
    pub fn go_on(&mut self, played: &[Went]) -> Result<Value, String> {
        if played.len() != self.games() {
            let (came, needed) = (played.len(), self.games());
            return Err(format!("{came} games were played, but {needed} are needed"));
        }
        self.now = match self.now {
            Now::Costs => {
                let (with, without) = played.split_at(played.len() / 2);
                let costs = self.compared(with, without);
                self.answer.add_if_there("costs", Some(costs));
                let tried = self.lessons.len();
                self.answer.add_if_there("lessons_tried", Some(tried));
                self.without = without.to_vec();
                match self.lessons.is_empty() {
                    true => Now::IsOver,
                    false => Now::Chooses,
                }
            }
            Now::Chooses => {
                let profit = |games: &[Went]| games.iter().map(|it| it[PROFIT]).sum::<f64>();
                let mut each = played.chunks(self.choosing.len()).map(profit);
                let without = each.next().unwrap_or_default();
                let best = each.enumerate().max_by(|(_, a), (_, b)| a.total_cmp(b));
                // It is only a guess: the runs that judge have the last word.
                let helps = best.filter(|(_, profit)| *profit > without);
                helps.map_or(Now::IsOver, |(place, _)| Now::Judges(place))
            }
            Now::Judges(best) => {
                let Lesson { learner, step } = self.lessons[best];
                let step = self.file.at("steps").texts()[step];
                let saves = self.compared(played, &self.without);
                let lesson = entries! {
                    "learner": self.file.at("workers").names()[learner], "step": step, "saves": saves,
                };
                self.answer.add_if_there("best_lesson", Some(lesson));
                Now::IsOver
            }
            Now::IsOver => return Err("it is over".into()),
        };
        Ok(self.answer.clone())
    }

    /// What the worse one of two costs, run by run. Of an illness that is all of it, of somebody who is gone
    /// for good it is what each week costs.
    fn compared(&self, better: &[Went], worse: &[Went]) -> Value {
        let times = self.days.map_or(1.0, |_| WEEKS as f64);
        let more = |[more, less]: [&[Went]; 2], what: usize| {
            let of = |games: &[Went]| {
                games
                    .iter()
                    .map(|it| it[what] * times)
                    .collect::<Vec<f64>>()
            };
            Gain::not_rounded(&of(more), &of(less))
        };
        entries! {
            "money": for_the_reader(more([better, worse], PROFIT), 1.0),
            "late_orders": for_the_reader(more([worse, better], LATE_ORDERS), 10.0),
            "work_days": for_the_reader(more([worse, better], DAYS_NEEDED), 10.0),
        }
    }
}

/// With so many `parts` of a whole number, and the margin rounded up: so everybody sees from the numbers what
/// is clear. If it isn't, there is no average, only what it could be `at_most`.
fn for_the_reader(costs: Gain, parts: f64) -> Value {
    let average = (costs.average * parts).round() / parts;
    // The last digits of a sum are never exact, and must not become a whole dollar.
    let margin = (costs.margin * parts - 1e-6).ceil().max(0.0) / parts;
    let is_clear = average > margin;
    let at_most = ((average + margin).max(0.0) * parts).round() / parts;
    entries! {
        "average": is_clear.then_some(average), "margin": margin, "at_most": at_most,
    }
}

/// Who could learn the steps that nobody or only one other person of the shift knows then. Those who are
/// needed least in what they do already are tried first: many others know each of their steps.
fn lessons_to_try(file: &Value, name: &str, skills: &Value) -> Vec<Lesson> {
    let shift = skills.at("shift").text();
    let seasonal = seasonal_people(file, shift);
    let all_steps = file.at("steps").texts();
    // There are no lessons at large machines (lessons.rs).
    let can_be_shown = |step: &str| {
        let machines = file.at("machines").list().iter();
        let ordinary = machines.filter(|it| is_ordinary(it));
        ordinary.into_iter().any(|it| it.at("step").text() == step)
    };
    let few = skills.at("steps").list().iter();
    let few = few.filter(|it| it.at("can_take_over").list().len() < FEW);
    let few = few.map(|it| it.at("step").text());
    let few: Vec<&str> = few.filter(|step| can_be_shown(step)).collect();
    let mut lessons = Vec::new();
    for (learner, (one, person)) in file.at("workers").entries().iter().enumerate() {
        let is_there = person.at("shift").text() == shift && !seasonal.contains(&&**one);
        if !is_there || one == name {
            continue;
        }
        let known = person.at("speed").names().into_iter();
        let others = known.map(|step| who_knows(file, shift, step).len());
        let others = others.min().unwrap_or(usize::MAX);
        for step in few.iter().filter(|step| !person.at("speed").has(step)) {
            let step = all_steps.iter().position(|known| known == step);
            lessons.extend(step.map(|step| (others, Lesson { learner, step })));
        }
    }
    lessons.sort_by_key(|(others, _)| std::cmp::Reverse(*others)); // equal ones stay as in the file
    lessons.truncate(MOST_LESSONS);
    lessons.into_iter().map(|(_, lesson)| lesson).collect()
}
