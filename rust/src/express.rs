//! An express part: when a machine breaks for long, its part comes in one to three days. For more money
//! a van brings it in a few hours (D-051).
//!
//! It is asked once, when the machine breaks, and only where the answer matters: the van wins some
//! hours that the factory is open, and the other machines of the step can't do the usual work alone.
//! Asked at every breakdown, an AI that learns by trying would only learn never to pay.

use crate::factory::Factory;
use crate::floor::{Floor, MachineState};
use crate::outlook::is_missed;
use crate::score::open_minutes_between;
use crate::sooner::Sooner;

/// The part of the factory file about express parts.
#[cfg_attr(feature = "python", derive(pyo3::FromPyObject), pyo3(from_item_all))]
pub struct ExpressRules {
    /// From the order until the van is there, day and night.
    pub minutes: u64,
    /// The least that it must win, in opening minutes: below that nobody is asked.
    pub least_minutes_won: u64,
    /// In cents, on top of what the usual part costs.
    pub price: u64,
    /// What a usual day brings to each step, in base minutes.
    pub usual_work: Vec<f64>,
}

/// The part that this machine waits for could come sooner.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct ExpressPart {
    pub machine: usize,
    /// When the van is there.
    pub arrives: u64,
    /// When the usual part is there.
    pub instead_of: u64,
}

impl ExpressPart {
    /// How many opening minutes sooner it is there. What it wins after the last day that brings orders
    /// doesn't count: then hardly anything is left to do.
    pub fn minutes_won(&self, factory: &Factory, floor: &Floor) -> u64 {
        let until = self.instead_of.min(floor.orders_end);
        open_minutes_between(self.arrives, until, factory.numbers.open_minutes)
    }
}

/// The question about a machine that breaks now, or `None` if there is nothing to ask.
pub fn possible_express_part(
    factory: &Factory,
    floor: &Floor,
    machine: usize,
) -> Option<ExpressPart> {
    let rules = factory.numbers.express_parts.as_ref()?; // `?`: without rules, `None` is the answer here too
    let MachineState::Broken(broken) = floor.machines[machine].state else {
        return None;
    };
    let part = ExpressPart {
        machine,
        arrives: floor.now + rules.minutes,
        instead_of: broken.part_arrives,
    };

    let wins_enough = part.minutes_won(factory, floor) >= rules.least_minutes_won;
    let is_missed = is_missed(factory, floor, machine, part.arrives, &rules.usual_work);
    (wins_enough && is_missed).then_some(part)
}

/// The rule by hand: pay if no other machine can be converted to this step (D-048). Converting is
/// cheaper, and nearly as quick. It is what the expert rule does, and it answers for an AI that never
/// learned this.
pub fn yes_by_hand(sooner: &Sooner) -> bool {
    !sooner.can_be_converted_to
}
