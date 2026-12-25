//! Converting a machine: a mechanic turns it into one for another step of its family (D-048). For
//! example a table for decals into a test bench, while a test bench waits for its part.
//!
//! It is only offered to a step that misses a machine, and then only with one machine: from the step
//! that will be the least busy without it. A freer choice would be a bad one nearly every time, and
//! an AI that learns by trying would only learn never to convert.

use crate::choices::different_free_mechanics;
use crate::factory::Factory;
use crate::floor::{Floor, MachineState};
use crate::outlook::{HOURS, Outlook, works_again_in};

/// The part of the factory file about conversions.
#[cfg_attr(feature = "python", derive(pyo3::FromPyObject), pyo3(from_item_all))]
pub struct ConversionRules {
    /// The steps whose machines can become each other. A step is in one family at most.
    pub families: Vec<Vec<usize>>,
    /// Of a mechanic, who does it in one go.
    pub minutes: u64,
    /// A broken machine is missed if it stays broken for so many opening minutes, or more.
    pub missed_after_minutes: u64,
}

/// This mechanic could turn this machine from one for the step `from` into one for `to`.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Conversion {
    pub mechanic: usize,
    pub machine: usize,
    pub from: usize,
    pub to: usize,
}

/// The steps with fewer machines than usual: one is broken for long, or was converted. A machine that
/// is being converted counts as one of its new step.
pub fn steps_that_miss_a_machine(factory: &Factory, floor: &Floor) -> Vec<usize> {
    let numbers = &factory.numbers;
    let Some(rules) = &numbers.conversions else {
        return Vec::new();
    };
    let is_there =
        |machine: &usize| works_again_in(factory, floor, *machine) < rules.missed_after_minutes;
    let machines = 0..floor.machines.len();
    let there: Vec<usize> = machines
        .filter(is_there)
        .map(|m| floor.machines[m].step)
        .collect();
    let how_many = |steps: &[usize], step| steps.iter().filter(|&&other| other == step).count();
    (0..numbers.places.len())
        .filter(|&step| how_many(&there, step) < how_many(&numbers.machine_steps, step))
        .collect()
}

/// What can be chosen now, besides doing nothing: at most one conversion for each step in `missing`.
/// None if no mechanic is free who can end it before going home.
pub fn possible_conversions(
    factory: &Factory,
    floor: &Floor,
    missing: &[usize],
) -> Vec<Conversion> {
    let numbers = &factory.numbers;
    let Some(rules) = &numbers.conversions else {
        return Vec::new();
    };
    let ends_in_time =
        |who: &usize| floor.now + rules.minutes <= numbers.mechanics[*who].end_after(floor.now);
    let mut mechanics = different_free_mechanics(factory, floor).into_iter();
    let Some(mechanic) = mechanics.find(ends_in_time) else {
        return Vec::new();
    };
    let outlook = Outlook::new(factory, floor);
    let busy_without = |from| outlook.busy(from, WITHOUT_ONE)[1]; // for 12 hours
    let one_for = |&to: &usize| {
        let family = rules.families.iter().find(|family| family.contains(&to))?;
        let others = family.iter().filter(|&&from| from != to);
        // Of equal ones, `min_by` takes the first.
        let (machine, from) = others
            .filter_map(|&from| Some((free_machine(floor, from)?, from)))
            .min_by(|(_, a), (_, b)| busy_without(*a).total_cmp(&busy_without(*b)))?;
        Some(Conversion {
            mechanic,
            machine,
            from,
            to,
        })
    };
    missing.iter().filter_map(one_for).collect()
}

/// What a step loses with one of its machines.
const WITHOUT_ONE: [f64; 2] = [-60.0 * HOURS[0], -60.0 * HOURS[1]];

/// The first free machine of a step, if another one that works stays there: not a broken one, nor one
/// that is still being converted, because that can fail.
fn free_machine(floor: &Floor, step: usize) -> Option<usize> {
    let works = |machine: &usize| {
        let this = &floor.machines[*machine];
        let is_out = matches!(
            this.state,
            MachineState::Broken(_) | MachineState::Converting { .. }
        );
        this.step == step && !is_out
    };
    let that_work: Vec<usize> = (0..floor.machines.len()).filter(works).collect();
    let is_free = |machine: &usize| floor.machines[*machine].state == MachineState::Free;
    let free = that_work.iter().copied().find(is_free);
    free.filter(|_| that_work.len() > 1)
}

/// What is known about a conversion that could start. How busy a step is, is said twice: for the next
/// 3 hours and for 12, see `Outlook::busy`.
pub struct Exchange {
    pub to: usize,
    /// The step that gets the machine, as it is, and with it.
    pub new_step: [f64; 2],
    pub new_step_with_it: [f64; 2],
    /// The step that it leaves.
    pub old_step_without_it: [f64; 2],
    /// Machines that are blocked because no place is free before the new step.
    pub blocked_before: f64,
    /// Share of the places before the new step.
    pub places_taken: f64,
    /// The machine was converted before, and this is its own step.
    pub goes_back: bool,
}

impl Exchange {
    pub fn all(factory: &Factory, floor: &Floor, conversions: &[Conversion]) -> Vec<Exchange> {
        let outlook = Outlook::new(factory, floor);
        let minutes = factory
            .numbers
            .conversions
            .as_ref()
            .map_or(0, |rules| rules.minutes) as f64;
        let of = |conversion: &Conversion| {
            let area = &floor.areas[conversion.to];
            Exchange {
                to: conversion.to,
                new_step: outlook.busy(conversion.to, [0.0, 0.0]),
                new_step_with_it: outlook
                    .busy(conversion.to, HOURS.map(|hours| hours * 60.0 - minutes)),
                old_step_without_it: outlook.busy(conversion.from, WITHOUT_ONE),
                blocked_before: area.blocked.len() as f64,
                places_taken: area
                    .places
                    .map_or(0.0, |places| area.taken as f64 / places as f64),
                goes_back: factory.numbers.machine_steps[conversion.machine] == conversion.to,
            }
        };
        conversions.iter().map(of).collect()
    }
}
