//! How fast each person is, found out from the jobs that they finished (E20). In a real factory nobody
//! knows that beforehand. Only where the factory file has `learned_speeds`.
//!
//! - **Given** is which steps somebody can do. How fast is not: everybody starts as average, speed 1.0.
//! - **Each finished job counts.** It says how many times the usual minutes it took, and what is known of
//!   this person at this step is the average of that. It begins as if there had been a few usual jobs
//!   before the first one, because one job says little: its minutes also vary by chance. And each new job
//!   counts at least one part in so many, so old ones are forgotten, and the number follows somebody
//!   who gets faster or slower.
//! - **The minutes on the clock are rounded up** (D-009). A job of 10 minutes was over somewhere in the last
//!   one, so it counts as 9.5. Without that, plans are 5% off instead of 2%, because they round up again.
//! - **Large machines** (D-063): a job of several people takes as long as the slowest needs. So it only says
//!   something about whoever everybody took for the slowest, or about all of them if nobody knows better,
//!   like at the start. The same for several steps in one go.
//! - **The true speeds** are in here and nowhere else, and only say when a job ends. The `Factory` that
//!   the rules, the facts and the pages read has the learned ones instead, so nobody can use a true one
//!   by accident.
//! - **To give out work, never to judge** (D-064): nothing in here says who is slow.

use crate::durations::{ExactSpeed, minutes_for_rest, minutes_for_share};
use crate::factory::Factory;
use crate::floor::Bike;

/// The part of the factory file about it.
#[derive(Clone)]
#[cfg_attr(feature = "python", derive(pyo3::FromPyObject), pyo3(from_item_all))]
pub struct LearningNumbers {
    /// As if everybody had done so many jobs of each step before the first one, in the usual time.
    pub usual_jobs_at_the_start: u64,
    /// A new job counts at least one part in so many.
    pub jobs_that_count: u64,
}

/// What is known so far in one run, and what only the simulator knows.
#[derive(Clone)]
pub struct Learning {
    numbers: LearningNumbers,
    /// `true_speeds[worker][step]`, `None` for a step this worker cannot do.
    true_speeds: Vec<Vec<Option<f64>>>,
    /// Also `[worker][step]`.
    known: Vec<Vec<Known>>,
}

/// What is known of one person at one step.
#[derive(Clone, Copy)]
pub struct Known {
    /// Those at the start included.
    jobs: u64,
    /// How many times the usual minutes a job takes, on average.
    times_as_long: f64,
}

impl Known {
    pub fn at_the_start(numbers: &LearningNumbers) -> Known {
        Known {
            jobs: numbers.usual_jobs_at_the_start,
            times_as_long: 1.0,
        }
    }

    /// One more job is over. It takes `usual_minutes` at speed 1.0, and it took `minutes` on the clock.
    pub fn add(&mut self, numbers: &LearningNumbers, usual_minutes: f64, minutes: u64) {
        let this_job = (minutes as f64 - 0.5) / usual_minutes;
        self.jobs += 1;
        let counts = self.jobs.min(numbers.jobs_that_count) as f64;
        self.times_as_long += (this_job - self.times_as_long) / counts;
    }

    /// With two decimals, as somebody would write it in the factory file. So plans only have to be worked
    /// out again when it moves by that much.
    pub fn speed(&self) -> f64 {
        ((100.0 / self.times_as_long).round() / 100.0).max(0.01)
    }
}

/// A job that is over.
#[derive(Clone)]
pub struct Finished {
    pub people: Vec<usize>,
    /// More than one only at a large machine that does several in one go. Also one that these bikes skip:
    /// the slowest of all these steps sets the speed there (`Large::speed`).
    pub steps: Vec<usize>,
    /// How long it takes at speed 1.0.
    pub usual_minutes: f64,
    /// How long it took, without the change of colour.
    pub minutes: u64,
}

impl Learning {
    /// At the start of a run. Takes the true speeds out of the factory: there everybody is average now, or
    /// as fast as these past jobs show, the oldest first. `None` in a factory where everybody knows them.
    pub fn begin(factory: &mut Factory, past_jobs: &[Finished]) -> Option<Learning> {
        let numbers = factory.numbers.learned_speeds.clone()?;
        let at_the_start = Known::at_the_start(&numbers);
        let workers = &factory.numbers.workers;
        let true_speeds: Vec<_> = workers.iter().map(|it| it.speeds.clone()).collect();
        for (worker, speeds) in true_speeds.iter().enumerate() {
            for step in (0..speeds.len()).filter(|&step| speeds[step].is_some()) {
                factory.take_as_known(worker, step, 1.0);
            }
        }
        let mut learning = Learning {
            known: true_speeds
                .iter()
                .map(|speeds| vec![at_the_start; speeds.len()])
                .collect(),
            numbers,
            true_speeds,
        };
        for job in past_jobs {
            learning.learn_from(factory, job);
        }
        Some(learning)
    }

