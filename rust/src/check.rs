//! Whether a factory can work (D-068). `mistakes` is asked by Python for each file that it loads, and by
//! a web page for what a visitor has put together: both get the same sentences.
//!
//! `format.rs` says what each entry is, and its limits. Here are the rules about several entries: the step
//! of a machine must be one of the steps.
//!
//! **A new rule** is a function here that looks at the factory and says what is wrong, and its name in
//! `RULES`. Nothing else: Python and the page ask for all of them. The sentence is for the boss of a
//! factory, who may never have seen the file.

use crate::format::{self, FACTORY, Kind, MOST_BIKES_IN_AN_ORDER, minute_of_day};
use crate::map::{Drawing, FloorMap, WrongMap};
use crate::needs::{self, Material};
use crate::past_orders::with_commas;
use crate::value::Value;
use std::collections::BTreeSet;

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
    /// Something is missing, or is no number where one is needed. Then the rules can't look at it.
    pub is_unreadable: bool,
}

impl Found {
    pub fn add(&mut self, place: String, sentence: String) {
        self.mistakes.push(Mistake { place, sentence });
    }

    pub fn duplicates(&mut self, place: &str, names: &[&str]) {
        for (number, name) in names.iter().enumerate() {
            let before = names[..number].iter().filter(|other| *other == name);
            if before.count() == 1 {
                say!(self, "{place}" => "duplicate id '{name}'"); // once, however often it is there
            }
        }
    }
}

const RULES: [fn(&Value, &mut Found); 18] = [
    names_that_are_there_twice,
    unknown_steps,
    unknown_shifts,
    ends_before_it_starts,
    limits_that_change_nothing,
    bikes_that_cannot_be_built,
    repairs_without_mechanic,
    impossible_conversions,
    impossible_new_orders,
    wrong_map,
    wrong_money,
    wrong_stock,
    wrong_reputation,
    wrong_ups_and_downs,
    wrong_surprises,
    wrong_seasonal_people,
    unknown_sources_about_people,
    impossible_offers,
];

/// These work something out. For that, all the names must be known.
const LAST_RULES: [fn(&Value, &mut Found); 2] = [wrong_large_machines, too_small_a_warehouse];

/// The first thing without which nothing can be made of this file: something is missing in it, or is no
/// number where one is needed.
pub fn unreadable(factory: &Value) -> Option<Mistake> {
    let mut found = Found::default();
    FACTORY.check(factory, "", &mut found);
    let first = found.mistakes.into_iter().next();
    first.filter(|_| found.is_unreadable)
}

/// All that is wrong with a factory, as its file describes it. Empty if it can work.
pub fn mistakes(factory: &Value) -> Vec<Mistake> {
    let mut found = Found::default();
    FACTORY.check(factory, "", &mut found);
    if !found.is_unreadable {
        RULES.iter().for_each(|rule| rule(factory, &mut found));
    }
    if found.mistakes.is_empty() {
        LAST_RULES.iter().for_each(|rule| rule(factory, &mut found));
    }
    found.mistakes
}

fn names_that_are_there_twice(factory: &Value, found: &mut Found) {
    found.duplicates("steps", &factory.at("steps").texts());
    let machines = factory.at("machines").list().iter();
    let ids: Vec<&str> = machines.map(|machine| machine.at("id").text()).collect();
    found.duplicates("machines", &ids);
    for name in factory.at("mechanics").names() {
        if factory.at("workers").has(name) {
            say!(found, "mechanics.{name}" => "a worker is already called '{name}'");
        }
    }
}

/// The steps of a machine: its own one, then the others.
pub(crate) fn steps_of(machine: &Value) -> Vec<&str> {
    [vec![machine.at("step").text()], machine.at("also").texts()].concat()
}

fn unknown_steps(factory: &Value, found: &mut Found) {
    let steps = factory.at("steps").texts();
    let mut look_at = |place: String, step: &str| {
        if !steps.contains(&step) {
            say!(found, "{place}" => "unknown step '{step}'");
        }
    };
    let painted = factory.at("paint_change").at("step").text();
    look_at("paint_change.step".into(), painted);
    for step in factory.at("waiting_places_per_machine").names() {
        look_at(format!("waiting_places_per_machine.{step}"), step);
    }
    for (n, machine) in factory.at("machines").list().iter().enumerate() {
        look_at(format!("machines.{n}.step"), machine.at("step").text());
        for step in machine.at("also").texts() {
            look_at(format!("machines.{n}.also"), step);
        }
    }
    for (group, by_step) in [("models", "minutes"), ("workers", "speed")] {
        for (name, one) in factory.at(group).entries() {
            for step in one.at(by_step).names() {
                look_at(format!("{group}.{name}.{by_step}.{step}"), step);
            }
        }
    }
}

