//! One person teaches another (D-069). Only where the factory file has `lessons`.
//!
//! - **A lesson is a real job.** Somebody who knows the step does it, and somebody of the same shift who
//!   doesn't is there and learns. It takes longer, and both are busy until it ends.
//! - **After enough lessons** the learner may do the step alone, first slowly. With each job of that step it
//!   goes a little faster, up to the usual speed, 1.0. Whoever knows a step can show it to others.
//! - **Who learns along** is one more question, right after a job was chosen, if somebody is free who
//!   could. Nobody is an answer too. Which lesson is wise, no rule says (D-052): the network and the genetic
//!   algorithm find it out, from what `LessonToGive` knows.
//! - **Only a whole job counts.** If the machine breaks in the middle, that was no lesson, and somebody
//!   goes on later with the rest, without a learner. On such a rest there is no lesson either.
//! - **Not at large machines** (D-063): they already need several people who know what they do. And mechanics
//!   learn nothing.
//! - **What somebody has learned stays**, also when that person is ill, or a seasonal one who doesn't come for
//!   some weeks, and when a machine is converted. A lesson that goes on when the shift ends is finished, and
//!   both are paid for that time, like for any job.
//! - **Where nobody knows how fast people are** (learned_speeds.rs), nobody knows it of a beginner either: it
//!   is found out from the jobs alone. A lesson says nothing about the speed of the two.
//! - **How many lessons somebody has had** is no secret: `Floor::practice`.

use crate::choices::Trio;
use crate::factory::{Factory, MINUTES_PER_DAY};
use crate::floor::{BikeState, Floor};
use crate::long_run::NOBODY_KNOWS;
use crate::made_up::{WEEKS, WORKING_DAYS};
use crate::score::open_minutes_between;
use crate::simulator::{Event, What};

/// The part of the factory file about it.
#[derive(Clone)]
#[cfg_attr(feature = "python", derive(pyo3::FromPyObject), pyo3(from_item_all))]
pub struct LessonRules {
    /// So many lessons, then the learner may do it alone.
    pub lessons_needed: u64,
    /// A job with a learner takes so much longer than without.
    pub percent_longer: u64,
    /// Of the first job alone.
    pub first_speed: f64,
    /// After so many jobs alone it is the usual speed.
    pub jobs_to_usual_speed: u64,
}

impl LessonRules {
    pub fn times_as_long(&self) -> f64 {
        1.0 + self.percent_longer as f64 / 100.0
    }

    /// How long a job takes with a learner, if it takes `minutes` without.
    pub fn with_a_learner(&self, minutes: u64) -> u64 {
        (minutes * (100 + self.percent_longer)).div_ceil(100)
    }

    /// The other way round: how long the rest of a stopped lesson takes without the learner.
    pub fn without_a_learner(&self, minutes: u64) -> u64 {
        (minutes * 100).div_ceil(100 + self.percent_longer)
    }

    /// After so many jobs of a step, the lessons and those alone. `None`: not alone yet. With three decimals,
    /// so that the minutes of a job can be worked out exactly.
    pub fn speed_after(&self, practice: u64) -> Option<f64> {
        let alone = practice.checked_sub(self.lessons_needed)?;
        let share = (alone as f64 / self.jobs_to_usual_speed as f64).min(1.0);
        let speed = self.first_speed + (1.0 - self.first_speed) * share;
        Some((speed * 1000.0).round() / 1000.0)
    }

    /// One more job doesn't change anything after so many.
    pub fn most_practice(&self) -> u64 {
        self.lessons_needed + self.jobs_to_usual_speed
    }
}

/// Everybody who could learn along with this job, which is about to start: free, there, of the same shift
/// as the teacher, and not able to do it alone.
pub fn could_learn(factory: &Factory, floor: &Floor, job: &Trio) -> Vec<usize> {
    let is_a_rest = matches!(floor.bikes[job.bike].state, BikeState::Paused { .. });
    if factory.numbers.lessons.is_none() || factory.large(job.machine).is_some() || is_a_rest {
        return Vec::new();
    }
    let workers = &factory.numbers.workers;
    let shift = workers[job.worker].shift;
    (0..workers.len())
        .filter(|&one| {
            workers[one].shift == shift
                && workers[one].speeds[job.step].is_none()
                && !floor.worker_is_busy[one]
                && floor.is_there(factory, one)
        })
        .collect()
}

