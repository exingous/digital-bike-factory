//! Chooses by a sum: each fact of an option (see `facts.rs`) times the weight of that fact. The
//! highest sum wins. A machine is only converted, and an
//! express part or a mechanic from home only paid for, if the sum is above 0. The genetic algorithm finds
//! the weights.

use crate::beside::Morning;
use crate::buying::{self, Purchase, Supply};
use crate::choices::{Repair, Trio};
use crate::conversion::{Conversion, Exchange};
use crate::factory::Factory;
use crate::facts::{
    AT_ONCE, BUYING_FACTS, BUYING_FACTS_LATELY, BUYING_FACTS_WITH_REPUTATION,
    BUYING_FACTS_WITH_SEASON, CART_FACTS, CONVERSION_FACTS, CONVERSION_FACTS_WITH_SEASON, Fact,
    JOB_FACTS, JOB_FACTS_WITH_LARGE, JOB_FACTS_WITH_REPUTATION, JOB_FACTS_WITH_STOCK,
    JOB_LATER_FACTS, Job, LESSON_FACTS, Lasts, Mending, Moment, NEXT_BIKE_FACTS, NextBike,
    REPAIR_FACTS, REPAIR_LATER_FACTS, SEASONAL_FACTS, SEASONAL_FACTS_WITH_REPUTATION, SOONER_FACTS,
    Shelves,
};
use crate::floor::Floor;
use crate::later::{Ahead, repair_later};
use crate::lessons::LessonToGive;
use crate::published::{
    CONVERSION_FACTS_THEN, FACTS_ABOUT_CONVERSIONS_THEN, JOB_FACTS_KNOWN_THEN, JOB_FACTS_THEN,
    NEW_FACTS, REPAIR_FACTS_THEN,
};
use crate::seasonal::{self, WeekOfShift, WeekToCome};
use crate::sooner::{Help, Sooner};

/// A lesson needs a sum above this. It is asked 20,000 times in a run of 3 weeks, and whoever says yes by habit
/// makes most jobs half as long again. If more than 0 were enough, 48 of 48 candidates with small random weights gave
/// lessons, and lost $24,000 a week: then a training only learns never to teach. With 1 it was 22 of 48.
const LESSON: f64 = 1.0;

/// To let bikes wait beside their machine, the sum must be above this. Weights that never met the question, and
/// the first candidates of a training, give 0: no. With more than 0 enough, any change would decide between
/// never and always.
const BESIDE: f64 = 0.5;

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
    /// Which jobs and which repairs are better started later. Both empty if they were learned where nobody may
    /// wait on purpose: then nobody does.
    job_later: Vec<f64>,
    repair_later: Vec<f64>,
    /// What the season counts for a conversion and for what to buy. Both empty if they were learned where
    /// every week brings as many orders.
    conversion_in_season: Vec<f64>,
    buying_in_season: Vec<f64>,
    /// How many seasonal people come. Empty if they were learned without any: then everybody comes.
    seasonal: Vec<f64>,
    /// Who learns along with a job. Empty if they were learned without lessons: then nobody does.
    lessons: Vec<f64>,
    /// May bikes wait beside their machine today? Empty if they were learned where nobody asks that: then they
    /// may not.
    carts: Vec<f64>,
    /// The three of where late bikes cost reputation. All empty for whoever learned without.
    seasonal_with_reputation: Vec<f64>,
    job_with_reputation: Vec<f64>,
    buying_with_reputation: Vec<f64>,
    /// Where what customers want moves slowly. Empty for whoever learned without.
    buying_lately: Vec<f64>,
}

