//! What can be worked out from what whoever chooses may see. `work_left` is for any rule. The
//! lists of facts are what the AI sees (D-029): the genetic algorithm weighs them, and the network
//! reads the same ones.

pub mod things;

use crate::beside::Morning;
use crate::buying::{Supply, is_on_the_floor, still_needs};
use crate::choices::{Repair, Trio};
use crate::conversion::Exchange;
use crate::factory::Factory;
use crate::floor::{Bike, BikeState, Floor, Machine, MachineState};
use crate::large::Loading;
use crate::later::{Later, RepairLater};
use crate::lessons::LessonToGive;
use crate::outlook::minutes_out;
use crate::reputation::{ThisWeek, is_due_this_week};
use crate::score::open_minutes_until;
use crate::seasonal::WeekToCome;
use crate::seasons::USUAL;
use crate::sooner::Sooner;
use crate::stock::MaterialNumbers;
use std::cell::Cell;
use std::ops::Range;

/// The work left on a bike that waits, at speed 1.0, whoever does it.
#[derive(Clone, Copy, Default)]
pub struct WorkLeft {
    /// How long the step takes that it waits for: the base minutes, or what the large machines of this
    /// factory make of them, see `Usual` in large.rs. Of a paused job, only the rest.
    pub here: f64,
    /// At that step and all the later ones.
    pub in_all: f64,
    /// `here` in base minutes, so that it can be added up with the work of other bikes.
    pub base_here: f64,
    /// The step that is done after that: the same one, but for the rest of several in one go.
    pub last: usize,
    /// The usual minutes of all the ways from there on, until the last step. 0 without carts.
    pub ways: f64,
}

/// `None` for a bike that is not waiting for a step: it is in work, blocked, on its way or finished.
pub fn work_left(factory: &Factory, bike: &Bike) -> Option<WorkLeft> {
    let order = &bike.order;
    let base = &factory.numbers.base_minutes[order.model];
    let (here, base_here, last) = match bike.state {
        BikeState::WaitingFor { step } => (factory.usual_minutes(step, order)?, base[step]?, step),
        BikeState::Paused { step, .. } => {
            let rest = factory.rest_of(bike)?;
            // The division comes first: at an ordinary machine it gives exactly 1.
            let part = |minutes: &[Option<f64>]| {
                let of_its_steps: f64 = minutes[step..=rest.last].iter().flatten().sum();
                rest.minutes * (of_its_steps / rest.of)
            };
            let usual = &factory.usual.minutes[order.model];
            (part(usual), part(base), rest.last)
        }
        BikeState::InWork { .. }
        | BikeState::Blocked { .. }
        | BikeState::OnTheWay { .. }
        | BikeState::Finished { .. }
        | BikeState::NeverCame => return None,
    };
    Some(WorkLeft {
        here,
        in_all: here + factory.work_after(last, order),
        base_here,
        last,
        ways: factory.ways_after(last, order),
    })
}

/// What is left of a job that somebody is at, at speed 1.0. 0 if it takes longer than planned.
fn rest_of_job(now: u64, speed: f64, planned_end: u64) -> f64 {
    planned_end.saturating_sub(now) as f64 * speed
}

/// What a bike has to spare of the time until its deadline, after all the work and all the ways left.
fn to_spare(time_left: f64, left: &WorkLeft) -> f64 {
    time_left - left.in_all - left.ways
}

/// The work still to come at each step, in base minutes: of the bikes that wait there, of those that
/// are not there yet, and the rest of the jobs that somebody is at. A large machine that is half empty
/// can't do anything else meanwhile, so its job counts like that of a full one.
pub fn work_ahead(factory: &Factory, floor: &Floor) -> Vec<f64> {
    let mut ahead = vec![0.0; floor.areas.len()];
    for &place in &floor.unfinished {
        let bike = &floor.bikes[place];
        let next = match bike.state {
            BikeState::WaitingFor { step } | BikeState::Paused { step, .. } => {
                // It waits, so there is work left. Else this would count 0.
                let left = work_left(factory, bike).unwrap_or_default();
                ahead[step] += left.base_here;
                left.last + 1
            }
            BikeState::InWork {
                step,
                speed,
                counts_for,
                planned_end,
            } => {
                ahead[step] += rest_of_job(floor.now, speed, planned_end) * counts_for;
                step + 1
            }
            BikeState::Blocked { next_step, .. } | BikeState::OnTheWay { next_step, .. } => {
                next_step
            }
            BikeState::Finished { .. } | BikeState::NeverCame => continue,
        };
        for (step, ahead) in ahead.iter_mut().enumerate().skip(next) {
            *ahead += factory.numbers.base_minutes[bike.order.model][step].unwrap_or(0.0);
        }
    }
    ahead
}

/// One thing the AI sees about each option. `Of` stands for what the options are: `Job` for a fact
/// about jobs, `Mending` for one about repairs.
pub struct Fact<Of> {
    pub name: &'static str,
    pub group: &'static str,
    /// A function kept in a list like any other value: it writes down one number of each option.
    numbers: fn(&[Of], &mut [f64]),
    /// The number is divided by this, always the same: a trained AI must find its facts as it
    /// learned them.
    pub divided_by: f64,
    /// Then it is kept between these two, so that a rare extreme does not drown the rest.
    pub limits: (f64, f64),
}

impl<Of> Fact<Of> {
    /// The same fact, written in another scale.
    pub fn with_scale(&self, divided_by: f64, limits: (f64, f64)) -> Fact<Of> {
        Fact {
            divided_by,
            limits,
            ..*self
        }
    }

    /// This fact of each of these options, `AT_ONCE` at most. One fact of many options is quicker
    /// than many facts of one option: the computer has to find out only once which function it is.
    pub fn of_each(&self, options: &[Of]) -> [f64; AT_ONCE] {
        let mut values = [0.0; AT_ONCE];
        (self.numbers)(options, &mut values);
        let (lowest, highest) = self.limits;
        for value in &mut values[..options.len()] {
            *value = (*value / self.divided_by).clamp(lowest, highest);
        }
        values
    }
}

/// What there is to know of a fact, whatever it is about: its name and group, what it is divided by, the
/// lowest and the highest value.
pub type FactNumbers = (&'static str, &'static str, f64, f64, f64);

/// Without the jobs and the repairs, which every factory has: see `kinds_of_choices` in training_file.rs.
pub const KINDS_OF_CHOICES: usize = 11;

/// The facts that come with this kind of choice, in the order of the weights. 0: those about a job, then
/// about a repair. The others only count where there is something to choose, or was for some training.
pub fn of_kind(kind: usize) -> Vec<FactNumbers> {
    match kind {
        0 => both(JOB_FACTS, REPAIR_FACTS),
        1 => numbers_of(CONVERSION_FACTS),
        2 => numbers_of(SOONER_FACTS),
        3 => both(JOB_FACTS_WITH_STOCK, BUYING_FACTS),
        4 => both(JOB_FACTS_WITH_LARGE, NEXT_BIKE_FACTS),
        5 => both(JOB_LATER_FACTS, REPAIR_LATER_FACTS),
        6 => both(CONVERSION_FACTS_WITH_SEASON, BUYING_FACTS_WITH_SEASON),
        7 => numbers_of(SEASONAL_FACTS),
        8 => numbers_of(LESSON_FACTS),
        9 => numbers_of(CART_FACTS),
        10 => [
            numbers_of(SEASONAL_FACTS_WITH_REPUTATION),
            numbers_of(JOB_FACTS_WITH_REPUTATION),
            numbers_of(BUYING_FACTS_WITH_REPUTATION),
        ]
        .concat(),
        KINDS_OF_CHOICES => numbers_of(BUYING_FACTS_LATELY),
        _ => Vec::new(),
    }
}

fn both<One, Other>(first: &[Fact<One>], then: &[Fact<Other>]) -> Vec<FactNumbers> {
    [numbers_of(first), numbers_of(then)].concat()
}

fn numbers_of<Of>(facts: &[Fact<Of>]) -> Vec<FactNumbers> {
    let numbers = |fact: &Fact<Of>| {
        let (lowest, highest) = fact.limits;
        (fact.name, fact.group, fact.divided_by, lowest, highest)
    };
    facts.iter().map(numbers).collect()
}

/// So many options are read together: many, but few enough for the fastest memory of the computer.
pub const AT_ONCE: usize = 32;

/// A line of the lists below. The small function in it picks one number of one option. A macro, like
/// `vec!`, writes code before it is compiled: this one writes the loop over the options around it.
macro_rules! fact {
    ($group:expr, $name:expr, |$option:pat_param| $number:expr, $divided_by:expr, $limits:expr) => {
        Fact {
            name: $name,
            group: $group,
            numbers: |options, numbers| {
                for ($option, number) in options.iter().zip(numbers) {
                    *number = $number;
                }
            },
            divided_by: $divided_by,
            limits: $limits,
        }
    };
}

const HOUR: f64 = 60.0;
/// Five days of 16 opening hours. Orders are due after two or three weeks (D-061).
const WEEK: f64 = 80.0 * HOUR;
const YES_OR_NO: (f64, f64) = (0.0, 1.0);
/// Two opening days. A bike with less time to spare than this is pressing, see `pressing`.
const SOON: f64 = 32.0 * HOUR;

/// What is known about a job that could start. `|job| job.minutes` is a small function: it
/// gets a job and gives its minutes.
#[rustfmt::skip] // one fact per line
pub static JOB_FACTS: &[Fact<Job>] = &[
    fact!("bike", "time to spare after work and ways", |job| job.bike.to_spare, WEEK, (-1.0, 3.0)),
    fact!("bike", "time to spare, compared with the work left", |job| job.bike.to_spare / (job.bike.work_left + 5.0), 100.0, (-3.0, 3.0)),
    fact!("bike", "too late already", |job| yes(job.bike.to_spare < 0.0), 1.0, YES_OR_NO),
    fact!("bike", "time past the deadline", |job| job.bike.past_deadline, 4.0 * HOUR, (0.0, 2.0)),
    fact!("bike", "rush order", |job| yes(job.bike.rush), 1.0, YES_OR_NO),
    fact!("bike", "work left", |job| job.bike.work_left, HOUR, (0.0, 3.0)),
    fact!("bike", "steps left", |job| job.bike.steps_left, 5.0, (0.0, 3.0)),
    fact!("bike", "length of this job", |job| job.minutes, 10.0, (0.0, 4.0)),
    fact!("bike", "half done, its machine broke", |job| yes(job.bike.paused), 1.0, YES_OR_NO),
    fact!("bike", "points won per minute, more if pressing", |job| job.points_per_minute(), 0.2, (0.0, 4.0)),
    fact!("worker", "speed at this step", |job| job.pair.speed, 1.0, (0.0, 3.0)),
    fact!("worker", "slower than the best free worker", |job| job.pair.slower_than_best, 1.0, (0.0, 3.0)),
    fact!("worker", "number of steps the worker knows", |job| job.pair.skills, 3.0, (0.0, 3.0)),
    fact!("worker", "work waiting at the worker's other steps", |job| job.pair.needed_elsewhere, 30.0, (0.0, 3.0)),
    fact!("worker", "time left in the shift", |job| job.pair.shift_left, 8.0 * HOUR, (0.0, 3.0)),
    fact!("colour", "colour change needed", |job| yes(job.changes_colour()), 1.0, YES_OR_NO),
    fact!("colour", "bikes waiting for the new colour", |job| job.wait_for_new_colour, 5.0, (0.0, 3.0)),
    fact!("colour", "bikes waiting for the colour that is lost", |job| job.wait_for_lost_colour, 5.0, (0.0, 3.0)),
    fact!("colour", "machines already in the new colour", |job| job.already_in_new_colour, 1.0, (0.0, 3.0)),
    fact!("floor", "work waiting at this step", |job| job.bike.here.work_waiting, HOUR, (0.0, 3.0)),
    fact!("floor", "pressing work at this step", |job| job.bike.pressing_here, 3.0, (0.0, 3.0)),
    fact!("floor", "free workers at this step", |job| job.bike.here.free_workers, 4.0, (0.0, 3.0)),
    fact!("floor", "free machines at this step", |job| job.bike.here.free_machines, 3.0, (0.0, 3.0)),
    fact!("floor", "work waiting at the next step", |job| job.next.work_waiting, HOUR, (0.0, 3.0)),
    fact!("floor", "free machines at the next step", |job| job.next.free_machines, 3.0, (0.0, 3.0)),
    fact!("floor", "share of broken machines at the next step, less if nearly repaired", |job| job.next.broken_share, 1.0, YES_OR_NO),
    fact!("floor", "share of free places before the next step", |job| 1.0 - job.next.places_taken, 1.0, YES_OR_NO),
    fact!("floor", "no free place before the next step", |job| yes(job.next.places_taken >= 1.0), 1.0, YES_OR_NO),
    fact!("floor", "blocked machines that wait for the place of this bike", |job| job.bike.can_unblock, 3.0, (0.0, 2.0)),
    fact!("floor", "share of places taken before this step", |job| job.bike.here.places_taken, 1.0, (0.0, 1.5)),
    fact!("floor", "all the work in the factory", |job| job.all_the_work, 1000.0 * HOUR, (0.0, 4.0)),
    fact!("floor", "late bikes in the factory", |job| job.late_bikes, 30.0, (0.0, 3.0)),
    // The published files don't know this one, so it has to be the last one: see `published.rs`.
    fact!("colour", "share of its colour among the other bikes on their way to Paint", |job| job.bike.share_of_its_colour, 1.0, YES_OR_NO),
];

/// What is known about a job in a factory with large machines (D-063), besides `JOB_FACTS`. An
/// ordinary machine is one with room for 1 bike.
#[rustfmt::skip]
pub static JOB_FACTS_WITH_LARGE: &[Fact<Job>] = &[
    fact!("large machine", "bikes that can be on the machine together", |job| job.together, 10.0, (0.0, 3.0)),
    fact!("large machine", "share of the machine that they fill", |job| job.together / job.pair.room, 1.0, YES_OR_NO),
    fact!("large machine", "people that the job needs", |job| job.pair.people, 4.0, (0.0, 3.0)),
    fact!("large machine", "steps of the bike that the job does", |job| job.steps_done, 2.0, (0.0, 3.0)),
];

/// What is known about a bike that could go into a large machine too, before the job starts. The last
/// one says how much is enough.
#[rustfmt::skip]
pub static NEXT_BIKE_FACTS: &[Fact<NextBike>] = &[
    fact!("goes in too", "goes in too: time to spare after work and ways", |bike| bike.to_spare, WEEK, (-1.0, 3.0)),
    fact!("goes in too", "goes in too: too late already", |bike| yes(bike.to_spare < 0.0), 1.0, YES_OR_NO),
    fact!("goes in too", "goes in too: rush order", |bike| yes(bike.rush), 1.0, YES_OR_NO),
    fact!("goes in too", "goes in too: how much longer the job takes", |bike| bike.longer, 10.0, (0.0, 4.0)),
    fact!("goes in too", "goes in too: share of the machine that is full", |bike| bike.full, 1.0, YES_OR_NO),
    fact!("goes in too", "goes in too: free machines at this step", |bike| bike.free_machines, 3.0, (0.0, 3.0)),
    fact!("goes in too", "goes in too: no free place before its next step, after those that are in", |bike| yes(bike.places_left < 1.0), 1.0, YES_OR_NO),
    fact!("goes in too", "goes in too: always 1", |_| 1.0, 1.0, YES_OR_NO),
];

/// What is known about a repair that could start.
#[rustfmt::skip]
pub static REPAIR_FACTS: &[Fact<Mending>] = &[
    fact!("repair", "length of the repair", |repair| repair.minutes, 2.0 * HOUR, (0.0, 3.0)),
    fact!("repair", "time since it broke", |repair| repair.broken_for, 16.0 * HOUR, (0.0, 3.0)),
    fact!("repair", "work waiting at its step", |repair| repair.here.work_waiting, HOUR, (0.0, 3.0)),
    fact!("repair", "pressing work at its step", |repair| repair.pressing_here, 3.0, (0.0, 3.0)),
    fact!("repair", "all the work still to come at its step", |repair| repair.work_to_come, 32.0 * HOUR, (0.0, 4.0)),
    fact!("repair", "share of free machines at its step", |repair| repair.here.free_share(), 1.0, YES_OR_NO),
    fact!("repair", "share of broken machines at its step, less if nearly repaired", |repair| repair.here.broken_share(), 1.0, YES_OR_NO),
    fact!("repair", "blocked machines that wait for a place before its step", |repair| repair.here.blocked_before, 3.0, (0.0, 2.0)),
];

/// What is known about starting a job later than now, and nothing instead (D-052). A time without end stands for
/// "there is nothing to wait for". The last one says how much is enough.
#[rustfmt::skip]
pub static JOB_LATER_FACTS: &[Fact<Later>] = &[
    fact!("job later", "later: time to spare after work and ways", |of| of.job.bike.to_spare, WEEK, (-1.0, 3.0)),
    fact!("job later", "later: length of the job", |of| of.job.minutes, 10.0, (0.0, 4.0)),
    fact!("job later", "later: work waiting at its step", |of| of.job.bike.here.work_waiting, HOUR, (0.0, 3.0)),
    fact!("job later", "later: length of its colour change", |of| of.colour_change, 10.0, (0.0, 3.0)),
    fact!("job later", "later: time until another machine in its colour is free", |of| of.right_colour_in, HOUR, (0.0, 2.0)),
    fact!("job later", "later: time until a bike comes in the colour that is lost", |of| of.lost_colour_in, HOUR, (0.0, 2.0)),
    fact!("job later", "later: how much faster somebody is who is free within the hour", |of| of.faster_colleague, 1.0, (0.0, 3.0)),
    fact!("job later", "later: pressing bikes that come within the hour", |of| of.pressing_soon, 3.0, (0.0, 3.0)),
    fact!("job later", "later: empty share of the machine", |of| of.empty, 1.0, YES_OR_NO),
    fact!("job later", "later: share of it that bikes on their way can fill", |of| of.can_be_filled, 1.0, YES_OR_NO),
    fact!("job later", "later: time until the first of them comes", |of| of.next_that_fits_in, HOUR, (0.0, 2.0)),
    fact!("job later", "later: people that another large machine lacks which the worker knows", |of| of.elsewhere.lacks, 4.0, (-2.0, 2.0)),
    fact!("job later", "later: time until that machine could start", |of| of.elsewhere.starts_in, HOUR, (0.0, 2.0)),
    fact!("job later", "later: share of it that the bikes fill which wait there", |of| of.elsewhere.filled, 1.0, YES_OR_NO),
    fact!("job later", "later: always 1", |_| 1.0, 1.0, YES_OR_NO),
];

