//! Machines that are bought while the factory works. The boss decides all of it before the run, and no
//! method ever does (D-059, D-072).
//!
//! A machine is paid on the morning when it is ordered. It is delivered some working days later, stands in
//! the hall from then on, and whoever knows its step can use it. It breaks down as often as the others.
//!
//! `read` checks the whole list before the first day. Each purchase meets the factory as those before it
//! leave it. If one can't be done, there is a reason, and nothing is changed at all.
//!
//! **What it costs.** A run has only some weeks, and a machine lasts much longer. So a run pays the price,
//! and what the machine is still worth at the end counts as money, like the material that is left. It
//! loses its worth like the machines that are there already: the file says what all of them wear off in a
//! day (D-045), and each has a share of that by its price.

use crate::check::{drawing_of, is_ordinary, steps_of};
use crate::factory::{Breakdown, Factory, FactoryNumbers, MINUTES_PER_DAY, NO_STEP};
use crate::large::LargeNumbers;
use crate::made_up::{self, BreakdownSize};
use crate::map::{FloorMap, Square};
use crate::money::{Entry, Reason, divided};
use crate::numbers;
use crate::past_orders::with_commas;
use crate::score::open_minutes_between;
use crate::simulator::{Event, What};
use crate::value::Value;

/// A machine that the boss buys.
#[derive(Clone)]
pub struct Change {
    /// The morning when it is ordered.
    pub minute: u64,
    pub arrives: u64,
    /// Its place among the machines. Those that are bought come after those of the file.
    pub machine: usize,
    pub name: String,
    /// The name of the offer.
    pub offer: String,
    /// Where it will stand, and its sign on the map. `None` in a factory without a map.
    pub spot: Option<(Square, String)>,
    pub about: Kind,
    pub breakdowns: Vec<Breakdown>,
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
    wears_off_in_a_day: u64,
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
    Ordered { price: u64, arrives: u64 },
    /// It stands in the hall and can be used.
    Delivered,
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

/// The factory with one machine more.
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

    /// It is there now.
    pub fn with(&self, change: &Change) -> Result<Factory, String> {
        let Change { machine, about, .. } = change;
        self.changed(|numbers, map| {
            numbers.machine_steps[*machine] = about.step;
            if let Some(large) = about.large.clone() {
                let machine = *machine;
                let all = numbers.large_machines.get_or_insert_default();
                all.push(LargeNumbers { machine, ..large });
            }
            for &(step, more) in &about.places {
                numbers.places[step] = numbers.places[step].map(|places| places + more);
            }
            match (map, &change.spot) {
                (Some(map), Some((square, sign))) => map.put(*machine, sign, *square),
                _ => Ok(()), // without a map nothing has a place
            }
        })
    }

    fn changed(
        &self,
        change: impl FnOnce(&mut FactoryNumbers, Option<&mut FloorMap>) -> Result<(), String>,
    ) -> Result<Factory, String> {
        let (mut numbers, mut carts) = (self.numbers.clone(), self.carts.clone());
        change(&mut numbers, carts.as_mut().map(|carts| &mut carts.map))?;
        Factory::with_carts(numbers, carts)
    }
}

/// What was paid for machines until now, and what they are worth. Rent and wages are paid `until` then,
/// and the machines wear off as long, from their delivery on.
pub fn entries(changes: &[Change], log: &[Event], until: u64, open_minutes: u64) -> Vec<Entry> {
    let mut entries = Vec::new();
    for Event { minute, what } in log {
        let What::Machine(MachineNews { machine, now, .. }) = *what else {
            continue;
        };
        let (Now::Ordered { price, arrives }, Some(change)) =
            (now, changes.iter().find(|change| change.machine == machine))
        else {
            continue;
        };
        let open = open_minutes_between(arrives.min(until), until, open_minutes);
        let worn_off = divided(change.about.wears_off_in_a_day * open, open_minutes);
        let worth = price.saturating_sub(worn_off) as i64;
        let both = [
            (*minute, Reason::MachineBought, -(price as i64)),
            (until, Reason::WorthOfBought, worth),
        ];
        entries.extend(both.map(|(minute, reason, cents)| Entry {
            minute,
            reason,
            cents,
            order: None,
            machine: Some(machine),
        }));
    }
    entries
}

