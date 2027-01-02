//! Before the opening (D-078): the director starts from the smallest factory, one ordinary machine for each
//! step and as few people as can do every step, and is asked until nothing wins. `open.rs` draws the hall and
//! says what still fits and what can be paid. Everything is there on the first morning, and a person costs
//! the wages of the first 4 weeks, which `open.rs` asks for.

use crate::changes::in_cents;
use crate::check::{is_ordinary, minute, steps_of};
use crate::director::{self, Ask, Decision, Director, HiringCosts, Situation, Step, Team, World};
use crate::long_run::Curve;
use crate::made_up::WORKING_DAYS;
use crate::open::{self, Opened, Wish};
use crate::value::Value;

/// Rounds of the opening: enough to build a mega factory, and no endless buying and selling.
const ROUNDS: usize = 1000;

/// An ordinary machine that a step can get.
pub struct Offer {
    pub id: String,
    /// In cents.
    pub price: i64,
    pub sold_for: i64,
    /// Working days until it is there.
    pub days: u64,
}

/// For each step, the first ordinary machine on offer.
pub fn offers(file: &Value) -> Vec<Option<Offer>> {
    let on_offer = file.at("machines_to_buy").list();
    let of = |step: &&str| {
        let mut all = on_offer.iter();
        let offer = all.find(|it| is_ordinary(it) && it.at("step").text() == *step)?;
        Some(Offer {
            id: offer.at("id").text().to_string(),
            price: in_cents(offer.at("price")) as i64,
            sold_for: in_cents(offer.at("sold_for")) as i64,
            days: offer.at("there_after_working_days").whole(),
        })
    };
    file.at("steps").texts().iter().map(of).collect()
}

/// Minutes of each step, at speed 1.0, that an average bike needs.
fn minutes_of_a_bike(file: &Value) -> Vec<f64> {
    let models = file.at("models").entries();
    let of = |step: &&str| {
        let minutes = models.iter().map(|(_, it)| it.at("minutes").at(step));
        minutes.map(Value::number).sum::<f64>() / models.len().max(1) as f64
    };
    file.at("steps").texts().iter().map(of).collect()
}

/// What a minute of work leaves of the price of a bike after its material, in cents.
fn earns_a_minute(file: &Value) -> f64 {
    let bikes = file.at("money").at("bikes").entries();
    let left = bikes
        .iter()
        .map(|(_, it)| in_cents(it.at("price")) as f64 - in_cents(it.at("materials")) as f64);
    let left = left.sum::<f64>() / bikes.len().max(1) as f64;
    left.max(0.0) / minutes_of_a_bike(file).iter().sum::<f64>().max(1.0)
}

/// Share of the price of a bike that its material takes, as in the file.
fn material_share(file: &Value) -> f64 {
    let bikes = file.at("money").at("bikes").entries();
    let sum = |name| {
        let all = bikes.iter().map(|(_, it)| in_cents(it.at(name)) as f64);
        all.sum::<f64>()
    };
    sum("materials") / sum("price").max(1.0)
}

