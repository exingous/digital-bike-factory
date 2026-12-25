//! An order that has just arrived: what can be seen before it is accepted or refused (D-048).

use crate::factory::{Factory, MINUTES_PER_DAY, Order};
use crate::floor::Floor;
use crate::outlook::Outlook;
use crate::score::open_minutes_until;

/// Time counts opening minutes, and work is in base minutes.
pub struct Offer {
    /// In cents, like the materials. Both are 0 if the factory file has no money.
    pub price: u64,
    pub materials: u64,
    pub rush: bool,
    /// Of all its steps.
    pub work: f64,
    /// The usual minutes of all its ways between them. 0 without carts.
    pub ways: f64,
    /// Until the deadline.
    pub time_left: f64,
    /// Among the steps that it needs, one is the busiest: it has the most work ahead for what its
    /// machines can do in the next 3 hours. 1: just enough for all of them. 2: twice too much.
    pub busy_for_3_hours: f64,
    /// The same for the next 12 hours. A machine that is broken until then can do nothing.
    pub busy_for_12_hours: f64,
    /// All the work ahead in the factory, for each worker who is there at a time.
    pub work_per_worker: f64,
}

impl Offer {
    /// Goes through the floor once.
    pub fn new(factory: &Factory, floor: &Floor, order: &Order) -> Offer {
        let numbers = &factory.numbers;
        let money = numbers.money.as_ref();
        let open_until = |minute| open_minutes_until(minute, numbers.open_minutes) as f64;
        let now = open_until(floor.now);
        let outlook = Outlook::new(factory, floor);

        let steps = 0..outlook.ahead.len();
        let needed = steps.filter(|&step| factory.base_minutes(step, order).is_some());
        let busy: Vec<[f64; 2]> = needed.map(|step| outlook.busy(step, [0.0; 2])).collect();
        let busiest = |n: usize| busy.iter().map(|busy| busy[n]).fold(0.0, f64::max);

        let first = factory.next_step(order.model, 0).unwrap_or(0);
        let shifts = numbers.workers.iter().map(|worker| worker.shift);
        let on_shift: u64 = shifts
            .map(|shift| shift.minutes_within(0, MINUTES_PER_DAY))
            .sum();
        let workers = on_shift as f64 / numbers.open_minutes as f64;
        Offer {
            price: money.map_or(0, |money| money.price(order)),
            materials: money.map_or(0, |money| money.materials(order)),
            rush: order.rush,
            work: factory.base_minutes(first, order).unwrap_or(0.0)
                + factory.work_after(first, order),
            ways: factory.ways_after(first, order),
            time_left: open_until(order.deadline) - now,
            busy_for_3_hours: busiest(0),
            busy_for_12_hours: busiest(1),
            work_per_worker: outlook.ahead.iter().sum::<f64>() / workers,
        }
    }

    /// Of the price after the materials, in the currency of the factory file.
    pub fn left(&self) -> f64 {
        (self.price as f64 - self.materials as f64) / 100.0
    }

    /// Until the deadline, if nobody lets the bike wait. Below 0: it can't be on time.
    pub fn to_spare(&self) -> f64 {
        self.time_left - self.work - self.ways
    }
}
