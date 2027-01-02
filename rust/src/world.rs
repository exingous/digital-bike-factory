//! The world changes without a word (D-077). Now and then, in a long run, demand jumps or falls for
//! good, one part gets dearer or cheaper, wages rise, or one customer orders a lot at once. The factory
//! file says how often and how large (`surprises`).
//!
//! **Drawn before the run**, each week and kind with luck of its own. So every method meets the same
//! surprises, and a longer run has those of a shorter one in the same weeks. The orders, the step times
//! and the breakdowns are those of the run without surprises; a jump adds customers or takes some away.
//!
//! **Nobody is told.** Prices and wages are seen on the Monday when they change (`Today`). A large order
//! is seen when it comes. A jump of demand is not told at all: what everybody expects of a day
//! (`Floor::season`) is still the season and the curve, until the orders of the last weeks differ too
//! much from that (`World::expected`). Then the factory expects what they show.

use crate::floor::{Bike, BikeState};
use crate::format::MOST_BIKES_IN_AN_ORDER;
use crate::luck::Luck;
use crate::made_up::{BikesOrdered, Kind, LuckNumbers, MadeUpRun, WORKING_DAYS, one_bike};
use crate::made_up::{step_times, week_of_orders};
use crate::reputation::MINUTES_PER_WEEK;
use crate::score::open_minutes_between;
use crate::seasons::Demand;
use crate::stock::Used;

/// Prices and wages are counted in thousandths of what the factory file says.
pub const AS_IN_THE_FILE: u64 = 1000;

/// The part of the factory file about it, with the names for what is said afterwards.
#[cfg_attr(feature = "python", derive(pyo3::FromPyObject), pyo3(from_item_all))]
pub struct SurpriseNumbers {
    pub demand_jumps: Sometimes,
    pub part_prices: Sometimes,
    pub wage_rises: Sometimes,
    /// Its size is in days of usual orders, that of the others in percent.
    pub large_orders: Sometimes,
    /// The factory compares the orders of so many weeks with what it expected of them, and takes a
    /// difference of up to so many percent for chance.
    pub orders_watched_weeks: u64,
    pub taken_for_chance_percent: u64,
    pub models: Vec<String>,
    pub colours: Vec<String>,
    /// Each part with the places of its materials in the warehouse: all its kinds, or all paints.
    pub parts: Vec<(String, Vec<usize>)>,
}

#[cfg_attr(feature = "python", derive(pyo3::FromPyObject), pyo3(from_item_all))]
pub struct Sometimes {
    /// On average once in so many weeks.
    pub once_in_weeks: u64,
    /// From the smallest to the largest, whole numbers. Below 0 is a fall.
    pub size: (i64, i64),
}

/// One thing that happens in a run.
#[derive(Clone, Debug)]
#[cfg_attr(
    feature = "python",
    derive(pyo3::FromPyObject, pyo3::IntoPyObject),
    pyo3(from_item_all)
)]
pub struct Surprise {
    /// From 0: on its Monday, but a large order at any moment of it.
    pub week: u64,
    /// "demand", "price", "wages" or "large order".
    pub kind: String,
    /// In percent, or the days of orders of a large one.
    pub size: i64,
    /// The sentence that says afterwards what happened.
    pub said: String,
    /// Of a price: the materials that it is about.
    materials: Vec<usize>,
    /// Of a large order: the number of its first bike (`Bike::number`), and how many bikes it has.
    pub large: Option<(usize, usize)>,
}

/// All that happens in one run. Empty for most runs. Python holds it as plain entries.
#[derive(Clone, Default)]
#[cfg_attr(
    feature = "python",
    derive(pyo3::FromPyObject, pyo3::IntoPyObject),
    pyo3(from_item_all)
)]
pub struct World {
    pub happens: Vec<Surprise>,
    watched_weeks: u64,
    chance_percent: u64,
    bikes_per_day: u64,
}

