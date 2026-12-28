//! Waiting on purpose. A job or a repair could start, and whoever runs the factory starts nothing
//! more now, for example to keep people for a paint tunnel that needs four of them. Only where the
//! factory file allows it.
//!
//! - **The answer** is one more beside the jobs: nothing more now. Before that, everything that is
//!   wanted can be started, one after the other. Whoever is still free then, and could do one of
//!   the jobs that are left, waits on purpose. The same for the mechanics, before the jobs: when
//!   they wait, the jobs are still asked about.
//! - **It counts until something changes**: a job or a repair ends, a bike arrives, a cart comes,
//!   a machine breaks, a shift begins, or somebody who waits goes home. Then the question comes
//!   again. So nothing is asked twice in a minute, the clock always goes on, and a run ends also
//!   for somebody who never starts anything.
//! - **Whoever never learned it never waits.** Neither do the rules made by people. What the
//!   others know about the next hours is in later.rs.

use crate::factory::Factory;

#[derive(Clone, Copy, Debug, PartialEq)]
pub enum Person {
    Worker(usize),
    Mechanic(usize),
}

impl Person {
    pub fn is_worker(self) -> bool {
        matches!(self, Person::Worker(_))
    }
}

/// Who waits now, and which question got "nothing more now" for an answer. The simulator asks that
/// one again when something has changed.
#[derive(Clone, Default)]
pub struct Waiting {
    pub people: Vec<Person>,
    pub no_more_jobs: bool,
    pub no_more_repairs: bool,
}

impl Waiting {
    /// When the first of those who wait goes home.
    pub fn first_end(&self, factory: &Factory, now: u64) -> Option<u64> {
        let ends = self.people.iter().map(|&person| match person {
            Person::Worker(worker) => factory.numbers.workers[worker].shift.end_after(now),
            Person::Mechanic(mechanic) => factory.numbers.mechanics[mechanic].end_after(now),
        });
        ends.filter(|&end| end > now).min() // never the same minute again
    }
}
