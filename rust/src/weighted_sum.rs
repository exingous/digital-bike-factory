//! Chooses by a sum: each fact of an option (see `facts.rs`) times the weight of that fact. The
//! highest sum wins. A machine is only converted, and an
//! express part or a mechanic from home only paid for, if the sum is above 0. The genetic algorithm finds
//! the weights.

use crate::buying::{self, Purchase, Supply};
use crate::choices::{Repair, Trio};
use crate::conversion::{Conversion, Exchange};
use crate::factory::Factory;
use crate::facts::{
    BUYING_FACTS, CONVERSION_FACTS, Fact, JOB_FACTS, JOB_FACTS_WITH_LARGE, JOB_FACTS_WITH_STOCK,
    Job, Mending, Moment, NEXT_BIKE_FACTS, NextBike, REPAIR_FACTS, SOONER_FACTS, Shelves,
};
use crate::floor::Floor;
use crate::published::{
    CONVERSION_FACTS_THEN, FACTS_ABOUT_CONVERSIONS_THEN, JOB_FACTS_KNOWN_THEN, JOB_FACTS_THEN,
    NEW_FACTS, REPAIR_FACTS_THEN,
};
use crate::sooner::{Help, Sooner};

pub struct Weights {
    job: Vec<f64>,
    repair: Vec<f64>,
    /// Empty if they were learned where there is nothing to convert: then every machine stays as it is.
    conversion: Vec<f64>,
    /// Empty if they were learned where nothing makes a machine work again sooner: then nobody
    /// pays.
    sooner: Vec<f64>,
    /// About the material that a job needs, and what to buy. Both empty if they were learned where
    /// all of it is always there.
    material: Vec<f64>,
    buying: Vec<f64>,
    /// About a job where there are large machines, and which bike goes in too. Both empty if they were
    /// learned without any.
    large: Vec<f64>,
    next_bike: Vec<f64>,
}

impl Weights {
    /// One weight per fact: those of `JOB_FACTS`, then those of `REPAIR_FACTS`, and maybe those of
    /// `CONVERSION_FACTS`, after them maybe those of `SOONER_FACTS`, after them maybe those of
    /// `JOB_FACTS_WITH_STOCK` and `BUYING_FACTS`, and after them maybe those of
    /// `JOB_FACTS_WITH_LARGE` and `NEXT_BIKE_FACTS`. One too few would leave a fact out without a
    /// word, so that is an error. So is a weight that is not a real number, as from a training gone
    /// wrong: such sums can't be compared.
    pub fn new(mut all: Vec<f64>) -> Result<Weights, String> {
        let facts = JOB_FACTS.len() + REPAIR_FACTS.len();
        let with_more = facts + CONVERSION_FACTS.len();
        let with_sooner = with_more + SOONER_FACTS.len();
        let with_stock = with_sooner + JOB_FACTS_WITH_STOCK.len() + BUYING_FACTS.len();
        let with_large = with_stock + JOB_FACTS_WITH_LARGE.len() + NEXT_BIKE_FACTS.len();
        let published = with_more - NEW_FACTS;
        let known = [
            facts,
            with_more,
            with_sooner,
            with_stock,
            with_large,
            published,
        ];
        if !known.contains(&all.len()) {
            let given = all.len();
            return Err(format!(
                "{given} weights for {facts} facts, or {with_more} with conversions, or \
                 {with_sooner} with express parts and calls too, or {with_stock} with stock too, or \
                 {with_large} with large machines too"
            ));
        }
        if let Some(place) = all.iter().position(|weight| !weight.is_finite()) {
            return Err(format!("weight {place} is {}, not a number", all[place]));
        }
        let job_facts = if all.len() == published {
            JOB_FACTS_KNOWN_THEN
        } else {
            JOB_FACTS.len()
        };
        let mut conversion = all.split_off(job_facts + REPAIR_FACTS.len());
        let mut sooner = conversion.split_off(conversion.len().min(CONVERSION_FACTS.len()));
        let mut material = sooner.split_off(sooner.len().min(SOONER_FACTS.len()));
        let mut buying = material.split_off(material.len().min(JOB_FACTS_WITH_STOCK.len()));
        let mut large = buying.split_off(buying.len().min(BUYING_FACTS.len()));
        let next_bike = large.split_off(large.len().min(JOB_FACTS_WITH_LARGE.len()));
        let repair = all.split_off(job_facts);
        Ok(Weights {
            job: all,
            repair,
            conversion,
            sooner,
            material,
            buying,
            large,
            next_bike,
        })
    }

