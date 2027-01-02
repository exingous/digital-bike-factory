//! Opens a factory in an empty hall (D-078): somebody gives the size of the hall, the money, the bikes a day,
//! and how many machines and people there shall be. Out comes a whole factory file, which is played like any
//! other. What else a factory is (bikes, prices, breakdowns, dates) comes from a `data` file that has
//! `money`, a `map` and `machines_to_buy`.
//!
//! - **The hall**: whole squares of the map (6 m), rounded down. Along every 3 rows runs an aisle with a row of
//!   machines or waiting places on each side, and every 6th column is an aisle that joins them. The steps stand
//!   in the order of the work, to and fro, each one's waiting area before its machines. So carts reach all of
//!   them by construction.
//! - **Money** (D-058): the machines are bought at the price of the market, and are there on the first day. What
//!   is left stays as money to invest. It must also pay 4 weeks of wages.
//! - **Fixed costs of a day**: the rent follows the size of the hall, the wear the price of the machines
//!   (D-076), insurance and office the bikes a day, all as in the factory of `data`.
//! - **People** have names that nobody ranks. Each knows the step that they are taken for and 2 others, where
//!   the fewest of their shift know a step for each of its machines, and works at the usual speed.

use crate::changes::{do_the_same, in_cents};
use crate::check::{self, is_ordinary, minute, steps_of};
use crate::past_orders::with_commas;
use crate::value::{Value, entries};

/// Like the people of the factory of `data/factory.json`, who know about 3 steps.
pub(crate) const OTHER_STEPS: usize = 2;
/// A machine lasts so many working days, about 8 years (D-076).
const LIFE_OF_A_MACHINE: u64 = 2000;
const DAYS_OF_WAGES_TO_KEEP: u64 = 20; // 4 weeks
/// Of the reckoning: so much more than the work asks for, for breakdowns, rush orders and slow days.
const MACHINE_RESERVE: f64 = 1.2;
const PEOPLE_RESERVE: f64 = 1.15;
/// Metres of one side of the hall, dollars, and bikes a day. Limits against a slip of the keyboard.
const LONGEST_SIDE: u64 = 600;
const MOST_MONEY: f64 = 100_000_000.0;
const MOST_BIKES: u64 = 10_000;
const MOST_OF_ONE_KIND: usize = 10_000;

/// How many machines of each offer of the market, by its name.
pub type Machines = Vec<(String, usize)>;
/// How many people are taken: shift, step, how many.
pub type People = Vec<(String, String, usize)>;

pub struct Wish {
    /// Inside the walls, in metres: along the hall, and across it.
    pub size: (u64, u64),
    pub money: f64,
    pub bikes_per_day: u64,
    pub machines: Machines,
    pub people: People,
}

pub struct Opened {
    pub file: Value,
    /// In cents, like the two below.
    pub machines_cost: u64,
    pub wages_of_4_weeks: u64,
    pub left: u64,
}

