//! People are hired and let go during a run (D-078). Only where the factory file has `hiring`.
//!
//! Whoever asks, the boss in a plan or later a method, gives a number and a shift, and for new people a
//! step. Who comes and who leaves, this rule says, and no name is ever asked for (D-064):
//!
//! - **Paid when asked.** The new people start so many weeks later, on a morning.
//! - **What they know**: the step asked for, and a few others: those that the fewest of their shift know.
//! - **Slow at first**, like somebody who has just had the lessons of a step (lessons.rs), and faster with
//!   each job. So a factory with `hiring` needs `lessons`.
//! - **Ill like anybody** (illness.rs), with luck of their own.
//! - **The last who came leaves first**, on the morning when it is asked, and is paid so many weeks of wages.
//!   Whoever is needed so that the shift can still do a step stays. Who is how fast plays no part.
//!   Seasonal people are not let go: they are asked for week by week (D-073).
//!
//! The simulator has no names. A new person is one more at the end of its list of workers, and
//! `newcomers` says what to call them.

use crate::check::minute;
use crate::factory::{Factory, MINUTES_PER_DAY, Shift, Worker};
use crate::floor::Floor;
use crate::illness::{Illness, IllnessNumbers, illnesses};
use crate::numbers::opens;
use crate::value::Value;

/// Of one run. It takes long enough to make up the illnesses of so many.
pub const MOST_NEW: usize = 1000;

/// The part of the factory file about it, in cents.
#[derive(Clone, Copy)]
pub struct HiringRules {
    pub price_of_a_hire: u64,
    pub weeks_until_start: u64,
    pub other_steps: usize,
    pub weeks_of_wages_to_leave: u64,
    /// What an hour of a worker costs.
    pub price_of_an_hour: u64,
}

#[derive(Clone, Copy, Debug, PartialEq)]
pub enum Request {
    Hire {
        people: usize,
        step: usize,
        shift: Shift,
    },
    LetGo {
        people: usize,
        shift: Shift,
    },
}

/// All about hiring that is there before a run. Empty where the file has no `hiring`.
#[derive(Clone, Default)]
pub struct Hiring {
    pub rules: Option<HiringRules>,
    /// What the boss plans: the minute when it is asked, the earliest first.
    pub planned: Vec<(u64, Request)>,
    /// Of those who may come, by the place that they will have among the workers.
    pub illnesses: Vec<Illness>,
}

const HOW_TO_SAY_IT: &str = "write it like \"day 6: hire 3 for Weld in the morning\" or \"day 30: 2 fewer \
    in the evening\"";

/// Is this about people and not about a machine? `what` is the sentence without its day.
pub fn is_about_people(what: &str) -> bool {
    what.starts_with("hire ") || what.contains(" fewer")
}

/// "hire 3 for Weld in the morning" or "2 fewer in the evening". `file`: of the factory.
pub fn understand(file: &Value, what: &str) -> Result<Request, String> {
    if !file.at("hiring").is_there() {
        return Err("this factory file has no `hiring`, so nobody can be hired or let go".into());
    }
    let (how_many, shift) = what.rsplit_once(" in the ").ok_or(HOW_TO_SAY_IT)?;
    let shifts = file.at("shifts").names();
    let is_it = |known: &&&str| known.eq_ignore_ascii_case(shift.trim());
    let shift = shifts.iter().find(is_it).ok_or_else(|| {
        let known = shifts.join(", ");
        format!("there is no shift '{shift}' (known: {known})")
    })?;
    let shift = shift_called(file, shift);
    let number = |text: &str| {
        let number = text.trim().parse().ok();
        let number = number.filter(|number| (1..=MOST_NEW).contains(number));
        number.ok_or_else(|| format!("1 to {MOST_NEW} people at a time"))
    };
    if let Some(how_many) = how_many.strip_suffix(" fewer") {
        let people = number(how_many)?;
        return Ok(Request::LetGo { people, shift });
    }

    let (people, step) = how_many
        .strip_prefix("hire ")
        .and_then(|rest| rest.split_once(" for "))
        .ok_or(HOW_TO_SAY_IT)?;
    let people = number(people)?;
    let steps = file.at("steps").texts();
    let place = steps
        .iter()
        .position(|known| known.eq_ignore_ascii_case(step.trim()));
    let step = place.ok_or_else(|| {
        let known = steps.join(", ");
        format!("there is no step '{step}' (known: {known})")
    })?;
    Ok(Request::Hire {
        people,
        step,
        shift,
    })
}

/// As the simulator knows it: in minutes since the factory opens.
fn shift_called(file: &Value, name: &str) -> Shift {
    let times = file.at("shifts").at(name);
    let since_opening = |clock| minute(times.at(clock)).saturating_sub(opens(file));
    Shift {
        start: since_opening("start"),
        end: since_opening("end"),
    }
}

/// The sentences about people among `lines`, like "day 6: hire 3 for Weld in the morning", for a run of so
/// many `days`. The others are about machines (changes.rs). `whose` luck it is that the new people are ill by.
///
/// An error says which sentence can't be done, and why.
pub fn read(file: &Value, lines: &[String], days: u64, whose: &str) -> Result<Hiring, String> {
    let mut hiring = Hiring::default();
    let rules = file.at("hiring");
    if rules.is_there() {
        let money = file.at("money");
        let cents = |value: &Value| (value.number() * 100.0).round() as u64;
        hiring.rules = Some(HiringRules {
            price_of_a_hire: cents(rules.at("cost_to_hire")),
            weeks_until_start: rules.at("weeks_until_start").whole(),
            other_steps: rules.at("other_steps").whole() as usize,
            weeks_of_wages_to_leave: rules.at("weeks_of_wages_to_leave").whole(),
            price_of_an_hour: cents(money.at("wages_an_hour").at("worker")),
        });
        hiring.illnesses = illnesses_of_new(file, days, whose);
    }
    hiring.planned = planned(file, lines, days)?;
    Ok(hiring)
}

