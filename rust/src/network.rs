//! The neural network: small, and the same one for the jobs, for the mechanic, for
//! conversions and for what makes a machine work again sooner (D-031).
//!
//! 1. First layer: each option is read alone, by 16 units. A unit multiplies each thing it reads by
//!    a number of its own, and adds up. Below 0 it gives 0: without this bend, two layers could do
//!    no more than one sum.
//! 2. The average of what the units gave for all the options is put beside each option. This is
//!    how an option is compared with the others. Of equal bikes only the first is an option, but each
//!    of them counts in the average.
//! 3. Second layer: 16 other units read those 32 values.
//! 4. One last sum gives the score of the option. The highest wins. A machine is only converted if the highest
//!    score is above `YES` (D-048), and so is an express part or a mechanic from home paid for (D-051).
//!
//! Learning is changing the numbers: see learning.rs. The network only runs here, in training as on the
//! web page. It only adds and multiplies, which gives the same digits on every computer.

use crate::beside::Morning;
use crate::buying::{self, Purchase, Supply};
use crate::choices::{Jobs, Repair, Trio};
use crate::conversion::{Conversion, Exchange};
use crate::factory::Factory;
use crate::facts::things::Known;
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
use std::ops::Range;

/// In each of the two layers.
pub(crate) const UNITS: usize = 16;

/// One value for each unit of a layer. Or, in a network, how much one thing that is read counts
/// for each of them.
pub type Units = [f32; UNITS];

/// The largest number a network may have. So large is useless, but a training gone wrong gets
/// there, and then the sums could pass the largest `f32` and not be comparable any more. With this
/// limit they stay below 10^24, and an `f32` goes to 10^38.
const LARGEST: f32 = 1e6;

/// To convert a machine or to pay for help, the score must be above this. A new network scores 0
/// there, so it begins with a clear no. If 0 were enough, the smallest change of a number would
/// decide between never and all the time. Then all the copies that a training tries can convert
/// machine after machine: none makes bikes, and there is nothing to learn from (seen with seed 1).
/// Much more than this, and hardly any copy says yes, so it never finds out when a yes is worth it.
const YES: f32 = 0.1;

/// To start a job or a repair later, the score must be above this. That is asked thousands of times in
/// a run, and a copy that says it by habit builds nothing: then again there is nothing to learn from.
/// Above `YES`, 14 of 24 copies did that, changed as in a training. Above this 5 of 84 did, and 10 more
/// let somebody wait now and then (DBF-1513).
const LATER: f32 = 0.3;

/// What one part of the network hands to the next for one job, for the drawing of it (why/drawn.rs).
/// Every number is what it adds to the score of this job: below 0 it takes away.
pub struct Signals {
    /// Each fact about the job, and what it adds through each unit of the first layer.
    pub facts: Vec<FactSignal>,
    /// For each unit of the first layer, what it adds through each unit of the second one.
    pub first: [Units; UNITS],
    /// The same for what the average of all the jobs adds.
    pub average: Units,
    /// What each unit of the second layer adds. All 16 together are the score.
    pub second: Units,
}

pub struct FactSignal {
    pub group: &'static str,
    pub name: &'static str,
    pub adds: Units,
}

/// Some jobs after the first layer has read them.
pub struct JobsRead {
    units: Vec<Units>,
    /// See `Network::compare`.
    all: Vec<Range<usize>>,
}

pub struct Network {
    /// First layer: for each fact about a job, how much it counts for each unit. Those of
    /// `JOB_FACTS_WITH_STOCK` come after the others, if it learned where material has to be bought, and
    /// then those of `JOB_FACTS_WITH_LARGE`, if it learned with large machines.
    job_facts: Vec<Units>,
    repair_facts: Vec<Units>,
    /// Empty if it learned where there is nothing to convert: then it leaves every machine as it is. Those
    /// of `CONVERSION_FACTS_WITH_SEASON` come after the others, if it learned where orders go up and
    /// down.
    conversion_facts: Vec<Units>,
    /// Empty if it learned where nothing makes a machine work again sooner: then it never pays for
    /// that.
    sooner_facts: Vec<Units>,
    /// Empty if it learned where all material is always there. `BUYING_FACTS_WITH_SEASON` as above.
    buying_facts: Vec<Units>,
    /// Which bike goes into a large machine too. Empty if it learned without any.
    next_bike_facts: Vec<Units>,
    /// Which jobs and which repairs are better started later. Both empty if it learned where nobody may wait on
    /// purpose: then nobody does.
    job_later_facts: Vec<Units>,
    repair_later_facts: Vec<Units>,
    /// How many seasonal people come. Empty if it learned without any: then everybody comes.
    seasonal_facts: Vec<Units>,
    /// Who learns along with a job. Empty if it learned without lessons: then nobody does.
    lesson_facts: Vec<Units>,
    /// May bikes wait beside their machine today? Empty if it learned where nobody asks that: then they may
    /// not.
    cart_facts: Vec<Units>,
    /// What the units have before they read any fact: their own start, and the things that are
    /// the same for all the options of a choice.
    job_start: Units,
    repair_start: Units,
    /// Second layer: for each unit of the first one, what it gave for the option itself, and its
    /// average over all the options.
    own: Vec<Units>,
    average: Vec<Units>,
    second_start: Units,
    /// The sum of the second layer that is the score. It has no start: that would add the same to
    /// all the options.
    last: Units,
}

