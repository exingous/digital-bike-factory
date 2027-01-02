//! Machines that are bought, moved and sold while the factory works. The boss decides all of it before the
//! run, and no method ever does (D-059, D-072).
//!
//! - **Bought**: paid on the morning when it is ordered. It is delivered some working days later, stands in
//!   the hall from then on, and whoever knows its step can use it. It breaks down as often as the others.
//! - **Moved**: it ends its job, then it stands still while it is taken down and set up again.
//! - **Sold**: it ends its job and leaves, and then the money is there. If it is broken it is repaired first,
//!   and it waits as long as no other machine works at its step. The last one made for a step stays with
//!   that step from then on: a method may no longer convert it to another one (D-048). It could, and then
//!   nobody could do that step any more, all places before it were full, and every bike was stuck.
//!
//! `read` checks the whole list before the first day. Each change meets the factory as those before it
//! leave it. If one can't be done, there is a reason, and nothing is changed at all.
//!
//! **What it costs.** A run has only some weeks, and a machine lasts much longer. So a run pays the price,
//! and what the machine is still worth at the end counts as money, like the material that is left. It
//! loses its worth like the machines that are there already: the file says what all of them wear off in a
//! day (D-045), and each has a share of that by its price. A machine that is sold takes its worth with it.
//! Nobody knows how old it is, so it counts as new on the first day: that is what it costs to have it again.
//! So a sale brings less than it costs, however short the run is.

use crate::carts::ride_metres;
use crate::check::{drawing_of, is_ordinary, steps_of};
use crate::factory::{Breakdown, Factory, FactoryNumbers, MINUTES_PER_DAY, NO_STEP};
use crate::hiring;
use crate::large::LargeNumbers;
use crate::made_up::{self, BreakdownSize};
use crate::map::{FloorMap, Square};
use crate::money::{Entry, Reason, divided};
use crate::numbers;
use crate::past_orders::with_commas;
use crate::score::open_minutes_between;
use crate::simulator::{Event, What};
use crate::value::{Value, entries};

/// Something that the boss does with one machine.
#[derive(Clone)]
pub struct Change {
    /// The morning when it begins.
    pub minute: u64,
    pub doing: Doing,
    /// Its place among the machines. Those that are bought come after those of the file.
    pub machine: usize,
    pub name: String,
    /// Where it will stand, and its sign on the map. `None` if it leaves, or in a factory without a map.
    pub spot: Option<(Square, String)>,
    pub about: Kind,
}

#[derive(Clone)]
pub enum Doing {
    Buy {
        arrives: u64,
        /// The name of the offer.
        offer: String,
        breakdowns: Vec<Breakdown>,
    },
    /// So many minutes while the factory is open. `saves`: metres that a cart drives less for each bike of
    /// it from then on (`carts::ride_metres`), below 0 if it is more.
    Move { minutes: u64, saves: f64 },
    /// `stay`: other machines that are now the last ones made for their step.
    Sell { stay: Vec<usize> },
}

/// What such a machine does, and what it costs. In cents.
#[derive(Clone)]
pub struct Kind {
    pub step: usize,
    /// `None`: an ordinary one.
    large: Option<LargeNumbers>,
    /// The step, and how many more bikes can wait before it when this machine is there.
    places: Vec<(usize, usize)>,
    pub price: u64,
    pub sold_for: u64,
    pub wears_off_in_a_day: u64,
}

/// For the log.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct MachineNews {
    pub machine: usize,
    pub now: Now,
    /// Where it stands, or will stand.
    pub square: Option<Square>,
}

#[derive(Clone, Copy, Debug, PartialEq)]
pub enum Now {
    /// The price is paid.
    Ordered {
        price: u64,
        arrives: u64,
    },
    /// It stands in the hall and can be used.
    Delivered,
    TakenDown {
        ready: u64,
    },
    Moved,
    /// It leaves as soon as it can.
    OnSale,
    /// It has left, and the money is there.
    Sold {
        price: u64,
    },
}

