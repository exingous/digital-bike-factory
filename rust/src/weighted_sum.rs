//! Chooses by a sum: each fact of an option (see `facts.rs`) times the weight of that fact. The
//! highest sum wins. An order is accepted if its sum is 0 or more. A machine is only converted, and an
//! express part or a mechanic from home only paid for, if the sum is above 0. The genetic algorithm finds
//! the weights.

use crate::choices::{Repair, Trio};
use crate::conversion::{Conversion, Exchange};
use crate::factory::{Factory, Order};
use crate::facts::{
    CONVERSION_FACTS, Fact, JOB_FACTS, Moment, ORDER_FACTS, REPAIR_FACTS, SOONER_FACTS,
};
use crate::floor::Floor;
use crate::offer::Offer;
use crate::published::CONVERSION_FACTS_THEN;
use crate::sooner::{Help, Sooner};

pub struct Weights {
    job: Vec<f64>,
    repair: Vec<f64>,
    /// Both are empty if they were learned where there is nothing to refuse or convert: then every order
    /// is accepted, and every machine stays as it is.
    order: Vec<f64>,
    conversion: Vec<f64>,
    /// Empty if they were learned where nothing makes a machine work again sooner: then nobody
    /// pays.
    sooner: Vec<f64>,
}

impl Weights {
    /// One weight per fact: those of `JOB_FACTS`, then those of `REPAIR_FACTS`, and maybe those of
    /// `ORDER_FACTS` and `CONVERSION_FACTS`, and after them maybe those of `SOONER_FACTS`. One too few
    /// would leave a fact out without a word, so that is an error. So is a weight that is not a real number, as from a training gone wrong: such sums
    /// can't be compared.
    pub fn new(mut all: Vec<f64>) -> Result<Weights, String> {
        let facts = JOB_FACTS.len() + REPAIR_FACTS.len();
        let with_more = facts + ORDER_FACTS.len() + CONVERSION_FACTS.len();
        let with_sooner = with_more + SOONER_FACTS.len();
        let published = with_more - (CONVERSION_FACTS.len() - CONVERSION_FACTS_THEN);
        if ![facts, with_more, with_sooner, published].contains(&all.len()) {
            let given = all.len();
            return Err(format!(
                "{given} weights for {facts} facts, or {with_more} with orders and conversions, or \
                 {with_sooner} with express parts and calls too"
            ));
        }
        if let Some(place) = all.iter().position(|weight| !weight.is_finite()) {
            return Err(format!("weight {place} is {}, not a number", all[place]));
        }
        let mut order = all.split_off(facts);
        let mut conversion = order.split_off(order.len().min(ORDER_FACTS.len()));
        let sooner = conversion.split_off(conversion.len().min(CONVERSION_FACTS.len()));
        let repair = all.split_off(JOB_FACTS.len());
        Ok(Weights {
            job: all,
            repair,
            order,
            conversion,
            sooner,
        })
    }

    /// See `published.rs`.
    pub fn learned_from_few(&self) -> bool {
        self.conversion.len() == CONVERSION_FACTS_THEN
    }
}

pub fn accepts(weights: &Weights, factory: &Factory, floor: &Floor, order: &Order) -> bool {
    if weights.order.is_empty() {
        return true;
    }
    let offer = Offer::new(factory, floor, order);
    sum(&weights.order, ORDER_FACTS, &offer) >= 0.0
}

pub fn choose_conversion(
    weights: &Weights,
    factory: &Factory,
    floor: &Floor,
    conversions: &[Conversion],
) -> Option<usize> {
    if weights.conversion.is_empty() || conversions.is_empty() {
        return None;
    }
    let exchanges = Exchange::all(factory, floor, conversions);
    let sum = |exchange: &Exchange| sum(&weights.conversion, CONVERSION_FACTS, exchange);
    let names = |exchange: &Exchange| {
        let Conversion {
            to,
            machine,
            mechanic,
            ..
        } = exchange.conversion;
        (to, machine, mechanic)
    };
    let best = highest(&exchanges, sum, names);
    (sum(&exchanges[best]) > 0.0).then_some(best)
}

pub fn pays_for(weights: &Weights, factory: &Factory, floor: &Floor, help: &Help) -> bool {
    if weights.sooner.is_empty() {
        return false;
    }
    let sooner = Sooner::new(factory, floor, help);
    sum(&weights.sooner, SOONER_FACTS, &sooner) > 0.0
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
