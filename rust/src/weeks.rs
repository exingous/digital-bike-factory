//! A second, quick factory that goes week by week (D-078): a director will practise in it millions of times,
//! long before a plan is played in the real one. It takes a factory file, the orders of a long run
//! (`long_run.rs`) and a plan in the sentences of the real one, and says what a week earns.
//!
//! Prices, wages, late costs, reputation, delivery weeks and who is hired or let go are those of the real
//! factory: the same functions are asked. What is rough is the floor. Each week:
//!
//! - **Orders** come if the reputation is high enough. They wait as one backlog, by the day when they are due.
//! - **Work**: each step has the minutes that its machines and the people who know it can give in the week,
//!   shift by shift. A breakdown and illness take their average share. Where the factory may convert
//!   machines, idle ones of a family help a busy step of it.
//! - **Moves**: a machine gives no minutes while it stands still. Nobody walks in the real factory, only the
//!   carts drive, so a shorter way saves no time of people: bikes are sooner at their next step, and that
//!   much more of the new ones are done in the same week.
//! - **Who is served**: bikes that are still in time, the most urgent first, then the late ones. A bike is
//!   finished as far as the fullest of its steps allows.
//! - **Money**: a finished bike brings its price less its material, energy and what it costs late. What
//!   is not finished at the end only costs what its delay costs: its material counts as money, as in the
//!   real factory. Wages, rent, machines and people cost as there.
//!
//! What the floor really does is in a few fitted numbers (`Fitted`), measured with one kind of floor.
//! Left out: who knows how fast anybody is, lessons (new people are as fast as the others from their first
//! day), kinds of parts and surprises. Large machines count like ordinary ones.

use crate::changes::{self, Change, Doing, Now};
use crate::factory::{MINUTES_PER_DAY, Order, Shift};
use crate::hiring::{self, HiringRules, Request};
use crate::made_up::{MadeUpRun, WORKING_DAYS};
use crate::map::FloorMap;
use crate::money::{self, MoneyNumbers};
use crate::numbers;
use crate::reputation::ReputationRules;
use crate::simulator::Event;
use crate::value::Value;
use std::collections::BTreeMap;

/// The numbers that stand for a floor, and whose floor was measured (`research_notes/weeks/`).
#[derive(Clone, Copy)]
pub struct Fitted {
    pub floor: &'static str,
    /// This share of the paid time of people becomes work: the rest is waiting, walking and changing over.
    pub people_at_work: f64,
    /// This share of the time of a machine that is not broken can be used.
    pub machines_at_work: f64,
    /// This share of the idle time of a family of machines goes to the step of it that has too much to do.
    pub idle_converted: f64,
    /// This share of the bikes that are ordered in a week can be finished in that week.
    pub done_in_the_same_week: f64,
    /// A bike costs so many dollars beside material and energy: colour changes, conversions, overtime and
    /// urgent repairs.
    pub other_costs_of_a_bike: f64,
    /// Material limits the bikes of a week, because what is on its way takes room in the warehouse too: so
    /// much of what the warehouse would feed if each material came just as it is used up.
    pub material_at_work: f64,
}

/// The expert rule with the settings of `data/expert-rule-with-everything.json`, fitted on 120 made-up
/// factories with `research_notes/weeks/weeks.py fit`.
pub const EXPERT_RULE: Fitted = Fitted {
    floor: "expert rule",
    people_at_work: 0.80,
    machines_at_work: 0.96,
    idle_converted: 1.0,
    done_in_the_same_week: 0.78,
    other_costs_of_a_bike: 16.6,
    material_at_work: 0.84,
};

/// The same floor, for trying ideas from a Monday (`simulator/monday.rs`). `EXPERT_RULE` was fitted on what
/// whole runs earn, and it gets wrong what one more machine or person brings: it says that people are short
/// where machines are, and its gains had nothing to do with the real ones. These three numbers were chosen
/// on the gains of single ideas in 8 tuning factories (runs 1001 to 1008).
pub const EXPERT_RULE_FOR_IDEAS: Fitted = Fitted {
    people_at_work: 0.9,
    machines_at_work: 0.75,
    idle_converted: 0.5,
    ..EXPERT_RULE
};

/// Each fitted number, in the order of `Fitted`: its name, its lowest and highest value, and where a fit
/// starts.
pub const FITTED: [(&str, f64, f64, f64); 6] = [
    ("people_at_work", 0.5, 1.0, 0.85),
    ("machines_at_work", 0.5, 1.0, 0.85),
    ("idle_converted", 0.0, 1.0, 0.5),
    ("done_in_the_same_week", 0.0, 1.0, 0.5),
    ("other_costs_of_a_bike", 0.0, 40.0, 5.0),
    ("material_at_work", 0.4, 2.0, 1.0),
];

impl Fitted {
    /// `numbers` in the order of `FITTED`.
    pub fn of(numbers: &[f64]) -> Fitted {
        let at = |place: usize| numbers.get(place).copied().unwrap_or(FITTED[place].3);
        Fitted {
            floor: "a fit",
            people_at_work: at(0),
            machines_at_work: at(1),
            idle_converted: at(2),
            done_in_the_same_week: at(3),
            other_costs_of_a_bike: at(4),
            material_at_work: at(5),
        }
    }
}

/// A factory on a Monday morning, for a play that begins there (`simulator/monday.rs`): what everybody sees
/// in it. Nothing here tells what comes later.
pub struct Morning {
    /// Counted from 0.
    pub week: u64,
    pub reputation: f64,
    /// The bikes that wait or are late.
    pub bikes: Vec<HalfDone>,
    /// Who works here: the shift, and the speed at each step, 0 if not known.
    pub people: Vec<((u64, u64), Vec<f64>)>,
    /// Who is hired and not there yet: the week of the first day, the step, the shift.
    pub newcomers: Vec<(u64, usize, Shift)>,
    pub past: hiring::Past,
    /// Wages and material of today against those of the file: 1 is as there.
    pub wages: f64,
    pub material: f64,
}