/// The same for a repair.
#[rustfmt::skip]
pub static REPAIR_LATER_FACTS: &[Fact<RepairLater>] = &[
    fact!("repair later", "repair later: length of the repair", |of| of.repair.minutes, 2.0 * HOUR, (0.0, 3.0)),
    fact!("repair later", "repair later: part of it that is too long for the shift", |of| of.after_the_shift, 2.0 * HOUR, (0.0, 3.0)),
    fact!("repair later", "repair later: all the work still to come at its step", |of| of.repair.work_to_come, 32.0 * HOUR, (0.0, 4.0)),
    fact!("repair later", "repair later: time until the part of another machine is there", |of| of.next_part_in, 4.0 * HOUR, (0.0, 2.0)),
    fact!("repair later", "repair later: all the work still to come at the step of that one", |of| of.work_to_come_there, 32.0 * HOUR, (0.0, 4.0)),
    fact!("repair later", "repair later: always 1", |_| 1.0, 1.0, YES_OR_NO),
];

/// What is known about a conversion that could start (D-048). The one that is always 1 says how much
/// is enough.
#[rustfmt::skip]
pub static CONVERSION_FACTS: &[Fact<Exchange>] = &[
    fact!("conversion", "how busy the new step is for a day", |of| of.new_step[0], 4.0, (0.0, 4.0)),
    fact!("conversion", "how busy the new step is for a week", |of| of.new_step[1], 1.0, (0.0, 4.0)),
    fact!("conversion", "how busy the new step is with the machine for a day", |of| of.new_step_with_it[0], 4.0, (0.0, 4.0)),
    fact!("conversion", "how busy the new step is with the machine for a week", |of| of.new_step_with_it[1], 1.0, (0.0, 4.0)),
    fact!("conversion", "how busy the old step is without the machine for a day", |of| of.old_step_without_it[0], 4.0, (0.0, 4.0)),
    fact!("conversion", "how busy the old step is without the machine for a week", |of| of.old_step_without_it[1], 1.0, (0.0, 4.0)),
    fact!("conversion", "blocked machines that wait for a place before the new step", |of| of.blocked_before, 3.0, (0.0, 2.0)),
    fact!("conversion", "share of places taken before the new step", |of| of.places_taken, 1.0, (0.0, 1.5)),
    fact!("conversion", "the machine goes back to its own step", |of| yes(of.goes_back), 1.0, YES_OR_NO),
    fact!("conversion", "a conversion: always 1", |_| 1.0, 1.0, YES_OR_NO),
    // The published files don't know these two, so they have to be the last ones: see
    // `published.rs`.
    fact!("conversion", "broken machines that the mechanic could repair instead", |of| of.repairs_wait, 2.0, (0.0, 3.0)),
    fact!("conversion", "another machine that works stays at the old step", |of| yes(of.keeps_one), 1.0, YES_OR_NO),
];

/// What is known when a broken machine could work again sooner for money (D-051). The last one says how
/// much is enough.
#[rustfmt::skip]
pub static SOONER_FACTS: &[Fact<Sooner>] = &[
    fact!("sooner for money", "how much sooner the machine works again", |of| of.minutes_won, 16.0 * HOUR, (0.0, 1.0)),
    fact!("sooner for money", "what that costs", |of| of.price, 1000.0, (0.0, 4.0)),
    fact!("sooner for money", "how busy its step is without it for a day", |of| of.busy, 4.0, (0.0, 4.0)),
    fact!("sooner for money", "how busy a usual day keeps the other machines of its step", |of| of.others_on_a_usual_day, 1.0, (0.0, 4.0)),
    fact!("sooner for money", "another machine can be converted to its step", |of| yes(of.can_be_converted_to), 1.0, YES_OR_NO),
    fact!("sooner for money", "other repairs that wait for a mechanic", |of| of.other_repairs_wait, 2.0, (0.0, 3.0)),
    fact!("sooner for money", "sooner for money: always 1", |_| 1.0, 1.0, YES_OR_NO),
];

/// What is known about a job where material has to be bought (D-065), besides `JOB_FACTS`. A bike
/// that is begun and then has to wait for material takes a place, and soon nothing moves any more.
/// So this is known from its first step on.
#[rustfmt::skip]
pub static JOB_FACTS_WITH_STOCK: &[Fact<Lasts>] = &[
    fact!("material", "how long the paint of its colour lasts", |job| job.paint, 5.0, (0.0, 3.0)),
    fact!("material", "how long that lasts after the bikes on their way to Paint", |job| job.paint_after_the_others, 5.0, (-1.0, 3.0)),
    fact!("material", "how long the scarcest material that it still needs lasts, after the bikes on the floor", |job| job.scarcest, 5.0, (-1.0, 3.0)),
    fact!("material", "too little of something is left for this bike", |job| yes(job.days_until_enough > 0.0), 1.0, YES_OR_NO),
    fact!("material", "days until enough of it is there", |job| job.days_until_enough, 5.0, (0.0, 2.0)),
];

/// What is known about a material on a morning, for each way to buy it (D-065). Most are in days:
/// for how many days of this season it would be enough. So "a usual day" is one of this season.
#[rustfmt::skip]
pub static BUYING_FACTS: &[Fact<Supply>] = &[
    fact!("buying", "there", |of| of.there, 10.0, (0.0, 4.0)),
    fact!("buying", "on its way, and there before this delivery", |of| of.comes_before, 10.0, (0.0, 4.0)),
    fact!("buying", "on its way, and there later than this delivery", |of| of.comes_later, 10.0, (0.0, 4.0)),
    fact!("buying", "needed by the bikes on the floor", |of| of.needed_on_the_floor, 10.0, (0.0, 4.0)),
    fact!("buying", "needed by orders that can't wait for this delivery", |of| of.needed_by_then, 10.0, (0.0, 4.0)),
    fact!("buying", "needed by all orders that are known", |of| of.needed, 10.0, (0.0, 4.0)),
    fact!("buying", "days with new orders until the next delivery", |of| of.days_with_orders, 10.0, (0.0, 4.0)),
    fact!("buying", "days that the delivery takes", |of| of.delivery_days, 10.0, (0.0, 4.0)),
    fact!("buying", "by express", |of| yes(of.by_express), 1.0, YES_OR_NO),
    fact!("buying", "what express costs more for a usual day", |of| of.express_costs, 10_000.0, (0.0, 4.0)),
    fact!("buying", "bikes of a usual day that need it", |of| of.bikes_a_day, 250.0, (0.0, 4.0)),
    fact!("buying", "free share of the warehouse", |of| of.free_room, 1.0, YES_OR_NO),
    fact!("buying", "share of the warehouse for a usual day", |of| of.room_for_a_day, 0.1, (0.0, 4.0)),
    fact!("buying", "buying: always 1", |_| 1.0, 1.0, YES_OR_NO),
];

/// How much there is to do in this season (D-072), where orders go up and down. Only for the choices whose
/// result shows weeks later. In days of this season, a busy one looks like any other: it is the machines
/// that are not more. And what there is to do now can already be seen on the floor.
#[rustfmt::skip]
pub static CONVERSION_FACTS_WITH_SEASON: &[Fact<Exchange>] = &[
    fact!("season", "season, for a conversion: how much more it brings than usual", |of| more_than_usual(of.season), 0.5, (-2.0, 2.0)),
];
#[rustfmt::skip]
pub static BUYING_FACTS_WITH_SEASON: &[Fact<Supply>] = &[
    fact!("season", "season, for buying: how much more it brings than usual", |of| more_than_usual(of.season), 0.5, (-2.0, 2.0)),
];

/// What is known about a week for which seasonal people can be asked (D-073). Work is compared with the
/// hours that people are there: 1 would keep them busy all the time.
///
/// Too much and too little work for those who always come are two facts. As one number it would be largest in
/// the busiest week, so whoever learns to send people home when it is quiet would do it there even more.
#[rustfmt::skip]
pub static SEASONAL_FACTS: &[Fact<WeekToCome>] = &[
    fact!("seasonal people", "seasonal people: more work than those who always come can do", |week| (week.work / week.always - 1.0).max(0.0), 1.0, (0.0, 3.0)),
    fact!("seasonal people", "seasonal people: less work than those who always come can do", |week| (1.0 - week.work / week.always).max(0.0), 1.0, YES_OR_NO),
    fact!("seasonal people", "seasonal people: more work than even everybody can do", |week| (week.work / week.everybody - 1.0).max(0.0), 1.0, (0.0, 3.0)),
    fact!("seasonal people", "seasonal people: work of the orders that are known, for those who always come", |week| week.known / week.always, 1.0, (0.0, 4.0)),
    fact!("seasonal people", "seasonal people: how much more the season brings than usual", |week| more_than_usual(week.season), 0.5, (-2.0, 2.0)),
    fact!("seasonal people", "seasonal people: share of the bikes that are too late already", |week| week.share_late, 1.0, YES_OR_NO),
    fact!("seasonal people", "seasonal people: for next week, not for this one", |week| yes(week.is_next_week), 1.0, YES_OR_NO),
    fact!("seasonal people", "seasonal people: no new orders come that week", |week| yes(!week.brings_orders), 1.0, YES_OR_NO),
    fact!("seasonal people", "seasonal people: always 1", |_| 1.0, 1.0, YES_OR_NO),
];

/// What is known about somebody who could learn along with the job that was just chosen (D-069). The last one
/// says how much is enough.
#[rustfmt::skip]
pub static LESSON_FACTS: &[Fact<LessonToGive>] = &[
    fact!("lessons", "lesson: how much busier than others those of the shift are who can do the step", |of| of.busier, 0.5, (-2.0, 3.0)),
    fact!("lessons", "lesson: share of them who are ill today", |of| of.ill, 1.0, YES_OR_NO),
    fact!("lessons", "lesson: share of the lessons that the learner has had", |of| of.has_had, 1.0, YES_OR_NO),
    fact!("lessons", "lesson: share that another one of the shift has had, who can't do it yet", |of| of.other_has_had, 1.0, YES_OR_NO),
    fact!("lessons", "lesson: how many steps more than others of the shift the learner knows", |of| of.knows_more, 2.0, (-2.0, 2.0)),
    fact!("lessons", "lesson: how much longer the job takes", |of| of.longer, 10.0, (0.0, 3.0)),
    fact!("lessons", "lesson: work that waits at the step for each who can do it", |of| of.waits_here, 2.0 * HOUR, (0.0, 3.0)),
    fact!("lessons", "lesson: work that waits for the learner at another step", |of| of.waits_for_learner, 2.0 * HOUR, (0.0, 3.0)),
    fact!("lessons", "lesson: days left with new orders", |of| of.days_left, 10.0, (0.0, 3.0)),
    fact!("lessons", "lesson: always 1", |_| 1.0, 1.0, YES_OR_NO),
];

/// What is known in the morning, when somebody says whether finished bikes may wait beside their machine
/// today (D-075).
#[rustfmt::skip]
pub static CART_FACTS: &[Fact<Morning>] = &[
    fact!("carts", "carts: how much more the season brings than usual", |morning| more_than_usual(morning.season), 0.5, (-2.0, 2.0)),
    fact!("carts", "carts: share of the waiting places that are taken", |morning| morning.places_taken, 1.0, (0.0, 1.5)),
    fact!("carts", "carts: share of the machines that are blocked", |morning| morning.blocked, 1.0, YES_OR_NO),
    fact!("carts", "carts: always 1", |_| 1.0, 1.0, YES_OR_NO),
];

/// What is known where late bikes cost reputation (D-066): about a job, what is at stake with this bike,
/// and how this week stands, which is the same for every job.
#[rustfmt::skip]
pub static JOB_FACTS_WITH_REPUTATION: &[Fact<Job>] = &[
    fact!("bike", "share of the highest cost of being late that is reached", |job| job.bike.late_cost, 1.0, (0.0, 1.0)),
    fact!("bike", "due this week and not late yet", |job| yes(job.bike.due_this_week), 1.0, YES_OR_NO),
    fact!("bike", "price, compared with an average bike", |job| job.bike.price, 1.0, (0.0, 3.0)),
    fact!("floor", "reputation lost", |job| job.week.lost, 10.0, (0.0, 5.0)),
    fact!("floor", "bikes of this week that are late already", |job| job.week.late, 0.1, (0.0, 3.0)),
    fact!("floor", "bikes of this week that are still to finish in time", |job| job.week.open, 0.5, (0.0, 3.0)),
];
/// Fewer customers will order, so less has to be bought.
#[rustfmt::skip]
pub static BUYING_FACTS_WITH_REPUTATION: &[Fact<Supply>] = &[
    fact!("buying", "reputation lost, for buying", |of| of.reputation_lost, 10.0, (0.0, 5.0)),
];
/// The reputation says how many order next week. It is asked on Monday, when no bike of the new week can
/// be late yet.
#[rustfmt::skip]
pub static SEASONAL_FACTS_WITH_REPUTATION: &[Fact<WeekToCome>] = &[
    fact!("seasonal people", "seasonal people: reputation lost", |week| week.reputation_lost, 10.0, (0.0, 5.0)),
];

/// What came lately (D-080), where what customers want moves slowly: so a rise can be noticed.
#[rustfmt::skip]
pub static BUYING_FACTS_LATELY: &[Fact<Supply>] = &[
    fact!("buying", "the last week needed so much more of it than usual", |of| of.last_week, 0.5, (-2.0, 2.0)),
    fact!("buying", "the last four weeks needed so much more of it than usual", |of| of.last_four_weeks, 0.5, (-2.0, 2.0)),
];

/// 0.3 with 130%, and -0.3 with 70%.
fn more_than_usual(season: u64) -> f64 {
    season as f64 / USUAL as f64 - 1.0
}

fn yes(it_is: bool) -> f64 {
    if it_is { 1.0 } else { 0.0 }
}

/// One job that could start, in minutes and in numbers of things. Time counts opening hours, and
/// work is in base minutes. `things.rs` says which of these numbers belong together.
#[derive(Clone, Copy)]
pub struct Job {
    bike: OfTheBike,
    pair: OfThePair,
    /// For this worker, change of colour not included.
    minutes: f64,
    colour_change_minutes: f64,
    /// This bike included.
    wait_for_new_colour: f64,
    wait_for_lost_colour: f64,
    already_in_new_colour: f64,
    /// The next step of this bike. After the last one: nothing waits, no machine is needed and
    /// there is room.
    next: Seen,
    all_the_work: f64,
    late_bikes: f64,
    week: ThisWeek,
    /// Bikes that can be on the machine together, this one included.
    together: f64,
    /// Steps of this bike that the job does.
    steps_done: f64,
}

impl Job {
    fn changes_colour(&self) -> bool {
        self.colour_change_minutes > 0.0
    }

    /// More if the bike is pressing. The others that go in with it win points too.
    fn points_per_minute(&self) -> f64 {
        let minutes = self.minutes + self.colour_change_minutes;
        self.bike.points * self.together / minutes * self.bike.pressing
    }
}

/// The part of a job that is the same whoever does it, at whatever machine.
#[derive(Clone, Copy)]
struct OfTheBike {
    /// Until the deadline, after all the work and all the ways left. The usual wait for a cart is
    /// part of a way, and no other waiting counts. Below 0: too late.
    to_spare: f64,
    past_deadline: f64,
    /// Of the most that being late can take off its price (D-071): how much is taken off already, from 0
    /// to 1. It grows for working days, long after `past_deadline` has reached its limit.
    late_cost: f64,
    due_this_week: bool,
    /// Compared with the average of all models. 0 in a factory without money.
    price: f64,
    rush: bool,
    work_left: f64,
    steps_left: f64,
    paused: bool,
    points: f64,
    /// 1 without time to spare, and less with more of it: see the function `pressing`.
    pressing: f64,
    /// Among the other bikes that are on their way to Paint or wait there: 0.5 if half of them have
    /// the colour of this one. Known from its first step on, so that bikes of one colour can come to
    /// Paint together. 0 for a bike without colour, and for one that is painted.
    share_of_its_colour: f64,
    here: Seen,
    /// See `Moment::pressing_at`.
    pressing_here: f64,
    /// Machines blocked because the area this bike stands in is full. 0 for an order on paper: it
    /// takes no place, so starting it frees none.
    can_unblock: f64,
}

/// The part that is the same for each bike: what this worker brings at this machine.
#[derive(Clone, Copy)]
struct OfThePair {
    speed: f64,
    slower_than_best: f64,
    skills: f64,
    needed_elsewhere: f64,
    shift_left: f64,
    /// How many bikes the machine has room for, and how many people it needs.
    room: f64,
    people: f64,
}

