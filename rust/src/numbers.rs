//! From the names of a factory file to the numbers of the simulator (D-068): "Ana" becomes worker 0, an
//! hour 60 minutes, a dollar 100 cents. Python and a web page ask this same code, so a factory plays the
//! same in both.
//!
//! The answers have the names of the structs that are made of them, `FactoryNumbers` and `LuckNumbers`. The
//! website draws from them too, and keeps those of its own factory in a file. The factory may still be
//! unfinished, without a machine for some step: a page shows it while somebody puts it together. But
//! `format.rs` must have been able to read it.

use crate::changes;
use crate::check::{Mistake, drawing_of, is_ordinary, minute, steps_of, unreadable};
use crate::format::minute_of_day;
use crate::hiring;
use crate::map::Drawing;
use crate::needs::{self, cm3};
use crate::orders;
use crate::value::{Value, entries};

const WORKING_DAYS: [&str; 5] = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"];

/// What the simulator needs: `FactoryNumbers`. An entry that says nothing is left out.
pub fn of_factory(file: &Value) -> Value {
    let steps = file.at("steps").texts();
    let place_of = |step: &Value| steps.iter().position(|known| *known == step.text());
    let places_of = |some: &Value| list(some.list(), place_of);
    let of_each_step = |by_step: &Value| list(&steps, |step| by_step.at(step).clone());
    let shift_of = |person: &Value| {
        let shift = file.at("shifts").at(person.at("shift").text());
        let since_opening = |clock| minute(shift.at(clock)).saturating_sub(opens(file));
        entries! { "start": since_opening("start"), "end": since_opening("end") }
    };
    let worker = |person: &Value| {
        entries! { "shift": shift_of(person), "speeds": of_each_step(person.at("speed")) }
    };
    let (models, people) = (file.at("models").entries(), file.at("workers").entries());
    let (machines, paint) = (file.at("machines").list(), file.at("paint_change"));
    let money = file.at("money");
    let mut numbers = entries! {
        "machine_steps": list(machines, |machine| place_of(machine.at("step"))),
        "base_minutes": list(models, |(_, model)| of_each_step(model.at("minutes"))),
        "workers": list(people, |(_, person)| worker(person)),
        "places": list(&steps, |step| waiting_places(file, step)),
        "carts": carts(file),
        "mechanics": list(file.at("mechanics").entries(), |(_, person)| shift_of(person)),
        "open_minutes": orders::open_minutes(opens(file)),
        "paint_step": place_of(paint.at("step")),
        "paint_change_minutes": paint.at("minutes").whole(),
        "score": file.at("score").clone(),
        "usual_work": list(&steps, |step| usual_work(file, step)),
        "conversions": if_allowed(file, "conversions").map(|rules| entries! {
            "families": list(rules.at("families").list(), places_of),
            "minutes": rules.at("minutes").whole(),
            "missed_after_minutes": rules.at("missed_after_hours").whole() * 60,
        }),
        "money": in_cents(file),
    };
    let express_parts = if_allowed(file, "express_parts").map(|rules| {
        entries! {
            "minutes": rules.at("there_after_hours").whole() * 60,
            "price": cents(money.at("express_part")),
        }
    });
    let stays = if_allowed(file, "mechanic_stays").map(|rules| {
        entries! {
            "at_most_minutes": rules.at("at_most_hours").whole() * 60,
            "price_of_an_hour": cents(money.at("hour_of_a_mechanic_who_stays")),
        }
    });
    let called_in = if_allowed(file, "mechanic_called_in").map(|rules| {
        entries! {
            "minutes": rules.at("there_after_minutes").whole(),
            "paid_at_least_minutes": rules.at("paid_at_least_hours").whole() * 60,
            "price_of_an_hour": cents(money.at("hour_of_a_mechanic_called_in")),
            "rest_minutes": rules.at("hours_of_rest").whole() * 60,
        }
    });
    let large = machines.iter().enumerate();
    let large = large.filter(|(_, machine)| !is_ordinary(machine));
    let large = large.map(|(place, machine)| {
        entries! {
            "machine": place,
            "also": places_of(machine.at("also")),
            "in_one_go": machine.at("in_one_go").is_yes(),
            "bikes": or_1(machine.at("bikes")),
            "people": or_1(machine.at("people")),
            "minutes": machine.at("minutes").clone(),
            "paint_change_minutes": machine.at("colour_change_minutes").clone(),
        }
    });
    let large: Vec<Value> = large.collect();
    let may_wait = file.at("people_may_wait").is_yes();
    let beside = file.at("bikes_may_wait_beside").is_yes();
    let reputation = Some(file.at("reputation")).filter(|rules| rules.is_there());
    let reputation = reputation.map(|rules| {
        entries! {
            "starts_at": rules.at("starts_at").number(),
            "falls_if_all_are_late": rules.at("falls_if_all_are_late").number(),
            "rises_if_none_is_late": rules.at("rises_if_none_is_late").number(),
            "bikes_per_day": file.at("bikes_per_day").whole(),
        }
    });
    let seasonal = Some(file.at("seasonal_people")).filter(|rules| rules.is_there());
    let seasonal = seasonal.map(|rules| {
        let names: Vec<&str> = people.iter().map(|(name, _)| &**name).collect();
        let place_of = |name: &&str| names.iter().position(|known| known == name);
        let shifts = file.at("shifts").names().into_iter();
        let shifts = shifts.filter_map(|shift| {
            let its_own = seasonal_people(file, shift);
            let first = file.at("workers").at(its_own.first()?); // `?`: this shift has none
            Some(entries! { "shift": shift_of(first), "people": list(&its_own, place_of) })
        });
        entries! {
            "price_of_an_hour": cents(rules.at("wage_an_hour")),
            "bikes_per_day": file.at("bikes_per_day").whole(),
            "shifts": shifts.collect::<Vec<_>>(),
        }
    });
    let learned = Some(file.at("learned_speeds")).filter(|rules| rules.is_there());
    let learned = learned.map(|rules| {
        entries! {
            "usual_jobs_at_the_start": rules.at("usual_jobs_at_the_start").whole(),
            "jobs_that_count": rules.at("jobs_that_count").whole(),
        }
    });
    let lessons = Some(file.at("lessons")).filter(|rules| rules.is_there());
    let lessons = lessons.map(|rules| {
        entries! {
            "lessons_needed": rules.at("lessons_needed").whole(),
            "percent_longer": rules.at("takes_percent_longer").whole(),
            "first_speed": rules.at("first_speed").number(),
            "jobs_to_usual_speed": rules.at("jobs_to_usual_speed").whole(),
        }
    });
    numbers.add_if_there("express_parts", express_parts);
    numbers.add_if_there("mechanic_stays", stays);
    numbers.add_if_there("mechanic_called_in", called_in);
    numbers.add_if_there("large_machines", Some(large).filter(|all| !all.is_empty()));
    numbers.add_if_there("people_may_wait", may_wait.then_some(true));
    numbers.add_if_there("bikes_may_wait_beside", beside.then_some(true));
    numbers.add_if_there("seasonal", seasonal);
    numbers.add_if_there("learned_speeds", learned);
    numbers.add_if_there("lessons", lessons);
    numbers.add_if_there("stock", stock(file));
    numbers.add_if_there("reputation", reputation);
    numbers
}

