//! Makes up runs: weeks of orders (D-061), how long each step really takes, and what breaks. The one
//! place where they are drawn, for Python and for the browser.
//!
//! A run comes from one of four pools, and number 3 of a pool is always the same run. The name of
//! the pool is part of the name of all its luck, so no number of one pool can give a run of another.

use crate::changes::{self, Change};
use crate::factory::{Breakdown, Factory, MINUTES_PER_DAY, Order};
use crate::hiring::{self, Hiring};
use crate::illness::{Illness, IllnessNumbers, illnesses};
use crate::learned_speeds::Finished;
use crate::luck::Luck;
use crate::seasons::{self, Demand, OrdersVary};
use crate::simulator::monday::Boss;
use crate::simulator::{FromTheBoss, Plan, Simulation};
use crate::surprises::{self, Surprises};
use crate::value::Value;
use crate::world::{SurpriseNumbers, World};
use std::sync::Arc;

pub const WORKING_DAYS: u64 = 5; // in a week
pub const WEEKS: u64 = 3; // with new orders, one after the other, in each run
pub const DAYS_TO_FINISH: u64 = 11; // after them, without new orders. Then nearly every bike is done

/// What to make up, for one factory: a model, a machine or a colour is its place in a list.
#[cfg_attr(feature = "python", derive(pyo3::FromPyObject), pyo3(from_item_all))]
pub struct LuckNumbers {
    pub models: u64,
    pub colours: u64,
    pub steps: usize,
    pub open_minutes: u64,
    pub bikes_per_day: u64,
    /// Bikes in an order, and how many orders of that size there are for those of the other sizes.
    pub orders_by_size: Vec<(u64, u64)>,
    pub percent_on_monday_morning: f64,
    /// Minutes after the opening, on each day.
    pub last_arrival: u64,
    pub rush_percent: f64,
    pub due_after_working_days: DueAfter,
    pub step_time_variation_percent: f64,
    pub machines: u64,
    pub breakdowns: Vec<BreakdownSize>,
    /// `None`: every week brings as many bikes, and all models equally. Left out of the files of the
    /// website then.
    #[cfg_attr(feature = "python", pyo3(default))]
    pub orders_vary: Option<OrdersVary>,
    /// `None`: nobody is ever ill. Left out like the one above.
    #[cfg_attr(feature = "python", pyo3(default))]
    pub illness: Option<IllnessNumbers>,
    /// `None`: the world stays as it is (`world.rs`). Left out like those above.
    #[cfg_attr(feature = "python", pyo3(default))]
    pub surprises: Option<SurpriseNumbers>,
}

impl LuckNumbers {
    pub fn who_is_ill(&self, days: u64, whose: &str) -> Vec<Illness> {
        let numbers = self.illness.as_ref();
        numbers.map_or(Vec::new(), |numbers| illnesses(numbers, days, whose))
    }
}

/// The shortest and the longest wait. Rush orders have the same in all kinds of runs.
#[cfg_attr(feature = "python", derive(pyo3::FromPyObject), pyo3(from_item_all))]
pub struct DueAfter {
    pub calm: (f64, f64),
    pub normal: (f64, f64),
    pub hard: (f64, f64),
    pub rush: (f64, f64),
}

/// Small, medium or large: the shortest and the longest of each, in minutes.
#[cfg_attr(feature = "python", derive(pyo3::FromPyObject), pyo3(from_item_all))]
pub struct BreakdownSize {
    pub average_per_day: f64,
    pub hands_on_minutes: (u64, u64),
    pub wait_for_part_minutes: (u64, u64),
}

#[derive(Clone, Copy, PartialEq)]
pub enum Pool {
    /// What the methods learn from.
    Training,
    /// To compare settings.
    Tuning,
    /// For the results.
    Test,
    /// What visitors watch.
    Website,
}

impl Pool {
    pub fn called(name: &str) -> Result<Pool, String> {
        Ok(match name {
            "training" => Pool::Training,
            "tuning" => Pool::Tuning,
            "test" => Pool::Test,
            "website" => Pool::Website,
            _ => {
                return Err(format!(
                    "unknown pool '{name}' (known: training, tuning, test, website)"
                ));
            }
        })
    }