impl Network {
    /// `numbers` are rows of 16, one number per unit, in this order:
    /// - first layer: a row per fact about a job, then per fact about a repair, then for "it is a
    ///   repair", and the start of the units;
    /// - second layer: a row per unit of the first layer, then per average, and the start;
    /// - the last sum;
    /// - maybe the first layer for conversions: a row per fact about one. These units start at 0, because one of the facts is always 1;
    /// - after them maybe the same for a machine that could work again sooner for money;
    /// - after them maybe a row per fact about the material that a job needs, and the first layer for
    ///   buying, a row per fact, which starts at 0 too;
    /// - after them maybe a row per fact about a job where there are large machines, and the first layer
    ///   for the next bike that goes in, which starts at 0 too;
    /// - after them maybe two first layers that start at 0: for a job that could start later, and for a repair;
    /// - after them maybe a row per fact about the season, for a conversion and then for buying;
    /// - after them maybe the first layer for the seasonal people, which starts at 0 too;
    /// - after them maybe the one for lessons, which starts at 0 too;
    /// - after them maybe the one for the rule of the carts, which starts at 0 too;
    /// - after them maybe, where late bikes cost reputation: rows about the seasonal people, about a job
    ///   and about buying;
    /// - after them maybe, where what customers want moves slowly: rows about buying.
    pub fn new(numbers: &[f32]) -> Result<Network, String> {
        let needed = first_sizes(0).len();
        let with_more = first_sizes(1).len();
        let with_sooner = first_sizes(2).len();
        let with_stock = first_sizes(3).len();
        let with_large = first_sizes(4).len();
        let with_waiting = first_sizes(5).len();
        let with_season = first_sizes(6).len();
        let with_seasonal = first_sizes(7).len();
        let with_lessons = first_sizes(8).len();
        let with_carts = first_sizes(9).len();
        let with_reputation = first_sizes(10).len();
        let with_lately = first_sizes(11).len();
        let published = with_more - NEW_FACTS * UNITS;
        let known = [
            needed,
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
        if !known.contains(&numbers.len()) {
            return Err(format!(
                "{} numbers for a network of {needed}, or {with_more} with conversions, or \
                 {with_sooner} with express parts and calls too, or {with_stock} with stock too, or \
                 {with_large} with large machines too, or {with_waiting} with waiting too, or \
                 {with_season} with seasons too, or {with_seasonal} with seasonal people too, or \
                 {with_lessons} with lessons too, or {with_carts} with the rule for the carts too, or \
                 {with_reputation} with reputation too, or {with_lately} with what came lately too",
                numbers.len()
            ));
        }
        // Also true for NaN, "not a number", which is never in a range.
        if let Some(place) = numbers
            .iter()
            .position(|n| !(-LARGEST..=LARGEST).contains(n))
        {
            let wrong = numbers[place];
            return Err(format!(
                "number {place} of the network is {wrong}, not between -{LARGEST} and {LARGEST}"
            ));
        }

        let (rows, _) = numbers.as_chunks::<UNITS>();
        let mut rows = rows.iter().copied();
        // Each call takes the rows that follow those of the call before.
        let mut take = |count| -> Vec<Units> { rows.by_ref().take(count).collect() };
        let is_published = numbers.len() == published;
        let mut job_facts = take(if is_published {
            JOB_FACTS_KNOWN_THEN
        } else {
            JOB_FACTS.len()
        });
        let repair_facts = take(REPAIR_FACTS.len());
        let for_all = take(2);
        let own = take(UNITS);
        let average = take(UNITS);
        let ends = take(2);
        // None are left without them.
        let mut conversion_facts = take(if is_published {
            CONVERSION_FACTS_THEN
        } else {
            CONVERSION_FACTS.len()
        });
        let sooner_facts = take(SOONER_FACTS.len());
        job_facts.extend(take(JOB_FACTS_WITH_STOCK.len()));
        let mut buying_facts = take(BUYING_FACTS.len());
        job_facts.extend(take(JOB_FACTS_WITH_LARGE.len()));
        let next_bike_facts = take(NEXT_BIKE_FACTS.len());
        let job_later_facts = take(JOB_LATER_FACTS.len());
        let repair_later_facts = take(REPAIR_LATER_FACTS.len());
        conversion_facts.extend(take(CONVERSION_FACTS_WITH_SEASON.len()));
        buying_facts.extend(take(BUYING_FACTS_WITH_SEASON.len()));
        let mut seasonal_facts = take(SEASONAL_FACTS.len());
        let lesson_facts = take(LESSON_FACTS.len());
        let cart_facts = take(CART_FACTS.len());
        seasonal_facts.extend(take(SEASONAL_FACTS_WITH_REPUTATION.len()));
        job_facts.extend(take(JOB_FACTS_WITH_REPUTATION.len()));
        buying_facts.extend(take(BUYING_FACTS_WITH_REPUTATION.len()));
        buying_facts.extend(take(BUYING_FACTS_LATELY.len()));

        let job_start = for_all[1];
        let mut repair_start = job_start;
        add(&mut repair_start, 1.0, &for_all[0]); // yes, it is a repair
        Ok(Network {
            job_facts,
            repair_facts,
            conversion_facts,
            sooner_facts,
            buying_facts,
            next_bike_facts,
            job_later_facts,
            repair_later_facts,
            seasonal_facts,
            lesson_facts,
            cart_facts,
            job_start,
            repair_start,
            own,
            average,
            second_start: ends[0],
            last: ends[1],
        })
    }

    /// See `published.rs`.
    pub fn learned_from_few(&self) -> bool {
        self.conversion_facts.len() == CONVERSION_FACTS_THEN
    }

    /// The score that is a yes to converting a machine or to paying for help.
    fn yes_above(&self) -> f32 {
        if self.learned_from_few() { 0.0 } else { YES }
    }

    /// The facts about jobs and about repairs, in the scale in which it learned them.
    fn knows(&self) -> (&'static [Fact<Job>], &'static [Fact<Mending>]) {
        if self.learned_from_few() {
            (&JOB_FACTS_THEN, &REPAIR_FACTS_THEN)
        } else {
            (JOB_FACTS, REPAIR_FACTS)
        }
    }

    pub fn choose_job(&self, factory: &Factory, floor: &Floor, jobs: &Jobs) -> usize {
        let trios = &jobs.trios;
        if trios.len() == 1 {
            return 0; // nothing to compare: saves time
        }
        let (order, scores) =
            self.scores_of_jobs(&Moment::of_jobs(factory, floor, &jobs.trios), jobs);
        order[first_highest(&scores)]
    }

    /// The best job that is not better started later. `None`: all of them are, and that is a clear yes for each, as
    /// to a conversion. So a new network never waits.
    pub fn job_or_wait(&self, factory: &Factory, floor: &Floor, jobs: &Jobs) -> Option<usize> {
        if self.job_later_facts.is_empty() {
            return Some(self.choose_job(factory, floor, jobs));
        }
        let moment = Moment::of_jobs(factory, floor, &jobs.trios);
        let ahead = Ahead::new(factory, floor, &moment);
        let (order, scores) = self.scores_of_jobs(&moment, jobs);
        first_highest_now(&scores, |place| {
            let later = ahead.job(&jobs.trios[order[place]]);
            self.is_later(&self.job_later_facts, JOB_LATER_FACTS, later)
        })
        .map(|place| order[place])
    }

    fn is_later<Of>(&self, counts: &[Units], facts: &'static [Fact<Of>], option: Of) -> bool {
        self.scores_of(&[0.0; UNITS], counts, facts, &[option])[0] > LATER
    }

    /// The jobs in the order of their names, and the score of each.
    fn scores_of_jobs(&self, moment: &Moment, jobs: &Jobs) -> (Vec<usize>, Vec<f32>) {
        let (order, read) = self.read_jobs(moment, jobs);
        (order, self.compare(read.units, &read.all))
    }

    /// The first half of that: what the first layer has after reading each job.
    pub fn read_jobs(&self, moment: &Moment, jobs: &Jobs) -> (Vec<usize>, JobsRead) {
        let trios = &jobs.trios;
        let order = in_order_of(trios, |trio| (trio.bike, trio.worker, trio.machine));
        let shelves = self.can_buy().then(|| Shelves::new(moment));
        let mut units = vec![self.job_start; trios.len()];
        for (places, units) in order.chunks(AT_ONCE).zip(units.chunks_mut(AT_ONCE)) {
            let trios: Vec<Trio> = places.iter().map(|&place| trios[place]).collect();
            let lasts = shelves.as_ref().map(|shelves| -> Vec<Lasts> {
                trios.iter().map(|trio| shelves.lasts(trio)).collect()
            });
            self.read_facts_of(units, &moment.jobs(&trios), lasts.as_deref());
        }
        // Equal bikes are offered once, but each of them counts in the average.
        let mut all: Vec<Range<usize>> = Vec::with_capacity(jobs.bikes.len());
        let mut end = 0;
        for (place, &(bike, offered)) in jobs.bikes.iter().enumerate() {
            if offered < place {
                all.push(all[offered].clone());
                continue;
            }
            let start = end;
            while end < order.len() && trios[order[end]].bike == bike {
                end += 1;
            }
            all.push(start..end);
        }
        (order, JobsRead { units, all })
    }

    fn read_facts_of(&self, units: &mut [Units], jobs: &[Job], lasts: Option<&[Lasts]>) {
        let known = self.knows().0;
        // It has a row of numbers for each fact that it learned from, and `read_facts` stops after the last.
        let (counts, more) = self.job_facts.split_at(known.len());
        let (of_material, more) = more.split_at(more.len().min(JOB_FACTS_WITH_STOCK.len()));
        let (of_large, of_reputation) = more.split_at(more.len().min(JOB_FACTS_WITH_LARGE.len()));
        read_facts(units, known, counts, jobs);
        if let Some(lasts) = lasts {
            read_facts(units, JOB_FACTS_WITH_STOCK, of_material, lasts);
        }
        read_facts(units, JOB_FACTS_WITH_LARGE, of_large, jobs);
        read_facts(units, JOB_FACTS_WITH_REPUTATION, of_reputation, jobs);
    }

    /// For why.rs: all that is known about each of these jobs.
    pub fn known_of(&self, factory: &Factory, floor: &Floor, jobs: &[Trio]) -> Vec<Known> {
        let moment = Moment::of_jobs(factory, floor, jobs);
        let shelves = self.can_buy().then(|| Shelves::new(&moment));
        let known = |trio: &Trio| Known {
            job: moment.job(trio),
            lasts: shelves.as_ref().map(|shelves| shelves.lasts(trio)),
        };
        jobs.iter().map(known).collect()
    }

    /// The first layer after reading only this job. Two jobs that give the same look the same to it.
    pub fn units_of(&self, known: &Known) -> Units {
        let mut units = [self.job_start];
        let lasts = known.lasts.map(|lasts| [lasts]);
        let lasts = lasts.as_ref().map(|lasts| &lasts[..]);
        self.read_facts_of(&mut units, &[known.job], lasts);
        units[0]
    }

    /// The scores of all these jobs if the one at `place` were another one.
    pub fn scores_with(&self, read: &JobsRead, place: usize, new: Units) -> Vec<f32> {
        let mut units = read.units.clone();
        units[place] = new;
        self.compare(units, &read.all)
    }

    pub fn scores_read(&self, read: &JobsRead) -> Vec<f32> {
        self.compare(read.units.clone(), &read.all)
    }

    /// Which bike goes into a large machine too. `None` if it never learned that. `Some(None)`: no more.
    ///
    /// All of these bikes can go in, so it needs a clear no: a score below -`YES` for every one of
    /// them. A new network scores 0, so it begins with full machines.
    pub fn choose_next_bike(
        &self,
        factory: &Factory,
        floor: &Floor,
        trios: &[Trio],
    ) -> Option<Option<usize>> {
        let loading = floor.loading.as_ref()?;
        if self.next_bike_facts.is_empty() {
            return None;
        }
        let order = in_order_of(trios, |trio| trio.bike);
        let in_order: Vec<Trio> = order.iter().map(|&place| trios[place]).collect();
        let bikes = NextBike::all(factory, floor, &in_order, loading);
        let counts = &self.next_bike_facts;
        let scores = self.scores_of(&[0.0; UNITS], counts, NEXT_BIKE_FACTS, &bikes);
        let best = first_highest(&scores);
        Some((scores[best] >= -YES).then_some(order[best]))
    }

    pub fn choose_repair(&self, factory: &Factory, floor: &Floor, repairs: &[Repair]) -> usize {
        if repairs.len() == 1 {
            return 0;
        }
        let (order, scores) =
            self.scores_of_repairs(&Moment::of_repairs(factory, floor, repairs), repairs);
        order[first_highest(&scores)]
    }

    /// The same as `job_or_wait`, for the repairs.
    pub fn repair_or_wait(
        &self,
        factory: &Factory,
        floor: &Floor,
        repairs: &[Repair],
    ) -> Option<usize> {
        if self.repair_later_facts.is_empty() {
            return Some(self.choose_repair(factory, floor, repairs));
        }
        let moment = Moment::of_repairs(factory, floor, repairs);
        let (order, scores) = self.scores_of_repairs(&moment, repairs);
        first_highest_now(&scores, |place| {
            let later = repair_later(factory, floor, &moment, &repairs[order[place]]);
            self.is_later(&self.repair_later_facts, REPAIR_LATER_FACTS, later)
        })
        .map(|place| order[place])
    }

    fn scores_of_repairs(&self, moment: &Moment, repairs: &[Repair]) -> (Vec<usize>, Vec<f32>) {
        let order = in_order_of(repairs, |repair| (repair.machine, repair.mechanic));
        let repair = |&place: &usize| moment.repair(&repairs[place]);
        let repairs: Vec<Mending> = order.iter().map(repair).collect();
        let (start, counts) = (&self.repair_start, &self.repair_facts);
        let scores = self.scores_of(start, counts, self.knows().1, &repairs);
        (order, scores)
    }

    pub fn choose_conversion(
        &self,
        factory: &Factory,
        floor: &Floor,
        conversions: &[Conversion],
    ) -> Option<usize> {
        if self.conversion_facts.is_empty() || conversions.is_empty() {
            return None;
        }
        let order = in_order_of(conversions, |one| (one.to, one.machine, one.mechanic));
        let in_order: Vec<Conversion> = order.iter().map(|&place| conversions[place]).collect();
        let exchanges = Exchange::all(factory, floor, &in_order);
        let known: &[Fact<Exchange>] = if self.learned_from_few() {
            &FACTS_ABOUT_CONVERSIONS_THEN
        } else {
            CONVERSION_FACTS
        };
        let known = known.iter().chain(CONVERSION_FACTS_WITH_SEASON);
        let scores = self.scores_of(&[0.0; UNITS], &self.conversion_facts, known, &exchanges);
        let best = first_highest(&scores);
        (scores[best] > self.yes_above()).then_some(order[best])
    }

    pub fn pays_for(&self, factory: &Factory, floor: &Floor, help: &Help) -> bool {
        if self.sooner_facts.is_empty() {
            return false;
        }
        let sooner = Sooner::new(factory, floor, help);
        let score = self.scores_of(&[0.0; UNITS], &self.sooner_facts, SOONER_FACTS, &[sooner])[0];
        score > self.yes_above()
    }

    /// Whether it learned where material has to be bought.
    fn can_buy(&self) -> bool {
        !self.buying_facts.is_empty()
    }

    /// `None` if it never learned to buy. The two ways, by express and normally, are the options.
    pub fn buys(&self, factory: &Factory, floor: &Floor, material: usize) -> Option<Purchase> {
        if !self.can_buy() {
            return None;
        }
        let ways = Supply::both_ways(factory, floor, material)?;
        let known = BUYING_FACTS.iter().chain(BUYING_FACTS_WITH_SEASON);
        let known = known.chain(BUYING_FACTS_WITH_REPUTATION);
        let known = known.chain(BUYING_FACTS_LATELY);
        let scores = self.scores_of(&[0.0; UNITS], &self.buying_facts, known, &ways);
        let scores = [scores[0], scores[1]].map(f64::from);
        Some(buying::from_scores(factory, floor, material, scores))
    }

    /// How many seasonal people come. `None` if it never learned that. The week is the only option.
    ///
    /// A new network scores 0, and everybody comes. A clear no, -`YES`, is nobody, and between the two it
    /// goes evenly. So about half of the copies that a training tries send somebody home, with some seeds
    /// more and with others fewer. If -1 were nobody, 1 in 20 did, and with half of the seeds a small
    /// training never found out that this can be better.
    ///
    /// Only what the facts add counts. The last layer is shared by all choices, so learning which job is
    /// next also moves the score of a week without any facts, and would send people home by accident.
    pub fn seasonal_people(
        &self,
        factory: &Factory,
        floor: &Floor,
        asked: WeekOfShift,
    ) -> Option<usize> {
        if self.seasonal_facts.is_empty() {
            return None;
        }
        let week = WeekToCome::new(factory, floor, asked)?;
        let counts = &self.seasonal_facts;
        let known = SEASONAL_FACTS.iter().chain(SEASONAL_FACTS_WITH_REPUTATION);
        let score = self.scores_of(&[0.0; UNITS], counts, known, &[week])[0];
        let score = f64::from((score - self.without_facts()) / YES);
        Some(seasonal::from_score(factory, asked, score))
    }

    /// The score of an option of which nothing is known, alone.
    fn without_facts(&self) -> f32 {
        let one_option = 0..1;
        self.compare(vec![[0.0; UNITS]], &[one_option])[0]
    }

    /// Who of these learns along with this job, or nobody. It takes a clear yes, as for a conversion, so in a
    /// new network nobody learns anything. And only what the facts add counts, as for `seasonal_people`.
    pub fn who_learns(
        &self,
        factory: &Factory,
        floor: &Floor,
        job: &Trio,
        could_learn: &[usize],
    ) -> Option<usize> {
        if self.lesson_facts.is_empty() {
            return None;
        }
        let lessons = LessonToGive::all(factory, floor, job, could_learn);
        let scores = self.scores_of(&[0.0; UNITS], &self.lesson_facts, LESSON_FACTS, &lessons);
        let best = first_highest(&scores);
        (scores[best] - self.without_facts() > YES).then_some(best)
    }

    /// May finished bikes wait beside their machine today (D-075)? It takes a clear yes, as for a conversion,
    /// so a new network says no. And only what the facts add counts, as for `seasonal_people`.
    pub fn lets_bikes_wait_beside(&self, floor: &Floor) -> bool {
        if self.cart_facts.is_empty() {
            return false;
        }
        let morning = [Morning::new(floor)];
        let score = self.scores_of(&[0.0; UNITS], &self.cart_facts, CART_FACTS, &morning)[0];
        score - self.without_facts() > YES
    }

    /// The score of each option of one choice: all jobs, or all repairs. `facts` holds those of
    /// the first option, then those of the second, and so on. The facts of the other kind are 0,
    /// and 0 times anything adds nothing, so they are left out.
    pub fn scores(&self, are_repairs: bool, facts: &[f32]) -> Vec<f32> {
        let (start, counts) = if are_repairs {
            (&self.repair_start, &self.repair_facts)
        } else {
            (&self.job_start, &self.job_facts)
        };
        let options = facts.chunks_exact(counts.len());
        let units: Vec<Units> = options.map(|option| read(start, option, counts)).collect();
        let each_once = 0..units.len();
        self.compare(units, &[each_once])
    }

    /// The same for any kind of options, straight from their facts. `start` and `counts` are the first
    /// layer for this kind. It has a row of `counts` for each fact that it learned from: those that come
    /// after them, like the season for whoever never met one, are not read.
    fn scores_of<Of: 'static>(
        &self,
        start: &Units,
        counts: &[Units],
        facts: impl IntoIterator<Item = &'static Fact<Of>, IntoIter: Clone>,
        options: &[Of],
    ) -> Vec<f32> {
        let mut units = vec![*start; options.len()];
        read_facts(&mut units, facts, counts, options);
        let each_once = 0..options.len();
        self.compare(units, &[each_once])
    }