/// `SurpriseNumbers`, with the names that the sentences about them need.
fn surprises(file: &Value) -> Option<Value> {
    let rules = Some(file.at("surprises")).filter(|rules| rules.is_there())?;
    let sometimes = |kind, what| {
        let its: &Value = rules.at(kind);
        let size = |end| its.at(&format!("{end}_{what}")).number();
        let size = |end| Value::Number(size(end)); // below 0 too
        let size: Vec<Value> = vec![size("from"), size("to")];
        entries! { "once_in_weeks": its.at("once_in_weeks").whole(), "size": size }
    };
    // All kinds of a part are one part, and so are all colours of a paint.
    let materials = file.at("stock").at("materials").entries();
    let mut parts: Vec<(&str, Vec<usize>)> = Vec::new();
    for (place, material) in needs::materials(file).iter().enumerate() {
        let (name, about) = &materials[material.place_in_file];
        let part = about.at("kind_of").text();
        let part: &str = if part.is_empty() { name } else { part };
        match parts.iter_mut().find(|(other, _)| *other == part) {
            Some((_, places)) => places.push(place),
            None => parts.push((part, vec![place])),
        }
    }
    Some(entries! {
        "demand_jumps": sometimes("demand_jumps", "percent"),
        "part_prices": sometimes("part_prices", "percent"),
        "wage_rises": sometimes("wage_rises", "percent"),
        "large_orders": sometimes("large_orders", "days"),
        "orders_watched_weeks": rules.at("orders_watched_weeks").whole(),
        "taken_for_chance_percent": rules.at("taken_for_chance_percent").whole(),
        "models": list(&file.at("models").names(), |&name| name.to_string()),
        "colours": list(&file.at("new_orders").at("colours").texts(), |&name| name.to_string()),
        "parts": list(&parts, |(name, places)| {
            let places: Vec<Value> = places.iter().map(|&place| place.into()).collect();
            vec![Value::from(name.to_string()), places.into()]
        }),
    })
}

