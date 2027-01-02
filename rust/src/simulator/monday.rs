//! The director on Monday morning in the simulator (D-078): what it sees is filled in here, and what it
//! decides is done with what is there already. Machines are bought and sold by `changes.rs`, with the same
//! prices and delivery weeks as those that the boss plans, and people are hired and let go by `hiring.rs`.
//! Only here is the money of the factory: what was put in to invest, and all that came in and went out
//! since (D-058).
//!
//! Trying ideas (D-078) is also here: the quick factory (`weeks.rs`) begins from this morning and plays a year
//! with and without each idea, in the same few made-up futures. No real order to come is in them.
//!
//! This file is a part of `simulator.rs`, so it sees all of a run. `director.rs` sees only the `Situation`.

use super::*;
use crate::carts::ride_metres;
use crate::changes::moving_minutes;
use crate::director::{
    self, Ask, Decision, Director, HiringCosts, Idea, Relocation, Situation, Step, Team, World,
};
use crate::director_opening::{self, Offer};
use crate::long_run::Curve;
use crate::made_up::{LuckNumbers, MadeUpRun};
use crate::map::FloorMap;
use crate::money::{Carried, Reason};
use crate::open;
use crate::score::open_minutes_between;
use crate::value::Value;
use crate::weeks::{self, EXPERT_RULE_FOR_IDEAS, HalfDone, InWeeks, Morning};
use crate::world::AS_IN_THE_FILE;
use std::collections::VecDeque;

/// Rounds of one Monday: with chunks of 5%, more than the double of what is there.
const ROUNDS: usize = 20;
/// So many of the squares that look best for a machine are measured again with the machine on them.
const SQUARES_MEASURED: usize = 8;
/// In how many made-up futures an idea is tried, and for how many weeks.
const FUTURES: u64 = 8;
const WEEKS_AHEAD: u64 = 52;

/// Who decides about machines and people in a run, and what it needs to know for that.
pub struct Boss {
    director: Director,
    /// The factory file, with more money to invest than anybody spends: the director has that of the factory.
    file: Value,
    offers: Vec<Option<Offer>>,
    /// The bikes of a usual day, as the boss typed it (D-077). `None`: as many as the file says, always.
    curve: Option<Curve>,
    /// Whose luck it is that a bought machine breaks down by.
    whose: String,
    money_at_the_start: i64,
    /// For the made-up futures of a director that tries its ideas. `None` for the others.
    luck: Option<LuckNumbers>,
}

impl Boss {
    pub fn new(
        director: Director,
        file: &Value,
        curve: Option<Curve>,
        whose: &str,
        luck: Option<LuckNumbers>,
    ) -> Boss {
        let money = crate::changes::in_cents(file.at("money_to_invest")) as i64;
        Boss {
            director,
            offers: director_opening::offers(file),
            file: file.with("money_to_invest", 1e12),
            curve,
            whose: whose.to_string(),
            money_at_the_start: money,
            luck,
        }
    }
}

/// What the director keeps from one Monday to the next.
#[derive(Clone)]
pub struct InCharge {
    /// All that it has done, in the sentences of `changes.rs` and `hiring.rs`.
    lines: Vec<String>,
    /// In cents, as counted until the morning `counted_until`.
    money: i64,
    counted_until: u64,
    carried: Carried,
    /// What a usual day brought each Monday of the last year, in percent: see `Floor::season`.
    seasons: VecDeque<u64>,
    /// Paid this morning, not counted yet.
    spent: i64,
    /// Those that a long run has not taken yet (`years.rs`), and how many it has.
    decisions: Vec<Decision>,
    taken: usize,
    /// The ideas that were tried on the last two Mondays with ideas, with the morning. Two, because a week
    /// that is opened again ends with the Monday of the next one.
    tried: VecDeque<(u64, Vec<Idea>)>,
}

impl InCharge {
    pub(super) fn new(
        boss: &Boss,
        machines: usize,
        closes: u64,
        world: &crate::world::World,
    ) -> InCharge {
        InCharge {
            lines: Vec::new(),
            money: boss.money_at_the_start,
            counted_until: 0,
            // Without the orders: what is in unfinished bikes is no money, and a list of it is large.
            carried: Carried::new(machines, 0, closes, world),
            seasons: VecDeque::new(),
            spent: 0,
            decisions: Vec::new(),
            taken: 0,
            tried: VecDeque::new(),
        }
    }
}

