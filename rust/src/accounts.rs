//! All that a run earned and spent, added up (D-045). `money.rs` works out every amount; here they are
//! only sorted: by what they are for, by day and by model. The terminal asks once for all of it.

use crate::factory::{FactoryNumbers, MINUTES_PER_DAY};
use crate::floor::Bike;
use crate::money::{Entry, Reason};
use std::collections::{HashMap, HashSet};

/// Paid for each day, whatever is chosen.
const EVERY_DAY: [Reason; 4] = [
    Reason::Wages,
    Reason::Rent,
    Reason::WearOfTheMachines,
    Reason::InsuranceAndOffice,
];

/// A run in cents. What goes out is below 0.
#[cfg_attr(feature = "python", pyo3::pyclass(get_all))]
#[derive(Clone)]
pub struct Accounts {
    /// By the name of the reason. Each reason is in it, also with 0.
    pub totals: HashMap<&'static str, i64>,
    /// How often. Several bikes on one machine pay their paint, energy and work after the shift together:
    /// that is one time.
    pub times: HashMap<&'static str, u64>,
    pub days: Vec<DayAccounts>,
    /// Each model that somebody ordered, by its place in the factory file.
    pub models: Vec<(usize, ModelAccounts)>,
    /// The days with wages and rent, until the last bike is finished (D-067), as a fraction: the last one
    /// is only a part.
    pub paid_days: (u64, u64),
    /// Bikes finished.
    pub bikes: u64,
    pub profit: i64,
    /// What goes out whatever is chosen, and what there was to pay for it.
    pub every_day: i64,
    pub left: i64,
    /// The penalties, what went into orders that were never finished, and the customers who stay away
    /// afterwards. And what would be left without all that.
    pub lateness_cost: i64,
    pub left_if_on_time: i64,
    /// A day, to stop losing money, if all are on time. `None`: they leave nothing even then. Not what a
    /// bike left on average: more bikes than the factory can do are only later, so that number runs away.
    pub bikes_needed: Option<u64>,
}

#[cfg_attr(feature = "python", pyo3::pyclass(get_all))]
#[derive(Clone, Default)]
pub struct DayAccounts {
    /// Finished.
    pub bikes: u64,
    pub comes_in: i64,
    pub goes_out: i64,
}

#[cfg_attr(feature = "python", pyo3::pyclass(get_all))]
#[derive(Clone, Default)]
pub struct ModelAccounts {
    /// Finished.
    pub bikes: u64,
    pub sales: i64,
    /// Of its orders.
    pub own_costs: i64,
    /// Of what belongs to no order: repair parts, wages, rent and so on. Shared out by the base minutes of
    /// the orders, so the profits of all models add up to that of the run.
    pub share: i64,
    pub profit: i64,
}

/// `entries` are those of a run that is over. `bikes` are all its bikes; `came` and `finished` are in the
/// order of the day file. `used`: in a factory with stock, what each job took out of the warehouse: the
/// place of the order in the day file, and the normal price. No entry says that, because it was paid when
/// it was bought. `wages_change`: somebody was hired, or wages rose, so those of a day are not always those of
/// the file.
// Clippy asks for 7 arguments at most. A struct only for this call would be longer.
#[allow(clippy::too_many_arguments)]
pub fn add_up(
    factory: &FactoryNumbers,
    entries: &[Entry],
    bikes: &[Bike],
    came: &[bool],
    finished: &[Option<u64>],
    used: impl Iterator<Item = (usize, i64)>,
    closes: u64,
    wages_change: bool,
) -> Accounts {
    let mut adding = Adding::new(factory, bikes, closes);
    adding.add(entries, used);
    adding.done(factory, bikes, came, finished, wages_change)
}

/// The accounts of a run while its entries come in: all at once (`add_up`), or a part at a time, where a
/// long run forgets what is added up (`years.rs`).
pub struct Adding {
    by_day: Vec<DayAccounts>,
    models: Vec<ModelAccounts>,
    model_of: Vec<usize>, // of each order, by its place in the day file
    totals: [i64; Reason::ALL.len()],
    times: [u64; Reason::ALL.len()],
    /// What went into each order, without its penalty. Which are never finished, the end shows.
    of_order: Vec<i64>,
}

impl Adding {
    /// `bikes`: all of the run.
    pub fn new(factory: &FactoryNumbers, bikes: &[Bike], closes: u64) -> Adding {
        let days = (closes / MINUTES_PER_DAY + 1) as usize;
        let mut model_of = vec![0; bikes.len()];
        for bike in bikes {
            model_of[bike.number] = bike.order.model;
        }
        Adding {
            by_day: vec![DayAccounts::default(); days],
            models: vec![ModelAccounts::default(); factory.base_minutes.len()],
            model_of,
            totals: [0; Reason::ALL.len()],
            times: [0; Reason::ALL.len()],
            of_order: vec![0; bikes.len()],
        }
    }