/// One bike that could go into a large machine too, while the job is put together.
pub struct NextBike {
    /// The same as of a `Job`.
    to_spare: f64,
    rush: bool,
    /// Minutes that the job takes longer with it.
    longer: f64,
    /// Share of the machine that is full without it.
    full: f64,
    free_machines: f64,
    /// Free places before its next step when those that are in already have got theirs.
    places_left: f64,
}

impl NextBike {
    /// The bikes that could go in too, at the job that is put together now. Asked before every single bike,
    /// so it does without a `Moment`: nothing here needs a look at all the bikes of the factory.
    pub fn all(
        factory: &Factory,
        floor: &Floor,
        trios: &[Trio],
        loading: &Loading,
    ) -> Vec<NextBike> {
        let Trio { machine, step, .. } = loading.trio;
        let last = factory.last_step(machine, step);
        let next_step = |bike: usize| factory.next_step(floor.bikes[bike].order.model, last + 1);
        let open_until = |minute| open_minutes_until(minute, factory.numbers.open_minutes) as f64;
        let machines = floor.machines.iter().enumerate();
        let is_free = |&(place, this): &(usize, &Machine)| {
            this.state == MachineState::Free && factory.steps_of(place, this).contains(&step)
        };
        let free_machines = machines.filter(is_free).count() as f64;
        let of_one = |trio: &Trio| {
            let bike = &floor.bikes[trio.bike];
            let next = next_step(trio.bike);
            let left = work_left(factory, bike).unwrap_or_default();
            NextBike {
                to_spare: to_spare(
                    open_until(bike.order.deadline) - open_until(floor.now),
                    &left,
                ),
                rush: bike.order.rush,
                longer: (trio.planned_minutes - loading.trio.planned_minutes) as f64,
                full: (1 + loading.others.len()) as f64 / factory.bikes_at_once(machine) as f64,
                free_machines,
                places_left: match next.map(|step| &floor.areas[step]) {
                    Some(area) if area.places.is_some() => {
                        let of_those_in = loading.bikes().filter(|&bike| next_step(bike) == next);
                        let taken = area.taken + of_those_in.count();
                        area.places.unwrap_or(0) as f64 - taken as f64
                    }
                    _ => f64::INFINITY,
                },
            }
        };
        trios.iter().map(of_one).collect()
    }
}

/// How long material lasts, for one bike that could start a job. In days of this season, which use more or
/// less than on average, or in working days.
#[derive(Clone, Copy)]
pub struct Lasts {
    /// The paint of its colour that is there.
    paint: f64,
    /// Without what the other bikes on their way to Paint, or waiting there, will take of it.
    paint_after_the_others: f64,
    /// The same for the material of which the least is left, among all that the bike still needs.
    scarcest: f64,
    /// Working days until this bike could have it. 0 if there is enough now.
    days_until_enough: f64,
}

/// One repair that could start.
pub struct Mending {
    minutes: f64,
    broken_for: f64,
    here: Step,
    pressing_here: f64,
    /// Per machine of its step: of the bikes that wait there or are still at an earlier step.
    work_to_come: f64,
}

/// What goes on at one step. Work is per machine, broken ones included. A machine that does several
/// steps is there at each of them.
#[derive(Clone, Copy, Default)]
struct Step {
    machines: f64,
    /// Like how many ordinary machines they work: the same, but for large ones.
    count_for: f64,
    free_machines: f64,
    /// A machine whose repair ends within the hour only counts for that part of an hour.
    broken_machines: f64,
    /// Those who know the step.
    free_workers: f64,
    best_free_speed: f64,
    work_waiting: f64,
    /// Per free worker, and 0 without a free machine: then no worker is needed.
    waiting_per_worker: f64,
    /// Share of the places before the step. 0 without a limit, and more than 1 when bikes were put
    /// aside there.
    places_taken: f64,
    /// Machines of earlier steps that are blocked because no place is free before this one.
    blocked_before: f64,
}

/// What a `Job` says of a step: a part of `Step`, because it is copied for each job.
#[derive(Clone, Copy, Default)]
struct Seen {
    work_waiting: f64,
    free_workers: f64,
    free_machines: f64,
    broken_share: f64,
    places_taken: f64,
}

impl Step {
    fn seen(&self) -> Seen {
        Seen {
            work_waiting: self.work_waiting,
            free_workers: self.free_workers,
            free_machines: self.free_machines,
            broken_share: self.broken_share(),
            places_taken: self.places_taken,
        }
    }

    fn free_share(&self) -> f64 {
        self.free_machines / self.machines.max(1.0)
    }

    fn broken_share(&self) -> f64 {
        self.broken_machines / self.machines.max(1.0)
    }

    /// By what the work of the step is divided. Without any machine as if there were one.
    fn capacity(&self) -> f64 {
        if self.count_for > 0.0 {
            self.count_for
        } else {
            1.0
        }
    }
}

/// What one unfinished bike adds to the counts below.
#[derive(Default)]
struct Brings {
    work: f64,
    is_late: bool,
    waits: Option<Waits>,
    /// Its colour, if it is on its way to Paint or waits there.
    goes_to_paint: Option<usize>,
}

/// If the bike waits for a step: its work there, and its colour if it waits for paint.
struct Waits {
    step: usize,
    work: f64,
    points: f64,
    to_spare: f64,
    colour: Option<usize>,
}

/// The floor counted once for all the options of one choice.
///
/// `'a` says that a `Moment` only borrows the factory and the floor, so Rust will not let it
/// outlive them: nothing counted at an earlier choice can be used by mistake.
pub struct Moment<'a> {
    factory: &'a Factory,
    floor: &'a Floor,
    /// How many minutes the factory has been open since the first morning.
    open_until_now: f64,
    steps: Vec<Step>,
    /// The points of the bikes that wait at each step, for each machine there. All of them if a bike has no
    /// time to spare, about a third with two days, less than a tenth with a week. `None` where nobody
    /// needs to know: it takes a while, and mostly only one or two steps are of interest.
    pressing: Vec<Option<f64>>,
    /// Bikes that wait to be painted, by colour.
    wait_for_colour: Vec<f64>,
    /// The same with those that are on their way to Paint. An order on paper is not on its way yet.
    go_to_paint: Vec<f64>,
    all_the_work: f64,
    late_bikes: f64,
    week: ThisWeek,
    minutes_out: Vec<f64>,
    /// `Floor::equal_runs`, found once for the choice: whoever goes through all the bikes again looks at
    /// one of each run. The floor can't change as long as the `Moment` borrows it.
    runs: Vec<&'a [usize]>,
}

impl Moment<'_> {
    /// For the choice among these jobs.
    pub fn of_jobs<'a>(factory: &'a Factory, floor: &'a Floor, trios: &[Trio]) -> Moment<'a> {
        Moment::new(factory, floor, trios.iter().map(|trio| trio.step))
    }

    pub fn of_repairs<'a>(
        factory: &'a Factory,
        floor: &'a Floor,
        repairs: &[Repair],
    ) -> Moment<'a> {
        let step = |repair: &Repair| floor.machines[repair.machine].step;
        Moment::new(factory, floor, repairs.iter().map(step))
    }

    /// `steps` are those where a job or a repair could start.
    fn new<'a>(
        factory: &'a Factory,
        floor: &'a Floor,
        steps: impl Iterator<Item = usize>,
    ) -> Moment<'a> {
        let mut pressing = vec![None; factory.numbers.base_minutes[0].len()];
        for step in steps {
            pressing[step] = Some(0.0);
        }
        // Many bikes in a row can be equal: what they bring is worked out once.
        let runs: Vec<&[usize]> = floor.equal_runs().collect();
        let mut moment = Moment {
            factory,
            floor,
            open_until_now: open_minutes_until(floor.now, factory.numbers.open_minutes) as f64,
            steps: vec![Step::default(); factory.numbers.base_minutes[0].len()],
            pressing,
            wait_for_colour: Vec::new(),
            go_to_paint: Vec::new(),
            all_the_work: 0.0,
            late_bikes: 0.0,
            week: ThisWeek::count(factory, floor, runs.iter().copied()),
            minutes_out: minutes_out(factory, floor),
            runs: Vec::new(),
        };
        moment.count_machines();
        moment.count_workers();
        moment.count_places();
        for equal in &runs {
            let brings = moment.look_at(&floor.bikes[equal[0]]);
            moment.add(&brings, equal.len());
        }
        moment.runs = runs;
        for (step, pressing) in moment.steps.iter_mut().zip(&mut moment.pressing) {
            step.work_waiting /= step.capacity();
            if let Some(pressing) = pressing {
                *pressing /= step.capacity();
            }
            if step.free_machines > 0.0 {
                step.waiting_per_worker = step.work_waiting / step.free_workers.max(1.0);
            }
        }
        moment
    }

    fn count_machines(&mut self) {
        let machines = self.floor.machines.iter().zip(&self.minutes_out);
        for (place, (machine, minutes)) in machines.enumerate() {
            for &step in self.factory.steps_of(place, machine) {
                let counts_for = self.factory.counts_for(place, machine, step);
                let step = &mut self.steps[step];
                step.machines += 1.0;
                step.count_for += counts_for;
                match machine.state {
                    MachineState::Free => step.free_machines += 1.0,
                    MachineState::Broken(broken) => {
                        let is_repaired = broken.mechanic.is_some();
                        let hours = minutes / HOUR;
                        step.broken_machines += if is_repaired { hours.min(1.0) } else { 1.0 };
                    }
                    // One that is being converted is not broken either: it works again within the hour.
                    MachineState::InWork
                    | MachineState::Blocked
                    | MachineState::Converting { .. }
                    | MachineState::Moving { .. }
                    | MachineState::Away => {}
                }
            }
        }
    }

    fn count_workers(&mut self) {
        let busy = &self.floor.worker_is_busy;
        for (worker, &is_busy) in busy.iter().enumerate() {
            if is_busy || !self.floor.is_there(self.factory, worker) {
                continue;
            }
            let speeds = &self.factory.numbers.workers[worker].speeds;
            for (step, speed) in self.steps.iter_mut().zip(speeds) {
                if let &Some(speed) = speed {
                    step.free_workers += 1.0;
                    step.best_free_speed = step.best_free_speed.max(speed);
                }
            }
        }
    }

    fn count_places(&mut self) {
        for (step, area) in self.steps.iter_mut().zip(&self.floor.areas) {
            if let Some(places) = area.places {
                step.places_taken = area.taken as f64 / places as f64;
            }
            step.blocked_before = area.blocked.len() as f64;
        }
    }

    /// Of a job that somebody is at, the rest is still to do. A blocked bike and one on its way have
    /// their later steps still to do, but they wait at none of them yet. All of the way that a bike is
    /// on counts, although a part of it may be done.
    fn look_at(&self, bike: &Bike) -> Brings {
        let factory = self.factory;
        let after = |step| {
            let work = factory.work_after(step, &bike.order);
            (work, factory.ways_after(step, &bike.order))
        };
        let time_left = self.minutes_until(bike.order.deadline);
        let mut waits = None;
        let (work, ways) = match bike.state {
            BikeState::Finished { .. } | BikeState::NeverCame => (0.0, 0.0), // not in `unfinished`
            BikeState::InWork {
                step,
                speed,
                planned_end,
                ..
            } => {
                let (work, ways) = after(step);
                (rest_of_job(self.floor.now, speed, planned_end) + work, ways)
            }
            BikeState::Blocked { next_step, .. } | BikeState::OnTheWay { next_step, .. } => {
                after(factory.step_before(bike.order.model, next_step))
            }
            BikeState::WaitingFor { step } | BikeState::Paused { step, .. } => {
                // It waits, so there is work left. Else this would count 0.
                let left = work_left(factory, bike).unwrap_or_default();
                waits = Some(Waits {
                    step,
                    work: left.base_here,
                    points: factory.numbers.score.points(bike.order.rush) as f64,
                    to_spare: to_spare(time_left, &left),
                    colour: bike
                        .order
                        .colour
                        .filter(|_| step == factory.numbers.paint_step),
                });
                (left.in_all, left.ways)
            }
        };
        Brings {
            work,
            is_late: time_left < work + ways,
            waits,
            goes_to_paint: goes_to_paint(factory, bike),
        }
    }

    /// Counts so many bikes that are equal to this one.
    fn add(&mut self, bike: &Brings, how_many: usize) {
        add_each(&mut self.all_the_work, bike.work, how_many);
        if bike.is_late {
            self.late_bikes += how_many as f64;
        }
        if let Some(colour) = bike.goes_to_paint {
            count(&mut self.go_to_paint, colour, how_many);
        }
        let Some(waits) = &bike.waits else {
            return;
        };
        let step = &mut self.steps[waits.step];
        add_each(&mut step.work_waiting, waits.work, how_many);
        if let Some(so_far) = &mut self.pressing[waits.step] {
            add_each(so_far, waits.points * pressing(waits.to_spare), how_many);
        }
        if let Some(colour) = waits.colour {
            count(&mut self.wait_for_colour, colour, how_many);
        }
    }

    /// What `Moment::pressing` says. Somebody who asks for another step all the same gets the right answer
    /// too, only later.
    fn pressing_at(&self, step: usize) -> f64 {
        let known = self.pressing[step];
        known.unwrap_or_else(|| {
            let moment = Moment::new(self.factory, self.floor, std::iter::once(step));
            moment.pressing[step].unwrap_or(0.0) // it was asked for, so it is there
        })
    }

    /// Opening minutes from now; below 0 for a time that is past. The night doesn't count.
    fn minutes_until(&self, minute: u64) -> f64 {
        open_minutes_until(minute, self.factory.numbers.open_minutes) as f64 - self.open_until_now
    }

    /// See the field.
    pub fn runs(&self) -> &[&[usize]] {
        &self.runs
    }

    /// For how many opening minutes each machine is out, see `outlook::minutes_out`.
    pub fn minutes_out(&self) -> &[f64] {
        &self.minutes_out
    }

    /// The points of a bike when this step is done, less if it then has time to spare.
    pub fn pressing_after(&self, bike: &Bike, step: usize) -> f64 {
        let (factory, order) = (self.factory, &bike.order);
        let left = factory.work_after(step, order) + factory.ways_after(step, order);
        let points = factory.numbers.score.points(order.rush) as f64;
        points * pressing(self.minutes_until(order.deadline) - left)
    }

    /// All the work still to come at the step of this machine, for each machine there.
    pub fn work_to_come(&self, machine: usize) -> f64 {
        let step = self.floor.machines[machine].step;
        work_ahead(self.factory, self.floor)[step] / self.steps[step].capacity()
    }

    pub fn job(&self, trio: &Trio) -> Job {
        self.job_of(trio, &self.of_the_bike(trio), &self.of_the_pair(trio))
    }

    /// The same for many jobs. The jobs of one bike follow each other in the list, and the same few
    /// workers and machines come up for one bike after the other. So what the bike brings is worked out
    /// once, and what they bring too.
    pub fn jobs(&self, trios: &[Trio]) -> Vec<Job> {
        let Some(first) = trios.first() else {
            return Vec::new();
        };
        let mut bike = (first.bike, self.of_the_bike(first));
        let names = |trio: &Trio| (trio.worker, trio.machine, trio.step);
        let mut pairs: Vec<((usize, usize, usize), OfThePair)> = Vec::new();
        let job = |trio: &Trio| {
            if trio.bike != bike.0 {
                bike = (trio.bike, self.of_the_bike(trio));
            }
            let known = pairs.iter().position(|(pair, _)| *pair == names(trio));
            let place = known.unwrap_or_else(|| {
                pairs.push((names(trio), self.of_the_pair(trio)));
                pairs.len() - 1
            });
            self.job_of(trio, &bike.1, &pairs[place].1)
        };
        trios.iter().map(job).collect()
    }

    fn of_the_bike(&self, trio: &Trio) -> OfTheBike {
        let numbers = &self.factory.numbers;
        let bike = &self.floor.bikes[trio.bike];
        let step = trio.step; // the one that the bike waits for, whoever does it
        let here = &self.steps[step];
        let time_left = self.minutes_until(bike.order.deadline);
        // `unwrap_or_default` gives 0 if there is none, which cannot happen: a bike in a trio waits.
        let left = work_left(self.factory, bike).unwrap_or_default();
        let to_spare = to_spare(time_left, &left);
        OfTheBike {
            to_spare,
            past_deadline: (-time_left).max(0.0),
            late_cost: self.late_cost((-time_left).max(0.0)),
            due_this_week: time_left >= 0.0 && is_due_this_week(self.floor, bike),
            price: numbers.money.as_ref().map_or(0.0, |money| {
                let average = money.prices.iter().sum::<u64>() as f64 / money.prices.len() as f64;
                money.price(&bike.order) as f64 / average
            }),
            rush: bike.order.rush,
            work_left: left.in_all,
            steps_left: self.steps_needed(bike, step..numbers.places.len()),
            paused: matches!(bike.state, BikeState::Paused { .. }),
            points: numbers.score.points(bike.order.rush) as f64,
            pressing: pressing(to_spare),
            share_of_its_colour: if step <= numbers.paint_step {
                self.share_of_its_colour(bike)
            } else {
                0.0
            },
            here: here.seen(),
            pressing_here: self.pressing_at(step),
            can_unblock: if bike.stands_in_area(self.factory) {
                here.blocked_before
            } else {
                0.0
            },
        }
    }

    /// See `OfTheBike::late_cost`. A working day of lateness that has begun counts whole.
    fn late_cost(&self, minutes_late: f64) -> f64 {
        let Some(money) = &self.factory.numbers.money else {
            return 0.0;
        };
        let days = (minutes_late / self.factory.numbers.open_minutes as f64).ceil();
        let penalty = money.late_order_costs_percent;
        let most = penalty.at_most as f64;
        (penalty.each_day as f64 * days).min(most) / most.max(1.0)
    }

    fn of_the_pair(&self, trio: &Trio) -> OfThePair {
        let worker = &self.factory.numbers.workers[trio.worker];
        let speed = (self.factory).speed_at(trio.machine, trio.worker, trio.step);
        let speed = speed.unwrap_or(0.0);
        OfThePair {
            speed,
            slower_than_best: self.steps[trio.step].best_free_speed - speed,
            skills: worker.speeds.iter().flatten().count() as f64,
            needed_elsewhere: self.needed_elsewhere(trio.worker, trio.step),
            shift_left: (worker.shift.end_after(self.floor.now) - self.floor.now) as f64,
            room: self.factory.bikes_at_once(trio.machine) as f64,
            people: self.factory.people_needed(trio.machine) as f64,
        }
    }

    /// How many of these steps this bike needs.
    fn steps_needed(&self, bike: &Bike, steps: Range<usize>) -> f64 {
        let minutes = &self.factory.numbers.base_minutes[bike.order.model][steps];
        minutes.iter().flatten().count() as f64
    }

    fn job_of(&self, trio: &Trio, of_the_bike: &OfTheBike, pair: &OfThePair) -> Job {
        let bike = &self.floor.bikes[trio.bike];
        let step = trio.step;
        let last = self.factory.last_step(trio.machine, step);
        let next = self.factory.next_step(bike.order.model, last + 1);

        let new_colour = self.factory.colour_from(trio.machine, step, &bike.order);
        let colour_change = trio.paint_change_minutes > 0;
        let lost_colour = self.floor.machines[trio.machine]
            .colour
            .filter(|_| colour_change);
        Job {
            minutes: trio.planned_minutes as f64,
            colour_change_minutes: trio.paint_change_minutes as f64,
            wait_for_new_colour: self.waiting_for(new_colour),
            wait_for_lost_colour: self.waiting_for(lost_colour),
            already_in_new_colour: if colour_change {
                self.working_machines_in(new_colour)
            } else {
                0.0
            },
            next: next.map_or(Seen::default(), |next| self.steps[next].seen()),
            all_the_work: self.all_the_work,
            late_bikes: self.late_bikes,
            week: self.week,
            together: trio.together as f64,
            steps_done: self.steps_needed(bike, step..last + 1),
            bike: *of_the_bike,
            pair: *pair,
        }
    }

    pub fn repair(&self, repair: &Repair) -> Mending {
        let step = self.floor.machines[repair.machine].step;
        Mending {
            minutes: repair.minutes_left as f64,
            broken_for: -self.minutes_until(repair.broken_since),
            here: self.steps[step],
            pressing_here: self.pressing_at(step),
            work_to_come: self.work_to_come(repair.machine),
        }
    }

    /// The most work that waits for one free worker at another step this worker knows.
    fn needed_elsewhere(&self, worker: usize, here: usize) -> f64 {
        let speeds = &self.factory.numbers.workers[worker].speeds;
        let mut most: f64 = 0.0;
        for (step, speed) in speeds.iter().enumerate() {
            if speed.is_some() && step != here {
                most = most.max(self.steps[step].waiting_per_worker);
            }
        }
        most
    }

    fn waiting_for(&self, colour: Option<usize>) -> f64 {
        let bikes = colour.and_then(|colour| self.wait_for_colour.get(colour));
        bikes.copied().unwrap_or(0.0)
    }

    /// Among the other bikes on their way to Paint. `bike` is not painted yet.
    fn share_of_its_colour(&self, bike: &Bike) -> f64 {
        let Some(colour) = bike.order.colour else {
            return 0.0;
        };
        let itself = goes_to_paint(self.factory, bike).map_or(0.0, |_| 1.0);
        let same = self
            .go_to_paint
            .get(colour)
            .map_or(0.0, |bikes| bikes - itself);
        let others = self.go_to_paint.iter().sum::<f64>() - itself;
        same / others.max(1.0)
    }

    fn working_machines_in(&self, colour: Option<usize>) -> f64 {
        let is_one = |state, last| !matches!(state, MachineState::Broken(_)) && last == colour;
        let machines = self.floor.machines.iter();
        machines.filter(|m| is_one(m.state, m.colour)).count() as f64
    }
}

