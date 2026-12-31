//! Buying material (D-065). Each morning, when the deliveries of the day are in the warehouse, the
//! game asks for one material after the other: how much of it to buy, by express and normally?
//!
//! Everybody but the simple rule thinks in days: fill it up until there is enough for so many of
//! them, once for each of the two ways. So the same answer fits tubes and paint, and "nothing" is
//! any number of days for which there is enough already.
//!
//! **A day is one of this season** (D-072): in a busy one it needs more than on average, and everybody
//! knows what season it is. So the same answer also fits a busy season and a quiet one.

use crate::factory::{Factory, MINUTES_PER_DAY};
use crate::floor::{Bike, BikeState, Floor};
use crate::lately::LONGEST;
use crate::made_up::WORKING_DAYS;
use crate::reputation::BEST;
use crate::score::open_minutes_until;
use crate::stock::{self, Delivery, MaterialNumbers};

/// What to buy of one material on one morning, as amounts (see `stock.rs`). Of what doesn't fit in
/// the warehouse any more, nothing comes.
#[derive(Clone, Copy, Debug, Default, PartialEq)]
pub struct Purchase {
    pub by_express: u64,
    pub normally: u64,
}

/// In which order the materials are asked about, whoever buys: the last room in the warehouse goes to
/// the first ones. First comes the one that covers the smallest share of what is used until a normal
/// delivery is there, today included, with what is on its way.
///
/// A share, as in the answer of a learner, and not the days that are missing: paint for 2 of 3 days is
/// closer to running out than wheels for 7 of 9, though more days of wheels are missing. In days of an
/// average season: another one changes all the shares alike.
pub fn who_is_first(factory: &Factory, floor: &Floor) -> Vec<usize> {
    let materials = factory
        .numbers
        .stock
        .iter()
        .flat_map(|stock| &stock.materials);
    let covered: Vec<f64> = (materials.zip(&floor.stock))
        .map(|(about, here)| {
            let used_until_then = about.used_on_a_usual_day * (about.normal_days + 1);
            here.with_what_is_on_the_way() as f64 / used_until_then as f64
        })
        .collect();
    let mut order: Vec<usize> = (0..covered.len()).collect();
    order.sort_by(|&a, &b| covered[a].total_cmp(&covered[b])); // equal ones stay as in the file
    order
}

/// Orders what was asked for: by express first, or that would be left out when the warehouse gets
/// full.
pub fn order(
    factory: &Factory,
    floor: &mut Floor,
    material: usize,
    purchase: Purchase,
) -> Vec<Delivery> {
    let Some(numbers) = &factory.numbers.stock else {
        return Vec::new();
    };
    let about = &numbers.materials[material];
    let ways = [(true, purchase.by_express), (false, purchase.normally)];
    let mut bought = Vec::new();
    for (express, amount) in ways {
        let arrives = floor.now + about.delivery_days(express) * MINUTES_PER_DAY;
        bought.extend(stock::buy(
            factory, floor, material, amount, express, arrives,
        ));
    }
    bought
}

/// Fills a material up to two levels, given as amounts. By express: with what is there and what
/// comes no later than that. Normally: with all that is there or on its way.
pub fn fill_up(factory: &Factory, floor: &Floor, material: usize, levels: Purchase) -> Purchase {
    let Some(numbers) = &factory.numbers.stock else {
        return Purchase::default();
    };
    let here = &floor.stock[material];
    let express_days = numbers.materials[material].delivery_days(true);
    let by_express = floor.now + express_days * MINUTES_PER_DAY;
    let too_late = here
        .on_the_way
        .iter()
        .filter(|one| one.arrives > by_express);
    let too_late: u64 = too_late.map(|one| one.amount).sum();
    let all = here.with_what_is_on_the_way();
    // `saturating_sub` stops at 0: there is enough.
    let express = (levels.by_express + too_late).saturating_sub(all);
    Purchase {
        by_express: express,
        normally: levels.normally.saturating_sub(all + express),
    }
}

