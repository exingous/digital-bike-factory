//! What a factory file looks like (D-068): its entries, what each of them is, and between which limits.
//! What several entries say together is checked in `check.rs`.
//!
//! **A new entry** gets a line in one of the tables below, and its name and type in
//! `src/bikefactory/factory.py`. A new limit only needs the table: the schema for editors is made from it.

use crate::check::{Found, say};
use crate::value::Value;
use Kind::*;
use Limit::*;
use Presence::*;

/// What an entry can be.
pub enum Kind {
    YesOrNo,
    /// Of a step, a person and so on, or a sentence. Not blank.
    Name,
    /// Any text: a row of the map.
    Text,
    /// "08:30"
    Clock,
    Whole(&'static [Limit]),
    Number(&'static [Limit]),
    /// `[ ... ]`, with at least so many of this kind.
    List(usize, &'static Kind),
    /// `{ "Ana": ..., "Ben": ... }`, at least so many. Whoever writes the file chooses the names.
    Named(usize, &'static Kind),
    /// `{ "shift": ..., "speed": ... }`: these entries, and no others.
    Fields(&'static [Field]),
}

pub enum Limit {
    Above(f64),
    AtLeast(f64),
    Below(f64),
    AtMost(f64),
    WholeCents,
}

pub struct Field(&'static str, Presence, Kind);

pub enum Presence {
    Needed,
    Optional,
    /// Optional too, and `null` is the same as nothing.
    OrNull,
}

/// More would be no order of a customer, but a slip of the keyboard.
pub const MOST_BIKES_IN_AN_ORDER: u64 = 100;

const COUNT: Kind = Whole(&[Above(0.0)]);
const FEW: Kind = Whole(&[Above(0.0), AtMost(1000.0)]);
const HOURS_OF_A_DAY: Kind = Whole(&[Above(0.0), Below(24.0)]);
const PERCENT: Kind = Whole(&[AtLeast(0.0), AtMost(100.0)]);
const PERCENT_ABOVE_0: Kind = Whole(&[Above(0.0), AtMost(100.0)]);
const PERCENT_UP_TO_90: Kind = Whole(&[AtLeast(0.0), AtMost(90.0)]);
/// The same as a decimal number: 12.5.
const EXACT_PERCENT: Kind = Number(&[AtLeast(0.0), AtMost(100.0)]);
const SHARE: Kind = Number(&[AtLeast(0.0), AtMost(1.0)]);
const ABOVE_0: Kind = Number(&[Above(0.0)]);
/// The limit catches a slip of the keyboard, and keeps every sum exact.
const AMOUNT: Kind = Number(&[AtLeast(0.0), AtMost(1_000_000.0), WholeCents]);
const PRICE: Kind = Number(&[Above(0.0), AtMost(1_000_000.0), WholeCents]);
/// Of a machine: a whole paint line can cost more than a million.
const LARGE_AMOUNT: Kind = Number(&[AtLeast(0.0), AtMost(100_000_000.0), WholeCents]);
const LARGE_PRICE: Kind = Number(&[Above(0.0), AtMost(100_000_000.0), WholeCents]);
const CUBIC_METRES: Kind = Number(&[AtLeast(0.000_001), AtMost(1_000_000.0)]);

pub const FACTORY: Kind = Fields(&[
    Field("shifts", Needed, Named(1, &SHIFT)),
    Field("bikes_per_day", Needed, COUNT),
    Field("new_orders", OrNull, NEW_ORDERS),
    Field("conversions", OrNull, CONVERSIONS),
    Field("express_parts", OrNull, EXPRESS_PARTS),
    Field("mechanic_stays", OrNull, MECHANIC_STAYS),
    Field("mechanic_called_in", OrNull, MECHANIC_CALLED_IN),
    Field("people_may_wait", Optional, YesOrNo),
    Field("bikes_may_wait_beside", Optional, YesOrNo),
    Field("step_time_variation_percent", Needed, EXACT_PERCENT),
    Field("paint_change", Needed, PAINT_CHANGE),
    Field("steps", Needed, List(1, &Name)),
    Field("waiting_places_per_machine", Optional, Named(0, &COUNT)),
    Field("machines", Needed, List(0, &MACHINE)),
    Field("machines_to_buy", Optional, List(0, &OFFER)),
    Field("money_to_invest", OrNull, LARGE_AMOUNT),
    Field("planned_changes", Optional, List(0, &Name)),
    Field("map", OrNull, MAP),
    Field("carts", OrNull, CARTS),
    Field("models", Needed, Named(1, &MODEL)),
    Field("workers", Needed, Named(0, &WORKER)), // then `check.rs` says what nobody can do
    Field("mechanics", Needed, Named(0, &MECHANIC)),
    Field("breakdowns", Needed, Named(0, &BREAKDOWN)),
    Field("score", Needed, SCORE),
    Field("money", OrNull, MONEY),
    Field("stock", OrNull, STOCK),
    Field("reputation", OrNull, REPUTATION),
    Field("orders_vary", OrNull, ORDERS_VARY),
    Field("surprises", OrNull, SURPRISES),
    Field("seasonal_people", OrNull, SEASONAL_PEOPLE),
    Field("learned_speeds", OrNull, LEARNED_SPEEDS),
    Field("illness", OrNull, ILLNESS),
    Field("lessons", OrNull, LESSONS),
    Field("hiring", OrNull, HIRING),
    Field("where_from", Optional, Named(0, &Name)),
]);

const SHIFT: Kind = Fields(&[Field("start", Needed, Clock), Field("end", Needed, Clock)]);

const MACHINE: Kind = Fields(&[
    Field("id", Needed, Name),
    Field("step", Needed, Name),
    Field("also", Optional, List(0, &Name)),
    Field("in_one_go", Optional, YesOrNo),
    Field("bikes", Optional, FEW),
    Field("people", Optional, FEW),
    Field("minutes", OrNull, COUNT),
    Field("colour_change_minutes", OrNull, COUNT),
]);

/// The entries of a machine, and what it costs.
const OFFER: Kind = Fields(&[
    Field("id", Needed, Name),
    Field("step", Needed, Name),
    Field("also", Optional, List(0, &Name)),
    Field("in_one_go", Optional, YesOrNo),
    Field("bikes", Optional, FEW),
    Field("people", Optional, FEW),
    Field("minutes", OrNull, COUNT),
    Field("colour_change_minutes", OrNull, COUNT),
    Field("price", Needed, LARGE_PRICE),
    Field("sold_for", Needed, LARGE_AMOUNT),
    Field("there_after_working_days", Needed, FEW),
    Field("moving_takes_hours", Needed, FEW),
    Field("where_from", Needed, Name),
]);

const MODEL: Kind = Fields(&[Field("minutes", Needed, Named(1, &COUNT))]);

const WORKER: Kind = Fields(&[
    Field("shift", Needed, Name),
    Field("speed", Needed, Named(1, &ABOVE_0)),
]);

const MECHANIC: Kind = Fields(&[Field("shift", Needed, Name)]);

const PAINT_CHANGE: Kind = Fields(&[
    Field("step", Needed, Name),
    Field("minutes", Needed, Whole(&[AtLeast(0.0)])),
]);

const FROM_TO: Kind = Fields(&[
    Field("shortest", Needed, COUNT),
    Field("longest", Needed, COUNT),
]);

const WORKING_DAYS: Kind = Fields(&[
    Field("shortest", Needed, ABOVE_0),
    Field("longest", Needed, ABOVE_0),
]);

const BREAKDOWN: Kind = Fields(&[
    Field("average_per_day", Needed, Number(&[AtLeast(0.0)])),
    Field("hands_on_minutes", Needed, FROM_TO),
    Field("wait_for_part_hours", OrNull, FROM_TO),
]);

const NEW_ORDERS: Kind = Fields(&[
    Field("orders_by_size", Needed, Named(1, &COUNT)),
    Field("percent_on_monday_morning", Needed, PERCENT),
    Field("last_arrival", Needed, Clock),
    Field("colours", Needed, List(1, &Name)),
    Field("rush_percent", Needed, EXACT_PERCENT),
    Field("due_after_working_days", Needed, DUE_AFTER),
]);

const DUE_AFTER: Kind = Fields(&[
    Field("calm", Needed, WORKING_DAYS),
    Field("normal", Needed, WORKING_DAYS),
    Field("hard", Needed, WORKING_DAYS),
    Field("rush", Needed, WORKING_DAYS),
]);

const SCORE: Kind = Fields(&[
    Field("rush_order_counts", Needed, COUNT),
    Field("late_order_wins", Needed, SHARE),
    Field("hours_late_to_win_nothing", Needed, COUNT),
]);

const MAP: Kind = Fields(&[
    Field("metres_per_square", Needed, FEW),
    Field("metres_per_minute", Needed, FEW),
    Field("signs", Needed, Named(1, &Name)),
    Field("squares", Needed, List(1, &Text)),
]);

const CARTS: Kind = Fields(&[Field("number", Needed, FEW)]);

const CONVERSIONS: Kind = Fields(&[
    Field("allowed", Needed, YesOrNo),
    Field("families", Needed, List(0, &List(2, &Name))),
    Field("minutes", Needed, COUNT),
    Field("missed_after_hours", Needed, COUNT),
]);

const EXPRESS_PARTS: Kind = Fields(&[
    Field("allowed", Needed, YesOrNo),
    Field("there_after_hours", Needed, COUNT),
]);

const MECHANIC_STAYS: Kind = Fields(&[
    Field("allowed", Needed, YesOrNo),
    Field("at_most_hours", Needed, COUNT),
]);

const MECHANIC_CALLED_IN: Kind = Fields(&[
    Field("allowed", Needed, YesOrNo),
    Field("there_after_minutes", Needed, COUNT),
    Field("paid_at_least_hours", Needed, COUNT),
    Field("hours_of_rest", Needed, HOURS_OF_A_DAY),
]);

pub const MONEY: Kind = Fields(&[
    Field("currency", Needed, Name),
    Field("bikes", Needed, Named(1, &BIKE_MONEY)),
    Field("rush_order_pays_percent_more", Needed, PERCENT),
    Field("late_order_costs_percent", Needed, LATE_PENALTY),
    Field("paint_for_a_colour_change", Needed, AMOUNT),
    Field("energy_for_a_machine_hour", Needed, AMOUNT),
    Field("repair_parts", Needed, Named(0, &AMOUNT)),
    Field("express_part", Needed, AMOUNT),
    Field("hour_of_work_after_the_shift", Needed, AMOUNT),
    Field("hour_of_a_mechanic_who_stays", Needed, AMOUNT),
    Field("hour_of_a_mechanic_called_in", Needed, AMOUNT),
    Field("conversion_of_a_machine", Needed, AMOUNT),
    Field("wages_an_hour", Needed, WAGES),
    Field("each_day", Needed, EACH_DAY),
    Field("where_from", Needed, Named(1, &Name)),
]);

const BIKE_MONEY: Kind = Fields(&[
    Field("price", Needed, PRICE),
    Field("materials", Needed, AMOUNT),
]);

const LATE_PENALTY: Kind = Fields(&[
    Field("each_day", Needed, PERCENT),
    Field("at_most", Needed, PERCENT),
]);

const WAGES: Kind = Fields(&[
    Field("worker", Needed, AMOUNT),
    Field("mechanic", Needed, AMOUNT),
]);

const EACH_DAY: Kind = Fields(&[
    Field("rent", Needed, AMOUNT),
    Field("wear_of_the_machines", Needed, AMOUNT),
    Field("insurance_and_office", Needed, AMOUNT),
]);

pub const STOCK: Kind = Fields(&[
    Field("warehouse_m3", Needed, CUBIC_METRES),
    Field("express_costs_percent_more", Needed, PERCENT),
    Field("materials", Needed, Named(1, &MATERIAL)),
    Field("where_from", Needed, Named(1, &Name)),
]);

const MATERIAL: Kind = Fields(&[
    Field("step", Needed, Name),
    Field("kind_of", OrNull, Name),
    Field("only_for", OrNull, List(0, &Name)),
    Field("one_for_each_colour", Optional, YesOrNo),
    Field("normal_days", Needed, COUNT),
    Field("express_days", Needed, COUNT),
    Field("m3_for_a_bike", Needed, CUBIC_METRES),
    Field("share_of_the_price", Needed, COUNT),
    Field("buy_for_days", Needed, COUNT),
]);

pub const REPUTATION: Kind = Fields(&[
    Field("starts_at", Needed, PERCENT),
    Field("falls_if_all_are_late", Needed, PERCENT),
    Field("rises_if_none_is_late", Needed, PERCENT_ABOVE_0),
    Field("where_from", Needed, Named(1, &Name)),
]);

const TIME_OF_THE_YEAR: Kind = Fields(&[
    Field("week", Needed, WEEK_OF_THE_YEAR),
    Field("times", Needed, Number(&[AtLeast(1.0), AtMost(10.0)])),
]);

pub const SLOW_WISHES: Kind = Fields(&[
    Field(
        "like_last_week_percent",
        Needed,
        Whole(&[AtLeast(0.0), AtMost(99.0)]),
    ),
    Field("busiest_week_of_the_year", Needed, WEEK_OF_THE_YEAR),
    Field("weeks_before_and_after", Needed, WEEK_OF_THE_YEAR),
    Field("times_of_the_year", Needed, Named(0, &TIME_OF_THE_YEAR)),
    Field("where_from", Needed, Named(1, &Name)),
]);

const WEEK_OF_THE_YEAR: Kind = Whole(&[AtLeast(1.0), AtMost(52.0)]);

pub const ORDERS_VARY: Kind = Fields(&[
    Field("season_percent", Needed, PERCENT_UP_TO_90),
    Field("week_percent", Needed, PERCENT_UP_TO_90),
    Field("model_times", Needed, Number(&[AtLeast(1.0), AtMost(10.0)])),
    Field("slow_wishes", OrNull, SLOW_WISHES),
    Field("where_from", Needed, Named(1, &Name)),
]);

const ONCE_IN_WEEKS: Field = Field("once_in_weeks", Needed, COUNT);
const SIZE: Kind = Whole(&[AtLeast(-90.0), AtMost(500.0)]);
const PERCENT_FROM_TO: Kind = Fields(&[
    ONCE_IN_WEEKS,
    Field("from_percent", Needed, SIZE),
    Field("to_percent", Needed, SIZE),
]);
const DAYS_FROM_TO: Kind = Fields(&[
    ONCE_IN_WEEKS,
    Field("from_days", Needed, COUNT),
    Field("to_days", Needed, COUNT),
]);

pub const SURPRISES: Kind = Fields(&[
    Field("demand_jumps", Needed, PERCENT_FROM_TO),
    Field("part_prices", Needed, PERCENT_FROM_TO),
    Field("wage_rises", Needed, PERCENT_FROM_TO),
    Field("large_orders", Needed, DAYS_FROM_TO),
    Field("orders_watched_weeks", Needed, COUNT),
    Field("taken_for_chance_percent", Needed, PERCENT),
    Field("where_from", Needed, Named(1, &Name)),
]);

pub const SEASONAL_PEOPLE: Kind = Fields(&[
    Field("people", Needed, List(1, &Name)),
    Field("wage_an_hour", Needed, AMOUNT),
    Field("where_from", Needed, Named(1, &Name)),
]);

pub const LEARNED_SPEEDS: Kind = Fields(&[
    Field("usual_jobs_at_the_start", Needed, COUNT),
    Field("jobs_that_count", Needed, COUNT),
    Field("where_from", Needed, Named(1, &Name)),
]);

pub const ILLNESS: Kind = Fields(&[
    Field("days_a_year", Needed, Number(&[Above(0.0), AtMost(100.0)])),
    Field("working_days", Needed, FROM_TO),
    Field("where_from", Needed, Named(1, &Name)),
]);

pub const LESSONS: Kind = Fields(&[
    Field("lessons_needed", Needed, FEW),
    Field(
        "takes_percent_longer",
        Needed,
        Whole(&[AtLeast(0.0), AtMost(1000.0)]),
    ),
    Field("first_speed", Needed, Number(&[AtLeast(0.01), AtMost(1.0)])),
    Field("jobs_to_usual_speed", Needed, COUNT),
    Field("where_from", Needed, Named(1, &Name)),
]);

const PATIENCE: Kind = Fields(&[
    Field("weeks", Needed, Whole(&[AtLeast(0.0), AtMost(520.0)])),
    Field("weeks_between_looks", Needed, COUNT),
    Field("many_leave", Needed, COUNT),
    Field("within_weeks", Needed, COUNT),
    Field(
        "weeks_of_wages_if_many",
        Needed,
        Whole(&[AtLeast(0.0), AtMost(104.0)]),
    ),
]);

pub const HIRING: Kind = Fields(&[
    Field("cost_to_hire", Needed, AMOUNT),
    Field("weeks_until_start", Needed, COUNT),
    Field("other_steps", Needed, Whole(&[AtLeast(0.0), AtMost(100.0)])),
    Field(
        "weeks_of_wages_to_leave",
        Needed,
        Whole(&[AtLeast(0.0), AtMost(104.0)]),
    ),
    Field("patience", OrNull, PATIENCE),
    Field("where_from", Needed, Named(1, &Name)),
]);

/// See `Kind::limits`.
pub type PlaceAndLimit = (Vec<&'static str>, &'static str, f64);

impl Kind {
    /// Says what is wrong with this value, which stands at `place`.
    pub fn check(&self, value: &Value, place: &str, found: &mut Found) {
        let inside = |name: &str| match place {
            "" => name.to_string(),
            _ => format!("{place}.{name}"),
        };
        match (self, value) {
            (YesOrNo, Value::YesOrNo(_)) | (Text, Value::Text(_)) => {}
            (Name, Value::Text(name)) => check_name(name, place, found),
            (Clock, Value::Text(clock)) if minute_of_day(clock).is_some() => {}
            (Whole(limits), Value::Number(number)) if is_whole(*number) => {
                check_limits(limits, *number, place, found);
            }
            (Number(limits), Value::Number(number)) if number.is_finite() => {
                check_limits(limits, *number, place, found);
            }
            (List(at_least, kind), Value::List(values)) => {
                check_length(values.len(), *at_least, place, found);
                for (n, value) in values.iter().enumerate() {
                    kind.check(value, &inside(&n.to_string()), found);
                }
            }
            (Named(at_least, kind), Value::Entries(entries)) => {
                check_length(entries.len(), *at_least, place, found);
                found.duplicates(place, &value.names());
                for (name, value) in entries {
                    check_name(name, &inside(name), found);
                    kind.check(value, &inside(name), found);
                }
            }
            (Fields(fields), Value::Entries(entries)) => {
                for Field(name, presence, kind) in *fields {
                    let place = inside(name);
                    let is_written = entries.iter().any(|(written, _)| written == name);
                    match (presence, value.at(name)) {
                        (OrNull, Value::Nothing) => {}
                        (_, value) if is_written => kind.check(value, &place, found),
                        (Needed, _) => {
                            say!(found, "{place}" => "is missing");
                            found.is_unreadable = true;
                        }
                        _ => {}
                    }
                }
                let known = self.names();
                for name in value.names().iter().filter(|name| !known.contains(name)) {
                    let (place, known) = (inside(name), known.join(", "));
                    say!(found, "{place}" => "unknown entry (known: {known})");
                }
            }
            _ => {
                let what = self.what_it_must_be();
                say!(found, "{place}" => "must be {what}");
                found.is_unreadable = true;
            }
        }
    }

    fn what_it_must_be(&self) -> &'static str {
        match self {
            YesOrNo => "true or false",
            Name | Text => "a text",
            Clock => "a time like 08:30, or 24:00 for midnight at closing",
            Whole(_) => "a whole number",
            Number(_) => "a number",
            List(..) => "a list: [ ... ]",
            Named(..) | Fields(_) => "entries with a name: { ... }",
        }
    }

    /// Of the entries that it always or sometimes has.
    pub fn names(&self) -> Vec<&'static str> {
        match self {
            Fields(fields) => fields.iter().map(|Field(name, ..)| *name).collect(),
            _ => Vec::new(),
        }
    }

    /// All the limits, for the schema that an editor reads: where, the word of JSON Schema for it, and
    /// the number. In `where`, `*` is each one of a list, or of names that the writer chooses.
    pub fn limits(&self, place: &[&'static str]) -> Vec<PlaceAndLimit> {
        let inside = |name, kind: &Kind| kind.limits(&[place, &[name]].concat());
        let here = |word, number| (place.to_vec(), word, number);
        match self {
            Whole(limits) | Number(limits) => {
                let words = limits.iter().filter_map(Limit::in_a_schema);
                words.map(|(word, number)| here(word, number)).collect()
            }
            List(0, kind) | Named(0, kind) => inside("*", kind),
            List(n, kind) => [vec![here("minItems", *n as f64)], inside("*", kind)].concat(),
            Named(n, kind) => [vec![here("minProperties", *n as f64)], inside("*", kind)].concat(),
            Fields(fields) => {
                let of_each = fields.iter().map(|Field(name, _, kind)| inside(name, kind));
                of_each.flatten().collect()
            }
            YesOrNo | Name | Text | Clock => Vec::new(),
        }
    }
}

impl Limit {
    fn in_a_schema(&self) -> Option<(&'static str, f64)> {
        match self {
            Above(limit) => Some(("exclusiveMinimum", *limit)),
            AtLeast(limit) => Some(("minimum", *limit)),
            Below(limit) => Some(("exclusiveMaximum", *limit)),
            AtMost(limit) => Some(("maximum", *limit)),
            WholeCents => None, // it has a word for that, but editors count 4.8 / 0.01 wrong
        }
    }
}

fn check_limits(limits: &[Limit], number: f64, place: &str, found: &mut Found) {
    for limit in limits {
        match limit {
            Above(n) if number <= *n => say!(found, "{place}" => "must be greater than {n}"),
            AtLeast(n) if number < *n => say!(found, "{place}" => "must be at least {n}"),
            Below(n) if number >= *n => say!(found, "{place}" => "must be less than {n}"),
            AtMost(n) if number > *n => say!(found, "{place}" => "must be at most {n}"),
            // 4.8 is the closest number to 480 cents, and 4.805 to none.
            WholeCents if (number * 100.0).round() / 100.0 != number => {
                say!(found, "{place}" => "must be a whole number of cents");
            }
            _ => {}
        }
    }
}

fn check_length(there: usize, at_least: usize, place: &str, found: &mut Found) {
    if there < at_least {
        say!(found, "{place}" => "needs {at_least} or more, and has {there}");
        found.is_unreadable = true;
    }
}

fn check_name(name: &str, place: &str, found: &mut Found) {
    if name.chars().all(|it| it.is_whitespace() || it.is_control()) {
        say!(found, "{place}" => "a name must not be blank");
        found.is_unreadable = true;
    } else if name.contains(char::REPLACEMENT_CHARACTER) {
        say!(found, "{place}" => "a name has a sign that is only half there");
        found.is_unreadable = true;
    }
}

/// 8.0 is one too: JavaScript doesn't know the difference to 8. Beyond the last one here, it counts wrong.
fn is_whole(number: f64) -> bool {
    number.fract() == 0.0 && number.abs() <= 9_007_199_254_740_991.0
}

/// The minutes from midnight to "08:30". `None` if that is no time of a day; 24:00 is one.
pub fn minute_of_day(clock: &str) -> Option<u64> {
    let digits = |text: &str| {
        let is_two = text.len() == 2 && text.bytes().all(|sign| sign.is_ascii_digit());
        is_two.then(|| text.parse().ok()).flatten()
    };
    let (hours, minutes) = clock.split_once(':')?;
    let (hours, minutes): (u64, u64) = (digits(hours)?, digits(minutes)?);
    let is_time = hours < 24 && minutes < 60 || (hours, minutes) == (24, 0);
    is_time.then_some(hours * 60 + minutes)
}
