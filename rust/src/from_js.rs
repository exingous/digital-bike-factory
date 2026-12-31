//! Fills our structs from the objects of a web page. For Python, PyO3 writes this code by itself.
//! Both look for the same keys, the names of the fields, so what Python hands over can also be
//! saved as a file and handed over by the page, as it is.

use crate::call_in::CallRules;
use crate::carts::CartNumbers;
use crate::conversion::ConversionRules;
use crate::expert::ExpertSettings;
use crate::express::ExpressRules;
use crate::factory::{Breakdown, FactoryNumbers, Order, Shift, Worker};
use crate::illness::{Illness, IllnessNumbers};
use crate::large::LargeNumbers;
use crate::learned_speeds::LearningNumbers;
use crate::lessons::LessonRules;
use crate::made_up::{BreakdownSize, DueAfter, LuckNumbers};
use crate::map::Drawing;
use crate::money::{EachDay, LatePenalty, MoneyNumbers};
use crate::reputation::ReputationRules;
use crate::score::ScoreRules;
use crate::seasonal::{SeasonalNumbers, SeasonalShift};
use crate::seasons::{OrdersVary, SlowWishes};
use crate::simulator::Plan;
use crate::stays::StayRules;
use crate::stock::{MaterialNumbers, StockNumbers};
use crate::value::Value;
use crate::world::{Sometimes, SurpriseNumbers};
use wasm_bindgen::convert::TryFromJsValue;
use wasm_bindgen::prelude::*;

/// What can be made from a JavaScript value. The error says what is wrong with it.
pub trait FromJs: Sized {
    fn from_js(value: &JsValue) -> Result<Self, String>;
}

#[wasm_bindgen]
unsafe extern "C" {
    type Object;
    /// `object[key]` in JavaScript, `undefined` if there is no such key.
    #[wasm_bindgen(method, structural, indexing_getter)]
    fn get(this: &Object, key: &str) -> JsValue;
    #[wasm_bindgen(constructor)]
    fn new() -> Object;
    #[wasm_bindgen(method, structural, indexing_setter)]
    fn set(this: &Object, key: &str, value: JsValue);
    /// Of an object: `[["Ana", ...], ["Ben", ...]]`.
    #[wasm_bindgen(static_method_of = Object)]
    fn entries(object: &JsValue) -> Vec<JsValue>;

    #[wasm_bindgen(js_name = String)]
    type Text;
    /// Two ways to write "é" become one, as in `python.rs`.
    #[wasm_bindgen(method)]
    fn normalize(this: &Text) -> String;
}

/// What the object has under this name.
pub fn key<T: FromJs>(object: &JsValue, name: &str) -> Result<T, String> {
    if !object.is_object() {
        return Err(format!("no object, so no '{name}' in it"));
    }
    let value = object.unchecked_ref::<Object>().get(name);
    if value.is_undefined() {
        return Err(format!("'{name}' is missing"));
    }
    T::from_js(&value).map_err(|problem| format!("{name}: {problem}"))
}

/// The same, or `None` if there is no such name. Of a yes or no: no.
fn key_or_none<T: FromJs + Default>(object: &JsValue, name: &str) -> Result<T, String> {
    if JsValue::from_str(name).js_in(object) {
        key(object, name)
    } else {
        Ok(T::default())
    }
}

// A macro writes code for us. `by_name!(Shift { start, end })` becomes the code that fills a
// `Shift` from an object with the keys "start" and "end". If a struct gets a new field, this
// doesn't compile until the field is added here. After `or none` are the keys that may be missing.
macro_rules! by_name {
    ($name:ident { $($field:ident),* } $(or none { $($maybe:ident),* })?) => {
        impl FromJs for $name {
            fn from_js(object: &JsValue) -> Result<$name, String> {
                Ok($name {
                    $($field: key(object, stringify!($field))?,)*
                    $($($maybe: key_or_none(object, stringify!($maybe))?,)*)?
                })
            }
        }
    };
}

