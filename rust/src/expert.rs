//! The expert rule: ATCS, "apparent tardiness cost with setups", from the literature. It gives
//! marks to every possible job and starts the one with the most.
//!
//! 1. Rush bikes and short jobs earn more.
//! 2. A bike that must move now to be on time comes first, one with time to spare can wait, and
//!    one that is already too late lets the others pass.
//! 3. A fast worker earns more, and a change of colour costs.
//! 4. A bike whose next area is full can wait, and one that frees a blocked machine goes first.
//! 5. A large machine (D-063) gets more marks, the more bikes go in for each person who is needed, and
//!    the shorter it takes. It is always filled up, with the bikes that have the most marks.
//!
//! The textbook multiplies its parts and knows nothing of workers or of room. Here they are added
//! up, as logarithms: that gives the same order, and marks that can be shown.
//!
//! It also converts machines (D-048), pays for help (D-051), buys material (D-065) and waits for a
//! machine in the right colour, if the factory may. The textbook has nothing for that: see
//! `choose_conversion`, `pays_for`, `buys` and `job_or_wait`.
//! The game only says what is possible (D-052), so all that is said about what is wise is in this
//! file.

use crate::buying::{self, Purchase};
use crate::choices::{Trio, free_mechanics, waiting_repairs};
use crate::conversion::{Conversion, Exchange, how_many_work};
use crate::factory::{Factory, NO_STEP};
use crate::facts::work_left;
use crate::floor::{Bike, Floor, MachineState};
use crate::later::{machines_free_in, right_colour_in};
use crate::outlook::minutes_out;
use crate::score::open_minutes_until;
use crate::sooner::{Help, Sooner};
use crate::stock::{MaterialNumbers, StockNumbers, buys_for};

/// How much each thing counts, in marks. Found by `bikefactory tune`, in `data/expert-rule.json`.
#[cfg_attr(feature = "python", derive(pyo3::FromPyObject), pyo3(from_item_all))]
pub struct ExpertSettings {
    /// Bikes wait between steps: the work left takes this many times its base minutes. The ways still
    /// to go come on top.
    pub work_takes_times: f64,
    /// Lost each time the job is about 2.7 times longer (one step of the natural logarithm).
    pub long_job_costs: f64,
    /// Lost for each opening hour that the bike can still wait and be on time.
    pub hour_to_spare_costs: f64,
    /// Won by a bike that has no time to spare, but can still be on time.
    pub must_go_now_wins: f64,
    /// Lost by a bike that a worker of speed 1.0 cannot finish on time any more, and once more if
    /// it would then win no point. Faster workers still save a few of these bikes.
    pub too_late_costs: f64,
    /// Lost for each minute of changing the colour.
    pub paint_change_minute_costs: f64,
    /// Won for each 0.1 of the worker's speed at this step.
    pub speed_wins: f64,
    /// Lost by a bike if no place is free before its next step: it would block its machine.
    pub next_area_full_costs: f64,
    /// Won for each machine that is blocked until bikes like this one make room, 3 at most.
    pub blocked_machine_wins: f64,

    /// How much a conversion must ease the busier of its two steps: 1 is all the work that a machine
    /// can do.
    pub conversion_must_ease: f64,

    /// A van, or a mechanic from home, must win so many opening hours. Not tuned.
    pub help_must_win_hours: f64,

    /// Where people may wait: it doesn't change a colour if another machine that has the right one is
    /// free within so many times the minutes of the change. See `job_or_wait`. Not tuned.
    pub waits_times_the_colour_change: f64,

    /// Of a material that 100 bikes a day need, it wants enough for so many more days than a delivery
    /// takes: see `buys`. `None`: the simple rule buys for it.
    pub days_to_spare: Option<f64>,
    /// The same for what it buys by express, because a normal delivery would come too late.
    pub express_days_to_spare: Option<f64>,

