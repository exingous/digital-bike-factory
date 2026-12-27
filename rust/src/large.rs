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
//! If the machine breaks, the job is lost: the bikes go back to where they waited, with the material
//! that was already laid out for them, and somebody begins again. (On an ordinary machine only the
//! rest is left to do.)

use crate::choices::Trio;
use crate::durations::minutes_for_job;
use crate::factory::{Factory, FactoryNumbers, Order};
use crate::floor::{Floor, Machine};
use crate::stock::Used;

/// What the factory file says about a large machine.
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

/// What makes no sense about the large machines of a factory file: a line for each mistake. The names
/// are those of the steps and of the machines, in the order of the file.
pub fn mistakes(factory: &FactoryNumbers, steps: &[String], machines: &[String]) -> Vec<String> {
    let mut mistakes = Vec::new();
    for large in factory.large_machines.iter().flatten() {
        let mut say = |problem: String| {
            mistakes.push(format!("machines.{}.{problem}", machines[large.machine]));
        };
        let own = factory.machine_steps[large.machine];
        let mut all = vec![own];
        for &step in &large.also {
            if all.contains(&step) {
                say(format!("also: it does '{}' already", steps[step]));
            } else {
                all.push(step);
            }
        }
        all.sort_unstable();
        let names: Vec<String> = all.iter().map(|&it| format!("'{}'", steps[it])).collect();
        let names = names.join(" and ");
        if large.in_one_go && large.also.is_empty() {
            say("in_one_go: needs `also`, the other steps that it does".into());
        }
        if large.in_one_go && all[0] != own {
            say(format!(
                "step: must be '{}', the first one that it does in one go",
                steps[all[0]]
            ));
        }
        // Then a bike could not have what comes between them.
        let left_out = (all[0]..all[all.len() - 1]).find(|step| !all.contains(step));
        if let Some(step) = left_out.filter(|_| large.in_one_go) {
            say(format!(
                "in_one_go: {names} don't follow each other, '{}' comes between them",
                steps[step]
            ));
        }
        if large.paint_change_minutes.is_some() && !all.contains(&factory.paint_step) {
            say(format!(
                "colour_change_minutes: it doesn't do '{}'",
                steps[factory.paint_step]
            ));
        }
        let families = factory
            .conversions
            .iter()
            .flat_map(|rules| rules.families.iter().flatten());
        for step in families.filter(|step| all.contains(step)) {
            say(format!(
                "step: '{}' is in conversions.families, but nobody can turn a machine like this one \
                 into another one, nor another one into this",
                steps[*step]
            ));
        }
        // In one go everybody must know all of it, and else whoever is there for that step.
        let jobs = if large.in_one_go {
            vec![(names, all)]
        } else {
            let one = |&step: &usize| (format!("'{}'", steps[step]), vec![step]);
            all.iter().map(one).collect()
        };
        for (names, job) in jobs {
            let most = most_people_who_know(factory, &job);
            if most < large.people {
                let people = large.people;
                say(format!(
                    "people: a job needs {people} who know {names}, and never more than {most} \
                     are there at the same time"
                ));
            }
        }
    }
    mistakes
}