fn unknown_shifts(factory: &Value, found: &mut Found) {
    let shifts = factory.at("shifts").names();
    let known = shifts.join(", ");
    for group in ["workers", "mechanics"] {
        for (name, person) in factory.at(group).entries() {
            let shift = person.at("shift").text();
            if !shifts.contains(&shift) {
                say!(found, "{group}.{name}.shift" => "unknown shift '{shift}' (known: {known})");
            }
        }
    }
}

pub(crate) fn minute(clock: &Value) -> u64 {
    minute_of_day(clock.text()).unwrap_or(0) // `format.rs` has seen that it is a time
}

fn ends_before_it_starts(factory: &Value, found: &mut Found) {
    for (name, shift) in factory.at("shifts").entries() {
        let (start, end) = (shift.at("start"), shift.at("end"));
        if minute(end) <= minute(start) {
            let (start, end) = (start.text(), end.text());
            say!(found, "shifts.{name}" =>
                "ends at {end}, not after its start at {start} (a shift cannot go past midnight, \
                 written 24:00)");
        }
    }
    let mut look_at = |place: String, range: &Value| {
        let (shortest, longest) = (range.at("shortest").number(), range.at("longest").number());
        if longest < shortest {
            say!(found, "{place}" => "longest ({longest}) is below shortest ({shortest})");
        }
    };
    for (size, breakdown) in factory.at("breakdowns").entries() {
        for time in ["hands_on_minutes", "wait_for_part_hours"] {
            look_at(format!("breakdowns.{size}.{time}"), breakdown.at(time));
        }
    }
    look_at(
        "illness.working_days".into(),
        factory.at("illness").at("working_days"),
    );
    let due = factory.at("new_orders").at("due_after_working_days");
    for (kind, days) in due.entries() {
        look_at(format!("new_orders.due_after_working_days.{kind}"), days);
    }
}

fn limits_that_change_nothing(factory: &Value, found: &mut Found) {
    let steps = factory.at("steps").texts();
    let mut reached = Vec::new();
    for (_, model) in factory.at("models").entries() {
        let route = steps.iter().filter(|step| model.at("minutes").has(step));
        reached.extend(route.skip(1));
    }
    for step in factory.at("waiting_places_per_machine").names() {
        if steps.contains(&step) && !reached.contains(&&step) {
            say!(found, "waiting_places_per_machine.{step}" =>
                "no bike comes to '{step}' from another step, and an order waits on paper until \
                 its first job starts, so a limit would change nothing");
        }
    }
}

fn bikes_that_cannot_be_built(factory: &Value, found: &mut Found) {
    let machines = factory.at("machines").list();
    let workers = factory.at("workers").entries();
    for step in factory.at("steps").texts() {
        let models = factory.at("models").entries().iter();
        let with_step = models.filter(|(_, model)| model.at("minutes").has(step));
        let bikes: Vec<&str> = with_step.map(|(name, _)| &**name).collect();
        let who = match bikes.len() {
            0 => continue,
            few @ 1..=3 => format!(
                "{} need{}",
                bikes.join(", "),
                if few == 1 { "s" } else { "" }
            ),
            all if all == factory.at("models").entries().len() => "every bike needs".into(),
            many => format!("{many} kinds of bikes need"),
        };
        if !machines.iter().any(|it| steps_of(it).contains(&step)) {
            say!(found, "steps.{step}" => "no machine does {step}, and {who} it");
        }
        if !workers.iter().any(|(_, it)| it.at("speed").has(step)) {
            say!(found, "steps.{step}" => "no worker can do {step}, and {who} it");
        }
    }
}

fn repairs_without_mechanic(factory: &Value, found: &mut Found) {
    let mut breakdowns = factory.at("breakdowns").entries().iter();
    let happen = breakdowns.any(|(_, size)| size.at("average_per_day").number() > 0.0);
    if happen && factory.at("mechanics").names().is_empty() {
        say!(found, "mechanics" => "machines break down but there is no mechanic to repair them");
    }
}