    /// Finished bikes may wait beside their machine (D-075): what it says every morning, the whole run. Only
    /// asked in a factory with that rule.
    #[cfg_attr(feature = "python", pyo3(default))]
    pub bikes_may_wait_beside: bool,
    /// A machine is only converted away from a step that keeps two which work. With one left, its
    /// next breakdown stops the step.
    #[cfg_attr(feature = "python", pyo3(default))]
    pub lends_only_if_two_stay: bool,
    /// What it converted goes back as soon as the step that it stands in does without it.
    #[cfg_attr(feature = "python", pyo3(default))]
    pub takes_lent_machines_back: bool,
    /// It never fills the warehouse so far that one bike's worth of some material could not come in,
    /// see `leaving_room`. Not tuned: a safety that costs nothing where there is room.
    #[cfg_attr(feature = "python", pyo3(default))]
    pub leaves_room_for_each_material: bool,
}

/// What to buy this morning of this material (D-065): enough for the days until the next delivery
/// can be there, and some to spare. The fewer bikes need it, the more its use goes up and down:
/// with a quarter of the bikes, it wants twice as many days to spare. So more of one colour of
/// paint than of wheels. A day is one of this season (D-072), and never less than a usual one: see
/// `buys_for`.
///
/// If the warehouse can't hold all that, there is less of everything, by the same share.
pub fn buys(
    settings: &ExpertSettings,
    factory: &Factory,
    floor: &Floor,
    material: usize,
) -> Option<Purchase> {
    let stock = factory.numbers.stock.as_ref()?;
    let season = buys_for(floor.season);
    let (normal, express) = (settings.days_to_spare?, settings.express_days_to_spare?);
    let enough = |about: &MaterialNumbers, by_express: bool| {
        let to_spare = if by_express { express } else { normal };
        let days = (about.delivery_days(by_express) + 1) as f64; // today is a day too
        days + to_spare * (100.0 / about.bikes_a_day(season)).sqrt()
    };
    let room: u64 = (stock.materials.iter())
        .map(|about| about.cm3(about.for_days(enough(about, false), season)))
        .sum();
    let share = (stock.warehouse_cm3 as f64 / room as f64).min(1.0);
    let about = &stock.materials[material];
    let careful = settings.leaves_room_for_each_material;
    let level = |by_express| {
        let amount = about.for_days(share * enough(about, by_express), season);
        // At least a bike's worth, also in a warehouse that is far too small for all.
        amount.max(if careful { about.one_bike() } else { 0 })
    };
    let levels = Purchase {
        by_express: level(true),
        normally: level(false),
    };
    let wanted = buying::fill_up(factory, floor, material, levels);
    Some(if careful {
        leaving_room(stock, floor, material, wanted)
    } else {
        wanted
    })
}

/// Never so much that one bike's worth of another material could not come in any more. Without this,
/// the warehouse could fill up with what is only used after the material that ran out, and a bike
/// would wait for that one for ever.
fn leaving_room(
    stock: &StockNumbers,
    floor: &Floor,
    material: usize,
    wanted: Purchase,
) -> Purchase {
    let mut room = stock.warehouse_cm3;
    for (other, (about, here)) in stock.materials.iter().zip(&floor.stock).enumerate() {
        let mut keeps = here.with_what_is_on_the_way();
        if other != material {
            keeps = keeps.max(about.one_bike());
        }
        room = room.saturating_sub(about.cm3(keeps));
    }
    let fits = stock.materials[material].fits_in(room);
    let by_express = wanted.by_express.min(fits);
    Purchase {
        by_express,
        normally: wanted.normally.min(fits - by_express),
    }
}

/// The conversions that are worth a thought, as their places in the list: one at most for each step
/// that misses a machine, from the step that will be the least busy without it for the next
/// week. That step must keep another machine that works. And none while a repair waits: that comes
/// first.
pub fn sensible_conversions(factory: &Factory, floor: &Floor, all: &[Exchange]) -> Vec<usize> {
    one_for_each_missing_step(factory, floor, all, |exchange| exchange.keeps_one)
}

