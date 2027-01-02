//! What a run earns and spends (D-045), entry by entry. Every number comes from the factory file.
//! All amounts are whole numbers of cents, so they add up to the same everywhere.

use crate::changes::{self, Change};
use crate::factory::{FactoryNumbers, MINUTES_PER_DAY, Order};
use crate::floor::Bike;
use crate::made_up::WORKING_DAYS;
use crate::reputation::{MINUTES_PER_WEEK, Week};
use crate::score::{open_minutes_between, open_minutes_until};
use crate::simulator::{Event, What};
use crate::value::Value;
use crate::world::{AS_IN_THE_FILE, World};

/// The money of the factory file, in cents.
#[derive(Clone)]
#[cfg_attr(feature = "python", derive(pyo3::FromPyObject), pyo3(from_item_all))]
pub struct MoneyNumbers {
    /// For one bike of each model.
    pub prices: Vec<u64>,
    pub materials: Vec<u64>,
    pub rush_order_pays_percent_more: u64,
    pub late_order_costs_percent: LatePenalty,
    pub paint_for_a_colour_change: u64,
    pub energy_for_a_machine_hour: u64,
    /// For each size of breakdown. An express part costs more on top: see `ExpressRules`.
    pub repair_parts: Vec<u64>,
    pub hour_of_work_after_the_shift: u64,
    /// The parts. The mechanic is paid anyway.
    pub conversion_of_a_machine: u64,
    pub each_day: EachDay,
}

/// In percent of what the customer pays.
#[derive(Clone, Copy)]
#[cfg_attr(feature = "python", derive(pyo3::FromPyObject), pyo3(from_item_all))]
pub struct LatePenalty {
    /// A working day of lateness. One that has begun counts whole (D-071).
    pub each_day: u64,
    pub at_most: u64,
}

/// How a run that is over ended.
#[derive(Clone, Copy)]
pub struct Ends {
    /// The last closing.
    pub closes: u64,
    /// A long run (D-077): it is over then, whatever is left, and that counts for what it is worth.
    pub by_the_clock: bool,
}

/// What one part of the log leaves to the next one. A long run adds up its money week by week
/// (`years.rs`), and forgets the events that are added up.
#[derive(Clone)]
pub struct Carried {
    /// On each machine.
    at_work: Vec<AtWork>,
    is_begun: Vec<bool>,
    /// Of each material, how much is bought and not used (`of_the_stock`).
    material_left: Vec<u64>,
    /// The normal price of the material in the bike of each order, by its place in the day file.
    inside: Vec<u64>,
    /// Who came and who left, see `note_team`.
    team: Vec<(u64, i64)>,
    /// When the run closes.
    closes: u64,
    /// What prices and wages do in this run.
    world: World,
}

impl Carried {
    pub fn new(machines: usize, orders: usize, closes: u64, world: &World) -> Carried {
        Carried {
            at_work: vec![AtWork::default(); machines],
            is_begun: Vec::new(),
            material_left: Vec::new(),
            inside: vec![0; orders],
            team: Vec::new(),
            closes,
            world: world.clone(),
        }
    }

    /// Are the wages of a day not the same all the time: was somebody hired or let go, or did they rise?
    pub fn wages_change(&self) -> bool {
        !self.team.is_empty() || self.world.wages_at(self.closes) != AS_IN_THE_FILE
    }

    /// Wages that have risen (`world.rs`) are paid from that Monday on: all that are of our own people. Who
    /// is called in asks a price of his own.
    fn with_risen_wages(&self, mut entries: Vec<Entry>) -> Vec<Entry> {
        for entry in &mut entries {
            use Reason::*;
            if matches!(
                entry.reason,
                Wages | WorkAfterTheShift | MechanicStays | SeasonalPeople | Leaving
            ) {
                let wages = self.world.wages_at(entry.minute);
                let cents = entry.cents.unsigned_abs();
                entry.cents = -(divided(cents * wages, AS_IN_THE_FILE) as i64);
            }
        }
        entries
    }

