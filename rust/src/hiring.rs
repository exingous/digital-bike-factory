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
//! - **Patience** (D-081), where the file says `patience`: whoever has let somebody go hires nobody for so
//!   many weeks, and whoever has hired lets nobody go for as long. Many let go within a few weeks are paid more.
//!
//! The simulator has no names. A new person is one more at the end of its list of workers, and
//! `newcomers` says what to call them.

use crate::check::minute;
use crate::factory::{Factory, MINUTES_PER_DAY, Shift, Worker};
use crate::floor::Floor;
use crate::illness::{Illness, IllnessNumbers, illnesses};
use crate::made_up::WORKING_DAYS;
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
    /// `None`: hire and let go at any time.
    pub patience: Option<Patience>,
}

/// Rules of the game for everybody who decides (D-081): they say what can't be done, never what is wise.
#[derive(Clone, Copy, Debug)]
pub struct Patience {
    /// Whoever has let somebody go hires nobody for so many weeks, and the other way round.
    pub weeks: u64,
    /// The director is asked about people in the first week, and then in every so many-th.
    pub weeks_between_looks: u64,
    /// With so many or more let go `within_weeks`, each of them is paid `weeks_of_wages_if_many`.
    pub many_leave: usize,
    pub within_weeks: u64,
    pub weeks_of_wages_if_many: u64,
}

/// What the rules of patience remember of a run. Weeks count from 0.
#[derive(Clone, Default)]
pub struct Past {
    hired: Option<u64>,
    let_go: Option<u64>,
    /// Those let go lately: the week, their wages of a day, and for how many weeks of wages they were paid.
    left: Vec<(u64, u64, u64)>,
}

impl Past {
    /// The first week in which somebody can be hired.
    pub fn may_hire_from(&self, rules: &HiringRules) -> u64 {
        let wait = |patience: Patience| self.let_go.map(|week| week + patience.weeks);
        rules.patience.and_then(wait).unwrap_or(0)
    }

    /// The first week in which somebody can be let go.
    pub fn may_let_go_from(&self, rules: &HiringRules) -> u64 {
        let wait = |patience: Patience| self.hired.map(|week| week + patience.weeks);
        rules.patience.and_then(wait).unwrap_or(0)
    }

    /// Somebody is asked for, who may start much later.
    pub fn hire(&mut self, week: u64) {
        self.hired = Some(week);
    }

    /// Somebody is let go. What is paid now, in cents: the wages of some weeks for this one, and, if this
    /// one makes them many, what those before have not been paid.
    pub fn let_go(&mut self, week: u64, a_day: u64, rules: &HiringRules) -> u64 {
        self.let_go = Some(week);
        let mut weeks = rules.weeks_of_wages_to_leave;
        let mut to_those_before = 0;
        if let Some(patience) = rules.patience {
            self.left
                .retain(|&(left, ..)| week < left + patience.within_weeks);
            if self.left.len() + 1 >= patience.many_leave {
                weeks = weeks.max(patience.weeks_of_wages_if_many);
                for (_, a_day, paid) in &mut self.left {
                    to_those_before += weeks.saturating_sub(*paid) * WORKING_DAYS * *a_day;
                    *paid = weeks.max(*paid);
                }
            }
            self.left.push((week, a_day, weeks));
        }
        weeks * WORKING_DAYS * a_day + to_those_before
    }
}

