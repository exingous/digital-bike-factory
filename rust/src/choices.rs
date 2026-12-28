//! What can be chosen at one moment. Works from the factory and the floor only, so the list
//! cannot give away anything hidden.

use crate::factory::Factory;
use crate::floor::{Bike, BikeState, Broken, Floor, MachineState};
use crate::large::Loading;
use crate::stock;
use std::ops::Range;

/// A job that could start now: this worker, on this bike, at this machine (D-021).
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Trio {
    pub worker: usize,
    /// Its place in `Floor::bikes`.
    pub bike: usize,
    pub machine: usize,
    pub step: usize,
    /// Without the change of colour, which comes on top.
    pub planned_minutes: u64,
    pub paint_change_minutes: u64,
    /// How many bikes could be on the machine together: this one, those that are in it already, and
    /// those that wait here and fit, up to what the machine does at once. 1 at an ordinary machine.
    pub together: usize,
}

/// The jobs that could start now.
#[derive(Clone, Debug, Default)]
pub struct Jobs {
    /// Of several equal bikes only the first one is offered: see `Floor::equal_before`.
    pub trios: Vec<Trio>,
    /// Every bike that could be started, in order of arrival, and the place in this list of the bike that
    /// is offered for it: itself, or the first one that is equal. Whoever compares a job with all the
    /// others needs this: ten equal bikes that wait are more than one.
    pub bikes: Vec<(usize, usize)>,
}

impl Jobs {
    /// Empties the lists. Their memory stays for the next ones: asking the computer for new memory
    /// before each choice takes longer than to fill it.
    pub fn clear(&mut self) {
        self.trios.clear();
        self.bikes.clear();
    }
}

/// A broken machine that a mechanic could go to now.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Repair {
    pub mechanic: usize,
    pub machine: usize,
    /// Small, medium or large, as its place in the factory file.
    pub size: usize,
    pub broken_since: u64,
    /// The mechanic's work that is left.
    pub minutes_left: u64,
}

/// Every job that could start now (D-021). A bike without the material for its step is none (D-065).
/// The list is written into `jobs`, which has to be empty.
pub fn list_jobs(factory: &Factory, floor: &Floor, jobs: &mut Jobs) {
    let workers = free_workers(factory, floor);
    if workers.is_empty() {
        return;
    }
    let machines = different_free_machines(factory, floor);
    // Who could work at which free machine, one step after the other. Looked up once, and not again for
    // each bike that waits for the step. At most steps nothing can start now.
    let mut pairs = Vec::with_capacity(machines.len() * workers.len());
    let steps = 0..factory.numbers.base_minutes[0].len();
    let pairs_of_step: Vec<Range<usize>> = steps
        .map(|step| {
            let start = pairs.len();
            for &machine in &machines {
                let steps = factory.steps_of(machine, &floor.machines[machine]);
                if !steps.contains(&step) {
                    continue;
                }
                let is_able = |&&it: &&usize| factory.speed_at(machine, it, step).is_some();
                let before = pairs.len();
                pairs.extend(workers.iter().filter(is_able).map(|&it| (machine, it)));
                if pairs.len() - before < factory.people_needed(machine) {
                    pairs.truncate(before); // too few people for this large machine
                }
            }
            start..pairs.len()
        })
        .collect();
    if pairs.is_empty() {
        return;
    }
    let low = stock::low(factory, floor);
    for &place in &floor.unfinished {
        let bike = &floor.bikes[place];
        let (BikeState::WaitingFor { step } | BikeState::Paused { step, .. }) = bike.state else {
            continue;
        };
        let pairs = &pairs[pairs_of_step[step].clone()];
        if pairs.is_empty() {
            continue;
        }
        let is_missing = |last: usize| {
            let mut low = low.iter();
            low.any(|&material| stock::is_missing(factory, floor, material, bike, last))
        };
        if is_missing(step) {
            continue;
        }
        let equal = floor.equal_before(place).and_then(|equal| {
            // Mostly the last one, so this is quick.
            jobs.bikes.iter().rev().find(|(bike, _)| *bike == equal)
        });
        if let Some(&(_, offered)) = equal {
            jobs.bikes.push((place, offered));
            continue;
        }
        let before = jobs.trios.len();
        for &(machine, worker) in pairs {
            // One that does several steps in one go needs the material for all of them.
            let last = factory.last_step(machine, step);
            if last > step && is_missing(last) {
                continue;
            }
            if let Some(planned_minutes) = factory.minutes_here(machine, worker, step, bike) {
                let this = &floor.machines[machine];
                jobs.trios.push(Trio {
                    worker,
                    bike: place,
                    machine,
                    step,
                    planned_minutes,
                    paint_change_minutes: factory.paint_change(machine, this, step, &bike.order),
                    together: 1,
                });
            }
        }
        if jobs.trios.len() > before {
            jobs.bikes.push((place, jobs.bikes.len()));
        }
    }
    if factory.has_large_machines() {
        count_who_fits(factory, floor, jobs);
    }
}

