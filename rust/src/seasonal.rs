//! Seasonal people: some only work in the weeks when they are asked for (D-073). So a quiet season has
//! fewer wages to pay.
//!
//! - **The factory file** says who they are. The first ones in its list come first: whoever runs the
//!   factory only says how many, never who. The question is asked for each shift, but what is known about a
//!   week is the same for all of them, so each gets the same share of its people.
//! - **Known a week ahead**: on Monday morning the game asks for each shift how many of them come in the
//!   week after this one. Nobody is called or sent home from one day to the next.
//! - **The first week of a run** has no Monday before it. So the first morning asks for that week too.
//! - **After the last week with orders** it goes on like that, until every bike is finished.
//! - **A promise is kept**: whoever was asked for a week is paid all of it, also if there is nothing left to
//!   do after its Tuesday. Everybody else is paid until the last bike is finished (D-067).
//! - **Whoever doesn't come** gets no job and no wage, and no fact counts that person:
//!   `Floor::is_there` and `Floor::next_there`.

use crate::factory::{Factory, Shift};
use crate::floor::{Bike, BikeState, Floor};
use crate::made_up::WORKING_DAYS;
use crate::reputation::{BEST, MINUTES_PER_WEEK};
use crate::seasons::in_season;

/// The part of the factory file about them.
#[derive(Clone)]
#[cfg_attr(feature = "python", derive(pyo3::FromPyObject), pyo3(from_item_all))]
pub struct SeasonalNumbers {
    pub price_of_an_hour: u64,
    /// In an average season, by everybody.
    pub bikes_per_day: u64,
    /// The shifts that have such people, in the order of the factory file.
    pub shifts: Vec<SeasonalShift>,
}

#[derive(Clone)]
#[cfg_attr(feature = "python", derive(pyo3::FromPyObject), pyo3(from_item_all))]
pub struct SeasonalShift {
    pub shift: Shift,
    /// The first ones come first.
    pub people: Vec<usize>,
}

/// How many seasonal people come? A question for one shift, and one week: 0 is the first of the run.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct WeekOfShift {
    pub week: u64,
    /// Its place in `SeasonalNumbers::shifts`.
    pub shift: usize,
}

/// Everybody but the seasonal people: who works in a week for which nobody was asked yet.
pub fn all_but_seasonal(factory: &Factory) -> Vec<bool> {
    let mut works = vec![true; factory.numbers.workers.len()];
    let shifts = factory.numbers.seasonal.iter().flat_map(|it| &it.shifts);
    for &person in shifts.flat_map(|shift| &shift.people) {
        works[person] = false;
    }
    works
}

/// What is asked on a Monday morning. Nothing, if no orders come any more and every bike is finished.
pub fn to_plan(factory: &Factory, floor: &Floor) -> Vec<WeekOfShift> {
    let Some(rules) = &factory.numbers.seasonal else {
        return Vec::new();
    };
    if floor.now >= floor.orders_end && floor.unfinished.is_empty() {
        return Vec::new();
    }
    let this_week = floor.now / MINUTES_PER_WEEK;
    let first = if this_week == 0 { 0 } else { this_week + 1 };
    let is_open = |week: &u64| week * MINUTES_PER_WEEK < floor.closes;
    let of_week = |week| (0..rules.shifts.len()).map(move |shift| WeekOfShift { week, shift });
    (first..this_week + 2)
        .filter(is_open)
        .flat_map(of_week)
        .collect()
}

/// How many can come at most.
pub fn everybody(factory: &Factory, asked: WeekOfShift) -> usize {
    let rules = factory.numbers.seasonal.as_ref();
    rules.map_or(0, |rules| rules.shifts[asked.shift].people.len())
}

/// Of the time that people are there, so much goes into work. Chosen on tuning runs of the expert rule, for
/// both factories with seasons: with 1.0 the small one earns 2% more, and with 0.8 the mega factory 3%.
const SHARE_AT_WORK: f64 = 0.9;

/// What a boss would look at before saying how many come in this week. `SEASONAL_FACTS` are made of it.
pub struct WeekToCome {
    /// All the work of that week, in minutes of one person at speed 1.0: what this season usually brings,
    /// and what the week before should leave. How many orders will really come, nobody knows.
    pub work: f64,
    /// The part of the orders that are known now, also if most of it will be done before.
    pub known: f64,
    /// How long people are there in a week: without any seasonal people, and with all of them.
    pub always: f64,
    pub everybody: f64,
    pub season: u64,
    /// Of the bikes that are ordered and not finished.
    pub share_late: f64,
    pub is_next_week: bool,
    pub brings_orders: bool,
    /// Points, see `Floor::reputation`.
    pub reputation_lost: f64,
}

