//! An express part: when a machine breaks for long, its part comes in one to three days. For more money
//! a van brings it in a few hours (D-051).
//!
//! It is asked once, when the machine breaks, and only where the answer matters: the van wins some
//! hours that the factory is open, and the other machines of the step can't do the usual work alone.
//! Asked at every breakdown, an AI that learns by trying would only learn never to pay.

use crate::factory::Factory;
use crate::floor::{Broken, Floor, MachineState, MechanicAtWork};
use crate::outlook::{Outlook, works_again_in};
use crate::score::open_minutes_between;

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
    fn minutes_won(&self, factory: &Factory, floor: &Floor) -> u64 {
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
    let numbers = &factory.numbers;
    let rules = numbers.express_parts.as_ref()?; // `?`: without rules, `None` is the answer here too
    let MachineState::Broken(broken) = floor.machines[machine].state else {
        return None;
    };
    let part = ExpressPart {
        machine,
        arrives: floor.now + rules.minutes,
        instead_of: broken.part_arrives,
    };

    // Another one that is out counts if it works again before the van is there.
    let until_the_van = open_minutes_between(floor.now, part.arrives, numbers.open_minutes);
    let step = floor.machines[machine].step;
    let helps = |&other: &usize| {
        other != machine
            && floor.machines[other].step == step
            && works_again_in(factory, floor, other) <= until_the_van
    };
    let others = (0..floor.machines.len()).filter(helps).count() as u64;
    let is_missed = rules.usual_work[step] > (others * numbers.open_minutes) as f64;
    let wins_enough = part.minutes_won(factory, floor) >= rules.least_minutes_won;
    (wins_enough && is_missed).then_some(part)
}

/// The rule by hand: pay if no other machine can be converted to this step (D-048). Converting is
/// cheaper, and nearly as quick. It is what the expert rule does, and it answers for an AI that never
/// learned this.
pub fn yes_by_hand(factory: &Factory, floor: &Floor, part: &ExpressPart) -> bool {
    !can_be_converted_to(factory, floor.machines[part.machine].step)
}

fn can_be_converted_to(factory: &Factory, step: usize) -> bool {
    let rules = factory.numbers.conversions.as_ref();
    rules.is_some_and(|rules| rules.families.iter().any(|family| family.contains(&step)))
}

/// What is known when a machine could work again sooner for money. Nothing in here says that a van brings
/// a part: who learns to answer this can also answer it for another kind of help.
pub struct Sooner {
    /// Opening minutes.
    pub minutes_won: f64,
    /// In the currency of the factory file.
    pub price: f64,
    /// How busy its step is while it is broken, for 3 hours: see `Outlook::busy`.
    pub busy: f64,
    /// Minutes of repairs at other machines that nothing but the mechanic is missing for, with the rest of
    /// the one that he is busy with. The machine may have to wait for them, however soon its part comes.
    pub repairs_waiting: f64,
    pub can_be_converted_to: bool,
    /// Machines that are blocked because no place is free before its step.
    pub blocked_before: f64,
}

impl Sooner {
    pub fn by_express(factory: &Factory, floor: &Floor, part: &ExpressPart) -> Sooner {
        let numbers = &factory.numbers;
        let step = floor.machines[part.machine].step;
        let price = numbers
            .express_parts
            .as_ref()
            .map_or(0, |rules| rules.price);
        let repair_waiting = |other: usize| match floor.machines[other].state {
            // Whoever stays after the shift is not the one who comes next.
            MachineState::Broken(Broken {
                mechanic: Some(MechanicAtWork { stays: true, .. }),
                ..
            }) => 0,
            MachineState::Broken(broken) if broken.part_arrives <= floor.now => {
                works_again_in(factory, floor, other)
            }
            _ => 0, // it works, or it waits for a part, as the machine in question does
        };
        let machines = 0..floor.machines.len();
        Sooner {
            minutes_won: part.minutes_won(factory, floor) as f64,
            price: price as f64 / 100.0,
            busy: Outlook::new(factory, floor).busy(step, [0.0; 2])[0],
            repairs_waiting: machines.map(repair_waiting).sum::<u64>() as f64,
            can_be_converted_to: can_be_converted_to(factory, step),
            blocked_before: floor.areas[step].blocked.len() as f64,
        }
    }
}