/// What the answer of a learner means: one score for each of the two ways, by express first.
///
/// It says how many times to have what is used until such a delivery is there, today included: 0 is
/// once, 1 is twice, -1 is half. A learner begins with random numbers. If it then answered in days,
/// it would buy nearly nothing, or nearly everything by express, and lose so much in every run that
/// one mistake looks like the other.
pub fn from_scores(
    factory: &Factory,
    floor: &Floor,
    material: usize,
    scores: [f64; 2],
) -> Purchase {
    let Some(numbers) = &factory.numbers.stock else {
        return Purchase::default();
    };
    let about = &numbers.materials[material];
    let [by_express, normally] = [(true, scores[0]), (false, scores[1])].map(|(express, score)| {
        // At most 64 times: more than anybody needs, and the amounts stay small enough to add up.
        let times = libm::exp2(score.min(6.0));
        let days = times * (about.delivery_days(express) + 1) as f64;
        about.for_days(days, floor.season)
    });
    let levels = Purchase {
        by_express,
        normally,
    };
    fill_up(factory, floor, material, levels)
}

/// The simple rule, for whoever never learned to buy. It only knows what a day of this season needs.
///
/// It fills up each material for as many days as the factory file says, see
/// `StockNumbers::filled_up`. All of them together fit in the warehouse, so none takes the place of
/// another one. It buys by express what would be missing before the next express delivery could be
/// there, and the rest at the normal price.
pub fn simple_rule(factory: &Factory, floor: &Floor, material: usize) -> Purchase {
    let Some(numbers) = &factory.numbers.stock else {
        return Purchase::default();
    };
    let about = &numbers.materials[material];
    let full = numbers.filled_up(material, floor.season);
    // Today is a day too.
    let a_day = about.used_a_day(stock::buys_for(floor.season));
    let needed_until_then = a_day * (about.express_days + 1);
    let has = floor.stock[material].with_what_is_on_the_way();
    let levels = Purchase {
        by_express: needed_until_then,
        normally: full,
    };
    let mut purchase = fill_up(factory, floor, material, levels);
    purchase.by_express = purchase.by_express.min(full.saturating_sub(has)); // no more than that
    purchase.normally = full.saturating_sub(has + purchase.by_express);
    purchase
}

/// What is known about a material on a morning, for one of the two ways to buy it. Most of it says
/// for how many days of this season it would be enough. Nobody knows which orders are still to come.
pub struct Supply {
    pub by_express: bool,
    /// Until a delivery bought now is there.
    pub delivery_days: f64,
    pub there: f64,
    /// On its way, and there no later than a delivery bought now.
    pub comes_before: f64,
    pub comes_later: f64,
    /// The bikes that are begun still need it: they stand in the factory, or are at work.
    pub needed_on_the_floor: f64,
    /// The orders that would be late if they had to wait for a delivery bought now, those on the
    /// floor included.
    pub needed_by_then: f64,
    /// All the orders that are known.
    pub needed: f64,
    /// Working days that bring new orders, until a delivery bought tomorrow could be there.
    pub days_with_orders: f64,
    /// The hurry, for a day of it, in the currency of the factory file. 0 for the normal way.
    pub express_costs: f64,
    /// How many bikes of a day need it.
    pub bikes_a_day: f64,
    /// Of the warehouse: what is free, and what a day of it takes.
    pub free_room: f64,
    pub room_for_a_day: f64,
    pub season: u64,
    /// Points, see `Floor::reputation`.
    pub reputation_lost: f64,
    /// How much more of it than usual the bikes of the last week needed, and of the last four weeks, see
    /// `lately.rs`.
    pub last_week: f64,
    pub last_four_weeks: f64,
}

