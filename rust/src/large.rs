//! Large machines (D-063). One of them does several steps, works on several bikes at once, needs
//! several people, or all of that. Every other machine does 1 step for 1 bike with 1 person: it is
//! an ordinary one, and this file has nothing to say about it.
//!
//! - **Several steps**, in one go for the same bike: a tube machine that cuts and then bends. Or one
//!   of them at a time: then each job is about one step.
//! - **Several bikes** start and end together. They all wait for the same step, and where they are
//!   painted they all get the same colour.
//! - **Several people** all stay until the job ends, and the slowest sets the speed. Each of them
//!   must know all that the machine does in one go.
//!
//! A machine that does one of its steps at a time is never blocked by a bike that goes to a step which
//! it still does itself, or to one before that. If that area is full, the bike is put aside there.
//! Else the machine would wait for room that only it can make, for ever.
//!
//! A job with less than there is room for takes as long as a full one, if the factory file says how
//! long it takes. And a tube machine also takes a bike that only has to be bent.
//!
//! If the machine breaks, each bike keeps the share of the job that is left (D-022), and goes its own
//! way: somebody goes on with it at any machine that does the same steps in one job, large or
//! ordinary. Half left is half of what that machine needs, and the bike that takes the longest
//! counts. Where a job is about more steps, or fewer, it begins again: half of "cut and weld in one
//! go" is no half of a cut.

use crate::choices::Trio;
use crate::durations::{ExactSpeed, divide_rounding_up, minutes_for_job, minutes_for_share};
use crate::factory::{Factory, FactoryNumbers, NO_STEP, Order};
use crate::floor::{Bike, BikeState, Floor, Machine};
use crate::stock::Used;

/// What the factory file says about a large machine.
#[derive(Clone)]
#[cfg_attr(feature = "python", derive(pyo3::FromPyObject), pyo3(from_item_all))]
pub struct LargeNumbers {
    /// Its place in the factory file.
    pub machine: usize,
    /// The steps that it does besides its own one, which `FactoryNumbers::machine_steps` has.
    pub also: Vec<usize>,
    pub in_one_go: bool,
    pub bikes: usize,
    pub people: usize,
    /// Of a job at speed 1.0, whatever goes in. `None`: as long as on ordinary machines. Then the
    /// steps of a bike add up, and the bike that takes the longest counts.
    pub minutes: Option<f64>,
    /// `None`: as long as on ordinary machines.
    pub paint_change_minutes: Option<u64>,
}

/// A large machine, ready to be used.
#[derive(Clone)]
pub struct Large {
    pub numbers: LargeNumbers,
    /// Its own step and the others, in production order.
    steps: Vec<usize>,
    /// Of a job that begins with this step, for one bike and one person:
    /// `minutes[worker][model][step]`. `None`: he can't work here, or it can't be the first step.
    minutes: Vec<Vec<Vec<Option<u64>>>>,
    /// The same at speed 1.0: `at_speed_1[model][step]`.
    at_speed_1: Vec<Vec<Option<f64>>>,
}

impl Large {
    fn new(numbers: LargeNumbers, factory: &FactoryNumbers) -> Result<Large, String> {
        let mut steps = vec![factory.machine_steps[numbers.machine]];
        steps.extend(&numbers.also);
        steps.retain(|&step| step != NO_STEP); // one that was sold: see `Factory::without`
        steps.sort_unstable();
        let mut large = Large {
            numbers,
            steps,
            minutes: Vec::new(),
            at_speed_1: Vec::new(),
        };
        let all_steps = 0..factory.places.len();
        for base_minutes in &factory.base_minutes {
            let of_step = |step| large.minutes_at_speed_1(base_minutes, step);
            large
                .at_speed_1
                .push(all_steps.clone().map(of_step).collect());
        }
        for worker in &factory.workers {
            let of_a_job = |at_speed_1: Option<f64>, step| {
                let (Some(minutes), Some(speed)) = (at_speed_1, large.speed(&worker.speeds, step))
                else {
                    return Ok(None);
                };
                minutes_for_job(minutes, speed).map(|minutes| Some(u64::from(minutes)))
            };
            let of_a_model = |by_step: &Vec<Option<f64>>| {
                let jobs = by_step.iter().zip(all_steps.clone());
                jobs.map(|(&minutes, step)| of_a_job(minutes, step))
                    .collect()
            };
            // `collect` can also turn a list of results into one result with a list.
            let minutes: Result<_, String> = large.at_speed_1.iter().map(of_a_model).collect();
            large.minutes.push(minutes?);
        }
        Ok(large)
    }