pub fn open(data: &Value, wish: &Wish) -> Result<Opened, String> {
    let steps = data.at("steps").texts();
    let shifts = data.at("shifts").names();
    let map = data.at("map");
    let offers = data.at("machines_to_buy").list();
    if offers.is_empty() || !data.has("money") || !map.is_there() {
        return Err("the factory file needs `money`, a `map` and `machines_to_buy`".into());
    }
    let metres = map.at("metres_per_square").whole().max(1);
    let (width, length) = wish.size;
    if width.max(length) > LONGEST_SIDE || width.min(length) < 2 * metres {
        let least = 2 * metres;
        return Err(format!(
            "a side of the hall is {least} to {LONGEST_SIDE} m long"
        ));
    }
    if !(0.0..=MOST_MONEY).contains(&wish.money) {
        return Err("the money is 0 to 100,000,000".into());
    }
    if !(1..=MOST_BIKES).contains(&wish.bikes_per_day) {
        return Err("1 to 10,000 bikes a day".into());
    }
    let money = (wish.money * 100.0).round() as u64;
    let shown = |cents: u64| {
        let currency = data.at("money").at("currency").text();
        format!("{currency}{}", with_commas(cents.div_ceil(100)))
    };

    let smallest = smallest_budget(data);
    if money < smallest {
        return Err(format!(
            "{} is too little: one machine for each step and 4 weeks of wages need {}",
            shown(money),
            shown(smallest)
        ));
    }

    let machines = chosen(offers, &wish.machines)?;
    for step in &steps {
        if !machines
            .iter()
            .any(|(offer, _)| steps_of(offer).contains(step))
        {
            return Err(format!("no machine for {step} is in the list"));
        }
    }
    let at_step = |step: &&str| {
        let does_it = |(offer, _): &&(&Value, usize)| steps_of(offer).contains(step);
        machines
            .iter()
            .filter(does_it)
            .map(|(_, number)| number)
            .sum()
    };
    let machines_of_step: Vec<usize> = steps.iter().map(at_step).collect();
    let workers = workers(&steps, &shifts, &wish.people, &machines_of_step)?;

    // In the order of the work, each step's waiting area before its machines.
    let mut things = Vec::new();
    let mut entries_of_machines = Vec::new();
    for (number, step) in steps.iter().enumerate() {
        let letter = letter_of(map, step);
        things.push(letter.to_lowercase());
        let mut count = 0;
        for &(offer, wanted) in &machines {
            if offer.at("step").text() == *step {
                for _ in 0..wanted {
                    count += 1;
                    things.push(format!("{letter}{count}"));
                    let id = format!("{}-{count}", steps[number].to_lowercase());
                    entries_of_machines.push(as_a_machine(offer, id));
                }
            }
        }
    }
    let (columns, rows) = ((width / metres) as usize, (length / metres) as usize);
    let squares = drawn(rows, columns, &things).ok_or_else(|| {
        let room = spots(rows, columns)
            .concat()
            .len()
            .saturating_sub(steps.len());
        let (wide, long) = (columns as u64 * metres, rows as u64 * metres);
        format!(
            "no room for {} machines: a hall of {wide} x {long} m has room for {room}, beside the \
             waiting areas of the {} steps",
            entries_of_machines.len(),
            steps.len()
        )
    })?;

    let machines_cost = machines
        .iter()
        .map(|(offer, wanted)| in_cents(offer.at("price")) * *wanted as u64)
        .sum::<u64>();
    let number_of_machines = entries_of_machines.len();
    let mechanics = mechanics(data, &shifts, number_of_machines);
    let wages_of_4_weeks = wages(data, &workers, &mechanics);
    let needed = machines_cost + wages_of_4_weeks;
    if money < needed {
        return Err(format!(
            "not enough money: the machines cost {} and 4 weeks of wages {}, which is {} more than {}",
            shown(machines_cost),
            shown(wages_of_4_weeks),
            shown(needed - money),
            shown(money)
        ));
    }
    let left = money - machines_cost;

    let each_day = each_day(data, wish, (rows * columns) as f64, machines_cost);
    let said = data.at("money").at("where_from");
    let new_money = data
        .at("money")
        .with("each_day", each_day)
        .with("where_from", said.with("each_day", HOW_A_DAY_COSTS));
    let squares: Vec<Value> = squares.into_iter().map(Value::from).collect();
    let file = data
        .with("machines", entries_of_machines)
        .with("map", map.with("squares", squares))
        .with("workers", Value::Entries(workers))
        .with("mechanics", Value::Entries(mechanics))
        .with("bikes_per_day", wish.bikes_per_day)
        .with("money_to_invest", left as f64 / 100.0)
        .with("money", new_money);
    let file = scaled_to(data, file, wish, number_of_machines);

    let mistakes = check::mistakes(&file);
    if !mistakes.is_empty() {
        let all: Vec<String> = mistakes.into_iter().map(|one| one.sentence).collect();
        return Err(all.join("\n"));
    }
    Ok(Opened {
        file,
        machines_cost,
        wages_of_4_weeks,
        left,
    })
}

