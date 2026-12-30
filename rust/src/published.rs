//! The genetic algorithm and the neural network in `data/` learned before D-052. Then the game
//! offered one conversion at most for each step: the one that the expert rule finds sensible. Among
//! all that are possible they would choose badly, because they have never met the others. So they
//! only get to see what they were shown then. Some facts had another scale too, because orders were
//! due after hours and not after weeks (D-061), and one fact about colours was not there.
//!
//! E11-S05 trains them again. Then delete this file, what the compiler complains about, and
//! `unseen` in simulator.rs.

use crate::conversion::{Conversion, Exchange};
use crate::expert::sensible_conversions;
use crate::factory::Factory;
use crate::facts::{CONVERSION_FACTS, Fact, JOB_FACTS, Job, Mending, REPAIR_FACTS};
use crate::floor::Floor;
use crate::rules::Rule;
use std::sync::LazyLock;

/// Of the facts that they learned from, see `fingerprint.rs`. It was made in another way than today's.
pub const FACTS_FINGERPRINT: &str = "9e317c0d70c5";

/// This is how they are recognised: they have numbers for the first ten facts about a conversion,
/// and whoever learns now has some for all of `CONVERSION_FACTS`.
pub const CONVERSION_FACTS_THEN: usize = 10;

/// They don't know the last fact about a job: how many bikes on their way to Paint have its colour.
pub const JOB_FACTS_KNOWN_THEN: usize = JOB_FACTS.len() - 1;

/// How many facts they have never met.
pub const NEW_FACTS: usize =
    JOB_FACTS.len() - JOB_FACTS_KNOWN_THEN + CONVERSION_FACTS.len() - CONVERSION_FACTS_THEN;

/// What these facts were divided by then, and their limits. How busy a step is was said for 3 hours
/// and for 12, and now for a day and for a week: that is only nearly the same.
#[rustfmt::skip]
const SCALES_THEN: &[(&str, f64, (f64, f64))] = &[
    ("time to spare after work and ways", 60.0, (-2.0, 4.0)),
    ("time to spare, compared with the work left", 1.0, (-3.0, 3.0)),
    ("all the work in the factory", 6000.0, (0.0, 3.0)),
    ("all the work still to come at its step", 480.0, (0.0, 3.0)),
    ("how busy the new step is for a day", 1.0, (0.0, 4.0)),
    ("how busy the new step is with the machine for a day", 1.0, (0.0, 4.0)),
    ("how busy the old step is without the machine for a day", 1.0, (0.0, 4.0)),
];

/// Of all the facts that they learned from, for a file of weights, where each has its name.
pub fn names_of_the_facts() -> std::collections::BTreeSet<&'static str> {
    let jobs = JOB_FACTS_THEN.iter().map(|fact| fact.name);
    let repairs = REPAIR_FACTS_THEN.iter().map(|fact| fact.name);
    let conversions = FACTS_ABOUT_CONVERSIONS_THEN.iter().map(|fact| fact.name);
    jobs.chain(repairs).chain(conversions).collect()
}

// `LazyLock` makes each list once, when somebody asks for it first.
pub static JOB_FACTS_THEN: LazyLock<Vec<Fact<Job>>> =
    LazyLock::new(|| then(&JOB_FACTS[..JOB_FACTS_KNOWN_THEN]));
pub static REPAIR_FACTS_THEN: LazyLock<Vec<Fact<Mending>>> = LazyLock::new(|| then(REPAIR_FACTS));
pub static FACTS_ABOUT_CONVERSIONS_THEN: LazyLock<Vec<Fact<Exchange>>> =
    LazyLock::new(|| then(&CONVERSION_FACTS[..CONVERSION_FACTS_THEN]));

fn then<Of>(facts: &[Fact<Of>]) -> Vec<Fact<Of>> {
    let scale_of = |fact: &Fact<Of>| {
        let known = SCALES_THEN.iter().find(|(name, ..)| *name == fact.name);
        known.map_or(
            (fact.divided_by, fact.limits),
            |&(_, divided_by, limits)| (divided_by, limits),
        )
    };
    let as_then = |fact: &Fact<Of>| {
        let (divided_by, limits) = scale_of(fact);
        fact.with_scale(divided_by, limits)
    };
    facts.iter().map(as_then).collect()
}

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