    /// See `Factory::take_as_known`. These are all the speeds of the worker, and that of `step` is new.
    pub fn take_as_known(&mut self, worker: usize, step: usize, speeds: &[Option<f64>]) {
        if !self.does(step) {
            return;
        }
        for &first in &self.steps {
            let Some(speed) = self.speed(speeds, first).and_then(ExactSpeed::new) else {
                continue;
            };
            let minutes_at = |usual: f64| divide_rounding_up(usual as u128, speed).map(u64::from);
            for (minutes, usual) in self.minutes[worker].iter_mut().zip(&self.at_speed_1) {
                minutes[first] = usual[first].and_then(minutes_at);
            }
        }
    }

    pub fn does(&self, step: usize) -> bool {
        self.steps.contains(&step)
    }

    /// The last step of a job that begins with this one.
    pub fn last_step(&self, step: usize) -> usize {
        if self.numbers.in_one_go {
            self.steps[self.steps.len() - 1]
        } else {
            step
        }
    }

    /// `None` if the bike skips `step`, or if this machine doesn't do it.
    fn minutes_at_speed_1(&self, base_minutes: &[Option<f64>], step: usize) -> Option<f64> {
        if !self.does(step) {
            return None;
        }
        base_minutes[step]?;
        // `flatten` leaves out the steps that this model skips.
        let of_its_steps = base_minutes[step..=self.last_step(step)].iter().flatten();
        Some(self.numbers.minutes.unwrap_or(of_its_steps.sum()))
    }

    /// The lowest speed of this worker in a job that begins with this step. `None` if he can't work
    /// here.
    fn speed(&self, speeds: &[Option<f64>], step: usize) -> Option<f64> {
        let knows = |&one: &usize| speeds[one].is_some();
        if !self.does(step) || self.numbers.in_one_go && !self.steps.iter().all(knows) {
            return None;
        }
        let mut lowest = speeds[step]?;
        for speed in speeds[step..=self.last_step(step)].iter().flatten() {
            lowest = lowest.min(*speed);
        }
        Some(lowest)
    }

    /// Two machines of the same kind are the same for whoever chooses.
    fn is_like(&self, other: &Large) -> bool {
        let what_counts = |large: &Large| {
            let LargeNumbers {
                in_one_go,
                bikes,
                people,
                minutes,
                paint_change_minutes,
                ..
            } = large.numbers;
            (in_one_go, bikes, people, minutes, paint_change_minutes)
        };
        self.steps == other.steps && what_counts(self) == what_counts(other)
    }
}

/// The steps that a job does which begins with `first`, for one who reads what happened. A machine that does
/// its steps in one go (`Large::last_step`) does all of them from there on that the bike needs; any other one
/// step a job. `steps`: of the factory, in production order.
pub fn steps_of_a_job(
    steps: &[String],
    of_machine: &[String],
    in_one_go: bool,
    of_model: &[String],
    first: &str,
) -> Vec<String> {
    if !in_one_go {
        return vec![first.to_string()];
    }
    let from_first = steps.iter().skip_while(|&step| step != first);
    let both_have = |step: &&String| of_machine.contains(step) && of_model.contains(step);
    from_first.filter(both_have).cloned().collect()
}

