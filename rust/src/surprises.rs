//! What nobody expects in a what-if (D-041, D-064): machines are down, people are missing, more rush orders
//! come. Whoever plays asks for them before the run, and no method knows of them before they happen. Until
//! then the run is the same as without them, event for event.
//!
//! - **Breakdowns**: at a minute, one more of those that happen by themselves (D-023): small, medium or large.
//!   Our mechanic has to repair it, and how long that takes is drawn from the numbers of the factory file.
//!   A machine that is broken already can't break again.
//! - **Sent home**: from a minute on until the next morning. A job in hand is still finished, like after a
//!   shift. A mechanic lets go of the repair he has in hand, and whoever comes next goes on with it. Who is
//!   sent home is paid.
//! - **Machines down**: from a minute on, for exactly so long. It stops a job like a breakdown (D-022). Who
//!   repairs it is not our mechanic, and no van makes it faster: it takes as long as was said. What that
//!   repair costs is not known, so it is not in the money. If the machine is broken already, our mechanic can
//!   only begin after that time.
//! - **People missing**: from the opening on, like the ill ones (illness.rs), but also mechanics. Whoever
//!   leaves never comes back. The wage of both goes on (D-064): whoever comes instead is paid too, and nobody
//!   looks like money to save.
//! - **Rush orders**: more than would have come. Every one of them comes, whatever the reputation is.
//! - **An order**: one that the boss has in hand: so many bikes of one model and colour, due at the closing of
//!   a day, rush or not. It comes like the others, and what it changes is in `new_orders.rs`.
//!
//! - **Hire**: "hire 3 for Weld in the morning", as in the plan of the boss (`hiring.rs`).
//!
//! `read` understands them in the words of the boss.

use crate::check::{minute, steps_of};
use crate::csv;
use crate::factory::{MINUTES_PER_DAY, Order};
use crate::format::MOST_BIKES_IN_AN_ORDER;
use crate::hiring::{self, Request};
use crate::made_up::DAYS_TO_FINISH;
use crate::numbers::opens;
use crate::value::Value;
use crate::waiting::Person;

/// Everything that a sentence can leave out: in the middle of a run, when the factory is full of work.
const USUAL_DAY: u64 = 8;
const USUAL_CLOCK: &str = "10:00";
/// Working days: a week.
const USUAL_ILLNESS: u64 = 5;

/// Of hours, days, machines or orders in one sentence.
const AT_MOST: u64 = 1000;

const HOW_TO_SAY_IT: &str = "write it like \"3 of 5 welding machines down for 4 hours\", \
    \"weld-1 has a large breakdown\", \
    \"Noah goes home\", \
    \"weld-1 down for 3 days\", \"Noah is ill for 5 days\", \"Noah leaves\", \"10 more rush \
    orders\", \"hire 3 for Weld in the morning\" or \
    \"an order for 8 City bikes in blue, due day 12\", and before it, if you want, \"day 8:\" or \"day 8 at 10:00:\"";

/// All of one run.
#[derive(Clone, Default)]
pub struct Surprises {
    pub breaks: Vec<Breaks>,
    pub goes_home: Vec<GoesHome>,
    pub down: Vec<Down>,
    pub missing: Vec<Missing>,
    pub rush_orders: Vec<RushOrders>,
    /// In the order in which they were said.
    pub new_orders: Vec<NewOrder>,
    /// Who is hired, and in which minute that is asked.
    pub people: Vec<(u64, Request)>,
    /// Each sentence again, with all that was left out.
    pub in_words: Vec<String>,
}

/// `size`: of `breakdowns` in the factory file, from 0.
#[derive(Clone, Copy)]
pub struct Breaks {
    pub minute: u64,
    pub machine: usize,
    pub size: usize,
}

#[derive(Clone, Copy)]
pub struct GoesHome {
    pub minute: u64,
    pub person: Person,
}

#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Down {
    pub machine: usize,
    pub from: u64,
    pub until: u64,
}

#[derive(Clone, Copy)]
pub struct Missing {
    pub person: Person,
    /// 0 is the first day of the run.
    pub first_day: u64,
    /// `None`: this person has left the factory.
    pub days: Option<u64>,
}

#[derive(Clone, Copy)]
pub struct RushOrders {
    pub minute: u64,
    pub how_many: u64,
}

#[derive(Clone)]
pub struct NewOrder {
    pub quantity: u64,
    /// `release` is when it comes.
    pub each: Order,
}

impl Missing {
    pub fn includes(&self, day: u64) -> bool {
        let is_back = self.days.is_some_and(|days| day >= self.first_day + days);
        day >= self.first_day && !is_back
    }
}

impl Surprises {
    pub fn is_missing(&self, day: u64) -> impl Iterator<Item = Person> {
        let today = self.missing.iter().filter(move |it| it.includes(day));
        today.map(|it| it.person)
    }