/// The same, of those that `may` be done.
fn one_for_each_missing_step(
    factory: &Factory,
    floor: &Floor,
    all: &[Exchange],
    may: impl Fn(&Exchange) -> bool,
) -> Vec<usize> {
    if waiting_repairs(floor).count() > 0 {
        return Vec::new();
    }
    let busy_without = |place: usize| all[place].old_step_without_it[1];
    let one_for = |&to: &usize| {
        let to_it =
            (0..all.len()).filter(|&place| all[place].conversion.to == to && may(&all[place]));
        // Of equal ones, `min_by` takes the first.
        to_it.min_by(|&a, &b| busy_without(a).total_cmp(&busy_without(b)))
    };
    let missing = steps_that_miss_a_machine(factory, floor);
    missing.iter().filter_map(one_for).collect()
}

/// The steps with fewer machines than usual: one is broken for long, or was converted. A machine
/// that is being converted counts as one of its new step.
fn steps_that_miss_a_machine(factory: &Factory, floor: &Floor) -> Vec<usize> {
    let there = machines_of_each_step(factory, floor, None);
    let usual = &factory.numbers.machine_steps;
    (0..factory.numbers.places.len())
        .filter(|&step| there[step] < usual.iter().filter(|&&other| other == step).count())
        .collect()
}

/// How many machines each step has that work, or will soon: not those that are missed for long.
/// `but`: not this one.
fn machines_of_each_step(factory: &Factory, floor: &Floor, but: Option<usize>) -> Vec<usize> {
    let numbers = &factory.numbers;
    let mut there = vec![0; numbers.places.len()];
    let Some(rules) = &numbers.conversions else {
        return there;
    };
    let minutes_out = minutes_out(factory, floor);
    for (place, (machine, minutes)) in floor.machines.iter().zip(minutes_out).enumerate() {
        // One that is not in the hall has no step: not delivered yet, or sold.
        let is_missed = minutes >= rules.missed_after_minutes as f64;
        if Some(place) != but && !is_missed && machine.step != NO_STEP {
            there[machine.step] += 1;
        }
    }
    there
}

/// A converted machine whose own step it goes back to, from a step that has all its machines again
/// without it.
fn lent_and_not_needed(factory: &Factory, floor: &Floor, all: &[Exchange]) -> Option<usize> {
    let usual = &factory.numbers.machine_steps;
    all.iter().position(|exchange| {
        let Conversion { machine, from, .. } = exchange.conversion;
        exchange.goes_back
            && machines_of_each_step(factory, floor, Some(machine))[from]
                >= usual.iter().filter(|&&other| other == from).count()
    })
}

/// The sensible conversion that eases the factory the most, if it is enough. The old step gets
/// busier without its machine, so what counts is how busy the busier one of the two is then, in the
/// next day or in the next week.
pub fn choose_conversion(
    settings: &ExpertSettings,
    factory: &Factory,
    floor: &Floor,
    conversions: &[Conversion],
) -> Option<usize> {
    let mut best = None;
    let mut most = settings.conversion_must_ease;
    let exchanges = Exchange::all(factory, floor, conversions);
    if settings.takes_lent_machines_back && waiting_repairs(floor).count() == 0 {
        let back = lent_and_not_needed(factory, floor, &exchanges);
        if back.is_some() {
            return back;
        }
    }
    let may = |exchange: &Exchange| {
        let two_stay = || how_many_work(factory, floor, exchange.conversion.from) > 2;
        exchange.keeps_one && (!settings.lends_only_if_two_stay || exchange.goes_back || two_stay())
    };
    for place in one_for_each_missing_step(factory, floor, &exchanges, may) {
        let exchange = &exchanges[place];
        let busiest = |busy: [f64; 2]| busy[0].max(busy[1]);
        let then = busiest(exchange.new_step_with_it).max(busiest(exchange.old_step_without_it));
        let eases = busiest(exchange.new_step) - then;
        if eases > most {
            best = Some(place);
            most = eases;
        }
    }
    best
}