    /// For why.rs: what goes through the network for the job at `place`, of which `known` is all that is
    /// known.
    pub fn signals(&self, read: &JobsRead, place: usize, known: &Known) -> Signals {
        let mut units = read.units.clone();
        for units in &mut units {
            *units = bend(*units);
        }
        let average = average_of(&units, &read.all);
        let first = units[place];
        let start = self::read(&self.second_start, &average, &self.average);
        let second = bend(self::read(&start, &first, &self.own));
        // A unit below 0 gives 0: nothing that goes into it reaches the score. So each number on the
        // way counts with what the units after it make of it, if they are awake.
        let awake: Units =
            std::array::from_fn(|v| if second[v] > 0.0 { self.last[v] } else { 0.0 });
        let of_average = self::read(&[0.0; UNITS], &average, &self.average);
        // What one more in a unit of the first layer adds to the score, through all of the second one.
        let onwards: Units = std::array::from_fn(|u| {
            let through = (0..UNITS).map(|v| self.own[u][v] * awake[v]);
            if first[u] > 0.0 { through.sum() } else { 0.0 }
        });

        let job_facts = self.knows().0;
        let (counts, more) = self.job_facts.split_at(job_facts.len());
        let (of_material, more) = more.split_at(more.len().min(JOB_FACTS_WITH_STOCK.len()));
        let (of_large, of_reputation) = more.split_at(more.len().min(JOB_FACTS_WITH_LARGE.len()));
        let mut facts = Vec::new();
        add_signals(&mut facts, job_facts, counts, &known.job, &onwards);
        if let Some(lasts) = &known.lasts {
            add_signals(
                &mut facts,
                JOB_FACTS_WITH_STOCK,
                of_material,
                lasts,
                &onwards,
            );
        }
        add_signals(
            &mut facts,
            JOB_FACTS_WITH_LARGE,
            of_large,
            &known.job,
            &onwards,
        );
        add_signals(
            &mut facts,
            JOB_FACTS_WITH_REPUTATION,
            of_reputation,
            &known.job,
            &onwards,
        );

        Signals {
            facts,
            first: std::array::from_fn(|u| {
                std::array::from_fn(|v| first[u] * self.own[u][v] * awake[v])
            }),
            average: std::array::from_fn(|v| of_average[v] * awake[v]),
            second: std::array::from_fn(|v| second[v] * self.last[v]),
        }
    }