    pub fn has_left(&self, person: Person, day: u64) -> bool {
        let mut all = self.missing.iter();
        all.any(|it| it.person == person && it.days.is_none() && it.includes(day))
    }

    /// The next minute after `now` when one of them begins or somebody is back.
    pub fn next_change(&self, now: u64) -> Option<u64> {
        let down = self.down.iter().map(|it| it.from);
        let mornings = self.missing.iter().flat_map(|it| {
            let back = it.days.map(|days| it.first_day + days);
            [Some(it.first_day), back].into_iter().flatten()
        });
        // The morning after, whoever went home is back.
        let next_morning = |minute| (minute / MINUTES_PER_DAY + 1) * MINUTES_PER_DAY;
        let gone = self.goes_home.iter().map(|it| it.minute);
        let gone = gone.flat_map(|minute| [minute, next_morning(minute)]);
        let all = down.chain(mornings.map(|day| day * MINUTES_PER_DAY));
        let all = all.chain(gone);
        all.filter(|&minute| minute > now).min()
    }
}

/// An error says which sentence can't be done, and why. `days`: so many days bring orders. Machines can
/// still break in the days after them, in which the last bikes are finished.
pub fn read(file: &Value, lines: &[String], days: u64) -> Result<Surprises, String> {
    let mut all = Surprises::default();
    for line in lines {
        all.add(file, line, days)
            .map_err(|why| format!("\"{line}\": {why}"))?;
    }
    Ok(all)
}

impl Surprises {
    fn add(&mut self, file: &Value, line: &str, days: u64) -> Result<(), String> {
        // Not the one in 10:00.
        let (when, what) = match line.split_once(": ") {
            Some((when, what)) => (Some(when), what.trim()),
            None => (None, line.trim()),
        };
        let when = when.map_or(Some((USUAL_DAY, None)), day_and_clock);
        let (day, clock) = when.ok_or(HOW_TO_SAY_IT)?;
        let breaks = what.contains(" breakdown");
        let goes = what.ends_with(" goes home");
        let last = if breaks || goes {
            days + DAYS_TO_FINISH
        } else {
            days
        };
        if !(1..=last).contains(&day) {
            let which = if breaks || goes {
                "the run has"
            } else {
                "orders come on"
            };
            return Err(format!("{which} day 1 to {last}, so choose one of these"));
        }
        if hiring::is_about_people(what) {
            if clock.is_some() {
                return Err("people are asked for at the opening, so leave the time out".into());
            }
            let request = hiring::understand(file, what)?;
            self.people.push(((day - 1) * MINUTES_PER_DAY, request));
            self.in_words.push(format!("day {day}: {what}"));
            return Ok(());
        }
        if what.ends_with(" leaves") || what.contains(" is ill") {
            let said = self.miss_somebody(file, day, clock, what)?;
            self.in_words.push(format!("day {day}: {said}"));
            return Ok(());
        }
        let opens = opens(file);
        let since_opening = match clock {
            // Some factories open later than the usual clock.
            None => minute(&USUAL_CLOCK.into()).saturating_sub(opens),
            Some(clock) => (minute(&clock.into()).checked_sub(opens))
                .ok_or_else(|| format!("the factory is closed at {clock}"))?,
        };
        let this_minute = (day - 1) * MINUTES_PER_DAY + since_opening;
        let order = ["an order for ", "a rush order for "];
        let said = if order.iter().any(|start| what.starts_with(start)) {
            let closes = |day: u64| day * MINUTES_PER_DAY - opens; // of that day, from 1
            let days = (day, days + DAYS_TO_FINISH);
            self.order_these(file, this_minute, what, days, closes)?
        } else if what.contains(" rush order") {
            self.order_more(this_minute, what)?
        } else if breaks {
            self.break_down(file, this_minute, what)?
        } else if goes {
            self.send_home(file, this_minute, what)?
        } else {
            self.take_down(file, this_minute, what)?
        };
        let (hour, minute) = ((opens + since_opening) / 60, (opens + since_opening) % 60);
        self.in_words
            .push(format!("day {day} at {hour:02}:{minute:02}: {said}"));
        Ok(())
    }

    fn break_down(&mut self, file: &Value, minute: u64, what: &str) -> Result<String, String> {
        let (which, size) = what.split_once(" has a ").ok_or(HOW_TO_SAY_IT)?;
        let [size, "breakdown"] = words(size)[..] else {
            return Err(HOW_TO_SAY_IT.into());
        };
        let sizes = file.at("breakdowns").names();
        let place = sizes.iter().position(|known| *known == size);
        let size_at = place.ok_or_else(|| match sizes.is_empty() {
            true => "nothing in this factory breaks".to_string(),
            false => format!("a breakdown is one of: {}", sizes.join(", ")),
        })?;
        let machines = machines_called(file, which)?;
        self.breaks
            .extend(machines.iter().map(|&(machine, _)| Breaks {
                minute,
                machine,
                size: size_at,
            }));
        let names: Vec<&str> = machines.iter().map(|&(_, name)| name).collect();
        let has = if names.len() == 1 { "has" } else { "have" };
        Ok(format!("{} {has} a {size} breakdown", in_a_row(&names)))
    }