/// Is it worth its price that this machine works again sooner?
///
/// A mechanic stays if his repair would wait without him, or another one would: if more mechanics
/// are there with nothing to do than machines wait for one, somebody goes on with it at the usual
/// wage.
///
/// A van or a mechanic from home is only paid for when the machine has just broken, if that wins
/// enough and the other machines of the step can't do the usual work of this season alone. And no van if the
/// machine will be missed for so long that another one can be converted instead: that is cheaper,
/// and nearly as quick.
pub fn pays_for(settings: &ExpertSettings, factory: &Factory, floor: &Floor, help: &Help) -> bool {
    let sooner = Sooner::new(factory, floor, help);
    if let Help::Stay(_) = help {
        return free_mechanics(factory, floor).len() as f64 <= sooner.other_repairs_wait;
    }
    let machine = help.machine();
    let has_just_broken = matches!(
        floor.machines[machine].state,
        MachineState::Broken(broken) if broken.since == floor.now
    );
    let conversions = factory.numbers.conversions.as_ref();
    let minutes_out = minutes_out(factory, floor)[machine];
    let is_missed_for_long =
        conversions.is_some_and(|rules| minutes_out >= rules.missed_after_minutes as f64);
    let is_better_converted =
        matches!(help, Help::Express(_)) && is_missed_for_long && sooner.can_be_converted_to;
    has_just_broken
        && sooner.minutes_won >= settings.help_must_win_hours * 60.0
        && sooner.others_on_a_usual_day > 1.0
        && !is_better_converted
}

/// The place of the job with the most marks. Of equal ones, the bike that arrived first, then
/// the worker and the machine that come first in the factory file.
pub fn choose_job(
    settings: &ExpertSettings,
    factory: &Factory,
    floor: &Floor,
    trios: &[Trio],
) -> usize {
    let names = |trio: &Trio| (trio.bike, trio.worker, trio.machine);
    let mut best = 0;
    let mut most = f64::NEG_INFINITY; // so that the first trio beats it
    // Many trios in a row are about the same bike: its marks are worked out once.
    let mut bike = usize::MAX;
    let mut for_the_bike = 0.0;
    for (place, trio) in trios.iter().enumerate() {
        if trio.bike != bike {
            bike = trio.bike;
            for_the_bike = marks_of_bike(settings, factory, floor, &floor.bikes[bike])
                + marks_of_room(settings, factory, floor, &floor.bikes[bike], trio.step);
        }
        let marks = for_the_bike + marks_of_worker_and_machine(settings, factory, floor, trio);
        if marks > most || (marks == most && names(trio) < names(&trios[best])) {
            best = place;
            most = marks;
        }
    }
    best
}

/// THROWAWAY (E15-S10): the places of the jobs with the most marks.
pub fn best_jobs(
    settings: &ExpertSettings,
    factory: &Factory,
    floor: &Floor,
    trios: &[Trio],
    how_many: usize,
) -> Vec<usize> {
    let marks = |trio: &Trio| {
        let bike = &floor.bikes[trio.bike];
        marks_of_bike(settings, factory, floor, bike)
            + marks_of_room(settings, factory, floor, bike, trio.step)
            + marks_of_worker_and_machine(settings, factory, floor, trio)
    };
    let mut all: Vec<(f64, usize)> = trios.iter().map(marks).zip(0..).collect();
    all.sort_by(|a, b| b.0.total_cmp(&a.0));
    all.into_iter().take(how_many).map(|(_, place)| place).collect()
}

/// Like `choose_job`, where people may wait on purpose (waiting.rs). It leaves out the jobs that need a
/// change of colour while another machine that has the right colour should soon be free: the bike
/// waits for that one. Whoever could paint it takes another job, or waits too if there is none.
/// `None`: nothing more now.
pub fn job_or_wait(
    settings: &ExpertSettings,
    factory: &Factory,
    floor: &Floor,
    trios: &[Trio],
) -> Option<usize> {
    let best = choose_job(settings, factory, floor, trios);
    if trios[best].paint_change_minutes == 0 {
        return Some(best); // mostly: there is nothing to wait for
    }
    let free_in = machines_free_in(floor, &minutes_out(factory, floor));
    // Not if one is free already: then something else is missing there, like people for a tunnel.
    let is_later = |trio: &Trio| {
        let minutes = right_colour_in(factory, floor, &free_in, trio);
        let change = trio.paint_change_minutes as f64;
        minutes > 0.0 && minutes <= settings.waits_times_the_colour_change * change
    };
    let places: Vec<usize> = (0..trios.len())
        .filter(|&place| !is_later(&trios[place]))
        .collect();
    if places.is_empty() {
        return None;
    }
    let now: Vec<Trio> = places.iter().map(|&place| trios[place]).collect();
    Some(places[choose_job(settings, factory, floor, &now)])
}