impl Supply {
    /// By express, then the normal way.
    pub fn both_ways(factory: &Factory, floor: &Floor, material: usize) -> Option<[Supply; 2]> {
        let stock = factory.numbers.stock.as_ref()?;
        let about = &stock.materials[material];
        let here = &floor.stock[material];
        let a_day = about.used_a_day(floor.season);
        let days = |amount: u64| amount as f64 / a_day as f64;
        let need = Need::new(factory, floor, about);
        // A small function, to ask for one week and for four.
        let lately = |days| {
            let today = floor.now / MINUTES_PER_DAY;
            floor.lately.more_than_usual(factory, material, today, days)
        };
        let today = floor.now / MINUTES_PER_DAY;
        let days_with_orders = (floor.orders_end / MINUTES_PER_DAY + 1).saturating_sub(today);
        let taken: u64 = (stock.materials.iter().zip(&floor.stock))
            .map(|(about, stock)| about.cm3(stock.with_what_is_on_the_way()))
            .sum();
        let warehouse = stock.warehouse_cm3 as f64;
        Some([true, false].map(|by_express| {
            let delivery_days = about.delivery_days(by_express);
            let arrives = floor.now + delivery_days * MINUTES_PER_DAY;
            let on_the_way = here.on_the_way.iter();
            let (before, later) = on_the_way.partition::<Vec<_>, _>(|one| one.arrives <= arrives);
            let sum = |all: Vec<&Delivery>| all.iter().map(|one| one.amount).sum();
            let more = stock.express_percent_more * a_day;
            Supply {
                by_express,
                delivery_days: delivery_days as f64,
                there: days(here.there),
                comes_before: days(sum(before)),
                comes_later: days(sum(later)),
                needed_on_the_floor: days(need.on_the_floor),
                needed_by_then: days(need.by_then[usize::from(!by_express)]),
                needed: days(need.of_all),
                days_with_orders: days_with_orders.min(delivery_days + 1) as f64,
                express_costs: if by_express {
                    more as f64 / 10_000.0
                } else {
                    0.0
                },
                bikes_a_day: about.bikes_a_day(floor.season),
                reputation_lost: BEST - floor.reputation,
                last_week: lately(WORKING_DAYS),
                last_four_weeks: lately(LONGEST),
                free_room: (warehouse - taken as f64).max(0.0) / warehouse,
                room_for_a_day: about.cm3(a_day) as f64 / warehouse,
                season: floor.season,
            }
        }))
    }
}

/// What the known orders still need of a material, as amounts.
#[derive(Default)]
struct Need {
    on_the_floor: u64,
    /// By express, then the normal way: see `Supply::needed_by_then`.
    by_then: [u64; 2],
    of_all: u64,
}

impl Need {
    fn new(factory: &Factory, floor: &Floor, about: &MaterialNumbers) -> Need {
        let open = |minute| open_minutes_until(minute, factory.numbers.open_minutes) as f64;
        let there = [true, false]
            .map(|express| open(floor.now + about.delivery_days(express) * MINUTES_PER_DAY));
        let mut need = Need::default();
        for &place in &floor.unfinished {
            let bike = &floor.bikes[place];
            let amount = still_needs(about, bike);
            if amount == 0 {
                continue;
            }
            need.of_all += amount;
            let is_begun = is_on_the_floor(factory, bike);
            if is_begun {
                need.on_the_floor += amount;
            }
            // The latest moment to start the step: its work and all after it have to be done.
            let order = &bike.order;
            let here = factory.usual_minutes(about.step, order).unwrap_or(0.0);
            let after =
                factory.work_after(about.step, order) + factory.ways_after(about.step, order);
            let latest = open(order.deadline) - here - after;
            for (by_then, there) in need.by_then.iter_mut().zip(there) {
                if is_begun || latest < there {
                    *by_then += amount;
                }
            }
        }
        need
    }
}

/// What an unfinished bike will still take of this material. 0 once it has taken it.
pub fn still_needs(about: &MaterialNumbers, bike: &Bike) -> u64 {
    let need = about.need(&bike.order);
    if need == 0 || about.step < bike.has_material_until {
        return 0; // most need none: saves time
    }
    let is_to_come = match bike.state {
        BikeState::WaitingFor { step } => step <= about.step,
        BikeState::InWork { step, .. } | BikeState::Paused { step, .. } => step < about.step,
        BikeState::Blocked { next_step, .. } | BikeState::OnTheWay { next_step, .. } => {
            next_step <= about.step
        }
        BikeState::Finished { .. } | BikeState::NeverCame => false,
    };
    if is_to_come { need } else { 0 }
}

/// It was begun and is not finished. Before that, an order is only on paper.
pub fn is_on_the_floor(factory: &Factory, bike: &Bike) -> bool {
    match bike.state {
        BikeState::WaitingFor { .. } => bike.stands_in_area(factory),
        BikeState::Finished { .. } | BikeState::NeverCame => false,
        _ => true,
    }
}