    /// The rest, from what the units of the first layer have after reading each option.
    ///
    /// `all` says which options the average is made of, in the order in which they are added up. The
    /// options of a bike that stands for three equal ones are in there three times.
    fn compare(&self, mut first: Vec<Units>, all: &[Range<usize>]) -> Vec<f32> {
        for units in &mut first {
            *units = bend(*units);
        }
        let average = average_of(&first, all);
        // The average is the same for all the options, so the second layer reads it only once.
        let start = read(&self.second_start, &average, &self.average);
        let score = |second: Units| -> f32 {
            let parts = bend(second).into_iter().zip(&self.last);
            parts.map(|(value, count)| value * count).sum()
        };
        let mut scores = Vec::with_capacity(first.len());
        // Four options side by side, as in `read_facts`.
        let (fours, others) = first.as_chunks::<4>();
        for four in fours {
            let mut second = [start; 4];
            for (unit, counts) in self.own.iter().enumerate() {
                for (second, first) in second.iter_mut().zip(four) {
                    add(second, first[unit], counts);
                }
            }
            scores.extend(second.map(score));
        }
        let of_one = |first: &Units| score(read(&start, first, &self.own));
        scores.extend(others.iter().map(of_one));
        scores
    }
}

/// The average of what the units gave, over the options that `all` names: see `Network::compare`.
fn average_of(first: &[Units], all: &[Range<usize>]) -> Units {
    let mut average = [0.0; UNITS];
    let share = 1.0 / all.iter().map(Range::len).sum::<usize>() as f32;
    for options in all {
        for units in &first[options.clone()] {
            add(&mut average, share, units);
        }
    }
    average
}

