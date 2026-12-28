//! The orders that a company really had, from a table with one line for each of them. Python and a web
//! page hand over the text of the file, and get the same weeks.
//!
//! The factory of the simulator is open from Monday to Friday. What came in at a weekend is there on
//! Monday morning, and what was due then is due on Friday evening. How long the jobs take and what breaks
//! is in no such table: that stays luck, as for the made-up weeks.

use crate::csv;
use crate::dates::{self, Date, First};
use crate::factory::{MINUTES_PER_DAY, Order};
use crate::format::MOST_BIKES_IN_AN_ORDER;
use crate::made_up::{
    BikesOrdered, DAYS_TO_FINISH, Kind, LuckNumbers, MadeUpRun, Pool, WEEKS, WORKING_DAYS,
    breakdowns, step_times,
};
use crate::numbers;
use crate::seasons::USUAL;
use crate::value::Value;

/// A browser needs about 2 seconds for them in today's factory, on a fast computer (M3), and 5 in one that
/// is three times as large. More would be a long wait.
const MOST_WEEKS: u64 = 8;
const MOST_BIKES: u64 = 12_000;

/// The first line of the table. Others can be there too, and nobody looks at them.
const COLUMNS: [&str; 6] = ["Came in", "Model", "Colour", "Bikes", "Due", "Rush"];
const YES: [&str; 5] = ["yes", "y", "x", "true", "1"];
const NO: [&str; 5] = ["no", "n", "", "false", "0"];

pub struct PastOrders {
    /// By time, with minutes from the first Monday morning.
    pub orders: Vec<BikesOrdered>,
    pub first_monday: Date,
    pub weeks: u64,
    /// The first day and the last one on which an order came in.
    from: Date,
    to: Date,
    /// What can't be played, and why. One sentence.
    pub left_out: Option<String>,
}

/// One line of the table.
struct Line {
    came: Date,
    due: Date,
    bikes: u64,
    model: usize,
    colour: usize,
    rush: bool,
}

/// Or all that makes no sense in it: a sentence for each, with the line. `factory`: its file, which has no
/// mistakes.
pub fn read(text: &str, factory: &Value) -> Result<PastOrders, Vec<String>> {
    let rows = csv::rows(text);
    let Some((head, rows)) = rows.split_first() else {
        return Err(vec!["The file is empty".into()]);
    };
    let place_of = |name: &&str| head.cells.iter().position(|cell| is_same(cell, name));
    let missing: Vec<&str> = COLUMNS
        .into_iter()
        .filter(|name| place_of(name).is_none())
        .collect();
    if !missing.is_empty() {
        return Err(vec![format!(
            "Line {}: “{}” is missing. The columns are {}",
            head.line,
            missing.join("”, “"),
            COLUMNS.join(", ")
        )]);
    }
    let places = COLUMNS.map(|name| place_of(&name).unwrap_or(0));
    let table = rows.iter().map(|row| {
        let cell = |place: usize| shortened(row.cells.get(place).map_or("", |cell| cell));
        (row.line, places.map(cell))
    });
    let table: Vec<(usize, [&str; 6])> = table.collect();
    let mut dates = table.iter().flat_map(|(_, cells)| [cells[0], cells[4]]);
    let first = dates.find_map(dates::which_first);

    let (mut lines, mut mistakes) = (Vec::new(), Vec::new());
    for (line, cells) in table {
        match read_line(cells, first, factory) {
            Ok(order) => lines.push(order),
            Err(why) => mistakes.push(format!("Line {line}: {why}")),
        }
    }
    if mistakes.is_empty() && lines.is_empty() {
        mistakes.push("There is no order in the file".into());
    }
    if !mistakes.is_empty() {
        return Err(mistakes);
    }
    in_weeks(lines, factory)
}

/// Large or small letters, and also "Color".
fn is_same(one: &str, other: &str) -> bool {
    let simple = |text: &str| text.to_lowercase().replace("colour", "color");
    simple(one) == simple(other)
}