    /// How much more a day of wages is now than the file says, in cents.
    pub fn wages_more(&self) -> i64 {
        self.team.iter().map(|&(_, more)| more).sum()
    }
}

/// What is going on at one machine.
#[derive(Clone, Default)]
struct AtWork {
    start: u64,
    paint_change_minutes: u64,
    /// In the order in which they went in. Several only at a large machine.
    bikes: Vec<usize>,
    people: Vec<usize>,
    /// How many of these bikes have paid their share.
    paid: usize,
}

/// What a whole day costs, whatever happens.
#[derive(Clone)]
#[cfg_attr(feature = "python", derive(pyo3::FromPyObject), pyo3(from_item_all))]
pub struct EachDay {
    pub wages: u64,
    pub rent: u64,
    pub wear_of_the_machines: u64,
    pub insurance_and_office: u64,
}

/// The website knows a reason by its place here, so a new one needs its name in `REASONS` of
/// web/src/simulator.ts.
#[derive(Clone, Copy, Debug, PartialEq)]
pub enum Reason {
    /// The only one that brings money, but for `MaterialLeft`.
    Sale,
    /// In a factory with stock: when it is bought, at the normal price. Else when a bike is begun.
    Materials,
    Late,
    Paint,
    Energy,
    RepairParts,
    ExpressPart,
    WorkAfterTheShift,
    MechanicStays,
    MechanicCalledIn,
    Conversion,
    Wages,
    Rent,
    WearOfTheMachines,
    InsuranceAndOffice,
    /// What an express delivery costs on top of the normal price.
    ExpressMaterial,
    /// The normal price of the material that nobody has used, also of that on its way. It is worth
    /// as much, so it comes in. A hurry that nobody needed is lost.
    MaterialLeft,
    /// What the customers would have left who stay away after the last week with orders, because bikes
    /// were late (D-066). At the end of the run.
    LostCustomers,
    /// The wages of those who only come in the weeks when they are asked for (D-073). The other wages are
    /// without them.
    SeasonalPeople,
    /// The price, when it is ordered (D-058).
    MachineBought,
    MachineSold,
    /// What a bought machine is still worth at the end: `changes.rs`.
    WorthOfBought,
    /// What a sold one would still be worth. It goes out: the factory doesn't have it any more.
    WorthOfSold,
    /// In a long run (D-077): the normal price of the material in the bikes that are begun and not
    /// finished at its end. It is worth as much there as in the warehouse, so it comes in.
    UnfinishedBikes,
    /// What it costs to find new people (D-078), when they are asked for.
    Hiring,
    /// What those are paid who are let go (D-078), when they leave.
    Leaving,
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
    /// The material of a bike that is not sold yet, and may still be: it is not lost, it stands in the
    /// factory. Never in a run that is over.
    pub in_work: bool,
}

impl Reason {
    /// Each reason with its name, in the order of the enum.
    pub const ALL: [(Reason, &str); 26] = [
        (Reason::Sale, "sale"),
        (Reason::Materials, "materials"),
        (Reason::Late, "late"),
        (Reason::Paint, "paint"),
        (Reason::Energy, "energy"),
        (Reason::RepairParts, "repair parts"),
        (Reason::ExpressPart, "express part"),
        (Reason::WorkAfterTheShift, "work after the shift"),
        (Reason::MechanicStays, "mechanic who stays"),
        (Reason::MechanicCalledIn, "mechanic called in"),
        (Reason::Conversion, "conversion"),
        (Reason::Wages, "wages"),
        (Reason::Rent, "rent"),
        (Reason::WearOfTheMachines, "wear of the machines"),
        (Reason::InsuranceAndOffice, "insurance and office"),
        (Reason::ExpressMaterial, "express material"),
        (Reason::MaterialLeft, "material left"),
        (Reason::LostCustomers, "lost customers"),
        (Reason::SeasonalPeople, "seasonal people"),
        (Reason::MachineBought, "machine bought"),
        (Reason::MachineSold, "machine sold"),
        (Reason::WorthOfBought, "worth of a bought machine"),
        (Reason::WorthOfSold, "worth of a sold machine"),
        (Reason::UnfinishedBikes, "unfinished bikes"),
        (Reason::Hiring, "hiring"),
        (Reason::Leaving, "leaving"),
    ];

