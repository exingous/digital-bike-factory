//! What our own mechanics will do next, if nobody helps them and nothing else breaks. Whoever is asked to
//! pay for help must know how it would go without (D-051).
//!
//! Nothing is added up here: a copy of the floor is played on by its own rules, the same functions
//! that the simulator uses. So it is known who goes home at 16:00 and what waits in the queue. Three
//! things are a guess about whoever runs the factory, because he chooses them himself (D-052). Here
//! the shortest repair always goes first, as for the simple rules, no mechanic waits on purpose, and
//! nobody stays when his shift ends or is called in later on.

use crate::choices::{Repair, broken_machines, possible_repairs};
use crate::factory::Factory;
use crate::floor::{Floor, MachineState, MechanicAtWork};
use crate::rules::shortest_repair;
use crate::stays::{cut_short, end_shift};

/// What our own mechanics do for each machine, by its place in the factory file. `None`: never, because
/// there is no mechanic.
pub struct WithoutHelp {
    /// When one of them begins with it. For a machine that is not broken it means nothing.
    pub comes: Vec<Option<u64>>,
    /// When it works again. For most of them that is now.
    pub works_again: Vec<Option<u64>>,
}

/// Plays on until every machine works again.
pub fn without_help(factory: &Factory, floor: &Floor) -> WithoutHelp {
    let mut ahead = only_machines(floor);
    let mut comes = vec![None; ahead.machines.len()];
    let mut works_again = comes.clone();
    loop {
        do_what_is_due(factory, &mut ahead);
        let now = ahead.now;
        for (place, machine) in ahead.machines.iter().enumerate() {
            // `get_or_insert` only writes the first time.
            match machine.state {
                MachineState::Broken(broken) if broken.mechanic.is_some() => {
                    comes[place].get_or_insert(now);
                }
                state if state.is_out() => {}
                _ => {
                    works_again[place].get_or_insert(now);
                }
            }
        }
        let is_all_known = works_again.iter().all(Option::is_some);
        match next_change(factory, &ahead) {
            Some(minute) if !is_all_known => ahead.now = minute,
            _ => return WithoutHelp { comes, works_again },
        }
    }
}

/// A copy with all that the rules about mechanics look at. Copying a week of bikes would take long.
fn only_machines(floor: &Floor) -> Floor {
    Floor {
        machines: floor.machines.clone(),
        worked_until: floor.worked_until.clone(),
        bikes: Vec::new(),
        unfinished: Vec::new(),
        worker_is_busy: Vec::new(),
        works: [Vec::new(), Vec::new()],
        has_left: Vec::new(),
        is_ill: Vec::new(),
        practice: Vec::new(),
        mechanic_is_missing: floor.mechanic_is_missing.clone(),
        worker_until: Vec::new(),
        areas: Vec::new(),
        loading: None,
        carts: Vec::new(),
        stock: Vec::new(),
        lately: Default::default(),
        today: Default::default(),
        ..*floor // the clock and the two closings
    }
}

/// In the order of the simulator: what is done ends, shifts end, and whoever is free begins.
fn do_what_is_due(factory: &Factory, ahead: &mut Floor) {
    let now = ahead.now;
    for machine in &mut ahead.machines {
        let is_done = match machine.state {
            MachineState::Broken(broken) => broken.is_over(now),
            MachineState::Converting { until, .. } | MachineState::Moving { until } => until <= now,
            _ => false,
        };
        if is_done {
            machine.state = MachineState::Free;
        }
    }
    for machine in 0..ahead.machines.len() {
        if cut_short(factory, ahead, machine).is_some() {
            end_shift(ahead, machine, false);
        }
    }
    loop {
        let repairs = possible_repairs(factory, ahead);
        if repairs.is_empty() {
            return;
        }
        begin(ahead, &repairs[shortest_repair(&repairs, |_| 0)]);
    }
}

/// The mechanic begins with this repair now.
pub fn begin(floor: &mut Floor, repair: &Repair) {
    if let MachineState::Broken(broken) = &mut floor.machines[repair.machine].state {
        broken.mechanic = Some(MechanicAtWork {
            mechanic: repair.mechanic,
            since: floor.now,
            until_done: false,
        });
    }
}

/// What is left of the repair at this machine, and the mechanic who does it, or who is on the way.
pub fn repair_going_on(floor: &Floor, machine: usize) -> Option<(Repair, MechanicAtWork)> {
    let MachineState::Broken(broken) = floor.machines[machine].state else {
        return None;
    };
    let at_work = broken.mechanic?;
    let repair = Repair {
        mechanic: at_work.mechanic,
        machine,
        size: broken.size,
        broken_since: broken.since,
        minutes_left: broken.work_left(floor.now),
    };
    Some((repair, at_work))
}

/// The next minute in which something changes for the mechanics: one of them comes, is done or goes
/// home, or a part is there.
pub fn next_change(factory: &Factory, floor: &Floor) -> Option<u64> {
    let now = floor.now;
    let mechanics = &factory.numbers.mechanics;
    let repairs = broken_machines(floor).filter_map(|(_, broken)| match broken.mechanic {
        Some(at_work) if at_work.since > now => Some(at_work.since), // on the way
        Some(at_work) => {
            let done = at_work.since + broken.minutes_left;
            let goes_home = mechanics[at_work.mechanic].end_after(at_work.since);
            Some(if at_work.until_done {
                done
            } else {
                done.min(goes_home)
            })
        }
        None => Some(broken.part_arrives).filter(|&minute| minute > now),
    });
    let conversions = floor
        .machines
        .iter()
        .filter_map(|machine| match machine.state {
            MachineState::Converting { until, .. } | MachineState::Moving { until } => Some(until),
            _ => None,
        });
    // Nobody knows if one who is missing comes back.
    let there = mechanics.iter().zip(&floor.mechanic_is_missing);
    let there = there.filter(|(_, is_missing)| !**is_missing);
    let shifts = there.map(|(shift, _)| shift.next_start(now));
    shifts.chain(repairs).chain(conversions).min()
}