    fn send_home(&mut self, file: &Value, minute: u64, what: &str) -> Result<String, String> {
        let name = what.trim_end_matches(" goes home");
        let person = person_called(file, name)?;
        self.goes_home.push(GoesHome { minute, person });
        Ok(format!("{name} goes home"))
    }

    fn take_down(&mut self, file: &Value, from: u64, what: &str) -> Result<String, String> {
        let (which, how_long) = what.split_once(" down for ").ok_or(HOW_TO_SAY_IT)?;
        let which = which.trim_end_matches(" is").trim_end_matches(" are");
        let [number, unit] = words(how_long)[..] else {
            return Err(HOW_TO_SAY_IT.into());
        };
        let number = up_to_the_most(number).ok_or(HOW_TO_SAY_IT)?;
        let (minutes, unit) = match unit {
            "hour" | "hours" => (number * 60, "hour"),
            "day" | "days" => (number * MINUTES_PER_DAY, "day"),
            _ => return Err(HOW_TO_SAY_IT.into()),
        };
        let machines = machines_called(file, which)?;
        self.down.extend(machines.iter().map(|&(machine, _)| Down {
            machine,
            from,
            until: from + minutes,
        }));
        let names: Vec<&str> = machines.iter().map(|&(_, name)| name).collect();
        let are = if names.len() == 1 { "is" } else { "are" };
        let (names, how_long) = (in_a_row(&names), count(number, unit));
        Ok(format!("{names} {are} down for {how_long}"))
    }

    fn miss_somebody(
        &mut self,
        file: &Value,
        day: u64,
        clock: Option<&str>,
        what: &str,
    ) -> Result<String, String> {
        if clock.is_some() {
            return Err("people are missing from the opening on, so leave the time out".into());
        }
        let (name, days) = match what.split_once(" is ill") {
            Some((name, how_long)) => (name, Some(days_ill(how_long).ok_or(HOW_TO_SAY_IT)?)),
            None => (what.trim_end_matches(" leaves"), None),
        };
        let person = person_called(file, name)?;
        let mut before = self.missing.iter();
        if before.any(|it| it.person == person && it.days.is_none()) {
            return Err(format!("{name} has left already"));
        }
        self.missing.push(Missing {
            person,
            first_day: day - 1,
            days,
        });
        Ok(match days {
            Some(days) => format!("{name} is ill for {}", count(days, "day")),
            None => format!("{name} leaves"),
        })
    }

    /// "an order for 8 City bikes in blue, due day 12", or "a rush order for ...". `today` is the day on
    /// which it comes, `last` the last one of the run, and `closes` the last minute of a day.
    fn order_these(
        &mut self,
        file: &Value,
        minute: u64,
        what: &str,
        (today, last): (u64, u64),
        closes: impl Fn(u64) -> u64,
    ) -> Result<String, String> {
        let (start, rush) = match what.strip_prefix("a rush order for ") {
            Some(rest) => (rest, true),
            None => (what.trim_start_matches("an order for "), false),
        };
        let (bikes, due) = start.rsplit_once(", due day ").ok_or(HOW_TO_SAY_IT)?;
        let (number, which) = bikes.split_once(' ').ok_or(HOW_TO_SAY_IT)?;
        let many = which.split_once(" bikes in ");
        let both = many.or_else(|| which.split_once(" bike in "));
        let (model, colour) = both.ok_or(HOW_TO_SAY_IT)?;
        let how_many = number.parse().ok();
        let how_many = how_many.filter(|bikes| (1..=MOST_BIKES_IN_AN_ORDER).contains(bikes));
        let quantity =
            how_many.ok_or_else(|| format!("an order has 1 to {MOST_BIKES_IN_AN_ORDER} bikes"))?;
        let models = file.at("models").names();
        let colours = file.at("new_orders").at("colours").texts();
        let model_at = csv::one_of("model", &models, model)?;
        let colour_at = csv::one_of("colour", &colours, colour)?;
        let due = due.parse().ok();
        let due = due.filter(|due| (today..=last).contains(due));
        let due = due.ok_or_else(|| format!("it can be due on day {today} to {last}"))?;
        self.new_orders.push(NewOrder {
            quantity,
            each: Order {
                model: model_at,
                release: minute,
                deadline: closes(due),
                colour: Some(colour_at),
                rush,
            },
        });
        let kind = if rush { "a rush order" } else { "an order" };
        let bikes = if quantity == 1 { "bike" } else { "bikes" };
        let (model, colour) = (models[model_at], colours[colour_at]);
        Ok(format!(
            "{kind} for {quantity} {model} {bikes} in {colour}, due day {due}"
        ))
    }

