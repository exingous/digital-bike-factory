//! What can be chosen at one moment. Works from the factory and the floor only, so the list
//! cannot give away anything hidden.

use crate::factory::Factory;
use crate::floor::{Bike, BikeState, Floor, Machine};

/// A job that could start now: this worker, on this bike, at this machine (D-021).
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Trio {
    pub worker: usize,
    /// Its place in `Floor::bikes`.
    pub bike: usize,
    pub machine: usize,
    /// Without the change of colour, which comes on top.
    pub planned_minutes: u64,
    pub paint_change_minutes: u64,
}

/// Every trio that could start now (D-021). It only gets the factory and the floor, so the
/// list cannot give away anything hidden.
pub fn possible_trios(factory: &Factory, floor: &Floor) -> Vec<Trio> {
    let mut trios = Vec::new();
    let workers = free_workers(factory, floor);
    if workers.is_empty() {
        return trios;
    }
    let machines = different_free_machines(factory, floor);
    for (place, bike) in floor.bikes.iter().enumerate() {
        let BikeState::WaitingFor { step } = bike.state else {
            continue;
        };
        for &machine in &machines {
            if factory.numbers.machine_steps[machine] != step {
                continue;
            }
            let paint_change_minutes = paint_change(factory, &floor.machines[machine], bike);
            for &worker in &workers {
                if let Some(planned_minutes) = factory.planned_minutes(worker, step, &bike.order) {
                    trios.push(Trio {
                        worker,
                        bike: place,
                        machine,
                        planned_minutes,
                        paint_change_minutes,
                    });
                }
            }
        }
    }
    trios
}

fn free_workers(factory: &Factory, floor: &Floor) -> Vec<usize> {
    (0..floor.worker_is_busy.len())
        .filter(|&worker| !floor.worker_is_busy[worker] && factory.is_present(worker, floor.now))
        .collect()
}

/// Free machines, without those that change nothing to the choice: of several with the same
/// step and the same last colour, only the first one in the factory file.
fn different_free_machines(factory: &Factory, floor: &Floor) -> Vec<usize> {
    let steps = &factory.numbers.machine_steps;
    let mut different: Vec<usize> = Vec::new();
    for (machine, state) in floor.machines.iter().enumerate() {
        let is_the_same = |&other: &usize| {
            steps[other] == steps[machine] && floor.machines[other].colour == state.colour
        };
        if !state.is_busy && !different.iter().any(is_the_same) {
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