/// The large machines, each at its place in the factory file. Empty if there is none.
pub fn ready(
    factory: &FactoryNumbers,
    all: Vec<LargeNumbers>,
) -> Result<Vec<Option<Large>>, String> {
    let mut machines: Vec<Option<Large>> = Vec::new();
    if !all.is_empty() {
        machines.resize_with(factory.machine_steps.len(), || None);
    }
    for numbers in all {
        let place = numbers.machine;
        machines[place] = Some(Large::new(numbers, factory)?);
    }
    Ok(machines)
}

/// What a job can be about at any machine, large or ordinary. `place` is that of the machine in the
/// factory file.
impl Factory {
    pub fn has_large_machines(&self) -> bool {
        !self.large.is_empty()
    }

    /// `None` for an ordinary machine.
    pub fn large(&self, place: usize) -> Option<&Large> {
        self.large.get(place)?.as_ref()
    }

    /// The steps that a machine can do now. An ordinary one can be converted, so it is asked itself.
    pub fn steps_of<'a>(&'a self, place: usize, machine: &'a Machine) -> &'a [usize] {
        match self.large(place) {
            _ if machine.step == NO_STEP => &[],
            Some(large) => &large.steps,
            None => std::slice::from_ref(&machine.step),
        }
    }

    /// Like how many ordinary machines this one works at the step: 1 for an ordinary machine of the
    /// step, and 0 for one that doesn't do it. See `Usual::counts_for`.
    pub fn counts_for(&self, place: usize, machine: &Machine, step: usize) -> f64 {
        match self.large(place) {
            _ if machine.step == NO_STEP => 0.0,
            Some(_) => self.usual.counts_for[place][step],
            None => f64::from(u8::from(machine.step == step)),
        }
    }

    /// The last step of a job that begins with this one. The same step, if it isn't one of several
    /// in one go.
    pub fn last_step(&self, place: usize, step: usize) -> usize {
        self.large(place)
            .map_or(step, |large| large.last_step(step))
    }

    /// Does this machine do this step, or a later one?
    pub fn does_one_from(&self, place: usize, step: usize) -> bool {
        let last = self.large(place).and_then(|large| large.steps.last());
        last.is_some_and(|&last| last >= step)
    }

    pub fn bikes_at_once(&self, place: usize) -> usize {
        self.large(place).map_or(1, |large| large.numbers.bikes)
    }

    pub fn people_needed(&self, place: usize) -> usize {
        self.large(place).map_or(1, |large| large.numbers.people)
    }

    /// Does it do this step in the factory file, before anybody converts it?
    pub fn usually_does(&self, place: usize, step: usize) -> bool {
        match (self.large(place), self.numbers.machine_steps[place]) {
            (Some(large), own_step) if own_step != NO_STEP => large.does(step),
            (_, own_step) => own_step == step,
        }
    }

    /// The minutes of a job that begins with this step, at speed 1.0. `None` if the bike skips it.
    pub fn usual_job(&self, place: usize, model: usize, step: usize) -> Option<f64> {
        match self.large(place) {
            Some(large) => large.at_speed_1[model][step],
            None => self.numbers.base_minutes[model][step],
        }
    }

    /// How fast this worker is in such a job. `None` if he can't do it.
    pub fn speed_at(&self, place: usize, worker: usize, step: usize) -> Option<f64> {
        self.speed_with(place, &self.numbers.workers[worker].speeds, step)
    }

    /// The same for anybody with these speeds.
    pub fn speed_with(&self, place: usize, speeds: &[Option<f64>], step: usize) -> Option<f64> {
        match self.large(place) {
            Some(large) => large.speed(speeds, step),
            None => speeds[step],
        }
    }

    /// The colour that this bike gets in such a job. `None`: it isn't painted, or needs no colour.
    pub fn colour_from(&self, place: usize, step: usize, order: &Order) -> Option<usize> {
        let paint = self.numbers.paint_step;
        let is_painted = (step..=self.last_step(place, step)).contains(&paint)
            && self.numbers.base_minutes[order.model][paint].is_some();
        order.colour.filter(|_| is_painted)
    }