fn impossible_conversions(factory: &Value, found: &mut Found) {
    let conversions = factory.at("conversions");
    let families = conversions.at("families").list().iter();
    let steps: Vec<&str> = families.flat_map(Value::texts).collect();
    found.duplicates("conversions.families", &steps);
    for step in &steps {
        if !factory.at("steps").texts().contains(step) {
            say!(found, "conversions.families" => "unknown step '{step}'");
        }
    }
    let painted = factory.at("paint_change").at("step").text();
    if steps.contains(&painted) {
        say!(found, "conversions.families" =>
            "a machine for '{painted}' can't become another one, nor another one that");
    }
    if conversions.at("allowed").is_yes() && factory.at("mechanics").names().is_empty() {
        say!(found, "mechanics" => "machines can be converted but there is no mechanic to do it");
    }
}

fn impossible_new_orders(factory: &Value, found: &mut Found) {
    let new = factory.at("new_orders");
    if !new.is_there() {
        return;
    }
    found.duplicates("new_orders.colours", &new.at("colours").texts());
    for size in new.at("orders_by_size").names() {
        let bikes = size.parse().unwrap_or(0);
        // Written in one way only: "01" would be the same size as "1".
        if !(1..=MOST_BIKES_IN_AN_ORDER).contains(&bikes) || bikes.to_string() != size {
            say!(found, "new_orders.orders_by_size.{size}" =>
                "an order is for a whole number of bikes, 1 to {MOST_BIKES_IN_AN_ORDER}");
        }
    }
    let starts = factory.at("shifts").entries().iter();
    let starts = starts.map(|(_, shift)| shift.at("start").text());
    // As texts they have the same order as the times: "08:00" is before "16:00".
    let (last, opens) = (new.at("last_arrival").text(), starts.min().unwrap_or(""));
    if last <= opens {
        say!(found, "new_orders.last_arrival" => "{last} is not after the opening at {opens}");
    }
}

fn wrong_map(factory: &Value, found: &mut Found) {
    if factory.at("bikes_may_wait_beside").is_yes() && !factory.at("carts").is_there() {
        say!(found, "bikes_may_wait_beside" => "a bike waits beside its machine for a cart, and there are none");
    }
    let map = factory.at("map");
    if !map.is_there() {
        if factory.at("carts").is_there() {
            say!(found, "carts" => "they need a map to drive on, and there is none");
        }
        return;
    }
    let steps = factory.at("steps").texts();
    let signs = map.at("signs").entries();
    let already_found = found.mistakes.len();
    for (sign, step) in signs {
        let step = step.text();
        if !(sign.len() == 1 && sign.chars().all(|it| it.is_ascii_uppercase())) {
            say!(found, "map.signs.{sign}" => "a sign is one letter from A to Z");
        }
        if !steps.contains(&step) {
            say!(found, "map.signs.{sign}" => "unknown step '{step}'");
        }
    }
    for step in &steps {
        let of_it = signs.iter().filter(|(_, other)| other.text() == *step);
        let has = of_it.count();
        if has != 1 {
            say!(found, "map.signs" => "step '{step}' needs one letter, and has {has}");
        }
    }
    // The drawing can't be read while a sign or the step of a machine is wrong.
    let (Some(drawing), true) = (drawing_of(factory), found.mistakes.len() == already_found) else {
        return;
    };
    for WrongMap { sign, sentence } in FloorMap::new(&drawing).err().unwrap_or_default() {
        match sign {
            Some(sign) => say!(found, "map.squares.{sign}" => "{sentence}"),
            None => say!(found, "map.squares" => "{sentence}"),
        }
    }
}

/// The map of the file, with the steps and the machines that must be on it. `None`: there is none, a step
/// has no letter, or a machine does an unknown step.
pub(crate) fn drawing_of(factory: &Value) -> Option<Drawing> {
    let (map, steps) = (factory.at("map"), factory.at("steps").texts());
    let signs = map.at("signs").entries();
    let letters = steps.iter().map(|step| {
        let (letter, _) = signs.iter().find(|(_, other)| other.text() == *step)?;
        Some((letter.clone(), step.to_string()))
    });
    let machines = factory.at("machines").list().iter();
    let machines = machines.map(|machine| {
        let step = machine.at("step").text();
        let place = steps.iter().position(|known| *known == step)?;
        Some((machine.at("id").text().to_string(), place))
    });
    let rows = map.at("squares").texts().into_iter();
    // With one space between two squares, however the file is written.
    let rows = rows.map(|row| row.split_whitespace().collect::<Vec<_>>().join(" "));
    Some(Drawing {
        rows: rows.collect(),
        metres_per_square: map.at("metres_per_square").whole(),
        steps: letters.collect::<Option<_>>()?,
        machines: machines.collect::<Option<_>>()?,
    })
}