impl Simulation {
    /// Every Monday morning. Without a director nothing happens.
    pub(super) fn ask_the_director(&mut self) {
        let Some(boss) = self.inputs.boss.clone() else {
            return;
        };
        self.count_the_money();
        if let Some(mine) = &mut self.in_charge {
            mine.seasons.push_back(self.floor.season);
            if mine.seasons.len() > 52 {
                mine.seasons.pop_front();
            }
        }
        let minute = self.floor.now;
        let mut monday = Monday {
            run: self,
            boss: &boss,
            trial: None,
            moves: Vec::new(),
        };
        let asked = director::ask(&boss.director, &mut monday, minute, ROUNDS);
        if let Some(mine) = &mut self.in_charge
            && !asked.ideas.is_empty()
        {
            mine.tried.push_back((minute, asked.ideas));
            if mine.tried.len() > 2 {
                mine.tried.pop_front();
            }
        }
        for decision in asked.decisions {
            if let Some(mine) = &mut self.in_charge {
                mine.decisions.push(decision);
                let number = mine.taken + mine.decisions.len() - 1;
                self.record(What::Decided(number));
            }
        }
    }

    /// What the director tried on the Monday of this week (counted from 0), the best idea first. Only of the
    /// last two Mondays with ideas.
    pub fn ideas(&self, week: u64) -> &[Idea] {
        let tried = self.in_charge.iter().flat_map(|it| &it.tried);
        let mut of_it = tried.filter(|(minute, _)| minute / MINUTES_PER_WEEK == week);
        of_it.next().map_or(&[], |(_, ideas)| ideas)
    }

    /// What the director of this run has decided, without what was taken.
    pub fn decisions(&self) -> &[Decision] {
        let mine = self.in_charge.as_ref();
        mine.map_or(&[], |it| &it.decisions)
    }

    /// The one that the event `What::Decided` means, if the run still has it.
    pub fn decision(&self, number: usize) -> &Decision {
        let taken = self.in_charge.as_ref().map_or(0, |it| it.taken);
        &self.decisions()[number - taken]
    }

    /// Those before this minute, which the run then forgets, like `take_events_before`.
    pub fn take_decisions_before(&mut self, minute: u64) -> Vec<Decision> {
        let Some(mine) = &mut self.in_charge else {
            return Vec::new();
        };
        let past = mine.decisions.partition_point(|it| it.minute < minute);
        mine.taken += past;
        mine.decisions.drain(..past).collect()
    }

    /// Adds what came in and went out since last Monday, the way `years.rs` does it for the accounts.
    fn count_the_money(&mut self) {
        let now = self.floor.now;
        let numbers = &self.inputs.factory.numbers;
        let (Some(money), Some(mine)) = (&numbers.money, &mut self.in_charge) else {
            return;
        };
        let since = std::mem::replace(&mut mine.counted_until, now);
        mine.spent = 0;
        let from = |minute| self.log.partition_point(|event| event.minute < minute);
        let week = &self.log[from(since)..from(now)];
        let (bikes, closes) = (&self.floor.bikes, self.inputs.closes);
        let changes = &self.inputs.changes;
        let carried = &mut mine.carried;
        let entries = money.of_a_part(numbers, changes, bikes, week, None, closes, carried);
        // What a machine is still worth is no money in the bank.
        let cash = entries
            .iter()
            .filter(|entry| !matches!(entry.reason, Reason::WorthOfBought | Reason::WorthOfSold));
        mine.money += cash.map(|entry| entry.cents).sum::<i64>();
        mine.money -= money.fixed_costs(&mine.carried, since, now, numbers.open_minutes);
        let open = numbers.open_minutes;
        for bike in bikes {
            if let BikeState::Finished { minute } = bike.state
                && (since..now).contains(&minute)
            {
                let late = open_minutes_between(bike.order.deadline, minute, open);
                let price = money.price(&bike.order);
                mine.money += price as i64 - money.penalty(price, late.div_ceil(open)) as i64;
            }
        }
    }

    /// The shifts in which people work, the earliest first.
    fn shifts_of_work(&self) -> Vec<Shift> {
        let workers = self.inputs.factory.numbers.workers.iter();
        let mut shifts: Vec<Shift> = workers.map(|worker| worker.shift).collect();
        shifts.sort_by_key(|shift| (shift.start, shift.end));
        shifts.dedup();
        shifts
    }

