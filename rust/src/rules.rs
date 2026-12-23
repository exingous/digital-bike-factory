//! Simple ways to choose. A rule gets what can be seen and the possible trios (or repairs), and
//! answers with the place of its favourite in that list.

use crate::choices::{Repair, Trio};
use crate::factory::Factory;
use crate::floor::Floor;

/// Any function of this shape can give out the jobs.
pub type Rule = fn(&Factory, &Floor, &[Trio]) -> usize;

pub fn by_name(name: &str) -> Result<Rule, String> {
    match name {
        "closest-deadline" => Ok(closest_deadline),
        _ => Err(format!("unknown rule '{name}' (known: closest-deadline)")),
    }
}

/// Closest deadline first, then the fastest worker at that step. Remaining ties go to: no
/// change of paint colour, the bike that arrived first, then the worker and the machine that
/// come first in the factory file.
pub fn closest_deadline(factory: &Factory, floor: &Floor, trios: &[Trio]) -> usize {
    let deadline = |trio: &Trio| floor.bikes[trio.bike].order.deadline;
    let speed = |trio: &Trio| {
        let step = factory.numbers.machine_steps[trio.machine];
        factory.numbers.workers[trio.worker].speeds[step].unwrap_or(0.0)
    };
    let mut best = 0;
    for place in 1..trios.len() {
        let (new, old) = (&trios[place], &trios[best]);
        // Each `then` only counts if everything before it is equal.
        let order = deadline(new)
            .cmp(&deadline(old))
            .then(speed(old).total_cmp(&speed(new))) // old and new swapped: high speed first
            .then(new.paint_change_minutes.cmp(&old.paint_change_minutes))
            .then(new.bike.cmp(&old.bike))
            .then(new.worker.cmp(&old.worker))
            .then(new.machine.cmp(&old.machine));
        if order.is_lt() {
            best = place;
        }
    }
    best
}

/// The machine that broke first is repaired first, also when its repair was already begun.
/// Ties go to the machine, then the mechanic, that comes first in the factory file.
pub fn broken_first(_factory: &Factory, _floor: &Floor, repairs: &[Repair]) -> usize {
    let mut best = 0;
    for place in 1..repairs.len() {
        if repairs[place].broken_since < repairs[best].broken_since {
            best = place;
        }
    }
    best
}