fn wrong_money(factory: &Value, found: &mut Found) {
    let money = factory.at("money");
    if !money.is_there() {
        return;
    }
    for (field, group, what) in [
        ("bikes", "models", "model"),
        ("repair_parts", "breakdowns", "size of breakdown"),
    ] {
        let (given, needed) = (money.at(field), factory.at(group));
        for name in needed.names().iter().filter(|name| !given.has(name)) {
            say!(found, "money.{field}.{name}" => "is missing");
        }
        for name in given.names().iter().filter(|name| !needed.has(name)) {
            say!(found, "money.{field}.{name}" => "unknown {what}");
        }
    }
    let (said, numbers) = (money.at("where_from"), numbers_of(&format::MONEY));
    for name in numbers.iter().filter(|name| !said.has(name)) {
        say!(found, "money.where_from.{name}" =>
            "is missing. Say where it was found, or that it is invented");
    }
    for name in said.names().iter().filter(|name| !numbers.contains(name)) {
        say!(found, "money.where_from.{name}" => "unknown entry");
    }
    let change = factory.at("paint_change").at("minutes").number();
    if money.at("paint_for_a_colour_change").number() > 0.0 && change == 0.0 {
        say!(found, "money.paint_for_a_colour_change" =>
            "must be 0, because paint_change.minutes is 0: then nobody can see in a run that the \
             colour was changed, and nothing would be paid");
    }
}

/// The entries that `where_from` must say something about.
fn numbers_of(part: &Kind) -> Vec<&'static str> {
    let mut names = part.names();
    // `slow_wishes` is a rule of its own, with its own `where_from`.
    names.retain(|name| !["currency", "where_from", "slow_wishes"].contains(name));
    names
}

fn unknown_sources(place: &str, part: &Value, format: &Kind, found: &mut Found) {
    let (mut said, mut numbers) = (part.at("where_from").names(), numbers_of(format));
    // The rules of patience may be left out (D-081).
    numbers.retain(|name| *name != "patience" || part.at("patience").is_there());
    let needed = numbers.join(", ");
    said.sort();
    numbers.sort();
    if said != numbers {
        say!(found, "{place}.where_from" => "needs one entry for each of {needed}");
    }
}

fn wrong_stock(factory: &Value, found: &mut Found) {
    let (stock, money) = (factory.at("stock"), factory.at("money"));
    if !stock.is_there() {
        return;
    }
    let is_paid = |model: &str| money.at("bikes").at(model).at("materials").number() > 0.0;
    let mut have_material = Vec::new();
    for (name, material) in stock.at("materials").entries() {
        let users = needs::models_that_need(factory, material);
        let step = material.at("step").text();
        if !factory.at("steps").texts().contains(&step) {
            say!(found, "stock.materials.{name}.step" => "unknown step '{step}'");
        }
        for model in material.at("only_for").texts() {
            if !users.contains(&model) {
                say!(found, "stock.materials.{name}.only_for" =>
                    "unknown model '{model}', or one that skips the step");
            }
        }
        if money.is_there() && !users.iter().any(|model| is_paid(model)) {
            say!(found, "stock.materials.{name}" => "no bike pays for it, because none needs it");
        }
        if material.at("express_days").number() >= material.at("normal_days").number() {
            say!(found, "stock.materials.{name}.express_days" => "must be less than normal_days");
        }
        if material.at("one_for_each_colour").is_yes() && !factory.has("new_orders") {
            say!(found, "stock.materials.{name}.one_for_each_colour" =>
                "needs the colours of `new_orders`");
        }
        have_material.extend(users);
    }
    one_kind_of_each_part(factory, found);
    if !money.is_there() {
        say!(found, "stock" => "needs `money`, which says what the materials of a bike cost");
    }
    for model in factory.at("models").names() {
        if is_paid(model) && !have_material.contains(&model) {
            say!(found, "stock.materials" =>
                "'{model}' needs none of them, but its materials cost something");
        }
    }
    unknown_sources("stock", stock, &format::STOCK, found);
}