    pub fn name(self) -> &'static str {
        Reason::ALL[self as usize].1
    }
}

impl MoneyNumbers {
    /// From what `numbers.rs` makes of a factory file, for whoever reads the file in Rust (`weeks.rs`).
    pub fn of(money: &Value) -> MoneyNumbers {
        let each = |name| money.at(name).list().iter().map(Value::whole).collect();
        let late = money.at("late_order_costs_percent");
        let day = money.at("each_day");
        MoneyNumbers {
            prices: each("prices"),
            materials: each("materials"),
            rush_order_pays_percent_more: money.at("rush_order_pays_percent_more").whole(),
            late_order_costs_percent: LatePenalty {
                each_day: late.at("each_day").whole(),
                at_most: late.at("at_most").whole(),
            },
            paint_for_a_colour_change: money.at("paint_for_a_colour_change").whole(),
            energy_for_a_machine_hour: money.at("energy_for_a_machine_hour").whole(),
            repair_parts: each("repair_parts"),
            hour_of_work_after_the_shift: money.at("hour_of_work_after_the_shift").whole(),
            conversion_of_a_machine: money.at("conversion_of_a_machine").whole(),
            each_day: EachDay {
                wages: day.at("wages").whole(),
                rent: day.at("rent").whole(),
                wear_of_the_machines: day.at("wear_of_the_machines").whole(),
                insurance_and_office: day.at("insurance_and_office").whole(),
            },
        }
    }

    /// Every amount of a run that is over, or what is true at the minute `now` of it: then nothing that
    /// happens later is looked at. Most amounts count at the moment when it happens. Only wages, rent
    /// and the other costs of each day grow minute by minute, and the penalty of a late order by the
    /// working day.
    ///
    /// The days that bring new orders are paid whole. After the last of them, wages and rent go on for
    /// each minute that the factory is open, until the last bike is finished: so a factory that is done
    /// earlier always saves a bit (D-067). A bike that never is means until the end of the run.
    ///
    /// A long run brings orders until its end, so all of it is paid. An order that is not finished
    /// then costs what its delay costs until then, and the material in the bike is still there.
    ///
    /// `bikes` are all those of the run, in order of arrival. `came`, `finished` and `minutes_late` are
    /// in the order of the day file, and as they are `now`. An order that never came costs nothing.
    // Clippy asks for 7 arguments at most. A struct only for this call would be longer.
    #[allow(clippy::too_many_arguments)]
    pub fn entries(
        &self,
        factory: &FactoryNumbers,
        changes: &[Change],
        bikes: &[Bike],
        log: &[Event],
        came: &[bool],
        finished: &[Option<u64>],
        minutes_late: &[u64],
        ends: Ends,
        now: Option<u64>,
        world: &World,
    ) -> Vec<Entry> {
        let happened = log.partition_point(|event| now.is_none_or(|now| event.minute <= now));
        let log = &log[..happened];
        let closes = ends.closes;
        let (paid_until, _) = paid_until(bikes, came, finished, closes, ends.by_the_clock);
        let paid_until = paid_until.min(now.unwrap_or(closes));
        let mut carried = Carried::new(factory.machine_steps.len(), finished.len(), closes, world);
        // All at once, as a long run does it a part at a time.
        let mut entries =
            self.of_a_part(factory, changes, bikes, log, now, paid_until, &mut carried);
        entries.extend(self.of_the_end(
            factory,
            bikes,
            came,
            finished,
            minutes_late,
            ends,
            now,
            paid_until,
            &carried,
        ));
        if now.is_some() {
            for entry in &mut entries {
                let is_unsold = entry.order.is_some_and(|order| finished[order].is_none());
                entry.in_work = entry.reason == Reason::Materials && is_unsold;
            }
        }
        entries
    }