/// What the sentences about people ask for, and in which minute, the earliest first.
pub fn planned(file: &Value, lines: &[String], days: u64) -> Result<Vec<(u64, Request)>, String> {
    let mut planned = Vec::new();
    for line in lines {
        let Some((day, what)) = line.split_once(": ") else {
            continue;
        };
        if !is_about_people(what.trim()) {
            continue;
        }
        let day = day.strip_prefix("day ").and_then(|day| day.parse().ok());
        let request = match day.filter(|&day: &u64| day > 0) {
            None => Err(HOW_TO_SAY_IT.into()),
            Some(day) if day > days => Err(format!("the run ends on day {days}")),
            Some(day) => {
                understand(file, what.trim()).map(|request| ((day - 1) * MINUTES_PER_DAY, request))
            }
        };
        let request = request.map_err(|why| format!("\"{line}\": {why}"))?;
        planned.push(request);
    }
    planned.sort_by_key(|&(minute, _)| minute); // of the same day: as in the list
    Ok(planned)
}

/// Like the illnesses of those in the file, which stay as they are.
fn illnesses_of_new(file: &Value, days: u64, whose: &str) -> Vec<Illness> {
    let illness = file.at("illness");
    if !illness.is_there() {
        return Vec::new();
    }
    let there = file.at("workers").entries().len();
    let working_days = illness.at("working_days");
    let numbers = IllnessNumbers {
        people: there + MOST_NEW,
        days_a_year: illness.at("days_a_year").number(),
        working_days: (
            working_days.at("shortest").whole(),
            working_days.at("longest").whole(),
        ),
    };
    let mut all = illnesses(&numbers, days, whose);
    all.retain(|illness| illness.worker >= there);
    all
}

/// What somebody new for this step and shift can do, for each step: at `speed`, or not at all.
pub fn skills_of_new(
    factory: &Factory,
    floor: &Floor,
    step: usize,
    shift: Shift,
    speed: f64,
    others: usize,
) -> Worker {
    let workers = &factory.numbers.workers;
    let team = team(factory, floor, shift);
    let know = |step: usize| {
        let knows = |&&one: &&usize| workers[one].speeds[step].is_some();
        team.iter().filter(knows).count()
    };
    let mut steps: Vec<usize> = (0..factory.numbers.places.len()).collect();
    // The one asked for first, then those that the fewest know. Of equal ones the earlier step.
    steps.sort_by_key(|&one| (one != step, know(one)));
    let mut speeds = vec![None; steps.len()];
    for &step in steps.iter().take(1 + others) {
        speeds[step] = Some(speed);
    }
    Worker { shift, speeds }
}

/// Who goes if one fewer is asked for in this shift: the last who came of those without whom the shift can
/// still do every step that it can do now. `None`: there is no such person.
pub fn who_leaves(factory: &Factory, floor: &Floor, shift: Shift) -> Option<usize> {
    let team = team(factory, floor, shift);
    let knows = |one: usize, step: usize| factory.numbers.workers[one].speeds[step].is_some();
    // A step that only large machines do takes several people at once (D-063).
    let needed = |step: usize| {
        let machines = floor.machines.iter().enumerate();
        let do_it =
            machines.filter(|(place, machine)| factory.steps_of(*place, machine).contains(&step));
        do_it
            .map(|(place, _)| factory.people_needed(place))
            .min()
            .unwrap_or(1)
    };
    let can_go = |&one: &usize| {
        let mut steps = (0..factory.numbers.places.len()).filter(|&step| knows(one, step));
        steps.all(|step| {
            let others = team
                .iter()
                .filter(|&&other| other != one && knows(other, step));
            others.count() >= needed(step)
        })
    };
    // The later the place, the later that person came.
    team.iter().rev().copied().find(can_go)
}

impl Factory {
    /// The same with one worker more, at the end of the list.
    pub fn with_worker(&self, worker: Worker) -> Result<Factory, String> {
        let mut numbers = self.numbers.clone();
        numbers.workers.push(worker);
        let mut factory = Factory::with_carts(numbers, self.carts.clone())?;
        factory.stay.clone_from(&self.stay);
        Ok(factory)
    }
}

/// Everybody of this shift who always works here: no seasonal people (D-073).
fn team(factory: &Factory, floor: &Floor, shift: Shift) -> Vec<usize> {
    let always = crate::seasonal::all_but_seasonal(factory);
    let workers = factory.numbers.workers.iter().enumerate();
    let of_it = workers.filter(|(one, worker)| always[*one] && worker.shift == shift);
    of_it
        .map(|(one, _)| one)
        .filter(|&one| floor.works[0][one])
        .collect()
}

/// Those whom the boss plans to hire, in the order in which they come: what to call each of them, "Worker 1",
/// "Worker 2" and so on but no name that somebody has already, and the name of the shift.
pub fn newcomers<'a>(file: &'a Value, planned: &[(u64, Request)]) -> Vec<(String, &'a str)> {
    let shifts = planned.iter().flat_map(|&(_, request)| {
        let Request::Hire { people, shift, .. } = request else {
            return Vec::new();
        };
        let mut names = file.at("shifts").names().into_iter();
        let name = names.find(|name| shift_called(file, name) == shift);
        vec![name.unwrap_or_default(); people] // can't be needed: the request came from a name
    });
    let is_free = |name: &String| !file.at("workers").has(name) && !file.at("mechanics").has(name);
    let names = (1..)
        .map(|number| format!("Worker {number}"))
        .filter(is_free);
    names.zip(shifts).collect()
}