    /// The squares of the hall where a machine can still be put, in the lanes that `open.rs` draws.
    /// Also the total of such places. `None`: a factory without a map has room for all.
    fn places(&self) -> Option<(Vec<(usize, usize)>, usize)> {
        let map = &self.inputs.factory.carts.as_ref()?.map;
        let (rows, columns) = map.size();
        let spots = open::spots(rows.saturating_sub(2), columns.saturating_sub(2)).concat();
        // Squares that a bought or a moved machine will stand on.
        let coming: Vec<(usize, usize)> = self
            .inputs
            .changes
            .iter()
            .filter(|it| match it.doing {
                Doing::Move { .. } => self.is_to_be_moved(it.machine),
                _ => self.floor.machines[it.machine].step == NO_STEP,
            })
            .filter_map(|it| it.spot.as_ref().map(|(square, _)| *square))
            .collect();
        let all = spots.len();
        let free = spots
            .into_iter()
            .map(|(row, column)| (row + 1, column + 1))
            .filter(|&square| map.is_free(square) && !coming.contains(&square))
            .collect();
        Some((free, all))
    }
}

struct Monday<'a> {
    run: &'a mut Simulation,
    boss: &'a Boss,
    /// Made when the first ideas are tried, which is before anything is done this morning.
    trial: Option<Trial>,
    /// For each step, the move of `Step::relocation` as last seen.
    moves: Vec<Option<Relocation>>,
}

/// The quick factory of one morning: one for each made-up future, and where all of them begin.
struct Trial {
    futures: Vec<InWeeks>,
    start: weeks::State,
}

impl Trial {
    /// What each future earns in a week with these sentences, in cents.
    fn play(&self, lines: &[String]) -> Option<Vec<f64>> {
        let plan = self.futures.first()?.plan(lines).ok()?;
        let cents = |future: &InWeeks| {
            let played = future.play_on(&self.start, &plan, &EXPERT_RULE_FOR_IDEAS);
            played.profit_a_week * 100.0
        };
        Some(self.futures.iter().map(cents).collect())
    }
}