impl Change {
    pub fn news(&self, now: Now) -> What {
        What::Machine(MachineNews {
            machine: self.machine,
            now,
            square: self.spot.as_ref().map(|(square, _)| *square),
        })
    }
}

/// The factory with one machine more, less, or on another square.
impl Factory {
    /// Before a run in which it is bought: it has its place in all lists, and is not there yet.
    pub fn expect(&self, change: &Change) -> Result<Factory, String> {
        self.changed(|numbers, map| {
            numbers.machine_steps.push(NO_STEP);
            if let Some(map) = map {
                map.expect_a_machine(&change.name);
            }
            Ok(())
        })
    }

    /// It is there now. An error if its square is not free yet.
    pub fn with(&self, change: &Change) -> Result<Factory, String> {
        let Change { machine, about, .. } = change;
        self.moved(change)?.changed(|numbers, _| {
            numbers.machine_steps[*machine] = about.step;
            if let Some(large) = about.large.clone() {
                let machine = *machine;
                let all = numbers.large_machines.get_or_insert_default();
                all.push(LargeNumbers { machine, ..large });
            }
            for &(step, more) in &about.places {
                numbers.places[step] = numbers.places[step].map(|places| places + more);
            }
            Ok(())
        })
    }

    pub fn moved(&self, change: &Change) -> Result<Factory, String> {
        self.changed(|_, map| match (map, &change.spot) {
            (Some(map), Some((square, sign))) => map.put(change.machine, sign, *square),
            _ => Ok(()), // without a map nothing has a place
        })
    }

    pub fn without(&self, change: &Change) -> Result<Factory, String> {
        let Change { machine, about, .. } = change;
        self.changed(|numbers, map| {
            numbers.machine_steps[*machine] = NO_STEP;
            // A bike whose job stopped here still has to know what a job was here.
            let mut large = numbers.large_machines.iter_mut().flatten();
            if let Some(large) = large.find(|large| large.machine == *machine) {
                large.also.push(about.step);
            }
            for &(step, less) in &about.places {
                numbers.places[step] = numbers.places[step].map(|places| places - less);
            }
            if let Some(map) = map {
                map.take_away(*machine);
            }
            Ok(())
        })
    }

    fn changed(
        &self,
        change: impl FnOnce(&mut FactoryNumbers, Option<&mut FloorMap>) -> Result<(), String>,
    ) -> Result<Factory, String> {
        let (mut numbers, mut carts) = (self.numbers.clone(), self.carts.clone());
        change(&mut numbers, carts.as_mut().map(|carts| &mut carts.map))?;
        let mut factory = Factory::with_carts(numbers, carts)?;
        factory.stay.clone_from(&self.stay);
        Ok(factory)
    }
}

/// The factory from each minute on at which a machine came, moved or left. The first one is `now`, as the run
/// begins.
pub fn factories(
    mut now: Factory,
    changes: &[Change],
    log: &[Event],
) -> Result<Vec<(u64, Factory)>, String> {
    let mut all = vec![(0, now.clone())];
    for Event { minute, what } in log {
        let What::Machine(news) = what else { continue };
        let mut its_own = changes.iter().filter(|it| it.machine == news.machine);
        // A machine can move twice, to different squares.
        let is_there = |it: &&Change| it.spot.as_ref().map(|(square, _)| *square) == news.square;
        let Some(change) = its_own.find(is_there) else {
            continue;
        };
        now = match news.now {
            Now::Delivered => now.with(change)?,
            Now::TakenDown { .. } => now.moved(change)?,
            Now::Sold { .. } => now.without(change)?,
            _ => continue,
        };
        all.push((*minute, now.clone()));
    }
    Ok(all)
}