/// Why it can't be done yet, and from which day it can. `from`: a week, from 0.
pub fn too_soon(request: &Request, from: u64, rules: &HiringRules) -> String {
    let weeks = rules.patience.map_or(0, |it| it.weeks);
    let (done, not) = match request {
        Request::Hire { .. } => ("let somebody go", "hires nobody"),
        Request::LetGo { .. } => ("hired somebody", "lets nobody go"),
    };
    let day = from * WORKING_DAYS + 1;
    format!("whoever has {done} {not} for {weeks} weeks: not before day {day}")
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

/// The part of the factory file about hiring. `None`: nobody can be hired or let go.
pub fn rules(file: &Value) -> Option<HiringRules> {
    let rules = file.at("hiring");
    let wages = file.at("money").at("wages_an_hour");
    let cents = |value: &Value| (value.number() * 100.0).round() as u64;
    rules.is_there().then(|| HiringRules {
        price_of_a_hire: cents(rules.at("cost_to_hire")),
        weeks_until_start: rules.at("weeks_until_start").whole(),
        other_steps: rules.at("other_steps").whole() as usize,
        weeks_of_wages_to_leave: rules.at("weeks_of_wages_to_leave").whole(),
        price_of_an_hour: cents(wages.at("worker")),
        patience: rules.at("patience").is_there().then(|| {
            let of = |name| rules.at("patience").at(name).whole();
            Patience {
                weeks: of("weeks"),
                weeks_between_looks: of("weeks_between_looks").max(1),
                many_leave: of("many_leave") as usize,
                within_weeks: of("within_weeks"),
                weeks_of_wages_if_many: of("weeks_of_wages_if_many"),
            }
        }),
    })
}

/// The sentences about people among `lines`, like "day 6: hire 3 for Weld in the morning", for a run of so
/// many `days`. The others are about machines (changes.rs). `whose` luck it is that the new people are ill by.
///
/// An error says which sentence can't be done, and why.
pub fn read(file: &Value, lines: &[String], days: u64, whose: &str) -> Result<Hiring, String> {
    let mut hiring = Hiring {
        rules: rules(file),
        ..Hiring::default()
    };
    if hiring.rules.is_some() {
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
        let (minute, request) = request.map_err(|why| format!("\"{line}\": {why}"))?;
        planned.push((minute, request, line));
    }
    planned.sort_by_key(|&(minute, ..)| minute); // of the same day: as in the list
    if let Some(rules) = rules(file) {
        let mut past = Past::default();
        for &(minute, request, line) in &planned {
            let week = minute / MINUTES_PER_DAY / WORKING_DAYS;
            let from = match request {
                Request::Hire { .. } => past.may_hire_from(&rules),
                Request::LetGo { .. } => past.may_let_go_from(&rules),
            };
            if week < from {
                return Err(format!("\"{line}\": {}", too_soon(&request, from, &rules)));
            }
            match request {
                Request::Hire { .. } => past.hire(week),
                Request::LetGo { .. } => _ = past.let_go(week, 0, &rules),
            }
        }
    }
    let without_line = planned.into_iter();
    Ok(without_line
        .map(|(minute, request, _)| (minute, request))
        .collect())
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

/// The steps of somebody who is new and is taken for `step`, of `count` steps. `needed`: does this step go
/// with it? `know`: how many of the shift know it?
pub fn steps_of_new(
    step: usize,
    count: usize,
    needed: impl Fn(usize) -> bool,
    know: impl Fn(usize) -> usize,
    others: usize,
) -> Vec<usize> {
    let mut steps: Vec<usize> = (0..count).collect();
    // The one asked for first, then what goes with it, then those that the fewest know. Of equal ones the
    // earlier step.
    steps.sort_by_key(|&one| (one != step, !needed(one), know(one)));
    let goes_with_it = steps.iter().filter(|&&one| needed(one)).count();
    steps.truncate((1 + others).max(goes_with_it));
    steps
}

/// What somebody new for this step and shift can do, for each step: at `speed`, or not at all. That is the
/// step asked for, every step without which a machine can't be worked at for it, and `others` steps in all if
/// there is room.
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
    // A large machine that does its steps in one go needs somebody who knows all of them (D-063).
    let needed = |one: usize| {
        one == step
            || floor.machines.iter().enumerate().any(|(place, machine)| {
                let steps = factory.steps_of(place, machine);
                let in_one_go = factory
                    .large(place)
                    .is_some_and(|large| large.numbers.in_one_go);
                in_one_go && steps.contains(&step) && steps.contains(&one)
            })
    };
    let count = factory.numbers.places.len();
    let mut speeds = vec![None; count];
    for step in steps_of_new(step, count, needed, know, others) {
        speeds[step] = Some(speed);
    }
    Worker { shift, speeds }
}

/// Who goes if one fewer is asked for in this shift: the last who came of those without whom the shift can
/// still do every step that it can do now. `None`: there is no such person.
pub fn who_leaves(factory: &Factory, floor: &Floor, shift: Shift) -> Option<usize> {
    let team = team(factory, floor, shift);
    let knows = |one: usize, step: usize| factory.numbers.workers[one].speeds[step].is_some();
    let can_work =
        |one: usize, place: usize, step: usize| factory.speed_at(place, one, step).is_some();
    // Each step that each machine does, with how many of the team can work there at it.
    let machines = floor.machines.iter().enumerate();
    let posts: Vec<(usize, usize, usize)> = machines
        .flat_map(|(place, machine)| {
            let steps = factory.steps_of(place, machine).iter();
            steps.map(move |&step| (place, step))
        })
        .map(|(place, step)| {
            let able = team.iter().filter(|&&one| can_work(one, place, step));
            (place, step, able.count())
        })
        .collect();
    // Can the shift still run some machine at this step, also without this person? A large one takes several
    // (D-063).
    let is_run = |step: usize, without: Option<usize>| {
        posts.iter().any(|&(place, its_step, able)| {
            let is_one_less = || without.is_some_and(|one| can_work(one, place, step));
            its_step == step && able - usize::from(is_one_less()) >= factory.people_needed(place)
        })
    };
    let can_go = |one: usize| {
        (0..factory.numbers.places.len()).all(|step| {
            let keeps_it_running = || !is_run(step, None) || is_run(step, Some(one));
            !knows(one, step) || keeps_it_running()
        })
    };
    last_who_can_go(&team, factory.numbers.places.len(), knows, can_go)
}

/// Of the team, in the order in which they came: the last one whose steps the others know too, and who `can_go`.
pub fn last_who_can_go(
    team: &[usize],
    steps: usize,
    knows: impl Fn(usize, usize) -> bool,
    can_go: impl Fn(usize) -> bool,
) -> Option<usize> {
    let is_spare = |one: usize| {
        let is_still_known = |step| team.iter().any(|&other| other != one && knows(other, step));
        (0..steps).all(|step| !knows(one, step) || is_still_known(step))
    };
    // The later the place, the later that person came.
    team.iter()
        .rev()
        .copied()
        .find(|&one| is_spare(one) && can_go(one))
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