/// What prices and wages are now, as whoever chooses sees them. The default: as in the file.
#[derive(Clone, Debug, Default)]
pub struct Today {
    /// Of each material, in thousandths of the price in the file. Empty: all as in the file.
    prices: Vec<u64>,
    /// So many thousandths are wages above those of the file. They never fall.
    wages_more: u64,
}

impl Today {
    pub fn price(&self, material: usize) -> u64 {
        *self.prices.get(material).unwrap_or(&AS_IN_THE_FILE)
    }

    pub fn wages(&self) -> u64 {
        AS_IN_THE_FILE + self.wages_more
    }
}

impl World {
    /// Is this the world of a run in which surprises can happen?
    pub fn can_change(&self) -> bool {
        self.watched_weeks > 0
    }

    /// The price of a material in week `week`, in thousandths of the one in the file.
    fn price(&self, material: usize, week: u64) -> u64 {
        let its = |it: &&Surprise| it.week <= week && it.materials.contains(&material);
        let changes = self.happens.iter().filter(its);
        changes.fold(AS_IN_THE_FILE, |price, it| percent_more(price, it.size))
    }

    /// The same of wages.
    fn wages(&self, week: u64) -> u64 {
        let rises = (self.happens.iter()).filter(|it| it.week <= week && it.kind == "wages");
        rises.fold(AS_IN_THE_FILE, |wages, it| percent_more(wages, it.size))
    }

    pub fn price_at(&self, material: usize, minute: u64) -> u64 {
        self.price(material, minute / MINUTES_PER_WEEK)
    }

    /// What this material cost, in cents, at the normal price of the day when it was used.
    pub fn worth(&self, used: &Used, minute: u64) -> i64 {
        let price = self.price_at(used.material, minute);
        ((used.amount * price + 500) / AS_IN_THE_FILE) as i64
    }

    pub fn wages_at(&self, minute: u64) -> u64 {
        self.wages(minute / MINUTES_PER_WEEK)
    }

    /// Prices and wages from the Monday of this week on. `materials`: how many there are.
    pub fn today(&self, week: u64, materials: usize) -> Today {
        if self.happens.is_empty() {
            return Today::default();
        }
        Today {
            prices: (0..materials).map(|it| self.price(it, week)).collect(),
            wages_more: self.wages(week) - AS_IN_THE_FILE,
        }
    }

    /// What a usual day is expected to bring on the Monday of week `week`, in percent of the
    /// `bikes_per_day` of the file (`Floor::season`). `known`: what the season and the curve say, for
    /// every week. `bikes`: those that have come.
    ///
    /// The bikes of the last weeks are compared with what was known of those weeks. A large order
    /// does not count: everybody can see that it is one. Customers who stayed away are not seen.
    pub fn expected(&self, week: u64, known: &[u64], bikes: &[Bike]) -> u64 {
        let usual = known[week as usize];
        let weeks = self.watched_weeks;
        if weeks == 0 || week < weeks {
            return usual;
        }
        let (from, until) = ((week - weeks) * MINUTES_PER_WEEK, week * MINUTES_PER_WEEK);
        let is_large = |number: usize| {
            let mut large = self.happens.iter().filter_map(|it| it.large);
            large.any(|(first, how_many)| (first..first + how_many).contains(&number))
        };
        // The bikes are in the order in which they came, so only the last ones are looked at.
        let lately = bikes.iter().rev();
        let lately = lately.take_while(|bike| bike.order.release >= from);
        let came = lately
            .filter(|bike| bike.order.release < until)
            .filter(|bike| bike.state != BikeState::NeverCame && !is_large(bike.number))
            .count() as u64;
        let known_then = &known[(week - weeks) as usize..week as usize];
        let expected = known_then.iter().sum::<u64>() * WORKING_DAYS * self.bikes_per_day / 100;
        let percent = (came * 100 + expected / 2) / expected.max(1);
        if percent.abs_diff(100) <= self.chance_percent {
            usual
        } else {
            ((usual * percent + 50) / 100).max(1)
        }
    }
}