impl Monday<'_> {
    fn is_sold(&self, machine: usize) -> bool {
        let changes = self.run.inputs.changes.iter();
        let mut of_it = changes.filter(|it| it.machine == machine);
        of_it.any(|it| matches!(it.doing, Doing::Sell { .. }))
    }

    /// The answer in the sentences of the boss, from today on.
    fn sentences(&self, ask: Ask, how_many: usize) -> Result<Vec<String>, String> {
        let today = self.run.floor.now / MINUTES_PER_DAY + 1;
        let file = &self.boss.file;
        let shift_name = |shift: usize| {
            let shifts = file.at("shifts");
            let mut names = shifts.names();
            names.sort_by_key(|name| crate::check::minute(shifts.at(name).at("start")));
            names[shift]
        };
        match ask {
            Ask::MoreMachines { step } => self.buying(step, how_many, today),
            Ask::FewerMachines { step } => self.selling(step, how_many, today),
            Ask::Move { step } => {
                let it = self.moves.get(step).and_then(Option::as_ref);
                let Relocation { name, to, .. } = it.ok_or("nothing is saved by a move")?;
                let (row, column) = (to.0 + 1, to.1 + 1);
                Ok(vec![format!(
                    "day {today}: move {name} to row {row}, column {column}"
                )])
            }
            Ask::MorePeople { step, shift } => {
                let (step, shift) = (file.at("steps").texts()[step], shift_name(shift));
                let said = format!("day {today}: hire {how_many} for {step} in the {shift}");
                Ok(vec![said])
            }
            Ask::FewerPeople { shift } => {
                let shift = shift_name(shift);
                Ok(vec![format!(
                    "day {today}: {how_many} fewer in the {shift}"
                )])
            }
        }
    }

    /// On the free squares nearest to the waiting area of the step.
    fn buying(&self, step: usize, how_many: usize, today: u64) -> Result<Vec<String>, String> {
        let offer = self.boss.offers[step].as_ref().ok_or("none is offered")?;
        let id = &offer.id;
        let Some((mut free, _)) = self.run.places() else {
            return Ok(vec![format!("day {today}: buy {id}"); how_many]);
        };
        let map = &self.run.inputs.factory.carts.as_ref().ok_or("no map")?.map;
        let (row, column) = map.square(map.area(step));
        free.sort_by_key(|&(r, c)| r.abs_diff(row) + c.abs_diff(column));
        if free.len() < how_many {
            return Err("no room".into());
        }
        let said = |&(r, c): &(usize, usize)| {
            format!("day {today}: buy {id} for row {}, column {}", r + 1, c + 1)
        };
        Ok(free.iter().take(how_many).map(said).collect())
    }

    /// Those that came last go first.
    fn selling(&self, step: usize, how_many: usize, today: u64) -> Result<Vec<String>, String> {
        let machines = self.run.floor.machines.iter().enumerate();
        let of_step = machines.filter(|(place, it)| it.step == step && !self.is_sold(*place));
        let mut places: Vec<usize> = of_step.map(|(place, _)| place).collect();
        places.reverse();
        let said = places.iter().take(how_many).map(|&place| self.name(place));
        let sentences: Vec<String> = said
            .map(|name| format!("day {today}: sell {name}"))
            .collect();
        if sentences.len() < how_many {
            return Err("there are not so many".into());
        }
        Ok(sentences)
    }

    /// What the machine in this place is called in the sentences.
    fn name(&self, place: usize) -> String {
        match self.boss.file.at("machines").list().get(place) {
            Some(entry) => entry.at("id").text().to_string(),
            None => {
                let mut bought = self.run.inputs.changes.iter();
                let bought = bought.find(|it| it.machine == place);
                bought.map_or(String::new(), |it| it.name.clone())
            }
        }
    }

    /// What the file says about this machine, or about the offer by which it was bought.
    fn entry(&self, place: usize) -> Option<&Value> {
        let file = &self.boss.file;
        file.at("machines").list().get(place).or_else(|| {
            let changes = self.run.inputs.changes.iter();
            let mut its = changes.filter(|it| it.machine == place);
            let offer = its.find_map(|it| match &it.doing {
                Doing::Buy { offer, .. } => Some(offer),
                _ => None,
            })?;
            let mut offers = file.at("machines_to_buy").list().iter();
            offers.find(|it| it.at("id").text() == offer)
        })
    }

    /// The map with every machine where it will stand: those that are on their way to a square or are
    /// bought for one are there already.
    fn map_to_come(&self) -> Option<FloorMap> {
        let run = &*self.run;
        let mut map = run.inputs.factory.carts.as_ref()?.map.clone();
        for change in &run.inputs.changes {
            let is_to_come = match change.doing {
                Doing::Move { .. } => run.is_to_be_moved(change.machine),
                Doing::Buy { .. } => run.floor.machines[change.machine].step == NO_STEP,
                Doing::Sell { .. } => false,
            };
            if let (true, Some((square, sign))) = (is_to_come, &change.spot) {
                // Its square was free when it was chosen. If not yet, it stays where it is here.
                let mut with_it = map.clone();
                if with_it.put(change.machine, sign, *square).is_ok() {
                    map = with_it;
                }
            }
        }
        Some(map)
    }

    /// Of the machines of this step that stand here, the one whose place costs the most way, to the free
    /// square that saves the most. Nothing while one of them is on its way: a step with two machines never
    /// stands still as a whole because of the director.
    fn relocation(
        &self,
        step: usize,
        map: &FloorMap,
        free: &[(usize, usize)],
    ) -> Option<Relocation> {
        let run = &*self.run;
        let mut standing = Vec::new();
        for (place, one) in run.floor.machines.iter().enumerate() {
            if one.step != step || self.is_sold(place) {
                continue;
            }
            if run.is_to_be_moved(place) {
                return None;
            }
            standing.push(place);
        }
        let numbers = &run.inputs.factory.numbers;
        let needs = numbers
            .base_minutes
            .iter()
            .enumerate()
            .filter(|(_, minutes)| minutes[step].is_some());
        let next: Vec<Option<usize>> = needs
            .map(|(model, _)| run.inputs.factory.next_step(model, step + 1))
            .collect();
        let rides = ride_metres(map, &next);
        let ride = |(row, column): (usize, usize)| rides[row][column];
        // Of equal ones the first.
        let of_each = standing.iter().rev();
        let (machine, before) = of_each
            .filter_map(|&place| Some((place, ride(map.square(place))?)))
            .max_by(|one, other| one.1.total_cmp(&other.1))?;
        // First as the map is now, where the square is still empty: a cart would drive through it. So the
        // best few are measured again with the machine on them.
        let mut looks: Vec<((usize, usize), f64)> = free
            .iter()
            .filter(|&&square| map.is_free(square))
            .filter_map(|&square| Some((square, ride(square)?)))
            .collect();
        looks.sort_by(|one, other| one.1.total_cmp(&other.1));
        let measured = looks.iter().take(SQUARES_MEASURED);
        let (to, after) = measured
            .filter_map(|&((row, column), _)| {
                let tried = map.tried_on(machine, (row, column));
                let rides = ride_metres(&tried, &next);
                Some(((row, column), rides[row][column]?))
            })
            .min_by(|one, other| one.1.total_cmp(&other.1))?;
        // Less than this is nothing, only rounding.
        if before - after < 0.01 {
            return None;
        }
        let minutes = moving_minutes(&self.boss.file, self.entry(machine)?)?;
        let a_week = numbers.open_minutes * WORKING_DAYS;
        Some(Relocation {
            name: self.name(machine),
            from: map.square(machine),
            to,
            metres: (before, after),
            minutes,
            of_a_week: minutes as f64 / a_week.max(1) as f64,
        })
    }

    fn keep(&mut self, sentences: Vec<String>) {
        if let Some(mine) = &mut self.run.in_charge {
            mine.lines.extend(sentences);
        }
    }

    /// Buys or sells by these sentences, all or nothing. What the new changes are.
    fn change(&mut self, sentences: Vec<String>) -> Result<Vec<Change>, String> {
        let how_many = sentences.len();
        let mine = self.run.in_charge.as_ref().ok_or("no director")?;
        let mut lines = mine.lines.clone();
        lines.extend(sentences.iter().cloned());
        let days = self.run.inputs.closes / MINUTES_PER_DAY + 1;
        let whose = &self.boss.whose;
        let mut all = crate::changes::read(&self.boss.file, &lines, (days, days), whose)?;
        // Those of today are the last, in the order of their sentences.
        let new = all.split_off(all.len() - how_many);
        self.keep(sentences);
        Ok(new)
    }

    fn buy(&mut self, sentences: Vec<String>) -> Result<i64, String> {
        let mut cost = 0;
        for change in self.change(sentences)? {
            let Doing::Buy { ref breakdowns, .. } = change.doing else {
                continue;
            };
            cost += change.about.price as i64;
            let past = self.run.breakdowns_past;
            let inputs = Arc::make_mut(&mut self.run.inputs);
            inputs.factory = inputs.factory.expect(&change)?;
            let all = Arc::make_mut(&mut inputs.breakdowns);
            all.extend(breakdowns);
            all[past..].sort_by_key(|breakdown| breakdown.minute);
            inputs.changes.push(change);
            self.run.floor.machines.push(machine(NO_STEP));
        }
        Ok(cost)
    }

    fn sell(&mut self, sentences: Vec<String>) -> Result<i64, String> {
        let new = self.change(sentences)?;
        let brings: u64 = new.iter().map(|it| it.about.sold_for).sum();
        Arc::make_mut(&mut self.run.inputs).changes.extend(new);
        Ok(-(brings as i64))
    }

    /// The factory as it is this morning, for the quick factory.
    fn morning(&self) -> Morning {
        let run = &*self.run;
        let (numbers, floor) = (&run.inputs.factory.numbers, &run.floor);
        let price = |bike: &Bike| numbers.money.as_ref().map_or(0, |it| it.price(&bike.order));
        let bikes = floor.unfinished.iter().filter_map(|&place| {
            let bike = &floor.bikes[place];
            Some(HalfDone {
                model: bike.order.model,
                next_step: next_step(bike.state)?,
                due_day: (bike.order.deadline / MINUTES_PER_DAY) as usize,
                price: price(bike),
            })
        });
        // The seasonal people come and go as the floor says, and the quick factory has none.
        let seasonal: Vec<usize> = numbers.seasonal.as_ref().map_or_else(Vec::new, |it| {
            let shifts = it.shifts.iter();
            shifts.flat_map(|shift| shift.people.clone()).collect()
        });
        let workers = numbers.workers.iter().enumerate();
        let there =
            workers.filter(|(place, _)| !floor.has_left[*place] && !seasonal.contains(place));
        let people = there.map(|(_, worker)| {
            let speeds = worker.speeds.iter().map(|speed| speed.unwrap_or(0.0));
            ((worker.shift.start, worker.shift.end), speeds.collect())
        });
        let newcomers = run.to_start.iter();
        Morning {
            week: floor.now / MINUTES_PER_WEEK,
            reputation: floor.reputation,
            bikes: bikes.collect(),
            people: people.collect(),
            newcomers: newcomers
                .map(|&(starts, step, shift)| (starts / MINUTES_PER_WEEK, step, shift))
                .collect(),
            past: run.past.clone(),
            wages: floor.today.wages() as f64 / AS_IN_THE_FILE as f64,
            material: self.material_today(),
        }
    }

    /// What material costs today, against the file.
    fn material_today(&self) -> f64 {
        let floor = &self.run.floor;
        let stocked = floor.stock.len();
        let parts = (0..stocked).map(|it| floor.today.price(it)).sum::<u64>();
        match stocked {
            0 => 1.0,
            _ => parts as f64 / (stocked as u64 * AS_IN_THE_FILE) as f64,
        }
    }

    fn begin_trial(&self) -> Option<Trial> {
        let luck = self.boss.luck.as_ref()?;
        let morning = self.morning();
        let (curve, season) = (self.boss.curve.as_ref(), self.run.floor.season);
        let future =
            |number| MadeUpRun::future(luck, morning.week, WEEKS_AHEAD, curve, season, number);
        let mut quick = InWeeks::new(&self.boss.file, &future(0)).ok()?;
        let start = quick.from_morning(&morning);
        let others = (1..FUTURES).map(|number| quick.with_orders(&future(number)));
        let mut futures: Vec<InWeeks> = others.collect();
        futures.insert(0, quick);
        Some(Trial { futures, start })
    }
}