/// `OrdersVary::slow_wishes`, with a model as its place in the file.
fn slow_wishes(file: &Value, slow: &Value) -> Value {
    let models = file.at("models").names();
    let times_of_the_year = slow.at("times_of_the_year").entries();
    let times_of_the_year = list(times_of_the_year, |(name, its)| {
        let model = models.iter().position(|model| model == name);
        let its: Vec<Value> = vec![
            its.at("week").whole().into(),
            its.at("times").number().into(),
        ];
        vec![Value::from(model.unwrap_or(0)), its.into()]
    });
    entries! {
        "like_last_week_percent": slow.at("like_last_week_percent").whole(),
        "busiest_week_of_the_year": slow.at("busiest_week_of_the_year").whole(),
        "weeks_before_and_after": slow.at("weeks_before_and_after").whole(),
        "times_of_the_year": times_of_the_year,
    }
}

/// What it takes to make up runs: `LuckNumbers`. Only for a factory with `new_orders`.
pub fn of_luck(file: &Value) -> Value {
    let (new, vary) = (file.at("new_orders"), file.at("orders_vary"));
    let due = new.at("due_after_working_days");
    let wait = |kind| from_to(due.at(kind), 1.0);
    let last_arrival = minute(new.at("last_arrival")).saturating_sub(opens(file));
    // A browser puts the sizes in order, and Python keeps them as they stand in the file. The first one
    // is drawn first, so both must have the same.
    let sizes = new.at("orders_by_size").entries().iter();
    let mut sizes: Vec<(u64, u64)> = sizes
        .map(|(size, orders)| (size.parse().unwrap_or(1), orders.whole()))
        .collect();
    sizes.sort_unstable();
    let mut numbers = entries! {
        "models": file.at("models").entries().len(),
        "colours": new.at("colours").list().len(),
        "steps": file.at("steps").list().len(),
        "machines": file.at("machines").list().len(),
        "open_minutes": orders::open_minutes(opens(file)),
        "bikes_per_day": file.at("bikes_per_day").whole(),
        "orders_by_size": list(&sizes, |&(size, orders)| vec![size.into(), orders.into()]),
        "percent_on_monday_morning": new.at("percent_on_monday_morning").number(),
        "last_arrival": last_arrival,
        "rush_percent": new.at("rush_percent").number(),
        "due_after_working_days": entries! {
            "calm": wait("calm"),
            "normal": wait("normal"),
            "hard": wait("hard"),
            "rush": wait("rush"),
        },
        "step_time_variation_percent": file.at("step_time_variation_percent").number(),
        "breakdowns": list(file.at("breakdowns").entries(), |(_, size)| entries! {
            "average_per_day": size.at("average_per_day").number(),
            "hands_on_minutes": from_to(size.at("hands_on_minutes"), 1.0),
            "wait_for_part_minutes": from_to(size.at("wait_for_part_hours"), 60.0),
        }),
    };
    let vary = Some(vary).filter(|vary| vary.is_there()).map(|vary| {
        let mut numbers = entries! {
            "season_percent": vary.at("season_percent").whole(),
            "week_percent": vary.at("week_percent").whole(),
            "model_times": vary.at("model_times").number(),
        };
        let slow = Some(vary.at("slow_wishes")).filter(|slow| slow.is_there());
        numbers.add_if_there("slow_wishes", slow.map(|slow| slow_wishes(file, slow)));
        numbers
    });
    numbers.add_if_there("orders_vary", vary);
    let illness = Some(file.at("illness")).filter(|rules| rules.is_there());
    let illness = illness.map(|rules| {
        entries! {
            "people": file.at("workers").entries().len(),
            "days_a_year": rules.at("days_a_year").number(),
            "working_days": from_to(rules.at("working_days"), 1.0),
        }
    });
    numbers.add_if_there("illness", illness);
    numbers.add_if_there("surprises", surprises(file));
    numbers
}