/// "day 6: buy Welding station for row 4, column 8". Rows and columns count from 1, as in `show floor`.
struct Said<'a> {
    day: u64,
    name: &'a str,
    square: Option<Square>,
}

const HOW_TO_SAY_IT: &str = "write it like \"day 6: buy Paint booth for row 4, column 8\"";

fn understand(line: &str) -> Option<Said<'_>> {
    let (day, what) = line.split_once(':')?;
    let day = day.trim().strip_prefix("day ")?.trim().parse().ok()?;
    let what = what.trim().strip_prefix("buy ")?;
    let (name, square) = match what.rsplit_once(" for row ") {
        Some((name, square)) => {
            let (row, column) = square.split_once(',')?;
            let column = column.trim().strip_prefix("column ")?;
            let from_0 = |number: &str| number.trim().parse::<usize>().ok()?.checked_sub(1);
            (name, Some((from_0(row)?, from_0(column)?)))
        }
        None => (what, None),
    };
    let name = name.trim();
    (day > 0).then_some(Said { day, name, square })
}

/// What the boss wants, in the order in which it begins, for a run of so many days. New orders only come
/// on the first `days_with_orders`. `whose` luck it is that the bought machines break down by.
///
/// An error says which sentence can't be done, and why.
pub fn read(
    file: &Value,
    lines: &[String],
    (days, days_with_orders): (u64, u64),
    whose: &str,
) -> Result<Vec<Change>, String> {
    let mut said = Vec::new();
    for line in lines {
        let one = understand(line).ok_or_else(|| format!("\"{line}\": {HOW_TO_SAY_IT}"))?;
        said.push((line, one));
    }
    said.sort_by_key(|(_, one)| one.day); // those of the same day keep their order
    let mut plan = Plan {
        file,
        days_with_orders,
        whose,
        map: drawing_of(file).and_then(|it| FloorMap::new(&it).ok()),
        money_left: in_cents(file.at("money_to_invest")),
        changes: Vec::new(),
    };
    for (line, one) in &said {
        let change = if one.day > days {
            Err(format!("the run ends on day {days}"))
        } else {
            plan.buy(one)
        };
        let change = change.map_err(|why| format!("\"{line}\": {why}"))?;
        plan.changes.push(change);
    }
    Ok(plan.changes)
}