by_name!(FactoryNumbers {
    machine_steps,
    base_minutes,
    workers,
    places,
    carts,
    mechanics,
    open_minutes,
    paint_step,
    paint_change_minutes,
    score,
    usual_work,
    conversions,
    money
} or none { express_parts, mechanic_stays, mechanic_called_in, stock, reputation, large_machines, people_may_wait, bikes_may_wait_beside, seasonal, learned_speeds, lessons });
by_name!(LargeNumbers {
    machine,
    also,
    in_one_go,
    bikes,
    people,
    minutes,
    paint_change_minutes
});
by_name!(LessonRules {
    lessons_needed,
    percent_longer,
    first_speed,
    jobs_to_usual_speed
});
by_name!(SeasonalNumbers {
    price_of_an_hour,
    bikes_per_day,
    shifts
});
by_name!(SeasonalShift { shift, people });
by_name!(LearningNumbers {
    usual_jobs_at_the_start,
    jobs_that_count
});
by_name!(ReputationRules {
    starts_at,
    falls_if_all_are_late,
    rises_if_none_is_late,
    bikes_per_day
});
by_name!(StockNumbers {
    warehouse_cm3,
    express_percent_more,
    materials
});
by_name!(MaterialNumbers {
    step,
    colour,
    needs,
    place,
    used_on_a_usual_day,
    buy_for_days,
    normal_days,
    express_days
});
by_name!(StayRules {
    at_most_minutes,
    price_of_an_hour
});
by_name!(CallRules {
    minutes,
    paid_at_least_minutes,
    price_of_an_hour,
    rest_minutes
});
by_name!(ExpressRules { minutes, price });
by_name!(ConversionRules {
    families,
    minutes,
    missed_after_minutes
});
by_name!(Worker { shift, speeds });
by_name!(Shift { start, end });
by_name!(CartNumbers {
    number,
    metres_per_minute,
    map
});
by_name!(Drawing {
    rows,
    metres_per_square,
    steps,
    machines
});
by_name!(ScoreRules {
    rush_order_counts,
    late_order_wins,
    hours_late_to_win_nothing
});
by_name!(MoneyNumbers {
    prices,
    materials,
    rush_order_pays_percent_more,
    late_order_costs_percent,
    paint_for_a_colour_change,
    energy_for_a_machine_hour,
    repair_parts,
    hour_of_work_after_the_shift,
    conversion_of_a_machine,
    each_day
});
by_name!(LatePenalty { each_day, at_most });
by_name!(EachDay {
    wages,
    rent,
    wear_of_the_machines,
    insurance_and_office
});
by_name!(Order {
    model,
    release,
    deadline,
    colour,
    rush
});
by_name!(Breakdown {
    minute,
    machine,
    size,
    hands_on_minutes,
    wait_for_part_minutes
});
by_name!(Plan {
    days,
    days_with_orders,
    season,
    illnesses
} or none { seasons_of_weeks });
by_name!(Illness {
    worker,
    first_day,
    days
});
by_name!(IllnessNumbers {
    people,
    days_a_year,
    working_days
});
by_name!(LuckNumbers {
    models,
    colours,
    steps,
    open_minutes,
    bikes_per_day,
    orders_by_size,
    percent_on_monday_morning,
    last_arrival,
    rush_percent,
    due_after_working_days,
    step_time_variation_percent,
    machines,
    breakdowns
} or none { orders_vary, illness, surprises });
by_name!(SurpriseNumbers {
    demand_jumps,
    part_prices,
    wage_rises,
    large_orders,
    orders_watched_weeks,
    taken_for_chance_percent,
    models,
    colours,
    parts
});
by_name!(Sometimes {
    once_in_weeks,
    size
});
by_name!(OrdersVary {
    season_percent,
    week_percent,
    model_times
} or none { slow_wishes });
by_name!(SlowWishes {
    like_last_week_percent,
    busiest_week_of_the_year,
    weeks_before_and_after,
    times_of_the_year
});
by_name!(DueAfter {
    calm,
    normal,
    hard,
    rush
});
by_name!(BreakdownSize {
    average_per_day,
    hands_on_minutes,
    wait_for_part_minutes
});
by_name!(ExpertSettings {
    work_takes_times,
    long_job_costs,
    hour_to_spare_costs,
    must_go_now_wins,
    too_late_costs,
    paint_change_minute_costs,
    speed_wins,
    next_area_full_costs,
    blocked_machine_wins,
    conversion_must_ease,
    help_must_win_hours,
    waits_times_the_colour_change
} or none {
    days_to_spare,
    express_days_to_spare,
    bikes_may_wait_beside,
    lends_only_if_two_stay,
    takes_lent_machines_back,
    leaves_room_for_each_material
});