/// What a boss would look at before saying who learns along with a job: one of these for each who could.
/// `LESSON_FACTS` are made of it.
pub struct LessonToGive {
    /// How long a usual day would keep those of the shift busy who can do the step, if they did nothing else,
    /// compared with an average step: 0.5 is half as long again.
    pub busier: f64,
    /// Share of them who are ill today.
    pub ill: f64,
    /// Of the lessons that it takes, the share that this learner has had. Then the one who has had the most
    /// among the others of the shift who can't do the step yet.
    pub has_had: f64,
    pub other_has_had: f64,
    /// How many steps this learner knows, less the average of the shift.
    pub knows_more: f64,
    /// Minutes that the job takes longer.
    pub longer: f64,
    /// Minutes of work that wait now for each person who is here and can do it: at this step, and at the one of
    /// the learner's steps where that is the most.
    pub waits_here: f64,
    pub waits_for_learner: f64,
    /// Working days from now on that can bring orders.
    pub days_left: f64,
}

impl LessonToGive {
    pub fn all(
        factory: &Factory,
        floor: &Floor,
        job: &Trio,
        could_learn: &[usize],
    ) -> Vec<LessonToGive> {
        let numbers = &factory.numbers;
        let Some(rules) = &numbers.lessons else {
            return Vec::new();
        };
        let (workers, step) = (&numbers.workers, job.step);
        let steps = 0..floor.areas.len();
        let knows = |one: usize, step: usize| workers[one].speeds[step].is_some();
        let is_colleague =
            |&one: &usize| workers[one].shift == workers[job.worker].shift && floor.works[0][one];
        let shift: Vec<usize> = (0..workers.len()).filter(is_colleague).collect();
        let people = |step: usize| shift.iter().filter(|&&one| knows(one, step)).count() as f64;
        let is_ill = |&&one: &&usize| floor.is_ill[one] && knows(one, step);

        // Each shift does its part of the day, so its length changes nothing.
        let busy = |step: usize| numbers.usual_work[step] / people(step).max(1.0);
        let average = steps.clone().map(busy).sum::<f64>() / steps.len() as f64;
        let known_by_all: f64 = steps.clone().map(people).sum();

        let mut waits = vec![0.0; steps.len()];
        for bike in floor.unfinished.iter().map(|&bike| &floor.bikes[bike]) {
            if let BikeState::WaitingFor { step } = bike.state {
                waits[step] += numbers.base_minutes[bike.order.model][step].unwrap_or(0.0);
            }
        }
        let waits_for_each = |step: usize| {
            let here = shift
                .iter()
                .filter(|&&one| knows(one, step) && !floor.is_ill[one]);
            waits[step] / here.count().max(1) as f64
        };
        let had = |one: usize| floor.practice[one][step] as f64 / rules.lessons_needed as f64;
        let longer = rules.with_a_learner(job.planned_minutes) - job.planned_minutes;
        // Where nobody knows the end, there are always as many days left as a short run has at most.
        let far = floor.now + WEEKS * WORKING_DAYS * MINUTES_PER_DAY;
        let until = match floor.orders_end {
            NOBODY_KNOWS => far,
            end => end,
        };
        let days_left = open_minutes_between(floor.now, until, numbers.open_minutes);
        let of_one = |&learner: &usize| {
            let others = shift
                .iter()
                .filter(|&&one| one != learner && !knows(one, step));
            let known = steps.clone().filter(|&step| knows(learner, step));
            LessonToGive {
                busier: busy(step) / average - 1.0,
                ill: shift.iter().filter(is_ill).count() as f64 / people(step).max(1.0),
                has_had: had(learner),
                other_has_had: others.map(|&one| had(one)).fold(0.0, f64::max),
                knows_more: known.clone().count() as f64 - known_by_all / shift.len() as f64,
                longer: longer as f64,
                waits_here: waits_for_each(step),
                waits_for_learner: known.map(waits_for_each).fold(0.0, f64::max),
                days_left: days_left as f64 / numbers.open_minutes as f64,
            }
        };
        could_learn.iter().map(of_one).collect()
    }
}

/// This teacher gave this learner so many lessons in this step.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Taught {
    pub learner: usize,
    pub step: usize,
    pub teacher: usize,
    pub lessons: u64,
}

/// Who taught whom during a run, in the order of the factory file, so that nothing looks like a ranking (D-064).
pub fn who_taught_whom(log: &[Event]) -> Vec<Taught> {
    let mut all: Vec<Taught> = Vec::new();
    for event in log {
        let What::LessonOver { trio, learner, .. } = event.what else {
            continue;
        };
        let (teacher, step) = (trio.worker, trio.step);
        let is_it =
            |one: &&mut Taught| (one.learner, one.step, one.teacher) == (learner, step, teacher);
        match all.iter_mut().find(is_it) {
            Some(taught) => taught.lessons += 1,
            None => all.push(Taught {
                learner,
                step,
                teacher,
                lessons: 1,
            }),
        }
    }
    all.sort_by_key(|one| (one.learner, one.step, one.teacher));
    all
}