/// For `Network::signals`: what each of these facts of one job adds through each unit of the first layer.
/// `onwards`: what one more in such a unit adds to the score.
fn add_signals<Of>(
    signals: &mut Vec<FactSignal>,
    facts: &'static [Fact<Of>],
    counts: &[Units],
    option: &Of,
    onwards: &Units,
) {
    for (fact, counts) in facts.iter().zip(counts) {
        let value = fact.of_each(std::slice::from_ref(option))[0] as f32;
        signals.push(FactSignal {
            group: fact.group,
            name: fact.name,
            adds: std::array::from_fn(|u| value * counts[u] * onwards[u]),
        });
    }
}

/// The places of the options, sorted by names. Adding decimals in another order can change the
/// last digit of an average, and that can change the choice. So the network reads the options in
/// this order, whatever the order of the list.
fn in_order_of<T, Names: Ord>(options: &[T], names: impl Fn(&T) -> Names) -> Vec<usize> {
    let mut places: Vec<usize> = (0..options.len()).collect();
    places.sort_by_key(|&place| names(&options[place]));
    places
}

/// Of equal ones, the first: the bike that arrived first, then the first worker and machine of
/// the factory file.
fn first_highest(scores: &[f32]) -> usize {
    let mut best = 0;
    for place in 1..scores.len() {
        if scores[place] > scores[best] {
            best = place;
        }
    }
    best
}

