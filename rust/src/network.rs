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
//! Learning is changing the numbers, and Python does that. The network only runs here, in training
//! as on the web page. It only adds and multiplies, which gives the same digits on every computer.

use crate::buying::{self, Purchase, Supply};
use crate::choices::{Jobs, Repair, Trio};
use crate::conversion::{Conversion, Exchange};
use crate::factory::Factory;
use crate::facts::{
    BUYING_FACTS, BUYING_FACTS_WITH_SEASON, CONVERSION_FACTS, CONVERSION_FACTS_WITH_SEASON, Fact,
    JOB_FACTS, JOB_FACTS_WITH_LARGE, JOB_FACTS_WITH_STOCK, JOB_LATER_FACTS, Job, Mending, Moment,
    NEXT_BIKE_FACTS, REPAIR_FACTS, REPAIR_LATER_FACTS, SOONER_FACTS, Shelves,
};
use crate::floor::Floor;
use crate::later::{Ahead, repair_later};
use crate::published::{
    CONVERSION_FACTS_THEN, FACTS_ABOUT_CONVERSIONS_THEN, JOB_FACTS_KNOWN_THEN, JOB_FACTS_THEN,
    NEW_FACTS, REPAIR_FACTS_THEN,
};
use crate::sooner::{Help, Sooner};
use std::ops::Range;

/// In each of the two layers.
const UNITS: usize = 16;