/// The colour of a bike that is on its way to Paint or waits there.
fn goes_to_paint(factory: &Factory, bike: &Bike) -> Option<usize> {
    let paint = factory.numbers.paint_step;
    let it_does = match bike.state {
        BikeState::WaitingFor { step } => {
            step == paint || step < paint && bike.stands_in_area(factory)
        }
        BikeState::Paused { step, .. } => step <= paint,
        BikeState::InWork { step, .. } => step < paint,
        BikeState::Blocked { next_step, .. } | BikeState::OnTheWay { next_step, .. } => {
            next_step <= paint
        }
        BikeState::Finished { .. } | BikeState::NeverCame => false,
    };
    bike.order.colour.filter(|_| it_does)
}

/// So many more bikes in this colour.
fn count(bikes: &mut Vec<f64>, colour: usize, how_many: usize) {
    if bikes.len() <= colour {
        bikes.resize(colour + 1, 0.0);
    }
    bikes[colour] += how_many as f64;
}

/// Adds the same number so many times, one after the other. Adding it once, times `how_many`, can give
/// another last digit, and that can change a choice.
fn add_each(sum: &mut f64, number: f64, how_many: usize) {
    let mut so_far = *sum;
    for _ in 0..how_many {
        so_far += number;
    }
    *sum = so_far;
}

/// 1 without time to spare, and less and less with more of it: `exp(-1)`, about a third, with two
/// days.
fn pressing(to_spare: f64) -> f64 {
    libm::exp(-to_spare.max(0.0) / SOON)
}

/// All the material at one moment, for whoever learned to look at it.
pub struct Shelves<'a> {
    factory: &'a Factory,
    floor: &'a Floor,
    /// Each material, and what the bikes on the floor still need of it.
    materials: Vec<(&'a MaterialNumbers, u64)>,
    /// The bike that was asked about last, and the last step of the job. The next job is mostly one for the
    /// same bike, but another machine can do more of its steps in one go.
    last: Cell<Option<((usize, usize), Lasts)>>,
}

impl Shelves<'_> {
    pub fn new<'a>(moment: &Moment<'a>) -> Shelves<'a> {
        let (factory, floor) = (moment.factory, moment.floor);
        let stock = factory.numbers.stock.iter();
        let mut materials: Vec<_> = (stock.flat_map(|stock| &stock.materials))
            .map(|about| (about, 0))
            .collect();
        // Without stock there is nothing to count. Equal bikes need the same.
        let runs: &[_] = if materials.is_empty() {
            &[]
        } else {
            &moment.runs
        };
        for equal in runs {
            let bike = &floor.bikes[equal[0]];
            if is_on_the_floor(factory, bike) {
                for (about, needed) in &mut materials {
                    *needed += still_needs(about, bike) * equal.len() as u64;
                }
            }
        }
        Shelves {
            factory,
            floor,
            materials,
            last: Cell::new(None),
        }
    }

    /// How long the material lasts that this bike still needs, the one for this job included.
    /// Endless for what it doesn't need, and in a factory without stock.
    pub fn lasts(&self, trio: &Trio) -> Lasts {
        let last_step = self.factory.last_step(trio.machine, trio.step);
        let asked = (trio.bike, last_step);
        match self.last.get() {
            Some((before, lasts)) if before == asked => lasts,
            _ => {
                let lasts = self.look_at(trio, last_step);
                self.last.set(Some((asked, lasts)));
                lasts
            }
        }
    }

    fn look_at(&self, trio: &Trio, last_step: usize) -> Lasts {
        let mut lasts = Lasts {
            paint: f64::INFINITY,
            paint_after_the_others: f64::INFINITY,
            scarcest: f64::INFINITY,
            days_until_enough: 0.0,
        };
        let bike = &self.floor.bikes[trio.bike];
        let is_begun = is_on_the_floor(self.factory, bike);
        for ((about, on_the_floor), here) in self.materials.iter().zip(&self.floor.stock) {
            let need = still_needs(about, bike);
            if need == 0 {
                continue;
            }
            let of_the_others = on_the_floor - if is_begun { need } else { 0 };
            let a_day = about.used_a_day(self.floor.season) as f64;
            let left = (here.there as f64 - of_the_others as f64) / a_day;
            lasts.scarcest = lasts.scarcest.min(left);
            if about.colour.is_some() {
                lasts.paint = here.there as f64 / a_day;
                lasts.paint_after_the_others = left;
            }
            // The one for this job is there: otherwise nobody could start it.
            if !(trio.step..=last_step).contains(&about.step) {
                let days = here.days_until(of_the_others + need, self.floor.now);
                lasts.days_until_enough = lasts.days_until_enough.max(days);
            }
        }
        lasts
    }
}

// Only compiled by `cargo test`: what the AI sees can only be looked at from here.
#[cfg(test)]
mod tests {
    use std::collections::HashSet;

    use super::*;
    use crate::call_in::{CallRules, possible_call};
    use crate::carts::{CartNumbers, Ride};
    use crate::choices::{possible_additions, possible_jobs, possible_repairs};
    use crate::conversion::{Conversion, ConversionRules, possible_conversions};
    use crate::express::{ExpressPart, ExpressRules, possible_express_part};
    use crate::factory::{FactoryNumbers, Order, Shift, Worker};
    use crate::floor::{Area, Broken, Cart, Leg, Machine, MechanicAtWork};
    use crate::large::LargeNumbers;
    use crate::later::{Ahead, repair_later};
    use crate::map::Drawing;
    use crate::money::{EachDay, LatePenalty, MoneyNumbers};
    use crate::reputation::ReputationRules;
    use crate::score::ScoreRules;
    use crate::sooner::Help;
    use crate::stays::{StayRules, cut_short, may_stay};
    use crate::stock::{Delivery, InStock, StockNumbers};

    const RED: Option<usize> = Some(0);
    const BLUE: Option<usize> = Some(1);
    const NOW: u64 = 1440 + 60; // 09:00 on the second day: 1020 opening minutes since the start

    /// Four steps: cut (1 machine), paint (4, one broken), assemble (2, one broken), test (1).
    fn factory() -> Factory {
        let morning = Shift { start: 0, end: 480 };
        let evening = Shift {
            start: 480,
            end: 960,
        };
        let worker = |shift, speeds: [Option<f64>; 4]| Worker {
            shift,
            speeds: speeds.to_vec(),
        };
        let numbers = FactoryNumbers {
            machine_steps: vec![0, 1, 1, 1, 2, 2, 1, 3],
            base_minutes: vec![
                vec![Some(20.0), Some(30.0), Some(40.0), None],
                vec![Some(10.0), None, Some(20.0), Some(5.0)],
            ],
            workers: vec![
                worker(morning, [None, Some(1.0), Some(1.25), Some(1.0)]),
                worker(morning, [Some(1.0), Some(0.8), None, None]),
                worker(morning, [Some(1.2), Some(1.3), Some(1.0), None]), // busy
                worker(morning, [None, Some(1.3), Some(1.0), None]),      // busy
                worker(evening, [Some(1.0), Some(1.3), Some(1.0), None]), // not there yet
            ],
            places: vec![None, None, Some(1), Some(4)],
            usual_work: vec![0.0; 4],
            carts: None,
            mechanics: vec![morning],
            open_minutes: 960,
            paint_step: 1,
            paint_change_minutes: 8,
            score: ScoreRules {
                rush_order_counts: 3,
                late_order_wins: 0.5,
                hours_late_to_win_nothing: 8,
            },
            conversions: None,
            express_parts: None,
            mechanic_stays: None,
            mechanic_called_in: None,
            stock: None,
            reputation: None,
            large_machines: None,
            people_may_wait: false,
            bikes_may_wait_beside: false,
            seasonal: None,
            learned_speeds: None,
            lessons: None,
            money: None,
        };
        Factory::new(numbers).unwrap()
    }

    fn floor() -> Floor {
        let waiting = |step| BikeState::WaitingFor { step };
        // Stopped with 10 minutes left at speed 0.8: that is 8 base minutes.
        let paused = BikeState::Paused {
            step: 1,
            minutes_left: 10,
            worker: Some(1),
            large: None,
        };
        // Bike 2 has the only place before assemble, so bikes 7 and 9 are still on their paint
        // machines. That of bike 9 broke while it was blocked.
        let blocked = |machine, since| BikeState::Blocked {
            machine,
            next_step: 2,
            since,
        };
        // At the saw, for 10 minutes more if all goes as planned: that is 12 base minutes.
        let in_work = BikeState::InWork {
            step: 0,
            speed: 1.2, // of worker 2
            counts_for: 1.0,
            planned_end: NOW + 10,
        };
        let area = |places, taken, blocked| Area {
            places,
            taken,
            blocked,
            beside: vec![],
        };
        let bikes = [
            // model, state, colour, rush, deadline          time left - work left
            (0, waiting(1), BLUE, true, NOW + 100), //              100 - (30 + 40) = 30
            (0, paused, RED, false, 900),           //    yesterday 23:00:   -120 - (8 + 40) = -168
            (1, waiting(2), None, false, 2 * 1440 + 30), // day 3:  930 - 25 = 905
            (0, in_work, RED, false, NOW + 75),     //                 75 - (12 + 30 + 40): late
            (0, waiting(1), BLUE, false, 1440 + 960), //            900 - (30 + 40) = 830
            (0, BikeState::Finished { minute: 800 }, RED, true, 700),
            (1, waiting(0), None, false, NOW + 120), //                120 - (10 + 20 + 5) = 85
            (0, blocked(6, NOW - 5), BLUE, false, NOW + 30), // done at paint: 30 - 40, late too
            (1, waiting(3), None, false, NOW + 100), //             100 - 5 = 95
            (0, blocked(3, 890), BLUE, false, NOW + 200), // done at paint: 200 - 40 = 160
            (1, waiting(0), None, false, NOW + 120), // like bike 6, of the same order
        ];
        let bikes = bikes.into_iter().enumerate().map(
            |(number, (model, state, colour, rush, deadline))| Bike {
                number,
                order: Order {
                    model,
                    release: 0,
                    deadline,
                    colour,
                    rush,
                },
                same_order_before: None,
                has_material_until: 0,
                state,
            },
        );
        let machine = |step, state, colour| Machine {
            step,
            state,
            colour,
            exit_spot: vec![],
            bikes_on_it: 0,
            until: 0,
        };
        let broken = |since, minutes_left| {
            MachineState::Broken(Broken {
                since,
                size: 0,
                part_arrives: since,
                not_before: 0,
                minutes_left,
                mechanic: None,
            })
        };
        Floor {
            now: NOW,
            orders_end: 2 * 1440 + 960,
            closes: 3 * 1440 + 960,
            season: 100,
            reputation: 100.0,
            out_late_this_week: 0,
            bikes: bikes.collect(),
            unfinished: vec![0, 1, 2, 3, 4, 6, 7, 8, 9, 10],
            machines: vec![
                machine(0, MachineState::InWork, None),
                machine(1, MachineState::Free, RED),
                machine(1, MachineState::Free, BLUE),
                machine(1, broken(900, 45), BLUE), // yesterday at 23:00
                machine(2, MachineState::Free, None),
                machine(2, broken(1440 + 30, 90), None),
                machine(1, MachineState::Blocked, BLUE),
                machine(3, MachineState::Free, None),
            ],
            worker_is_busy: vec![false, false, true, true, false],
            works: [vec![true; 5], vec![true; 5]],
            has_left: vec![false; 5],
            is_ill: vec![false; 5],
            practice: vec![],
            mechanic_is_missing: vec![false; 3],
            worker_until: vec![0; 5],
            worked_until: vec![None],
            areas: vec![
                area(None, 0, vec![]),
                area(None, 3, vec![]),
                area(Some(1), 1, vec![9, 7]),
                area(Some(4), 1, vec![]),
            ],
            loading: None,
            may_wait_beside: false,
            carts: vec![],
            stock: vec![],
            lately: Default::default(),
            today: Default::default(),
        }
    }

    fn check<Of>(facts: &[Fact<Of>], option: &Of, expected: &[(&str, f64)]) {
        for (name, value) in expected {
            let fact = facts.iter().find(|fact| fact.name == *name);
            let [seen, ..] = fact.expect(name).of_each(std::slice::from_ref(option));
            assert!((seen - value).abs() < 1e-5, "{name}: {seen}, not {value}");
        }
    }