/// What was paid for machines and what came in until now, and what they are worth. Rent and wages are paid `until` then,
/// and the machines wear off as long: from the first day, or from their delivery on.
pub fn entries(changes: &[Change], log: &[Event], until: u64, open_minutes: u64) -> Vec<Entry> {
    let mut entries = Vec::new();
    for Event { minute, what } in log {
        let What::Machine(MachineNews { machine, now, .. }) = *what else {
            continue;
        };
        let Some(change) = changes.iter().find(|change| change.machine == machine) else {
            continue;
        };
        let since = match change.doing {
            Doing::Buy { arrives, .. } => arrives.min(until),
            _ => 0,
        };
        let open = open_minutes_between(since, until, open_minutes);
        let worn_off = divided(change.about.wears_off_in_a_day * open, open_minutes);
        let worth = change.about.price.saturating_sub(worn_off) as i64;
        let both = match now {
            Now::Ordered { price, .. } => [
                (*minute, Reason::MachineBought, -(price as i64)),
                (until, Reason::WorthOfBought, worth),
            ],
            Now::Sold { price } => [
                (*minute, Reason::MachineSold, price as i64),
                (until, Reason::WorthOfSold, -worth),
            ],
            _ => continue,
        };
        entries.extend(both.map(|(minute, reason, cents)| Entry {
            minute,
            reason,
            cents,
            order: None,
            machine: Some(machine),
            in_work: false,
        }));
    }
    entries
}

/// "day 6: buy Welding station for row 4, column 8". Rows and columns count from 1, as in `show floor`.
struct Said<'a> {
    day: u64,
    verb: &'a str,
    name: &'a str,
    square: Option<Square>,
}

const HOW_TO_SAY_IT: &str = "write it like \"day 6: buy Paint booth for row 4, column 8\", \
    \"day 6: move weld-2 to row 4, column 8\" or \"day 6: sell weld-2\"";

const NO_OFFER: &str = "no offer is for such a machine";

fn understand(line: &str) -> Option<Said<'_>> {
    let (day, what) = line.split_once(':')?;
    let day = day.trim().strip_prefix("day ")?.trim().parse().ok()?;
    let (verb, what) = what.trim().split_once(' ')?;
    let place = match verb {
        "buy" => what.rsplit_once(" for row "),
        "move" => what.rsplit_once(" to row "),
        "sell" => None,
        _ => return None,
    };
    let (name, square) = match place {
        Some((name, square)) => {
            let (row, column) = square.split_once(',')?;
            let column = column.trim().strip_prefix("column ")?;
            let from_0 = |number: &str| number.trim().parse::<usize>().ok()?.checked_sub(1);
            (name, Some((from_0(row)?, from_0(column)?)))
        }
        None => (what, None),
    };
    let name = name.trim();
    (day > 0 && !name.is_empty()).then_some(Said {
        day,
        verb,
        name,
        square,
    })
}

/// What the boss wants, in the order in which it begins, for a run of so many days. New orders only come
/// on the first `days_with_orders`. `whose` luck it is that the bought machines break down by.
///
/// An error says which sentence can't be done, and why.
pub fn read(
    file: &Value,
    lines: &[String],
    days: (u64, u64),
    whose: &str,
) -> Result<Vec<Change>, String> {
    read_on(file, &map_of(file), lines, days, whose)
}

/// The map of the factory as it is in the file. Measuring it takes a moment.
pub fn map_of(file: &Value) -> Option<FloorMap> {
    drawing_of(file).and_then(|it| FloorMap::new(&it).ok())
}

/// As `read`, for those who read many plans of one factory: the map is measured once (`map_of`).
pub fn read_on(
    file: &Value,
    map: &Option<FloorMap>,
    lines: &[String],
    days: (u64, u64),
    whose: &str,
) -> Result<Vec<Change>, String> {
    if lines.is_empty() {
        return Ok(Vec::new());
    }
    let (answers, _) = go_through(file, map, lines, days, whose);
    let answers = answers.into_iter().map(|Answer { line, change, .. }| {
        change.map_err(|why| format!("\"{line}\": {why}")) // the first one is enough
    });
    answers.collect()
}