const HOW_A_DAY_COSTS: &str = "invented, after the factory that this one was opened from: the rent \
    follows the size of the hall, straight in proportion; the wear is the price of all machines over \
    2,000 working days, about 8 years; insurance and office are the rest of its fixed costs, straight \
    in proportion to the bikes a day";

/// A simple reckoning of what a factory with so many bikes a day needs: of each step the work of the orders
/// against what a machine and a person can do in a day, and some reserve.
pub fn reckon(data: &Value, bikes_per_day: u64) -> Result<(Machines, People), String> {
    let steps = data.at("steps").texts();
    let shifts = data.at("shifts").names();
    let models = data.at("models").entries();
    let offers = data.at("machines_to_buy").list();
    if models.is_empty() || shifts.is_empty() || steps.is_empty() {
        return Err("the factory file has no bikes, shifts or steps".into());
    }
    // Minutes of work a day for each step: every kind of bike is as often asked for.
    let work: Vec<f64> = steps
        .iter()
        .map(|step| {
            let all: f64 = models
                .iter()
                .map(|(_, model)| model.at("minutes").at(step).number())
                .sum();
            all / models.len() as f64 * bikes_per_day as f64
        })
        .collect();
    let open: u64 = shifts.iter().map(|shift| minutes_of(data, shift)).sum();
    let open = open.max(1) as f64;

    let mut machines = Vec::new();
    for (step, work) in steps.iter().zip(&work) {
        let offer = offers
            .iter()
            .find(|offer| is_ordinary(offer) && offer.at("step").text() == *step)
            .ok_or_else(|| format!("nobody offers an ordinary machine for {step}"))?;
        let number = (work * MACHINE_RESERVE / open).ceil().max(1.0) as usize;
        machines.push((offer.at("id").text().to_string(), number));
    }

    // The same number in every shift. Each step gets its share of them, the largest rests first.
    let all: f64 = work.iter().sum();
    let enough = (all * PEOPLE_RESERVE / open).ceil() as usize;
    let in_a_shift = enough.max(steps.len().div_ceil(1 + OTHER_STEPS));
    let share: Vec<f64> = work
        .iter()
        .map(|work| work / all.max(1.0) * in_a_shift as f64)
        .collect();
    let mut numbers: Vec<usize> = share.iter().map(|share| *share as usize).collect();
    let mut order: Vec<usize> = (0..steps.len()).collect();
    order.sort_by(|&one, &other| share[other].fract().total_cmp(&share[one].fract()));
    let missing = in_a_shift - numbers.iter().sum::<usize>();
    for &step in order.iter().take(missing) {
        numbers[step] += 1;
    }
    let people = shifts
        .iter()
        .flat_map(|shift| {
            steps
                .iter()
                .zip(&numbers)
                .map(|(step, &number)| (shift.to_string(), step.to_string(), number))
        })
        .collect();
    Ok((machines, people))
}

/// The offers of the list with their numbers.
fn chosen<'a>(offers: &'a [Value], list: &Machines) -> Result<Vec<(&'a Value, usize)>, String> {
    list.iter()
        .map(|(name, number)| {
            let offer = offers.iter().find(|offer| offer.at("id").text() == name);
            let offer = offer.ok_or_else(|| format!("nobody offers a '{name}'"))?;
            if *number > MOST_OF_ONE_KIND {
                return Err(format!("at most {MOST_OF_ONE_KIND} machines of a kind"));
            }
            Ok((offer, *number))
        })
        .filter(|chosen| !matches!(chosen, Ok((_, 0))))
        .collect()
}

