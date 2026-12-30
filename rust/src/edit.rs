//! What "Create my factory" does to a factory file when a visitor wants more or fewer of something: who is
//! hired, who learns a step, who is forgotten, and where a new machine goes. Each function takes a file and
//! gives another one. Whether it can work is said in check.rs, and only there.

use crate::check;
use crate::map;
use crate::value::{Value, entries};

/// A square of the map: row and column, the outer walls included.
pub type Square = (usize, usize);

/// The signs of the map, one list for each row.
fn signs_on(file: &Value) -> Vec<Vec<String>> {
    let rows = file.at("map").at("squares").texts();
    let signs = |row: &str| row.split_whitespace().map(String::from).collect();
    rows.into_iter().map(signs).collect()
}

/// The letter of this step on the map.
fn letter_of<'a>(file: &'a Value, step: &str) -> &'a str {
    let signs = file.at("map").at("signs").entries();
    let letter = signs.iter().find(|(_, of)| of.text() == step);
    letter.map_or("", |(letter, _)| letter)
}

/// The same factory with these signs on its map.
fn drawn(file: &Value, squares: &[Vec<String>]) -> Value {
    let line = |row: &Vec<String>| {
        let signs: Vec<String> = row.iter().map(|sign| format!("{sign:<3}")).collect();
        Value::from(signs.join(" ").trim_end())
    };
    let lines: Vec<Value> = squares.iter().map(line).collect();
    set(file, "map", set(file.at("map"), "squares", lines.into()))
}

/// The sign of each machine on the map (map.rs).
fn signs_of(file: &Value) -> Vec<String> {
    let drawing = check::drawing_of(file);
    drawing.map_or_else(Vec::new, |drawing| map::signs_of_machines(&drawing))
}

/// A machine of the file and the square where it stands.
type Standing = (Value, Square);

fn standing(file: &Value) -> Vec<Standing> {
    let squares = signs_on(file);
    let at = |sign: &str| {
        squares.iter().enumerate().find_map(|(row, signs)| {
            let column = signs.iter().position(|one| one == sign)?;
            Some((row, column))
        })
    };
    let machines = file.at("machines").list().iter();
    let with_signs = machines.zip(signs_of(file));
    with_signs
        .filter_map(|(machine, sign)| Some((machine.clone(), at(&sign)?)))
        .collect()
}

/// The same factory with these machines. Their numbers follow from their order, so the map gets them again.
fn with_machines(file: &Value, all: Vec<Standing>) -> Value {
    let mut squares = signs_on(file);
    for (_, (row, column)) in standing(file) {
        squares[row][column] = ".".into();
    }
    let machines: Vec<Value> = all.iter().map(|(machine, _)| machine.clone()).collect();
    let next = set(file, "machines", machines.into());
    for (sign, (_, (row, column))) in signs_of(&next).into_iter().zip(all) {
        squares[row][column] = sign;
    }
    drawn(&next, &squares)
}

/// The machine on this square, as in the file. `None`: there is none.
pub fn machine_at(file: &Value, at: Square) -> Option<Value> {
    let found = standing(file).into_iter().find(|&(_, here)| here == at);
    found.map(|(machine, _)| machine)
}

pub fn add_machine(file: &Value, step: &str, at: Square) -> Value {
    let machines = file.at("machines").list();
    let is_taken = |id: &str| machines.iter().any(|one| one.at("id").text() == id);
    let ids = (1..).map(|number| format!("{}-{number}", step.to_lowercase()));
    // There is always a free one: the numbers don't end.
    let id = ids.into_iter().find(|id| !is_taken(id)).unwrap_or_default();
    let mut all = standing(file);
    all.push((entries! { "id": id, "step": step }, at));
    with_machines(file, all)
}

pub fn take_away(file: &Value, at: Square) -> Value {
    let mut all = standing(file);
    all.retain(|&(_, here)| here != at);
    with_machines(file, all)
}

/// What the carts can't get to, or else is wrong with the map.
fn wrong_on_the_map(file: &Value) -> Vec<String> {
    let places = check::mistakes(file)
        .into_iter()
        .map(|mistake| mistake.place);
    places.filter(|place| place.starts_with("map")).collect()
}

