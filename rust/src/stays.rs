//! A mechanic whose shift ends in the middle of a repair (D-051). For more money he can stay until
//! it is done. Else a machine can wait all night for 20 minutes of work. Whoever runs the factory
//! says if he does (D-052): in here is only what law and hours allow.

use crate::call_in::is_rested_if_he_stays;
use crate::choices::Repair;
use crate::factory::Factory;
use crate::floor::{Floor, MachineState};
use crate::mechanics::repair_going_on;

/// The part of the factory file about mechanics who stay.
#[derive(Clone)]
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

/// The shift of this mechanic ends now. Is so little missing that he may stay? In any case he is
/// done when his next shift begins, which can be at once: some shifts go around the clock.
pub fn may_stay(factory: &Factory, floor: &Floor, mechanic: usize, minutes_left: u64) -> bool {
    let shift = &factory.numbers.mechanics[mechanic];
    let is_back = if shift.includes(floor.now) {
        floor.now
    } else {
        shift.next_start(floor.now)
    };
    let done = floor.now + minutes_left;
    let rules = factory.numbers.mechanic_stays.as_ref();
    rules.is_some_and(|rules| minutes_left <= rules.at_most_minutes)
        && done <= is_back
        && is_rested_if_he_stays(factory, floor, mechanic, is_back, done)
}