    /// The entries that a part of the log makes: all that does not wait for the end. A long run gives its
    /// log a part at a time, in order; `entries` gives it all at once. `now`: as in `entries`. `until`: the
    /// minute until which the run pays, which a long run does to its end.
    // Clippy asks for 7 arguments at most. A struct only for this call would be longer.
    #[allow(clippy::too_many_arguments)]
    pub fn of_a_part(
        &self,
        factory: &FactoryNumbers,
        changes: &[Change],
        bikes: &[Bike],
        part: &[Event],
        now: Option<u64>,
        until: u64,
        carried: &mut Carried,
    ) -> Vec<Entry> {
        let mut entries = self.of_the_work(factory, bikes, part, now, carried);
        if factory.stock.is_some() {
            entries.extend(of_the_stock(part, &mut carried.material_left));
        }
        note_inside(carried, factory, bikes, part, &entries);
        let open_minutes = factory.open_minutes;
        entries.extend(changes::entries(changes, part, until, open_minutes));
        entries.extend(of_hiring(part));
        entries.extend(of_the_seasonal_people(factory, part, carried.closes));
        note_team(&mut carried.team, part);
        carried.with_risen_wages(entries)
    }

    /// The other entries, after the last part. `finished` and `minutes_late` as in `entries`, `until` as
    /// in `of_a_part`.
    // Clippy asks for 7 arguments at most. A struct only for this call would be longer.
    #[allow(clippy::too_many_arguments)]
    pub fn of_the_end(
        &self,
        factory: &FactoryNumbers,
        bikes: &[Bike],
        came: &[bool],
        finished: &[Option<u64>],
        minutes_late: &[u64],
        ends: Ends,
        now: Option<u64>,
        until: u64,
        carried: &Carried,
    ) -> Vec<Entry> {
        let mut entries = Vec::new();
        if factory.stock.is_some() {
            entries.push(material_left(
                &carried.material_left,
                now.unwrap_or(ends.closes),
                &carried.world,
            ));
        }
        for bike in bikes.iter().filter(|bike| came[bike.number]) {
            let (end, late) = (finished[bike.number], minutes_late[bike.number]);
            let days_late = late.div_ceil(factory.open_minutes);
            entries.extend(self.of_the_customer(bike, end, days_late, ends, now));
        }
        if ends.by_the_clock && now.is_none() {
            entries.extend(of_the_unfinished(&carried.inside, finished, ends.closes));
        }
        entries.extend(self.of_each_day(&carried.team, until, factory.open_minutes));
        carried.with_risen_wages(entries)
    }