/// The same among those that are not better started later. `None`: all of them are.
fn first_highest_now(scores: &[f32], is_later: impl Fn(usize) -> bool) -> Option<usize> {
    let best = first_highest(scores);
    if !is_later(best) {
        return Some(best); // mostly: this saves asking about all the others
    }
    let now: Vec<usize> = (0..scores.len())
        .filter(|&place| !is_later(place))
        .collect();
    let theirs: Vec<f32> = now.iter().map(|&place| scores[place]).collect();
    now.get(first_highest(&theirs)).copied()
}

/// What the 16 units of a layer have after reading these values: their start, plus each value
/// times how much it counts for them.
fn read(start: &Units, values: &[f32], counts: &[Units]) -> Units {
    let mut units = *start;
    for (&value, counts) in values.iter().zip(counts) {
        add(&mut units, value, counts);
    }
    units
}

/// The same for the units of many options, straight from their facts. It takes one fact after the other,
/// for all the options: see `Fact::of_each`. Each unit still adds up its facts in their order, so not even
/// the last digit is another one.
fn read_facts<Of: 'static>(
    units: &mut [Units],
    facts: impl IntoIterator<Item = &'static Fact<Of>, IntoIter: Clone>,
    counts: &[Units],
    options: &[Of],
) {
    let facts = facts.into_iter().zip(counts);
    let mut known: Vec<([f32; AT_ONCE], &Units)> = Vec::with_capacity(counts.len());
    for (options, units) in options.chunks(AT_ONCE).zip(units.chunks_mut(AT_ONCE)) {
        known.clear();
        for (fact, counts) in facts.clone() {
            let values = fact.of_each(options).map(|value| value as f32);
            // A fact that is 0 for all of them adds nothing. About half of them are.
            if values.iter().any(|&value| value != 0.0) {
                known.push((values, counts));
            }
        }
        // Four options side by side: the computer adds up their sums at once, in less time than one after
        // the other.
        let (fours, others) = units.as_chunks_mut::<4>();
        let mut at = 0;
        for four in fours {
            let mut sums = *four;
            for (values, counts) in &known {
                for (place, sum) in sums.iter_mut().enumerate() {
                    add(sum, values[at + place], counts);
                }
            }
            *four = sums;
            at += 4;
        }
        for unit in others {
            for (values, counts) in &known {
                add(unit, values[at], counts);
            }
            at += 1;
        }
    }
}

