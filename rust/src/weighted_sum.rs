//! Chooses by a sum: each fact of an option (see `facts.rs`) times the weight of that fact. The
//! highest sum wins. An order is accepted if its sum is 0 or more. The genetic algorithm finds the
//! weights.

use crate::choices::{Repair, Trio};
use crate::factory::{Factory, Order};
use crate::facts::{Fact, JOB_FACTS, Moment, ORDER_FACTS, REPAIR_FACTS};
use crate::floor::Floor;
use crate::offer::Offer;

pub struct Weights {
    job: Vec<f64>,
    repair: Vec<f64>,
    /// Empty if they were learned where no order can be refused: then every order is accepted.
    order: Vec<f64>,
}

impl Weights {
    /// One weight per fact: those of `JOB_FACTS`, then those of `REPAIR_FACTS`, and maybe those of
    /// `ORDER_FACTS`. One too few would leave a fact out without a word, so that is an error. So is a
    /// weight that is not a real number, as from a training gone wrong: such sums can't be compared.
    pub fn new(mut all: Vec<f64>) -> Result<Weights, String> {
        let facts = JOB_FACTS.len() + REPAIR_FACTS.len();
        let with_orders = facts + ORDER_FACTS.len();
        if all.len() != facts && all.len() != with_orders {
            let given = all.len();
            return Err(format!(
                "{given} weights for {facts} facts, or {with_orders} with orders"
            ));
        }
        if let Some(place) = all.iter().position(|weight| !weight.is_finite()) {
            return Err(format!("weight {place} is {}, not a number", all[place]));
        }
        let order = all.split_off(facts);
        let repair = all.split_off(JOB_FACTS.len());
        Ok(Weights {
            job: all,
            repair,
            order,
        })
    }
}

pub fn accepts(weights: &Weights, factory: &Factory, floor: &Floor, order: &Order) -> bool {
    if weights.order.is_empty() {
        return true;
    }
    let offer = Offer::new(factory, floor, order);
    sum(&weights.order, ORDER_FACTS, &offer) >= 0.0
}

pub fn choose_job(weights: &Weights, factory: &Factory, floor: &Floor, trios: &[Trio]) -> usize {
    if trios.len() == 1 {
        return 0; // nothing to compare: saves time
    }
    let moment = Moment::new(factory, floor);
    highest(
        trios,
        |trio| sum(&weights.job, JOB_FACTS, &moment.job(trio)),
        |trio| (trio.bike, trio.worker, trio.machine),
    )
}

pub fn choose_repair(
    weights: &Weights,
    factory: &Factory,
    floor: &Floor,
    repairs: &[Repair],
) -> usize {
    if repairs.len() == 1 {
        return 0;
    }
    let moment = Moment::new(factory, floor);
    highest(
        repairs,
        |repair| sum(&weights.repair, REPAIR_FACTS, &moment.repair(repair)),
        |repair| (repair.machine, repair.mechanic),
    )
}

fn sum<Of>(weights: &[f64], facts: &[Fact<Of>], option: &Of) -> f64 {
    let parts = weights.iter().zip(facts);
    parts.map(|(weight, fact)| weight * fact.of(option)).sum()
}

/// The place of the one with the highest sum. Of equal ones, the one whose names come first: the
/// bike that arrived first, then the first worker and machine of the factory file. So the order of
/// the list changes nothing.
fn highest<T, Names: Ord>(
    list: &[T],
    sum: impl Fn(&T) -> f64,
    names: impl Fn(&T) -> Names,
) -> usize {
    let mut best = 0;
    let mut most = f64::NEG_INFINITY; // so that the first one beats it
    for (place, option) in list.iter().enumerate() {
        let sum = sum(option);
        if sum > most || (sum == most && names(option) < names(&list[best])) {
            best = place;
            most = sum;
        }
    }
    best
}