    /// The first colour on a machine is free, and so is a bike without a colour (D-025).
    pub fn paint_change(&self, place: usize, machine: &Machine, step: usize, order: &Order) -> u64 {
        let Some(last) = machine.colour else {
            return 0; // most machines never have one: saves time
        };
        if self
            .colour_from(place, step, order)
            .is_none_or(|next| next == last)
        {
            return 0;
        }
        let its_own = self.large(place);
        let its_own = its_own.and_then(|large| large.numbers.paint_change_minutes);
        its_own.unwrap_or(self.numbers.paint_change_minutes)
    }

    /// Do these two machines do the same now, in the same way?
    pub fn are_alike(&self, floor: &Floor, one: usize, other: usize) -> bool {
        match (self.large(one), self.large(other)) {
            (None, None) => floor.machines[one].step == floor.machines[other].step,
            (Some(one), Some(other)) => one.is_like(other),
            _ => false,
        }
    }
}

/// What is left of a stopped job: so many `minutes` at speed 1.0, `of` all that it took. It goes on
/// until the step `last`.
pub struct Rest {
    pub minutes: f64,
    pub of: f64,
    pub last: usize,
}

/// What there is to do in a job, at speed 1.0: `minutes`, of a job that takes `of`, and here it takes
/// `all`. So the rest of a stopped one can be told in the minutes of another machine.
pub struct Work {
    pub minutes: u64,
    pub of: u64,
    pub all: u64,
}

impl Work {
    pub fn minutes_here(&self) -> f64 {
        (self.minutes * self.all) as f64 / self.of as f64
    }
}

/// What a job takes, and what is left of one that was stopped.
impl Factory {
    /// What anybody expects a job of this worker with this bike to take here, if no other bike is on
    /// the machine. `None` if he can't do it.
    pub fn minutes_here(
        &self,
        place: usize,
        worker: usize,
        step: usize,
        bike: &Bike,
    ) -> Option<u64> {
        let rest = self.minutes_of_the_rest(place, worker, bike);
        rest.or_else(|| match self.large(place) {
            Some(large) => large.minutes[worker][bike.order.model][step],
            None => self.planned_minutes(worker, step, &bike.order),
        })
    }

    /// What is left of the job of a stopped bike, at speed 1.0. 10 minutes left to a worker of speed 1.2
    /// are 12.
    pub fn rest_of(&self, bike: &Bike) -> Option<Rest> {
        let BikeState::Paused {
            step,
            minutes_left,
            worker,
            large,
        } = bike.state
        else {
            return None;
        };
        let large = large.and_then(|place| self.large(place));
        let (speed, of) = self.speed_and_minutes(large, worker, step, &bike.order)?;
        Some(Rest {
            minutes: minutes_left as f64 * speed,
            of,
            last: self.last_of(large, step, &bike.order),
        })
    }

    /// How fast this worker is there, and what the whole job takes at speed 1.0 with this bike alone.
    fn speed_and_minutes(
        &self,
        large: Option<&Large>,
        worker: Option<usize>,
        step: usize,
        order: &Order,
    ) -> Option<(f64, f64)> {
        let speeds = worker.map(|worker| &self.numbers.workers[worker].speeds);
        let speed = match (speeds, large) {
            (None, _) => 1.0,
            (Some(speeds), Some(large)) => large.speed(speeds, step)?,
            (Some(speeds), None) => speeds[step]?,
        };
        Some((speed, self.minutes_with(large, step, order)?))
    }

    /// How long a job with this bike alone takes at speed 1.0, there or at an ordinary machine.
    fn minutes_with(&self, large: Option<&Large>, step: usize, order: &Order) -> Option<f64> {
        match large {
            Some(large) => large.minutes_with(step, order),
            None => self.numbers.base_minutes[order.model][step],
        }
    }