impl FromJs for f64 {
    fn from_js(value: &JsValue) -> Result<f64, String> {
        value.as_f64().ok_or_else(|| "not a number".into())
    }
}

impl FromJs for f32 {
    fn from_js(value: &JsValue) -> Result<f32, String> {
        Ok(f64::from_js(value)? as f32) // the closest one, as for Python
    }
}

impl FromJs for u64 {
    fn from_js(value: &JsValue) -> Result<u64, String> {
        let number = f64::from_js(value)?; // JavaScript has no other numbers
        // Up to here, an f64 holds every whole number exactly.
        if number.fract() != 0.0 || !(0.0..=9_007_199_254_740_991.0).contains(&number) {
            return Err(format!("{number} is not a whole number from 0 up"));
        }
        Ok(number as u64)
    }
}

impl FromJs for i64 {
    fn from_js(value: &JsValue) -> Result<i64, String> {
        let number = f64::from_js(value)?;
        if number.fract() != 0.0 || number.abs() > 9_007_199_254_740_991.0 {
            return Err(format!("{number} is not a whole number"));
        }
        Ok(number as i64)
    }
}

impl FromJs for usize {
    fn from_js(value: &JsValue) -> Result<usize, String> {
        usize::try_from(u64::from_js(value)?).map_err(|error| error.to_string())
    }
}

impl FromJs for bool {
    fn from_js(value: &JsValue) -> Result<bool, String> {
        value.as_bool().ok_or_else(|| "not true or false".into())
    }
}

impl FromJs for String {
    fn from_js(value: &JsValue) -> Result<String, String> {
        value.as_string().ok_or_else(|| "not a text".into())
    }
}

impl<T: FromJs> FromJs for Option<T> {
    fn from_js(value: &JsValue) -> Result<Option<T>, String> {
        if value.is_null() {
            return Ok(None);
        }
        T::from_js(value).map(Some)
    }
}

impl<T: FromJs> FromJs for Vec<T> {
    fn from_js(value: &JsValue) -> Result<Vec<T>, String> {
        let items: Vec<JsValue> =
            TryFromJsValue::try_from_js_value_ref(value).ok_or("not a list")?;
        items.iter().map(T::from_js).collect()
    }
}

/// A list of exactly two things.
impl<A: FromJs, B: FromJs> FromJs for (A, B) {
    fn from_js(value: &JsValue) -> Result<(A, B), String> {
        match Vec::from_js(value)?.as_slice() {
            [first, second] => Ok((A::from_js(first)?, B::from_js(second)?)),
            _ => Err("not a list of two".into()),
        }
    }
}

impl FromJs for JsValue {
    fn from_js(value: &JsValue) -> Result<JsValue, String> {
        Ok(value.clone())
    }
}

/// The other way: `numbers.rs` gives entries, and a page wants an object.
pub fn to_js(value: Value) -> JsValue {
    match value {
        Value::Nothing => JsValue::NULL,
        Value::YesOrNo(yes) => yes.into(),
        Value::Number(number) => number.into(),
        Value::Text(text) => text.into(),
        Value::List(values) => values.into_iter().map(to_js).collect::<Vec<_>>().into(),
        Value::Entries(entries) => {
            let object = Object::new();
            for (name, value) in entries {
                object.set(&name, to_js(value));
            }
            object.into()
        }
    }
}

/// What `JSON.parse` has made of a file, or the page itself, as it is.
impl FromJs for Value {
    fn from_js(value: &JsValue) -> Result<Value, String> {
        if let Some(yes) = value.as_bool() {
            return Ok(Value::YesOrNo(yes));
        }
        if let Some(number) = value.as_f64() {
            return Ok(Value::Number(number));
        }
        if value.is_string() {
            return Ok(Value::Text(value.unchecked_ref::<Text>().normalize()));
        }
        if value.is_array() {
            return Vec::from_js(value).map(Value::List);
        }
        if value.is_object() {
            let entry = |entry| {
                let (name, value): (JsValue, Value) = FromJs::from_js(entry)?;
                Ok((name.unchecked_ref::<Text>().normalize(), value))
            };
            let entries: Result<_, String> = Object::entries(value).iter().map(entry).collect();
            return entries.map(Value::Entries);
        }
        Ok(Value::Nothing) // null, or undefined
    }
}