    /// What the jobs and the breakdowns of the log cost. After a breakdown the rest of a job is
    /// another job, with its own start and end, so no minute counts twice.
    ///
    /// Several bikes on one machine share what their job costs, to the cent. An hour of a large machine
    /// costs as much as one of any other, and so does its change of colour.
    fn of_the_work(
        &self,
        factory: &FactoryNumbers,
        bikes: &[Bike],
        log: &[Event],
        now: Option<u64>,
        carried: &mut Carried,
    ) -> Vec<Entry> {
        let mut entries = Vec::new();
        let Carried {
            at_work, is_begun, ..
        } = carried;
        is_begun.resize(bikes.len(), false);
        // A director buys machines while the run goes on.
        at_work.resize_with(
            at_work.len().max(factory.machine_steps.len()),
            AtWork::default,
        );
        // `place` is that of the bike among those on the machine.
        let mut begin = |entries: &mut Vec<Entry>, machine: usize, job: &AtWork, place: usize| {
            let bike = job.bikes[place];
            let Bike { number, order, .. } = &bikes[bike];
            let mut book = |reason, cents| {
                let minute = job.start + job.paint_change_minutes;
                entries.push(goes_out(minute, reason, cents).of(*number).at(machine));
            };
            if job.paint_change_minutes > 0 {
                let paint = self.paint_for_a_colour_change;
                book(Reason::Paint, share(paint, place, job.bikes.len()));
            }
            if !is_begun[bike] && factory.stock.is_none() {
                is_begun[bike] = true;
                book(Reason::Materials, self.materials(order));
            }
        };
        for event in log {
            let trio = match event.what {
                What::Helps { trio, .. } => {
                    at_work[trio.machine].people.push(trio.worker); // before the start of the job
                    continue;
                }
                What::Lesson { trio, learner, .. } => {
                    at_work[trio.machine].people.push(learner);
                    continue;
                }
                What::Start(trio) => {
                    let job = &mut at_work[trio.machine];
                    if job.bikes.is_empty() {
                        job.start = event.minute;
                        job.paint_change_minutes = trio.paint_change_minutes;
                        job.people.push(trio.worker);
                    }
                    job.bikes.push(trio.bike);
                    continue;
                }
                What::Breakdown(broken) => {
                    let parts = self.repair_parts[broken.size];
                    let entry = goes_out(event.minute, Reason::RepairParts, parts);
                    entries.push(entry.at(broken.machine));
                    continue;
                }
                What::ExpressPart(part) => {
                    let price = factory
                        .express_parts
                        .as_ref()
                        .map_or(0, |rules| rules.price);
                    let entry = goes_out(event.minute, Reason::ExpressPart, price);
                    entries.push(entry.at(part.machine));
                    continue;
                }
                What::Stays(repair) => {
                    // Everybody sees how much is left, so what it costs is known when he stays.
                    let an_hour = factory
                        .mechanic_stays
                        .as_ref()
                        .map_or(0, |rules| rules.price_of_an_hour);
                    let wage = minutes_at(repair.minutes_left, an_hour);
                    let entry = goes_out(event.minute, Reason::MechanicStays, wage);
                    entries.push(entry.at(repair.machine));
                    continue;
                }
                What::CalledIn(call) => {
                    let rules = factory.mechanic_called_in.as_ref();
                    let price = rules.map_or(0, |rules| rules.price(&call));
                    let entry = goes_out(event.minute, Reason::MechanicCalledIn, price);
                    entries.push(entry.at(call.machine));
                    continue;
                }
                What::Converting { conversion, .. } => {
                    let parts = self.conversion_of_a_machine;
                    let entry = goes_out(event.minute, Reason::Conversion, parts);
                    entries.push(entry.at(conversion.machine));
                    continue;
                }
                What::End(trio) | What::Pause(trio) => trio,
                _ => continue,
            };
            let job = &mut at_work[trio.machine];
            let (start, end) = (job.start, event.minute);
            let (place, all) = (job.paid, job.bikes.len());
            if place == all {
                continue; // can't be: what ends has started
            }
            job.paid += 1;
            // If the machine broke before the work began, during the change of colour, then it still has
            // the old colour and the bike is as before (D-026). So nothing was used or thrown away
            // yet: that counts when the job is started again.
            if end > start + job.paint_change_minutes {
                begin(&mut entries, trio.machine, job, place);
            }
            let mut book = |reason, cents| {
                let number = bikes[trio.bike].number;
                entries.push(goes_out(end, reason, cents).of(number).at(trio.machine));
            };
            let minutes = end - start;
            let energy = minutes_at(minutes, self.energy_for_a_machine_hour);
            book(Reason::Energy, share(energy, place, all));
            // Nobody starts a job outside their shift, but a started one is finished (D-022), by all
            // who are there.
            let after = |&worker: &usize| {
                minutes - factory.workers[worker].shift.minutes_within(start, end)
            };
            let after: u64 = job.people.iter().map(after).sum();
            if after > 0 {
                let wage = minutes_at(after, self.hour_of_work_after_the_shift);
                book(Reason::WorkAfterTheShift, share(wage, place, all));
            }
            if job.paid == all {
                // `clear` keeps the memory for the next job.
                job.bikes.clear();
                job.people.clear();
                job.paid = 0;
            }
        }
        // The jobs that go on now.
        for (machine, job) in at_work.iter().enumerate() {
            if now.is_some_and(|now| now >= job.start + job.paint_change_minutes) {
                for place in 0..job.bikes.len() {
                    begin(&mut entries, machine, job, place);
                }
            }
        }
        entries
    }