    /// What there is to do in a job with this bike alone, for whoever has to find out how fast people
    /// are: see learned_speeds.rs. There `worker` of a stopped job is always `None`.
    pub fn work_here(&self, place: usize, step: usize, bike: &Bike) -> Option<Work> {
        let large = self.large(place);
        let all = self.minutes_with(large, step, &bike.order)? as u64;
        if let BikeState::Paused {
            minutes_left,
            large: before,
            ..
        } = bike.state
        {
            let before = before.and_then(|place| self.large(place));
            if self.is_the_same_work(large, before, step, &bike.order) {
                return Some(Work {
                    minutes: minutes_left,
                    of: self.minutes_with(before, step, &bike.order)? as u64,
                    all,
                });
            }
        }
        let (minutes, of, all) = (all, 1, 1);
        Some(Work { minutes, of, all })
    }

    /// The rest of a job that was stopped by a breakdown, for this worker at this machine: see the top
    /// of this file. `None`: it begins here, or he can't do it.
    pub fn minutes_of_the_rest(&self, place: usize, worker: usize, bike: &Bike) -> Option<u64> {
        let BikeState::Paused {
            step,
            minutes_left,
            worker: before,
            large: large_before,
        } = bike.state
        else {
            return None;
        };
        let large = self.large(place);
        if large.is_none() && large_before.is_none() {
            return self.minutes_for_rest(worker, step, minutes_left, before);
        }
        let large_before = large_before.and_then(|place| self.large(place));
        if !self.is_the_same_work(large, large_before, step, &bike.order) {
            return None;
        }
        let exact = |large: Option<&Large>, worker: Option<usize>| {
            let (speed, minutes) = self.speed_and_minutes(large, worker, step, &bike.order)?;
            Some((ExactSpeed::new(speed)?, minutes as u64)) // whole ones, or sums of them
        };
        let (before, of) = exact(large_before, before)?;
        let (after, all) = exact(large, Some(worker))?;
        Some(minutes_for_share(minutes_left, before, of, after, all))
    }

    /// Would a job at one of them do the same steps as one at the other? `None`: an ordinary machine.
    fn is_the_same_work(
        &self,
        one: Option<&Large>,
        other: Option<&Large>,
        step: usize,
        order: &Order,
    ) -> bool {
        self.last_of(one, step, order) == self.last_of(other, step, order)
    }

    /// The last step that this bike gets in a job that begins with this one. `None`: at an ordinary
    /// machine.
    fn last_of(&self, large: Option<&Large>, step: usize, order: &Order) -> usize {
        let last = large.map_or(step, |large| large.last_step(step));
        let is_needed = |step: &usize| self.numbers.base_minutes[order.model][*step].is_some();
        (step..=last).rev().find(is_needed).unwrap_or(step)
    }
}

impl Large {
    /// How long a job with this bike takes at speed 1.0.
    pub fn minutes_with(&self, step: usize, order: &Order) -> Option<f64> {
        self.at_speed_1[order.model][step]
    }
}

/// A job at a large machine that is being put together now: people come, then bikes go in, one after
/// the other. No time passes meanwhile.
#[derive(Clone, Debug)]
pub struct Loading {
    /// The first bike and the first worker. `planned_minutes` are those of the job with all who and
    /// what is there so far.
    pub trio: Trio,
    /// The other people.
    pub helpers: Vec<usize>,
    /// Who learns along, only at an ordinary machine (lessons.rs).
    pub learner: Option<usize>,
    /// The other bikes, as places in `Floor::bikes`.
    pub others: Vec<usize>,
    /// The material that was laid out for these bikes.
    pub used: Vec<Used>,
}

impl Loading {
    pub fn people(&self) -> impl Iterator<Item = usize> {
        std::iter::once(self.trio.worker).chain(self.helpers.iter().copied())
    }

    pub fn bikes(&self) -> impl Iterator<Item = usize> {
        std::iter::once(self.trio.bike).chain(self.others.iter().copied())
    }

    /// First the people come. Then what is asked is which bike goes in too.
    pub fn needs_people(&self, factory: &Factory) -> bool {
        1 + self.helpers.len() < factory.people_needed(self.trio.machine)
    }

