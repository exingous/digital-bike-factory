//! How busy the steps will be in the next hours. What converting a machine has to know (D-048).

use crate::factory::Factory;
use crate::facts::work_ahead;
use crate::floor::Floor;
use crate::mechanics::without_help;
use crate::score::open_minutes_between;

/// Each question about how busy a step is gets two answers: for the next day, and for the next week.
/// In opening hours: a day has 16, and a week 5 days.
pub const HOURS: [f64; 2] = [16.0, 80.0];

/// The floor counted once.
pub struct Outlook {
    /// The work still to come at each step, in minutes of a machine at speed 1.0.
    pub ahead: Vec<f64>,
    /// What the machines of each step can do in that time, in minutes: `can_do[0]` in a day.
    can_do: [Vec<f64>; 2],
}

impl Outlook {
    pub fn new(factory: &Factory, floor: &Floor) -> Outlook {
        Outlook::if_out_for(factory, floor, &minutes_out(factory, floor))
    }

    /// If each machine is out for so many opening minutes.
    pub fn if_out_for(factory: &Factory, floor: &Floor, minutes_out: &[f64]) -> Outlook {
        let ahead = work_ahead(factory, floor);
        let can_do = HOURS.map(|hours| {
            let mut minutes = vec![0.0; ahead.len()];
            for (place, (machine, out)) in floor.machines.iter().zip(minutes_out).enumerate() {
                // One that does several steps has a part of its time for each of them.
                for &step in factory.steps_of(place, machine) {
                    let part = factory.usual.part(place, step);
                    minutes[step] += part * (hours * 60.0 - out).max(0.0);
                }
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

/// For how many opening minutes each machine is out if our own mechanics see to them all: until its
/// part is there, one of them is free and the repair is done, see `mechanics.rs`. 0 for a machine
/// that works, and endless without any mechanic.
pub fn minutes_out(factory: &Factory, floor: &Floor) -> Vec<f64> {
    if !floor.machines.iter().any(|machine| machine.state.is_out()) {
        return vec![0.0; floor.machines.len()]; // nothing to play on: saves time
    }
    let open_minutes = factory.numbers.open_minutes;
    let open_until = |minute| open_minutes_between(floor.now, minute, open_minutes) as f64;
    let works_again = without_help(factory, floor).works_again.into_iter();
    works_again
        .map(|minute| minute.map_or(f64::INFINITY, open_until))
        .collect()
}