    fn order_more(&mut self, minute: u64, what: &str) -> Result<String, String> {
        let [number, "more", "rush", "order" | "orders"] = words(what)[..] else {
            return Err(HOW_TO_SAY_IT.into());
        };
        let how_many = up_to_the_most(number).ok_or(HOW_TO_SAY_IT)?;
        self.rush_orders.push(RushOrders { minute, how_many });
        Ok(count(how_many, "more rush order"))
    }
}

/// "day 8" or "day 8 at 10:00".
fn day_and_clock(when: &str) -> Option<(u64, Option<&str>)> {
    match words(when)[..] {
        ["day", day] => Some((day.parse().ok()?, None)),
        ["day", day, "at", clock] => {
            let (hour, minute) = clock.split_once(':')?;
            let is_one = hour.parse::<u64>().ok()? < 24 && minute.parse::<u64>().ok()? < 60;
            (is_one && clock.len() == 5).then_some((day.parse().ok()?, Some(clock)))
        }
        _ => None,
    }
}

/// "" or "for 3 days".
fn days_ill(how_long: &str) -> Option<u64> {
    match words(how_long)[..] {
        [] => Some(USUAL_ILLNESS),
        ["for", days, "day" | "days"] => up_to_the_most(days),
        _ => None,
    }
}

fn person_called(file: &Value, name: &str) -> Result<Person, String> {
    let place_in = |group| {
        let names = file.at(group).names();
        names.iter().position(|known| *known == name)
    };
    let worker = place_in("workers").map(Person::Worker);
    let person = worker.or_else(|| place_in("mechanics").map(Person::Mechanic));
    person.ok_or_else(|| format!("nobody here is called '{name}'"))
}

/// "weld-1", or "3 of 5 welding machines": the first three that the file has for this step.
fn machines_called<'a>(file: &'a Value, which: &str) -> Result<Vec<(usize, &'a str)>, String> {
    let all = file.at("machines").list().iter().enumerate();
    let all = all.map(|(place, it)| (place, it.at("id").text(), it));
    if let Some((place, name, _)) = all.clone().find(|(_, name, _)| *name == which) {
        return Ok(vec![(place, name)]);
    }
    let nobody_knows = || format!("no machine is called '{which}': {HOW_TO_SAY_IT}");
    let which_words = words(which);
    let (how_many, of, step) = match &which_words[..] {
        [how_many, "of", of, step @ .., "machine" | "machines"] => (*how_many, Some(*of), step),
        [how_many, step @ .., "machine" | "machines"] => (*how_many, None, step),
        _ => return Err(nobody_knows()),
    };
    let how_many = up_to_the_most(how_many).ok_or_else(nobody_knows)?;
    let step = step.join(" ").to_lowercase();
    // "Weld" for "welding", "Assemble" for "assembling". Of two that fit, the longer one.
    let fits = |known: &&str| step.starts_with(known.to_lowercase().trim_end_matches('e'));
    let steps = file.at("steps").texts();
    let its_step = steps
        .iter()
        .copied()
        .filter(fits)
        .max_by_key(|known| known.len());
    let Some(its_step) = its_step.filter(|_| !step.is_empty()) else {
        let known = steps.join(", ");
        return Err(format!(
            "no step is called '{step}'. The steps are: {known}"
        ));
    };
    let its_own = all.filter(|(.., it)| steps_of(it).contains(&its_step));
    let mut its_own: Vec<_> = its_own.map(|(place, name, _)| (place, name)).collect();
    let there_are = its_own.len() as u64;
    let is_right = of.is_none_or(|of| of.parse() == Ok(there_are));
    if !is_right || how_many > there_are {
        let machines = count(there_are, "machine");
        return Err(format!("this factory has {machines} for {its_step}"));
    }
    its_own.truncate(how_many as usize);
    Ok(its_own)
}

fn words(text: &str) -> Vec<&str> {
    text.split_whitespace().collect()
}

fn up_to_the_most(number: &str) -> Option<u64> {
    let number = number.parse().ok()?;
    (1..=AT_MOST).contains(&number).then_some(number)
}

fn count(number: u64, what: &str) -> String {
    let s = if number == 1 { "" } else { "s" };
    format!("{number} {what}{s}")
}

/// "a, b and c".
fn in_a_row(names: &[&str]) -> String {
    match names {
        [first @ .., last] if !first.is_empty() => format!("{} and {last}", first.join(", ")),
        _ => names.concat(),
    }
}
