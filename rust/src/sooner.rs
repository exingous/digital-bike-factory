//! "Pay so much to have this machine back so many hours sooner?" One question, whatever the money is for: a
//! van that brings a part (`express.rs`) or a mechanic who is called in from home (`call_in.rs`). So
//! whoever learns to answer it learns from both (D-051).

use crate::call_in::Call;
use crate::express::ExpressPart;
use crate::factory::Factory;
use crate::floor::Floor;
use crate::outlook::{Outlook, others_at, out_without_help, works_again_in};

/// What is known when a machine could work again sooner for money. Nothing in here names the kind of help.
pub struct Sooner {
    /// Opening minutes.
    pub minutes_won: f64,
    /// In the currency of the factory file.
    pub price: f64,
    /// How busy its step is without it, for 3 hours: see `Outlook::busy`.
    pub busy: f64,
    /// How busy a usual day keeps the other machines of its step that work when the help comes. It is
    /// above 1, or nobody would be asked. No other machine counts as a quarter of one, as in `Outlook::busy`.
    pub others_on_a_usual_day: f64,
    /// Another machine can be converted to its step, which is cheaper. Only for one that is out for long.
    pub can_be_converted_to: bool,
}

impl Sooner {
    /// A van brings its part.
    pub fn by_express(factory: &Factory, floor: &Floor, part: &ExpressPart) -> Sooner {
        let rules = factory.numbers.express_parts.as_ref();
        let step = floor.machines[part.machine].step;
        let usual_work = rules.map_or(0.0, |rules| rules.usual_work[step]);
        Sooner {
            minutes_won: part.minutes_won(factory, floor) as f64,
            price: rules.map_or(0, |rules| rules.price) as f64 / 100.0,
            others_on_a_usual_day: usual_work
                / others_can_do(factory, floor, part.machine, part.arrives),
            ..Sooner::without(factory, floor, part.machine)
        }
    }

    /// A mechanic who is at home is called in.
    pub fn by_call(factory: &Factory, floor: &Floor, call: &Call) -> Sooner {
        let rules = factory.numbers.mechanic_called_in.as_ref();
        let step = floor.machines[call.machine].step;
        let usual_work = rules.map_or(0.0, |rules| rules.usual_work[step]);
        Sooner {
            minutes_won: call.minutes_won(factory, floor) as f64,
            price: rules.map_or(0, |rules| rules.price(call)) as f64 / 100.0,
            others_on_a_usual_day: usual_work
                / others_can_do(factory, floor, call.machine, call.arrives),
            ..Sooner::without(factory, floor, call.machine)
        }
    }

    /// What the factory looks like without this machine, whatever the help is. The rest is 0.
    fn without(factory: &Factory, floor: &Floor, machine: usize) -> Sooner {
        let step = floor.machines[machine].step;
        let out = works_again_in(factory, floor, machine);
        let mut minutes_out = out_without_help(factory, floor);
        minutes_out[machine] = f64::INFINITY;
        let conversions = factory.numbers.conversions.as_ref();
        Sooner {
            minutes_won: 0.0,
            price: 0.0,
            busy: Outlook::if_out_for(factory, floor, |any| minutes_out[any]).busy(step, [0.0; 2])
                [0],
            others_on_a_usual_day: 0.0,
            can_be_converted_to: conversions.is_some_and(|rules| {
                out >= rules.missed_after_minutes
                    && rules.families.iter().any(|family| family.contains(&step))
            }),
        }
    }
}

/// Base minutes a day of the other machines of its step that work when the help comes.
fn others_can_do(factory: &Factory, floor: &Floor, machine: usize, arrives: u64) -> f64 {
    let others = others_at(factory, floor, machine, arrives) as f64;
    others.max(0.25) * factory.numbers.open_minutes as f64
}