    pub fn has_room(&self, factory: &Factory) -> bool {
        1 + self.others.len() < factory.bikes_at_once(self.trio.machine)
    }

    /// How long the job takes if this worker and this bike were there too. The slowest sets the
    /// speed, and the bike that takes the longest counts.
    pub fn minutes_with(&self, factory: &Factory, worker: usize, bike: &Bike) -> u64 {
        let Trio { machine, step, .. } = self.trio;
        let of_this_one = factory.minutes_here(machine, worker, step, bike);
        self.trio.planned_minutes.max(of_this_one.unwrap_or(0))
    }
}

/// How long the steps take in this factory, and how much its large machines can do.
#[derive(Clone)]
pub struct Usual {
    /// How long a step keeps a bike, at speed 1.0: `minutes[model][step]`, `None` if the model skips
    /// it. The base minutes where all machines are ordinary. Else the average over the machines of the
    /// step, and one that does more counts more.
    pub minutes: Vec<Vec<Option<f64>>>,
    /// Like how many ordinary machines each large one works: `counts_for[machine][step]`. A tunnel that
    /// paints 12 bikes in 30 minutes, 10 base minutes each, does the work of 4 booths. One that does
    /// several steps counts like that for each of them. Empty without large machines.
    counts_for: Vec<Vec<f64>>,
}

impl Usual {
    pub fn new(factory: &FactoryNumbers, large: &[Option<Large>]) -> Usual {
        let mut usual = Usual {
            minutes: factory.base_minutes.clone(),
            counts_for: Vec::new(),
        };
        if large.is_empty() {
            return usual;
        }
        let steps = 0..factory.places.len();
        for (large, own_step) in large.iter().zip(&factory.machine_steps) {
            let counts_for = |step| match large {
                Some(large) if *own_step != NO_STEP => {
                    large.counts_for(&factory.base_minutes, step)
                }
                _ => f64::from(u8::from(step == *own_step)),
            };
            usual
                .counts_for
                .push(steps.clone().map(counts_for).collect());
        }
        for (model, base_minutes) in factory.base_minutes.iter().enumerate() {
            for step in steps.clone() {
                let Some(base) = base_minutes[step] else {
                    continue;
                };
                let (mut minutes, mut machines) = (0.0, 0.0);
                for (large, counts_for) in large.iter().zip(&usual.counts_for) {
                    // Several steps in one go share the minutes of the job like their base minutes.
                    let job = large
                        .as_ref()
                        .and_then(|it| it.job_with(base_minutes, step));
                    let here = job.map_or(base, |(minutes, of_all)| minutes * base / of_all);
                    minutes += counts_for[step] * here;
                    machines += counts_for[step];
                }
                if machines > 0.0 {
                    usual.minutes[model][step] = Some(minutes / machines);
                }
            }
        }
        usual
    }
}

impl Large {
    /// A job in which this bike gets this step: its minutes, and the base minutes of all that it does.
    /// `None` if the bike doesn't get the step here.
    fn job_with(&self, base_minutes: &[Option<f64>], step: usize) -> Option<(f64, f64)> {
        base_minutes[step].filter(|_| self.does(step))?;
        let first = if self.numbers.in_one_go {
            self.steps[0]
        } else {
            step
        };
        let its_steps = base_minutes[first..=self.last_step(step)].iter().flatten();
        let base: f64 = its_steps.sum();
        Some((self.numbers.minutes.unwrap_or(base), base))
    }

    /// See `Usual::counts_for`. Each model counts the same, as on a usual day.
    fn counts_for(&self, base_minutes: &[Vec<Option<f64>>], step: usize) -> f64 {
        let (mut work, mut minutes) = (0.0, 0.0);
        for of_model in base_minutes {
            if let Some((of_the_job, _)) = self.job_with(of_model, step) {
                work += of_model[step].unwrap_or(0.0);
                minutes += of_the_job;
            }
        }
        if minutes == 0.0 {
            return 0.0; // no bike needs it
        }
        self.numbers.bikes as f64 * work / minutes
    }
}