    /// The entries of one job must come in one call: they count as one time.
    pub fn add(&mut self, entries: &[Entry], used: impl Iterator<Item = (usize, i64)>) {
        // The last job can end after the last closing, even the next morning. It still belongs to the
        // last day.
        let last_day = self.by_day.len() - 1;
        let mut shared = HashSet::new(); // the jobs that have been counted
        for entry in entries {
            let reason = entry.reason;
            self.totals[reason as usize] += entry.cents;
            let of_a_job = matches!(
                reason,
                Reason::Paint | Reason::Energy | Reason::WorkAfterTheShift
            );
            let is_new = !of_a_job || shared.insert((entry.minute, reason as usize, entry.machine));
            self.times[reason as usize] += u64::from(is_new);
            let day = ((entry.minute / MINUTES_PER_DAY) as usize).min(last_day);
            let day = &mut self.by_day[day];
            if entry.cents > 0 {
                day.comes_in += entry.cents;
            } else {
                day.goes_out += entry.cents;
            }
            let Some(order) = entry.order else {
                continue;
            };
            let model = &mut self.models[self.model_of[order]];
            if entry.cents > 0 && reason != Reason::UnfinishedBikes {
                model.sales += entry.cents;
            } else {
                model.own_costs += entry.cents;
            }
            if reason != Reason::Late {
                self.of_order[order] += entry.cents;
            }
        }
        for (order, price) in used {
            self.models[self.model_of[order]].own_costs -= price;
            self.of_order[order] -= price;
        }
    }

    pub fn done(
        self,
        factory: &FactoryNumbers,
        bikes: &[Bike],
        came: &[bool],
        finished: &[Option<u64>],
        wages_change: bool,
    ) -> Accounts {
        let Adding {
            mut by_day,
            mut models,
            totals,
            times,
            of_order,
            ..
        } = self;
        let last_day = by_day.len() - 1;
        let day_of = |minute: u64| ((minute / MINUTES_PER_DAY) as usize).min(last_day);
        let mut minutes = vec![0.0; models.len()]; // of the work that was ordered, of each model
        for bike in bikes.iter().filter(|bike| came[bike.number]) {
            let model = bike.order.model;
            minutes[model] += factory.base_minutes[model].iter().flatten().sum::<f64>();
            if let Some(end) = finished[bike.number] {
                models[model].bikes += 1;
                by_day[day_of(end)].bikes += 1;
            }
        }
        // What went into orders that were never finished, without their penalty.
        let never = of_order
            .iter()
            .zip(finished)
            .filter(|(_, end)| end.is_none());
        let lost: i64 = never.map(|(cents, _)| cents).sum();

        let total = |reason: Reason| totals[reason as usize];
        let profit: i64 = totals.iter().sum();
        let every_day: i64 = EVERY_DAY.into_iter().map(total).sum();
        let of_an_order: i64 = models.iter().map(|it| it.sales + it.own_costs).sum();
        let of_no_order = profit - of_an_order;
        let all_minutes: f64 = minutes.iter().sum();
        let (mut so_far, mut given) = (0.0, 0);
        for (model, &own) in models.iter_mut().zip(&minutes) {
            so_far += own;
            // Rounded so that the shares add up to exactly the whole.
            if own > 0.0 {
                let until_here =
                    (of_no_order as f64 * so_far / all_minutes).round_ties_even() as i64;
                model.share = until_here - given;
                given = until_here;
            }
            model.profit = model.sales + model.own_costs + model.share;
        }

        let each_day = factory.money.as_ref().map(|money| &money.each_day);
        let paid_each_day = each_day.map_or(0, |it| {
            it.wages + it.rent + it.wear_of_the_machines + it.insurance_and_office
        });
        let mut paid_days = (every_day.unsigned_abs(), paid_each_day.max(1));
        // Then the days are counted by what stays the same: rent, wear and office.
        if let Some(each_day) = each_day.filter(|_| wages_change) {
            let same = paid_each_day - each_day.wages;
            if same > 0 {
                let paid = every_day - total(Reason::Wages);
                paid_days = (paid.unsigned_abs(), same);
            }
        }
        if paid_days.0 == 0 {
            paid_days = (times[Reason::Wages as usize], 1); // nothing to pay: those that began
        }
        let bikes_finished = by_day.iter().map(|day| day.bikes).sum();
        let left = profit - every_day;
        let lateness_cost = total(Reason::Late) + lost + total(Reason::LostCustomers);
        let left_if_on_time = left - lateness_cost;
        // What goes out a day, divided by what a bike on time leaves, rounded up. In whole numbers, so that
        // nothing is rounded before.
        let bikes_needed = (left_if_on_time > 0).then(|| {
            let goes_out = u128::from(every_day.unsigned_abs())
                * u128::from(paid_days.1)
                * u128::from(bikes_finished);
            let comes_in = u128::from(paid_days.0) * left_if_on_time as u128;
            goes_out.div_ceil(comes_in) as u64
        });
        let by_name = Reason::ALL.iter().map(|&(_, name)| name);
        let ordered = models.into_iter().zip(&minutes).enumerate();
        Accounts {
            totals: by_name.clone().zip(totals).collect(),
            times: by_name.zip(times).collect(),
            days: by_day,
            models: ordered
                .filter(|(_, (_, own))| **own > 0.0)
                .map(|(place, (model, _))| (place, model))
                .collect(),
            paid_days,
            bikes: bikes_finished,
            profit,
            every_day,
            left,
            lateness_cost,
            left_if_on_time,
            bikes_needed,
        }
    }
}