/// A factory file before its first morning: nothing waits and nobody was late. `money`: free to spend, in
/// cents. `curve`: the bikes a usual day brings, as the boss typed it.
pub fn situation(file: &Value, money: i64, curve: Option<&Curve>) -> Situation {
    let steps = file.at("steps").texts();
    let offers = offers(file);
    let mut shifts: Vec<(&str, u64)> = file
        .at("shifts")
        .entries()
        .iter()
        .map(|(name, times)| {
            let long = minute(times.at("end")).saturating_sub(minute(times.at("start")));
            (name.as_str(), long)
        })
        .collect();
    // The earliest first, like in the run (`simulator/monday.rs`).
    let start = |shift: &&str| minute(file.at("shifts").at(shift).at("start"));
    shifts.sort_by_key(|(name, _)| start(name));
    let open: u64 = shifts.iter().map(|&(_, long)| long).sum();
    let week = (open * WORKING_DAYS) as f64;
    let each_bike = minutes_of_a_bike(file);
    let bikes = file.at("bikes_per_day").number() * WORKING_DAYS as f64;
    let work: Vec<f64> = each_bike.iter().map(|minutes| minutes * bikes).collect();

    let machines = file.at("machines").list();
    let step = |(number, step): (usize, &&str)| {
        let does_it = |machine: &&Value| steps_of(machine).contains(step);
        let count = machines.iter().filter(does_it).count();
        let offer = offers[number].as_ref();
        Step {
            work: work[number],
            waiting: 0.0,
            growth_at_delivery: 1.0,
            weeks_until_there: 0.0,
            machines: count,
            coming: 0,
            minutes: count as f64 * week,
            coming_minutes: 0.0,
            one_minutes: week,
            price: offer.map_or(0, |it| it.price),
            sold_for: offer.map_or(0, |it| it.sold_for),
            relocation: None,
        }
    };
    let an_hour = in_cents(file.at("money").at("wages_an_hour").at("worker")) as i64;
    let workers = file.at("workers").entries();
    let team = |&(shift, long): &(&str, u64)| {
        let its_own = workers
            .iter()
            .filter(|(_, it)| it.at("shift").text() == shift);
        let person = (long * WORKING_DAYS) as f64;
        let minutes: Vec<Vec<f64>> = its_own
            .map(|(_, it)| {
                let speed = |step: &&str| it.at("speed").at(step).number() * person;
                steps.iter().map(speed).collect()
            })
            .collect();
        let done = director::share_out(&minutes, &work);
        Team {
            share: long as f64 / open.max(1) as f64,
            people: minutes.len(),
            there: minutes.len(),
            minutes: done.clone(),
            there_minutes: done,
            person_minutes: person,
            can_lose: true,
        }
    };
    let teams: Vec<Team> = shifts.iter().map(team).collect();

    let each_day = file.at("money").at("each_day").entries().iter();
    let fixed: i64 = each_day.map(|(_, it)| in_cents(it) as i64).sum();
    let person_a_week = shifts
        .first()
        .map_or(0, |&(_, long)| an_hour * (long * WORKING_DAYS) as i64 / 60);
    let mechanics = file.at("mechanics").entries().len() as i64;
    let a_mechanic = in_cents(file.at("money").at("wages_an_hour").at("mechanic")) as i64;
    let mechanics = mechanics * a_mechanic * person_a_week / an_hour.max(1);

    let rows = file.at("map").at("squares").texts();
    let columns = rows.first().map_or(0, |row| row.split_whitespace().count());
    let hall = open::spots(rows.len().saturating_sub(2), columns.saturating_sub(2))
        .concat()
        .len();
    let taken = machines.len() + steps.len(); // and the waiting areas
    Situation {
        opening: true,
        money,
        costs_a_week: fixed * WORKING_DAYS as i64
            + mechanics
            + workers.len() as i64 * person_a_week,
        earns_a_minute: earns_a_minute(file),
        material_share: material_share(file),
        wages: 1.0,
        // Before the opening nothing of the patience holds.
        looks_at_people: true,
        wait_to_hire: 0.0,
        wait_to_let_go: 0.0,
        reputation: 1.0,
        late: 0.0,
        hall,
        free: hall.saturating_sub(taken),
        growth_at_hire: 1.0,
        growth_later: growth_later(curve, 0),
        mean_of_the_year: 1.0,
        most_of_the_year: 1.0,
        weeks_seen: 1,
        weeks_until_hired: 0.0,
        hiring: Some(HiringCosts {
            to_hire: 4 * person_a_week,
            to_leave: 0,
            a_week: person_a_week,
        }),
        steps: steps.iter().enumerate().map(step).collect(),
        teams,
    }
}

/// How many times the orders of this week a usual day brings so many weeks later, by the curve.
pub fn growth(curve: Option<&Curve>, week: u64, ahead: u64) -> f64 {
    curve.map_or(1.0, |curve| {
        let on = |week: u64| curve.on(week * WORKING_DAYS + 1) as f64;
        on(week + ahead) / on(week)
    })
}

/// The most that it asks in the next half year.
pub fn growth_later(curve: Option<&Curve>, week: u64) -> f64 {
    (0..=director::LATER_WEEKS)
        .map(|ahead| growth(curve, week, ahead))
        .fold(0.0, f64::max)
}

struct Opening<'a> {
    data: &'a Value,
    wish: Wish,
    now: Opened,
    curve: Option<&'a Curve>,
    /// Those whom the director took, the last one at the end: shift and step.
    taken: Vec<(String, String)>,
}