    fn name(self) -> &'static str {
        match self {
            Pool::Training => "training",
            Pool::Tuning => "tuning",
            Pool::Test => "test",
            Pool::Website => "website",
        }
    }

    /// During a training there are no test runs, and without one no training runs: this is what
    /// keeps the results honest, so it is checked here, where nobody gets around it.
    pub(crate) fn allows(self, number: u64, during_a_training: bool) -> Result<(), String> {
        if self == Pool::Test && during_a_training {
            return Err(format!(
                "test run {number} was asked for during training. Test runs are only for the \
                 results: train on training runs, compare settings on the \"tuning\" pool"
            ));
        }
        if self == Pool::Training && !during_a_training {
            return Err(
                "training runs are only made inside `with training(factory) as runs:`, which \
                 keeps the test runs closed meanwhile"
                    .into(),
            );
        }
        Ok(())
    }

    /// The name of all the luck of this run.
    pub fn whose(self, number: u64) -> String {
        format!("{} {number}", self.name())
    }
}

/// How much time the customers give.
#[derive(Clone, Copy)]
pub enum Kind {
    Calm,
    Normal,
    Hard,
}

impl Kind {
    pub fn called(name: &str) -> Result<Kind, String> {
        Ok(match name {
            "calm" => Kind::Calm,
            "normal" => Kind::Normal,
            "hard" => Kind::Hard,
            _ => {
                return Err(format!("unknown kind '{name}' (known: calm, normal, hard)"));
            }
        })
    }
}

/// Everything that is decided before anybody chooses, so every method meets the same.
pub struct MadeUpRun {
    pub orders: Vec<BikesOrdered>,
    /// `percents[bike][step]`, see `step_times`. The bikes are in the order of `orders`.
    pub percents: Vec<Vec<u64>>,
    pub breakdowns: Vec<Breakdown>,
    pub illnesses: Vec<Illness>,
    /// Of a what-if. Else none.
    pub surprises: Surprises,
    /// What happens in the world of a long run (`world.rs`). Empty in all others.
    pub world: World,
    /// Those with orders and those to finish.
    pub days: u64,
    /// See `seasons.rs`.
    pub season: u64,
    /// Only a long run (`long_run.rs`): `season` of each of its weeks. It ends with its last day with
    /// orders, and nobody in the factory knows when that is.
    pub seasons_of_weeks: Option<Vec<u64>>,
    /// Whose luck all of it is.
    pub whose: String,
}

/// What one customer wants: some bikes that are all the same.
#[derive(Clone)]
pub struct BikesOrdered {
    pub quantity: u64,
    pub each: Order,
    /// From 0.01 to 100: the order only comes if the reputation is at least that high (D-066). Drawn in
    /// every factory, and only looked at where there is such a rule.
    pub needs_reputation: f64,
}

impl MadeUpRun {
    /// `days` days of orders, then some without, to finish what is left.
    ///
    /// A shorter run begins like the longer one. The same number is the same run on calm, normal and
    /// hard: only the deadlines move, and not those of the rush orders.
    ///
    /// Which pool may be asked for when: see `Pool::allows`.
    pub fn new(
        numbers: &LuckNumbers,
        pool: Pool,
        number: u64,
        kind: Kind,
        days: u64,
        during_a_training: bool,
    ) -> Result<MadeUpRun, String> {
        pool.allows(number, during_a_training)?;
        let whose = pool.whose(number);
        let vary = numbers.orders_vary.as_ref();
        let season = vary.map_or(seasons::USUAL, |vary| vary.season(&whose));
        let usual = WORKING_DAYS * numbers.bikes_per_day;
        let demand = |week| {
            vary.map_or(Demand::usual(usual), |vary| {
                vary.week(season, usual, numbers.models, &whose, week)
            })
        };
        let mut run = MadeUpRun::drawn(numbers, kind, days, DAYS_TO_FINISH, whose.clone(), demand);
        run.season = season;
        Ok(run)
    }