/// Points and length of the job, and how pressing it is.
fn marks_of_bike(settings: &ExpertSettings, factory: &Factory, floor: &Floor, bike: &Bike) -> f64 {
    let Some(work) = work_left(factory, bike) else {
        return 0.0; // cannot happen: a bike in a trio waits
    };
    let numbers = &factory.numbers;
    let points = numbers.score.points(bike.order.rush) as f64;
    // Opening minutes, below 0 after the deadline: the night doesn't count, like in the score.
    let open_until = |minute| open_minutes_until(minute, numbers.open_minutes) as f64;
    let time_left = open_until(bike.order.deadline) - open_until(floor.now);
    let to_spare = time_left - settings.work_takes_times * work.in_all - work.ways;
    // Without any waiting, at speed 1.0. A few faster workers can still do better.
    let late_at_speed_1 = work.in_all + work.ways - time_left;

    let pressing = if late_at_speed_1 >= (numbers.score.hours_late_to_win_nothing * 60) as f64 {
        -2.0 * settings.too_late_costs
    } else if late_at_speed_1 > 0.0 {
        -settings.too_late_costs
    } else if to_spare <= 0.0 {
        settings.must_go_now_wins
    } else {
        -settings.hour_to_spare_costs * to_spare / 60.0
    };
    // `log` is the natural logarithm. A job never has 0 minutes left, whose logarithm is not a
    // number to count with.
    libm::log(points) - settings.long_job_costs * libm::log(work.here) + pressing
}

/// `step` is the one the bike waits for.
fn marks_of_room(
    settings: &ExpertSettings,
    factory: &Factory,
    floor: &Floor,
    bike: &Bike,
    step: usize,
) -> f64 {
    let mut marks = 0.0;
    let next = factory.next_step(bike.order.model, step + 1);
    if next.is_some_and(|next| !floor.areas[next].has_room()) {
        marks -= settings.next_area_full_costs;
    }
    // An order on paper takes no place, so starting it frees none.
    if bike.stands_in_area(factory) {
        let blocked = floor.areas[step].blocked.len().min(3);
        marks += settings.blocked_machine_wins * blocked as f64;
    }
    marks
}

fn marks_of_worker_and_machine(
    settings: &ExpertSettings,
    factory: &Factory,
    floor: &Floor,
    trio: &Trio,
) -> f64 {
    let speed = factory.speed_at(trio.machine, trio.worker, trio.step);
    settings.speed_wins * 10.0 * speed.unwrap_or(0.0)
        - settings.paint_change_minute_costs * trio.paint_change_minutes as f64
        + marks_of_large(settings, factory, floor, trio)
}

/// None at an ordinary machine. The points are those of all the bikes that can go in, for each person who
/// is needed. And the length of the job is compared with that of the same steps on ordinary machines.
fn marks_of_large(settings: &ExpertSettings, factory: &Factory, floor: &Floor, trio: &Trio) -> f64 {
    let order = &floor.bikes[trio.bike].order;
    let large = factory.large(trio.machine);
    let Some(minutes) = large.and_then(|large| large.minutes_with(trio.step, order)) else {
        return 0.0;
    };
    let steps = trio.step..=factory.last_step(trio.machine, trio.step);
    let base = factory.numbers.base_minutes[order.model][steps].iter();
    let one_by_one: f64 = base.flatten().sum();
    libm::log(trio.together as f64 / factory.people_needed(trio.machine) as f64)
        - settings.long_job_costs * libm::log(minutes / one_by_one)
}