    /// What the customer pays, less the penalty. An order that is not finished when the run is over
    /// brings nothing and costs the highest penalty, also if it is not due yet. Before that, it costs
    /// what its delay costs until now, and so it does at the end of a long run.
    fn of_the_customer(
        &self,
        bike: &Bike,
        finished: Option<u64>,
        days_late: u64,
        ends: Ends,
        now: Option<u64>,
    ) -> Vec<Entry> {
        let price = self.price(&bike.order);
        let mut entries = Vec::new();
        if let Some(minute) = finished {
            let sale = Entry {
                cents: price as i64,
                ..goes_out(minute, Reason::Sale, 0)
            };
            entries.push(sale.of(bike.number));
        }
        let penalty = match finished.or(now) {
            None if !ends.by_the_clock => {
                divided(price * self.late_order_costs_percent.at_most, 100)
            }
            _ => self.penalty(price, days_late),
        };
        if penalty > 0 {
            let minute = finished.or(now).unwrap_or(ends.closes);
            entries.push(goes_out(minute, Reason::Late, penalty).of(bike.number));
        }
        entries
    }

    /// What the customer pays for this order, if it is on time.
    pub fn price(&self, order: &Order) -> u64 {
        let more = if order.rush {
            self.rush_order_pays_percent_more
        } else {
            0
        };
        divided(self.prices[order.model] * (100 + more), 100)
    }

    /// What is taken off that price if the bike is so many working days late. A working day of lateness
    /// is as many minutes as the factory is open in a day, counted from the deadline: due at 15:00, the
    /// second one begins after 15:00 on the next working day. One that has begun counts whole (D-071).
    pub fn penalty(&self, price: u64, days_late: u64) -> u64 {
        let LatePenalty { each_day, at_most } = self.late_order_costs_percent;
        divided(price * (each_day * days_late).min(at_most), 100)
    }

    pub fn materials(&self, order: &Order) -> u64 {
        self.materials[order.model]
    }

    /// What one more working day costs for this late order at the minute `now`: nothing once it costs the
    /// most that it can.
    pub fn one_more_day(&self, order: &Order, now: u64, open_minutes: u64) -> u64 {
        let late = open_minutes_between(order.deadline, now, open_minutes);
        let days = late.div_ceil(open_minutes);
        let price = self.price(order);
        self.penalty(price, days + 1) - self.penalty(price, days)
    }

    /// What is paid whatever happens from the minute `since` to `until`, in cents, with the team as it
    /// changed.
    pub fn fixed_costs(&self, carried: &Carried, since: u64, until: u64, open_minutes: u64) -> i64 {
        let days = self.of_each_day(&carried.team, until, open_minutes);
        let days = carried.with_risen_wages(days);
        let new = days.iter().filter(|entry| entry.minute >= since);
        -new.map(|entry| entry.cents).sum::<i64>()
    }

    /// What is paid whatever happens, for each day that has begun before the minute `until`. The last
    /// one of them only counts for the minutes that the factory was open by then. The wages of those who
    /// were hired during the run count from their first day on, and of those who were let go until their
    /// last day.
    fn of_each_day(&self, team: &[(u64, i64)], until: u64, open_minutes: u64) -> Vec<Entry> {
        let each_day = &self.each_day;
        let on = |day| {
            let morning = day * MINUTES_PER_DAY;
            let since = team.iter().filter(|&&(minute, _)| minute <= morning);
            let wages = each_day
                .wages
                .saturating_add_signed(since.map(|&(_, more)| more).sum());
            let in_a_day = [
                (Reason::Wages, wages),
                (Reason::Rent, each_day.rent),
                (Reason::WearOfTheMachines, each_day.wear_of_the_machines),
                (Reason::InsuranceAndOffice, each_day.insurance_and_office),
            ];
            let open = open_minutes_until(until - morning, open_minutes).min(open_minutes);
            in_a_day.map(|(why, cents)| goes_out(morning, why, divided(cents * open, open_minutes)))
        };
        let days = until.div_ceil(MINUTES_PER_DAY);
        (0..days).flat_map(on).collect()
    }
}