    /// The luck of a run: the orders of `days` days, as much each week as `demand` says, and all that
    /// happens in them and in the days to finish. The season is for the caller to say.
    pub(crate) fn drawn(
        numbers: &LuckNumbers,
        kind: Kind,
        days: u64,
        days_to_finish: u64,
        whose: String,
        demand: impl Fn(u64) -> Demand,
    ) -> MadeUpRun {
        // Each week of orders has luck of its own, and so have the reputations that they need. The
        // step times have one for the whole run, and so has each size of breakdown.
        let mut orders = Vec::new();
        for week in 0..days.div_ceil(WORKING_DAYS) {
            let demand = demand(week);
            let luck = Luck::of(&format!("orders of {whose}, week {week}"));
            let needs = Luck::of(&format!(
                "reputation for the orders of {whose}, week {week}"
            ));
            orders.extend(week_of_orders(numbers, kind, week, demand, luck, needs));
        }
        orders.retain(|order| order.each.release < days * MINUTES_PER_DAY);
        let bikes = orders.iter().map(|order| order.quantity as usize).sum();
        let varies = numbers.step_time_variation_percent;
        MadeUpRun {
            percents: step_times(bikes, numbers.steps, varies, &whose),
            breakdowns: breakdowns(
                &numbers.breakdowns,
                numbers.machines,
                numbers.open_minutes,
                days,
                &whose,
            ),
            illnesses: numbers.who_is_ill(days + days_to_finish, &whose),
            surprises: Surprises::default(),
            world: World::default(),
            days: days + days_to_finish,
            season: seasons::USUAL,
            seasons_of_weeks: None,
            whose,
            orders,
        }
    }

    /// The first so many days of the run can bring orders.
    pub fn days_with_orders(&self) -> u64 {
        match self.seasons_of_weeks {
            Some(_) => self.days,
            None => self.days - DAYS_TO_FINISH,
        }
    }

    /// The same run, but all this happens in it. The rush orders come after the others in the lists, and then
    /// the orders that were said one by one. Both have luck of their own, so nothing else changes, also not
    /// the step times of one said order when another one is said after it.
    pub fn surprise(&mut self, numbers: &LuckNumbers, surprises: Surprises) {
        let whose = format!("more rush orders of {}", self.whose);
        let mut luck = Luck::of(&whose);
        let first = self.orders.len();
        for more in &surprises.rush_orders {
            for _ in 0..more.how_many {
                let quantity = size_of_an_order(&numbers.orders_by_size, &mut luck);
                let models = Demand::usual(quantity);
                let wait = numbers.due_after_working_days.rush;
                self.orders.push(BikesOrdered {
                    quantity,
                    each: one_bike(numbers, more.minute, true, wait, &models, &mut luck),
                    needs_reputation: 0.0,
                });
            }
        }
        let bikes = self.orders[first..].iter().map(|it| it.quantity as usize);
        let varies = numbers.step_time_variation_percent;
        let percents = step_times(bikes.sum(), numbers.steps, varies, &whose);
        self.percents.extend(percents);
        let new = surprises.new_orders.iter();
        let bikes = new.clone().map(|it| it.quantity as usize).sum();
        let whose = format!("new orders of {}", self.whose);
        self.percents
            .extend(step_times(bikes, numbers.steps, varies, &whose));
        self.orders.extend(new.map(|order| BikesOrdered {
            quantity: order.quantity,
            each: order.each.clone(),
            needs_reputation: 0.0,
        }));
        for broken in &surprises.breaks {
            let about = &numbers.breakdowns[broken.size];
            let (machine, minute) = (broken.machine, broken.minute);
            let mut luck = Luck::of(&format!(
                "breakdown of machine {machine} at {minute} in {}",
                self.whose
            ));
            let (work, wait) = (about.hands_on_minutes, about.wait_for_part_minutes);
            // Before one that would happen by itself in the same minute: that one then has no effect.
            let place = self.breakdowns.partition_point(|it| it.minute < minute);
            self.breakdowns.insert(
                place,
                Breakdown {
                    minute,
                    machine,
                    size: broken.size,
                    hands_on_minutes: luck.between(work.0, work.1),
                    wait_for_part_minutes: luck.between(wait.0, wait.1),
                },
            );
        }
        self.surprises = surprises;
    }

    /// The same run, but with what these sentences say (`surprises.rs`). `file`: of the factory. Ask once,
    /// with all sentences: the machines of those that are not said stay as they are.
    pub fn what_if(
        &mut self,
        numbers: &LuckNumbers,
        file: &Value,
        changes: &[String],
    ) -> Result<(), String> {
        let days_with_orders = self.days_with_orders();
        self.surprise(numbers, surprises::read(file, changes, days_with_orders)?);
        Ok(())
    }

    /// The run at its first choice.
    pub fn start(&self, factory: Factory) -> Result<Simulation, String> {
        self.start_with(Vec::new(), Hiring::default(), factory)
    }