    #[test]
    fn where_late_bikes_cost_reputation_the_ai_sees_how_this_week_stands_and_what_is_at_stake() {
        let (mut factory, mut floor) = (factory(), floor());
        factory.numbers.reputation = Some(ReputationRules {
            starts_at: 100.0,
            falls_if_all_are_late: 25.0,
            rises_if_none_is_late: 2.0,
            bikes_per_day: 8, // 40 bikes in a usual week
        });
        factory.numbers.money = Some(MoneyNumbers {
            prices: vec![600, 200], // 400 on average
            materials: vec![100, 100],
            rush_order_pays_percent_more: 15,
            late_order_costs_percent: LatePenalty {
                each_day: 5,
                at_most: 50,
            },
            paint_for_a_colour_change: 0,
            energy_for_a_machine_hour: 0,
            repair_parts: vec![0],
            hour_of_work_after_the_shift: 0,
            conversion_of_a_machine: 0,
            each_day: EachDay {
                wages: 0,
                rent: 0,
                wear_of_the_machines: 0,
                insurance_and_office: 0,
            },
        });
        floor.reputation = 92.0;
        floor.out_late_this_week = 1; // one is out already, late
        floor.bikes[6].order.deadline = 7 * 1440; // next week

        // Due this week and not out: 9 bikes, of which only bike 1 is past its deadline.
        let week = [
            ("reputation lost", 8.0 / 10.0),
            ("bikes of this week that are late already", 2.0 / 40.0 / 0.1),
            (
                "bikes of this week that are still to finish in time",
                8.0 / 40.0 / 0.5,
            ),
        ];
        let at_paint = |floor: &Floor, bike| {
            let moment = Moment::of_jobs(&factory, floor, &[]);
            let trios = possible_jobs(&factory, floor).trios;
            let one = trios.iter().find(|trio| trio.bike == bike).unwrap();
            moment.job(one)
        };
        let rush = at_paint(&floor, 0);
        check(JOB_FACTS_WITH_REPUTATION, &rush, &week);
        let of_the_rush_bike = [
            (
                "share of the highest cost of being late that is reached",
                0.0,
            ),
            ("due this week and not late yet", 1.0),
            ("price, compared with an average bike", 690.0 / 400.0),
        ];
        check(JOB_FACTS_WITH_REPUTATION, &rush, &of_the_rush_bike);

        // Bike 1 is 120 opening minutes late: the first working day has begun, 5 of at most 50%.
        let late = at_paint(&floor, 1);
        let one_day = [
            (
                "share of the highest cost of being late that is reached",
                0.1,
            ),
            ("due this week and not late yet", 0.0),
            ("price, compared with an average bike", 600.0 / 400.0),
        ];
        check(JOB_FACTS_WITH_REPUTATION, &late, &one_day);
        // A week later it is 120 + 5 x 960 minutes late: 6 days. The hours say nothing new after 8.
        floor.now += 5 * 1440; // a week has five days
        let later = at_paint(&floor, 1);
        check(JOB_FACTS, &later, &[("time past the deadline", 2.0)]);
        let six_days = [(
            "share of the highest cost of being late that is reached",
            0.6,
        )];
        check(JOB_FACTS_WITH_REPUTATION, &later, &six_days);
    }

    #[test]
    fn what_the_ai_sees_of_a_job_is_what_can_be_counted_on_the_floor() {
        let (factory, floor) = (factory(), floor());
        let moment = Moment::of_jobs(&factory, &floor, &[]);
        let trios = possible_jobs(&factory, &floor).trios;
        let job = |bike, worker, machine| {
            let is_it =
                |trio: &&Trio| (trio.bike, trio.worker, trio.machine) == (bike, worker, machine);
            moment.job(trios.iter().find(is_it).unwrap())
        };
        // The same for both jobs at paint.
        let floor_facts = [
            // (30 + 8 + 30) minutes on 4 machines
            ("work waiting at this step", 68.0 / 4.0 / 60.0),
            // 3 points x exp(-30 / 1920), 1 point too late, and 1 point x exp(-830 / 1920)
            (
                "pressing work at this step",
                (3.0 * 0.984496 + 1.0 + 0.649020) / 4.0 / 3.0,
            ),
            ("free workers at this step", 2.0 / 4.0),
            ("free machines at this step", 2.0 / 3.0),
            ("work waiting at the next step", 20.0 / 2.0 / 60.0),
            ("free machines at the next step", 1.0 / 3.0),
            (
                "share of broken machines at the next step, less if nearly repaired",
                0.5,
            ),
            // 70 + 48 + 25 + 82 + 70 + 70 + 40 + 5 + 40: with the rest of the job at cut, and with all
            // that the blocked bikes still need
            ("all the work in the factory", 450.0 / 60000.0),
            ("late bikes in the factory", 3.0 / 30.0),
            ("time left in the shift", 420.0 / 480.0),
            // Bike 2 has the only place before assemble. Paint has no limit.
            ("share of free places before the next step", 0.0),
            ("no free place before the next step", 1.0),
            ("blocked machines that wait for the place of this bike", 0.0),
            ("share of places taken before this step", 0.0),
        ];

        // The slow worker paints the blue rush bike on the red machine.
        let rush = job(0, 1, 1);
        check(JOB_FACTS, &rush, &floor_facts);
        check(
            JOB_FACTS,
            &rush,
            &[
                ("time to spare after work and ways", 30.0 / 4800.0),
                (
                    "time to spare, compared with the work left",
                    30.0 / 75.0 / 100.0,
                ),
                ("too late already", 0.0),
                ("time past the deadline", 0.0),
                ("rush order", 1.0),
                ("work left", 70.0 / 60.0),
                ("steps left", 2.0 / 5.0),
                ("length of this job", 38.0 / 10.0), // 30 / 0.8 = 37.5
                ("half done, its machine broke", 0.0),
                // 3 points in 38 + 8 minutes, x exp(-30 / 1920)
                (
                    "points won per minute, more if pressing",
                    3.0 / 46.0 * 0.984496 / 0.2,
                ),
                ("speed at this step", 0.8),
                ("number of steps the worker knows", 2.0 / 3.0),
                ("slower than the best free worker", 0.2), // the 1.3 are busy or not there
                ("work waiting at the worker's other steps", 0.0), // cut has no free machine
                ("colour change needed", 1.0),
                ("bikes waiting for the new colour", 2.0 / 5.0),
                ("bikes waiting for the colour that is lost", 1.0 / 5.0),
                // One is free and one is blocked. The third is broken.
                ("machines already in the new colour", 2.0),
                // Bikes 1 and 3 are red, and 4 is blue. Bikes 7 and 9 are painted, 2 has no colour.
                (
                    "share of its colour among the other bikes on their way to Paint",
                    1.0 / 3.0,
                ),
            ],
        );

        // The other one finishes the stopped red bike on the red machine, a day after its start.
        let stopped = job(1, 0, 1);
        check(JOB_FACTS, &stopped, &floor_facts);
        check(
            JOB_FACTS,
            &stopped,
            &[
                ("time to spare after work and ways", -168.0 / 4800.0),
                (
                    "time to spare, compared with the work left",
                    -168.0 / 53.0 / 100.0,
                ),
                ("too late already", 1.0),
                ("time past the deadline", 120.0 / 240.0), // the night doesn't count
                ("rush order", 0.0),
                ("work left", 48.0 / 60.0),
                ("steps left", 2.0 / 5.0),
                ("length of this job", 8.0 / 10.0),
                ("half done, its machine broke", 1.0),
                ("points won per minute, more if pressing", 1.0 / 8.0 / 0.2),
                ("speed at this step", 1.0),
                ("number of steps the worker knows", 3.0 / 3.0),
                ("slower than the best free worker", 0.0),
                // The larger of 10 minutes per machine at assemble and 5 at test
                ("work waiting at the worker's other steps", 10.0 / 30.0),
                ("colour change needed", 0.0),
                ("bikes waiting for the new colour", 1.0 / 5.0),
                ("bikes waiting for the colour that is lost", 0.0),
                ("machines already in the new colour", 0.0),
            ],
        );

        // Bike 2, and bikes 7 and 9 wait for its place. One of the 4 places before test is taken.
        check(
            JOB_FACTS,
            &job(2, 0, 4),
            &[
                ("share of free places before the next step", 0.75),
                ("no free place before the next step", 0.0),
                (
                    "blocked machines that wait for the place of this bike",
                    2.0 / 3.0,
                ),
                ("share of places taken before this step", 1.0),
            ],
        );

        // The last step of a bike: nothing comes next.
        check(
            JOB_FACTS,
            &job(8, 0, 7),
            &[
                ("time to spare after work and ways", 95.0 / 4800.0),
                ("work left", 5.0 / 60.0),
                ("steps left", 1.0 / 5.0),
                ("work waiting at this step", 5.0 / 60.0),
                ("free workers at this step", 1.0 / 4.0),
                ("free machines at this step", 1.0 / 3.0),
                ("work waiting at the next step", 0.0),
                ("free machines at the next step", 0.0),
                (
                    "share of broken machines at the next step, less if nearly repaired",
                    0.0,
                ),
                // The larger of 10 at assemble, and at paint 17 for each of 2 free workers
                ("work waiting at the worker's other steps", 10.0 / 30.0),
                ("bikes waiting for the new colour", 0.0),
                ("share of free places before the next step", 1.0),
                ("no free place before the next step", 0.0),
                ("share of places taken before this step", 0.25),
            ],
        );
    }

    /// What many jobs share is worked out once, equal bikes are counted together, and some things are only
    /// worked out for the steps that somebody asks about. That saves time, and may never change a number, not
    /// even its last digit: that can change a choice.
    #[test]
    fn a_job_looks_the_same_to_the_ai_as_if_everything_were_worked_out_for_it_alone() {
        let (factory, mut floor) = with_stock();
        let mut numbers = factory.numbers;
        // The free red booth, and two large tunnels: one instead of the free blue booth.
        let tunnel = |it| LargeNumbers { bikes: 20, ..it };
        let two = tunnels(None).into_iter().skip(1).step_by(2);
        numbers.large_machines = Some(two.map(tunnel).collect());
        numbers.reputation = Some(ReputationRules {
            starts_at: 100.0,
            falls_if_all_are_late: 25.0,
            rises_if_none_is_late: 2.0,
            bikes_per_day: 8,
        });
        let factory = Factory::new(numbers).unwrap();
        for _ in 0..7 {
            // One more of the same order as bike 4, which waits too.
            let place = floor.bikes.len();
            let mut bike = floor.bikes[4].clone();
            bike.same_order_before = Some(if place == 11 { 4 } else { place - 1 });
            floor.bikes.push(bike);
            floor.unfinished.push(place);
        }
        // They look the same but for this: one has its blue paint already, and two others wait for it.
        floor.bikes[13].has_material_until = 2;
        // With enough blue paint for the others, so that no fact about it is at its limit.
        floor.stock[1].there = 400_000;
        floor.stock[1].missing_for = vec![4, 15];

        let trios = possible_jobs(&factory, &floor).trios;
        let mut one_by_one = floor.clone();
        for bike in &mut one_by_one.bikes {
            bike.same_order_before = None; // now nobody can know that they are equal
        }
        // All that the facts about jobs are made from: now, about its material, and about later.
        let of = |floor: &Floor, trios: &[Trio]| {
            let moment = Moment::of_jobs(&factory, floor, trios);
            let (ahead, shelves) = (Ahead::new(&factory, floor, &moment), Shelves::new(&moment));
            let jobs = moment.jobs(trios);
            let lasts: Vec<Lasts> = trios.iter().map(|trio| shelves.lasts(trio)).collect();
            let later: Vec<Later> = trios.iter().map(|trio| ahead.job(trio)).collect();
            (jobs, lasts, later)
        };
        let (jobs, lasts, later) = of(&floor, &trios);
        let bikes: HashSet<usize> = trios.iter().map(|trio| trio.bike).collect();
        assert!(bikes.len() > 1 && trios.len() > bikes.len()); // or there is nothing to share
        for (place, trio) in trios.iter().enumerate() {
            let (job, its_lasts, its_later) = of(&one_by_one, std::slice::from_ref(trio));
            same(JOB_FACTS, &jobs[place], &job[0]);
            same(JOB_FACTS_WITH_LARGE, &jobs[place], &job[0]);
            same(JOB_FACTS_WITH_REPUTATION, &jobs[place], &job[0]);
            same(JOB_FACTS_WITH_STOCK, &lasts[place], &its_lasts[0]);
            same(JOB_LATER_FACTS, &later[place], &its_later[0]);
        }
    }

    fn same<Of>(facts: &[Fact<Of>], option: &Of, alone: &Of) {
        for fact in facts {
            let seen = |option| fact.of_each(std::slice::from_ref(option))[0];
            assert_eq!(seen(option), seen(alone), "{}", fact.name);
        }
    }

    #[test]
    fn ill_people_and_seasonal_people_who_do_not_come_are_in_no_fact() {
        // Worker 0 is free, worker 2 should be done in 10 minutes and worker 3 in hours. Then one of them doesn't come, this
        // week and in the next one (D-073), or is ill (D-070). Both must look as if that person knew
        // nothing: the same jobs, and the same number for each fact about them.
        let seen = |factory: &Factory, floor: &Floor| -> Vec<(Trio, Vec<f64>)> {
            let trios = possible_jobs(factory, floor).trios;
            let moment = Moment::of_jobs(factory, floor, &trios);
            let ahead = Ahead::new(factory, floor, &moment);
            let facts_of = |trio: &Trio| {
                let (now, later) = ([moment.job(trio)], [ahead.job(trio)]);
                let of_now = JOB_FACTS.iter().chain(JOB_FACTS_WITH_LARGE);
                let of_now = of_now.map(|fact| fact.of_each(&now)[0]);
                let of_later = JOB_LATER_FACTS.iter().map(|fact| fact.of_each(&later)[0]);
                (*trio, of_now.chain(of_later).collect())
            };
            trios.iter().map(facts_of).collect()
        };
        let mut floor = floor();
        floor.worker_until = vec![0, 0, NOW + 10, NOW + 300, 0];
        for person in [0, 2] {
            let (mut away, mut knows_nothing) = (floor.clone(), factory().numbers);
            let mut ill = floor.clone();
            ill.is_ill[person] = true;
            away.works = [(); 2].map(|()| (0..5).map(|worker| worker != person).collect());
            knows_nothing.workers[person].speeds = vec![None; 4];
            let knows_nothing = Factory::new(knows_nothing).unwrap();
            let without = seen(&factory(), &away);
            assert!(!without.is_empty());
            assert!(without == seen(&knows_nothing, &floor), "person {person}");
            assert!(without == seen(&factory(), &ill), "person {person}");
            assert!(without != seen(&factory(), &floor), "person {person}");
        }
    }

