//! Is it still the same factory, does the AI still see the same facts, and are the runs still the same?
//! A fingerprint answers that: a short text, and another one as soon as anything has changed. Every file of
//! something trained has some, and what they don't fit is refused.

use crate::facts::{self, FactNumbers};
use crate::luck::number_of;
use crate::made_up::{Kind, LuckNumbers, MadeUpRun, Pool, WEEKS, WORKING_DAYS};
use crate::numbers;
use crate::published;
use crate::value::{Value, entries};

/// How they are called in a file.
pub const FACTORY: &str = "factory_fingerprint";
pub const FACTS: &str = "facts_fingerprint";
pub const RUNS: &str = "runs_fingerprint";

/// Of all that the simulator gets of this factory, because that is all that can change a choice. So a price
/// counts, but not where it is from, nor that of something that the factory can't do. Nor do the machines
/// that could be bought: no method buys one (D-059).
pub fn of_factory(file: &Value) -> String {
    let luck = file.has("new_orders").then(|| numbers::of_luck(file));
    of(&entries! { "factory": numbers::of_factory(file), "luck": luck })
}

/// Of the names, groups, scales and limits that whoever learns with so many kinds of choices gets to see. A
/// fact that gets another meaning needs another name: that can't be seen from here.
pub fn of_facts(kinds_of_choices: usize) -> String {
    of_these_facts((0..=kinds_of_choices).flat_map(facts::of_kind))
}

fn of_these_facts(facts: impl Iterator<Item = FactNumbers>) -> String {
    let list = |(name, group, divided_by, lowest, highest): FactNumbers| -> Value {
        let numbers = [divided_by, lowest, highest].map(Value::from);
        [vec![name.into(), group.into()], numbers.to_vec()]
            .concat()
            .into()
    };
    of(&facts.map(list).collect::<Vec<_>>().into())
}

/// Whether the program still shows the facts with this fingerprint, in this factory or in another.
pub fn are_todays_facts(fingerprint: &str) -> bool {
    let mut today = (0..=facts::KINDS_OF_CHOICES).map(of_facts);
    fingerprint == published::FACTS_FINGERPRINT || today.any(|known| known == fingerprint)
}

/// Of what is drawn for one run. So it changes by itself when a number of a pool becomes another run.
pub fn of_runs(luck: &LuckNumbers, has_reputation: bool) -> Result<String, String> {
    let days = WEEKS * WORKING_DAYS;
    let run = MadeUpRun::new(luck, Pool::Tuning, 1, Kind::Normal, days, true)?;
    let orders = run.orders.iter().map(|order| {
        let each = &order.each;
        entries! {
            "quantity": order.quantity,
            "model": each.model,
            "release": each.release,
            "deadline": each.deadline,
            "colour": each.colour,
            "rush": each.rush,
            "needs_reputation": has_reputation.then_some(order.needs_reputation), // else nobody asks
        }
    });
    let whole = |numbers: &Vec<u64>| -> Value {
        let numbers = numbers.iter().map(|&number| number.into());
        numbers.collect::<Vec<Value>>().into()
    };
    let breakdowns = run.breakdowns.iter().map(|one| {
        entries! {
            "minute": one.minute,
            "machine": one.machine,
            "size": one.size,
            "hands_on_minutes": one.hands_on_minutes,
            "wait_for_part_minutes": one.wait_for_part_minutes,
        }
    });
    let illnesses = run.illnesses.iter().map(|one| {
        entries! { "worker": one.worker, "first_day": one.first_day, "days": one.days }
    });
    Ok(of(&entries! {
        "season": run.season,
        "orders": orders.collect::<Vec<_>>(),
        "percents": run.percents.iter().map(whole).collect::<Vec<_>>(),
        "breakdowns": breakdowns.collect::<Vec<_>>(),
        "illnesses": illnesses.collect::<Vec<_>>(),
    }))
}

fn of(value: &Value) -> String {
    format!("{:016x}", number_of(&spelled(value)))
}

/// Everything in it as one text, the same in Python and in a browser. They can have the entries in another
/// order, so here they are in that of the alphabet.
fn spelled(value: &Value) -> String {
    let listed = |all: Vec<String>| all.join(",");
    match value {
        Value::Nothing => "nothing".into(),
        Value::YesOrNo(yes) => yes.to_string(),
        Value::Number(number) => number.to_string(),
        // With its length, so that nothing in it can be taken for the end of it.
        Value::Text(text) => format!("{}:{text}", text.len()),
        Value::List(values) => format!("[{}]", listed(values.iter().map(spelled).collect())),
        Value::Entries(entries) => {
            let entry = |(name, value): &(String, Value)| format!("{name}={}", spelled(value));
            let mut all: Vec<String> = entries.iter().map(entry).collect();
            all.sort_unstable();
            format!("{{{}}}", listed(all))
        }
    }
}

#[cfg(test)]
mod tests {
    use super::{are_todays_facts, of_facts, of_these_facts};
    use crate::facts;

    #[test]
    fn whoever_learned_from_a_fact_with_another_name_scale_or_limit_is_found_out() {
        assert!((0..=facts::KINDS_OF_CHOICES).all(|kinds| are_todays_facts(&of_facts(kinds))));
        let with = |change: fn(&mut facts::FactNumbers)| {
            let mut then = facts::of_kind(0);
            change(&mut then[1]);
            of_these_facts(then.into_iter())
        };
        assert!(are_todays_facts(&with(|_| ())));
        assert!(!are_todays_facts(&with(|fact| fact.0 = "the weather")));
        assert!(!are_todays_facts(&with(|fact| fact.2 += 0.5)));
        assert!(!are_todays_facts(&with(|fact| fact.3 -= 0.5)));
        assert!(!are_todays_facts(&with(|fact| fact.4 += 0.5)));
    }
}
