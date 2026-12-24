//! What a run earns and spends (D-045), entry by entry. Every number comes from the factory file.
//! All amounts are whole numbers of cents, so they add up to the same everywhere.

use crate::factory::{FactoryNumbers, MINUTES_PER_DAY, Order};
use crate::floor::Bike;
use crate::simulator::{Event, What};

/// The money of the factory file, in cents.
#[cfg_attr(feature = "python", derive(pyo3::FromPyObject), pyo3(from_item_all))]
pub struct MoneyNumbers {
    /// For one bike of each model.
    pub prices: Vec<u64>,
    pub materials: Vec<u64>,
    pub rush_order_pays_percent_more: u64,
    pub late_order_costs_percent: LatePenalty,
    pub paint_for_a_colour_change: u64,
    pub energy_for_a_machine_hour: u64,
    /// For each size of breakdown.
    pub repair_parts: Vec<u64>,
    pub hour_of_work_after_the_shift: u64,
    pub each_day: EachDay,
}

/// In percent of what the customer pays.
#[cfg_attr(feature = "python", derive(pyo3::FromPyObject), pyo3(from_item_all))]
pub struct LatePenalty {
    /// An hour that the factory is open.
    pub each_hour: u64,
    pub at_most: u64,
}

/// What a day costs, whatever happens.
#[cfg_attr(feature = "python", derive(pyo3::FromPyObject), pyo3(from_item_all))]
pub struct EachDay {
    pub wages: u64,
    pub rent: u64,
    pub wear_of_the_machines: u64,
    pub insurance_and_office: u64,
}

#[derive(Clone, Copy, Debug, PartialEq)]
pub enum Reason {
    /// The only one that brings money.
    Sale,
    Materials,
    Late,
    Paint,
    Energy,
    RepairParts,
    WorkAfterTheShift,
    Wages,
    Rent,
    WearOfTheMachines,
    InsuranceAndOffice,
}

/// One amount, and what it is for.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Entry {
    pub minute: u64,
    pub reason: Reason,
    /// Above 0 it comes in, below 0 it goes out.
    pub cents: i64,
    /// The place of the order in the day file. `None`: it belongs to no order.
    pub order: Option<usize>,
    pub machine: Option<usize>,
}

impl MoneyNumbers {
    /// Every amount of a run that is over, not in order of time. `bikes` are all those of the run, in
    /// order of arrival. `finished` and `minutes_late` are in the order of the day file.
    pub fn entries(
        &self,
        factory: &FactoryNumbers,
        bikes: &[Bike],
        log: &[Event],
        finished: &[Option<u64>],
        minutes_late: &[u64],
        closes: u64,
    ) -> Vec<Entry> {
        let mut entries = Vec::new();
        for bike in bikes {
            let price = self.price(&bike.order);
            let done = finished[bike.number];
            let late = match done {
                Some(_) => self.late(price, minutes_late[bike.number]),
                None => self.late_at_most(price), // also if it is not due yet
            };
            let mut book = |reason, cents| {
                entries.push(Entry {
                    minute: done.unwrap_or(closes),
                    reason,
                    cents,
                    order: Some(bike.number),
                    machine: None,
                });
            };
            if done.is_some() {
                book(Reason::Sale, price as i64);
            }
            if late > 0 {
                book(Reason::Late, -(late as i64));
            }
        }
        self.book_work(&mut entries, factory, bikes, log);
        self.book_days(&mut entries, bikes, closes);
        entries
    }