/// The plan in the file (`planned_changes`) for its page: each sentence with what it is about, and why it
/// can't be done if it can't. And the money that is left to invest, in cents.
pub fn for_page(file: &Value, days: u64) -> Value {
    let lines = planned_in(file);
    let (answers, money_left) = go_through(file, &map_of(file), &lines, (days, days), "nobody");
    let step_of = |change: &Change| file.at("steps").texts()[change.about.step].to_string();
    let one = |Answer { line, said, change }: &Answer| {
        let (said, why) = (said.as_ref(), change.as_ref().err().cloned());
        let change = change.as_ref().ok();
        let arrives = change.and_then(|it| match it.doing {
            Doing::Buy { arrives, .. } => Some(arrives / MINUTES_PER_DAY + 1),
            _ => None,
        });
        let square = said.and_then(|said| said.square);
        entries! {
            "line": *line, "why": why, "day": said.map(|said| said.day),
            "verb": said.map(|said| said.verb), "name": said.map(|said| said.name),
            "square": square.map(|(row, column)| vec![row.into(), column.into()]),
            "machine": change.map(|it| it.machine), "step": change.map(step_of),
            "sign": change.and_then(|it| it.spot.clone()).map(|(_, sign)| sign),
            "price": change.map(|it| it.about.price), "soldFor": change.map(|it| it.about.sold_for),
            "arrives": arrives,
        }
    };
    let changes: Vec<Value> = answers.iter().map(one).collect();
    entries! { "days": days, "moneyLeft": money_left, "changes": changes }
}

fn is_about_people(line: &str) -> bool {
    let what = line.split_once(": ");
    what.is_some_and(|(_, what)| hiring::is_about_people(what.trim()))
}

pub fn planned_in(file: &Value) -> Vec<String> {
    let lines = file.at("planned_changes").texts().into_iter();
    lines.map(String::from).collect()
}

struct Answer<'a> {
    line: &'a str,
    /// `None`: nobody can understand it.
    said: Option<Said<'a>>,
    change: Result<Change, String>,
}

/// One answer to each sentence. After one that can't be done the others go on as if nobody had said it.
fn go_through<'a>(
    file: &Value,
    map: &Option<FloorMap>,
    lines: &'a [String],
    (days, days_with_orders): (u64, u64),
    whose: &str,
) -> (Vec<Answer<'a>>, u64) {
    // Those about people are read in `hiring.rs`.
    let lines = lines.iter().filter(|line| !is_about_people(line));
    let mut said: Vec<_> = lines.map(|line| (line, understand(line))).collect();
    said.sort_by_key(|(_, one)| one.as_ref().map(|one| one.day)); // of the same day: as in the list
    let machines = file.at("machines").list().iter();
    let machines = machines.map(|entry| Planned {
        name: entry.at("id").text().into(),
        entry,
        there_from_day: 0,
        is_sold: false,
    });
    let mut plan = Plan {
        file,
        days_with_orders,
        whose,
        map: map.clone(),
        machines: machines.collect(),
        money_left: in_cents(file.at("money_to_invest")),
    };
    let answer = |(line, said): (&'a String, Option<Said<'a>>)| {
        let before = plan.clone();
        let change = match &said {
            None => Err(HOW_TO_SAY_IT.into()),
            Some(one) if one.day > days => Err(format!("the run ends on day {days}")),
            Some(one) => match one.verb {
                "buy" => plan.buy(one),
                "move" => plan.move_one(one),
                _ => plan.sell(one),
            },
        };
        if change.is_err() {
            plan = before;
        }
        Answer { line, said, change }
    };
    let answers = said.into_iter().map(answer).collect();
    (answers, plan.money_left)
}

/// The offer for such a machine.
fn offer_like<'a>(file: &'a Value, machine: &Value) -> Option<&'a Value> {
    let mut offers = file.at("machines_to_buy").list().iter();
    offers.find(|offer| do_the_same(offer, machine))
}

/// The one by which it was bought. For a machine of the file, the offer for such a one.
fn offer_for<'a>(file: &'a Value, machine: &'a Value) -> Option<&'a Value> {
    match machine.has("price") {
        true => Some(machine),
        false => offer_like(file, machine),
    }
}