/// Says of each job at a large machine how many bikes could go in. That can be too many if material is
/// short: 3 frames that are left are enough for each of 5 bikes here, but not for all of them.
fn count_who_fits(factory: &Factory, floor: &Floor, jobs: &mut Jobs) {
    // Mostly a few kinds of jobs, each with many bikes.
    let (mut kinds, mut counts) = (Vec::new(), Vec::new());
    for trio in &mut jobs.trios {
        let Trio { machine, step, .. } = *trio;
        let room = factory.bikes_at_once(machine);
        if room == 1 {
            continue;
        }
        let colour_of = |bike: usize| {
            let order = &floor.bikes[bike].order;
            factory.colour_from(machine, step, order)
        };
        let kind = (machine, step, colour_of(trio.bike));
        let place = kinds.iter().position(|other| *other == kind);
        let place = place.unwrap_or_else(|| {
            let fits = |bike: usize| {
                waits_for(&floor.bikes[bike]) == Some(step) && colour_of(bike) == kind.2
            };
            let bikes = jobs.bikes.iter().map(|(bike, _)| *bike);
            kinds.push(kind);
            counts.push(bikes.filter(|&bike| fits(bike)).count());
            kinds.len() - 1
        });
        trio.together = counts[place].min(room);
    }
}

/// The step that this bike waits for, also if it was stopped there.
fn waits_for(bike: &Bike) -> Option<usize> {
    match bike.state {
        BikeState::WaitingFor { step } | BikeState::Paused { step, .. } => Some(step),
        _ => None,
    }
}

/// Who or what can still come to the job at a large machine that is being put together (D-063). First
/// the other people: each that is free and knows the job, with the bike that is there already. Then
/// the bikes that wait for the same step now and get the same colour, if there is room and material.
/// Nothing: then it starts. The list is written into `jobs`, which has to be empty.
pub fn list_additions(factory: &Factory, floor: &Floor, loading: &Loading, jobs: &mut Jobs) {
    let first = loading.trio;
    let Trio { machine, step, .. } = first;
    if loading.needs_people(factory) {
        let bike = &floor.bikes[first.bike];
        for worker in free_workers(factory, floor) {
            if factory.speed_at(machine, worker, step).is_some() {
                jobs.trios.push(Trio {
                    worker,
                    planned_minutes: loading.minutes_with(factory, worker, bike),
                    ..first
                });
            }
        }
        jobs.bikes.push((first.bike, 0));
        return;
    }
    if !loading.has_room(factory) {
        return;
    }
    let colour_of = |bike: &Bike| factory.colour_from(machine, step, &bike.order);
    let colour = colour_of(&floor.bikes[first.bike]);
    let low = stock::low(factory, floor);
    let last = factory.last_step(machine, step);
    for &place in &floor.unfinished {
        let bike = &floor.bikes[place];
        if waits_for(bike) != Some(step)
            || loading.bikes().any(|other| other == place)
            || colour_of(bike) != colour
            || (low.iter()).any(|&one| stock::is_missing(factory, floor, one, bike, last))
        {
            continue;
        }
        // An equal bike that is on the machine already is not in the list, so this one is offered.
        let equal = floor.equal_before(place).and_then(|equal| {
            let mut offered = jobs.bikes.iter().rev();
            offered.find(|(bike, _)| *bike == equal)
        });
        if let Some(&(_, offered)) = equal {
            jobs.bikes.push((place, offered));
            continue;
        }
        jobs.bikes.push((place, jobs.bikes.len()));
        let with_it = |worker| loading.minutes_with(factory, worker, bike);
        jobs.trios.push(Trio {
            bike: place,
            planned_minutes: loading.people().map(with_it).max().unwrap_or(0),
            ..first
        });
    }
    let in_it = 1 + loading.others.len();
    let together = (in_it + jobs.bikes.len()).min(factory.bikes_at_once(machine));
    for trio in &mut jobs.trios {
        trio.together = together;
    }
}