    /// What the jobs and the breakdowns of the log cost.
    fn book_work(
        &self,
        entries: &mut Vec<Entry>,
        factory: &FactoryNumbers,
        bikes: &[Bike],
        log: &[Event],
    ) {
        let mut started = vec![0; factory.machine_steps.len()]; // the last start on each machine
        let mut is_begun = vec![false; bikes.len()];
        for event in log {
            let trio = match event.what {
                What::Start(trio) => {
                    started[trio.machine] = event.minute;
                    continue;
                }
                What::Breakdown(breakdown) => {
                    entries.push(Entry {
                        minute: event.minute,
                        reason: Reason::RepairParts,
                        cents: -(self.repair_parts[breakdown.size] as i64),
                        order: None,
                        machine: Some(breakdown.machine),
                    });
                    continue;
                }
                // A job is booked when it ends or stops. After a breakdown the rest is another job, with
                // its own start and end, so no minute counts twice.
                What::End(trio) | What::Pause(trio) => trio,
                _ => continue,
            };
            let (start, end) = (started[trio.machine], event.minute);
            let mut book = |minute, reason, cents: u64| {
                if cents > 0 {
                    entries.push(Entry {
                        minute,
                        reason,
                        cents: -(cents as i64),
                        order: Some(bikes[trio.bike].number),
                        machine: Some(trio.machine),
                    });
                }
            };
            // If the machine broke during the change of colour, it still has the old one, and the bike
            // is as before (D-026). So nothing was thrown away or used, and the next start counts.
            if end > start + trio.paint_change_minutes {
                if trio.paint_change_minutes > 0 {
                    book(start, Reason::Paint, self.paint_for_a_colour_change);
                }
                if !is_begun[trio.bike] {
                    is_begun[trio.bike] = true;
                    let Order {
                        model, quantity, ..
                    } = bikes[trio.bike].order;
                    book(start, Reason::Materials, quantity * self.materials[model]);
                }
            }
            let energy = for_minutes(end - start, self.energy_for_a_machine_hour);
            book(end, Reason::Energy, energy);
            // Nobody starts outside their shift, but a started job is finished (D-022).
            let goes_home = factory.workers[trio.worker].shift.end_after(start);
            let after = end.saturating_sub(goes_home);
            let after = for_minutes(after, self.hour_of_work_after_the_shift);
            book(end, Reason::WorkAfterTheShift, after);
        }
    }

    /// What is paid whatever happens, for each day until the last one that brought a new order. The
    /// days after it only finish what is left, so that a run can be judged. In a real factory they
    /// would bring new orders, and pay for themselves.
    fn book_days(&self, entries: &mut Vec<Entry>, bikes: &[Bike], closes: u64) {
        let last_minute = closes - 1;
        // `bikes` is in order of arrival. Without any order, all the days are paid.
        let last_order = bikes.last().map_or(last_minute, |bike| bike.order.release);
        let days = last_order.min(last_minute) / MINUTES_PER_DAY + 1;
        for day in 0..days {
            for (reason, cents) in [
                (Reason::Wages, self.each_day.wages),
                (Reason::Rent, self.each_day.rent),
                (
                    Reason::WearOfTheMachines,
                    self.each_day.wear_of_the_machines,
                ),
                (
                    Reason::InsuranceAndOffice,
                    self.each_day.insurance_and_office,
                ),
            ] {
                entries.push(Entry {
                    minute: day * MINUTES_PER_DAY,
                    reason,
                    cents: -(cents as i64),
                    order: None,
                    machine: None,
                });
            }
        }
    }

    /// What the customer pays for the whole order.
    fn price(&self, order: &Order) -> u64 {
        let more = if order.rush {
            self.rush_order_pays_percent_more
        } else {
            0
        };
        divided(
            order.quantity * self.prices[order.model] * (100 + more),
            100,
        )
    }

    fn late(&self, price: u64, minutes: u64) -> u64 {
        let percent_times_minutes = self.late_order_costs_percent.each_hour * minutes;
        divided(price * percent_times_minutes, 100 * 60).min(self.late_at_most(price))
    }

    fn late_at_most(&self, price: u64) -> u64 {
        divided(price * self.late_order_costs_percent.at_most, 100)
    }
}

/// What some minutes cost, at this price for an hour.
fn for_minutes(minutes: u64, an_hour: u64) -> u64 {
    divided(minutes * an_hour, 60)
}

/// To the nearest whole cent; a half goes up.
fn divided(cents: u64, by: u64) -> u64 {
    (cents + by / 2) / by
}
