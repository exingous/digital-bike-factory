//! Whether a factory can work (D-068). `mistakes` is asked by Python for each file that it loads, and by
//! a web page for what a visitor has put together: both get the same sentences. They are for the boss of a
//! factory, who may never have seen the file.
//!
//! `format.rs` says what each entry is, and its limits. The rules about names that belong together, like a
//! machine for a step that isn't there, are still in `src/bikefactory/factory.py`.

use crate::format::{FACTORY, minute_of_day};
use crate::value::Value;

/// `say!(found, "workers.{name}" => "why")`: a macro, because both texts are like those of `println!`.
macro_rules! say {
    ($found:expr, $place:literal => $sentence:literal) => {
        $found.add(format!($place), format!($sentence))
    };
}
pub(crate) use say;

/// One thing that can't work: where, with the names of the file ("workers.Ana.shift"), and why.
pub struct Mistake {
    pub place: String,
    pub sentence: String,
}

#[derive(Default)]
pub struct Found {
    mistakes: Vec<Mistake>,
}

impl Found {
    pub fn add(&mut self, place: String, sentence: String) {
        self.mistakes.push(Mistake { place, sentence });
    }

    pub fn duplicates(&mut self, place: &str, names: &[&str]) {
        for (n, name) in names.iter().enumerate() {
            let before = names[..n].iter().filter(|other| *other == name);
            if before.count() == 1 {
                say!(self, "{place}" => "duplicate id '{name}'"); // once, however often it is there
            }
        }
    }
}

/// More would be no order of a customer, but a slip of the keyboard.
pub const MOST_BIKES_IN_AN_ORDER: u64 = 100;

/// All that is wrong with a factory, as its file describes it.
pub fn mistakes(factory: &Value) -> Vec<Mistake> {
    let mut found = Found::default();
    FACTORY.check(factory, "", &mut found);
    ends_before_it_starts(factory, &mut found);
    impossible_sizes_of_orders(factory, &mut found);
    found.mistakes
}

/// Says nothing about an end or a start that is missing: `format.rs` does.
fn ends_before_it_starts(factory: &Value, found: &mut Found) {
    for (name, shift) in factory.at("shifts").entries() {
        let (start, end) = (shift.at("start").text(), shift.at("end").text());
        let times = minute_of_day(start).zip(minute_of_day(end));
        if times.is_some_and(|(start, end)| end <= start) {
            say!(found, "shifts.{name}" =>
                "ends at {end}, not after its start at {start} (a shift cannot go past midnight, \
                 written 24:00)");
        }
    }
    let mut look_at = |place: String, range: &Value| {
        let ends = (range.at("shortest"), range.at("longest"));
        if let (Value::Number(shortest), Value::Number(longest)) = ends
            && longest < shortest
        {
            say!(found, "{place}" => "longest ({longest}) is below shortest ({shortest})");
        }
    };
    for (size, breakdown) in factory.at("breakdowns").entries() {
        for time in ["hands_on_minutes", "wait_for_part_hours"] {
            look_at(format!("breakdowns.{size}.{time}"), breakdown.at(time));
        }
    }
    let due = factory.at("new_orders").at("due_after_working_days");
    for (kind, days) in due.entries() {
        look_at(format!("new_orders.due_after_working_days.{kind}"), days);
    }
}

fn impossible_sizes_of_orders(factory: &Value, found: &mut Found) {
    for size in factory.at("new_orders").at("orders_by_size").names() {
        let bikes = size.parse().unwrap_or(0);
        // Written in one way only: "01" would be the same size as "1".
        if !(1..=MOST_BIKES_IN_AN_ORDER).contains(&bikes) || bikes.to_string() != size {
            say!(found, "new_orders.orders_by_size.{size}" =>
                "an order is for a whole number of bikes, 1 to {MOST_BIKES_IN_AN_ORDER}");
        }
    }
}