/// Materials with the same `kind_of` are kinds of one part, and a bike takes exactly one of them (D-080).
/// With none it would be built without its wheels, with two it would take both.
fn one_kind_of_each_part(factory: &Value, found: &mut Found) {
    let materials = factory.at("stock").at("materials").entries();
    let part_of = |material: &Value| material.at("kind_of").text().to_string();
    let parts: BTreeSet<String> = materials.iter().map(|(_, it)| part_of(it)).collect();
    for part in parts.iter().filter(|part| !part.is_empty()) {
        let kinds = materials.iter().filter(|(_, it)| part_of(it) == *part);
        for (model, about) in factory.at("models").entries() {
            let steps = about.at("minutes");
            if !kinds.clone().any(|(_, it)| steps.has(it.at("step").text())) {
                continue; // no step for this part, like the gears of a bike without any
            }
            let takes = (kinds.clone())
                .filter(|(_, it)| needs::models_that_need(factory, it).contains(&&**model));
            let takes: Vec<&str> = takes.map(|(name, _)| &**name).collect();
            if takes.is_empty() {
                say!(found, "stock.materials" => "'{model}' needs a kind of {part}, but none is for it");
            } else if takes.len() > 1 {
                let both = takes.join(" and ");
                say!(found, "stock.materials" => "'{model}' takes one kind of {part}, not {both}");
            }
        }
    }
}

fn wrong_reputation(factory: &Value, found: &mut Found) {
    let reputation = factory.at("reputation");
    if reputation.is_there() {
        unknown_sources("reputation", reputation, &format::REPUTATION, found);
        if !factory.has("money") {
            let what = "what a customer who stays away costs";
            say!(found, "reputation" => "needs `money`, which says {what}");
        }
    }
}

fn wrong_ups_and_downs(factory: &Value, found: &mut Found) {
    let vary = factory.at("orders_vary");
    if vary.is_there() {
        unknown_sources("orders_vary", vary, &format::ORDERS_VARY, found);
        if !factory.has("new_orders") {
            say!(found, "orders_vary" => "needs `new_orders`, which says what the orders are like");
        }
    }
    let slow = vary.at("slow_wishes");
    if slow.is_there() {
        let place = "orders_vary.slow_wishes";
        unknown_sources(place, slow, &format::SLOW_WISHES, found);
        let models = factory.at("models").names();
        for model in slow.at("times_of_the_year").names() {
            if !models.contains(&model) {
                say!(found, "orders_vary.slow_wishes.times_of_the_year.{model}" =>
                    "there is no such model");
            }
        }
    }
}

fn wrong_surprises(factory: &Value, found: &mut Found) {
    let surprises = factory.at("surprises");
    if !surprises.is_there() {
        return;
    }
    unknown_sources("surprises", surprises, &format::SURPRISES, found);
    if !(factory.has("new_orders") && factory.has("stock")) {
        say!(found, "surprises" => "needs `new_orders` and `stock`: orders and parts can change");
    }
    let from_to = [
        ("demand_jumps", "percent"),
        ("part_prices", "percent"),
        ("wage_rises", "percent"),
        ("large_orders", "days"),
    ];
    for (kind, what) in from_to {
        let its = surprises.at(kind);
        let from = its.at(&format!("from_{what}")).number();
        if from > its.at(&format!("to_{what}")).number() {
            say!(found, "surprises.{kind}.to_{what}" => "must not be less than from_{what}");
        }
        if kind == "wage_rises" && from < 0.0 {
            say!(found, "surprises.wage_rises.from_percent" => "must not be below 0: wages never fall");
        }
    }
}

fn unknown_sources_about_people(factory: &Value, found: &mut Found) {
    let rules = [
        ("learned_speeds", &format::LEARNED_SPEEDS),
        ("illness", &format::ILLNESS),
        ("lessons", &format::LESSONS),
        ("hiring", &format::HIRING),
    ];
    for (name, format) in rules {
        if factory.at(name).is_there() {
            unknown_sources(name, factory.at(name), format, found);
        }
    }
    if factory.at("hiring").is_there() {
        if !factory.has("money") {
            say!(found, "hiring" => "needs `money`, because hiring is paid with it");
        }
        if !factory.has("lessons") {
            say!(found, "hiring" => "needs `lessons`, which say how slow somebody new is");
        }
    }
}