/// A bike that is ordered and not finished.
pub struct HalfDone {
    pub model: usize,
    /// The first step that is still to be done: the number of steps, if none is.
    pub next_step: usize,
    pub due_day: usize,
    /// What it brings, in cents.
    pub price: u64,
}

/// A factory and its orders, read once: then any number of plans can be played in it.
#[derive(Clone)]
pub struct InWeeks {
    file: Value,
    /// Measured once, for all plans.
    map: Option<FloorMap>,
    whose: String,
    weeks: u64,
    open_minutes: u64,
    /// How fast a cart drives. 0 in a factory without carts.
    metres_per_minute: u64,
    /// Minutes of work at each step, of each model.
    minutes: Vec<Vec<f64>>,
    /// The same without the steps that a model skips: step and minutes.
    own_steps: Vec<Vec<(usize, f64)>>,
    /// The orders of each week.
    orders: Vec<Vec<Ordered>>,
    /// What a week brings, in percent of usual.
    levels: Vec<u64>,
    machines: Vec<usize>,
    families: Vec<Vec<usize>>,
    people: Vec<Person>,
    money: MoneyNumbers,
    reputation: Option<ReputationRules>,
    hiring: Option<HiringRules>,
    /// Share of the days that a person is ill.
    ill: f64,
    /// Share of the opening time that a machine is broken.
    broken: f64,
    /// What the parts of the repairs of one machine cost in a day, in cents.
    repair_parts_a_day: f64,
    /// Bikes of a week that the warehouse would feed, if each material came just as it is used up. Without
    /// stock: no end.
    bikes_of_material: f64,
    /// The energy of one bike of each model, in cents.
    energy: Vec<f64>,
}

/// The bikes of one model that are ordered in one week and due on one day. So many orders are added up once,
/// and not in every play.
#[derive(Clone)]
struct Ordered {
    model: usize,
    due_day: usize,
    /// One for each order, the lowest need of a reputation first.
    up_to: Vec<UpTo>,
}

/// The reputation that an order needs, and the bikes and cents of all orders up to it.
#[derive(Clone, Copy)]
struct UpTo {
    needs: f64,
    bikes: f64,
    sales: f64,
}

impl Ordered {
    /// The bikes that come with this reputation, and what they bring.
    fn with(&self, reputation: f64) -> (f64, f64) {
        let come = self
            .up_to
            .partition_point(|order| order.needs <= reputation);
        let last = come.checked_sub(1).map(|last| self.up_to[last]);
        last.map_or((0.0, 0.0), |last| (last.bikes, last.sales))
    }
}

#[derive(Clone)]
struct Person {
    /// Minutes after the opening.
    shift: (u64, u64),
    /// Of each step: 0 if this person doesn't know it.
    speeds: Vec<f64>,
}

/// What is to be done with one plan: the sentences, read as the real factory reads them.
pub struct Plan {
    changes: Vec<Change>,
    people: Vec<(u64, Request)>,
}

/// A plan that has been played. Money in the currency of the file.
pub struct Played {
    pub profit_a_week: f64,
    /// Share of the finished bikes that were out in time.
    pub on_time: f64,
    pub bikes_done: f64,
}

/// The bikes that are due on one day and not finished, of each model.
#[derive(Clone, Default)]
struct Due {
    bikes: Vec<f64>,
    /// Of them, ordered this week.
    new: Vec<f64>,
    /// What all of them bring, in cents.
    sales: Vec<f64>,
}

/// Where a play is: all that one week leaves to the next.
#[derive(Clone)]
pub struct State {
    /// The week where the play began, and the next one to play. A play from a Monday of a real run counts
    /// weeks and days as that run does.
    first: usize,
    week: usize,
    reputation: f64,
    /// By the day when the bikes are due. Nothing is due more than a few weeks after the last order.
    backlog: Vec<Due>,
    /// The days of the backlog that have ever had bikes: from the oldest one with bikes to the last one.
    /// Only those are looked at, which keeps a play quick.
    oldest: usize,
    end: usize,
    due_in_week: Vec<f64>,
    in_time_in_week: Vec<f64>,
    people: Vec<Person>,
    groups: Vec<Group>,
    /// The week when they start.
    newcomers: Vec<(u64, Request)>,
    past: hiring::Past,
    tally: Tally,
}

/// What the weeks so far brought and cost.
#[derive(Clone, Default)]
struct Tally {
    cents: f64,
    done_bikes: f64,
    bikes_in_time: f64,
    /// The pay of those who were hired, less that of those who left, in cents until the end.
    more_wages: f64,
}

impl State {
    /// Nothing ordered, nothing done.
    fn new(factory: &InWeeks, week: usize, reputation: f64, people: Vec<Person>) -> State {
        let days = (factory.weeks * WORKING_DAYS) as usize;
        let weeks = factory.weeks as usize + 8;
        State {
            first: week,
            week,
            reputation,
            backlog: vec![Due::default(); days + 40],
            oldest: week * WORKING_DAYS as usize,
            end: 0,
            due_in_week: vec![0.0; weeks],
            in_time_in_week: vec![0.0; weeks],
            groups: grouped(&people),
            people,
            newcomers: Vec::new(),
            past: hiring::Past::default(),
            tally: Tally::default(),
        }
    }

    /// Adds bikes to the backlog. The day where they went.
    fn put(&mut self, day: usize, model: usize, models: usize, bikes: f64, sales: f64) -> usize {
        let due = day.min(self.backlog.len() - 1);
        let its = &mut self.backlog[due];
        if its.bikes.is_empty() {
            its.bikes = vec![0.0; models];
            its.new = vec![0.0; models];
            its.sales = vec![0.0; models];
        }
        its.bikes[model] += bikes;
        its.sales[model] += sales;
        self.end = self.end.max(due + 1);
        self.oldest = self.oldest.min(due);
        if let Some(in_week) = self.due_in_week.get_mut(due / WORKING_DAYS as usize) {
            *in_week += bikes;
        }
        due
    }
}