    /// The same, with what a boss says: machines to buy, move and sell, people to hire and let go, and
    /// jobs of the past.
    pub fn start_of_a_boss(
        &self,
        factory: Factory,
        changes: Vec<Change>,
        hiring: Hiring,
        past_jobs: Vec<Finished>,
        director: Option<Arc<Boss>>,
    ) -> Result<Simulation, String> {
        // For the simulator each bike is an order of its own.
        let of_one = |order: &BikesOrdered| vec![order.each.clone(); order.quantity as usize];
        let bikes = self.orders.iter().flat_map(of_one).collect();
        let needs = |order: &BikesOrdered| vec![order.needs_reputation; order.quantity as usize];
        let needs = self.orders.iter().flat_map(needs).collect();
        let (percents, breakdowns) = (self.percents.clone(), self.breakdowns.clone());
        let plan = Plan {
            days: self.days,
            days_with_orders: self.days_with_orders(),
            season: self.season,
            illnesses: self.illnesses.clone(),
            seasons_of_weeks: self.seasons_of_weeks.clone(),
        };
        let from_the_boss = FromTheBoss {
            changes,
            past_jobs,
            surprises: self.surprises.clone(),
            hiring,
            world: self.world.clone(),
            director,
        };
        Simulation::of_a_boss(
            factory,
            from_the_boss,
            bikes,
            percents,
            breakdowns,
            needs,
            plan,
        )
    }

    /// The same, and the boss does what the file of the factory plans (`changes.rs`).
    pub fn start_as_planned(&self, factory: Factory, file: &Value) -> Result<Simulation, String> {
        let days = (self.days, self.days_with_orders());
        let lines = changes::planned_in(file);
        let changes = changes::read(file, &lines, days, &self.whose)?;
        let hiring = hiring::read(file, &lines, self.days, &self.whose)?;
        self.start_with(changes, hiring, factory)
    }

    fn start_with(
        &self,
        changes: Vec<Change>,
        hiring: Hiring,
        factory: Factory,
    ) -> Result<Simulation, String> {
        self.start_of_a_boss(factory, changes, hiring, Vec::new(), None)
    }
}

/// Five days, the orders by time. Most of them are there on Monday morning, the others come at any
/// moment. `week` counts from 0.
pub(crate) fn week_of_orders(
    numbers: &LuckNumbers,
    kind: Kind,
    week: u64,
    demand: Demand,
    mut luck: Luck,
    mut needs: Luck,
) -> Vec<BikesOrdered> {
    let due = &numbers.due_after_working_days;
    let usual = match kind {
        Kind::Calm => due.calm,
        Kind::Normal => due.normal,
        Kind::Hard => due.hard,
    };
    let monday = week * WORKING_DAYS * MINUTES_PER_DAY;
    let mut orders = Vec::new();
    let mut bikes_to_come = demand.bikes;
    while bikes_to_come > 0 {
        let quantity = size_of_an_order(&numbers.orders_by_size, &mut luck).min(bikes_to_come);
        bikes_to_come -= quantity;
        let release = if luck.happens(numbers.percent_on_monday_morning) {
            monday
        } else {
            let day = luck.below(WORKING_DAYS);
            monday + day * MINUTES_PER_DAY + luck.between(1, numbers.last_arrival)
        };
        let rush = luck.happens(numbers.rush_percent);
        let wait = if rush { due.rush } else { usual };
        orders.push(BikesOrdered {
            quantity,
            each: one_bike(numbers, release, rush, wait, &demand, &mut luck),
            needs_reputation: needs.between(1, 10_000) as f64 / 100.0,
        });
    }
    // Those of the same minute stay as they were drawn.
    orders.sort_by_key(|order| order.each.release);
    orders
}

/// A bike of an order that comes at this minute. `wait`: the shortest and the longest, in working days.
pub(crate) fn one_bike(
    numbers: &LuckNumbers,
    release: u64,
    rush: bool,
    (shortest, longest): (f64, f64),
    demand: &Demand,
    luck: &mut Luck,
) -> Order {
    // The same luck on calm, normal and hard: the shortest wait of one is that of the others.
    let wait = shortest + luck.share() * (longest - shortest);
    let wait = (wait * numbers.open_minutes as f64).round().max(1.0) as u64;
    Order {
        model: demand.model(numbers.models, luck),
        release,
        deadline: after_open_minutes(numbers.open_minutes, release, wait),
        colour: Some(luck.below(numbers.colours) as usize),
        rush,
    }
}

