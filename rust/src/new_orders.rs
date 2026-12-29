//! The orders that the boss has in hand while a week runs (`surprises.rs`): the table with several of them,
//! and what they change. "When is it ready, and what does it change for the others?" is answered with the
//! same week played twice, without them and with them. Nothing is guessed.

use crate::csv;
use crate::dates::{self, Date};
use crate::factory::MINUTES_PER_DAY;
use crate::format::MOST_BIKES_IN_AN_ORDER;
use crate::made_up::WORKING_DAYS;
use crate::money::Reason;
use crate::past_orders;
use crate::simulator::Simulation;
use crate::value::Value;

/// The first line of the table.
const COLUMNS: [&str; 5] = ["Model", "Colour", "Bikes", "Due", "Rush"];
/// More is what "My past orders" is for.
const MOST_ORDERS: usize = 100;

/// One line of the table. `due`: the day of the run on which it is due, from 1.
#[derive(Debug, PartialEq)]
pub struct Line {
    pub model: String,
    pub colour: String,
    pub bikes: u64,
    pub due: u64,
    pub rush: bool,
}

/// Or all that makes no sense in it: a sentence for each, with the line. `today`: the day of the run on which
/// they come, and `last`: the last one, both from 1. "Due" is the number of working days from today, or a
/// date if the weeks have dates: `first_monday`.
pub fn read(
    text: &str,
    factory: &Value,
    (today, last): (u64, u64),
    first_monday: Option<&str>,
) -> Result<Vec<Line>, Vec<String>> {
    let monday = first_monday
        .map(|day| dates::read(day, None))
        .transpose()
        .map_err(|why| vec![why])?;
    let lines = csv::read(text, COLUMNS, &[3], |cells, first| {
        let [model, colour, bikes, due, rush] = cells;
        let models = factory.at("models").names();
        let colours = factory.at("new_orders").at("colours").texts();
        let model = models[csv::one_of("model", &models, model)?];
        let colour = colours[csv::one_of("colour", &colours, colour)?];
        let how_many = bikes.parse().ok();
        let how_many = how_many.filter(|bikes| (1..=MOST_BIKES_IN_AN_ORDER).contains(bikes));
        let bikes = how_many.ok_or_else(|| {
            format!("“{bikes}” is no number of bikes from 1 to {MOST_BIKES_IN_AN_ORDER}")
        })?;
        let due = match due.parse::<u64>() {
            Ok(working_days) => today.saturating_add(working_days),
            Err(_) => {
                let monday = monday.ok_or_else(|| {
                    format!(
                        "“{due}” in the column “Due”: these weeks have no dates, so write in how \
                         many working days it is due"
                    )
                })?;
                day_of(dates::read(due, first)?, monday)
            }
        };
        if !(today..=last).contains(&due) {
            let (before, days) = (due < today, last - today);
            return Err(match before {
                true => "it is due before today".to_string(),
                false => format!("it is due after these weeks: {days} working days at the most"),
            });
        }
        Ok(Line {
            model: model.to_string(),
            colour: colour.to_string(),
            bikes,
            due,
            rush: past_orders::is_rush(rush)?,
        })
    })?;
    match lines.len() {
        0 => Err(vec!["There is no order in the file".into()]),
        1..=MOST_ORDERS => Ok(lines),
        _ => Err(vec![format!("No more than {MOST_ORDERS} orders at once")]),
    }
}

/// The day of the run, from 1. A weekend counts as the Friday before it. 0: before the first Monday.
fn day_of(date: Date, first_monday: Date) -> u64 {
    let Some(days) = date.0.checked_sub(first_monday.0) else {
        return 0;
    };
    days / 7 * WORKING_DAYS + (days % 7).min(WORKING_DAYS - 1) + 1
}

