//! The genetic algorithm and the neural network in `data/` learned before D-052. Then the game
//! offered one conversion at most for each step: the one that the expert rule finds sensible. Among
//! all that are possible they would choose badly, because they have never met the others. So they
//! only get to see what they were shown then.
//!
//! E11-S05 trains them again. Then delete this file, what the compiler complains about, and
//! `unseen` in simulator.rs.

use crate::conversion::{Conversion, Exchange};
use crate::expert::sensible_conversions;
use crate::factory::Factory;
use crate::floor::Floor;
use crate::rules::Rule;

/// This is how they are recognised: they have numbers for the first ten facts about a conversion,
/// and whoever learns now has some for all of `CONVERSION_FACTS`.
pub const CONVERSION_FACTS_THEN: usize = 10;

/// The conversions that they would have been offered, as places in the list.
pub fn offered_then(factory: &Factory, floor: &Floor, conversions: &[Conversion]) -> Vec<usize> {
    let exchanges = Exchange::all(factory, floor, conversions);
    sensible_conversions(factory, floor, &exchanges)
}

/// Did the game ask about these conversions while `rule` gets to see none of them? Then the machines
/// stay as they are, but that is not its answer.
pub fn sees_none(
    rule: &Rule,
    factory: &Factory,
    floor: &Floor,
    conversions: &[Conversion],
) -> bool {
    rule.learned_from_few() && offered_then(factory, floor, conversions).is_empty()
}