/// The entries of the workers. Who is taken for which step comes from the list. What else they know is where
/// the fewest of their shift know a step for each of its `machines`: a step with many machines needs many who
/// can run them. Every step must be known by somebody of every shift.
fn workers(
    steps: &[&str],
    shifts: &[&str],
    people: &People,
    machines: &[usize],
) -> Result<Vec<(String, Value)>, String> {
    let step_of = |name: &str| steps.iter().position(|step| *step == name);
    let mut taken_for = vec![Vec::new(); shifts.len()];
    for (shift, step, number) in people {
        let shift_place = shifts.iter().position(|known| known == shift);
        let shift_place = shift_place.ok_or_else(|| format!("there is no shift '{shift}'"))?;
        let step = step_of(step).ok_or_else(|| format!("there is no step '{step}'"))?;
        if *number > MOST_OF_ONE_KIND {
            return Err(format!("at most {MOST_OF_ONE_KIND} people for a step"));
        }
        taken_for[shift_place].extend(std::iter::repeat_n(step, *number));
    }
    let mut workers: Vec<(String, Value)> = Vec::new();
    for (shift, taken_for) in shifts.iter().zip(&mut taken_for) {
        taken_for.sort_unstable();
        let mut know = vec![0; steps.len()];
        for &step in taken_for.iter() {
            know[step] += 1;
        }
        for &own in taken_for.iter() {
            let mut known = vec![own];
            while known.len() < (1 + OTHER_STEPS).min(steps.len()) {
                let others = (0..steps.len()).filter(|step| !known.contains(step));
                let a_machine = |step: usize| know[step] as f64 / machines[step].max(1) as f64;
                let order = |&one: &usize, &other: &usize| {
                    let by_machine = a_machine(one).total_cmp(&a_machine(other));
                    by_machine.then(know[one].cmp(&know[other]))
                };
                let Some(fewest) = others.min_by(order) else {
                    break;
                };
                know[fewest] += 1;
                known.push(fewest);
            }
            known.sort_unstable();
            let speed = known
                .iter()
                .map(|&step| (steps[step].to_string(), Value::from(1.0)))
                .collect();
            let person = entries! { "shift": *shift, "speed": Value::Entries(speed) };
            workers.push((format!("Worker {}", workers.len() + 1), person));
        }
        if let Some(step) = know.iter().position(|&number| number == 0) {
            let step = steps[step];
            return Err(format!("nobody in the shift '{shift}' can do {step}"));
        }
    }
    Ok(workers)
}

/// As many for each machine as `data` has, the same number in every shift, at least 1. None if it has none.
fn mechanics(data: &Value, shifts: &[&str], machines: usize) -> Vec<(String, Value)> {
    let there = data.at("mechanics").entries().len();
    if there == 0 {
        return Vec::new();
    }
    let before = data.at("machines").list().len().max(1);
    let in_a_shift = (there * machines)
        .div_ceil(before * shifts.len().max(1))
        .max(1);
    let all = shifts
        .iter()
        .flat_map(|shift| std::iter::repeat_n(*shift, in_a_shift));
    all.enumerate()
        .map(|(number, shift)| {
            let name = format!("Mechanic {}", number + 1);
            (name, entries! { "shift": shift })
        })
        .collect()
}

fn minutes_of(data: &Value, shift: &str) -> u64 {
    let times = data.at("shifts").at(shift);
    minute(times.at("end")).saturating_sub(minute(times.at("start")))
}

/// What 4 weeks of these people cost, in cents.
fn wages(data: &Value, workers: &[(String, Value)], mechanics: &[(String, Value)]) -> u64 {
    let an_hour = data.at("money").at("wages_an_hour");
    let of = |people: &[(String, Value)], job: &str| {
        let minutes: u64 = people
            .iter()
            .map(|(_, one)| minutes_of(data, one.at("shift").text()))
            .sum();
        minutes * in_cents(an_hour.at(job)) * DAYS_OF_WAGES_TO_KEEP / 60
    };
    of(workers, "worker") + of(mechanics, "mechanic")
}