fn add(units: &mut Units, value: f32, counts: &Units) {
    for (unit, count) in units.iter_mut().zip(counts) {
        *unit += value * count;
    }
}

/// Known as ReLU. Not `max(0.0)`: of 0 and -0, that may give either, as the computer likes.
fn bend(units: Units) -> Units {
    units.map(|sum| if sum > 0.0 { sum } else { 0.0 })
}

/// How large each number of a new network should typically be, in the order of `Network::new`. A
/// unit that reads n values adds up n products, so each gets 1/√n: then the sum is about as large
/// as one value, whatever the layer. The starts begin at 0.
///
/// So do the rows for converting a machine and for paying to have one back sooner. Then the score of a yes
/// is 0, clearly below `YES`: a new network lets it be. With random numbers it would convert machine
/// after machine. Nothing holds it there, so it is free to learn a yes.
///
/// `choices`: it gets rows for so many of the kinds in `kinds_of_choices`, from the first one on. The rows
/// about seasonal people begin at 0 too: then everybody comes. So do those about lessons and about the rule of
/// the carts: then there are no lessons, and no bike waits beside its machine.
pub fn first_sizes(choices: usize) -> Vec<f64> {
    let inputs = JOB_FACTS.len() + REPAIR_FACTS.len() + 1;
    let of_kind = |kind: usize, facts: usize| if choices >= kind { facts } else { 0 };
    let later = JOB_LATER_FACTS.len() + REPAIR_LATER_FACTS.len();
    let one_of = |n: usize| 1.0 / (n as f64).sqrt();
    let rows = [
        (inputs, one_of(inputs)),
        (1, 0.0),
        (2 * UNITS, one_of(2 * UNITS)),
        (1, 0.0),
        (1, one_of(UNITS)),
        (of_kind(1, CONVERSION_FACTS.len()), 0.0),
        (of_kind(2, SOONER_FACTS.len()), 0.0),
        (of_kind(3, JOB_FACTS_WITH_STOCK.len()), one_of(inputs)),
        (of_kind(3, BUYING_FACTS.len()), one_of(BUYING_FACTS.len())),
        (of_kind(4, JOB_FACTS_WITH_LARGE.len()), one_of(inputs)),
        (of_kind(4, NEXT_BIKE_FACTS.len()), 0.0),
        (of_kind(5, later), 0.0),
        (of_kind(6, CONVERSION_FACTS_WITH_SEASON.len()), 0.0),
        (
            of_kind(6, BUYING_FACTS_WITH_SEASON.len()),
            one_of(BUYING_FACTS.len()),
        ),
        (of_kind(7, SEASONAL_FACTS.len()), 0.0),
        (of_kind(8, LESSON_FACTS.len()), 0.0),
        (of_kind(9, CART_FACTS.len()), 0.0),
        (of_kind(10, SEASONAL_FACTS_WITH_REPUTATION.len()), 0.0),
        (of_kind(10, JOB_FACTS_WITH_REPUTATION.len()), one_of(inputs)),
        (
            of_kind(10, BUYING_FACTS_WITH_REPUTATION.len()),
            one_of(BUYING_FACTS.len()),
        ),
        (
            of_kind(11, BUYING_FACTS_LATELY.len()),
            one_of(BUYING_FACTS.len()),
        ),
    ];
    rows.into_iter()
        .flat_map(|(rows, size)| vec![size; rows * UNITS])
        .collect()
}

