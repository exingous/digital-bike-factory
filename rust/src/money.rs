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
#[derive(Clone, Copy)]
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
    /// Every amount of a run that is over. `bikes` are all those of the run, in order of arrival.
    /// `finished` and `minutes_late` are in the order of the day file.
    pub fn entries(
        &self,
        factory: &FactoryNumbers,
        bikes: &[Bike],
        log: &[Event],
        finished: &[Option<u64>],
        minutes_late: &[u64],
        closes: u64,
    ) -> Vec<Entry> {
        let mut entries = self.of_the_work(factory, bikes, log);
        for bike in bikes {
            let end = finished[bike.number];
            entries.extend(self.of_the_customer(bike, end, minutes_late[bike.number], closes));
        }
        entries.extend(self.of_each_day(bikes, closes));
        entries
    }

    /// What the jobs and the breakdowns of the log cost. A job counts when it ends or stops. After a
    /// breakdown the rest is another job, with its own start and end, so no minute counts twice.
    fn of_the_work(&self, factory: &FactoryNumbers, bikes: &[Bike], log: &[Event]) -> Vec<Entry> {
        let mut entries = Vec::new();
        let mut last_start = vec![0; factory.machine_steps.len()]; // on each machine
        let mut is_begun = vec![false; bikes.len()];
        for event in log {
            let trio = match event.what {
                What::Start(trio) => {
                    last_start[trio.machine] = event.minute;
                    continue;
                }
                What::Breakdown(broken) => {
                    let parts = self.repair_parts[broken.size];
                    let entry = goes_out(event.minute, Reason::RepairParts, parts);
                    entries.push(entry.at(broken.machine));
                    continue;
                }
                What::End(trio) | What::Pause(trio) => trio,
                _ => continue,
            };
            let (start, end) = (last_start[trio.machine], event.minute);
            let Bike { number, order, .. } = &bikes[trio.bike];
            let mut book = |minute, reason, cents| {
                let entry = goes_out(minute, reason, cents);
                entries.push(entry.of(*number).at(trio.machine));
            };
            // If the machine broke before the work began, during the change of colour, then it still has
            // the old colour and the bike is as before (D-026). So nothing was used or thrown away
            // yet: that counts when the job is started again.
            if end > start + trio.paint_change_minutes {
                if trio.paint_change_minutes > 0 {
                    book(start, Reason::Paint, self.paint_for_a_colour_change);
                }
                if !is_begun[trio.bike] {
                    is_begun[trio.bike] = true;
                    let materials = order.quantity * self.materials[order.model];
                    book(start, Reason::Materials, materials);
                }
            }
            let minutes = end - start;
            let energy = minutes_at(minutes, self.energy_for_a_machine_hour);
            book(end, Reason::Energy, energy);
            // Nobody starts a job outside their shift, but a started one is finished (D-022).
            let after = minutes
                - factory.workers[trio.worker]
                    .shift
                    .minutes_within(start, end);
            if after > 0 {
                let wage = minutes_at(after, self.hour_of_work_after_the_shift);
                book(end, Reason::WorkAfterTheShift, wage);
            }
        }
        entries
    }

    /// What the customer pays, less the penalty. An order that is not finished brings nothing and costs
    /// the highest penalty, also if it is not due yet.
    fn of_the_customer(
        &self,
        bike: &Bike,
        finished: Option<u64>,
        minutes_late: u64,
        closes: u64,
    ) -> Vec<Entry> {
        let Order {
            model,
            quantity,
            rush,
            ..
        } = bike.order;
        let more = if rush {
            self.rush_order_pays_percent_more
        } else {
            0
        };
        let price = divided(quantity * self.prices[model] * (100 + more), 100);
        let LatePenalty { each_hour, at_most } = self.late_order_costs_percent;
        let highest = divided(price * at_most, 100);
        let Some(minute) = finished else {
            return vec![goes_out(closes, Reason::Late, highest).of(bike.number)];
        };
        let sale = Entry {
            cents: price as i64,
            ..goes_out(minute, Reason::Sale, 0)
        };
        let mut entries = vec![sale.of(bike.number)];
        if minutes_late > 0 {
            let penalty = divided(price * each_hour * minutes_late, 100 * 60).min(highest);
            entries.push(goes_out(minute, Reason::Late, penalty).of(bike.number));
        }
        entries
    }

    /// What is paid whatever happens, for each day until the last one that brought a new order. The
    /// days after it only finish what is left, so that a run can be judged. In a real factory new
    /// orders would come then, and pay for them.
    fn of_each_day(&self, bikes: &[Bike], closes: u64) -> Vec<Entry> {
        // `bikes` are in order of arrival. A run without any order pays for all its days.
        let last_order = bikes.last().map_or(closes, |bike| bike.order.release);
        let days = last_order.min(closes - 1) / MINUTES_PER_DAY + 1;
        let each_day = &self.each_day;
        let in_a_day = [
            (Reason::Wages, each_day.wages),
            (Reason::Rent, each_day.rent),
            (Reason::WearOfTheMachines, each_day.wear_of_the_machines),
            (Reason::InsuranceAndOffice, each_day.insurance_and_office),
        ];
        let on = |day| in_a_day.map(|(why, cents)| goes_out(day * MINUTES_PER_DAY, why, cents));
        (0..days).flat_map(on).collect()
    }
}

fn goes_out(minute: u64, reason: Reason, cents: u64) -> Entry {
    Entry {
        minute,
        reason,
        cents: -(cents as i64),
        order: None,
        machine: None,
    }
}

impl Entry {
    fn of(self, order: usize) -> Entry {
        Entry {
            order: Some(order),
            ..self
        }
    }

    fn at(self, machine: usize) -> Entry {
        Entry {
            machine: Some(machine),
            ..self
        }
    }
}

/// What some minutes cost, at this price for an hour.
fn minutes_at(minutes: u64, an_hour: u64) -> u64 {
    divided(minutes * an_hour, 60)
}

/// To the nearest whole cent; a half goes up.
fn divided(cents: u64, by: u64) -> u64 {
    (cents + by / 2) / by
}