impl Due {
    /// How many of each model could be built in this week, of which `same_week` of the new ones.
    fn ready(&self, same_week: f64) -> impl Iterator<Item = f64> + '_ {
        let of_each = self.bikes.iter().zip(&self.new);
        of_each.map(move |(bikes, new)| bikes - new * (1.0 - same_week))
    }
}

impl InWeeks {
    /// `run`: a long one, of whole weeks (`long_run.rs`).
    pub fn new(file: &Value, run: &MadeUpRun) -> Result<InWeeks, String> {
        let numbers = numbers::of_factory(file);
        if !numbers.at("money").is_there() {
            return Err("the factory file needs `money`".into());
        }
        let Some(levels) = run.seasons_of_weeks.clone() else {
            return Err("only a long run goes week by week".into());
        };
        let money = MoneyNumbers::of(numbers.at("money"));
        let open_minutes = numbers.at("open_minutes").whole();
        let steps = file.at("steps").list().len();
        let each_step = |list: &Value| -> Vec<f64> {
            let all = list.list().iter().map(Value::number);
            all.chain(std::iter::repeat(0.0)).take(steps).collect()
        };
        let mut machines = vec![0; steps];
        for step in numbers.at("machine_steps").list() {
            machines[step.whole() as usize] += 1;
        }
        let person = |worker: &Value| Person {
            shift: (
                worker.at("shift").at("start").whole(),
                worker.at("shift").at("end").whole(),
            ),
            speeds: each_step(worker.at("speeds")),
        };
        let families = numbers.at("conversions").at("families").list().iter();
        let families = families
            .map(|family| family.list().iter().map(|step| step.whole() as usize))
            .map(Iterator::collect);
        let reputation = Some(numbers.at("reputation")).filter(|rules| rules.is_there());
        let reputation = reputation.map(|rules| ReputationRules {
            starts_at: rules.at("starts_at").number(),
            falls_if_all_are_late: rules.at("falls_if_all_are_late").number(),
            rises_if_none_is_late: rules.at("rises_if_none_is_late").number(),
            bikes_per_day: rules.at("bikes_per_day").whole(),
        });
        // The average breakdowns of a day, spread over the machines of the file.
        let luck = numbers::of_luck(file);
        let number_of_machines = machines.iter().sum::<usize>().max(1) as f64;
        let (mut lost, mut parts) = (0.0, 0.0);
        for (size, about) in luck.at("breakdowns").list().iter().enumerate() {
            let middle = |name| about.at(name).list().iter().map(Value::number).sum::<f64>() / 2.0;
            let a_day = about.at("average_per_day").number() / number_of_machines;
            lost += a_day * (middle("hands_on_minutes") + middle("wait_for_part_minutes"));
            parts += a_day * money.repair_parts.get(size).copied().unwrap_or(0) as f64;
        }

        let weeks = run.days / WORKING_DAYS;
        let orders = by_week(run, weeks, &money);
        let minutes = numbers.at("base_minutes").list().iter();
        let minutes: Vec<Vec<f64>> = minutes.map(each_step).collect();
        let mut made = InWeeks {
            file: file.clone(),
            map: changes::map_of(file),
            whose: run.whose.clone(),
            weeks,
            open_minutes,
            metres_per_minute: file.at("map").at("metres_per_minute").whole(),
            own_steps: minutes.iter().map(|it| own_steps(it)).collect(),
            minutes,
            orders,
            levels,
            machines,
            families: families.collect(),
            people: numbers.at("workers").list().iter().map(person).collect(),
            reputation,
            hiring: hiring::rules(file),
            ill: file.at("illness").at("days_a_year").number() / (52 * WORKING_DAYS) as f64,
            broken: (lost / open_minutes as f64).min(0.9),
            repair_parts_a_day: parts,
            bikes_of_material: bikes_of_material(file),
            energy: Vec::new(),
            money,
        };
        made.energy = made.minutes.iter().map(|it| made.energy_of(it)).collect();
        Ok(made)
    }

    /// The energy of a bike that needs these minutes, in cents.
    fn energy_of(&self, minutes: &[f64]) -> f64 {
        minutes.iter().sum::<f64>() * self.money.energy_for_a_machine_hour as f64 / 60.0
    }

    /// Makes this factory the one of a morning, with its prices and wages, and says where a play from there
    /// begins. A bike with steps behind it counts as a model of its own, which only needs the steps that are
    /// left. Its material still costs when it is finished, because material counts as money until then.
    pub fn from_morning(&mut self, morning: &Morning) -> State {
        let of = |cents: u64, factor: f64| (cents as f64 * factor).round() as u64;
        for material in &mut self.money.materials {
            *material = of(*material, morning.material);
        }
        self.money.each_day.wages = of(self.money.each_day.wages, morning.wages);
        if let Some(rules) = &mut self.hiring {
            rules.price_of_an_hour = of(rules.price_of_an_hour, morning.wages);
        }

        let mut half_done = BTreeMap::new();
        let kinds: Vec<usize> = morning
            .bikes
            .iter()
            .map(|bike| {
                if bike.next_step == 0 {
                    return bike.model;
                }
                *half_done
                    .entry((bike.model, bike.next_step))
                    .or_insert_with(|| {
                        let mut minutes = self.minutes[bike.model].clone();
                        minutes[..bike.next_step].fill(0.0);
                        self.add_kind(bike.model, minutes)
                    })
            })
            .collect();

        let people = morning.people.iter().map(|(shift, speeds)| Person {
            shift: *shift,
            speeds: speeds.clone(),
        });
        let week = morning.week as usize;
        let mut state = State::new(self, week, morning.reputation, people.collect());
        for (bike, kind) in morning.bikes.iter().zip(kinds) {
            state.put(
                bike.due_day,
                kind,
                self.minutes.len(),
                1.0,
                bike.price as f64,
            );
        }
        let hired = |&(starts, step, shift): &(u64, usize, Shift)| {
            let people = 1;
            (
                starts,
                Request::Hire {
                    people,
                    step,
                    shift,
                },
            )
        };
        state.newcomers = morning.newcomers.iter().map(hired).collect();
        state.past = morning.past.clone();
        state
    }