    #[test]
    fn what_the_ai_sees_of_starting_later_is_what_anybody_could_know_now() {
        // Until 09:10 the saw cuts bike 3, a red one. Worker 2 is at it. Worker 3 is late: he should
        // have been done at 08:55.
        let (mut numbers, mut floor) = (factory().numbers, floor());
        (floor.machines[0].until, floor.worker_until) =
            (NOW + 10, vec![0, 0, NOW + 10, NOW - 5, 0]);
        let factory = Factory::new(numbers).unwrap();
        let later = |factory: &Factory, floor: &Floor, bike, worker, machine| {
            let trios = possible_jobs(factory, floor).trios;
            let is_it =
                |trio: &&Trio| (trio.bike, trio.worker, trio.machine) == (bike, worker, machine);
            let moment = Moment::of_jobs(factory, floor, &[]);
            Ahead::new(factory, floor, &moment).job(trios.iter().find(is_it).unwrap())
        };
        // Blue on the red machine. The blue one is free now, and the red bike comes in 10 minutes.
        // Workers 2 and 3 paint at 1.3, and he at 0.8.
        let rush = later(&factory, &floor, 0, 1, 1);
        let at_an_ordinary_machine = [
            ("later: empty share of the machine", 0.0),
            ("later: share of it that bikes on their way can fill", 0.0),
            ("later: time until the first of them comes", 2.0), // two hours or more: never
            ("later: always 1", 1.0),
        ];
        check(JOB_LATER_FACTS, &rush, &at_an_ordinary_machine);
        check(
            JOB_LATER_FACTS,
            &rush,
            &[
                ("later: time to spare after work and ways", 30.0 / 4800.0),
                ("later: length of the job", 38.0 / 10.0),
                ("later: work waiting at its step", 68.0 / 4.0 / 60.0),
                ("later: length of its colour change", 8.0 / 10.0),
                (
                    "later: time until another machine in its colour is free",
                    0.0,
                ),
                (
                    "later: time until a bike comes in the colour that is lost",
                    10.0 / 60.0,
                ),
                (
                    "later: how much faster somebody is who is free within the hour",
                    0.5,
                ),
                // Bike 3 has 75 - (30 + 40) minutes to spare then: x exp(-5 / 1920)
                (
                    "later: pressing bikes that come within the hour",
                    0.997399 / 3.0,
                ),
                (
                    "later: people that another large machine lacks which the worker knows",
                    0.0,
                ),
                ("later: time until that machine could start", 2.0),
                (
                    "later: share of it that the bikes fill which wait there",
                    0.0,
                ),
            ],
        );
        // Without the free blue machine: another one is blocked, and nobody knows until when. The third is
        // broken, and the mechanic needs 45 minutes for it.
        floor.machines[2].colour = None;
        let blue = "later: time until another machine in its colour is free";
        let next = later(&factory, &floor, 0, 1, 1);
        check(JOB_LATER_FACTS, &next, &[(blue, 45.0 / 60.0)]);
        floor.machines[2].colour = BLUE;
        // Red on the red machine: no change, so there is no colour to wait for.
        check(
            JOB_LATER_FACTS,
            &later(&factory, &floor, 1, 0, 1),
            &[
                ("later: length of its colour change", 0.0),
                (
                    "later: time until another machine in its colour is free",
                    2.0,
                ),
                (
                    "later: time until a bike comes in the colour that is lost",
                    2.0,
                ),
            ],
        );

        // Now machine 6 is a tunnel for 4 bikes and 3 people, in work until 09:20. Worker 1 is free,
        // the late one any minute, and worker 2 at 09:10. Worker 0 is free too, but doesn't know Paint
        // any more. Two of the bikes that wait are blue.
        numbers = factory.numbers;
        numbers.workers[0].speeds[1] = None;
        numbers.large_machines = Some(vec![LargeNumbers {
            people: 3,
            ..tunnels(None).pop().unwrap()
        }]);
        let factory = Factory::new(numbers).unwrap();
        floor.machines[6].state = MachineState::InWork;
        floor.machines[6].until = NOW + 20;
        check(
            JOB_LATER_FACTS,
            &later(&factory, &floor, 0, 1, 1),
            &[
                (
                    "later: people that another large machine lacks which the worker knows",
                    2.0 / 4.0,
                ),
                ("later: time until that machine could start", 20.0 / 60.0),
                (
                    "later: share of it that the bikes fill which wait there",
                    2.0 / 4.0,
                ),
            ],
        );
        // A second tunnel of the same kind, free while the first one is busy: it starts as soon as the third
        // person is free, at 09:10.
        let tunnel = |it| LargeNumbers { people: 3, ..it };
        let two = tunnels(None).into_iter().skip(1).step_by(2);
        let mut numbers = self::factory().numbers;
        numbers.workers[0].speeds[1] = None;
        numbers.large_machines = Some(two.map(tunnel).collect());
        let (two_tunnels, mut both) = (Factory::new(numbers).unwrap(), floor.clone());
        (both.machines[2].state, both.machines[2].until) = (MachineState::InWork, NOW + 30);
        both.machines[6].state = MachineState::Free;
        check(
            JOB_LATER_FACTS,
            &later(&two_tunnels, &both, 0, 1, 1),
            &[("later: time until that machine could start", 10.0 / 60.0)],
        );
        // If there is no paint for one of the two, only the other can go in.
        floor.stock = vec![InStock {
            there: 0,
            on_the_way: vec![],
            missing_for: vec![4],
        }];
        let fill = "later: share of it that the bikes fill which wait there";
        let next = later(&factory, &floor, 0, 1, 1);
        check(JOB_LATER_FACTS, &next, &[(fill, 1.0 / 4.0)]);
        floor.stock = vec![];
        // The saw paints too, 4 bikes in one go. The two blue ones that wait for paint can go in together. A
        // blue one that has to be sawn first can't, and neither can two with a colour on paper only: their
        // model is never painted.
        let mut numbers = self::factory().numbers;
        numbers.large_machines = Some(vec![LargeNumbers {
            machine: 0,
            also: vec![1],
            in_one_go: true,
            ..tunnels(None).pop().unwrap()
        }]);
        let mut more = floor.clone();
        (more.bikes[6].order.colour, more.bikes[10].order.colour) = (BLUE, BLUE);
        more.bikes.push(Bike {
            state: BikeState::WaitingFor { step: 0 },
            ..more.bikes[4].clone()
        });
        more.unfinished.push(11);
        let next = later(&Factory::new(numbers).unwrap(), &more, 0, 1, 1);
        check(JOB_LATER_FACTS, &next, &[(fill, 2.0 / 4.0)]);
        // It is free, and so is everybody: nobody faster comes later. For the red bike 1 there is room
        // for 3 more. Bike 3 is red and at the saw, bikes 0 and 4 are blue.
        (floor.machines[6].state, floor.machines[6].colour) = (MachineState::Free, RED);
        floor.worker_is_busy = vec![false; 5];
        check(
            JOB_LATER_FACTS,
            &later(&factory, &floor, 1, 1, 6),
            &[
                (
                    "later: how much faster somebody is who is free within the hour",
                    0.0,
                ),
                ("later: empty share of the machine", 3.0 / 4.0),
                (
                    "later: share of it that bikes on their way can fill",
                    1.0 / 4.0,
                ),
                ("later: time until the first of them comes", 10.0 / 60.0),
                ("later: time until that machine could start", 2.0), // it is this one
            ],
        );

        // The mechanic goes home at 16:00, in 420 minutes. Of a repair of 450 minutes 30 are too many.
        // The part for the machine at assemble comes in an hour. Paint has 98 base minutes to come.
        let broken = |floor: &mut Floor, machine: usize, minutes: u64, part: u64| {
            if let MachineState::Broken(broken) = &mut floor.machines[machine].state {
                (broken.minutes_left, broken.part_arrives) = (minutes, part);
            }
        };
        broken(&mut floor, 3, 450, NOW);
        broken(&mut floor, 5, 90, NOW + 60);
        let factory = self::factory();
        let repairs = possible_repairs(&factory, &floor);
        let moment = Moment::of_jobs(&factory, &floor, &[]);
        check(
            REPAIR_LATER_FACTS,
            &repair_later(&factory, &floor, &moment, &repairs[0]),
            &[
                ("repair later: length of the repair", 3.0), // six hours or more
                (
                    "repair later: part of it that is too long for the shift",
                    30.0 / 120.0,
                ),
                (
                    "repair later: all the work still to come at its step",
                    98.0 / 4.0 / 1920.0,
                ),
                (
                    "repair later: time until the part of another machine is there",
                    60.0 / 240.0,
                ),
                (
                    "repair later: all the work still to come at the step of that one",
                    300.0 / 2.0 / 1920.0,
                ),
                ("repair later: always 1", 1.0),
            ],
        );
        broken(&mut floor, 5, 90, NOW); // its part is there too
        let moment = Moment::of_jobs(&factory, &floor, &[]);
        check(
            REPAIR_LATER_FACTS,
            &repair_later(&factory, &floor, &moment, &repairs[0]),
            &[(
                "repair later: time until the part of another machine is there",
                2.0,
            )],
        );
    }

    /// The 4 machines at paint are tunnels here, each for 4 bikes, with 2 people, in 12 minutes: a bike
    /// is in one for 12 minutes, and takes 3 of its time.
    fn tunnels(minutes: Option<f64>) -> Vec<LargeNumbers> {
        let tunnel = |machine| LargeNumbers {
            machine,
            also: vec![],
            in_one_go: false,
            bikes: 4,
            people: 2,
            minutes,
            paint_change_minutes: None,
        };
        [1, 2, 3, 6].map(tunnel).into()
    }

    #[test]
    fn what_the_ai_sees_of_a_large_machine_is_what_can_be_counted_there() {
        let mut numbers = factory().numbers;
        numbers.large_machines = Some(tunnels(Some(12.0)));
        let factory = Factory::new(numbers).unwrap();
        let mut floor = floor();
        let jobs = possible_jobs(&factory, &floor).trios;
        let find = |bike| {
            jobs.iter()
                .find(|trio| (trio.bike, trio.worker) == (bike, 1))
        };
        let first = *find(0).unwrap(); // the blue rush bike, on the red machine
        let job = Moment::of_jobs(&factory, &floor, &[]).job(&first);
        check(
            JOB_FACTS_WITH_LARGE,
            &job,
            &[
                ("bikes that can be on the machine together", 2.0 / 10.0), // 0 and 4 are blue
                ("share of the machine that they fill", 0.5),
                ("people that the job needs", 2.0 / 4.0),
                ("steps of the bike that the job does", 1.0 / 2.0),
            ],
        );
        check(
            JOB_FACTS,
            &job,
            &[
                ("time to spare after work and ways", 48.0 / 4800.0), // 100 - (12 + 40)
                ("length of this job", 15.0 / 10.0),                  // 12 / 0.8
                // 30 + 8 + 30 base minutes. A tunnel does 4 x 30 of them in 12 minutes, like 10 booths.
                ("work waiting at this step", 68.0 / 40.0 / 60.0),
                // The 450 of above, but paint takes 12 minutes and not 30, for the same 8 / 30 of the
                // stopped bike and for 3 others.
                (
                    "all the work in the factory",
                    (450.0 - 18.0 * 3.0 - 4.8) / 60000.0,
                ),
                // Two bikes, 3 points each, in 15 + 8 minutes, x exp(-48 / 1920)
                (
                    "points won per minute, more if pressing",
                    3.0 * 2.0 / 23.0 * 0.975310 / 0.2,
                ),
            ],
        );

        // The stopped bike needs 8 / 30 of 12 minutes here: 3.2, and 4 for a worker of speed 0.8.
        let stopped = Moment::of_jobs(&factory, &floor, &[]).job(find(1).unwrap());
        check(
            JOB_FACTS,
            &stopped,
            &[
                ("work left", 43.2 / 60.0),
                ("length of this job", 4.0 / 10.0),
                ("half done, its machine broke", 1.0),
            ],
        );
        // All 4 bikes that still need paint, for the 10 booths of each tunnel.
        let repairs = possible_repairs(&factory, &floor);
        check(
            REPAIR_FACTS,
            &Moment::of_jobs(&factory, &floor, &[]).repair(&repairs[0]),
            &[(
                "all the work still to come at its step",
                98.0 / 40.0 / 1920.0,
            )],
        );

        // Both people are there. Bike 4 is the only other blue one.
        let mut loading = Loading {
            trio: first,
            helpers: vec![],
            learner: None,
            others: vec![],
            used: vec![],
        };
        floor.worker_is_busy[1] = true;
        let people = possible_additions(&factory, &floor, &loading).trios;
        assert_eq!((people.len(), people[0].worker), (1, 0));
        loading.helpers.push(0);
        floor.worker_is_busy[0] = true;
        let next = possible_additions(&factory, &floor, &loading).trios;
        assert_eq!((next.len(), next[0].bike), (1, 4));
        let before_the_next_step = |places| {
            let mut floor = floor.clone();
            floor.areas[2].places = Some(places);
            NextBike::all(&factory, &floor, &next, &loading).remove(0)
        };
        let full = "goes in too: no free place before its next step, after those that are in";
        check(
            NEXT_BIKE_FACTS,
            &before_the_next_step(2),
            &[
                (
                    "goes in too: time to spare after work and ways",
                    848.0 / 4800.0, // 900 - (12 + 40)
                ),
                ("goes in too: too late already", 0.0),
                ("goes in too: rush order", 0.0),
                ("goes in too: how much longer the job takes", 0.0),
                ("goes in too: share of the machine that is full", 0.25),
                ("goes in too: free machines at this step", 2.0 / 3.0),
                (full, 1.0), // one is free, and bike 0 gets it
                ("goes in too: always 1", 1.0),
            ],
        );
        check(NEXT_BIKE_FACTS, &before_the_next_step(3), &[(full, 0.0)]);

        // Without minutes of their own, the bike that takes the longest counts: 40 / 0.8 instead of
        // 30 / 0.8. And a machine that cuts and paints in one go does 2 steps of bike 6.
        let mut numbers = factory.numbers;
        numbers.base_minutes[1][1] = Some(40.0);
        let mut large = tunnels(None);
        large.push(LargeNumbers {
            machine: 0,
            also: vec![1],
            in_one_go: true,
            bikes: 1,
            people: 1,
            minutes: None,
            paint_change_minutes: None,
        });
        numbers.large_machines = Some(large);
        let factory = Factory::new(numbers).unwrap();
        floor.machines[0].state = MachineState::Free;
        floor.worker_is_busy = vec![false; 5];
        floor.bikes[4].order.model = 1;
        floor.bikes[4].order.rush = true;
        floor.bikes[4].order.deadline = NOW;
        loading.trio.planned_minutes = 38;
        let next = possible_additions(&factory, &floor, &loading).trios;
        let moment = Moment::of_jobs(&factory, &floor, &[]);
        check(
            NEXT_BIKE_FACTS,
            &NextBike::all(&factory, &floor, &next, &loading)[0],
            &[
                ("goes in too: too late already", 1.0),
                ("goes in too: rush order", 1.0),
                ("goes in too: how much longer the job takes", 12.0 / 10.0),
            ],
        );
        let both = possible_jobs(&factory, &floor).trios;
        let both = both.iter().find(|trio| trio.bike == 6).unwrap();
        check(
            JOB_FACTS_WITH_LARGE,
            &moment.job(both),
            &[
                ("bikes that can be on the machine together", 1.0 / 10.0),
                ("steps of the bike that the job does", 2.0 / 2.0),
            ],
        );
    }

    /// What is chosen at the first step decides which colours will come to Paint together.
    #[test]
    fn before_paint_the_ai_sees_how_many_others_on_their_way_have_the_same_colour() {
        let (factory, mut floor) = (factory(), floor());
        floor.machines[0].state = MachineState::Free; // the saw
        // On their way to Paint: a red one that waits, with a stop. Two blue ones, of which one has
        // just left the saw. None of the finished, the painted and those on paper counts.
        floor.bikes[3].state = BikeState::Blocked {
            machine: 0,
            next_step: 1,
            since: NOW,
        };
        floor.bikes[3].order.colour = BLUE;
        floor.bikes[4].state = BikeState::WaitingFor { step: 0 }; // blue, on paper
        for colour in [RED, BLUE, None] {
            let mut bike = floor.bikes[6].clone(); // on paper
            (bike.number, bike.order.colour) = (floor.bikes.len(), colour);
            floor.unfinished.push(bike.number);
            floor.bikes.push(bike);
        }
        let share_of = |floor: &Floor, bike| {
            let moment = Moment::of_jobs(&factory, floor, &[]);
            let trios = possible_jobs(&factory, floor).trios;
            moment.job(trios.iter().find(|trio| trio.bike == bike).unwrap())
        };
        let name = "share of its colour among the other bikes on their way to Paint";
        for (bike, share) in [(11, 1.0 / 3.0), (12, 2.0 / 3.0), (13, 0.0)] {
            check(JOB_FACTS, &share_of(&floor, bike), &[(name, share)]);
        }
        // Once a bike is painted, its colour changes nothing any more.
        check(JOB_FACTS, &share_of(&floor, 8), &[(name, 0.0)]);
        floor.bikes[8].order.colour = BLUE;
        check(JOB_FACTS, &share_of(&floor, 8), &[(name, 0.0)]);
    }

    #[test]
    fn what_the_ai_sees_of_a_repair_is_what_can_be_counted_on_the_floor() {
        let (factory, floor) = (factory(), floor());
        let moment = Moment::of_jobs(&factory, &floor, &[]);
        let repairs = possible_repairs(&factory, &floor);
        assert_eq!(repairs.len(), 2);
        check(
            REPAIR_FACTS,
            &moment.repair(&repairs[0]), // paint
            &[
                ("length of the repair", 45.0 / 120.0),
                ("time since it broke", 120.0 / 960.0), // the night doesn't count
                ("work waiting at its step", 68.0 / 4.0 / 60.0),
                (
                    "pressing work at its step",
                    (3.0 * 0.984496 + 1.0 + 0.649020) / 4.0 / 3.0,
                ),
                // The 68 that wait, and 30 for the bike that is being cut.
                (
                    "all the work still to come at its step",
                    98.0 / 4.0 / 1920.0,
                ),
                ("share of free machines at its step", 2.0 / 4.0),
                (
                    "share of broken machines at its step, less if nearly repaired",
                    1.0 / 4.0,
                ),
                (
                    "blocked machines that wait for a place before its step",
                    0.0,
                ),
            ],
        );
        check(
            REPAIR_FACTS,
            &moment.repair(&repairs[1]), // assemble
            &[
                ("length of the repair", 90.0 / 120.0),
                ("time since it broke", 30.0 / 960.0),
                // 20 that wait, 6 x 40, and 2 x 20 for the bikes that are not cut yet
                (
                    "all the work still to come at its step",
                    300.0 / 2.0 / 1920.0,
                ),
                (
                    "share of broken machines at its step, less if nearly repaired",
                    0.5,
                ),
                (
                    "blocked machines that wait for a place before its step",
                    2.0 / 3.0,
                ),
            ],
        );

        // If it was converted, what counts is the step of now: 5 minutes wait for a test, and all the
        // work still to come there is 5 + 3 x 5. So it is one of 2 machines, and the other is free.
        let mut converted = floor.clone();
        converted.machines[5].step = 3;
        check(
            REPAIR_FACTS,
            &Moment::of_jobs(&factory, &converted, &[]).repair(&repairs[1]),
            &[
                ("work waiting at its step", 5.0 / 2.0 / 60.0),
                (
                    "all the work still to come at its step",
                    20.0 / 2.0 / 1920.0,
                ),
                ("share of free machines at its step", 0.5),
                (
                    "share of broken machines at its step, less if nearly repaired",
                    0.5,
                ),
                (
                    "blocked machines that wait for a place before its step",
                    0.0,
                ),
            ],
        );
    }

    /// Of the 90 minutes at an assemble machine, a mechanic has done 60.
    fn floor_with_a_repair_going_on() -> Floor {
        let mut floor = floor();
        if let MachineState::Broken(broken) = &mut floor.machines[5].state {
            broken.mechanic = Some(MechanicAtWork {
                mechanic: 0,
                since: NOW - 60,
                until_done: false,
            });
        }
        floor
    }

    #[test]
    fn a_machine_that_is_nearly_repaired_hardly_counts_as_broken() {
        let (mut numbers, floor) = (factory().numbers, floor_with_a_repair_going_on());
        numbers.mechanics = vec![numbers.mechanics[0]; 2];
        let factory = Factory::new(numbers).unwrap();
        let moment = Moment::of_jobs(&factory, &floor, &[]);
        // Of the 2 machines at assemble one is out, but only for 30 minutes more: half of it.
        let trios = possible_jobs(&factory, &floor).trios;
        let from_paint = trios.iter().find(|trio| trio.step == 1).unwrap();
        let next = "share of broken machines at the next step, less if nearly repaired";
        check(JOB_FACTS, &moment.job(from_paint), &[(next, 0.5 / 2.0)]);
        // The one at paint waits for a mechanic, so nobody knows when it is back.
        let repairs = possible_repairs(&factory, &floor);
        let here = "share of broken machines at its step, less if nearly repaired";
        check(
            REPAIR_FACTS,
            &moment.repair(&repairs[0]),
            &[(here, 1.0 / 4.0)],
        );
    }