/// Where the rows are that melt a little in each generation, in a network of so many numbers: those about
/// seasonal people, about lessons and about the rule of the carts. Nowhere if it learned without. See `MELTS`
/// in learning.rs.
pub fn that_melt(numbers: usize) -> Range<usize> {
    let end = first_sizes(9).len() + SEASONAL_FACTS_WITH_REPUTATION.len() * UNITS;
    first_sizes(6).len().min(numbers)..end.min(numbers)
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::luck::Luck;

    /// Many options are read at once, four of them side by side, and a fact that is 0 for all of them is
    /// left out. That saves time, and may never change a score, not even in its last digit.
    #[test]
    fn many_options_read_at_once_give_exactly_what_each_gives_alone() {
        let mut luck = Luck::of("options");
        let mut way = |by_express| Supply {
            by_express,
            delivery_days: 10.0 * luck.share(),
            there: 40.0 * luck.share(),
            comes_before: 0.0,
            comes_later: 0.0,
            needed_on_the_floor: 10.0 * luck.share(),
            needed_by_then: 20.0 * luck.share(),
            needed: 0.0,
            days_with_orders: 5.0 * luck.share(),
            express_costs: 0.0,
            bikes_a_day: 1000.0 * luck.share(),
            free_room: luck.share(),
            room_for_a_day: 0.2 * luck.share(),
            season: 100,
            last_week: luck.share() - 0.5,
            last_four_weeks: 0.0,
            reputation_lost: 0.0,
        };
        // 39 are more than are read at once, and the last 3 are no four.
        let options: Vec<Supply> = (0..39).map(|n| way(n % 3 == 0)).collect();
        let mut row = || [(); UNITS].map(|()| luck.share() as f32 - 0.5);
        let start = row();
        let counts: Vec<Units> = BUYING_FACTS.iter().map(|_| row()).collect();

        let mut at_once = vec![start; options.len()];
        read_facts(&mut at_once, BUYING_FACTS, &counts, &options);

        let alone = |option: &Supply| {
            let value = |fact: &Fact<Supply>| fact.of_each(std::slice::from_ref(option))[0] as f32;
            let facts: Vec<f32> = BUYING_FACTS.iter().map(value).collect();
            read(&start, &facts, &counts)
        };
        let alone: Vec<Units> = options.iter().map(alone).collect();
        assert_eq!(at_once, alone);
    }
}