/// One value for each unit of a layer. Or, in a network, how much one thing that is read counts
/// for each of them.
type Units = [f32; UNITS];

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
    /// - after them maybe a row per fact about the season, for a conversion and then for buying.
    pub fn new(numbers: &[f32]) -> Result<Network, String> {
        let needed = first_sizes(false, false, false, false, false, false).len();
        let with_more = first_sizes(true, false, false, false, false, false).len();
        let with_sooner = first_sizes(true, true, false, false, false, false).len();
        let with_stock = first_sizes(true, true, true, false, false, false).len();
        let with_large = first_sizes(true, true, true, true, false, false).len();
        let with_waiting = first_sizes(true, true, true, true, true, false).len();
        let with_season = first_sizes(true, true, true, true, true, true).len();
        let published = with_more - NEW_FACTS * UNITS;
        let known = [
            needed,
            with_more,
            with_sooner,
            with_stock,
            with_large,
            with_waiting,
            with_season,
            published,
        ];
        if !known.contains(&numbers.len()) {
            return Err(format!(
                "{} numbers for a network of {needed}, or {with_more} with conversions, or \
                 {with_sooner} with express parts and calls too, or {with_stock} with stock too, or \
                 {with_large} with large machines too, or {with_waiting} with waiting too, or \
                 {with_season} with seasons too",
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
            self.scores_of_jobs(factory, floor, &Moment::new(factory, floor), jobs);
        order[first_highest(&scores)]
    }

    /// The best job that is not better started later. `None`: all of them are, and that is a clear yes for each, as
    /// to a conversion. So a new network never waits.
    pub fn job_or_wait(&self, factory: &Factory, floor: &Floor, jobs: &Jobs) -> Option<usize> {
        if self.job_later_facts.is_empty() {
            return Some(self.choose_job(factory, floor, jobs));
        }
        let moment = Moment::new(factory, floor);
        let ahead = Ahead::new(factory, floor, &moment);
        let (order, scores) = self.scores_of_jobs(factory, floor, &moment, jobs);
        first_highest_now(&scores, |place| {
            let later = ahead.job(&jobs.trios[order[place]]);
            self.is_later(&self.job_later_facts, JOB_LATER_FACTS, &later)
        })
        .map(|place| order[place])
    }

    fn is_later<Of>(&self, counts: &[Units], facts: &[Fact<Of>], option: &Of) -> bool {
        let facts: Vec<f32> = facts.iter().map(|fact| fact.of(option) as f32).collect();
        self.read_options(&[0.0; UNITS], counts, &facts)[0] > LATER
    }

    /// The jobs in the order of their names, and the score of each.
    fn scores_of_jobs(
        &self,
        factory: &Factory,
        floor: &Floor,
        moment: &Moment,
        jobs: &Jobs,
    ) -> (Vec<usize>, Vec<f32>) {
        let trios = &jobs.trios;
        let order = in_order_of(trios, |trio| (trio.bike, trio.worker, trio.machine));
        let known = self.knows().0;
        let shelves = self.can_buy().then(|| Shelves::new(factory, floor));
        let about_large = if self.next_bike_facts.is_empty() {
            &[]
        } else {
            JOB_FACTS_WITH_LARGE
        };
        let mut facts = Vec::with_capacity(trios.len() * self.job_facts.len());
        for &place in &order {
            let job = moment.job(&trios[place]);
            facts.extend(known.iter().map(|fact| fact.of(&job) as f32));
            if let Some(shelves) = &shelves {
                let lasts = shelves.lasts(&trios[place]);
                let about = JOB_FACTS_WITH_STOCK.iter();
                facts.extend(about.map(|fact| fact.of(&lasts) as f32));
            }
            facts.extend(about_large.iter().map(|fact| fact.of(&job) as f32));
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
        let scores = self.read_equal_options(&self.job_start, &self.job_facts, &facts, &all);
        (order, scores)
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
        let moment = Moment::new(factory, floor);
        let order = in_order_of(trios, |trio| trio.bike);
        let mut facts = Vec::with_capacity(trios.len() * NEXT_BIKE_FACTS.len());
        for &place in &order {
            let bike = moment.next_bike(&trios[place], loading);
            facts.extend(NEXT_BIKE_FACTS.iter().map(|fact| fact.of(&bike) as f32));
        }
        let scores = self.read_options(&[0.0; UNITS], &self.next_bike_facts, &facts);
        let best = first_highest(&scores);
        Some((scores[best] >= -YES).then_some(order[best]))
    }

    pub fn choose_repair(&self, factory: &Factory, floor: &Floor, repairs: &[Repair]) -> usize {
        if repairs.len() == 1 {
            return 0;
        }
        let (order, scores) = self.scores_of_repairs(&Moment::new(factory, floor), repairs);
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
        let moment = Moment::new(factory, floor);
        let (order, scores) = self.scores_of_repairs(&moment, repairs);
        first_highest_now(&scores, |place| {
            let later = repair_later(factory, floor, &moment, &repairs[order[place]]);
            self.is_later(&self.repair_later_facts, REPAIR_LATER_FACTS, &later)
        })
        .map(|place| order[place])
    }

    fn scores_of_repairs(&self, moment: &Moment, repairs: &[Repair]) -> (Vec<usize>, Vec<f32>) {
        let order = in_order_of(repairs, |repair| (repair.machine, repair.mechanic));
        let known = self.knows().1;
        let mut facts = Vec::with_capacity(repairs.len() * known.len());
        for &place in &order {
            let repair = moment.repair(&repairs[place]);
            facts.extend(known.iter().map(|fact| fact.of(&repair) as f32));
        }
        (order, self.scores(true, &facts))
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
        let exchanges = Exchange::all(factory, floor, conversions);
        let order = in_order_of(conversions, |one| (one.to, one.machine, one.mechanic));
        let known: &[Fact<Exchange>] = if self.learned_from_few() {
            &FACTS_ABOUT_CONVERSIONS_THEN
        } else {
            CONVERSION_FACTS
        };
        // It has a row of numbers for each fact that it learned from, so `take` leaves out the season if it
        // never met one.
        let known = known.iter().chain(CONVERSION_FACTS_WITH_SEASON);
        let known = known.take(self.conversion_facts.len());
        let mut facts = Vec::with_capacity(conversions.len() * self.conversion_facts.len());
        for &place in &order {
            let of_one = known.clone().map(|fact| fact.of(&exchanges[place]) as f32);
            facts.extend(of_one);
        }
        let scores = self.read_options(&[0.0; UNITS], &self.conversion_facts, &facts);
        let best = first_highest(&scores);
        (scores[best] > self.yes_above()).then_some(order[best])
    }

    pub fn pays_for(&self, factory: &Factory, floor: &Floor, help: &Help) -> bool {
        if self.sooner_facts.is_empty() {
            return false;
        }
        let sooner = Sooner::new(factory, floor, help);
        let facts: Vec<f32> = SOONER_FACTS.iter().map(|f| f.of(&sooner) as f32).collect();
        self.read_options(&[0.0; UNITS], &self.sooner_facts, &facts)[0] > self.yes_above()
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
        let known = known.take(self.buying_facts.len()); // as for a conversion
        let of_a_way = |way| {
            known
                .clone()
                .map(move |fact: &Fact<Supply>| fact.of(way) as f32)
        };
        let facts = ways.iter().flat_map(of_a_way);
        let facts: Vec<f32> = facts.collect();
        let scores = self.read_options(&[0.0; UNITS], &self.buying_facts, &facts);
        let scores = [scores[0], scores[1]].map(f64::from);
        Some(buying::from_scores(factory, floor, material, scores))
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
        self.read_options(start, counts, facts)
    }

    /// `start` and `counts` are the first layer for this kind of option.
    fn read_options(&self, start: &Units, counts: &[Units], facts: &[f32]) -> Vec<f32> {
        let each_once = 0..facts.len() / counts.len();
        self.read_equal_options(start, counts, facts, &[each_once])
    }

    /// `all` says which options the average is made of, in the order in which they are added up. The
    /// options of a bike that stands for three equal ones are in there three times.
    fn read_equal_options(
        &self,
        start: &Units,
        counts: &[Units],
        facts: &[f32],
        all: &[Range<usize>],
    ) -> Vec<f32> {
        let first: Vec<Units> = facts
            .chunks_exact(counts.len())
            .map(|option| bend(read(start, option, counts)))
            .collect();

        let mut average = [0.0; UNITS];
        let share = 1.0 / all.iter().map(Range::len).sum::<usize>() as f32;
        for options in all {
            for units in &first[options.clone()] {
                add(&mut average, share, units);
            }
        }
        // The average is the same for all the options, so the second layer reads it only once.
        let start = read(&self.second_start, &average, &self.average);
        let score = |own: &Units| -> f32 {
            let second = bend(read(&start, own, &self.own));
            let parts = second.iter().zip(&self.last);
            parts.map(|(value, count)| value * count).sum()
        };
        first.iter().map(score).collect()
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
/// `with_more`: for a factory where machines can be converted. `with_sooner`: also for one
/// with express parts or mechanics who are called in, and these rows are never without the ones before them.
/// The same goes for `with_stock`, for `with_large`, for `with_waiting` and for `with_season`.
pub fn first_sizes(
    with_more: bool,
    with_sooner: bool,
    with_stock: bool,
    with_large: bool,
    with_waiting: bool,
    with_season: bool,
) -> Vec<f64> {
    let inputs = JOB_FACTS.len() + REPAIR_FACTS.len() + 1;
    let with_waiting = with_waiting || with_season;
    let with_large = with_large || with_waiting;
    let with_stock = with_stock || with_large;
    let with_sooner = with_sooner || with_stock;
    let if_more = |facts: usize| if with_more || with_sooner { facts } else { 0 };
    let if_sooner = if with_sooner { SOONER_FACTS.len() } else { 0 };
    let if_stock = |facts: usize| if with_stock { facts } else { 0 };
    let if_large = |facts: usize| if with_large { facts } else { 0 };
    let if_season = |facts: usize| if with_season { facts } else { 0 };
    let later = JOB_LATER_FACTS.len() + REPAIR_LATER_FACTS.len();
    let one_of = |n: usize| 1.0 / (n as f64).sqrt();
    let rows = [
        (inputs, one_of(inputs)),
        (1, 0.0),
        (2 * UNITS, one_of(2 * UNITS)),
        (1, 0.0),
        (1, one_of(UNITS)),
        (if_more(CONVERSION_FACTS.len()), 0.0),
        (if_sooner, 0.0),
        (if_stock(JOB_FACTS_WITH_STOCK.len()), one_of(inputs)),
        (if_stock(BUYING_FACTS.len()), one_of(BUYING_FACTS.len())),
        (if_large(JOB_FACTS_WITH_LARGE.len()), one_of(inputs)),
        (if_large(NEXT_BIKE_FACTS.len()), 0.0),
        (if with_waiting { later } else { 0 }, 0.0),
        (if_season(CONVERSION_FACTS_WITH_SEASON.len()), 0.0),
        (
            if_season(BUYING_FACTS_WITH_SEASON.len()),
            one_of(BUYING_FACTS.len()),
        ),
    ];
    rows.into_iter()
        .flat_map(|(rows, size)| vec![size; rows * UNITS])
        .collect()
}