/// What the added orders did: the same run without and with them. The added bikes are the last ones of the
/// run with them, so all others have the same place in both.
pub struct Effect {
    /// Of each added bike, when it is done. `None`: not before the run ends.
    pub done: Vec<Option<u64>>,
    /// What the customers pay for those that are done, in cents.
    pub paid: i64,
    /// Other bikes that are done on a later day, and on an earlier one.
    pub later: usize,
    pub sooner: usize,
    /// Of the others: on time without and late with, and the other way round.
    pub now_late: usize,
    pub now_on_time: usize,
    /// So much more the factory earns with them, in cents, less than nothing if it earns less. Without
    /// what is paid day by day whatever happens (D-045).
    pub money: i64,
    /// So much more of that is paid, because the run ends with its last bike (D-067), which can now be
    /// later. A real factory pays these days anyway.
    pub each_day: i64,
}

/// Both runs must be over.
pub fn effect(without: &Simulation, with: &Simulation) -> Effect {
    let (before, after) = (without.finish_minutes(), with.finish_minutes());
    let others = before.len();
    let came = without.came().into_iter().zip(with.came());
    let on_time = without.on_time().into_iter().zip(with.on_time());
    let day = |done: Option<u64>| done.map_or(u64::MAX, |minute| minute / MINUTES_PER_DAY);
    let mut effect = Effect {
        done: after[others..].to_vec(),
        paid: 0,
        later: 0,
        sooner: 0,
        now_late: 0,
        now_on_time: 0,
        money: 0,
        each_day: 0,
    };
    for (bike, (came, on_time)) in came.zip(on_time).enumerate() {
        // A customer who stayed away in one of the two runs has no bike to compare (D-066).
        if came != (true, true) {
            continue;
        }
        effect.later += usize::from(day(after[bike]) > day(before[bike]));
        effect.sooner += usize::from(day(after[bike]) < day(before[bike]));
        effect.now_late += usize::from(on_time == (true, false));
        effect.now_on_time += usize::from(on_time == (false, true));
    }
    let is_each_day = |reason| {
        use Reason::{InsuranceAndOffice, Rent, Wages, WearOfTheMachines};
        matches!(
            reason,
            Wages | Rent | WearOfTheMachines | InsuranceAndOffice
        )
    };
    for (run, sign) in [(without, -1), (with, 1)] {
        for entry in run.entries().unwrap_or_default() {
            if is_each_day(entry.reason) {
                effect.each_day -= sign * entry.cents; // it goes out, so it is below 0
            } else {
                effect.money += sign * entry.cents;
            }
            let is_added = entry.order.is_some_and(|bike| bike >= others);
            if sign > 0 && is_added && entry.reason == Reason::Sale {
                effect.paid += entry.cents;
            }
        }
    }
    effect
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::value::entries;

    #[test]
    fn a_table_says_when_each_order_is_due_as_working_days_or_as_a_date() {
        let factory = entries! {
            "models": entries! { "City": 1u64, "Kids": 1u64 },
            "new_orders": entries! { "colours": vec![Value::from("red"), Value::from("blue")] },
        };
        // Wednesday of week 1 is day 3. The weeks began on Monday, 2 March 2026.
        let read_it = |table: &str| {
            read(table, &factory, (3, 26), Some("2026-03-02")).map_err(|it| it.join(" "))
        };
        let head = "Model,Colour,Bikes,Due,Rush\n";

        // 10 working days from day 3 are day 13. Saturday 14 March counts as Friday of week 2, day 10.
        let lines = read_it(&format!(
            "{head}city,Red,8,10,no\nKids,blue,1,2026-03-14,yes\n"
        ));

        let due = |lines: Vec<Line>| lines.iter().map(|it| (it.due, it.rush)).collect::<Vec<_>>();
        assert_eq!(due(lines.unwrap()), [(13, false), (10, true)]);
        // Monday 2 March was before today, and each bad line is named.
        let why = read_it(&format!(
            "{head}City,red,8,2026-03-02,no\nTandem,red,0,5,no\n"
        ));
        let why = why.unwrap_err();
        assert!(why.contains("Line 2: it is due before today"), "{why}");
        assert!(why.contains("Line 3") && why.contains("Tandem"), "{why}");
    }
}