/// The smallest factory: the cheapest machine for each step, and in each shift as few people as can know all
/// steps, with their mechanic.
fn smallest_budget(data: &Value) -> u64 {
    let steps = data.at("steps").texts();
    let shifts = data.at("shifts").names();
    let offers = data.at("machines_to_buy").list();
    let price = |offer: &Value| in_cents(offer.at("price"));
    let mut cheapest: Vec<&Value> = Vec::new();
    for step in &steps {
        let does_it = offers.iter().filter(|offer| steps_of(offer).contains(step));
        if let Some(offer) = does_it.min_by_key(|offer| price(offer))
            && !cheapest.iter().any(|one| std::ptr::eq(*one, offer))
        {
            cheapest.push(offer);
        }
    }
    let machines: u64 = cheapest.iter().map(|offer| price(offer)).sum();
    let few = steps.len().div_ceil(1 + OTHER_STEPS);
    let workers: Vec<(String, Value)> = shifts
        .iter()
        .flat_map(|shift| std::iter::repeat_n((String::new(), entries! { "shift": *shift }), few))
        .collect();
    let mechanics = mechanics(data, &shifts, cheapest.len());
    machines + wages(data, &workers, &mechanics)
}

/// What the offer says about the machine itself, without its price and delivery.
fn as_a_machine(offer: &Value, id: String) -> Value {
    let kept = [
        "step",
        "also",
        "in_one_go",
        "bikes",
        "people",
        "minutes",
        "colour_change_minutes",
    ];
    let mut entries = vec![("id".to_string(), Value::from(id))];
    let said = kept.iter().filter(|name| offer.has(name));
    entries.extend(said.map(|name| (name.to_string(), offer.at(name).clone())));
    Value::Entries(entries)
}

/// The fixed costs of a day in a hall of so many squares, with machines that cost so much new, in cents.
fn each_day(data: &Value, wish: &Wish, squares: f64, machines_cost: u64) -> Value {
    let each = data.at("money").at("each_day");
    let cents = |name| in_cents(each.at(name)) as f64;
    let offers = data.at("machines_to_buy").list();
    let prices = offers.iter().map(|offer| in_cents(offer.at("price")));
    let average = prices.sum::<u64>() as f64 / offers.len().max(1) as f64;
    // What a machine of `data` costs new: the price of the offer that does the same.
    let price_of = |machine: &Value| {
        let like = offers.iter().find(|offer| do_the_same(offer, machine));
        like.map_or(average, |offer| in_cents(offer.at("price")) as f64)
    };
    let life = LIFE_OF_A_MACHINE as f64;
    let wear_there: f64 = data.at("machines").list().iter().map(price_of).sum::<f64>() / life;
    let rest = cents("wear_of_the_machines") + cents("insurance_and_office") - wear_there;
    let bikes = wish.bikes_per_day as f64 / data.at("bikes_per_day").number().max(1.0);
    let rows = data.at("map").at("squares").texts();
    let columns = rows.first().map_or(0, |row| row.split_whitespace().count());
    let squares_there = (rows.len().saturating_sub(2) * columns.saturating_sub(2)).max(1);
    let dollars = |cents: f64| Value::from(cents.round() / 100.0);
    entries! {
        "rent": dollars(cents("rent") * squares / squares_there as f64),
        "wear_of_the_machines": dollars(machines_cost as f64 / life),
        "insurance_and_office": dollars(rest.max(0.0) * bikes),
    }
}