fn size_of_an_order(orders_by_size: &[(u64, u64)], luck: &mut Luck) -> u64 {
    let of_all_sizes = orders_by_size.iter().map(|(_, how_many)| how_many).sum();
    let mut place = luck.below(of_all_sizes);
    for &(size, how_many) in orders_by_size {
        if place < how_many {
            return size;
        }
        place -= how_many;
    }
    1 // never: the place is below the sum of them all
}

/// The minute when the factory has been open for `wait` (1 or more) minutes since `minute`.
///
/// Nights don't count (D-028): 120 minutes from 23:00 is 09:00 the next day. A wait that ends just at
/// closing ends at midnight, not the next morning.
pub(crate) fn after_open_minutes(open_each_day: u64, minute: u64, wait: u64) -> u64 {
    let (day, today) = (minute / MINUTES_PER_DAY, minute % MINUTES_PER_DAY);
    let last = today + wait - 1;
    (day + last / open_each_day) * MINUTES_PER_DAY + last % open_each_day + 1
}

/// How much longer or shorter than planned each step of each bike really takes, in percent (D-025).
///
/// Drawn before the run starts, so the luck is the same whoever chooses. 100 on average, with the
/// typical gap of the factory file. Never below 1 nor above 199: cutting both ends at the same
/// distance keeps the average. `whose` luck it is.
pub fn step_times(bikes: usize, steps: usize, typical_gap: f64, whose: &str) -> Vec<Vec<u64>> {
    let mut luck = Luck::of(&format!("step times of {whose}"));
    let mut two = [0.0; 2];
    let mut used = 2;
    let mut percent = || {
        if used == 2 {
            two = luck.two_distances();
            used = 0;
        }
        used += 1;
        let percent = 100.0 + typical_gap * two[used - 1];
        percent.round().clamp(1.0, 199.0) as u64
    };
    let mut of_a_bike = || (0..steps).map(|_| percent()).collect();
    (0..bikes).map(|_| of_a_bike()).collect()
}

/// What breaks during `days` days in a row, by time (D-023). Drawn before the run starts.
///
/// Each size comes as often as the factory file says on average, at any minute when the factory is
/// open, on any machine. A longer run begins with the same breakdowns. `whose` luck it is.
pub fn breakdowns(
    sizes: &[BreakdownSize],
    machines: u64,
    open_minutes: u64,
    days: u64,
    whose: &str,
) -> Vec<Breakdown> {
    let mut breakdowns = Vec::new();
    for (size, about) in sizes.iter().enumerate() {
        if about.average_per_day <= 0.0 {
            continue;
        }
        let mut luck = Luck::of(&format!("breakdowns of size {size} of {whose}"));
        // In opening days: 1.5 is the middle of the second day. The time from one breakdown to the
        // next is drawn so that any moment is as likely as any other.
        let mut moment = luck.time_until(about.average_per_day);
        while moment < days as f64 {
            let (day, today) = (moment.floor(), moment.fract());
            let minute = (today * open_minutes as f64) as u64;
            let (work, wait) = (about.hands_on_minutes, about.wait_for_part_minutes);
            breakdowns.push(Breakdown {
                minute: day as u64 * MINUTES_PER_DAY + minute,
                machine: luck.below(machines) as usize,
                size,
                hands_on_minutes: luck.between(work.0, work.1),
                wait_for_part_minutes: luck.between(wait.0, wait.1),
            });
            moment += luck.time_until(about.average_per_day);
        }
    }
    breakdowns.sort_by_key(|breakdown| breakdown.minute);
    breakdowns
}

#[cfg(test)]
mod tests {
    use super::after_open_minutes;

    #[test]
    fn a_deadline_counts_the_hours_the_factory_is_open() {
        // Open from 08:00 to 24:00. The example of D-028: 60 min of work, twice, asked at 23:00.
        assert_eq!(after_open_minutes(960, 15 * 60, 120), 1440 + 60); // 09:00 the next day
        assert_eq!(after_open_minutes(960, 15 * 60, 60), 16 * 60); // midnight, not 08:00
        // 23:00 on day 1 + 1 h + two whole days of 16 h + 1 h: 09:00 on day 4.
        let later = after_open_minutes(960, 15 * 60, 34 * 60);
        assert_eq!(later, 3 * 1440 + 60);
    }
}