/// How long this machine (or this offer) stands still when it is moved, in open minutes. `None`: nobody
/// offers such a one.
pub fn moving_minutes(file: &Value, machine: &Value) -> Option<u64> {
    let offer = offer_for(file, machine)?;
    Some(offer.at("moving_takes_hours").whole() * 60)
}

/// For each model that needs this step, the step after it: `None` if the bike is done then.
fn steps_after(file: &Value, step: usize) -> Vec<Option<usize>> {
    let steps = file.at("steps").texts();
    let models = file.at("models").entries();
    let needs = |model: &&Value, step: usize| model.at("minutes").has(steps[step]);
    let all = models.iter().map(|(_, model)| model);
    let its = all.filter(|model| needs(model, step));
    let after = |model| (step + 1..steps.len()).find(|&later| needs(&model, later));
    its.map(after).collect()
}

/// The factory as it will be after the changes so far.
#[derive(Clone)]
struct Plan<'a> {
    file: &'a Value,
    days_with_orders: u64,
    whose: &'a str,
    map: Option<FloorMap>,
    machines: Vec<Planned<'a>>,
    /// In cents.
    money_left: u64,
}

#[derive(Clone)]
struct Planned<'a> {
    name: String,
    /// What the file says about it, or about the one that is bought.
    entry: &'a Value,
    there_from_day: u64,
    is_sold: bool,
}

