//! "Pay so much to have this machine back so many hours sooner?" One question, whatever the money
//! is for: a van that brings a part (`express.rs`), a mechanic who is called in from home
//! (`call_in.rs`) or one who stays when his shift ends (`stays.rs`). So whoever learns to answer it
//! learns from all three (D-051).
//!
//! It is asked whenever one of them is possible, also where a yes would be a waste: that is not for
//! the game to say (D-052).

use crate::call_in::Call;
use crate::choices::{Repair, waiting_repairs};
use crate::express::ExpressPart;
use crate::factory::Factory;
use crate::floor::Floor;
use crate::mechanics::without_help;
use crate::money::minutes_at;
use crate::outlook::{Outlook, minutes_out};
use crate::score::open_minutes_between;
use crate::seasons::USUAL;
use crate::world::AS_IN_THE_FILE;

/// What money can do now for a broken machine.
#[derive(Clone, Copy, Debug, PartialEq)]
pub enum Help {
    Express(ExpressPart),
    Call(Call),
    /// The shift of the mechanic who does this repair ends now, and he may stay until it is done.
    Stay(Repair),
}

impl Help {
    pub fn machine(&self) -> usize {
        match self {
            Help::Express(part) => part.machine,
            Help::Call(call) => call.machine,
            Help::Stay(repair) => repair.machine,
        }
    }
}

/// What is known about it. Nothing in here names the kind of help.
pub struct Sooner {
    /// Opening minutes. What is won after the last day that brings orders doesn't count: then
    /// hardly anything is left to do.
    pub minutes_won: f64,
    /// In the currency of the factory file.
    pub price: f64,
    /// How busy its step is without it, for a day: see `Outlook::busy`.
    pub busy: f64,
    /// How busy a usual day of this season keeps the other machines of its step that work when the
    /// help comes. No other machine counts as a quarter of one, as in `Outlook::busy`.
    pub others_on_a_usual_day: f64,
    /// A machine of another step can be converted to its step.
    pub can_be_converted_to: bool,
    /// Other machines that could be repaired now, if a mechanic had time.
    pub other_repairs_wait: f64,
}

impl Sooner {
    pub fn new(factory: &Factory, floor: &Floor, help: &Help) -> Sooner {
        let numbers = &factory.numbers;
        let machine = help.machine();
        let step = floor.machines[machine].step;
        // When the help is there, then from when until when the machine works thanks to it, and the
        // price in cents.
        let (there, from, until, price) = match help {
            Help::Express(part) => {
                let price = numbers.express_parts.as_ref().map(|rules| rules.price);
                (part.arrives, part.arrives, part.instead_of, price)
            }
            Help::Call(call) => {
                let price = numbers.mechanic_called_in.as_ref();
                let price = price.map(|rules| rules.price(call));
                let [done, else_done] =
                    [call.arrives, call.instead_of].map(|minute| minute + call.repair_minutes);
                (call.arrives, done, else_done, price)
            }
            Help::Stay(repair) => {
                let price = numbers.mechanic_stays.as_ref();
                // Our own mechanic, so today's wages count (`world.rs`).
                let wages = floor.today.wages();
                let price = price.map(|r| {
                    let usual = minutes_at(repair.minutes_left, r.price_of_an_hour);
                    (usual * wages + 500) / AS_IN_THE_FILE
                });
                let done = floor.now + repair.minutes_left;
                let else_done = without_help(factory, floor).works_again[machine];
                (floor.now, done, else_done.unwrap_or(done), price)
            }
        };
        let until = until.min(floor.orders_end);
        let mut minutes_out = minutes_out(factory, floor);
        minutes_out[machine] = f64::INFINITY; // so it is not one of the others either
        let until_then = open_minutes_between(floor.now, there, numbers.open_minutes) as f64;
        // The machine itself is out, so it is not in here.
        let others = floor.machines.iter().zip(&minutes_out).enumerate();
        let others = others.filter(|(_, (_, out))| **out <= until_then);
        let count_for: f64 =
            (others.map(|(place, (other, _))| factory.counts_for(place, other, step))).sum();
        let others_can_do = count_for.max(0.25) * numbers.open_minutes as f64;
        // The division first: in a usual season that is exactly 1, and nothing changes.
        let usual_work = numbers.usual_work[step] * (floor.season as f64 / USUAL as f64);
        let outlook = Outlook::if_out_for(factory, floor, &minutes_out);
        let others_wait = waiting_repairs(floor).filter(|&(other, _)| other != machine);
        // The machine that it is made of is an ordinary one.
        let mut families = numbers.conversions.iter().flat_map(|rules| &rules.families);
        let can_become_one = |family: &Vec<usize>| {
            let mut made_for = numbers.machine_steps.iter().enumerate();
            family.contains(&step)
                && made_for.any(|(place, made_for)| {
                    *made_for != step && family.contains(made_for) && factory.large(place).is_none()
                })
        };
        Sooner {
            minutes_won: open_minutes_between(from, until, numbers.open_minutes) as f64,
            price: price.unwrap_or(0) as f64 / 100.0,
            busy: outlook.busy(step, [0.0; 2])[0],
            others_on_a_usual_day: usual_work / others_can_do,
            can_be_converted_to: families.any(can_become_one),
            other_repairs_wait: others_wait.count() as f64,
        }
    }
}