impl Opening<'_> {
    /// The money that is not for the machines and the wages of the first 4 weeks.
    fn free(&self) -> i64 {
        self.now.left as i64 - self.now.wages_of_4_weeks as i64
    }

    fn add_machine(&mut self, id: &str, more: i64) {
        let number = self.wish.machines.iter_mut().find(|(known, _)| known == id);
        match number {
            Some((_, number)) => *number = number.saturating_add_signed(more as isize),
            None => self.wish.machines.push((id.to_string(), more as usize)),
        }
    }

    fn add_people(&mut self, shift: &str, step: &str, more: i64) {
        let mut all = self.wish.people.iter_mut();
        match all.find(|(a, b, _)| a == shift && b == step) {
            Some((_, _, number)) => *number = number.saturating_add_signed(more as isize),
            None => self
                .wish
                .people
                .push((shift.to_string(), step.to_string(), more as usize)),
        }
    }
}

impl World for Opening<'_> {
    fn situation(&mut self) -> Situation {
        situation(&self.now.file, self.free(), self.curve)
    }

    fn carry_out(&mut self, ask: Ask, how_many: usize) -> Result<i64, String> {
        let (machines, people, taken) = (
            self.wish.machines.clone(),
            self.wish.people.clone(),
            self.taken.clone(),
        );
        let before = self.free();
        let n = how_many as i64;
        if let Ask::Move { .. } = ask {
            return Err("nothing stands yet".into());
        }
        let step_name = |step: usize| self.data.at("steps").texts()[step].to_string();
        let shift_name = |shift: usize| {
            let shifts = self.data.at("shifts");
            let mut names = shifts.names();
            names.sort_by_key(|name| minute(shifts.at(name).at("start")));
            names[shift].to_string()
        };
        match ask {
            Ask::Move { .. } => {}
            Ask::MoreMachines { step } | Ask::FewerMachines { step } => {
                let offer = offers(self.data).swap_remove(step).ok_or("none offered")?;
                let more = matches!(ask, Ask::MoreMachines { .. });
                self.add_machine(&offer.id, if more { n } else { -n });
            }
            Ask::MorePeople { step, shift } => {
                let (shift, step) = (shift_name(shift), step_name(step));
                self.add_people(&shift, &step, n);
                self.taken.extend(vec![(shift, step); how_many]);
            }
            Ask::FewerPeople { shift } => {
                let shift = shift_name(shift);
                for _ in 0..how_many {
                    let last = self.taken.iter().rposition(|(of, _)| *of == shift);
                    let Some(last) = last else {
                        self.wish.people = people;
                        self.taken = taken;
                        return Err("nobody was taken for this shift yet".into());
                    };
                    let (shift, step) = self.taken.remove(last);
                    self.add_people(&shift, &step, -1);
                }
            }
        }
        match open::open(self.data, &self.wish) {
            Ok(opened) => {
                self.now = opened;
                Ok(before - self.free())
            }
            Err(why) => {
                (self.wish.machines, self.wish.people, self.taken) = (machines, people, taken);
                Err(why)
            }
        }
    }
}

/// Where it starts: one machine for each step, and in each shift as few people as can do every step, taken
/// for the steps with the most work.
fn smallest(
    data: &Value,
    size: (u64, u64),
    money: f64,
    bikes_per_day: u64,
) -> Result<Wish, String> {
    let steps = data.at("steps").texts();
    let machines = offers(data)
        .into_iter()
        .zip(&steps)
        .map(|(offer, step)| {
            let offer = offer.ok_or(format!("nobody offers an ordinary machine for {step}"))?;
            Ok((offer.id, 1))
        })
        .collect::<Result<_, String>>()?;
    let each_bike = minutes_of_a_bike(data);
    let mut most_work: Vec<usize> = (0..steps.len()).collect();
    most_work.sort_by(|&one, &other| each_bike[other].total_cmp(&each_bike[one]));
    let few = steps.len().div_ceil(1 + open::OTHER_STEPS);
    let shifts = data.at("shifts").names();
    let people = shifts.iter().flat_map(|shift| {
        let steps = &steps;
        most_work
            .iter()
            .take(few)
            .map(move |&step| (shift.to_string(), steps[step].to_string(), 1))
    });
    Ok(Wish {
        size,
        money,
        bikes_per_day,
        machines,
        people: people.collect(),
    })
}

/// The director fills an empty hall. What it opened, and what it decided.
pub fn director_opens(
    director: &Director,
    data: &Value,
    size: (u64, u64),
    money: f64,
    curve: &Curve,
) -> Result<(Opened, Vec<Decision>), String> {
    let wish = smallest(data, size, money, curve.on(1))?;
    let now = open::open(data, &wish)?;
    let mut opening = Opening {
        data,
        wish,
        now,
        curve: Some(curve),
        taken: Vec::new(),
    };
    let decided = director::ask(director, &mut opening, 0, ROUNDS).decisions;
    Ok((opening.now, decided))
}