/// Where a new machine would go: near its waiting area, in nobody's way. `None`: there is no room.
pub fn place_for(file: &Value, step: &str) -> Option<Square> {
    let squares = signs_on(file);
    let all = || {
        let rows = squares.iter().enumerate();
        rows.flat_map(|(row, signs)| (0..signs.len()).map(move |column| (row, column)))
    };
    let waiting = letter_of(file, step).to_lowercase();
    let area = all().find(|&(row, column)| squares[row][column] == waiting);
    let (area_row, area_column) = area.unwrap_or((0, 0));
    let is_free = |row: usize, column: usize| {
        let sign = squares.get(row).and_then(|signs| signs.get(column));
        sign.is_some_and(|sign| sign == ".")
    };
    // `wrapping_sub`: left of 0 comes a huge number, where there is nothing.
    let around = |(row, column): Square| {
        let four = [
            is_free(row.wrapping_sub(1), column),
            is_free(row + 1, column),
            is_free(row, column.wrapping_sub(1)),
            is_free(row, column + 1),
        ];
        four.into_iter().filter(|&free| free).count()
    };
    let far = |at: Square| {
        let in_the_way = if around(at) > 1 { 2.0 } else { 0.0 };
        let rows = at.0 as f64 - area_row as f64;
        rows.hypot(at.1 as f64 - area_column as f64) + in_the_way
    };
    let mut free: Vec<Square> = all()
        .filter(|&(row, column)| is_free(row, column))
        .collect();
    free.sort_by(|&one, &other| far(one).total_cmp(&far(other)));
    let before = wrong_on_the_map(file);
    let spoils_nothing = |&at: &Square| {
        let after = wrong_on_the_map(&add_machine(file, step, at));
        after.iter().all(|place| before.contains(place))
    };
    free.into_iter().find(spoils_nothing)
}

/// The last machines of the step go first, and new ones get a place by themselves. As near to so many as
/// there is room for.
pub fn set_machines(file: &Value, step: &str, wanted: usize) -> Value {
    let count = |file: &Value| {
        let machines = file.at("machines").list().iter();
        machines.filter(|one| one.at("step").text() == step).count()
    };
    until(file, wanted, count, |now| {
        if count(now) < wanted {
            place_for(now, step).map(|at| add_machine(now, step, at))
        } else {
            let last = standing(now).into_iter().rev();
            let mut of_step = last.filter(|(machine, _)| machine.at("step").text() == step);
            of_step.next().map(|(_, at)| take_away(now, at))
        }
    })
}

/// The hall of this factory without a machine. Each step keeps its waiting area: they stand along both
/// walls in the order of the work, from the first door around to the second one.
pub fn empty_hall(file: &Value) -> Value {
    let mut squares = signs_on(file);
    for sign in squares.iter_mut().flatten() {
        // A machine is a letter and a number, a waiting area a small letter.
        let mut letters = sign.chars();
        let first = letters.next().unwrap_or(' ');
        let rest = letters.as_str();
        let is_area = first.is_ascii_lowercase() && rest.is_empty();
        let is_machine = first.is_ascii_uppercase()
            && !rest.is_empty()
            && rest.bytes().all(|b| b.is_ascii_digit());
        if is_area || is_machine {
            *sign = ".".into();
        }
    }
    let free: Vec<(usize, Vec<usize>)> = squares
        .iter()
        .enumerate()
        .map(|(row, signs)| (row, (0..signs.len()).filter(|&c| signs[c] == ".").collect()))
        .filter(|(_, columns): &(usize, Vec<usize>)| !columns.is_empty())
        .collect();
    let steps = file.at("steps").texts();
    let half = steps.len().div_ceil(2);
    if let (Some(first), Some(last)) = (free.first(), free.last()) {
        for (number, step) in steps.iter().enumerate() {
            let (row, columns) = if number < half { first } else { last };
            let place = if number < half {
                number
            } else {
                2 * half - 1 - number
            };
            let column = columns[(2 * place + 1) * columns.len() / (2 * half)];
            squares[*row][column] = letter_of(file, step).to_lowercase();
        }
    }
    drawn(&set(file, "machines", Vec::new().into()), &squares)
}

/// Does `next` again and again, until there are so many, or it can't go on.
fn until(
    file: &Value,
    wanted: usize,
    count: impl Fn(&Value) -> usize,
    next: impl Fn(&Value) -> Option<Value>,
) -> Value {
    let mut now = file.clone();
    while count(&now) != wanted {
        let Some(after) = next(&now) else { break };
        now = after;
    }
    now
}

// People. The page says how many know a step, and never who.

fn shift_of(person: &Value) -> &str {
    person.at("shift").text()
}

fn knows(person: &Value, step: &str) -> bool {
    person.at("speed").has(step)
}

fn skills(person: &Value) -> usize {
    person.at("speed").entries().len()
}

/// The names and people of this shift, in the order of the file.
fn in_shift<'a>(file: &'a Value, group: &str, shift: &str) -> Vec<&'a (String, Value)> {
    let all = file.at(group).entries().iter();
    all.filter(|(_, person)| shift_of(person) == shift)
        .collect()
}

/// The entries without this one. The others keep their places.
fn without(entries: &Value, name: &str) -> Value {
    let others = entries.entries().iter().filter(|(known, _)| known != name);
    Value::Entries(others.cloned().collect())
}

/// The same entries with another value for this one, in its place, or with one more at the end.
fn set(entries: &Value, name: &str, value: Value) -> Value {
    let mut all = entries.entries().to_vec();
    match all.iter_mut().find(|(known, _)| known == name) {
        Some(entry) => entry.1 = value,
        None => all.push((name.to_string(), value)),
    }
    Value::Entries(all)
}

