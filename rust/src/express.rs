//! An express part: when a machine breaks for long, its part comes in one to three days. For more money
//! a van brings it in a few hours (D-051).

use crate::factory::Factory;
use crate::floor::{Floor, MachineState};

/// The part of the factory file about express parts.
#[derive(Clone)]
#[cfg_attr(feature = "python", derive(pyo3::FromPyObject), pyo3(from_item_all))]
pub struct ExpressRules {
    /// From the order until the van is there, day and night.
    pub minutes: u64,
    /// In cents, on top of what the usual part costs.
    pub price: u64,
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

/// What a van could bring for this machine, if it waits for a part that would come later than the
/// van.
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
        arrives: (floor.now + rules.minutes).max(broken.not_before),
        instead_of: broken.part_arrives,
    };
    (part.arrives < part.instead_of).then_some(part)
}
