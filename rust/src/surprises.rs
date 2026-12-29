//! What nobody expects in a what-if (D-041, D-064): machines are down, people are missing, more rush orders
//! come. Whoever plays asks for them before the run, and no method knows of them before they happen. Until
//! then the run is the same as without them, event for event.
//!
//! - **Machines down**: from a minute on, for exactly so long. It stops a job like a breakdown (D-022). Who
//!   repairs it is not our mechanic, and no van makes it faster: it takes as long as was said. What that
//!   repair costs is not known, so it is not in the money. If the machine is broken already, our mechanic can
//!   only begin after that time.
//! - **People missing**: from the opening on, like the ill ones (illness.rs), but also mechanics. Whoever is
//!   ill is paid. Whoever leaves never comes back, and is paid no more.
//! - **Rush orders**: more than would have come. Every one of them comes, whatever the reputation is.
//!
//! `read` understands them in the words of the boss.

use crate::changes::in_cents;
use crate::check::{minute, steps_of};
use crate::factory::MINUTES_PER_DAY;
use crate::money::{Entry, Reason, divided, minutes_at};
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
    \"weld-1 down for 3 days\", \"Noah is ill for 5 days\", \"Noah leaves\" or \"10 more rush \
    orders\", and before it, if you want, \"day 8:\" or \"day 8 at 10:00:\"";

/// All of one run.
#[derive(Clone, Default)]
pub struct Surprises {
    pub down: Vec<Down>,
    pub missing: Vec<Missing>,
    pub rush_orders: Vec<RushOrders>,
    /// Each sentence again, with all that was left out.
    pub in_words: Vec<String>,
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
    /// In cents. 0 for whoever is ill.
    saves_a_day: u64,
}

#[derive(Clone, Copy)]
pub struct RushOrders {
    pub minute: u64,
    pub how_many: u64,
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
        let all = down.chain(mornings.map(|day| day * MINUTES_PER_DAY));
        all.filter(|&minute| minute > now).min()
    }

    /// Whoever has left is paid no more. `wages`: of everybody, for a whole day.
    pub fn save_wages(&self, entries: &mut [Entry], wages: u64) {
        for entry in entries.iter_mut().filter(|it| it.reason == Reason::Wages) {
            let day = entry.minute / MINUTES_PER_DAY;
            let gone = self.missing.iter().filter(|it| it.includes(day));
            let saved: u64 = gone.map(|it| it.saves_a_day).sum();
            if saved > 0 {
                // The last day is only paid until the last bike is done.
                let paid = entry.cents.unsigned_abs() * wages.saturating_sub(saved);
                entry.cents = -(divided(paid, wages) as i64);
            }
        }
    }
}

/// An error says which sentence can't be done, and why. `days`: so many days bring orders, and after them
/// nothing begins any more.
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
        if !(1..=days).contains(&day) {
            return Err(format!(
                "orders come on day 1 to {days}, so choose one of these"
            ));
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
        let said = if what.contains(" rush order") {
            self.order_more(this_minute, what)?
        } else {
            self.take_down(file, this_minute, what)?
        };
        let (hour, minute) = ((opens + since_opening) / 60, (opens + since_opening) % 60);
        self.in_words
            .push(format!("day {day} at {hour:02}:{minute:02}: {said}"));
        Ok(())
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
            saves_a_day: days.map_or(wage_a_day(file, name), |_| 0),
        });
        Ok(match days {
            Some(days) => format!("{name} is ill for {}", count(days, "day")),
            None => format!("{name} leaves"),
        })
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

/// In cents. Seasonal people are only paid for the weeks when they are asked for (D-073), and nobody asks
/// for one who has left.
fn wage_a_day(file: &Value, name: &str) -> u64 {
    if file
        .at("seasonal_people")
        .at("people")
        .texts()
        .contains(&name)
    {
        return 0;
    }
    let wages = file.at("money").at("wages_an_hour");
    let (person, wage) = match file.at("workers").has(name) {
        true => (file.at("workers").at(name), wages.at("worker")),
        false => (file.at("mechanics").at(name), wages.at("mechanic")),
    };
    let shift = file.at("shifts").at(person.at("shift").text());
    let minutes = minute(shift.at("end")).saturating_sub(minute(shift.at("start")));
    minutes_at(minutes, in_cents(wage))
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