    /// Another model like this one, with these minutes. Its place among the models.
    fn add_kind(&mut self, like: usize, minutes: Vec<f64>) -> usize {
        self.energy.push(self.energy_of(&minutes));
        self.own_steps.push(own_steps(&minutes));
        self.minutes.push(minutes);
        self.money.materials.push(self.money.materials[like]);
        self.minutes.len() - 1
    }

    /// The same factory with the orders of another long run, which has as many weeks.
    pub fn with_orders(&self, run: &MadeUpRun) -> InWeeks {
        InWeeks {
            orders: by_week(run, self.weeks, &self.money),
            levels: run.seasons_of_weeks.clone().unwrap_or_default(),
            ..self.clone()
        }
    }

    /// The sentences of a plan, checked like those of the real factory.
    pub fn plan(&self, sentences: &[String]) -> Result<Plan, String> {
        let days = self.weeks * WORKING_DAYS;
        let changes =
            changes::read_on(&self.file, &self.map, sentences, (days, days), &self.whose)?;
        let people = hiring::planned(&self.file, sentences, days)?;
        Ok(Plan { changes, people })
    }

    /// A whole run from week 1.
    pub fn play(&self, plan: &Plan, fitted: &Fitted) -> Played {
        self.play_on(&self.first_monday(), plan, fitted)
    }

    /// From this Monday to the end. Money is a week of what was played; what the days cost that are the same
    /// for every plan is not cut off, so only two plays from the same Monday can be compared.
    pub fn play_on(&self, start: &State, plan: &Plan, fitted: &Fitted) -> Played {
        let mut state = start.clone();
        while state.week < self.weeks as usize {
            self.week(&mut state, plan, fitted);
        }
        self.over(&state, plan)
    }

    /// A factory that has not opened yet.
    fn first_monday(&self) -> State {
        let reputation = self.reputation.as_ref().map_or(100.0, |it| it.starts_at);
        State::new(self, 0, reputation, self.people.clone())
    }

    fn week(&self, state: &mut State, plan: &Plan, fitted: &Fitted) {
        self.judge_last_week(state);
        self.take_orders(state);
        let has_left = self.hire_and_let_go(state, plan);
        if self.welcome(state) || has_left {
            state.groups = grouped(&state.people);
        }
        let machines = self.machines_of_the_week(state, plan, fitted);
        let fitted = Fitted {
            done_in_the_same_week: fitted.done_in_the_same_week + self.sooner(plan, state.week),
            ..*fitted
        };
        self.build(state, machines, &fitted);
        self.tidy(state);
        state.week += 1;
    }

    /// The reputation on Monday, after the bikes that were due last week.
    fn judge_last_week(&self, state: &mut State) {
        if let Some(rules) = &self.reputation
            && state.week > state.first
        {
            let last = state.week - 1;
            let late: f64 = state.due_in_week[last] - state.in_time_in_week[last];
            state.reputation =
                rules.after(state.reputation, late.round() as u64, self.levels[last]);
        }
    }

    /// The orders of the week, as many as the reputation brings.
    fn take_orders(&self, state: &mut State) {
        for order in &self.orders[state.week] {
            let (bikes, sales) = order.with(state.reputation);
            if bikes > 0.0 {
                let due = state.put(order.due_day, order.model, self.minutes.len(), bikes, sales);
                state.backlog[due].new[order.model] += bikes;
            }
        }
    }

    /// Those of the plan who are asked for or let go this week. Whether somebody left.
    fn hire_and_let_go(&self, state: &mut State, plan: &Plan) -> bool {
        let Some(rules) = self.hiring else {
            return false;
        };
        let (days, week) = (self.weeks * WORKING_DAYS, state.week as u64);
        let steps = self.machines.len();
        let mut has_left = false;
        for &(minute, request) in &plan.people {
            let day = minute / MINUTES_PER_DAY;
            if day / WORKING_DAYS != week {
                continue;
            }
            let days_left = (days - day) as f64;
            let a_day = |(start, end): (u64, u64)| {
                money::minutes_at(end - start, rules.price_of_an_hour) as f64
            };
            match request {
                Request::Hire { people, .. } => {
                    state.past.hire(week);
                    state.tally.cents -= (people as u64 * rules.price_of_a_hire) as f64;
                    let starts = week + rules.weeks_until_start;
                    state.newcomers.push((starts, request));
                }
                Request::LetGo {
                    people: fewer,
                    shift,
                } => {
                    let shift = (shift.start, shift.end);
                    for _ in 0..fewer {
                        let Some(one) = last_who_came(&state.people, shift, steps) else {
                            break;
                        };
                        state.people.remove(one);
                        has_left = true;
                        let paid = state.past.let_go(week, a_day(shift) as u64, &rules);
                        state.tally.cents -= paid as f64;
                        state.tally.more_wages -= days_left * a_day(shift);
                    }
                }
            }
        }
        has_left
    }

    /// Those who were hired and start this week. Whether somebody came.
    fn welcome(&self, state: &mut State) -> bool {
        let (days, week) = ((self.weeks * WORKING_DAYS) as usize, state.week);
        let monday = week * WORKING_DAYS as usize;
        let steps = self.machines.len();
        let before = state.people.len();
        let (people, tally) = (&mut state.people, &mut state.tally);
        state.newcomers.retain(|&(starts, request)| {
            let (
                Request::Hire {
                    people: more,
                    step,
                    shift,
                },
                Some(rules),
            ) = (request, self.hiring)
            else {
                return false;
            };
            if starts > week as u64 {
                return true;
            }
            let shift = (shift.start, shift.end);
            for _ in 0..more {
                let know = |step: usize| {
                    let team = people.iter().filter(|one| one.shift == shift);
                    team.filter(|one| one.speeds[step] > 0.0).count()
                };
                let learned =
                    hiring::steps_of_new(step, steps, |one| one == step, know, rules.other_steps);
                let mut speeds = vec![0.0; steps];
                for step in learned {
                    speeds[step] = 1.0;
                }
                people.push(Person { shift, speeds });
            }
            let a_day = money::minutes_at(shift.1 - shift.0, rules.price_of_an_hour);
            tally.more_wages += (more as u64 * a_day * (days - monday) as u64) as f64;
            false
        });
        state.people.len() != before
    }