/// What a page draws, with the numbers for the simulator in it. `Err`: it can't be drawn.
pub fn of_page(file: &Value) -> Result<Value, String> {
    if let Some(Mistake { place, sentence }) = unreadable(file) {
        return Err(format!("{place}: {sentence}"));
    }
    for (entry, why) in [
        ("map", "the page draws the hall from it"),
        ("new_orders", "without it no orders can be made up"),
        ("money", "without it nobody can say what the factory earns"),
    ] {
        if !file.has(entry) {
            return Err(format!("This factory has no `{entry}`: {why}."));
        }
    }
    let Some(Drawing { steps, .. }) = drawing_of(file) else {
        return Err("The letters on the map don't fit the steps of this factory.".into());
    };
    let machines = file.at("machines").list();
    let machine = |(place, machine): &(usize, &Value)| {
        let step = machine.at("step").text();
        let before = machines[..=*place].iter();
        let number = before.filter(|it| it.at("step").text() == step).count();
        let letter = steps.iter().find(|(_, name)| name == step);
        let letter = letter.map_or("", |(letter, _)| letter);
        entries! { "sign": format!("{letter}{number}"), "name": format!("{step} {number}") }
    };
    let machines: Vec<(usize, &Value)> = machines.iter().enumerate().collect();
    let squares = file.at("map").at("squares").texts();
    let in_row = |row: &&str| -> Vec<Value> { row.split_whitespace().map(Value::from).collect() };
    let names = |of: &str| list(&file.at(of).names(), |name| *name);
    let mut page = entries! {
        "opens": opens(file),
        "bikesPerDay": file.at("bikes_per_day").whole(),
        "workingDays": list(&WORKING_DAYS, |day| *day),
        "squares": list(&squares, in_row),
        "machines": list(&machines, machine),
        "workers": workers_and_newcomers(file),
        "mechanics": names("mechanics"),
        "models": names("models"),
        "colours": file.at("new_orders").at("colours").clone(),
        "currency": file.at("money").at("currency").clone(),
        "areas": list(&steps, |(letter, step)| entries! {
            "sign": letter.to_lowercase(), "step": step.clone(),
        }),
        "numbers": of_factory(file),
        "luck": of_luck(file),
    };
    let has_stock = file.at("stock").is_there();
    page.add_if_there("materials", has_stock.then(|| names_of_materials(file)));
    Ok(page)
}

/// In the order in which the simulator knows them: each colour of a paint is one of its own.
fn names_of_materials(file: &Value) -> Vec<Value> {
    let names = file.at("stock").at("materials").names();
    let colours = file.at("new_orders").at("colours").texts();
    let materials = file.at("stock").at("materials").entries();
    let name = |it: &needs::Material| {
        let colour = it.numbers.colour.map(|colour| colours[colour]);
        let mut named = entries! { "name": names[it.place_in_file], "colour": colour };
        let part = materials[it.place_in_file].1.at("kind_of").text();
        named.add_if_there("kindOf", (!part.is_empty()).then_some(part));
        named
    };
    list(&needs::materials(file), name)
}

pub(crate) fn list<From, To: Into<Value>>(all: &[From], each: impl Fn(&From) -> To) -> Vec<Value> {
    all.iter().map(|one| each(one).into()).collect()
}

/// The minute of the day when the first shift begins.
pub fn opens(file: &Value) -> u64 {
    let shifts = file.at("shifts").entries().iter();
    let starts: Vec<&str> = shifts.map(|(_, shift)| shift.at("start").text()).collect();
    minute_of_day(orders::opens(&starts)).unwrap_or(0)
}

fn if_allowed<'a>(file: &'a Value, rules: &str) -> Option<&'a Value> {
    Some(file.at(rules)).filter(|rules| rules.at("allowed").is_yes())
}

fn or_1(number: &Value) -> u64 {
    number.whole().max(1) // not written: 1
}

fn cents(amount: &Value) -> u64 {
    (amount.number() * 100.0).round_ties_even() as u64 // the file has no smaller parts
}

fn from_to(range: &Value, times: f64) -> Vec<Value> {
    let of = |end| (range.at(end).number() * times).into(); // 0 if there is no range
    vec![of("shortest"), of("longest")]
}

/// How many bikes can wait before this step, for all its machines together. A machine for several bikes
/// has as many times the places, so that all that it can take have room before it.
fn waiting_places(file: &Value, step: &str) -> Option<u64> {
    let of_one = file.at("waiting_places_per_machine");
    let machines = file.at("machines").list().iter();
    let that_do_it = machines.filter(|machine| steps_of(machine).contains(&step));
    let bikes: u64 = that_do_it.map(|machine| or_1(machine.at("bikes"))).sum();
    of_one.has(step).then(|| of_one.at(step).whole() * bikes)
}

/// Every model is ordered as often as the others: see made_up.rs.
fn usual_work(file: &Value, step: &str) -> f64 {
    let models = file.at("models").entries();
    let minutes = models.iter().map(|(_, model)| model.at("minutes").at(step));
    let of_all: f64 = minutes.map(Value::number).sum();
    of_all / models.len() as f64 * file.at("bikes_per_day").number()
}