/// What is so many percent more, or less below 0.
fn percent_more(amount: u64, percent: i64) -> u64 {
    (amount * 100_u64.saturating_add_signed(percent) + 50) / 100
}

/// Does this kind happen in this week, and how large? Never a change of 0.
fn drawn(numbers: &Sometimes, kind: &str, whose: &str, week: u64) -> Option<(i64, Luck)> {
    let mut luck = Luck::of(&format!("{kind} surprise of {whose}, week {week}"));
    if luck.below(numbers.once_in_weeks) != 0 {
        return None;
    }
    let (from, to) = numbers.size;
    let holds_0 = from <= 0 && 0 <= to && from < to;
    let mut size = from + luck.below((to - from) as u64 + u64::from(!holds_0)) as i64;
    if holds_0 && size >= 0 {
        size += 1;
    }
    Some((size, luck))
}

/// Draws the surprises of a long run of so many weeks, and lets the orders follow them. `usual_day`:
/// the bikes of a usual day of a week before any jump, `demand`: what its orders are like.
pub(crate) fn happen(
    run: &mut MadeUpRun,
    numbers: &LuckNumbers,
    kind: Kind,
    weeks: u64,
    usual_day: impl Fn(u64) -> u64,
    demand: impl Fn(u64) -> Demand,
) {
    let Some(rules) = &numbers.surprises else {
        return;
    };
    let whose = run.whose.clone();
    let varies = numbers.step_time_variation_percent;
    // Each order with the step times of its bikes, to stay together while orders come and go. The last
    // says whether it is a large one.
    let mut percents = std::mem::take(&mut run.percents).into_iter();
    let mut left = (std::mem::take(&mut run.orders).into_iter())
        .map(|order| {
            let its = percents.by_ref().take(order.quantity as usize).collect();
            (order, its, false)
        })
        .collect::<Vec<(BikesOrdered, Vec<Vec<u64>>, bool)>>()
        .into_iter()
        .peekable();

    let mut happens = Vec::new();
    let mut level = AS_IN_THE_FILE; // of demand, after all jumps so far
    let mut bikes_before = 0;
    for week in 0..weeks {
        let monday = week * WORKING_DAYS * crate::factory::MINUTES_PER_DAY;
        let end = monday + WORKING_DAYS * crate::factory::MINUTES_PER_DAY;
        let surprise = |kind, size, said| Surprise {
            week,
            kind: String::from(kind),
            size,
            said,
            materials: Vec::new(),
            large: None,
        };
        if let Some((size, _)) = drawn(&rules.demand_jumps, "demand", &whose, week) {
            level = percent_more(level, size);
            let way = if size < 0 { "falls" } else { "rises" };
            let said = format!("demand {way} {}% for good", size.abs());
            happens.push(surprise("demand", size, said));
        }
        if let Some((size, mut luck)) = drawn(&rules.part_prices, "price", &whose, week)
            && !rules.parts.is_empty()
        {
            let (part, materials) = &rules.parts[luck.below(rules.parts.len() as u64) as usize];
            let way = if size < 0 { "falls" } else { "rises" };
            let said = format!("the price of {part} {way} {}% for good", size.abs());
            happens.push(Surprise {
                materials: materials.clone(),
                ..surprise("price", size, said)
            });
        }
        if let Some((size, _)) = drawn(&rules.wage_rises, "wage", &whose, week) {
            let said = format!("wages rise {size}% for good");
            happens.push(surprise("wages", size, said));
        }

        let mut now = Vec::new();
        while let Some(order) = left.next_if(|(order, ..)| order.each.release < end) {
            now.push(order);
        }
        let base: u64 = now.iter().map(|(order, ..)| order.quantity).sum();
        let wanted = (base * level + AS_IN_THE_FILE / 2) / AS_IN_THE_FILE;
        let mut fewer = Luck::of(&format!("fewer orders of {whose}, week {week}"));
        let mut too_many = base.saturating_sub(wanted);
        while too_many > 0 && !now.is_empty() {
            let place = fewer.below(now.len() as u64) as usize;
            let (order, its, _) = &mut now[place];
            let gone = too_many.min(order.quantity);
            order.quantity -= gone;
            its.truncate(order.quantity as usize);
            too_many -= gone;
            if order.quantity == 0 {
                now.remove(place);
            }
        }
        if wanted > base {
            let name = format!("more orders of {whose}, week {week}");
            let mut more = demand(week); // the same wishes, for more bikes
            more.bikes = wanted - base;
            let needs = Luck::of(&format!("reputation for the {name}"));
            let orders = week_of_orders(numbers, kind, week, more, Luck::of(&name), needs);
            let bikes = (wanted - base) as usize;
            let mut percents = step_times(bikes, numbers.steps, varies, &name).into_iter();
            now.extend(orders.into_iter().map(|order| {
                let its = percents.by_ref().take(order.quantity as usize).collect();
                (order, its, false)
            }));
        }

        if let Some((days, mut luck)) = drawn(&rules.large_orders, "large order", &whose, week) {
            let quantity = (days as u64 * usual_day(week) * level / AS_IN_THE_FILE).max(1);
            let day = luck.below(WORKING_DAYS);
            let release = monday
                + day * crate::factory::MINUTES_PER_DAY
                + luck.between(1, numbers.last_arrival);
            // As long as a normal order waits, and a working day more for each day of orders in it.
            let (shortest, longest) = match kind {
                Kind::Calm => numbers.due_after_working_days.calm,
                Kind::Normal => numbers.due_after_working_days.normal,
                Kind::Hard => numbers.due_after_working_days.hard,
            };
            let wait = (shortest + days as f64, longest + days as f64);
            let each = one_bike(numbers, release, false, wait, &demand(week), &mut luck);
            let needs_reputation = luck.between(1, 10_000) as f64 / 100.0;
            let name = format!("large order of {whose}, week {week}");
            let its = step_times(quantity as usize, numbers.steps, varies, &name);
            let open = numbers.open_minutes;
            let waits = open_minutes_between(release, each.deadline, open) as f64 / open as f64;
            let colour = each.colour.and_then(|colour| rules.colours.get(colour));
            let said = format!(
                "a customer orders {quantity} {} bikes{} at once ({days} days of orders), due \
                 {:.0} working days later",
                rules.models[each.model],
                colour.map_or(String::new(), |colour| format!(" in {colour}")),
                waits
            );
            happens.push(surprise("large order", days, said));
            // An order has at most so many bikes, so a large one is written down as several that are
            // alike: same minute, same luck with the reputation.
            let mut its = its.into_iter();
            for first in (0..quantity).step_by(MOST_BIKES_IN_AN_ORDER as usize) {
                let order = BikesOrdered {
                    quantity: (quantity - first).min(MOST_BIKES_IN_AN_ORDER),
                    each: each.clone(),
                    needs_reputation,
                };
                let its = its.by_ref().take(order.quantity as usize).collect();
                now.push((order, its, true));
            }
        }

        now.sort_by_key(|(order, ..)| order.each.release); // those of one minute stay as they were
        for (order, its, is_large) in now {
            if is_large && let Some(last) = happens.last_mut() {
                let (_, how_many) = last.large.get_or_insert((bikes_before, 0));
                *how_many += order.quantity as usize;
            }
            bikes_before += order.quantity as usize;
            run.orders.push(order);
            run.percents.extend(its);
        }
    }
    run.world = World {
        happens,
        watched_weeks: rules.orders_watched_weeks,
        chance_percent: rules.taken_for_chance_percent,
        bikes_per_day: numbers.bikes_per_day,
    };
}