/// Without its end quote, a cell goes on until the end of the file.
fn shortened(cell: &str) -> &str {
    let end = cell.char_indices().nth(40);
    end.map_or(cell, |(end, _)| &cell[..end])
}

fn read_line(cells: [&str; 6], first: Option<First>, factory: &Value) -> Result<Line, String> {
    let [came, model, colour, bikes, due, rush] = cells;
    if let Some(empty) = cells[..5].iter().position(|cell| cell.is_empty()) {
        return Err(format!("“{}” is empty", COLUMNS[empty]));
    }
    let one_of = |what: &str, known: Vec<&str>, said: &str| {
        let place = known.iter().position(|name| is_same(name, said));
        place.ok_or_else(|| {
            let known = known.join(", ");
            format!("the factory has no {what} “{said}”. It has {known}")
        })
    };
    let how_many = bikes.parse().ok();
    let how_many = how_many.filter(|bikes| (1..=MOST_BIKES_IN_AN_ORDER).contains(bikes));
    let is_one_of = |words: [&str; 5]| words.iter().any(|word| is_same(word, rush));
    let line = Line {
        came: dates::read(came, first)?,
        model: one_of("model", factory.at("models").names(), model)?,
        colour: one_of(
            "colour",
            factory.at("new_orders").at("colours").texts(),
            colour,
        )?,
        bikes: how_many.ok_or_else(|| {
            format!("“{bikes}” is no number of bikes from 1 to {MOST_BIKES_IN_AN_ORDER}")
        })?,
        due: dates::read(due, first)?,
        rush: is_one_of(YES),
    };
    if !line.rush && !is_one_of(NO) {
        return Err(format!(
            "“{rush}” in the column “Rush” is neither yes nor no"
        ));
    }
    if line.due < line.came {
        let Line { due, came, .. } = line;
        return Err(format!("due on {due}, before it came in on {came}"));
    }
    Ok(line)
}

/// 12000 as "12,000".
pub(crate) fn with_commas(number: u64) -> String {
    match number {
        0..=999 => number.to_string(),
        _ => format!("{},{:03}", with_commas(number / 1000), number % 1000),
    }
}

/// The working day on which the factory gets it.
fn arrival(came: Date) -> Date {
    match came.weekday() {
        day if day < WORKING_DAYS => came,
        day => Date(came.0 + 7 - day),
    }
}

fn monday_before(date: Date) -> Date {
    Date(date.0 - date.weekday())
}

/// The last weeks, as many as can be played.
fn in_weeks(mut lines: Vec<Line>, factory: &Value) -> Result<PastOrders, Vec<String>> {
    lines.sort_by_key(|line| arrival(line.came)); // those of the same day stay as they were
    let monday_of = |line: &Line| monday_before(arrival(line.came));
    let last_monday = monday_of(&lines[lines.len() - 1]);
    let is_near = |line: &Line| last_monday.0 - monday_of(line).0 < 7 * MOST_WEEKS;
    let mut first = lines.iter().position(is_near).unwrap_or(0);
    let bikes_from = |first: usize| lines[first..].iter().map(|line| line.bikes).sum::<u64>();
    while bikes_from(first) > MOST_BIKES {
        let monday = monday_of(&lines[first]);
        let next = lines.iter().position(|line| monday_of(line) > monday);
        let Some(next) = next else {
            return Err(vec![format!(
                "The week from {monday} has {} bikes, and no more than {} can be played",
                with_commas(bikes_from(first)),
                with_commas(MOST_BIKES)
            )]);
        };
        first = next;
    }
    let first_monday = monday_of(&lines[first]);
    let left_out = (first > 0).then(|| {
        let bikes = with_commas(bikes_from(0) - bikes_from(first));
        let (orders, most) = (with_commas(first as u64), with_commas(MOST_BIKES));
        format!(
            "Left out: {orders} orders of {bikes} bikes from before {first_monday}. No more than \
             {MOST_WEEKS} weeks or {most} bikes can be played"
        )
    });
    let lines = &lines[first..];

    let open_minutes = MINUTES_PER_DAY - numbers::opens(factory);
    let morning = |date: Date| {
        let days = date.0 - first_monday.0;
        (days / 7 * WORKING_DAYS + days % 7) * MINUTES_PER_DAY
    };
    let orders = lines.iter().map(|line| {
        let arrives = arrival(line.came);
        let release = morning(arrives);
        let friday = Date(monday_before(line.due).0 + WORKING_DAYS - 1);
        let due = line.due.min(friday);
        // Came in and due at the same weekend: it is late as soon as it is there.
        let deadline = if due < arrives {
            release
        } else {
            morning(due) + open_minutes
        };
        BikesOrdered {
            quantity: line.bikes,
            each: Order {
                model: line.model,
                release,
                deadline,
                colour: Some(line.colour),
                rush: line.rush,
            },
            needs_reputation: 0.0, // it did come
        }
    });
    Ok(PastOrders {
        orders: orders.collect(),
        first_monday,
        weeks: (last_monday.0 - first_monday.0) / 7 + 1,
        from: lines
            .iter()
            .map(|line| line.came)
            .min()
            .unwrap_or(first_monday),
        to: lines
            .iter()
            .map(|line| line.came)
            .max()
            .unwrap_or(first_monday),
        left_out,
    })
}

