//! How busy the steps will be in the next hours. What refusing an order and converting a machine have
//! to know (D-048).

use crate::factory::Factory;
use crate::facts::work_ahead;
use crate::floor::{Floor, MachineState};
use crate::mechanics::without_help;
use crate::score::open_minutes_between;
use crate::stays;

/// Each question about how busy a step is gets two answers: for the next 3 hours, and for 12.
pub const HOURS: [f64; 2] = [3.0, 12.0];

/// The floor counted once.
pub struct Outlook {
    /// The work still to come at each step, in base minutes.
    pub ahead: Vec<f64>,
    /// What the machines of each step can do in that time, in minutes: `can_do[0]` in 3 hours.
    can_do: [Vec<f64>; 2],
}

impl Outlook {
    pub fn new(factory: &Factory, floor: &Floor) -> Outlook {
        let out = |machine| works_again_in(factory, floor, machine) as f64;
        Outlook::if_out_for(factory, floor, out)
    }

    /// If each machine is out for so many opening minutes: `out` gets its place in the factory file.
    pub fn if_out_for(factory: &Factory, floor: &Floor, out: impl Fn(usize) -> f64) -> Outlook {
        let ahead = work_ahead(factory, floor);
        let can_do = HOURS.map(|hours| {
            let mut minutes = vec![0.0; ahead.len()];
            for (machine, this) in floor.machines.iter().enumerate() {
                minutes[this.step] += (hours * 60.0 - out(machine)).max(0.0);
            }
            minutes
        });
        Outlook { ahead, can_do }
    }

    /// The work ahead of a step against what its machines can do, if they could do so many minutes
    /// `more`, or less. 1: they need all of the time for it. Without any machine a step counts as a
    /// quarter of one: it is not endless.
    pub fn busy(&self, step: usize, more: [f64; 2]) -> [f64; 2] {
        [0, 1].map(|n| {
            let quarter = HOURS[n] * 60.0 / 4.0;
            self.ahead[step] / (self.can_do[n][step] + more[n]).max(quarter)
        })
    }
}

/// Can the other machines of its step not do the usual work without this one, until help is there? What it
/// does then would only wait less, and that is worth no money. `usual_work`: what a day brings to each
/// step, in base minutes.
pub fn is_missed(
    factory: &Factory,
    floor: &Floor,
    machine: usize,
    help_arrives: u64,
    usual_work: &[f64],
) -> bool {
    let others = others_at(factory, floor, machine, help_arrives) as u64;
    usual_work[floor.machines[machine].step] > (others * factory.numbers.open_minutes) as f64
}

/// How many other machines do its step when the help for this one is there, as far as anybody knows. One
/// that is out counts if our own mechanics have repaired it by then.
pub fn others_at(factory: &Factory, floor: &Floor, machine: usize, help_arrives: u64) -> usize {
    let until_then = open_minutes_between(floor.now, help_arrives, factory.numbers.open_minutes);
    let out = out_without_help(factory, floor);
    let helps = |&other: &usize| {
        other != machine
            && floor.machines[other].step == floor.machines[machine].step
            && out[other] <= until_then as f64
    };
    (0..floor.machines.len()).filter(helps).count()
}

/// For how many opening minutes each machine is out if our own mechanics see to them all. That counts the
/// time until one of them is free, which `works_again_in` does not. Endless without any mechanic.
pub fn out_without_help(factory: &Factory, floor: &Floor) -> Vec<f64> {
    let open_minutes = factory.numbers.open_minutes;
    let open_until = |minute| open_minutes_between(floor.now, minute, open_minutes) as f64;
    let works_again = without_help(factory, floor).works_again.into_iter();
    works_again
        .map(|minute| minute.map_or(f64::INFINITY, open_until))
        .collect()
}

/// In how many opening minutes a machine works again, if a mechanic were free for it now. 0 for most of
/// them.
pub fn works_again_in(factory: &Factory, floor: &Floor, machine: usize) -> u64 {
    match floor.machines[machine].state {
        MachineState::Broken(broken) => {
            let open_until =
                |end| open_minutes_between(floor.now, end, factory.numbers.open_minutes);
            // Of a repair that ends in the night, only the part before midnight counts.
            let work = match stays::done_at(factory, floor, &broken) {
                Some(done) => open_until(done),
                None => broken.work_left(floor.now),
            };
            open_until(broken.part_arrives) + work
        }
        MachineState::Converting { until, .. } => until - floor.now,
        MachineState::Free | MachineState::InWork | MachineState::Blocked => 0,
    }
}