    #[test]
    fn a_repair_counts_until_it_is_done_as_far_as_anybody_knows_and_the_night_does_not() {
        let mut numbers = factory().numbers;
        let (evening, morning) = (0, 1);
        numbers.mechanics = vec![numbers.workers[4].shift, numbers.workers[0].shift];
        numbers.mechanic_stays = Some(StayRules {
            at_most_minutes: 240,
            price_of_an_hour: 54_00,
        });
        let factory = Factory::new(numbers).unwrap();
        let check_repair = |now, minutes_left, at_work, share| {
            let mut floor = floor();
            floor.now = now;
            floor.worked_until = vec![None, None];
            if let MachineState::Broken(broken) = &mut floor.machines[5].state {
                (broken.minutes_left, broken.mechanic) = (minutes_left, Some(at_work));
            }
            let trios = possible_jobs(&factory, &floor).trios;
            let from_paint = trios.iter().find(|trio| trio.step == 1).unwrap();
            let next = "share of broken machines at the next step, less if nearly repaired";
            let job = Moment::of_jobs(&factory, &floor, &[]).job(from_paint);
            check(JOB_FACTS, &job, &[(next, share)]);
        };
        // At 23:50 there are 40 minutes to go at one of the 2 assemble machines. Nobody knows yet
        // that he will stay. If not, the next one does the last 30 from 08:00 on: it is out for 40.
        let late = 1440 + 950;
        let at_work = MechanicAtWork {
            mechanic: evening,
            since: late,
            until_done: false,
        };
        check_repair(late, 40, at_work, 40.0 / 60.0 / 2.0);

        // At 18:00 the one of the morning was called in and comes at 18:10, for 20 minutes: it is out for 30.
        let now = 1440 + 600;
        let on_the_way = MechanicAtWork {
            mechanic: morning,
            since: now + 10,
            until_done: true,
        };
        check_repair(now, 20, on_the_way, 30.0 / 60.0 / 2.0);
    }

    #[test]
    fn what_the_ai_sees_of_a_conversion_is_what_can_be_counted_on_the_floor() {
        let (mut numbers, mut floor) = (factory().numbers, floor_with_a_repair_going_on());
        numbers.mechanics = vec![numbers.mechanics[0]; 3];
        numbers.machine_steps.push(2); // one more to assemble, with a job
        numbers.conversions = Some(ConversionRules {
            families: vec![vec![0, 2, 3]],
            minutes: 60,
            missed_after_minutes: 60,
        });
        let factory = Factory::new(numbers).unwrap();
        // The only machine for tests will be one for assemble in 10 minutes. So tests miss a machine.
        let conversion = Conversion {
            mechanic: 1,
            machine: 7,
            from: 3,
            to: 2,
        };
        floor.machines[7].step = 2;
        floor.machines[7].state = MachineState::Converting {
            conversion,
            until: NOW + 10,
        };
        let mut with_a_job = floor.machines[4].clone();
        with_a_job.state = MachineState::InWork;
        floor.machines.push(with_a_job);
        floor.machines[2].state = floor.machines[3].state.clone(); // two broken ones at paint
        let becomes_a_test_bench = |floor: &Floor, machine: usize| {
            let possible = possible_conversions(&factory, floor);
            let is_it = |one: &&Conversion| (one.machine, one.to) == (machine, 3);
            let this = *possible.iter().find(is_it).unwrap();
            Exchange::all(&factory, floor, &[this]).remove(0)
        };
        // Of the family only machine 4 is free, and of the mechanics the third one. It is offered
        // to both other steps, also to the one that misses nothing.
        let offered = possible_conversions(&factory, &floor);
        let from_to: Vec<_> = offered.iter().map(|c| (c.mechanic, c.from, c.to)).collect();
        assert_eq!(from_to, [(2, 2, 0), (2, 2, 3)]);

        // Work ahead: 300 minutes at assemble and 20 at test. Without any machine,
        // test counts as a quarter of one. Machine 4 would leave assemble with the one that has a job,
        // the one that is ready in 10 minutes and the one that is repaired in 30.
        check(
            CONVERSION_FACTS,
            &becomes_a_test_bench(&floor, 4),
            &[
                ("how busy the new step is for a day", 20.0 / 240.0 / 4.0),
                ("how busy the new step is for a week", 20.0 / 1200.0),
                (
                    "how busy the new step is with the machine for a day",
                    20.0 / 900.0 / 4.0,
                ),
                (
                    "how busy the new step is with the machine for a week",
                    20.0 / 4740.0,
                ),
                (
                    "how busy the old step is without the machine for a day",
                    300.0 / (960.0 + 950.0 + 930.0) / 4.0,
                ),
                (
                    "how busy the old step is without the machine for a week",
                    300.0 / (4800.0 + 4790.0 + 4770.0),
                ),
                (
                    "blocked machines that wait for a place before the new step",
                    0.0,
                ),
                ("share of places taken before the new step", 0.25),
                ("the machine goes back to its own step", 0.0),
                ("a conversion: always 1", 1.0),
                (
                    "broken machines that the mechanic could repair instead",
                    2.0 / 2.0, // those at paint
                ),
                ("another machine that works stays at the old step", 1.0),
            ],
        );

        // Without that one no other machine is sure to stay: the conversion of machine 7 can still
        // fail. And one of the two at paint works again.
        let last = floor.machines.pop().unwrap();
        floor.machines[3].state = MachineState::Free;
        let repairs = "broken machines that the mechanic could repair instead";
        let stays = "another machine that works stays at the old step";
        let differs = [(repairs, 1.0 / 2.0), (stays, 0.0)];
        check(CONVERSION_FACTS, &becomes_a_test_bench(&floor, 4), &differs);
        floor.machines.push(last);

        // Then machine 7 is ready: the one that was converted can go back.
        floor.machines[7].state = MachineState::Free;
        let goes_back = ("the machine goes back to its own step", 1.0);
        check(
            CONVERSION_FACTS,
            &becomes_a_test_bench(&floor, 7),
            &[goes_back],
        );
    }

    /// Machine 4 can assemble 2 bikes at once here, or test 2.
    #[test]
    fn a_large_machine_works_like_several_ordinary_ones_and_only_those_can_be_converted() {
        let (mut numbers, mut floor) = (factory().numbers, floor());
        let two_at_once = |machine, also| LargeNumbers {
            machine,
            also,
            in_one_go: false,
            bikes: 2,
            people: 1,
            minutes: None,
            paint_change_minutes: None,
        };
        numbers.large_machines = Some(vec![two_at_once(4, vec![3])]);
        numbers.usual_work = vec![0.0, 0.0, 961.0, 0.0];
        numbers.express_parts = Some(ExpressRules {
            minutes: 360,
            price: 150_000,
        });
        numbers.conversions = Some(ConversionRules {
            families: vec![vec![0, 2, 3]],
            minutes: 60,
            missed_after_minutes: 60,
        });
        floor.machines[5].state = breaks_now(NOW + 26 * 60, 90, None);
        let factory = Factory::new(numbers).unwrap();
        // The other assemble machine breaks. This one does 2 x 960 minutes of the work in a day.
        let sooner = |factory: &Factory| {
            let part = possible_express_part(factory, &floor, 5).unwrap();
            Sooner::new(factory, &floor, &Help::Express(part))
        };
        let can_be_converted = "another machine can be converted to its step";
        let expected = [
            (
                "how busy its step is without it for a day",
                300.0 / 1920.0 / 4.0,
            ),
            (
                "how busy a usual day keeps the other machines of its step",
                961.0 / 1920.0,
            ),
            (can_be_converted, 1.0),
        ];
        check(SOONER_FACTS, &sooner(&factory), &expected);

        // The test bench can become a saw or an assemble machine: tests keep the large one. That one is
        // free too, but stays what it is.
        let offered = possible_conversions(&factory, &floor);
        let from_to: Vec<_> = offered.iter().map(|c| (c.machine, c.from, c.to)).collect();
        assert_eq!(from_to, [(7, 3, 0), (7, 3, 2)]);
        let expected = [
            ("another machine that works stays at the old step", 1.0),
            (
                "how busy the old step is without the machine for a day",
                20.0 / 1920.0 / 4.0,
            ),
        ];
        let becomes_a_saw = &Exchange::all(&factory, &floor, &offered)[0];
        check(CONVERSION_FACTS, becomes_a_saw, &expected);

        // If the saw and the test bench are large ones too, nothing can become an assemble machine.
        let mut numbers = factory.numbers;
        let large = [(4, vec![3]), (0, vec![]), (7, vec![])];
        numbers.large_machines = Some(large.map(|(place, also)| two_at_once(place, also)).into());
        let factory = Factory::new(numbers).unwrap();
        assert!(possible_conversions(&factory, &floor).is_empty());
        check(SOONER_FACTS, &sooner(&factory), &[(can_be_converted, 0.0)]);
    }

    #[test]
    fn what_the_ai_sees_of_an_express_part_is_what_can_be_counted_on_the_floor() {
        let (mut numbers, mut floor) = (factory().numbers, floor());
        numbers.express_parts = Some(ExpressRules {
            minutes: 360,
            price: 1500_00,
        });
        // Without machine 5, the other one at assemble can do 960 of these 961 minutes.
        numbers.usual_work = vec![0.0, 0.0, 961.0, 0.0];
        numbers.conversions = Some(ConversionRules {
            families: vec![vec![0, 3]],
            minutes: 60,
            missed_after_minutes: 60,
        });
        // At assemble it breaks now, at 09:00. The van is there at 15:00, and the usual part the next day
        // at 11:00: that is 9 hours until midnight and 3 in the morning.
        floor.machines[5].state = breaks_now(NOW + 26 * 60, 90, None);
        let factory = Factory::new(numbers).unwrap();
        let part = possible_express_part(&factory, &floor, 5).unwrap();
        assert_eq!((part.arrives, part.instead_of), (NOW + 360, NOW + 1560));
        let by_van = |floor: &Floor| Sooner::new(&factory, floor, &Help::Express(part));
        // 300 minutes of work are ahead of assemble, as for a repair, and machine 4 can do 960 in a day.
        let expected = [
            ("how much sooner the machine works again", 12.0 / 16.0),
            ("what that costs", 1.5),
            (
                "how busy its step is without it for a day",
                300.0 / 960.0 / 4.0,
            ),
            (
                "how busy a usual day keeps the other machines of its step",
                961.0 / 960.0,
            ),
            ("another machine can be converted to its step", 0.0),
            // The one at paint. This one still has no part.
            ("other repairs that wait for a mechanic", 1.0 / 2.0),
            ("sooner for money: always 1", 1.0),
        ];
        assert_eq!(expected.len(), SOONER_FACTS.len());
        check(SOONER_FACTS, &by_van(&floor), &expected);

        // If the usual part comes a day later, the van wins 9 hours and the whole last day with orders, 25
        // in all. More than 16 count as 16.
        let later = ExpressPart {
            instead_of: part.instead_of + 1440,
            ..part
        };
        let sooner = Sooner::new(&factory, &floor, &Help::Express(later));
        assert_eq!(sooner.minutes_won, 25.0 * 60.0);
        let most = ("how much sooner the machine works again", 1.0);
        check(SOONER_FACTS, &sooner, &[most]);

        // On the last day that brings orders, only the 9 hours until midnight count.
        floor.orders_end = 1440 + 960;
        let less = ("how much sooner the machine works again", 9.0 / 16.0);
        check(SOONER_FACTS, &by_van(&floor), &[less]);

        // The other one is out too, and the mechanic begins with the 45 minutes at paint. With 315 it still
        // works again when the van is there. With one more, assemble is left without any machine: that
        // counts as a quarter of one. More than 4 times too much counts as 4. Two others wait now.
        for (minutes, others) in [(315, 961.0 / 960.0), (316, 4.0)] {
            floor.machines[4].state = breaks_now(NOW, minutes, None);
            let fact = "how busy a usual day keeps the other machines of its step";
            let waits = "other repairs that wait for a mechanic";
            let expected = [(fact, others), (waits, 2.0 / 2.0)];
            check(SOONER_FACTS, &by_van(&floor), &expected);
        }

        // If it was converted, it is one for tests now, and a saw could become another one.
        floor.machines[5].step = 3;
        let can_be_converted = ("another machine can be converted to its step", 1.0);
        check(SOONER_FACTS, &by_van(&floor), &[can_be_converted]);
    }

    /// Parts for assemble, and paint for blue and for red bikes at paint. An amount is in cents.
    fn with_stock() -> (Factory, Floor) {
        let (mut numbers, mut floor) = (factory().numbers, floor());
        let material = |step, colour, needs: [u64; 2], used_on_a_usual_day| MaterialNumbers {
            step,
            colour,
            needs: needs.to_vec(),
            place: (1, 1),
            used_on_a_usual_day,
            buy_for_days: 1,
            normal_days: 3,
            express_days: 1,
        };
        numbers.stock = Some(StockNumbers {
            warehouse_cm3: 2_000_000,
            express_percent_more: 30,
            materials: vec![
                material(2, None, [100_000, 50_000], 200_000),
                material(1, BLUE, [40_000, 0], 40_000),
                material(1, RED, [40_000, 0], 80_000),
            ],
        });
        let comes = |amount, arrives| Delivery {
            material: 0,
            amount,
            paid: amount,
            normal: amount,
            express: false,
            arrives,
        };
        let there = |there, on_the_way| InStock {
            there,
            on_the_way,
            missing_for: vec![],
        };
        // Of the parts, more comes on the mornings of days 3 and 4.
        let parts = vec![comes(200_000, 3 * 1440), comes(100_000, 2 * 1440)];
        floor.stock = vec![
            there(500_000, parts),
            there(60_000, vec![]),
            there(0, vec![]),
        ];
        (Factory::new(numbers).unwrap(), floor)
    }

    // The bikes on the floor still need:
    // - parts: 100,000 each for bikes 0, 1, 3, 4, 7 and 9, and 50,000 for bike 2: 650,000. Bike 8 has
    //   had them. Bikes 6 and 10, 50,000 each, are only on paper.
    // - blue paint: 40,000 each for bikes 0 and 4. Bikes 7 and 9 have had it.

    #[test]
    fn what_the_ai_sees_of_the_material_for_a_job_is_what_can_be_counted_in_the_warehouse() {
        let (factory, mut floor) = with_stock();
        let trios = possible_jobs(&factory, &floor).trios;
        let paint = trios.iter().find(|trio| trio.bike == 0).unwrap();
        // The saw is busy, but this would be the next job there.
        let saw = &Trio {
            bike: 6,
            step: 0,
            machine: 0,
            ..*paint
        };
        let expected = [
            // 60,000 of 40,000 a day, and 20,000 without what bike 4 needs
            ("how long the paint of its colour lasts", 1.5 / 5.0),
            (
                "how long that lasts after the bikes on their way to Paint",
                0.5 / 5.0,
            ),
            // The parts: the others need 550,000 of the 500,000, and a day uses 200,000.
            (
                "how long the scarcest material that it still needs lasts, after the bikes on the floor",
                -0.25 / 5.0,
            ),
            ("too little of something is left for this bike", 1.0),
            // With it, 650,000 are needed. After the morning of day 3 it is 600,000, after that of day
            // 4 800,000: 47 hours from now.
            ("days until enough of it is there", 47.0 / 24.0 / 5.0),
        ];
        assert_eq!(expected.len(), JOB_FACTS_WITH_STOCK.len());
        let shelves = Shelves::new(&Moment::of_jobs(&factory, &floor, &[]));
        check(JOB_FACTS_WITH_STOCK, &shelves.lasts(paint), &expected);

        // Before its first step: that is when it can still stay on paper. It needs no paint, and all
        // 650,000 are for others.
        let expected = [
            ("how long the paint of its colour lasts", 3.0),
            (expected[1].0, 3.0),
            (expected[2].0, -0.75 / 5.0),
            (expected[3].0, 1.0),
        ];
        check(JOB_FACTS_WITH_STOCK, &shelves.lasts(saw), &expected);

        // One machine paints and assembles in one go. There the parts are for this job, and they are there.
        // The same bike at a booth still has to wait for them, whichever is asked about first.
        let mut numbers = with_stock().0.numbers;
        numbers.large_machines = Some(vec![LargeNumbers {
            also: vec![2],
            in_one_go: true,
            ..tunnels(None).pop().unwrap()
        }]);
        let with_both = Factory::new(numbers).unwrap();
        let both_steps = Trio {
            machine: 6,
            ..*paint
        };
        let shelves = Shelves::new(&Moment::of_jobs(&with_both, &floor, &[]));
        for (trio, too_little) in [(paint, 1.0), (&both_steps, 0.0), (paint, 1.0)] {
            let fact = "too little of something is left for this bike";
            check(
                JOB_FACTS_WITH_STOCK,
                &shelves.lasts(trio),
                &[(fact, too_little)],
            );
        }

        // With 200,000 more there is enough for it, to the cent. With one less and nothing on its way,
        // nobody knows when: that counts as 10 days.
        floor.stock[0].on_the_way.clear();
        for (there, too_little, days) in [(700_000, 0.0, 0.0), (699_999, 1.0, 2.0)] {
            floor.stock[0].there = there;
            let lasts = Shelves::new(&Moment::of_jobs(&factory, &floor, &[])).lasts(saw);
            let expected = [
                (expected[3].0, too_little),
                ("days until enough of it is there", days),
            ];
            check(JOB_FACTS_WITH_STOCK, &lasts, &expected);
        }
    }