/// In a week when none of them comes, somebody of each shift must still know each step.
fn wrong_seasonal_people(factory: &Value, found: &mut Found) {
    let seasonal = factory.at("seasonal_people");
    if !seasonal.is_there() {
        return;
    }
    unknown_sources("seasonal_people", seasonal, &format::SEASONAL_PEOPLE, found);
    if !factory.has("money") {
        say!(found, "seasonal_people" => "needs `money`, or nobody can say what a run costs");
    }
    let (names, workers) = (seasonal.at("people").texts(), factory.at("workers"));
    found.duplicates("seasonal_people.people", &names);
    for name in names.iter().filter(|name| !workers.has(name)) {
        say!(found, "seasonal_people.people" => "no worker is called '{name}'");
    }
    for shift in factory.at("shifts").names() {
        let in_shift = workers.entries().iter();
        let in_shift = in_shift.filter(|(_, it)| it.at("shift").text() == shift);
        let in_shift: Vec<_> = in_shift.collect();
        for step in factory.at("steps").texts() {
            let mut who = in_shift.iter().filter(|(_, it)| it.at("speed").has(step));
            let knows_it = who.clone().next().is_some();
            if knows_it && who.all(|(name, _)| names.contains(&&**name)) {
                say!(found, "seasonal_people.people" =>
                    "only seasonal people can do '{step}' in the shift '{shift}', so nobody could \
                     in a week when none of them comes");
            }
        }
    }
}

/// Of machines to buy. Whether people can work at a large one: `wrong_large_machines`.
fn impossible_offers(factory: &Value, found: &mut Found) {
    let offers = factory.at("machines_to_buy").list();
    if !offers.is_empty() && !factory.has("money") {
        say!(found, "machines_to_buy" => "needs `money`, because a machine is paid with it");
    }
    let steps = factory.at("steps").texts();
    for (n, offer) in offers.iter().enumerate() {
        let id = offer.at("id").text();
        if offers[..n].iter().any(|other| other.at("id").text() == id) {
            say!(found, "machines_to_buy.{id}" => "two offers have this name");
        }
        for step in steps_of(offer).iter().filter(|step| !steps.contains(step)) {
            let known = steps.join(", ");
            say!(found, "machines_to_buy.{id}" => "unknown step '{step}' (known: {known})");
        }
        let (price, sold_for) = (offer.at("price").number(), offer.at("sold_for").number());
        if price < sold_for {
            say!(found, "machines_to_buy.{id}.sold_for" =>
                "one gets {sold_for} for it and it costs only {price}, so the factory could earn \
                 money by buying and selling it");
        }
    }
}

/// See `large.rs` for what these machines do. Those to buy must make sense in the same way.
fn wrong_large_machines(factory: &Value, found: &mut Found) {
    let steps = factory.at("steps").texts();
    let place_of = |step: &str| steps.iter().position(|known| *known == step);
    let painted = factory.at("paint_change").at("step").text();
    let lists = ["machines", "machines_to_buy"].into_iter();
    let machines = lists.flat_map(|list| factory.at(list).list().iter().map(move |it| (list, it)));
    for (list, machine) in machines {
        if is_ordinary(machine) {
            continue;
        }
        let id = machine.at("id").text();
        let (own, also) = (machine.at("step").text(), machine.at("also").texts());
        for (n, step) in also.iter().enumerate() {
            if *step == own || also[..n].contains(step) {
                say!(found, "{list}.{id}.also" => "it does '{step}' already");
            }
        }
        let mut all = steps_of(machine);
        all.sort_by_key(|step| place_of(step)); // in production order
        all.dedup();
        let (first, last) = (all[0], all[all.len() - 1]);
        let in_one_go = machine.at("in_one_go").is_yes();
        if in_one_go {
            if also.is_empty() {
                say!(found, "{list}.{id}.in_one_go" =>
                    "needs `also`, the other steps that it does");
            }
            if first != own {
                say!(found, "{list}.{id}.step" =>
                    "must be '{first}', the first one that it does in one go");
            }
            // A bike could not have what comes between them.
            let from_first = steps.iter().skip_while(|step| **step != first);
            let mut between = from_first.take_while(|step| **step != last);
            if let Some(step) = between.find(|step| !all.contains(step)) {
                let names = quoted(&all);
                say!(found, "{list}.{id}.in_one_go" =>
                    "{names} don't follow each other, '{step}' comes between them");
            }
        }
        if machine.has("colour_change_minutes") && !all.contains(&painted) {
            say!(found, "{list}.{id}.colour_change_minutes" => "it doesn't do '{painted}'");
        }
        // In one go everybody must know all of it, and else whoever is there for that step.
        let people = machine.at("people").whole().max(1); // 1 if the file doesn't say
        for job in all.chunks(if in_one_go { all.len() } else { 1 }) {
            let most = most_people_who_know(factory, job);
            if most < people {
                let names = quoted(job);
                let who = if factory.has("seasonal_people") {
                    " without the seasonal people"
                } else {
                    ""
                };
                say!(found, "{list}.{id}.people" =>
                    "a job needs {people} who know {names}, and never more than {most} are there \
                     at the same time{who}");
            }
        }
    }
}

