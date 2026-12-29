//! Converting a machine: a mechanic turns it into one for another step of its family (D-048). For
//! example a table for decals into a test bench, while a test bench waits for its part.
//!
//! Every one that is possible is offered, also where it would be a waste: that is not for the game
//! to say (D-052). Except one: a machine that a sale left as the last one of its step (`changes.rs`) can
//! only go back to that step.
//!
//! A large machine (D-063) is never converted, and nothing becomes one. The ordinary machines of its
//! steps can be. It does count as a machine that its steps keep: every bike can get them there.

use crate::choices::{different_free_mechanics, waiting_repairs};
use crate::factory::Factory;
use crate::floor::{Floor, MachineState};
use crate::outlook::{HOURS, Outlook};

/// The part of the factory file about conversions.
#[derive(Clone)]
#[cfg_attr(feature = "python", derive(pyo3::FromPyObject), pyo3(from_item_all))]
pub struct ConversionRules {
    /// The steps whose machines can become each other. A step is in one family at most.
    pub families: Vec<Vec<usize>>,
    /// Of a mechanic, who does it in one go.
    pub minutes: u64,
    /// A broken machine is missed if it stays broken for so many opening minutes, or more. Only the
    /// expert rule judges by this, see `expert.rs`, and it says nothing about what is possible.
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

impl Conversion {
    /// The step that it leaves, the one that it was made for and the new one. Two machines of the
    /// same kind are the same for whoever chooses.
    pub fn kind(&self, factory: &Factory) -> [usize; 3] {
        let made_for = factory.numbers.machine_steps[self.machine];
        [self.from, made_for, self.to]
    }
}

/// Every conversion that could start now, besides doing nothing: each free machine of a family, to
/// each other step of it, by each free mechanic who can end it before going home. Of the same kind
/// only the first one: the others change nothing to the choice.
pub fn possible_conversions(factory: &Factory, floor: &Floor) -> Vec<Conversion> {
    let numbers = &factory.numbers;
    let Some(rules) = &numbers.conversions else {
        return Vec::new();
    };
    let mut mechanics = different_free_mechanics(factory, floor);
    mechanics
        .retain(|&who| floor.now + rules.minutes <= numbers.mechanics[who].end_after(floor.now));
    let mut conversions: Vec<Conversion> = Vec::new();
    for mechanic in mechanics {
        for (machine, this) in floor.machines.iter().enumerate() {
            if factory.large(machine).is_some() {
                continue;
            }
            let from = this.step;
            let mut families = rules.families.iter();
            let family = families.find(|family| family.contains(&from));
            let (Some(family), MachineState::Free) = (family, this.state) else {
                continue;
            };
            // A machine is not rebuilt while a bike waits beside it for room (D-075): made for the
            // step that the bike waits for, it could block its own way.
            if this.exit_spot.iter().any(|&bike| floor.has_no_place(bike)) {
                continue;
            }
            let stays = factory.stay.contains(&machine);
            let may_become =
                |to: usize| to != from && (!stays || factory.usually_does(machine, to));
            for &to in family.iter().filter(|&&to| may_become(to)) {
                let one = Conversion {
                    mechanic,
                    machine,
                    from,
                    to,
                };
                let is_the_same = |other: &Conversion| {
                    (other.mechanic, other.kind(factory)) == (mechanic, one.kind(factory))
                };
                if !conversions.iter().any(is_the_same) {
                    conversions.push(one);
                }
            }
        }
    }
    conversions
}

/// What a step loses with one of its machines.
const WITHOUT_ONE: [f64; 2] = [-60.0 * HOURS[0], -60.0 * HOURS[1]];

/// Machines at this step that work. Not one that is still being converted, because that can fail.
pub fn how_many_work(factory: &Factory, floor: &Floor, step: usize) -> usize {
    let machines = floor.machines.iter().enumerate();
    let does_it = |place, machine| factory.steps_of(place, machine).contains(&step);
    machines
        .filter(|&(place, machine)| does_it(place, machine) && !machine.state.is_out())
        .count()
}

/// What is known about a conversion that could start. How busy a step is, is said twice: for the next
/// day and for the next week, see `Outlook::busy`.
pub struct Exchange {
    pub conversion: Conversion,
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
    /// Broken machines that the mechanic could repair instead.
    pub repairs_wait: f64,
    /// The old step keeps another machine that works.
    pub keeps_one: bool,
    /// See `Floor::season`: how much is still to come after the next week.
    pub season: u64,
}

impl Exchange {
    pub fn all(factory: &Factory, floor: &Floor, conversions: &[Conversion]) -> Vec<Exchange> {
        let outlook = Outlook::new(factory, floor);
        let minutes = factory
            .numbers
            .conversions
            .as_ref()
            .map_or(0, |rules| rules.minutes) as f64;
        let of = |&conversion: &Conversion| {
            let area = &floor.areas[conversion.to];
            Exchange {
                conversion,
                new_step: outlook.busy(conversion.to, [0.0, 0.0]),
                new_step_with_it: outlook
                    .busy(conversion.to, HOURS.map(|hours| hours * 60.0 - minutes)),
                old_step_without_it: outlook.busy(conversion.from, WITHOUT_ONE),
                blocked_before: area.blocked.len() as f64,
                places_taken: area
                    .places
                    .map_or(0.0, |places| area.taken as f64 / places as f64),
                goes_back: factory.numbers.machine_steps[conversion.machine] == conversion.to,
                repairs_wait: waiting_repairs(floor).count() as f64,
                // This one is free, so it counts too.
                keeps_one: how_many_work(factory, floor, conversion.from) > 1,
                season: floor.season,
            }
        };
        conversions.iter().map(of).collect()
    }
}