impl WeekToCome {
    /// `None`: in this factory nobody is seasonal.
    pub fn new(factory: &Factory, floor: &Floor, asked: WeekOfShift) -> Option<WeekToCome> {
        let rules = factory.numbers.seasonal.as_ref()?;
        let work = WorkOfPeople::new(factory);
        let has_orders = |week: u64| week * MINUTES_PER_WEEK < floor.orders_end;
        let usually_brings = |week: u64| {
            let bikes = in_season(WORKING_DAYS * rules.bikes_per_day, floor.season);
            if has_orders(week) { bikes as f64 } else { 0.0 }
        };
        let this_week = floor.now / MINUTES_PER_WEEK;
        // The bikes are in order of arrival: those of this week are at the end.
        let of_this_week = |bike: &&Bike| bike.order.release >= this_week * MINUTES_PER_WEEK;
        let newest = floor.bikes.iter().rev().take_while(of_this_week);
        let came = newest.filter(|bike| bike.state != BikeState::NeverCame);
        let have_come = came.count() as f64;
        let still_to_come = (usually_brings(this_week) - have_come).max(0.0);
        let unfinished = floor.unfinished.iter().map(|&place| &floor.bikes[place]);
        let known: f64 = unfinished.clone().map(|bike| work.left(bike)).sum();
        let late = unfinished.filter(|bike| bike.order.deadline < floor.now);
        let mut to_do = known + still_to_come * work.of_a_bike;
        if asked.week > this_week {
            let people = floor.works[0].iter().zip(&floor.is_ill);
            let there: Vec<bool> = people.map(|(works, is_ill)| *works && !is_ill).collect();
            let can_do = SHARE_AT_WORK * minutes_a_week(factory, &there);
            to_do = (to_do - can_do).max(0.0) + usually_brings(asked.week) * work.of_a_bike;
        }
        let everybody = vec![true; factory.numbers.workers.len()];
        Some(WeekToCome {
            work: to_do,
            known,
            always: minutes_a_week(factory, &still_here(all_but_seasonal(factory), floor)),
            everybody: minutes_a_week(factory, &still_here(everybody, floor)),
            season: floor.season,
            share_late: late.count() as f64 / floor.unfinished.len().max(1) as f64,
            is_next_week: asked.week > this_week,
            brings_orders: has_orders(asked.week),
            reputation_lost: BEST - floor.reputation,
        })
    }
}

/// The answer of whoever never learns one: enough people for the work of that week. Each shift gets the
/// same share of its seasonal people, rounded up.
pub fn enough_people(factory: &Factory, floor: &Floor, asked: WeekOfShift) -> usize {
    let Some(week) = WeekToCome::new(factory, floor, asked) else {
        return 0;
    };
    let share = (week.work / SHARE_AT_WORK - week.always) / (week.everybody - week.always);
    (share.clamp(0.0, 1.0) * everybody(factory, asked) as f64).ceil() as usize
}

/// The answer of whoever learned one, by a sum or score. 0 or more is everybody, where they all begin. From there
/// it goes down evenly: -0.5 is half of them, and -1 nobody. So a small change of a number sends one
/// person home and not all of them, and learning can go step by step.
pub fn from_score(factory: &Factory, asked: WeekOfShift, score: f64) -> usize {
    let share = (1.0 + score).clamp(0.0, 1.0);
    (share * everybody(factory, asked) as f64).round() as usize
}

/// Without those who were let go (D-078).
fn still_here(mut works: Vec<bool>, floor: &Floor) -> Vec<bool> {
    for (works, &has_left) in works.iter_mut().zip(&floor.has_left) {
        *works &= !has_left;
    }
    works
}

/// How long those who work are there in a week, all together.
fn minutes_a_week(factory: &Factory, works: &[bool]) -> f64 {
    let there = factory.numbers.workers.iter().zip(works);
    let there = there.filter(|(_, works)| **works);
    let a_day: u64 = there.map(|(it, _)| it.shift.end - it.shift.start).sum();
    (WORKING_DAYS * a_day) as f64
}

/// How long people are needed for a bike, at speed 1.0. Not the same as how long it takes: 4 people who
/// build 4 bikes together in 20 minutes work for 20 minutes on each.
struct WorkOfPeople {
    /// From this step to the end: `to_come[model][step]`. One step more than there are: 0.
    to_come: Vec<Vec<f64>>,
    /// Of an average one that is not begun.
    of_a_bike: f64,
}

impl WorkOfPeople {
    fn new(factory: &Factory) -> WorkOfPeople {
        let models = 0..factory.numbers.base_minutes.len();
        let to_come: Vec<Vec<f64>> = models.map(|model| people_from(factory, model)).collect();
        let of_all: f64 = to_come.iter().map(|from| from[0]).sum();
        WorkOfPeople {
            of_a_bike: of_all / to_come.len() as f64,
            to_come,
        }
    }

    /// The job that a bike is in now counts as done.
    fn left(&self, bike: &Bike) -> f64 {
        let next = match bike.state {
            BikeState::WaitingFor { step } | BikeState::Paused { step, .. } => step,
            BikeState::InWork { step, .. } => step + 1,
            BikeState::Blocked { next_step, .. } | BikeState::OnTheWay { next_step, .. } => {
                next_step
            }
            BikeState::Finished { .. } | BikeState::NeverCame => return 0.0,
        };
        self.to_come[bike.order.model][next]
    }
}

/// `WorkOfPeople::to_come` of one model. Each step is done by the first machine of the factory file that
/// does it.
fn people_from(factory: &Factory, model: usize) -> Vec<f64> {
    let base_minutes = &factory.numbers.base_minutes[model];
    let mut to_come = vec![0.0; base_minutes.len() + 1];
    for step in (0..base_minutes.len()).rev() {
        let mut machines = 0..factory.numbers.machine_steps.len();
        let machine = machines.find(|&machine| factory.usually_does(machine, step));
        let (Some(_), Some(machine)) = (base_minutes[step], machine) else {
            to_come[step] = to_come[step + 1]; // it needs no such step
            continue;
        };
        let people = factory.people_needed(machine) as f64 / factory.bikes_at_once(machine) as f64;
        let minutes = factory.usual_job(machine, model, step).unwrap_or(0.0);
        to_come[step] = people * minutes + to_come[factory.last_step(machine, step) + 1];
    }
    to_come
}