/// What else grows or shrinks with the factory: how often something breaks (with the machines), the carts
/// (with the machines), and the warehouse (with the bikes). Who only comes for a season is left out, as
/// they are named in `data`, and so is what the boss of `data` planned.
fn scaled_to(data: &Value, file: Value, wish: &Wish, machines: usize) -> Value {
    let of_machines = machines as f64 / data.at("machines").list().len().max(1) as f64;
    let of_bikes = wish.bikes_per_day as f64 / data.at("bikes_per_day").number().max(1.0);
    let breakdowns = data.at("breakdowns").entries().iter().map(|(name, size)| {
        let a_day = size.at("average_per_day").number() * of_machines;
        (name.clone(), size.with("average_per_day", a_day))
    });
    let mut file = file.with("breakdowns", Value::Entries(breakdowns.collect()));
    if data.at("carts").is_there() {
        let number = (data.at("carts").at("number").number() * of_machines).ceil();
        let carts = data.at("carts").with("number", number.clamp(1.0, 1000.0));
        file = file.with("carts", carts);
    }
    if data.at("stock").is_there() {
        let room = (data.at("stock").at("warehouse_m3").number() * of_bikes).ceil();
        let stock = data.at("stock").with("warehouse_m3", room.max(1.0));
        file = file.with("stock", stock);
    }
    let gone = ["seasonal_people", "planned_changes"];
    let kept = file.entries().iter();
    Value::Entries(
        kept.filter(|(name, _)| !gone.contains(&&**name))
            .cloned()
            .collect(),
    )
}

/// The letter of this step on the map.
fn letter_of<'a>(map: &'a Value, step: &str) -> &'a str {
    let signs = map.at("signs").entries();
    let letter = signs.iter().find(|(_, of)| of.text() == step);
    letter.map_or("", |(letter, _)| letter)
}

/// Row and column inside the walls, from 0.
type Spot = (usize, usize);

/// Where something can stand in a hall of so many squares inside the walls: for each lane, the spots in the
/// order in which they are filled. Of every 3 rows the middle one is an aisle, and so is every 6th column.
/// The second lane is filled from right to left, the third from left to right again.
pub(crate) fn spots(rows: usize, columns: usize) -> Vec<Vec<Spot>> {
    let lanes = (0..rows.div_ceil(3)).map(|lane| {
        let aisle = 3 * lane + 1;
        let beside: Vec<usize> = [aisle - 1, aisle + 1]
            .into_iter()
            .filter(|&row| row < rows && aisle < rows)
            .collect();
        let mut along: Vec<usize> = (0..columns).filter(|column| column % 6 != 0).collect();
        if lane % 2 == 1 {
            along.reverse();
        }
        along
            .into_iter()
            .flat_map(|column| beside.iter().map(move |&row| (row, column)))
            .collect()
    });
    lanes.collect()
}

/// The map with these things on it, in their order, or `None` if the hall is too small. To keep the ways
/// short, the lanes are only as long as needed to be at least twice as wide as the block that they make.
fn drawn(rows: usize, columns: usize, things: &[String]) -> Option<Vec<String>> {
    let needed = |lanes: &[Vec<Spot>]| {
        let mut room = 0;
        let enough = lanes.iter().position(|lane| {
            room += lane.len();
            room >= things.len()
        });
        enough.map(|last| last + 1)
    };
    // With an even number of lanes the work ends where it began, beside both doors.
    let narrow = |only_even: bool| {
        (1..=columns).find(|&width| {
            needed(&spots(rows, width))
                .is_some_and(|lanes| width >= 6 * lanes && !(only_even && lanes % 2 == 1))
        })
    };
    let narrow = narrow(true).or_else(|| narrow(false));
    let lanes = spots(rows, narrow.unwrap_or(columns));
    let last = needed(&lanes)? - 1;

    let mut signs = vec![vec!["#".to_string(); columns + 2]; rows + 2];
    for row in &mut signs[1..=rows] {
        row[1..=columns].fill(".".to_string());
    }
    for (thing, &(row, column)) in things.iter().zip(lanes.iter().flatten()) {
        signs[row + 1][column + 1] = thing.clone();
    }
    // Frames come in at the start of the first lane, bikes leave at the end of the last one.
    signs[2][0] = "IN".to_string();
    let side = if last % 2 == 0 { columns + 1 } else { 0 };
    signs[3 * last + 2][side] = "OUT".to_string();
    let line = |row: Vec<String>| {
        let signs: Vec<String> = row.iter().map(|sign| format!("{sign:<3}")).collect();
        signs.join(" ").trim_end().to_string()
    };
    Some(signs.into_iter().map(line).collect())
}