    #[test]
    fn what_the_ai_sees_of_a_material_to_buy_is_what_can_be_counted_in_the_warehouse() {
        let (factory, mut floor) = with_stock();
        floor.now = 1440; // the morning of day 2
        // Bike 10 is due at 08:30 on day 4, and has 25 minutes of work from assemble on. It can wait for
        // a delivery of tomorrow, not for one of day 5. All the others are due today, or have begun.
        floor.bikes[10].order.deadline = 3 * 1440 + 30;
        // The two values are for express, which is there on day 3, and for the normal way: on day 5.
        let expected = [
            ("there", [2.5 / 10.0; 2]), // 500,000 of 200,000 a day
            (
                "on its way, and there before this delivery",
                [0.5 / 10.0, 1.5 / 10.0],
            ),
            (
                "on its way, and there later than this delivery",
                [1.0 / 10.0, 0.0],
            ),
            ("needed by the bikes on the floor", [3.25 / 10.0; 2]), // 650,000
            (
                "needed by orders that can't wait for this delivery",
                [3.5 / 10.0, 3.75 / 10.0],
            ),
            ("needed by all orders that are known", [3.75 / 10.0; 2]),
            // The last orders come on day 3. A delivery bought tomorrow is there later than that.
            (
                "days with new orders until the next delivery",
                [2.0 / 10.0; 2],
            ),
            ("days that the delivery takes", [1.0 / 10.0, 3.0 / 10.0]),
            ("by express", [1.0, 0.0]),
            // 30% of the $2,000 for a usual day
            (
                "what express costs more for a usual day",
                [600.0 / 10_000.0, 0.0],
            ),
            // Both models need it, $750 on average: 2.67 bikes for $2,000.
            ("bikes of a usual day that need it", [2.0 / 0.75 / 250.0; 2]),
            // 800,000 cm³ of parts, there or on their way, and 60,000 of blue paint
            ("free share of the warehouse", [1.14 / 2.0; 2]),
            ("share of the warehouse for a usual day", [0.1 / 0.1; 2]),
            ("buying: always 1", [1.0; 2]),
        ];
        assert_eq!(expected.len(), BUYING_FACTS.len());
        let ways = Supply::both_ways(&factory, &floor, 0).unwrap();
        for (way, supply) in ways.iter().enumerate() {
            let of_this_way = expected.map(|(name, values)| (name, values[way]));
            check(BUYING_FACTS, supply, &of_this_way);
        }
    }

    /// A usual bike takes $750 of the parts, as half of them are of each model, and $100 of blue paint,
    /// as half of all bikes are of that model and half of them blue.
    #[test]
    fn whoever_buys_sees_how_much_more_of_a_material_came_lately_than_usual() {
        let (factory, mut floor) = with_stock();
        let mut came = |day: u64, model, colour, bikes: u64| {
            let order = Order {
                model,
                release: day * 1440,
                deadline: 9 * 1440,
                colour,
                rush: false,
            };
            (0..bikes).for_each(|_| floor.lately.came(&factory, &order));
        };
        // A week before the last one: 4 bikes with $500 of parts, and no paint of these.
        came(0, 1, RED, 4);
        // In the last week: 2 blue and 1 red with $1,000 of parts, and 1 with $500.
        came(2, 0, BLUE, 2);
        came(2, 0, RED, 1);
        came(2, 1, RED, 1);
        floor.now = 6 * 1440; // 5 working days are the days 2 to 6

        let seen = |material, last_week: f64, four_weeks: f64| {
            let [by_express, _] = Supply::both_ways(&factory, &floor, material).unwrap();
            let expected = [
                (BUYING_FACTS_LATELY[0].name, last_week / 0.5),
                (BUYING_FACTS_LATELY[1].name, four_weeks / 0.5),
            ];
            check(BUYING_FACTS_LATELY, &by_express, &expected);
        };
        // Parts: $875 a bike in the last week, $687.50 in the last four.
        seen(0, 875.0 / 750.0 - 1.0, 687.5 / 750.0 - 1.0);
        // Blue paint: $200 a bike in the last week, $100 in the last four.
        seen(1, 1.0, 0.0);
    }

    /// A day needs twice as much, so what is there lasts half as long as in the tests above, and the
    /// work of a day keeps the other machines busy for twice as long.
    #[test]
    fn in_a_season_that_brings_twice_as_much_a_day_is_a_day_of_that_season() {
        let (factory, mut floor) = with_stock();
        floor.season = 200;
        let [by_express, _] = Supply::both_ways(&factory, &floor, 0).unwrap();
        // 500,000 are there and 650,000 are needed on the floor, of 400,000 a day.
        let expected = [
            ("there", 1.25 / 10.0),
            ("needed by the bikes on the floor", 1.625 / 10.0),
        ];
        check(BUYING_FACTS, &by_express, &expected);

        let trios = possible_jobs(&factory, &floor).trios;
        let paint = trios.iter().find(|trio| trio.bike == 0).unwrap();
        let lasts = Shelves::new(&Moment::of_jobs(&factory, &floor, &[])).lasts(paint);
        // 60,000 of 80,000 a day. Of the parts, 50,000 too little.
        let expected = [
            ("how long the paint of its colour lasts", 0.75 / 5.0),
            (
                "how long the scarcest material that it still needs lasts, after the bikes on the floor",
                -0.125 / 5.0,
            ),
        ];
        check(JOB_FACTS_WITH_STOCK, &lasts, &expected);

        // Machine 5 breaks, and machine 4 works 960 minutes a day.
        let mut numbers = factory.numbers;
        numbers.usual_work = vec![0.0, 0.0, 480.0, 0.0];
        numbers.express_parts = Some(ExpressRules {
            minutes: 360,
            price: 1500_00,
        });
        floor.machines[5].state = breaks_now(NOW + 26 * 60, 90, None);
        let factory = Factory::new(numbers).unwrap();
        let part = possible_express_part(&factory, &floor, 5).unwrap();
        let sooner = Sooner::new(&factory, &floor, &Help::Express(part));
        let others = "how busy a usual day keeps the other machines of its step";
        check(SOONER_FACTS, &sooner, &[(others, 960.0 / 960.0)]);
    }

    fn breaks_now(
        part_arrives: u64,
        minutes_left: u64,
        mechanic: Option<MechanicAtWork>,
    ) -> MachineState {
        MachineState::Broken(Broken {
            since: NOW,
            size: 0,
            part_arrives,
            not_before: 0,
            minutes_left,
            mechanic,
        })
    }

    #[test]
    fn what_the_ai_sees_of_a_mechanic_called_in_is_the_same_in_the_same_measure() {
        let (mut numbers, mut floor) = (factory().numbers, floor());
        // The one of the evening went home at midnight, and needs 10 hours of rest.
        numbers.mechanics = vec![numbers.workers[0].shift, numbers.workers[4].shift];
        floor.worked_until = vec![None, None];
        numbers.mechanic_called_in = Some(CallRules {
            minutes: 60,
            paid_at_least_minutes: 240,
            price_of_an_hour: 54_00,
            rest_minutes: 600,
        });
        numbers.usual_work = vec![0.0, 0.0, 1200.0, 0.0];
        // The one on shift begins with 4 hours of work at paint when an assemble machine breaks for 90
        // minutes. It would work again at 14:30. With a call it is 11:30.
        let at_work = MechanicAtWork {
            mechanic: 0,
            since: NOW,
            until_done: false,
        };
        floor.machines[3].state = breaks_now(NOW, 240, Some(at_work));
        floor.machines[5].state = breaks_now(NOW, 90, None);
        let factory = Factory::new(numbers).unwrap();
        let call = possible_call(&factory, &floor, 5).unwrap();
        assert_eq!((call.arrives, call.instead_of), (NOW + 60, NOW + 240));
        let by_call = |floor: &Floor| Sooner::new(&factory, floor, &Help::Call(call));
        // 4 hours at $54. In a day machine 4 can do 960 minutes, and this one nothing.
        let expected = [
            ("how much sooner the machine works again", 3.0 / 16.0),
            ("what that costs", 0.216),
            (
                "how busy its step is without it for a day",
                300.0 / 960.0 / 4.0,
            ),
            (
                "how busy a usual day keeps the other machines of its step",
                1.25,
            ),
            ("another machine can be converted to its step", 0.0),
            ("other repairs that wait for a mechanic", 0.0),
            ("sooner for money: always 1", 1.0),
        ];
        check(SOONER_FACTS, &by_call(&floor), &expected);

        // The other assemble machine is out too, until 09:30. When help is there at 10:00 it works again,
        // and does what it did above. In a day it can do 930 minutes.
        let nearly_done = MechanicAtWork {
            mechanic: 1,
            since: NOW,
            until_done: true,
        };
        floor.machines[4].state = breaks_now(NOW, 30, Some(nearly_done));
        let others = "how busy a usual day keeps the other machines of its step";
        let busy = "how busy its step is without it for a day";
        check(
            SOONER_FACTS,
            &by_call(&floor),
            &[(others, 1.25), (busy, 300.0 / 930.0 / 4.0)],
        );

        // It needs the same 30 minutes, but waits until our own one is done at paint, at 13:00. So nobody
        // else assembles when help is there: that fact is at its limit. From 13:30 on it can do 690.
        floor.machines[4].state = breaks_now(NOW, 30, None);
        let waits = "other repairs that wait for a mechanic";
        let expected = [
            (others, 4.0),
            (busy, 300.0 / 690.0 / 4.0),
            (waits, 1.0 / 2.0),
        ];
        check(SOONER_FACTS, &by_call(&floor), &expected);
    }

    #[test]
    fn what_the_ai_sees_of_a_mechanic_who_can_stay_is_the_same_in_the_same_measure() {
        let (mut numbers, mut floor) = (factory().numbers, floor());
        numbers.mechanics = vec![numbers.workers[0].shift, numbers.workers[4].shift];
        numbers.mechanic_stays = Some(StayRules {
            at_most_minutes: 240,
            price_of_an_hour: 27_00,
        });
        // At 16:00 the first one has 40 minutes left at an assemble machine. A repair of 30 minutes
        // waits at paint. The second one comes now and begins with that: the shortest goes first.
        floor.now = 1440 + 480;
        let since = floor.now - 60;
        let at_work = MechanicAtWork {
            mechanic: 0,
            since,
            until_done: false,
        };
        floor.machines[3].state = breaks_now(since, 30, None);
        floor.machines[5].state = breaks_now(since, 100, Some(at_work));
        let factory = Factory::new(numbers).unwrap();
        let rest = cut_short(&factory, &floor, 5).unwrap();
        assert!(may_stay(&factory, &floor, 0, rest.minutes_left));
        // If he stays it works at 16:40, else at 17:10. 40 minutes at $27 an hour are $18.
        let expected = [
            ("how much sooner the machine works again", 0.5 / 16.0),
            ("what that costs", 0.018),
            ("another machine can be converted to its step", 0.0),
            ("other repairs that wait for a mechanic", 1.0 / 2.0),
        ];
        let sooner = Sooner::new(&factory, &floor, &Help::Stay(rest));
        check(SOONER_FACTS, &sooner, &expected);
    }

    #[test]
    fn with_carts_the_ways_still_to_go_make_a_bike_more_pressing_and_sooner_late() {
        // One aisle, 16 squares a minute. Wherever the cart comes from, a ride from the saw C1 or from
        // P1, P2 and P3 is 18 to 27 squares, so 2 minutes. From P4, A1 and A2 it is 9 to 15: 1 minute.
        let name = |text: &str| text.to_string();
        let wall = "# # # # # # # # # # # # # # # #";
        let rows = [
            wall,
            "IN . . . . . . . . . . . . . . OUT",
            "# T1 C1 P1 P2 P3 . . P4 A1 A2 c p a t #",
            wall,
        ];
        let mut numbers = factory().numbers;
        let steps = ["C", "P", "A", "T"].map(|letter| (name(letter), name(letter)));
        let machines = numbers.machine_steps.iter();
        numbers.carts = Some(CartNumbers {
            number: 1,
            metres_per_minute: 16,
            map: Drawing {
                rows: rows.map(name).to_vec(),
                metres_per_square: 1,
                steps: steps.to_vec(),
                machines: machines.map(|&step| (name("machine"), step)).collect(),
            },
        });
        let (factory, mut floor) = (Factory::new(numbers).unwrap(), floor());
        // So the usual ride after paint takes 1.75 minutes, the average of its 4 machines. Three bikes
        // have a minute more than their work, which is too little for their rides: bike 3, on a cart to
        // paint (so the saw is free again), bike 4, waiting for paint, and bike 9, in work at paint.
        floor.bikes[3].state = BikeState::OnTheWay {
            machine: 0,
            next_step: 1,
            leg: Leg::Cart(0),
        };
        floor.machines[0].state = MachineState::Free;
        floor.bikes[9].state = BikeState::InWork {
            step: 1,
            speed: 1.3,
            counts_for: 1.0,
            planned_end: NOW - 5, // it takes longer than planned, so it can be over at any moment
        };
        for (bike, work) in [(3, 30 + 40), (4, 30 + 40), (9, 40)] {
            floor.bikes[bike].order.deadline = NOW + work + 1;
        }

        let moment = Moment::of_jobs(&factory, &floor, &[]);
        let trios = possible_jobs(&factory, &floor).trios;
        let job = |bike| moment.job(trios.iter().find(|trio| trio.bike == bike).unwrap());
        check(
            JOB_FACTS,
            &job(0), // from paint to assemble, 30 minutes to spare without the ride
            &[
                ("time to spare after work and ways", 28.25 / 4800.0),
                ("too late already", 0.0),
                ("work left", 70.0 / 60.0), // the ride is not work
                // 3 points x exp(-28.25 / 1920), and 1 for each of bikes 1 and 4, which are too late
                (
                    "pressing work at this step",
                    (3.0 * 0.985394 + 2.0) / 4.0 / 3.0,
                ),
                ("late bikes in the factory", 5.0 / 30.0), // 1, 7 and those three
            ],
        );
        check(JOB_FACTS, &job(4), &[("too late already", 1.0)]);
        // A bike at the saw, with two rides to go: 2 + 1 minutes of the 85 to spare. Bike 8 has no ride
        // any more.
        let to_spare = |minutes: f64| [("time to spare after work and ways", minutes / 4800.0)];
        check(JOB_FACTS, &job(6), &to_spare(82.0));
        check(JOB_FACTS, &job(8), &to_spare(95.0));

        // The saw has been converted since bike 3 left it. The bike still has all of its way to go.
        floor.machines[0].step = 3;
        let moment = Moment::of_jobs(&factory, &floor, &[]);
        let late = ("late bikes in the factory", 5.0 / 30.0);
        check(JOB_FACTS, &moment.job(&trios[0]), &[late]);

        // Whoever would change the red machine to blue can know when red bike 3 is there: its cart arrives
        // in 7 minutes. As long as no cart comes for it, the way from the saw counts, 2 minutes.
        let is_change = |trio: &&Trio| (trio.bike, trio.machine) == (0, 1);
        let change = trios.iter().find(is_change).unwrap();
        let red_comes_in = |floor: &Floor, minutes: f64| {
            let moment = Moment::of_jobs(&factory, floor, &[]);
            let later = Ahead::new(&factory, floor, &moment).job(change);
            let red = "later: time until a bike comes in the colour that is lost";
            check(JOB_LATER_FACTS, &later, &[(red, minutes / 60.0)]);
        };
        let ride = Ride {
            cart: 0,
            bike: 3,
            machine: 0,
            next_step: 1,
            empty_metres: 0,
            loaded_metres: 18,
            fetches: NOW - 1,
            arrives: NOW + 7,
        };
        floor.carts = vec![Cart {
            before_step: None,
            ride: Some(ride),
            others: vec![],
        }];
        red_comes_in(&floor, 7.0);
        let leg = Leg::ExitSpot {
            since: NOW,
            cart: None,
        };
        floor.bikes[3].state = BikeState::OnTheWay {
            machine: 0,
            next_step: 1,
            leg,
        };
        red_comes_in(&floor, 2.0);
    }

    #[test]
    fn a_bike_on_its_way_has_its_place_and_its_work_left_but_waits_nowhere_yet() {
        let (factory, mut floor) = (factory(), floor());
        let on_the_way = |machine, next_step| BikeState::OnTheWay {
            machine,
            next_step,
            leg: Leg::ExitSpot {
                since: NOW,
                cart: None,
            },
        };
        let bikes = [
            // model, deadline, state                                    time left - work left
            (0, NOW + 50, on_the_way(0, 1)), // cut, on its way to paint: 50 - (30 + 40): late
            (1, NOW + 60, on_the_way(4, 3)), // assembled, on its way to test: 60 - 5 = 55
        ];
        for (model, deadline, state) in bikes {
            let mut bike = floor.bikes[1].clone(); // red
            (bike.order.model, bike.order.deadline, bike.state) = (model, deadline, state);
            floor.unfinished.push(floor.bikes.len());
            floor.bikes.push(bike);
        }
        floor.areas[1].taken += 1;
        floor.areas[3].taken += 1;

        // What changed since the test above, and what did not although one might think so.
        let moment = Moment::of_jobs(&factory, &floor, &[]);
        let trios = possible_jobs(&factory, &floor).trios;
        let job = |bike, machine| {
            let is_it = |trio: &&Trio| (trio.bike, trio.machine) == (bike, machine);
            moment.job(trios.iter().find(is_it).unwrap())
        };
        assert!(trios.iter().all(|trio| trio.bike < 10)); // nobody can start them yet
        check(
            JOB_FACTS,
            &job(0, 1), // paints blue where red was
            &[
                (
                    "all the work in the factory",
                    (450.0 + 70.0 + 5.0) / 60000.0,
                ),
                ("late bikes in the factory", 4.0 / 30.0),
                ("work waiting at this step", 68.0 / 4.0 / 60.0), // the same
                ("bikes waiting for the colour that is lost", 1.0 / 5.0), // the same
            ],
        );
        check(
            JOB_FACTS,
            &job(2, 4), // assembles, on the machine that one of them has just left
            &[
                ("share of free places before the next step", 2.0 / 4.0),
                ("work waiting at the next step", 5.0 / 60.0), // the same
            ],
        );
        let repairs = possible_repairs(&factory, &floor);
        let to_come = "all the work still to come at its step";
        let paint = [(to_come, (98.0 + 30.0) / 4.0 / 1920.0)];
        let assemble = [(to_come, (300.0 + 40.0) / 2.0 / 1920.0)];
        check(REPAIR_FACTS, &moment.repair(&repairs[0]), &paint);
        check(REPAIR_FACTS, &moment.repair(&repairs[1]), &assemble);
    }
}