    /// The minutes that the machines of each step can work this week. Their repairs are paid.
    fn machines_of_the_week(&self, state: &mut State, plan: &Plan, fitted: &Fitted) -> Vec<f64> {
        let mut minutes = self.machine_minutes(plan, state.week * WORKING_DAYS as usize);
        let machine_days = minutes.iter().sum::<f64>() / self.open_minutes as f64;
        state.tally.cents -= self.repair_parts_a_day * machine_days;
        for minutes in &mut minutes {
            *minutes *= (1.0 - self.broken) * fitted.machines_at_work;
        }
        minutes
    }

    /// How much sooner a bike is done in this week, as a share of a week, because of the machines that have
    /// been moved: a cart drives so much less for the bikes of such a machine, and a bike goes to one of the
    /// machines of the step.
    fn sooner(&self, plan: &Plan, week: usize) -> f64 {
        let day = |minute: u64| minute / MINUTES_PER_DAY;
        let until = (week as u64 + 1) * WORKING_DAYS;
        let done = plan.changes.iter().filter(|it| day(it.minute) < until);
        let minutes: f64 = done
            .clone()
            .map(|change| {
                let Doing::Move { saves, .. } = change.doing else {
                    return 0.0;
                };
                let step = change.about.step;
                let of_step = done.clone().filter(|it| it.about.step == step);
                let more = of_step.map(|it| match it.doing {
                    Doing::Buy { .. } => 1.0,
                    Doing::Sell { .. } => -1.0,
                    Doing::Move { .. } => 0.0,
                });
                let machines = self.machines[step] as f64 + more.sum::<f64>();
                saves / self.metres_per_minute.max(1) as f64 / machines.max(1.0)
            })
            .sum();
        minutes / (self.open_minutes * WORKING_DAYS) as f64
    }

    /// The work of the week: which bikes are finished, and what they bring.
    fn build(&self, state: &mut State, mut machine_minutes: Vec<f64>, fitted: &Fitted) {
        let monday = state.week * WORKING_DAYS as usize;
        let (oldest, end) = (state.oldest, state.end.max(state.oldest));
        let steps = self.machines.len();
        let models = self.minutes.len();
        let backlog = &mut state.backlog;
        let tally = &mut state.tally;
        // The bikes of each model that could be built now, and the minutes that they need.
        let same_week = fitted.done_in_the_same_week;
        let mut waiting = vec![0.0; models];
        for due in &backlog[oldest..end] {
            for (waiting, ready) in waiting.iter_mut().zip(due.ready(same_week)) {
                *waiting += ready;
            }
        }
        let wanted = self.minutes_of(&waiting);
        self.convert(&mut machine_minutes, &wanted, fitted.idle_converted);
        let share = (1.0 - self.ill) * fitted.people_at_work * WORKING_DAYS as f64;
        let capacity = self.capacity(&state.groups, &machine_minutes, waiting, share);

        let mut material_left = self.bikes_of_material * fitted.material_at_work;
        // The most urgent bikes that can still be in time come first. Those that can't, and the late ones,
        // wait for what is left, as with the expert rule: it gains nothing by hurrying them.
        let mut left = capacity.clone();
        let (mut need, mut share) = (vec![0.0; steps], vec![0.0; steps]);
        // Times this, minutes are shares of what the week can do.
        let of_week: Vec<f64> = capacity.iter().map(|can| 1.0 / can.max(1e-9)).collect();
        let in_time = (monday..end).map(|day| (day, true));
        let the_rest = (monday..end).chain(oldest..monday);
        for (day, only_in_time) in in_time.chain(the_rest.map(|day| (day, false))) {
            let due = &mut backlog[day];
            // Most days have nothing that could be built, or nothing left to build it with.
            if material_left <= 1e-9 {
                break;
            }
            if due.ready(same_week).all(|ready| ready <= 1e-9) {
                continue;
            }
            need.fill(0.0);
            self.add_minutes(&mut need, due.ready(same_week));
            let mut enough = true; // for all that could be built
            for ((share, &need), &left) in share.iter_mut().zip(&need).zip(&left) {
                *share = if need > left {
                    enough = false;
                    left / need
                } else {
                    1.0
                };
            }
            // When the last of them would be out.
            if only_in_time {
                let after = need.iter().zip(&left).zip(&of_week);
                let used = after
                    .filter(|((need, _), _)| **need > 0.0)
                    .map(|((need, left), of_week)| 1.0 - (left - need).max(0.0) * of_week)
                    .fold(0.0, f64::max);
                if monday as f64 + used * WORKING_DAYS as f64 > day as f64 + 0.5 {
                    continue;
                }
            }
            for model in 0..models {
                let now = due.bikes[model] - due.new[model] * (1.0 - same_week);
                // None of this model, or all that could be built are.
                if now <= 1e-9 {
                    continue;
                }
                let own_steps = &self.own_steps[model];
                let share_of_them = if enough {
                    1.0
                } else {
                    let shares = own_steps.iter().map(|&(step, _)| share[step]);
                    shares.fold(1.0, f64::min)
                };
                let done = (now * share_of_them).min(material_left);
                if done <= 1e-9 {
                    continue;
                }
                material_left -= done;
                let mut used = 0.0_f64; // of the week, by the fullest step
                for &(step, minutes) in own_steps {
                    left[step] = (left[step] - done * minutes).max(0.0);
                    used = used.max(1.0 - left[step] * of_week[step]);
                }
                tally.cents -= done * self.energy[model];
                let finished = monday as f64 + used * WORKING_DAYS as f64;
                let days_late = (finished - (day as f64 + 0.5)).ceil().max(0.0) as u64;
                let price = due.sales[model] / due.bikes[model];
                let penalty = self.money.penalty(price.round() as u64, days_late);
                let material = self.money.materials[model] as f64;
                let other = fitted.other_costs_of_a_bike * 100.0;
                tally.cents += done * (price - penalty as f64 - material - other);
                tally.done_bikes += done;
                if days_late == 0 {
                    tally.bikes_in_time += done;
                    if let Some(in_time) =
                        state.in_time_in_week.get_mut(day / WORKING_DAYS as usize)
                    {
                        *in_time += done;
                    }
                }
                due.sales[model] -= done * price;
                due.bikes[model] -= done;
            }
            // Once every model needs a step that has no time left, the week is over.
            let full = |minutes: &Vec<f64>| {
                let mut steps = minutes.iter().zip(&left);
                steps.any(|(&minutes, &left)| minutes > 0.0 && left <= 1e-9)
            };
            if !enough && self.minutes.iter().all(full) {
                break;
            }
        }
    }

