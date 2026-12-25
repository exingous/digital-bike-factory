//! Call in the mechanic who is at home (D-051): a machine has broken, no part is missing, and our own
//! mechanic has other repairs to do first. For more money another one comes within the hour, does this
//! one repair and goes home.
//!
//! It is asked once, when the machine breaks, and as for an express part only where the answer matters:
//! he wins some hours that the factory is open, and the other machines of the step can't do the usual work
//! alone. And only if he is rested: that is `comes` below.

use crate::factory::{Factory, MINUTES_PER_DAY};
use crate::floor::{Floor, MachineState};
use crate::money::minutes_at;
use crate::outlook::is_missed;
use crate::score::open_minutes_between;

/// The part of the factory file about mechanics who are called in.
#[cfg_attr(feature = "python", derive(pyo3::FromPyObject), pyo3(from_item_all))]
pub struct CallRules {
    /// From the call until he is there.
    pub minutes: u64,
    /// The least that a call must win, in opening minutes: below that nobody is asked.
    pub least_minutes_won: u64,
    /// He is paid for so long, also if the repair takes less.
    pub paid_at_least_minutes: u64,
    /// In cents.
    pub price_of_an_hour: u64,
    /// The rest that a mechanic needs between two days of work.
    pub rest_minutes: u64,
    /// What a usual day brings to each step, in base minutes.
    pub usual_work: Vec<f64>,
}

impl CallRules {
    /// In cents. Everybody sees how long a repair takes, so it is known before he is called.
    pub fn price(&self, call: &Call) -> u64 {
        let paid = call.repair_minutes.max(self.paid_at_least_minutes);
        minutes_at(paid, self.price_of_an_hour)
    }
}

/// This mechanic could be called in for this machine.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Call {
    pub machine: usize,
    pub mechanic: usize,
    pub arrives: u64,
    /// When our own mechanic would come, as far as anybody knows now.
    pub instead_of: u64,
    pub repair_minutes: u64,
}

impl Call {
    /// How many opening minutes sooner the machine works again. What it wins after the last day that
    /// brings orders doesn't count: then hardly anything is left to do.
    pub fn minutes_won(&self, factory: &Factory, floor: &Floor) -> u64 {
        let until = (self.instead_of + self.repair_minutes).min(floor.orders_end);
        let works_again = self.arrives + self.repair_minutes;
        open_minutes_between(works_again, until, factory.numbers.open_minutes)
    }
}

/// The question about a machine that breaks now, or `None` if there is nothing to ask.
pub fn possible_call(factory: &Factory, floor: &Floor, machine: usize) -> Option<Call> {
    let rules = factory.numbers.mechanic_called_in.as_ref()?; // `?`: without rules, `None` is the answer here too
    let MachineState::Broken(broken) = floor.machines[machine].state else {
        return None;
    };
    if broken.part_arrives > floor.now {
        return None; // nobody can repair it now: that is a question for a van
    }
    let repair_minutes = broken.minutes_left;
    let who = 0..factory.numbers.mechanics.len();
    let can_come = who.filter_map(|who| Some((comes(factory, floor, who, repair_minutes)?, who)));
    let (arrives, mechanic) = can_come.min()?; // the soonest; of equal ones, the first in the file
    let call = Call {
        machine,
        mechanic,
        arrives,
        instead_of: our_own_comes(factory, floor, machine, repair_minutes),
        repair_minutes,
    };
    let wins_enough = call.minutes_won(factory, floor) >= rules.least_minutes_won;
    let is_missed = is_missed(factory, floor, machine, arrives, &rules.usual_work);
    (wins_enough && is_missed).then_some(call)
}

/// When this mechanic could be here, or `None` if he can't be called: he is at work, he would not be
/// rested, or he would not be done when the factory closes. Either he works longer today, or he comes
/// before his next shift: then he has rested since the last one, and is done when it begins.
fn comes(factory: &Factory, floor: &Floor, mechanic: usize, repair_minutes: u64) -> Option<u64> {
    let rules = factory.numbers.mechanic_called_in.as_ref()?;
    let shift = &factory.numbers.mechanics[mechanic];
    let worked_until = floor.worked_until[mechanic];
    if shift.includes(floor.now) || worked_until.is_some_and(|until| until > floor.now) {
        return None;
    }
    let closes = floor.now - floor.now % MINUTES_PER_DAY + factory.numbers.open_minutes;
    let next_shift = shift.next_start(floor.now);
    let arrives = floor.now + rules.minutes;
    let done = arrives + repair_minutes;
    if done <= closes && can_work_longer(rules, next_shift, worked_until, done) {
        return Some(arrives);
    }
    // The same hours every day, so his last shift ended a day before the next one will.
    let next_end = next_shift + shift.end - shift.start;
    let rested_from_shift = (next_end + rules.rest_minutes).saturating_sub(MINUTES_PER_DAY);
    let rested = worked_until.map_or(0, |until| until + rules.rest_minutes);
    let arrives = arrives.max(rested_from_shift).max(rested);
    (arrives + repair_minutes <= next_shift.min(closes)).then_some(arrives)
}

/// May he work until `done` on the day of his last shift? Only once between two rests, whether he stays
/// or is called in, and he must be rested when his next shift begins.
fn can_work_longer(
    rules: &CallRules,
    next_shift: u64,
    worked_until: Option<u64>,
    done: u64,
) -> bool {
    let rested_before = |until| until + rules.rest_minutes + MINUTES_PER_DAY <= next_shift;
    worked_until.is_none_or(rested_before) && done + rules.rest_minutes <= next_shift
}

/// The same for a mechanic who stays to end a repair. Where nobody is called in, nothing is said about
/// rest.
pub fn is_rested_if_he_stays(
    factory: &Factory,
    floor: &Floor,
    mechanic: usize,
    next_shift: u64,
    done: u64,
) -> bool {
    let rules = factory.numbers.mechanic_called_in.as_ref();
    rules.is_none_or(|rules| can_work_longer(rules, next_shift, floor.worked_until[mechanic], done))
}

/// When one of our own mechanics has time for this machine. First they end what they have begun, and
/// repair what waits and doesn't take longer than this one. It is a guess: what breaks later may go
/// first too.
fn our_own_comes(factory: &Factory, floor: &Floor, machine: usize, repair_minutes: u64) -> u64 {
    let mut begun = Vec::new();
    let mut waiting = Vec::new();
    for (place, this) in floor.machines.iter().enumerate() {
        match this.state {
            MachineState::Broken(broken)
                if place != machine && broken.part_arrives <= floor.now =>
            {
                match broken.mechanic {
                    None if broken.minutes_left <= repair_minutes => {
                        waiting.push(broken.minutes_left);
                    }
                    // Whoever stays or was called in goes home after it.
                    Some(at_work) if !at_work.until_done => begun.push(broken.work_left(floor.now)),
                    _ => {}
                }
            }
            MachineState::Converting { until, .. } => begun.push(until - floor.now),
            _ => {}
        }
    }
    begun.sort_unstable(); // the shortest first, in both
    waiting.sort_unstable();
    let mut before = [begun, waiting].concat(); // the minutes left of each piece of work

    // Minute by minute: whoever is on shift works on one of them.
    let on_shift = |minute| {
        let shifts = factory.numbers.mechanics.iter();
        shifts.filter(|shift| shift.includes(minute)).count()
    };
    let mut minute = floor.now;
    loop {
        before.retain(|&left| left > 0);
        let mechanics = on_shift(minute);
        if mechanics > before.len() {
            return minute;
        }
        for left in before.iter_mut().take(mechanics) {
            *left -= 1;
        }
        minute += 1;
    }
}