impl Plan<'_> {
    fn buy(&mut self, said: &Said) -> Result<Change, String> {
        let offers = self.file.at("machines_to_buy").list();
        let Some(offer) = offers.iter().find(|it| it.at("id").text() == said.name) else {
            let all: Vec<&str> = offers.iter().map(|it| it.at("id").text()).collect();
            return Err(if all.is_empty() {
                "no machine is offered: the factory file has no `machines_to_buy`".into()
            } else {
                format!("nobody offers that. On offer: {}", all.join(", "))
            });
        };
        let about = self.kind_of(offer);
        if about.price > self.money_left {
            let (price, left) = (self.shown(about.price), self.shown(self.money_left));
            return Err(format!("it costs {price}, and {left} is left to invest"));
        }
        let machine = self.machines.len();
        let there_from_day = said.day + offer.at("there_after_working_days").whole();
        self.machines.push(Planned {
            name: self.new_name(said.name),
            entry: offer,
            there_from_day,
            is_sold: false,
        });
        let spot = self.place(machine, about.step, said.square)?;
        self.money_left -= about.price;
        let arrives = morning_of(there_from_day);
        let doing = Doing::Buy {
            arrives,
            offer: said.name.into(),
            breakdowns: self.breakdowns_of(machine, arrives),
        };
        Ok(self.change(said, doing, machine, spot, about))
    }

    fn move_one(&mut self, said: &Said) -> Result<Change, String> {
        let machine = self.find(said)?;
        let entry = self.machines[machine].entry;
        let Some(minutes) = moving_minutes(self.file, entry) else {
            return Err(format!("{NO_OFFER}, so nobody knows how long that takes"));
        };
        let about = self.kind_of(entry);
        let next = steps_after(self.file, about.step);
        // What a cart drives for a bike of it, on the square where it stands now.
        let ride = |map: &Option<FloorMap>| {
            let map = map.as_ref()?;
            let (row, column) = map.square(machine);
            ride_metres(map, &next)[row][column]
        };
        let before = ride(&self.map);
        let spot = self.place(machine, about.step, said.square)?;
        let saves = before.zip(ride(&self.map)).map_or(0.0, |(a, b)| a - b);
        let doing = Doing::Move { minutes, saves };
        Ok(self.change(said, doing, machine, spot, about))
    }

    fn sell(&mut self, said: &Said) -> Result<Change, String> {
        let machine = self.find(said)?;
        let entry = self.machines[machine].entry;
        if offer_for(self.file, entry).is_none() {
            return Err(format!("{NO_OFFER}, so nobody knows what one gets for it"));
        }
        self.machines[machine].is_sold = true;
        let mut stay = Vec::new();
        let models = self.file.at("models").entries();
        for step in steps_of(entry) {
            let does_it = |(place, it): (usize, &Planned)| {
                let is_there = !it.is_sold && it.there_from_day <= said.day;
                (is_there && steps_of(it.entry).contains(&step)).then_some(place)
            };
            let others: Vec<usize> = self
                .machines
                .iter()
                .enumerate()
                .filter_map(does_it)
                .collect();
            let is_needed = models
                .iter()
                .any(|(_, model)| model.at("minutes").has(step));
            match others[..] {
                [] if is_needed => return Err(format!("then no machine could do '{step}'")),
                [last] => stay.push(last),
                _ => {}
            }
        }
        let about = self.kind_of(entry);
        self.money_left += about.sold_for;
        if let Some(map) = &mut self.map {
            map.take_away(machine);
        }
        Ok(self.change(said, Doing::Sell { stay }, machine, None, about))
    }

    fn change(
        &self,
        said: &Said,
        doing: Doing,
        machine: usize,
        spot: Option<(Square, String)>,
        about: Kind,
    ) -> Change {
        Change {
            minute: morning_of(said.day),
            doing,
            machine,
            name: self.machines[machine].name.clone(),
            spot,
            about,
        }
    }

    /// The machine with this name, or with this sign on the map, if it is there on that day.
    fn find(&self, said: &Said) -> Result<usize, String> {
        let by_sign = || self.map.as_ref()?.place(said.name);
        let mut names = self.machines.iter().map(|it| &*it.name);
        let machine = names.position(|name| name == said.name).or_else(by_sign);
        match machine.and_then(|machine| Some((machine, self.machines.get(machine)?))) {
            None => Err(format!("no machine is called '{}'", said.name)),
            Some((_, it)) if it.is_sold => Err("it is sold already".into()),
            Some((_, it)) if it.there_from_day > said.day => {
                Err(format!("it is only delivered on day {}", it.there_from_day))
            }
            Some((machine, _)) => Ok(machine),
        }
    }

    /// The offer's own name, or "Gear bench 2" for the second one.
    fn new_name(&self, offer: &str) -> String {
        let taken: Vec<&str> = self.machines.iter().map(|it| &*it.name).collect();
        let mut name = offer.to_string();
        let mut number = 1;
        while taken.contains(&&*name) {
            number += 1;
            name = format!("{offer} {number}");
        }
        name
    }

    /// Puts it on the map of the plan. The sign of a new one goes on from its neighbours: W6 after W5, also
    /// if W5 is sold.
    fn place(
        &mut self,
        machine: usize,
        step: usize,
        square: Option<Square>,
    ) -> Result<Option<(Square, String)>, String> {
        match (&mut self.map, square) {
            (None, None) => Ok(None),
            (None, Some(_)) => Err("this factory has no map, so leave the place out".into()),
            (Some(_), None) => Err(format!("say where: {HOW_TO_SAY_IT}")),
            (Some(map), Some(square)) => {
                let mut sign = map.signs().nth(machine).unwrap_or_default().to_string();
                if self.machines.len() > map.machines {
                    let its_step = self.machines[machine].entry.at("step");
                    let of_its_step = self
                        .machines
                        .iter()
                        .filter(|it| it.entry.at("step") == its_step);
                    sign = format!("{}{}", map.letter(step), of_its_step.count());
                    map.expect_a_machine(&self.machines[machine].name);
                }
                map.put(machine, &sign, square)?;
                Ok(Some((square, sign)))
            }
        }
    }

    /// Of a machine or an offer.
    fn kind_of(&self, machine: &Value) -> Kind {
        let offer = offer_for(self.file, machine).unwrap_or(&Value::Nothing);
        let steps = self.file.at("steps").texts();
        let place_of = |step: &str| steps.iter().position(|known| *known == step);
        let or_1 = |entry| machine.at(entry).whole().max(1) as usize;
        let waiting = self.file.at("waiting_places_per_machine");
        let more_places = |step: &str| {
            let places = waiting.at(step).whole() as usize * or_1("bikes");
            Some((place_of(step)?, places))
        };
        let places = steps_of(machine).into_iter().filter_map(more_places);
        let if_there = |entry| Some(machine.at(entry)).filter(|it| it.is_there());
        let also = machine.at("also").texts().into_iter();
        let large = LargeNumbers {
            machine: 0, // `Factory::with` knows it
            also: also.filter_map(place_of).collect(),
            in_one_go: machine.at("in_one_go").is_yes(),
            bikes: or_1("bikes"),
            people: or_1("people"),
            minutes: if_there("minutes").map(Value::number),
            paint_change_minutes: if_there("colour_change_minutes").map(Value::whole),
        };
        Kind {
            step: place_of(machine.at("step").text()).unwrap_or(0), // `check.rs` has seen that it exists
            large: (!is_ordinary(machine)).then_some(large),
            places: places.collect(),
            price: in_cents(offer.at("price")),
            sold_for: in_cents(offer.at("sold_for")),
            wears_off_in_a_day: self.wears_off_in_a_day(offer.at("price").number()),
        }
    }

    /// Its share, by its price, of what all machines of the file wear off. In cents.
    fn wears_off_in_a_day(&self, price: f64) -> u64 {
        let price_of = |it: &Value| it.at("price").number();
        let on_offer = self.file.at("machines_to_buy").list();
        let average = on_offer.iter().map(price_of).sum::<f64>() / on_offer.len().max(1) as f64;
        // One that nobody offers counts like the average of those on offer.
        let new = |it: &Value| offer_like(self.file, it).map_or(average, price_of);
        let of_all: f64 = self.file.at("machines").list().iter().map(new).sum();
        let each_day = self.file.at("money").at("each_day");
        let all_wear_off = in_cents(each_day.at("wear_of_the_machines")) as f64;
        (all_wear_off * price / of_all.max(1.0)).round() as u64
    }

    /// A machine that is bought has a luck of its own, so what happens to the others stays the same.
    fn breakdowns_of(&self, machine: usize, arrives: u64) -> Vec<Breakdown> {
        let luck = numbers::of_luck(self.file);
        let from_to = |range: &Value| match range.list() {
            [from, to] => (from.whole(), to.whole()),
            _ => (0, 0),
        };
        let machines = self.file.at("machines").list().len();
        let size = |size: &Value| BreakdownSize {
            average_per_day: size.at("average_per_day").number() / machines as f64,
            hands_on_minutes: from_to(size.at("hands_on_minutes")),
            wait_for_part_minutes: from_to(size.at("wait_for_part_minutes")),
        };
        let sizes: Vec<_> = luck.at("breakdowns").list().iter().map(size).collect();
        let (open_minutes, days) = (luck.at("open_minutes").whole(), self.days_with_orders);
        let whose = format!("{}, bought machine {}", self.whose, machine - machines + 1);
        let all = made_up::breakdowns(&sizes, 1, open_minutes, days, &whose);
        let its_own = all.into_iter().filter(|it| it.minute >= arrives);
        its_own.map(|it| Breakdown { machine, ..it }).collect()
    }

    fn shown(&self, cents: u64) -> String {
        let currency = self.file.at("money").at("currency").text();
        let rest = match cents % 100 {
            0 => String::new(),
            rest => format!(".{rest:02}"),
        };
        format!("{currency}{}{rest}", with_commas(cents / 100))
    }
}

/// Two machines or offers. Nobody sees any difference between two that do the same.
pub fn do_the_same(one: &Value, other: &Value) -> bool {
    let what_it_does = |it: &Value| {
        let or_1 = |entry| it.at(entry).whole().max(1);
        let minutes = [it.at("minutes"), it.at("colour_change_minutes")].map(Value::whole);
        let (steps, in_one_go) = (steps_of(it).join(", "), it.at("in_one_go").is_yes());
        (steps, in_one_go, or_1("bikes"), or_1("people"), minutes)
    };
    what_it_does(one) == what_it_does(other)
}

fn morning_of(day: u64) -> u64 {
    (day - 1) * MINUTES_PER_DAY
}

pub fn in_cents(amount: &Value) -> u64 {
    (amount.number() * 100.0).round() as u64
}