/// A name that nobody has.
fn new_name(file: &Value, job: &str) -> String {
    let names = (1..).map(|number| format!("{job} {number}"));
    let free = names
        .into_iter()
        .find(|name| !file.at("workers").has(name) && !file.at("mechanics").has(name));
    free.unwrap_or_default()
}

/// One more in this shift: they know the step that the fewest know, at the usual speed.
fn hire(file: &Value, shift: &str) -> Option<Value> {
    let people = in_shift(file, "workers", shift);
    let known = |step: &&str| people.iter().filter(|(_, one)| knows(one, step)).count();
    let step = file.at("steps").texts().into_iter().min_by_key(known)?;
    let speed = Value::Entries(vec![(step.to_string(), Value::from(1.0))]);
    let person = entries! { "shift": shift, "speed": speed };
    let workers = set(file.at("workers"), &new_name(file, "Worker"), person);
    Some(set(file, "workers", workers))
}

/// The last one of the shift leaves.
fn last_leaves(file: &Value, group: &str, shift: &str) -> Option<Value> {
    let (name, _) = in_shift(file, group, shift).pop()?;
    Some(set(file, group, without(file.at(group), name)))
}

/// One more knows it: of those who don't, the one who knows the least. `None`: everybody knows it.
fn teach(file: &Value, shift: &str, step: &str) -> Option<Value> {
    let people = in_shift(file, "workers", shift).into_iter();
    let others = people.filter(|(_, one)| !knows(one, step));
    let (name, person) = others.min_by_key(|(_, one)| skills(one))?;
    let speed = set(person.at("speed"), step, Value::from(1.0));
    let workers = set(file.at("workers"), name, set(person, "speed", speed));
    Some(set(file, "workers", workers))
}

/// One fewer: of those who know it, the one who knows the most. Who knew only this is gone.
fn forget(file: &Value, shift: &str, step: &str) -> Option<Value> {
    let people = in_shift(file, "workers", shift).into_iter();
    let those = people.filter(|(_, one)| knows(one, step));
    // `rev`: of equal ones `max_by_key` takes the last, and the first of the file is wanted.
    let (name, person) = those.rev().max_by_key(|(_, one)| skills(one))?;
    let workers = if skills(person) == 1 {
        without(file.at("workers"), name)
    } else {
        let speed = without(person.at("speed"), step);
        set(file.at("workers"), name, set(person, "speed", speed))
    };
    Some(set(file, "workers", workers))
}

pub fn set_people(file: &Value, shift: &str, wanted: usize) -> Value {
    let count = |file: &Value| in_shift(file, "workers", shift).len();
    until(file, wanted, count, |now| {
        if count(now) < wanted {
            hire(now, shift)
        } else {
            last_leaves(now, "workers", shift)
        }
    })
}

pub fn set_who_know(file: &Value, shift: &str, step: &str, wanted: usize) -> Value {
    let count = |file: &Value| {
        let people = in_shift(file, "workers", shift).into_iter();
        people.filter(|(_, one)| knows(one, step)).count()
    };
    until(file, wanted, count, |now| {
        if count(now) < wanted {
            teach(now, shift, step)
        } else {
            forget(now, shift, step)
        }
    })
}

pub fn set_mechanics(file: &Value, shift: &str, wanted: usize) -> Value {
    let count = |file: &Value| in_shift(file, "mechanics", shift).len();
    until(file, wanted, count, |now| {
        if count(now) < wanted {
            let one = entries! { "shift": shift };
            let mechanics = set(now.at("mechanics"), &new_name(now, "Mechanic"), one);
            Some(set(now, "mechanics", mechanics))
        } else {
            last_leaves(now, "mechanics", shift)
        }
    })
}

/// A file without prices gets the examples, for the steps that it has. Without money there is nothing to buy.
pub fn with_prices(file: &Value, examples: &Value) -> Value {
    if !file.at("machines_to_buy").list().is_empty() || !file.has("money") {
        return file.clone();
    }
    let steps = file.at("steps").texts();
    let offers = examples.at("machines_to_buy").list().iter();
    let offers = offers.filter(|offer| steps.contains(&offer.at("step").text()));
    let offers: Vec<Value> = offers.cloned().collect();
    // What can be spent stands first in the file.
    let spent = [file, examples].map(|one| one.at("money_to_invest"));
    let spent = spent.into_iter().find(|value| value.is_there());
    let first = spent.map(|value| ("money_to_invest".to_string(), value.clone()));
    let others = file.entries().iter();
    let others = others.filter(|(name, _)| name != "money_to_invest");
    let next = Value::Entries(first.into_iter().chain(others.cloned()).collect());
    set(&next, "machines_to_buy", offers.into())
}