    /// See `published.rs`.
    pub fn learned_from_few(&self) -> bool {
        self.conversion.len() == CONVERSION_FACTS_THEN
    }
}

/// The facts, in the scale in which these weights were learned.
struct Known {
    job: &'static [Fact<Job>],
    repair: &'static [Fact<Mending>],
    conversion: &'static [Fact<Exchange>],
}

fn known(weights: &Weights) -> Known {
    if weights.learned_from_few() {
        Known {
            job: &JOB_FACTS_THEN,
            repair: &REPAIR_FACTS_THEN,
            conversion: &FACTS_ABOUT_CONVERSIONS_THEN,
        }
    } else {
        Known {
            job: JOB_FACTS,
            repair: REPAIR_FACTS,
            conversion: CONVERSION_FACTS,
        }
    }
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
    let facts = known(weights).conversion;
    let sum = |exchange: &Exchange| sum(&weights.conversion, facts, exchange);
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

/// `None` if they never learned to buy.
pub fn buys(
    weights: &Weights,
    factory: &Factory,
    floor: &Floor,
    material: usize,
) -> Option<Purchase> {
    if weights.buying.is_empty() {
        return None;
    }
    let ways = Supply::both_ways(factory, floor, material)?;
    let scores = ways.map(|way| sum(&weights.buying, BUYING_FACTS, &way));
    Some(buying::from_scores(factory, floor, material, scores))
}

pub fn choose_job(weights: &Weights, factory: &Factory, floor: &Floor, trios: &[Trio]) -> usize {
    if trios.len() == 1 {
        return 0; // nothing to compare: saves time
    }
    let moment = Moment::new(factory, floor);
    let facts = known(weights).job;
    let shelves = (!weights.material.is_empty()).then(|| Shelves::new(factory, floor));
    let of_its_material = |trio: &Trio| match &shelves {
        Some(shelves) => sum(
            &weights.material,
            JOB_FACTS_WITH_STOCK,
            &shelves.lasts(trio),
        ),
        None => 0.0,
    };
    let of_the_job =
        |job: &Job| sum(&weights.job, facts, job) + sum(&weights.large, JOB_FACTS_WITH_LARGE, job);
    highest(
        trios,
        |trio| of_the_job(&moment.job(trio)) + of_its_material(trio),
        |trio| (trio.bike, trio.worker, trio.machine),
    )
}

/// Which bike goes into a large machine too. `None` if they never learned it. `Some(None)`: no more,
/// because the sum of every one is below 0.
pub fn choose_next_bike(
    weights: &Weights,
    factory: &Factory,
    floor: &Floor,
    trios: &[Trio],
) -> Option<Option<usize>> {
    let loading = floor.loading.as_ref()?;
    if weights.next_bike.is_empty() {
        return None;
    }
    let moment = Moment::new(factory, floor);
    let sum = |trio: &Trio| {
        let bike: NextBike = moment.next_bike(trio, loading);
        sum(&weights.next_bike, NEXT_BIKE_FACTS, &bike)
    };
    let best = highest(trios, sum, |trio| trio.bike);
    Some((sum(&trios[best]) >= 0.0).then_some(best))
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
    let facts = known(weights).repair;
    highest(
        repairs,
        |repair| sum(&weights.repair, facts, &moment.repair(repair)),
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