    /// The bikes of this week are no longer new, and the days without bikes are left behind.
    fn tidy(&self, state: &mut State) {
        let monday = state.week * WORKING_DAYS as usize;
        let end = state.end.max(state.oldest);
        for due in &mut state.backlog[state.oldest..end] {
            due.new.fill(0.0);
        }
        while state.oldest < monday
            && state.backlog[state.oldest]
                .bikes
                .iter()
                .all(|&bikes| bikes < 0.01)
        {
            state.oldest += 1;
        }
    }

    /// The account after the last week.
    fn over(&self, state: &State, plan: &Plan) -> Played {
        let days = (self.weeks * WORKING_DAYS) as usize;
        let mut cents = state.tally.cents;
        // What is late and never finished costs its penalty.
        for (day, due) in state
            .backlog
            .iter()
            .enumerate()
            .take(days)
            .skip(state.oldest)
        {
            for (&bikes, &sales) in due.bikes.iter().zip(&due.sales) {
                if bikes > 0.01 {
                    let price = (sales / bikes).round() as u64;
                    cents -= bikes * self.money.penalty(price, (days - day) as u64) as f64;
                }
            }
        }
        cents += self.of_the_days(plan) as f64 - state.tally.more_wages;
        let weeks = self.weeks - state.first as u64;
        Played {
            profit_a_week: cents / 100.0 / weeks as f64,
            on_time: state.tally.bikes_in_time / state.tally.done_bikes.max(1.0),
            bikes_done: state.tally.done_bikes,
        }
    }

    /// Wages of those of the file, rent, wear, insurance, and all about the machines that are bought and
    /// sold, in cents (below 0: they go out).
    fn of_the_days(&self, plan: &Plan) -> i64 {
        let days = self.weeks * WORKING_DAYS;
        let each = &self.money.each_day;
        let a_day = each.wages + each.rent + each.wear_of_the_machines + each.insurance_and_office;
        // As the log of the real factory would tell it.
        let log: Vec<Event> = plan
            .changes
            .iter()
            .filter_map(|change| {
                let now = match change.doing {
                    Doing::Buy { arrives, .. } => Now::Ordered {
                        price: change.about.price,
                        arrives,
                    },
                    Doing::Sell { .. } => Now::Sold {
                        price: change.about.sold_for,
                    },
                    Doing::Move { .. } => return None,
                };
                Some(Event {
                    minute: change.minute,
                    what: change.news(now),
                })
            })
            .collect();
        let closes = (days - 1) * MINUTES_PER_DAY + self.open_minutes;
        let bought = changes::entries(&plan.changes, &log, closes, self.open_minutes);
        bought.iter().map(|entry| entry.cents).sum::<i64>() - (a_day * days) as i64
    }

    /// The opening minutes of the machines of each step in the week that begins on this day.
    fn machine_minutes(&self, plan: &Plan, monday: usize) -> Vec<f64> {
        let week = WORKING_DAYS as f64;
        let open = self.open_minutes as f64;
        let mut minutes: Vec<f64> = self
            .machines
            .iter()
            .map(|&number| number as f64 * week * open)
            .collect();
        // The days of this week from the day of this minute on.
        let days_from = |minute: u64| {
            let day = (minute / MINUTES_PER_DAY) as f64;
            (monday as f64 + week - day).clamp(0.0, week)
        };
        for change in &plan.changes {
            let step = change.about.step;
            match change.doing {
                Doing::Buy { arrives, .. } => minutes[step] += days_from(arrives) * open,
                Doing::Sell { .. } => minutes[step] -= days_from(change.minute) * open,
                Doing::Move { minutes: takes, .. } => {
                    let day = change.minute / MINUTES_PER_DAY;
                    if (monday as u64..monday as u64 + WORKING_DAYS).contains(&day) {
                        minutes[step] -= takes as f64;
                    }
                }
            }
        }
        minutes.iter_mut().for_each(|it| *it = it.max(0.0));
        minutes
    }

    /// Idle machines of a family help the steps of it that have more to do than their machines can.
    fn convert(&self, minutes: &mut [f64], wanted: &[f64], share_of_idle: f64) {
        for family in &self.families {
            let idle: Vec<f64> = family
                .iter()
                .map(|&step| (minutes[step] - wanted[step]).max(0.0))
                .collect();
            // A step without a machine is left alone.
            let lacking: Vec<f64> = family
                .iter()
                .map(|&step| match minutes[step] > 0.0 {
                    true => (wanted[step] - minutes[step]).max(0.0),
                    false => 0.0,
                })
                .collect();
            let (all_idle, all_lacking): (f64, f64) = (idle.iter().sum(), lacking.iter().sum());
            let moved = (share_of_idle * all_idle).min(all_lacking);
            if moved <= 0.0 {
                continue;
            }
            for ((&step, idle), lacking) in family.iter().zip(&idle).zip(&lacking) {
                minutes[step] += moved * (lacking / all_lacking - idle / all_idle);
            }
        }
    }

