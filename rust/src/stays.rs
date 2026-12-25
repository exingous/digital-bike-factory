//! The mechanic finishes the repair he began (D-051). When his shift ends and little is missing, he
//! stays until it is done, and is paid more for that. Else a machine would wait all night for 20
//! minutes of work. It is a rule of the factory: nobody is asked.

use crate::choices::{broken_machines, different_free_mechanics};
use crate::factory::{Factory, Shift};
use crate::floor::{Broken, Floor};

/// The part of the factory file about mechanics who stay.
#[cfg_attr(feature = "python", derive(pyo3::FromPyObject), pyo3(from_item_all))]
pub struct StayRules {
    /// If more is missing, he goes home, and the repair waits for the next mechanic.
    pub at_most_minutes: u64,
    /// In cents.
    pub price_of_an_hour: u64,
}

/// Does he stay for the last minutes of a repair, now that his shift is over? Only if the repair would
/// wait without him, or another one would: if a mechanic is there who has nothing else to do, that one
/// goes on with it at the usual wage.
pub fn stays(factory: &Factory, floor: &Floor, shift: &Shift, minutes_left: u64) -> bool {
    let nobody_goes_on = different_free_mechanics(factory, floor).is_empty();
    let waits =
        |(_, other): (usize, &Broken)| other.mechanic.is_none() && other.part_arrives <= floor.now;
    is_short_enough(factory, shift, floor.now, minutes_left)
        && (nobody_goes_on || broken_machines(floor).any(waits))
}

/// When the mechanic who is at this machine has repaired it. `None`: nobody is there, or he goes home
/// before that, or it is not known yet whether he will stay. At midnight it is: nobody comes after him.
pub fn done_at(factory: &Factory, now: u64, broken: &Broken) -> Option<u64> {
    let at_work = broken.mechanic?; // `?`: without a mechanic, `None` is the answer here too
    let shift = &factory.numbers.mechanics[at_work.mechanic];
    let done = now + broken.work_left(now);
    let end = shift.end_after(at_work.since);
    let is_done = done <= end
        || at_work.stays
        || shift.end == factory.numbers.open_minutes
            && is_short_enough(factory, shift, end, done - end);
    is_done.then_some(done)
}

/// Is so little missing at the end of this shift that he may stay? In any case he is done when his next
/// shift begins, which can be at once: some shifts go around the clock.
fn is_short_enough(factory: &Factory, shift: &Shift, end: u64, minutes_left: u64) -> bool {
    let is_back = if shift.includes(end) {
        end
    } else {
        shift.next_start(end)
    };
    let rules = factory.numbers.mechanic_stays.as_ref();
    rules.is_some_and(|rules| minutes_left <= rules.at_most_minutes)
        && end + minutes_left <= is_back
}