    /// One more person, who is really so fast. Nobody knows it yet.
    pub fn take_on(&mut self, speeds: Vec<Option<f64>>) {
        let at_the_start = Known::at_the_start(&self.numbers);
        self.known.push(vec![at_the_start; speeds.len()]);
        self.true_speeds.push(speeds);
    }

    /// This worker is really so fast from now on, after lessons and jobs of this step (lessons.rs).
    pub fn gets_faster(&mut self, worker: usize, step: usize, speed: f64) {
        self.true_speeds[worker][step] = Some(speed);
    }

    /// How long this worker really takes, before chance makes it longer or shorter.
    pub fn true_minutes(
        &self,
        factory: &Factory,
        machine: usize,
        worker: usize,
        step: usize,
        bike: &Bike,
    ) -> Option<u64> {
        let work = factory.work_here(machine, step, bike)?;
        let speed = factory.speed_with(machine, &self.true_speeds[worker], step)?;
        let speed = ExactSpeed::new(speed)?;
        let minutes = minutes_for_share(work.minutes, ExactSpeed::ONE, work.of, speed, work.all);
        Some(minutes)
    }

    /// A machine broke when these people still needed so many minutes. What everybody sees is how much of
    /// the work is left: the minutes that it takes at speed 1.0.
    pub fn work_left(
        &self,
        factory: &Factory,
        machine: usize,
        people: impl Iterator<Item = usize>,
        step: usize,
        minutes_left: u64,
    ) -> u64 {
        let speed_of = |worker: usize| {
            let speeds = &self.true_speeds[worker];
            factory.speed_with(machine, speeds, step)
        };
        // The slowest one sets the speed.
        let slowest = people.filter_map(speed_of).min_by(f64::total_cmp);
        // Can't be needed: all of them know the job, and every speed in the file was read before.
        let slowest = slowest.and_then(ExactSpeed::new).unwrap_or(ExactSpeed::ONE);
        minutes_for_rest(minutes_left, slowest, ExactSpeed::ONE)
    }

    /// A job is over. From now on everybody plans with what it says about these people.
    pub fn learn_from(&mut self, factory: &mut Factory, job: &Finished) {
        let of_a_person = |&person: &usize| job.steps.iter().map(move |&step| (person, step));
        let pairs = job.people.iter().flat_map(of_a_person);
        let speeds = &factory.numbers.workers;
        let believed = pairs.filter_map(|(it, step)| Some((it, step, speeds[it].speeds[step]?)));
        let believed: Vec<(usize, usize, f64)> = believed.collect();
        let slowest = believed.iter().map(|(.., speed)| *speed);
        let slowest = slowest.fold(f64::INFINITY, f64::min);
        for (person, step, before) in believed {
            if before > slowest {
                continue;
            }
            let known = &mut self.known[person][step];
            known.add(&self.numbers, job.usual_minutes, job.minutes);
            if known.speed() != before {
                factory.take_as_known(person, step, known.speed());
            }
        }
    }

    /// How far the learned speeds are from the true ones, in percent: the middle one of all that somebody
    /// has used, and what 9 of 10 stay below. Only to check the learning, so it names nobody.
    pub fn how_near(&self, factory: &Factory) -> [f64; 2] {
        let mut gaps = Vec::new();
        for (worker, known) in self.known.iter().enumerate() {
            let speeds = known.iter().zip(&self.true_speeds[worker]);
            for (step, (known, true_speed)) in speeds.enumerate() {
                let learned = factory.numbers.workers[worker].speeds[step];
                if known.jobs > self.numbers.usual_jobs_at_the_start
                    && let (Some(learned), Some(true_speed)) = (learned, true_speed)
                {
                    gaps.push((learned / true_speed - 1.0).abs() * 100.0);
                }
            }
        }
        gaps.sort_by(f64::total_cmp);
        [5, 9].map(|tenths| gaps.get(gaps.len() * tenths / 10).copied().unwrap_or(0.0))
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::luck::Luck;

    #[test]
    fn the_number_follows_somebody_who_gets_faster_and_somebody_who_gets_slower() {
        let numbers = LearningNumbers {
            usual_jobs_at_the_start: 3,
            jobs_that_count: 30,
        };
        // Jobs of 20 usual minutes. By chance one takes 20% longer or shorter, that is typical. This is the
        // average of 200 people, 100 jobs after each change.
        let after = |changes: [f64; 2]| {
            let mut sums = [0.0; 2];
            for person in 0..200 {
                let mut luck = Luck::of(&format!("person {person}"));
                let mut known = Known::at_the_start(&numbers);
                for (speed, sum) in changes.iter().zip(&mut sums) {
                    for distance in luck.distances(100) {
                        let minutes = 20.0 / speed * (1.0 + 0.2 * distance);
                        known.add(&numbers, 20.0, minutes.ceil().max(1.0) as u64);
                    }
                    *sum += known.speed() / 200.0;
                }
            }
            sums
        };
        for changes in [[0.7, 1.0], [1.2, 0.8]] {
            for (learned, real) in after(changes).iter().zip(changes) {
                assert!((learned / real - 1.0).abs() < 0.03, "{learned} for {real}");
            }
        }
    }
}
