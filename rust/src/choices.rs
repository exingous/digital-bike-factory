//! What can be chosen at one moment. Works from the factory and the floor only, so the list
//! cannot give away anything hidden.

use crate::factory::Factory;
use crate::floor::{Bike, BikeState, Broken, Floor, Machine, MachineState};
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
pub fn possible_jobs(factory: &Factory, floor: &Floor) -> Jobs {
    let mut jobs = Jobs::default();
    let workers = free_workers(factory, floor);
    if workers.is_empty() {
        return jobs;
    }
    let machines = different_free_machines(floor);
    // Who could work at which free machine, one step after the other. Looked up once, and not again for
    // each bike that waits for the step. At most steps nothing can start now.
    let mut pairs = Vec::with_capacity(machines.len() * workers.len());
    let steps = 0..factory.numbers.base_minutes[0].len();
    let pairs_of_step: Vec<Range<usize>> = steps
        .map(|step| {
            let start = pairs.len();
            let is_able = |&&it: &&usize| factory.numbers.workers[it].speeds[step].is_some();
            for &machine in &machines {
                if floor.machines[machine].step == step {
                    pairs.extend(workers.iter().filter(is_able).map(|&it| (machine, it)));
                }
            }
            start..pairs.len()
        })
        .collect();
    // Room for a usual choice, so that the lists rarely have to move while they grow.
    jobs.trios.reserve(64);
    jobs.bikes.reserve(32);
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
        let is_missing = |&material: &usize| stock::is_missing(factory, floor, material, bike);
        if low.iter().any(is_missing) {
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
        jobs.bikes.push((place, jobs.bikes.len()));
        for &(machine, worker) in pairs {
            if let Some(planned_minutes) = planned_minutes(factory, bike, step, worker) {
                jobs.trios.push(Trio {
                    worker,
                    bike: place,
                    machine,
                    step,
                    planned_minutes,
                    paint_change_minutes: paint_change(factory, &floor.machines[machine], bike),
                });
            }
        }
    }
    jobs
}

/// A paused job only needs its rest.
fn planned_minutes(factory: &Factory, bike: &Bike, step: usize, worker: usize) -> Option<u64> {
    match bike.state {
        BikeState::Paused {
            minutes_left,
            worker: before,
            ..
        } => factory.minutes_for_rest(worker, step, minutes_left, before),
        _ => factory.planned_minutes(worker, step, &bike.order),
    }
}

fn free_workers(factory: &Factory, floor: &Floor) -> Vec<usize> {
    let is_present = |worker: usize| factory.numbers.workers[worker].shift.includes(floor.now);
    (0..floor.worker_is_busy.len())
        .filter(|&worker| !floor.worker_is_busy[worker] && is_present(worker))
        .collect()
}

/// Free machines, without those that change nothing to the choice: of several with the same
/// step and the same last colour, only the first one in the factory file.
fn different_free_machines(floor: &Floor) -> Vec<usize> {
    let mut different: Vec<usize> = Vec::new();
    for (machine, this) in floor.machines.iter().enumerate() {
        let is_the_same = |&other: &usize| {
            let other = &floor.machines[other];
            (other.step, other.colour) == (this.step, this.colour)
        };
        if this.state == MachineState::Free && !different.iter().any(is_the_same) {
            different.push(machine);
        }
    }
    different
}

/// The first colour on a machine is free, and so is a bike without a colour (D-025).
fn paint_change(factory: &Factory, machine: &Machine, bike: &Bike) -> u64 {
    match (machine.colour, bike.order.colour) {
        (Some(last), Some(next)) if last != next => factory.numbers.paint_change_minutes,
        _ => 0,
    }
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