    /// The minutes of work of so many bikes of each model, at each step.
    fn minutes_of(&self, bikes: &[f64]) -> Vec<f64> {
        let mut minutes = vec![0.0; self.machines.len()];
        self.add_minutes(&mut minutes, bikes.iter().copied());
        minutes
    }

    fn add_minutes(&self, minutes: &mut [f64], bikes: impl Iterator<Item = f64>) {
        for (bikes, of_one) in bikes.zip(&self.minutes) {
            if bikes == 0.0 {
                continue;
            }
            for (minutes, of_one) in minutes.iter_mut().zip(of_one) {
                *minutes += bikes * of_one;
            }
        }
    }

    /// The minutes of work that each step can get done in the week: no more than the waiting bikes ask for,
    /// than its machines can, and than the people who know it have time for. A bike is held back by the
    /// fullest of its own steps only. Where the time of people is short, they go where it is shortest, so
    /// that each step gets about the same share of what it wants. `share`: the days of a week that
    /// somebody works, less what is lost.
    fn capacity(
        &self,
        groups: &[Group],
        machine_minutes: &[f64],
        mut waiting: Vec<f64>,
        share: f64,
    ) -> Vec<f64> {
        let steps = machine_minutes.len();
        let mut done = vec![0.0; steps];
        let mut shifts: Vec<(u64, u64)> = groups.iter().map(|group| group.shift).collect();
        shifts.dedup();
        for shift in shifts {
            let length = (shift.1 - shift.0) as f64;
            let of_the_day = length / self.open_minutes as f64;
            // What the machines of each step can do of what waits, then what that leaves of each model.
            let of_step: Vec<f64> = self
                .minutes_of(&waiting)
                .iter()
                .zip(machine_minutes)
                .map(|(&rest, &machines)| (machines * of_the_day / rest.max(1e-9)).min(1.0))
                .collect();
            let of_model: Vec<f64> = self
                .minutes
                .iter()
                .map(|minutes| least_of(minutes, &of_step))
                .collect();
            let aimed: Vec<f64> = waiting.iter().zip(&of_model).map(|(a, b)| a * b).collect();
            let want = self.minutes_of(&aimed);
            let its = || groups.iter().filter(|group| group.shift == shift);
            // How much each step pulls at the time of those who know it.
            let mut pull: Vec<f64> = want.iter().map(|&want| f64::from(want > 0.0)).collect();
            let mut offered = vec![0.0; steps];
            for round in 0..ROUNDS {
                offered.fill(0.0);
                for group in its() {
                    let all: f64 = group.knows.iter().map(|&(step, _)| pull[step]).sum();
                    if all <= 0.0 {
                        continue;
                    }
                    let time_of_one = length * share / all;
                    for &(step, speeds) in &group.knows {
                        offered[step] += time_of_one * pull[step] * speeds;
                    }
                }
                // Enough for every step, or the last time.
                let all_served = offered
                    .iter()
                    .zip(&want)
                    .all(|(offered, want)| offered >= want);
                if all_served || round + 1 == ROUNDS {
                    break;
                }
                // A step with less than the others pulls more the next time.
                let all_wanted: f64 = want.iter().sum();
                let level = offered.iter().sum::<f64>() / all_wanted.max(1.0);
                for step in 0..steps {
                    if want[step] > 0.0 && offered[step] > 0.0 {
                        pull[step] *= (level * want[step] / offered[step]).clamp(0.25, 4.0);
                    }
                }
            }
            let reached: Vec<f64> = offered
                .iter()
                .zip(&want)
                .map(|(&offered, &want)| (offered / want.max(1e-9)).min(1.0))
                .collect();
            for step in 0..steps {
                done[step] += offered[step].min(want[step]);
            }
            for ((waiting, aimed), minutes) in waiting.iter_mut().zip(&aimed).zip(&self.minutes) {
                *waiting = (*waiting - aimed * least_of(minutes, &reached)).max(0.0);
            }
        }
        done
    }
}

/// The steps that a model needs, and their minutes.
fn own_steps(minutes: &[f64]) -> Vec<(usize, f64)> {
    let all = minutes.iter().copied().enumerate();
    all.filter(|&(_, minutes)| minutes > 0.0).collect()
}

/// The smallest of `shares` over the steps of a model, which are those with minutes.
fn least_of(minutes: &[f64], shares: &[f64]) -> f64 {
    let steps = minutes
        .iter()
        .zip(shares)
        .filter(|(minutes, _)| **minutes > 0.0);
    steps.map(|(_, &share)| share).fold(1.0, f64::min)
}

/// A material must be there as long before it is used as its delivery takes, and that long it takes its
/// room in the warehouse (D-065). So the room of the warehouse says how many bikes a week can get.
fn bikes_of_material(file: &Value) -> f64 {
    let stock = file.at("stock");
    if !stock.is_there() {
        return f64::INFINITY;
    }
    let models = file.at("models").entries().len().max(1) as f64;
    // Cubic metres that one bike of each day keeps taken.
    let room: f64 = stock
        .at("materials")
        .entries()
        .iter()
        .map(|(_, about)| {
            let only_for = about.at("only_for");
            let needed_by = match only_for.is_there() {
                true => only_for.list().len() as f64 / models,
                false => 1.0,
            };
            let days = about.at("normal_days").number() + 1.0;
            about.at("m3_for_a_bike").number() * needed_by * days
        })
        .sum();
    WORKING_DAYS as f64 * stock.at("warehouse_m3").number() / room.max(1e-9)
}

/// How often the time of people is shared out anew among the steps.
const ROUNDS: usize = 8;

/// People with the same shift who know the same steps. The time of each of them is shared out alike, so
/// their speeds can be added up.
#[derive(Clone)]
struct Group {
    shift: (u64, u64),
    /// Each step, and the speeds at it of all of them added up.
    knows: Vec<(usize, f64)>,
}