impl Weights {
    /// One weight per fact: those of `JOB_FACTS`, then those of `REPAIR_FACTS`, and maybe those of
    /// `CONVERSION_FACTS`, after them maybe those of `SOONER_FACTS`, after them maybe those of
    /// `JOB_FACTS_WITH_STOCK` and `BUYING_FACTS`, after them maybe those of
    /// `JOB_FACTS_WITH_LARGE` and `NEXT_BIKE_FACTS`, and after them maybe those of `JOB_LATER_FACTS` and
    /// `REPAIR_LATER_FACTS`, and after them maybe those of `CONVERSION_FACTS_WITH_SEASON` and
    /// `BUYING_FACTS_WITH_SEASON`, and after them maybe those of `SEASONAL_FACTS`, and after them maybe those of `LESSON_FACTS`,
    /// and after them maybe those of `CART_FACTS`, and after them maybe those of the three lists
    /// `..._WITH_REPUTATION`, the seasonal people first, and after them maybe those of
    /// `BUYING_FACTS_LATELY`. One too few would leave a fact out without a
    /// word, so that is an error. So is a weight that is not a real number, as from a training gone
    /// wrong: such sums can't be compared.
    pub fn new(mut all: Vec<f64>) -> Result<Weights, String> {
        let facts = JOB_FACTS.len() + REPAIR_FACTS.len();
        let with_more = facts + CONVERSION_FACTS.len();
        let with_sooner = with_more + SOONER_FACTS.len();
        let with_stock = with_sooner + JOB_FACTS_WITH_STOCK.len() + BUYING_FACTS.len();
        let with_large = with_stock + JOB_FACTS_WITH_LARGE.len() + NEXT_BIKE_FACTS.len();
        let with_waiting = with_large + JOB_LATER_FACTS.len() + REPAIR_LATER_FACTS.len();
        let with_season =
            with_waiting + CONVERSION_FACTS_WITH_SEASON.len() + BUYING_FACTS_WITH_SEASON.len();
        let with_seasonal = with_season + SEASONAL_FACTS.len();
        let with_lessons = with_seasonal + LESSON_FACTS.len();
        let with_carts = with_lessons + CART_FACTS.len();
        let with_reputation = with_carts
            + SEASONAL_FACTS_WITH_REPUTATION.len()
            + JOB_FACTS_WITH_REPUTATION.len()
            + BUYING_FACTS_WITH_REPUTATION.len();
        let with_lately = with_reputation + BUYING_FACTS_LATELY.len();
        let published = with_more - NEW_FACTS;
        let known = [
            facts,
            with_more,
            with_sooner,
            with_stock,
            with_large,
            with_waiting,
            with_season,
            with_seasonal,
            with_lessons,
            with_carts,
            with_reputation,
            with_lately,
            published,
        ];
        if !known.contains(&all.len()) {
            let given = all.len();
            return Err(format!(
                "{given} weights for {facts} facts, or {with_more} with conversions, or \
                 {with_sooner} with express parts and calls too, or {with_stock} with stock too, or \
                 {with_large} with large machines too, or {with_waiting} with waiting too, or \
                 {with_season} with seasons too, or {with_seasonal} with seasonal people too, or \
                 {with_lessons} with lessons too, or {with_carts} with the rule for the carts too, or \
                 {with_reputation} with reputation too, or {with_lately} with what came lately too"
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
        let mut next_bike = large.split_off(large.len().min(JOB_FACTS_WITH_LARGE.len()));
        let mut job_later = next_bike.split_off(next_bike.len().min(NEXT_BIKE_FACTS.len()));
        let mut repair_later = job_later.split_off(job_later.len().min(JOB_LATER_FACTS.len()));
        let mut conversion_in_season =
            repair_later.split_off(repair_later.len().min(REPAIR_LATER_FACTS.len()));
        let one_for_each = CONVERSION_FACTS_WITH_SEASON.len();
        let mut buying_in_season =
            conversion_in_season.split_off(conversion_in_season.len().min(one_for_each));
        let one_for_each = BUYING_FACTS_WITH_SEASON.len();
        let mut seasonal = buying_in_season.split_off(buying_in_season.len().min(one_for_each));
        let mut lessons = seasonal.split_off(seasonal.len().min(SEASONAL_FACTS.len()));
        let mut carts = lessons.split_off(lessons.len().min(LESSON_FACTS.len()));
        let mut of_week = carts.split_off(carts.len().min(CART_FACTS.len()));
        let one_for_each = SEASONAL_FACTS_WITH_REPUTATION.len();
        let mut of_job = of_week.split_off(of_week.len().min(one_for_each));
        let mut of_buying = of_job.split_off(of_job.len().min(JOB_FACTS_WITH_REPUTATION.len()));
        let one_for_each = BUYING_FACTS_WITH_REPUTATION.len();
        let lately = of_buying.split_off(of_buying.len().min(one_for_each));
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
            job_later,
            repair_later,
            conversion_in_season,
            buying_in_season,
            seasonal,
            lessons,
            carts,
            seasonal_with_reputation: of_week,
            job_with_reputation: of_job,
            buying_with_reputation: of_buying,
            buying_lately: lately,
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
    let mut all = sums(&weights.conversion, known(weights).conversion, &exchanges);
    let of_the_season = &weights.conversion_in_season;
    add_to(
        &mut all,
        sums(of_the_season, CONVERSION_FACTS_WITH_SEASON, &exchanges),
    );
    let names = |exchange: &Exchange| {
        let Conversion {
            to,
            machine,
            mechanic,
            ..
        } = exchange.conversion;
        (to, machine, mechanic)
    };
    let best = highest(&exchanges, &all, names);
    (all[best] > 0.0).then_some(best)
}

pub fn pays_for(weights: &Weights, factory: &Factory, floor: &Floor, help: &Help) -> bool {
    if weights.sooner.is_empty() {
        return false;
    }
    let sooner = Sooner::new(factory, floor, help);
    sum(&weights.sooner, SOONER_FACTS, sooner) > 0.0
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
    let mut all = sums(&weights.buying, BUYING_FACTS, &ways);
    let of_the_season = &weights.buying_in_season;
    add_to(
        &mut all,
        sums(of_the_season, BUYING_FACTS_WITH_SEASON, &ways),
    );
    let of_reputation = &weights.buying_with_reputation;
    add_to(
        &mut all,
        sums(of_reputation, BUYING_FACTS_WITH_REPUTATION, &ways),
    );
    add_to(
        &mut all,
        sums(&weights.buying_lately, BUYING_FACTS_LATELY, &ways),
    );
    Some(buying::from_scores(
        factory,
        floor,
        material,
        [all[0], all[1]],
    ))
}

/// How many seasonal people come. `None` if they never learned that.
pub fn seasonal_people(
    weights: &Weights,
    factory: &Factory,
    floor: &Floor,
    asked: WeekOfShift,
) -> Option<usize> {
    if weights.seasonal.is_empty() {
        return None;
    }
    let week = WeekToCome::new(factory, floor, asked)?;
    let of_reputation = &weights.seasonal_with_reputation;
    let week = [week];
    let score = sums(&weights.seasonal, SEASONAL_FACTS, &week)[0]
        + sums(of_reputation, SEASONAL_FACTS_WITH_REPUTATION, &week)[0];
    Some(seasonal::from_score(factory, asked, score))
}

/// Who of these learns along with this job, by the place in the list. `None`: nobody, because the sum of none is
/// above `LESSON`, or they never learned it.
pub fn who_learns(
    weights: &Weights,
    factory: &Factory,
    floor: &Floor,
    job: &Trio,
    could_learn: &[usize],
) -> Option<usize> {
    if weights.lessons.is_empty() {
        return None;
    }
    let lessons = LessonToGive::all(factory, floor, job, could_learn);
    let sums = sums(&weights.lessons, LESSON_FACTS, &lessons);
    let best = highest(could_learn, &sums, |&learner| learner);
    (sums[best] > LESSON).then_some(best)
}

/// May finished bikes wait beside their machine today (D-075)? Not if they never learned this.
pub fn lets_bikes_wait_beside(weights: &Weights, floor: &Floor) -> bool {
    !weights.carts.is_empty() && sum(&weights.carts, CART_FACTS, Morning::new(floor)) > BESIDE
}

pub fn choose_job(weights: &Weights, factory: &Factory, floor: &Floor, trios: &[Trio]) -> usize {
    if trios.len() == 1 {
        return 0; // nothing to compare: saves time
    }
    let sums = sums_of_jobs(weights, &Moment::of_jobs(factory, floor, trios), trios);
    highest(trios, &sums, names_of_a_job)
}

/// The best job that is not better started later. `None`: all of them are.
pub fn job_or_wait(
    weights: &Weights,
    factory: &Factory,
    floor: &Floor,
    trios: &[Trio],
) -> Option<usize> {
    if weights.job_later.is_empty() {
        return Some(choose_job(weights, factory, floor, trios)); // nobody waits
    }
    let moment = Moment::of_jobs(factory, floor, trios);
    let ahead = Ahead::new(factory, floor, &moment);
    let is_later = |trio: &Trio| sum(&weights.job_later, JOB_LATER_FACTS, ahead.job(trio)) > 0.0;
    let sums = sums_of_jobs(weights, &moment, trios);
    highest_now(trios, &sums, names_of_a_job, is_later)
}

fn names_of_a_job(trio: &Trio) -> (usize, usize, usize) {
    (trio.bike, trio.worker, trio.machine)
}

/// Adds up all that is known about each job.
fn sums_of_jobs(weights: &Weights, moment: &Moment, trios: &[Trio]) -> Vec<f64> {
    let jobs = moment.jobs(trios);
    let mut all = sums(&weights.job, known(weights).job, &jobs);
    add_to(&mut all, sums(&weights.large, JOB_FACTS_WITH_LARGE, &jobs));
    let of_reputation = &weights.job_with_reputation;
    add_to(
        &mut all,
        sums(of_reputation, JOB_FACTS_WITH_REPUTATION, &jobs),
    );
    if !weights.material.is_empty() {
        let shelves = Shelves::new(moment);
        let lasts: Vec<Lasts> = trios.iter().map(|trio| shelves.lasts(trio)).collect();
        add_to(
            &mut all,
            sums(&weights.material, JOB_FACTS_WITH_STOCK, &lasts),
        );
    }
    all
}

fn add_to(all: &mut [f64], more: Vec<f64>) {
    for (sum, more) in all.iter_mut().zip(more) {
        *sum += more;
    }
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
    let bikes = NextBike::all(factory, floor, trios, loading);
    let sums = sums(&weights.next_bike, NEXT_BIKE_FACTS, &bikes);
    let best = highest(trios, &sums, |trio| trio.bike);
    Some((sums[best] >= 0.0).then_some(best))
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
    let sums = sums_of_repairs(
        weights,
        &Moment::of_repairs(factory, floor, repairs),
        repairs,
    );
    highest(repairs, &sums, names_of_a_repair)
}

/// The same as `job_or_wait`, for the repairs.
pub fn repair_or_wait(
    weights: &Weights,
    factory: &Factory,
    floor: &Floor,
    repairs: &[Repair],
) -> Option<usize> {
    if weights.repair_later.is_empty() {
        return Some(choose_repair(weights, factory, floor, repairs));
    }
    let moment = Moment::of_repairs(factory, floor, repairs);
    let is_later = |repair: &Repair| {
        let later = repair_later(factory, floor, &moment, repair);
        sum(&weights.repair_later, REPAIR_LATER_FACTS, later) > 0.0
    };
    let sums = sums_of_repairs(weights, &moment, repairs);
    highest_now(repairs, &sums, names_of_a_repair, is_later)
}

fn sums_of_repairs(weights: &Weights, moment: &Moment, repairs: &[Repair]) -> Vec<f64> {
    let repairs: Vec<_> = repairs.iter().map(|repair| moment.repair(repair)).collect();
    sums(&weights.repair, known(weights).repair, &repairs)
}

fn names_of_a_repair(repair: &Repair) -> (usize, usize) {
    (repair.machine, repair.mechanic)
}

fn sum<Of>(weights: &[f64], facts: &[Fact<Of>], option: Of) -> f64 {
    sums(weights, facts, &[option])[0]
}

/// The sum of each option: it takes one fact after the other, for all of them. See `Fact::of_each`.
fn sums<Of>(weights: &[f64], facts: &[Fact<Of>], options: &[Of]) -> Vec<f64> {
    let mut sums = vec![0.0; options.len()];
    for (options, sums) in options.chunks(AT_ONCE).zip(sums.chunks_mut(AT_ONCE)) {
        for (weight, fact) in weights.iter().zip(facts) {
            for (sum, value) in sums.iter_mut().zip(fact.of_each(options)) {
                *sum += weight * value;
            }
        }
    }
    sums
}

/// The place of the one with the highest sum. Of equal ones, the one whose names come first: the
/// bike that arrived first, then the first worker and machine of the factory file. So the order of
/// the list changes nothing.
fn highest<T, Names: Ord>(list: &[T], sums: &[f64], names: impl Fn(&T) -> Names) -> usize {
    let mut best = 0;
    let mut most = f64::NEG_INFINITY; // so that the first one beats it
    for (place, &sum) in sums.iter().enumerate() {
        if sum > most || (sum == most && names(&list[place]) < names(&list[best])) {
            best = place;
            most = sum;
        }
    }
    best
}

/// The same among those that are not better started later. `None`: all of them are.
fn highest_now<T: Copy, Names: Ord>(
    list: &[T],
    sums: &[f64],
    names: impl Fn(&T) -> Names,
    is_later: impl Fn(&T) -> bool,
) -> Option<usize> {
    let best = highest(list, sums, &names);
    if !is_later(&list[best]) {
        return Some(best); // mostly: this saves asking about all the others
    }
    let mut now: Vec<usize> = (0..list.len()).collect();
    now.retain(|&place| !is_later(&list[place]));
    let theirs: Vec<f64> = now.iter().map(|&place| sums[place]).collect();
    let best = highest(&now, &theirs, |&place| names(&list[place]));
    now.get(best).copied()
}
