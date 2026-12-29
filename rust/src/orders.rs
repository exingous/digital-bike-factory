//! The times and the orders of a day (D-061): how a time of day counts, what makes no sense in a day of
//! orders, what the bikes of an order are called, and what several days in a row are. Python reads the day
//! file (`orders.py`) and asks here, and the made-up weeks are cut into days here. Where something is wrong,
//! the answer is a sentence for whoever wrote the file.

use std::collections::HashMap;

use crate::factory::MINUTES_PER_DAY;
use crate::format::minute_of_day;
use crate::made_up::{BikesOrdered, WORKING_DAYS};

/// "08:30" as the minutes from midnight. 24:00 is midnight at closing.
pub fn minute(clock: &str) -> Result<u64, String> {
    minute_of_day(clock).ok_or_else(|| format!("expected minutes or 'HH:MM', got '{clock}'"))
}

/// The factory opens when its first shift starts.
pub fn opens<'a>(starts: &[&'a str]) -> &'a str {
    let first = starts.iter().min_by_key(|start| minute_of_day(start));
    first.copied().unwrap_or("00:00")
}

/// How long the factory is open each day: until midnight, so that a job can end after the last shift
/// (D-022). `opens`: in minutes from midnight.
pub fn open_minutes(opens: u64) -> u64 {
    MINUTES_PER_DAY - opens
}

/// A time of a day file, as the minutes since the factory opened.
pub fn since_opening(clock: &str, opens: &str) -> Result<u64, String> {
    let since = minute(clock)?.checked_sub(minute(opens)?);
    since.ok_or_else(|| format!("'{clock}' is before the day starts at {opens}"))
}

/// What is wrong with the model of an order.
pub fn unknown_model(model: &str, known: &[&str]) -> Option<String> {
    let is_unknown = !known.contains(&model);
    is_unknown.then(|| format!("unknown model '{model}' (known: {})", known.join(", ")))
}

/// Where paint is bought colour by colour (D-065), a bike can only get a colour that is bought.
pub fn no_paint(colour: Option<&str>, bought: &[&str], by_colour: bool) -> Option<String> {
    if !by_colour || colour.is_some_and(|colour| bought.contains(&colour)) {
        return None;
    }
    let which = match colour {
        Some(colour) => format!("the colour '{colour}'"),
        None => "an order without a colour".to_string(),
    };
    let known = bought.join(", ");
    Some(format!("no paint is bought for {which} (known: {known})"))
}

/// An order can't be due before it has arrived. Both in minutes. `u128`: a file can say any number.
pub fn due_too_early(order: &str, release: u128, deadline: u128) -> Option<String> {
    (deadline < release).then(|| {
        format!(
            "order '{order}': deadline (minute {deadline}) is before release (minute {release})"
        )
    })
}

/// "O3-1", "O3-2" and so on, or the name of the order if it is only one bike.
pub fn bike_names(order: &str, quantity: u64) -> Vec<String> {
    if quantity == 1 {
        return vec![order.to_string()];
    }
    (1..=quantity)
        .map(|number| format!("{order}-{number}"))
        .collect()
}

/// No two bikes of a day have the same name, and a day says where it comes from: its seed, or a source.
pub fn day_mistakes(bikes: &[&str], says_where_from: bool) -> Vec<String> {
    let mut times: HashMap<&str, usize> = HashMap::new();
    for bike in bikes {
        *times.entry(bike).or_default() += 1;
    }
    // Once each, in the order in which the names come first.
    let mut mistakes: Vec<String> = bikes
        .iter()
        .filter(|bike| times.remove(*bike).is_some_and(|times| times > 1))
        .map(|bike| format!("orders: duplicate id '{bike}'"))
        .collect();
    if !says_where_from {
        mistakes.push("day: needs a seed or a source".to_string());
    }
    mistakes
}

/// In a run of several days two orders may both be called "O1", so they say their day. Also how many
/// minutes after the first morning that day begins. `day`: from 1.
pub fn in_a_run(order: &str, day: u64, days: u64) -> (String, u64) {
    if days == 1 {
        return (order.to_string(), 0);
    }
    (format!("day {day} {order}"), (day - 1) * MINUTES_PER_DAY)
}

/// How many working weeks bring new orders, at least 1. `brings_orders`: of each day of the run. A run
/// goes on after them until its orders are finished, so what it earns is shown for each of these weeks.
pub fn weeks_of_orders(brings_orders: &[bool]) -> u64 {
    let last_day = brings_orders.iter().rposition(|it| *it).unwrap_or(0);
    last_day as u64 / WORKING_DAYS + 1
}

/// Where each made-up order stands as a day file has it: its day from 0, its name there, and when it
/// arrives and is due, counted from the opening of that day. `orders`: by the time they arrive.
pub fn in_their_days(orders: &[BikesOrdered]) -> Vec<(u64, String, u64, u64)> {
    let mut before: HashMap<u64, u64> = HashMap::new(); // how many orders each day has so far
    let place = |ordered: &BikesOrdered| {
        let day = ordered.each.release / MINUTES_PER_DAY;
        let number = before.entry(day).or_default();
        *number += 1;
        let midnight = day * MINUTES_PER_DAY;
        let (release, deadline) = (ordered.each.release, ordered.each.deadline);
        (
            day,
            format!("O{number}"),
            release - midnight,
            deadline - midnight,
        )
    };
    orders.iter().map(place).collect()
}