/// It does 1 step for 1 bike with 1 person, in the minutes of the bike.
pub(crate) fn is_ordinary(machine: &Value) -> bool {
    steps_of(machine).len() == 1 && !is_large(machine)
}

/// How long a job takes there is not only a matter of the bike and of one person.
pub(crate) fn is_large(machine: &Value) -> bool {
    let is_more_than_1 = |entry: &str| machine.at(entry).number() > 1.0;
    is_more_than_1("bikes")
        || is_more_than_1("people")
        || machine.at("in_one_go").is_yes()
        || machine.has("minutes")
        || machine.has("colour_change_minutes")
}

/// `'Cut' and 'Weld'`
fn quoted(names: &[&str]) -> String {
    let names: Vec<String> = names.iter().map(|name| format!("'{name}'")).collect();
    names.join(" and ")
}

/// How many workers who know all these steps are there together, at the best moment of a day in a week
/// without any seasonal people.
fn most_people_who_know(factory: &Value, steps: &[&str]) -> u64 {
    let seasonal = factory.at("seasonal_people").at("people").texts();
    let workers = factory.at("workers").entries().iter();
    let workers = workers.filter(|(name, _)| !seasonal.contains(&&**name));
    let who_know = workers.filter(|(_, it)| steps.iter().all(|step| it.at("speed").has(step)));
    let hours = who_know.map(|(_, it)| {
        let shift = factory.at("shifts").at(it.at("shift").text());
        minute(shift.at("start"))..minute(shift.at("end"))
    });
    let hours: Vec<_> = hours.collect();
    // The best moment is one when somebody comes.
    let there_at = |minute| hours.iter().filter(|hours| hours.contains(minute)).count();
    let most = hours.iter().map(|hours| there_at(&hours.start)).max();
    most.unwrap_or(0) as u64
}

/// Then the last material would never be bought, and no bike that needs it be built. The sentence is for a
/// boss who knows the bikes a day and the size of the warehouse, and it names a size that is enough.
fn too_small_a_warehouse(factory: &Value, found: &mut Found) {
    let stock = factory.at("stock");
    if !stock.is_there() {
        return;
    }
    let materials = needs::materials(factory);
    for (name, n) in stock.at("materials").names().iter().zip(0..) {
        let mut its_kinds = materials.iter().filter(|kind| kind.place_in_file == n);
        if its_kinds.any(|kind| kind.numbers.place.1 == 0) {
            say!(found, "stock.materials.{name}.share_of_the_price" =>
                "so little beside the others that it costs less than a cent");
            return;
        }
    }
    let full = materials.iter().map(|Material { numbers, .. }| {
        let (a_day, days) = (numbers.used_on_a_usual_day, numbers.buy_for_days);
        numbers.cm3(a_day.saturating_mul(days))
    });
    let full: u64 = full.sum();
    let warehouse = stock.at("warehouse_m3").number();
    if needs::cm3(warehouse) < full {
        let bikes = with_commas(factory.at("bikes_per_day").whole());
        let m3 = with_commas(full.div_ceil(1_000_000)); // 1 m³ is a million cm³
        say!(found, "stock.warehouse_m3" =>
            "{bikes} bikes a day need a warehouse of at least {m3} m³");
    }
}