fn carts(file: &Value) -> Option<Value> {
    if !file.has("carts") {
        return None;
    }
    let map = drawing_of(file)?;
    Some(entries! {
        "number": file.at("carts").at("number").whole(),
        "metres_per_minute": file.at("map").at("metres_per_minute").whole(),
        "map": entries! {
            "rows": list(&map.rows, String::clone),
            "metres_per_square": map.metres_per_square,
            "steps": list(&map.steps, |(letter, step)| {
                vec![Value::from(letter.clone()), step.clone().into()]
            }),
            "machines": list(&map.machines, |(id, step)| vec![id.clone().into(), (*step).into()]),
        },
    })
}

fn in_cents(file: &Value) -> Option<Value> {
    let money = file.at("money");
    if !money.is_there() {
        return None;
    }
    let bikes = |what: &'static str| {
        let models = file.at("models").names();
        list(&models, |name| cents(money.at("bikes").at(name).at(what)))
    };
    let parts = |size: &&str| cents(money.at("repair_parts").at(size));
    let each_day = money.at("each_day");
    Some(entries! {
        "prices": bikes("price"),
        "materials": bikes("materials"),
        "rush_order_pays_percent_more": money.at("rush_order_pays_percent_more").whole(),
        "late_order_costs_percent": money.at("late_order_costs_percent").clone(),
        "paint_for_a_colour_change": cents(money.at("paint_for_a_colour_change")),
        "energy_for_a_machine_hour": cents(money.at("energy_for_a_machine_hour")),
        "repair_parts": list(&file.at("breakdowns").names(), parts),
        "hour_of_work_after_the_shift": cents(money.at("hour_of_work_after_the_shift")),
        "conversion_of_a_machine": cents(money.at("conversion_of_a_machine")),
        "each_day": entries! {
            "wages": wages_a_day(file),
            "rent": cents(each_day.at("rent")),
            "wear_of_the_machines": cents(each_day.at("wear_of_the_machines")),
            "insurance_and_office": cents(each_day.at("insurance_and_office")),
        },
    })
}

/// The names that the page needs: of everybody in the file, then of those whom the file plans to hire. Who
/// is hired is one more at the end of the simulator's list.
fn workers_and_newcomers(file: &Value) -> Vec<Value> {
    let lines = changes::planned_in(file);
    // A plan that can't be done says so when the run starts.
    let new = hiring::planned(file, &lines, u64::from(u32::MAX)).unwrap_or_default();
    let new = hiring::newcomers(file, &new).into_iter();
    let names = file.at("workers").names().into_iter().map(Value::from);
    names.chain(new.map(|(name, _)| name.into())).collect()
}

/// Of this shift, in the order in which they come (D-073).
pub(crate) fn seasonal_people<'a>(file: &'a Value, shift: &str) -> Vec<&'a str> {
    let mut people = file.at("seasonal_people").at("people").texts();
    people.retain(|name| file.at("workers").at(name).at("shift").text() == shift);
    people
}

/// For everybody's shift, but without the seasonal people: money.rs adds them in the weeks when they come.
fn wages_a_day(file: &Value) -> u64 {
    let seasonal = file.at("seasonal_people").at("people").texts();
    let mut minutes_times_cents = 0;
    for (group, wage) in [("workers", "worker"), ("mechanics", "mechanic")] {
        let an_hour = cents(file.at("money").at("wages_an_hour").at(wage));
        let people = file.at(group).entries().iter();
        for (_, person) in people.filter(|(name, _)| !seasonal.contains(&&**name)) {
            let shift = file.at("shifts").at(person.at("shift").text());
            let minutes = minute(shift.at("end")).saturating_sub(minute(shift.at("start")));
            minutes_times_cents += minutes * an_hour;
        }
    }
    (minutes_times_cents as f64 / 60.0).round_ties_even() as u64
}

fn stock(file: &Value) -> Option<Value> {
    let stock = file.at("stock");
    if !stock.is_there() {
        return None;
    }
    let materials = needs::materials(file);
    Some(entries! {
        "warehouse_cm3": cm3(stock.at("warehouse_m3").number()),
        "express_percent_more": stock.at("express_costs_percent_more").whole(),
        "materials": list(&materials, |needs::Material { numbers, .. }| entries! {
            "step": numbers.step,
            "colour": numbers.colour,
            "needs": list(&numbers.needs, |need| *need),
            "place": vec![Value::from(numbers.place.0), numbers.place.1.into()],
            "used_on_a_usual_day": numbers.used_on_a_usual_day,
            "buy_for_days": numbers.buy_for_days,
            "normal_days": numbers.normal_days,
            "express_days": numbers.express_days,
        }),
    })
}
