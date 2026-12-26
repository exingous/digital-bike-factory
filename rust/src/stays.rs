//! A mechanic whose shift ends in the middle of a repair (D-051). For more money he can stay until
//! it is done. Else a machine can wait all night for 20 minutes of work. Whoever runs the factory
//! says if he does (D-052): in here is only what law and hours allow.

use crate::call_in::is_rested_if_he_stays;
use crate::choices::Repair;
use crate::factory::Factory;
use crate::floor::{Broken, Floor, MachineState};
use crate::mechanics::repair_going_on;

/// The part of the factory file about mechanics who stay.
#[cfg_attr(feature = "python", derive(pyo3::FromPyObject), pyo3(from_item_all))]
pub struct StayRules {
    /// If more is missing, he has to go home.
    pub at_most_minutes: u64,
    /// In cents.
    pub price_of_an_hour: u64,
}

/// The repair at this machine, if the shift of its mechanic ends now, before it is done. `None`
/// also for one who already stays or was called in: he goes home when it is done.
pub fn cut_short(factory: &Factory, floor: &Floor, machine: usize) -> Option<Repair> {
    let (repair, at_work) = repair_going_on(floor, machine)?; // `?`: no repair, so `None` here too
    let shift = &factory.numbers.mechanics[repair.mechanic];
    let is_over = floor.now >= shift.end_after(at_work.since);
    (is_over && !at_work.until_done).then_some(repair)
}

/// The mechanic of this machine stays until it is repaired, or he goes home and the rest of it
/// waits for the next one.
pub fn end_shift(floor: &mut Floor, machine: usize, he_stays: bool) {
    let now = floor.now;
    let MachineState::Broken(broken) = &mut floor.machines[machine].state else {
        return;
    };
    let Some(at_work) = &mut broken.mechanic else {
        return;
    };
    if he_stays {
        at_work.until_done = true;
        floor.worked_until[at_work.mechanic] = Some(at_work.since + broken.minutes_left);
    } else {
        broken.minutes_left = broken.work_left(now);
        broken.mechanic = None;
    }
}

/// When the mechanic who is at this machine, or on the way to it, has repaired it. `None`: nobody is
/// there, or he goes home before that, or it is not known yet whether he will stay. At midnight it is:
/// nobody comes after him.
pub fn done_at(factory: &Factory, floor: &Floor, broken: &Broken) -> Option<u64> {
    let at_work = broken.mechanic?; // `?`: without a mechanic, `None` is the answer here too
    let shift = &factory.numbers.mechanics[at_work.mechanic];
    let done = at_work.since + broken.minutes_left;
    let end = shift.end_after(at_work.since);
    let is_done = at_work.until_done
        || done <= end
        || shift.end == factory.numbers.open_minutes
            && may_stay(factory, floor, at_work.mechanic, end, done - end);
    is_done.then_some(done)
}

/// Is so little missing at the end of this shift that he may stay? In any case he is done when his next
/// shift begins, which can be at once: some shifts go around the clock.
pub fn may_stay(
    factory: &Factory,
    floor: &Floor,
    mechanic: usize,
    end: u64,
    minutes_left: u64,
) -> bool {
    let shift = &factory.numbers.mechanics[mechanic];
    let is_back = if shift.includes(end) {
        end
    } else {
        shift.next_start(end)
    };
    let done = end + minutes_left;
    let rules = factory.numbers.mechanic_stays.as_ref();
    rules.is_some_and(|rules| minutes_left <= rules.at_most_minutes)
        && done <= is_back
        && is_rested_if_he_stays(factory, floor, mechanic, is_back, done)
}