impl PastOrders {
    pub fn bikes(&self) -> u64 {
        self.orders.iter().map(|order| order.quantity).sum()
    }

    /// On average, for the entry `bikes_per_day` of the factory: whoever runs it knows what is usual.
    pub fn bikes_per_day(&self) -> u64 {
        let days = self.weeks * WORKING_DAYS;
        ((self.bikes() + days / 2) / days).max(1)
    }

    pub fn in_words(&self) -> String {
        let orders = with_commas(self.orders.len() as u64);
        let bikes = with_commas(self.bikes());
        format!(
            "{orders} orders of {bikes} bikes, {}",
            self.from.until(self.to)
        )
    }

    /// These weeks and the days to finish them. `luck`: which one, like the number of a made-up run.
    pub fn run(&self, numbers: &LuckNumbers, luck: &str) -> MadeUpRun {
        let days = self.weeks * WORKING_DAYS;
        let whose = format!("own days {luck}");
        let varies = numbers.step_time_variation_percent;
        MadeUpRun {
            percents: step_times(self.bikes() as usize, numbers.steps, varies, &whose),
            breakdowns: breakdowns(
                &numbers.breakdowns,
                numbers.machines,
                numbers.open_minutes,
                days,
                &whose,
            ),
            days: days + DAYS_TO_FINISH,
            season: USUAL,
            whose: format!("own orders {luck}"), // of the machines that are bought
            orders: self.orders.clone(),
        }
    }
}

/// A file as it must be, for this factory: three made-up weeks.
pub fn example(factory: &Value, numbers: &LuckNumbers) -> Result<String, String> {
    let days = WEEKS * WORKING_DAYS;
    let run = MadeUpRun::new(numbers, Pool::Website, 1, Kind::Normal, days, true)?;
    let monday = Date::new(2026, 3, 2).ok_or("the calendar is wrong")?;
    let day_of = |minute: u64| {
        let day = minute / MINUTES_PER_DAY;
        Date(monday.0 + day / WORKING_DAYS * 7 + day % WORKING_DAYS).in_numbers()
    };
    let models = factory.at("models").names();
    let colours = factory.at("new_orders").at("colours").texts();
    let mut text = csv::line_of(&COLUMNS.map(String::from));
    for BikesOrdered { quantity, each, .. } in run.orders {
        text += &csv::line_of(&[
            day_of(each.release),
            models[each.model].into(),
            colours[each.colour.unwrap_or(0)].into(),
            quantity.to_string(),
            day_of(each.deadline),
            (if each.rush { "yes" } else { "no" }).into(),
        ]);
    }
    Ok(text)
}