/// The people as groups, those of one shift together.
fn grouped(people: &[Person]) -> Vec<Group> {
    let mut groups: Vec<Group> = Vec::new();
    for person in people {
        let speeds = person.speeds.iter().copied().enumerate();
        let knows: Vec<(usize, f64)> = speeds.filter(|&(_, speed)| speed > 0.0).collect();
        let same = |group: &&mut Group| {
            let its = group.knows.iter().map(|&(step, _)| step);
            group.shift == person.shift && its.eq(knows.iter().map(|&(step, _)| step))
        };
        match groups.iter_mut().find(same) {
            Some(group) => {
                for (sum, (_, speed)) in group.knows.iter_mut().zip(&knows) {
                    sum.1 += speed;
                }
            }
            None => groups.push(Group {
                shift: person.shift,
                knows,
            }),
        }
    }
    groups.sort_by_key(|group| group.shift);
    groups
}

/// The orders of each week of the run, put together by the day when they are due and the model.
fn by_week(run: &MadeUpRun, weeks: u64, money: &MoneyNumbers) -> Vec<Vec<Ordered>> {
    // Of each week, by the day when they are due and the model.
    let mut all = vec![BTreeMap::<(usize, usize), Vec<UpTo>>::new(); weeks as usize];
    for order in &run.orders {
        let Order {
            model,
            release,
            deadline,
            ..
        } = order.each;
        let week = (release / MINUTES_PER_DAY / WORKING_DAYS) as usize;
        if let Some(its_week) = all.get_mut(week) {
            let due_day = (deadline / MINUTES_PER_DAY) as usize;
            let bikes = order.quantity as f64;
            let sales = bikes * money.price(&order.each) as f64;
            let same = its_week.entry((due_day, model)).or_default();
            let needs = order.needs_reputation;
            same.push(UpTo {
                needs,
                bikes,
                sales,
            });
        }
    }
    let added_up = |((due_day, model), mut up_to): ((usize, usize), Vec<UpTo>)| {
        up_to.sort_by(|one, other| one.needs.total_cmp(&other.needs));
        let (mut bikes, mut sales) = (0.0, 0.0);
        for order in &mut up_to {
            bikes += order.bikes;
            sales += order.sales;
            (order.bikes, order.sales) = (bikes, sales);
        }
        Ordered {
            model,
            due_day,
            up_to,
        }
    };
    all.into_iter()
        .map(|week| week.into_iter().map(added_up).collect())
        .collect()
}

/// Who of this shift leaves, as `hiring.rs` says it: the last who came, if the others know their steps.
fn last_who_came(people: &[Person], shift: (u64, u64), steps: usize) -> Option<usize> {
    let team: Vec<usize> = (0..people.len())
        .filter(|&one| people[one].shift == shift)
        .collect();
    let knows = |one: usize, step: usize| people[one].speeds[step] > 0.0;
    hiring::last_who_can_go(&team, steps, knows, |_| true)
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::money::{EachDay, LatePenalty};

    /// Two steps of an hour for each bike, and a machine for the second one only. Nothing is ordered, and
    /// nobody works here on the file.
    fn no_first_machine() -> InWeeks {
        let money = MoneyNumbers {
            prices: vec![100_000],
            materials: vec![40_000],
            rush_order_pays_percent_more: 0,
            late_order_costs_percent: LatePenalty {
                each_day: 0,
                at_most: 0,
            },
            paint_for_a_colour_change: 0,
            energy_for_a_machine_hour: 600,
            repair_parts: Vec::new(),
            hour_of_work_after_the_shift: 0,
            conversion_of_a_machine: 0,
            each_day: EachDay {
                wages: 0,
                rent: 0,
                wear_of_the_machines: 0,
                insurance_and_office: 0,
            },
        };
        InWeeks {
            file: Value::Nothing,
            map: None,
            whose: String::new(),
            weeks: 5,
            open_minutes: 960,
            metres_per_minute: 0,
            minutes: vec![vec![60.0, 60.0]],
            own_steps: vec![vec![(0, 60.0), (1, 60.0)]],
            orders: (0..5).map(|_| Vec::new()).collect(),
            levels: vec![100; 5],
            machines: vec![0, 1],
            families: Vec::new(),
            people: Vec::new(),
            money,
            reputation: None,
            hiring: None,
            ill: 0.0,
            broken: 0.0,
            repair_parts_a_day: 0.0,
            bikes_of_material: f64::INFINITY,
            energy: vec![1200.0],
        }
    }

    #[test]
    fn a_play_from_a_monday_builds_what_waits_there_from_where_it_is() {
        // In the last of 5 weeks: 3 bikes have their first step behind them, 2 don't.
        let bike = |next_step| HalfDone {
            model: 0,
            next_step,
            // The half done ones are due first.
            due_day: 24 - next_step,
            price: 100_000,
        };
        let morning = Morning {
            week: 4,
            reputation: 100.0,
            bikes: [1, 1, 1, 0, 0].map(bike).into(),
            people: vec![((0, 960), vec![1.0, 1.0])],
            newcomers: Vec::new(),
            past: hiring::Past::default(),
            wages: 1.0,
            material: 1.0,
        };
        let mut factory = no_first_machine();
        let start = factory.from_morning(&morning);
        let plan = Plan {
            changes: Vec::new(),
            people: Vec::new(),
        };
        let nothing_lost = Fitted {
            people_at_work: 1.0,
            machines_at_work: 1.0,
            idle_converted: 0.0,
            done_in_the_same_week: 1.0,
            other_costs_of_a_bike: 0.0,
            material_at_work: 1.0,
            ..EXPERT_RULE
        };
        let played = factory.play_on(&start, &plan, &nothing_lost);
        assert_eq!(played.bikes_done, 3.0);
        // Each brings $1,000, less $400 of material and $6 of energy for the hour that was left.
        assert_eq!(played.profit_a_week, 3.0 * 594.0);
    }
}