/// The first step of a bike that is still to be done, and the number of steps if none is. `None`: the bike
/// is not there to be built.
fn next_step(state: BikeState) -> Option<usize> {
    match state {
        BikeState::WaitingFor { step } | BikeState::Paused { step, .. } => Some(step),
        BikeState::InWork { step, .. } => Some(step + 1),
        BikeState::Blocked { next_step, .. } | BikeState::OnTheWay { next_step, .. } => {
            Some(next_step)
        }
        BikeState::Finished { .. } | BikeState::NeverCame => None,
    }
}

impl World for Monday<'_> {
    fn situation(&mut self) -> Situation {
        let run = &*self.run;
        let (factory, floor) = (&run.inputs.factory, &run.floor);
        let numbers = &factory.numbers;
        let open = numbers.open_minutes;
        let a_week = (open * WORKING_DAYS) as f64;
        let steps = numbers.places.len();
        let week = floor.now / MINUTES_PER_WEEK;
        let curve = self.boss.curve.as_ref();
        let growth = |ahead| director_opening::growth(curve, week, ahead);
        let hiring = run.inputs.hiring.rules;

        let work: Vec<f64> = numbers
            .usual_work
            .iter()
            .map(|work| work * (WORKING_DAYS * floor.season) as f64 / 100.0)
            .collect();
        let mut waiting = vec![0.0; steps];
        for &place in &floor.unfinished {
            let bike = &floor.bikes[place];
            let Some(next) = next_step(bike.state) else {
                continue;
            };
            let minutes = &numbers.base_minutes[bike.order.model];
            for step in next..steps {
                waiting[step] += minutes[step].unwrap_or(0.0);
            }
        }

        let mut all_steps: Vec<Step> = (0..steps)
            .map(|step| {
                let offer = self.boss.offers[step].as_ref();
                let weeks = offer.map_or(0, |it| it.days.div_ceil(WORKING_DAYS));
                Step {
                    work: work[step],
                    waiting: waiting[step],
                    growth_at_delivery: growth(weeks),
                    weeks_until_there: weeks as f64,
                    one_minutes: a_week,
                    price: offer.map_or(0, |it| it.price),
                    sold_for: offer.map_or(0, |it| it.sold_for),
                    ..Step::default()
                }
            })
            .collect();
        for (place, one) in floor.machines.iter().enumerate() {
            if self.is_sold(place) {
                continue;
            }
            if one.step == NO_STEP {
                let mut changes = run.inputs.changes.iter();
                if let Some(bought) = changes.find(|it| it.machine == place) {
                    let step = &mut all_steps[bought.about.step];
                    step.coming += 1;
                    step.coming_minutes += a_week;
                }
                continue;
            }
            for &step in factory.steps_of(place, one) {
                all_steps[step].machines += 1;
                all_steps[step].minutes += factory.counts_for(place, one, step) * a_week;
            }
        }

        // Prices and wages of today, which everybody sees on Monday (`world.rs`).
        let raised =
            |cents: u64| crate::money::divided(cents * floor.today.wages(), AS_IN_THE_FILE);
        let shifts = run.shifts_of_work();
        let open_of_all: u64 = shifts.iter().map(|shift| shift.end - shift.start).sum();
        let lessons = numbers.lessons.as_ref();
        let first_speed = lessons.and_then(|it| it.speed_after(it.lessons_needed));
        let teams = shifts
            .iter()
            .map(|&shift| {
                let long = shift.end - shift.start;
                let person = (long * WORKING_DAYS) as f64;
                let minutes = |speeds: &[Option<f64>]| -> Vec<f64> {
                    let of = |speed: &Option<f64>| speed.unwrap_or(0.0) * person;
                    speeds.iter().map(of).collect()
                };
                // Also the seasonal people, who can be asked for any week (D-073).
                let workers = numbers.workers.iter().zip(&floor.has_left);
                let there: Vec<Vec<f64>> = workers
                    .filter(|&(worker, &has_left)| worker.shift == shift && !has_left)
                    .map(|(worker, _)| minutes(&worker.speeds))
                    .collect();
                let mut all = there.clone();
                if let Some(rules) = hiring {
                    for &(_, step, _) in run.to_start.iter().filter(|it| it.2 == shift) {
                        let speed = first_speed.unwrap_or(1.0);
                        let others = rules.other_steps;
                        let new = hiring::skills_of_new(factory, floor, step, shift, speed, others);
                        all.push(minutes(&new.speeds));
                    }
                }
                Team {
                    share: long as f64 / open_of_all.max(1) as f64,
                    people: all.len(),
                    there: there.len(),
                    minutes: director::share_out(&all, &work),
                    there_minutes: director::share_out(&there, &work),
                    person_minutes: person,
                    can_lose: hiring::who_leaves(factory, floor, shift).is_some(),
                }
            })
            .collect();

        let (money, mine) = (numbers.money.as_ref(), run.in_charge.as_ref());
        let wages_since = mine.map_or(0, |it| it.carried.wages_more());
        let an_hour = hiring.map_or(0, |it| it.price_of_an_hour);
        let a_day = |shift: &Shift| crate::money::minutes_at(shift.end - shift.start, an_hour);
        let to_come: u64 = run.to_start.iter().map(|it| a_day(&it.2)).sum();
        let costs = money.map_or(0, |money| {
            let each = &money.each_day;
            let wages = (each.wages + to_come).saturating_add_signed(wages_since);
            raised(wages) + each.rent + each.wear_of_the_machines + each.insurance_and_office
        }) * WORKING_DAYS;
        // What the material of a bike costs today, against the file.
        let parts = self.material_today();
        let sum = |amounts: &[u64]| amounts.iter().sum::<u64>() as f64;
        let price = money.map_or(0.0, |it| sum(&it.prices));
        let material = money.map_or(0.0, |it| sum(&it.materials)) * parts;
        let models = money.map_or(1, |it| it.prices.len()).max(1) as f64;
        let minutes_of_a_bike: f64 = numbers
            .base_minutes
            .iter()
            .map(|model| model.iter().flatten().sum::<f64>())
            .sum::<f64>()
            / numbers.base_minutes.len().max(1) as f64;
        let late = week.checked_sub(1).map_or(0.0, |last| {
            let bikes = floor.bikes.iter();
            let (due, late) = reputation::due_in(last, bikes, open);
            late.len() as f64 / due.max(1) as f64
        });
        let patience = hiring.and_then(|it| it.patience);
        let looks_at_people = patience.is_none_or(|it| week.is_multiple_of(it.weeks_between_looks));
        // As a share of the whole patience.
        let wait = |from: u64| {
            let whole = patience.map_or(1, |it| it.weeks).max(1);
            from.saturating_sub(week) as f64 / whole as f64
        };
        let wait_to_hire = hiring.map_or(0.0, |rules| wait(run.past.may_hire_from(&rules)));
        let wait_to_let_go = hiring.map_or(0.0, |rules| wait(run.past.may_let_go_from(&rules)));
        let places = run.places();
        let free_squares = places.as_ref().map_or(&[][..], |(free, _)| free);
        if let Some(map) = self.map_to_come() {
            for (step, one) in all_steps.iter_mut().enumerate() {
                one.relocation = self.relocation(step, &map, free_squares);
            }
        }
        self.moves = all_steps.iter().map(|it| it.relocation.clone()).collect();
        // `relocation` borrows all of `self`, so the run is borrowed again.
        let run = &*self.run;
        let floor = &run.floor;
        let (free, hall) = places.map_or((usize::MAX / 2, usize::MAX / 2), |(free, all)| {
            (free.len(), all)
        });
        let seen: Vec<f64> = mine.map_or_else(Vec::new, |it| {
            let season = floor.season.max(1) as f64;
            it.seasons.iter().map(|&one| one as f64 / season).collect()
        });
        Situation {
            opening: false,
            money: mine.map_or(0, |it| it.money - it.spent),
            costs_a_week: costs as i64,
            earns_a_minute: (price - material).max(0.0) / models / minutes_of_a_bike.max(1.0),
            material_share: material / price.max(1.0),
            wages: floor.today.wages() as f64 / AS_IN_THE_FILE as f64,
            reputation: floor.reputation / reputation::BEST,
            late,
            hall,
            free,
            growth_at_hire: growth(hiring.map_or(0, |it| it.weeks_until_start)),
            growth_later: director_opening::growth_later(curve, week),
            mean_of_the_year: seen.iter().sum::<f64>() / seen.len().max(1) as f64,
            most_of_the_year: seen.iter().copied().fold(1.0, f64::max),
            weeks_seen: seen.len(),
            weeks_until_hired: hiring.map_or(0.0, |it| it.weeks_until_start as f64),
            hiring: hiring.map(|rules| {
                let a_week = raised(shifts.first().map_or(0, a_day) * WORKING_DAYS);
                HiringCosts {
                    to_hire: rules.price_of_a_hire as i64,
                    to_leave: (rules.weeks_of_wages_to_leave * a_week) as i64,
                    a_week: a_week as i64,
                }
            }),
            looks_at_people,
            wait_to_hire,
            wait_to_let_go,
            steps: all_steps,
            teams,
        }
    }

    fn carry_out(&mut self, ask: Ask, how_many: usize) -> Result<i64, String> {
        let sentences = self.sentences(ask, how_many)?;
        let shifts = self.run.shifts_of_work();
        let cost = match ask {
            Ask::MoreMachines { .. } => self.buy(sentences)?,
            Ask::FewerMachines { .. } => self.sell(sentences)?,
            // Nothing is paid: it costs the time that it stands still.
            Ask::Move { .. } => {
                let new = self.change(sentences)?;
                Arc::make_mut(&mut self.run.inputs).changes.extend(new);
                0
            }
            Ask::MorePeople { step, shift } => {
                self.run.hire(how_many, step, shifts[shift])?;
                self.keep(sentences);
                let rules = self.run.inputs.hiring.rules;
                rules.map_or(0, |it| it.price_of_a_hire as i64) * how_many as i64
            }
            Ask::FewerPeople { shift } => {
                let before = self.run.log.len();
                self.run.let_go(how_many, shifts[shift])?;
                let wages = self.run.floor.today.wages();
                let paid = |event: &Event| match event.what {
                    What::Leaves { paid, .. } => {
                        Some(crate::money::divided(paid * wages, AS_IN_THE_FILE) as i64)
                    }
                    _ => None,
                };
                let paid: Vec<i64> = self.run.log[before..].iter().filter_map(paid).collect();
                if paid.is_empty() {
                    return Err("nobody can leave".into());
                }
                self.keep(sentences);
                paid.iter().sum()
            }
        };
        if let Some(mine) = &mut self.run.in_charge {
            mine.spent += cost.max(0);
        }
        Ok(cost)
    }

    fn try_out(&mut self, ideas: &[(Ask, usize)]) -> Option<Vec<Vec<f64>>> {
        self.boss.luck.as_ref()?;
        if ideas.is_empty() {
            return Some(Vec::new());
        }
        if self.trial.is_none() {
            self.trial = self.begin_trial();
        }
        let (trial, mine) = (self.trial.as_ref()?, self.run.in_charge.as_ref()?);
        let without = trial.play(&mine.lines)?;
        let gains = ideas.iter().map(|&(ask, how_many)| {
            let with = self.sentences(ask, how_many).ok().and_then(|sentences| {
                let lines = [&mine.lines[..], &sentences[..]].concat();
                trial.play(&lines)
            });
            // What can't be said brings nothing.
            let with = with.unwrap_or_else(|| without.clone());
            with.iter().zip(&without).map(|(a, b)| a - b).collect()
        });
        Some(gains.collect())
    }
}