/// The factory as it will be after the purchases so far.
struct Plan<'a> {
    file: &'a Value,
    days_with_orders: u64,
    whose: &'a str,
    map: Option<FloorMap>,
    /// In cents.
    money_left: u64,
    changes: Vec<Change>,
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
            return Err(format!(
                "it costs {price}, and {left} is left of `money_to_invest`"
            ));
        }
        let machine = self.file.at("machines").list().len() + self.changes.len();
        let name = self.new_name(said.name);
        let spot = self.place(machine, &name, about.step, said.square)?;
        self.money_left -= about.price;
        let arrives = morning_of(said.day + offer.at("there_after_working_days").whole());
        Ok(Change {
            minute: morning_of(said.day),
            arrives,
            machine,
            name,
            offer: said.name.into(),
            spot,
            about,
            breakdowns: self.breakdowns_of(machine, arrives),
        })
    }

    /// The offer's own name, or "Gear bench 2" for the second one.
    fn new_name(&self, offer: &str) -> String {
        let of_the_file = self.file.at("machines").list().iter();
        let mut taken: Vec<&str> = of_the_file.map(|it| it.at("id").text()).collect();
        taken.extend(self.changes.iter().map(|change| &*change.name));
        let mut name = offer.to_string();
        let mut number = 1;
        while taken.contains(&&*name) {
            number += 1;
            name = format!("{offer} {number}");
        }
        name
    }

    /// Puts it on the map of the plan. Its sign goes on from its neighbours: W6 after W5.
    fn place(
        &mut self,
        machine: usize,
        name: &str,
        step: usize,
        square: Option<Square>,
    ) -> Result<Option<(Square, String)>, String> {
        match (&mut self.map, square) {
            (None, None) => Ok(None),
            (None, Some(_)) => Err("this factory has no map, so leave the place out".into()),
            (Some(_), None) => Err(format!("say where: {HOW_TO_SAY_IT}")),
            (Some(map), Some(square)) => {
                let letter = map.letter(step);
                let number = map.signs().filter(|sign| sign.starts_with(&letter)).count() + 1;
                let sign = format!("{letter}{number}");
                map.expect_a_machine(name);
                map.put(machine, &sign, square)?;
                Ok(Some((square, sign)))
            }
        }
    }

    /// The offer for such a machine. Nobody sees any difference between two that do the same.
    fn offer_like(&self, machine: &Value) -> Option<&Value> {
        let what_it_does = |it: &Value| {
            let or_1 = |entry| it.at(entry).whole().max(1);
            let minutes = [it.at("minutes"), it.at("colour_change_minutes")].map(Value::whole);
            let (steps, in_one_go) = (steps_of(it).join(", "), it.at("in_one_go").is_yes());
            (steps, in_one_go, or_1("bikes"), or_1("people"), minutes)
        };
        let mut offers = self.file.at("machines_to_buy").list().iter();
        offers.find(|offer| what_it_does(offer) == what_it_does(machine))
    }

    fn kind_of(&self, offer: &Value) -> Kind {
        let steps = self.file.at("steps").texts();
        let place_of = |step: &str| steps.iter().position(|known| *known == step);
        let or_1 = |entry| offer.at(entry).whole().max(1) as usize;
        let waiting = self.file.at("waiting_places_per_machine");
        let more_places = |step: &str| {
            let places = waiting.at(step).whole() as usize * or_1("bikes");
            Some((place_of(step)?, places))
        };
        let places = steps_of(offer).into_iter().filter_map(more_places);
        let if_there = |entry| Some(offer.at(entry)).filter(|it| it.is_there());
        let also = offer.at("also").texts().into_iter();
        let large = LargeNumbers {
            machine: 0, // `Factory::with` knows it
            also: also.filter_map(place_of).collect(),
            in_one_go: offer.at("in_one_go").is_yes(),
            bikes: or_1("bikes"),
            people: or_1("people"),
            minutes: if_there("minutes").map(Value::number),
            paint_change_minutes: if_there("colour_change_minutes").map(Value::whole),
        };
        Kind {
            step: place_of(offer.at("step").text()).unwrap_or(0), // `check.rs` has seen that it exists
            large: (!is_ordinary(offer)).then_some(large),
            places: places.collect(),
            price: in_cents(offer.at("price")),
            wears_off_in_a_day: self.wears_off_in_a_day(offer.at("price").number()),
        }
    }

    /// Its share, by its price, of what all machines of the file wear off. In cents.
    fn wears_off_in_a_day(&self, price: f64) -> u64 {
        let price_of = |it: &Value| it.at("price").number();
        let on_offer = self.file.at("machines_to_buy").list();
        let average = on_offer.iter().map(price_of).sum::<f64>() / on_offer.len().max(1) as f64;
        // One that nobody offers counts like the average of those on offer.
        let new = |it: &Value| self.offer_like(it).map_or(average, price_of);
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

fn morning_of(day: u64) -> u64 {
    (day - 1) * MINUTES_PER_DAY
}

fn in_cents(amount: &Value) -> u64 {
    (amount.number() * 100.0).round() as u64
}