fn free_workers(factory: &Factory, floor: &Floor) -> Vec<usize> {
    let is_present = |worker: usize| factory.numbers.workers[worker].shift.includes(floor.now);
    (0..floor.worker_is_busy.len())
        .filter(|&worker| !floor.worker_is_busy[worker] && is_present(worker))
        .collect()
}

/// Free machines, without those that change nothing to the choice: of several that do the same and have
/// the same last colour, only the first one in the factory file.
fn different_free_machines(factory: &Factory, floor: &Floor) -> Vec<usize> {
    let mut different: Vec<usize> = Vec::new();
    for (machine, this) in floor.machines.iter().enumerate() {
        let is_the_same = |&other: &usize| {
            floor.machines[other].colour == this.colour && factory.are_alike(floor, other, machine)
        };
        if this.state == MachineState::Free && !different.iter().any(is_the_same) {
            different.push(machine);
        }
    }
    different
}

/// Every repair that could start now: each machine that is broken, has its part and has no
/// mechanic yet, with each free mechanic (D-023).
pub fn possible_repairs(factory: &Factory, floor: &Floor) -> Vec<Repair> {
    let mut repairs = Vec::new();
    for (machine, broken) in waiting_repairs(floor) {
        for mechanic in different_free_mechanics(factory, floor) {
            repairs.push(Repair {
                mechanic,
                machine,
                size: broken.size,
                broken_since: broken.since,
                minutes_left: broken.minutes_left,
            });
        }
    }
    repairs
}

/// The machines that a mechanic could repair now, if one has time.
pub fn waiting_repairs(floor: &Floor) -> impl Iterator<Item = (usize, &Broken)> {
    broken_machines(floor)
        .filter(|(_, broken)| broken.mechanic.is_none() && broken.part_arrives <= floor.now)
}

/// The broken machines, each with its place in the factory file.
pub fn broken_machines(floor: &Floor) -> impl Iterator<Item = (usize, &Broken)> {
    let machines = floor.machines.iter().enumerate();
    machines.filter_map(|(place, machine)| match &machine.state {
        MachineState::Broken(broken) => Some((place, broken)),
        _ => None,
    })
}

/// The mechanics who are there and have nothing to do.
pub fn free_mechanics(factory: &Factory, floor: &Floor) -> Vec<usize> {
    let is_busy = |mechanic: usize| {
        floor.machines.iter().any(|machine| match machine.state {
            MachineState::Broken(broken) => {
                broken.mechanic.is_some_and(|at| at.mechanic == mechanic)
            }
            MachineState::Converting { conversion, .. } => conversion.mechanic == mechanic,
            _ => false,
        })
    };
    let shifts = &factory.numbers.mechanics;
    (0..shifts.len())
        .filter(|&mechanic| shifts[mechanic].includes(floor.now) && !is_busy(mechanic))
        .collect()
}

/// Of several who stay until the same time, only the first one in the factory file: the others change
/// nothing to the choice.
pub fn different_free_mechanics(factory: &Factory, floor: &Floor) -> Vec<usize> {
    let mut mechanics = free_mechanics(factory, floor);
    // Keeps the first one for each end.
    let mut ends = Vec::new();
    mechanics.retain(|&mechanic| {
        let end = factory.numbers.mechanics[mechanic].end;
        let is_new = !ends.contains(&end);
        ends.push(end);
        is_new
    });
    mechanics
}

/// For the tests: each list on its own.
#[cfg(test)]
pub fn possible_jobs(factory: &Factory, floor: &Floor) -> Jobs {
    let mut jobs = Jobs::default();
    list_jobs(factory, floor, &mut jobs);
    jobs
}

#[cfg(test)]
pub fn possible_additions(factory: &Factory, floor: &Floor, loading: &Loading) -> Jobs {
    let mut jobs = Jobs::default();
    list_additions(factory, floor, loading, &mut jobs);
    jobs
}