/// Until which minute wages and rent are paid (D-067), and how many days have new orders: those are paid
/// whole. After them each minute counts that the factory is open, until the last bike is finished; one that
/// never is means until the run `closes`.
pub fn paid_until(
    bikes: &[Bike],
    came: &[bool],
    finished: &[Option<u64>],
    closes: u64,
    by_the_clock: bool,
) -> (u64, u64) {
    if by_the_clock {
        return (closes, closes / MINUTES_PER_DAY + 1);
    }
    let days = last_day_with_orders(bikes, closes) + 1;
    let ordered = bikes.iter().filter(|bike| came[bike.number]);
    let ends = ordered.map(|bike| finished[bike.number].unwrap_or(closes));
    let orders_end = days * MINUTES_PER_DAY;
    let until = ends.max().map_or(orders_end, |end| end.max(orders_end));
    (until, days)
}

/// Adds what the jobs of this part of the log put into each bike, at the normal price. In a factory with
/// stock that is what they took out of the warehouse; else it is all of it, paid when the bike was begun
/// (one of the `entries`).
fn note_inside(
    carried: &mut Carried,
    factory: &FactoryNumbers,
    bikes: &[Bike],
    log: &[Event],
    entries: &[Entry],
) {
    if factory.stock.is_some() {
        for event in log {
            if let What::Used(used) = event.what {
                // Like all that is left, at the price of the last day (`of_the_stock`).
                let price = carried.world.price_at(used.material, carried.closes);
                let worth = divided(used.amount * price, AS_IN_THE_FILE);
                if let Some(inside) = carried.inside.get_mut(bikes[used.bike].number) {
                    *inside += worth;
                }
            }
        }
    } else {
        for entry in entries {
            if let (Reason::Materials, Some(order)) = (entry.reason, entry.order)
                && let Some(inside) = carried.inside.get_mut(order)
            {
                *inside += entry.cents.unsigned_abs();
            }
        }
    }
}

/// What is still there of the bikes that were begun and are not finished: the material in them, at the
/// normal price (`inside`). Paint, energy and work are gone.
///
/// So leaving a bike never pays: finishing it brings its price, and costs the rest of its material at most
/// and a penalty that is no higher than the one of a bike left late.
fn of_the_unfinished(inside: &[u64], finished: &[Option<u64>], closes: u64) -> Vec<Entry> {
    let is_left = |&(order, &cents): &(usize, &u64)| finished[order].is_none() && cents > 0;
    let worth = |(order, &cents): (usize, &u64)| {
        let entry = goes_out(closes, Reason::UnfinishedBikes, 0);
        Entry {
            cents: cents as i64,
            ..entry.of(order)
        }
    };
    inside
        .iter()
        .enumerate()
        .filter(is_left)
        .map(worth)
        .collect()
}

/// The wages of the seasonal people of each shift, for the whole week for which they were asked (D-073). It
/// was promised to them a week ahead, so it is owed from that minute on, also if the last bike is finished
/// before they come. But a week after the end of the run is not part of it: only a long run asks for one,
/// because nobody knows there that it is the last week.
fn of_the_seasonal_people(factory: &FactoryNumbers, log: &[Event], closes: u64) -> Vec<Entry> {
    let Some(rules) = &factory.seasonal else {
        return Vec::new();
    };
    let promised = |event: &Event| {
        let What::AskedFor { when, people } = event.what else {
            return None;
        };
        if when.week * MINUTES_PER_WEEK >= closes {
            return None;
        }
        let shift = &rules.shifts[when.shift].shift;
        let a_day = minutes_at(shift.end - shift.start, rules.price_of_an_hour);
        let cents = people as u64 * WORKING_DAYS * a_day;
        Some(goes_out(event.minute, Reason::SeasonalPeople, cents))
    };
    log.iter().filter_map(promised).collect()
}