/// How many workers who know all these steps are there together, at the best moment of a day.
fn most_people_who_know(factory: &FactoryNumbers, steps: &[usize]) -> usize {
    let mut who_know = factory.workers.iter().collect::<Vec<_>>();
    who_know.retain(|worker| steps.iter().all(|&step| worker.speeds[step].is_some()));
    // The best moment is one when somebody comes.
    let at = |minute| {
        let are_there = who_know.iter().filter(|one| one.shift.includes(minute));
        are_there.count()
    };
    let moments = who_know.iter().map(|worker| at(worker.shift.start));
    moments.max().unwrap_or(0)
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
            Some(large) => &large.steps,
            None => std::slice::from_ref(&machine.step),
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

    /// How fast this worker is in such a job. `None` if he can't do it.
    pub fn speed_at(&self, place: usize, worker: usize, step: usize) -> Option<f64> {
        let speeds = &self.numbers.workers[worker].speeds;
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

impl Large {
    /// What anybody expects a job to take with this bike and this worker.
    pub fn planned_minutes(&self, worker: usize, step: usize, order: &Order) -> Option<u64> {
        self.minutes[worker][order.model][step]
    }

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
    pub fn minutes_with(&self, factory: &Factory, worker: usize, order: &Order) -> u64 {
        let large = factory.large(self.trio.machine);
        let of_this_one =
            large.and_then(|large| large.planned_minutes(worker, self.trio.step, order));
        self.trio.planned_minutes.max(of_this_one.unwrap_or(0))
    }
}

/// How long a step keeps a bike, and how long a bike keeps a machine, at speed 1.0. On an ordinary
/// machine both are the base minutes. In a tunnel that paints 12 bikes in 9 minutes, a bike is there
/// for 9 minutes, and takes 45 seconds of the tunnel.
pub struct Usual {
    /// `bike[model][step]`, `None` if the model skips the step.
    pub bike: Vec<Vec<Option<f64>>>,
    pub machine: Vec<Vec<Option<f64>>>,
    /// The last step of the shortest job that begins with this step: `first_end[step]`. The same step,
    /// unless all machines for it do the next one in the same go.
    pub first_end: Vec<usize>,
    /// The share of its time that each machine has for this step: `part[machine][step]`. 1 for one
    /// that does no other. Empty without large machines.
    part: Vec<Vec<f64>>,
}

impl Usual {
    pub fn new(factory: &FactoryNumbers, large: &[Option<Large>]) -> Usual {
        let mut usual = Usual {
            bike: factory.base_minutes.clone(),
            machine: factory.base_minutes.clone(),
            first_end: (0..factory.places.len()).collect(),
            part: Vec::new(),
        };
        if large.is_empty() {
            return usual;
        }
        let of_all_models = |step: usize| -> f64 {
            let minutes = factory.base_minutes.iter();
            minutes.filter_map(|by_step| by_step[step]).sum()
        };
        for (large, own_step) in large.iter().zip(&factory.machine_steps) {
            let mut part = vec![0.0; factory.places.len()];
            let steps = large
                .as_ref()
                .map_or(std::slice::from_ref(own_step), |large| &large.steps);
            let all: f64 = steps.iter().map(|&step| of_all_models(step)).sum();
            for &step in steps {
                part[step] = if steps.len() == 1 || all == 0.0 {
                    1.0 / steps.len() as f64
                } else {
                    of_all_models(step) / all
                };
            }
            usual.part.push(part);
        }
        for (step, first_end) in usual.first_end.iter_mut().enumerate() {
            let machines = large.iter().zip(&factory.machine_steps);
            let ends = machines.filter_map(|(large, &own_step)| match large {
                Some(large) => large.does(step).then(|| large.last_step(step)),
                None => (own_step == step).then_some(step),
            });
            *first_end = ends.min().unwrap_or(step);
        }
        for (model, base_minutes) in factory.base_minutes.iter().enumerate() {
            for step in 0..base_minutes.len() {
                if let Some((bike, machine)) = usual_minutes(factory, large, base_minutes, step) {
                    usual.bike[model][step] = Some(bike);
                    usual.machine[model][step] = Some(machine);
                }
            }
        }
        usual
    }

    pub fn part(&self, machine: usize, step: usize) -> f64 {
        self.part.get(machine).map_or(1.0, |part| part[step])
    }

    /// How much of the base minutes of a step its machines really need: 1 where all are ordinary.
    pub fn machine_against_base(&self, factory: &FactoryNumbers, step: usize) -> f64 {
        let of_all_models = |minutes: &[Vec<Option<f64>>]| -> f64 {
            minutes.iter().filter_map(|by_step| by_step[step]).sum()
        };
        let base = of_all_models(&factory.base_minutes);
        if self.part.is_empty() || base == 0.0 {
            return 1.0;
        }
        of_all_models(&self.machine) / base
    }
}

/// Of a bike at this step, then of a machine for that bike. `None` where only ordinary machines do the
/// step, or if the bike skips it.
///
/// Where several kinds of machines do it, a machine counts the more the more bikes it does: a tunnel
/// for 80 bikes an hour more than a booth for 6.
fn usual_minutes(
    factory: &FactoryNumbers,
    all: &[Option<Large>],
    base_minutes: &[Option<f64>],
    step: usize,
) -> Option<(f64, f64)> {
    let base = base_minutes[step]?;
    let mut has_large = false;
    let (mut machines, mut bikes_a_minute, mut minutes_of_bikes) = (0.0, 0.0, 0.0);
    for (large, &own_step) in all.iter().zip(&factory.machine_steps) {
        let (minutes, bikes) = match large {
            None if own_step == step => (base, 1.0),
            Some(large) if large.does(step) => {
                has_large = true;
                // The minutes of several steps in one go are shared out like their base minutes.
                let first = if large.numbers.in_one_go {
                    large.steps[0]
                } else {
                    step
                };
                let of_all = base_minutes[first..=large.last_step(step)].iter().flatten();
                let share = base / of_all.sum::<f64>();
                let minutes = large.numbers.minutes.map_or(base, |all| all * share);
                (minutes, large.numbers.bikes as f64)
            }
            _ => continue,
        };
        machines += 1.0;
        bikes_a_minute += bikes / minutes;
        minutes_of_bikes += bikes;
    }
    has_large.then_some((minutes_of_bikes / bikes_a_minute, machines / bikes_a_minute))
}