/// Who came and who left: from which minute on, and by how much a day of wages is more. Noted once,
/// because the log of a long run is far too long to read it for each day.
fn note_team(team: &mut Vec<(u64, i64)>, log: &[Event]) {
    team.extend(log.iter().filter_map(|event| match event.what {
        What::Joins { a_day, .. } => Some((event.minute, a_day as i64)),
        What::Leaves { a_day, .. } => Some((event.minute, -(a_day as i64))),
        _ => None,
    }));
}

/// What was paid to find new people, and to those who were let go (D-078).
fn of_hiring(log: &[Event]) -> impl Iterator<Item = Entry> {
    log.iter().filter_map(|event| match event.what {
        What::Hired { paid, .. } => Some(goes_out(event.minute, Reason::Hiring, paid)),
        What::Leaves { paid, .. } => Some(goes_out(event.minute, Reason::Leaving, paid)),
        _ => None,
    })
}

/// Material is paid when it is bought (D-065), at the price of that day. `left`: of each material, what
/// is bought and not used, as an amount, before this part of the log and after it.
fn of_the_stock(log: &[Event], left: &mut Vec<u64>) -> Vec<Entry> {
    let of = |left: &mut Vec<u64>, material: usize| {
        left.resize(left.len().max(material + 1), 0);
        material
    };
    let mut entries = Vec::new();
    for Event { minute, what } in log {
        match what {
            What::Bought(one) => {
                let material = of(left, one.material);
                left[material] += one.amount;
                entries.push(goes_out(*minute, Reason::Materials, one.normal));
                if one.express {
                    let more = one.paid - one.normal;
                    entries.push(goes_out(*minute, Reason::ExpressMaterial, more));
                }
            }
            What::Used(used) => {
                let material = of(left, used.material);
                left[material] -= used.amount;
            }
            _ => {}
        }
    }
    entries
}

/// What is left of the material at this minute counts with the normal price of this minute, also if it was
/// bought for less or for more, or came by express.
fn material_left(left: &[u64], now: u64, world: &World) -> Entry {
    let worth = |(material, &amount): (usize, &u64)| {
        divided(amount * world.price_at(material, now), AS_IN_THE_FILE)
    };
    Entry {
        cents: left.iter().enumerate().map(worth).sum::<u64>() as i64,
        ..goes_out(now, Reason::MaterialLeft, 0)
    }
}

/// The weeks after the last one with orders. Before that, whoever stays away is missing in the sales.
pub fn of_lost_customers(weeks: &[Week], closes: u64) -> Option<Entry> {
    let later = weeks.iter().filter(|week| week.ordered.is_none());
    let lost: u64 = later.map(|week| week.lost).sum();
    (lost > 0).then(|| goes_out(closes, Reason::LostCustomers, lost))
}

/// 0 is the first day. `bikes` are in order of arrival. For a run without any order it is the last
/// day of the run.
pub fn last_day_with_orders(bikes: &[Bike], closes: u64) -> u64 {
    let last_order = bikes.last().map_or(closes, |bike| bike.order.release);
    last_order.min(closes - 1) / MINUTES_PER_DAY
}

fn goes_out(minute: u64, reason: Reason, cents: u64) -> Entry {
    Entry {
        minute,
        reason,
        cents: -(cents as i64),
        order: None,
        machine: None,
        in_work: false,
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
pub fn minutes_at(minutes: u64, an_hour: u64) -> u64 {
    divided(minutes * an_hour, 60)
}

/// What one of several bikes pays, by its place among them. All together pay exactly the whole.
fn share(cents: u64, place: usize, of: usize) -> u64 {
    let (place, of) = (place as u64, of as u64);
    divided(cents * (place + 1), of) - divided(cents * place, of)
}

/// To the nearest whole cent; a half goes up.
pub fn divided(cents: u64, by: u64) -> u64 {
    (cents + by / 2) / by
}
