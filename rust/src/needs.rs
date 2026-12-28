//! What a bike needs of each material (D-065), worked out from the factory file, with its names. `stock.rs`
//! has the rules for whoever buys it and uses it up.

use crate::stock::MaterialNumbers;
use crate::value::Value;

/// A material of the factory file, or one colour of it.
pub struct Material {
    /// Its place in the file. The colours of a paint all have the same.
    pub place_in_file: usize,
    pub numbers: MaterialNumbers,
}

/// The models with a job that uses this material up. Without `only_for`, or with nothing in it: all that
/// need the step.
pub fn models_that_need<'a>(factory: &'a Value, material: &Value) -> Vec<&'a str> {
    let (step, only_for) = (material.at("step").text(), material.at("only_for").texts());
    let models = factory.at("models").entries().iter();
    let that_need_it = models.filter(|(name, model)| {
        let is_for_it = only_for.is_empty() || only_for.contains(&&**name);
        is_for_it && model.at("minutes").has(step)
    });
    that_need_it.map(|(name, _)| &**name).collect()
}

/// In the order of the file. All the names in it must be known: `check.rs` looks at that before.
pub fn materials(factory: &Value) -> Vec<Material> {
    let colours = factory.at("new_orders").at("colours").list().len();
    let steps = factory.at("steps").texts();
    let models = factory.at("models").names();
    let in_file = factory.at("stock").at("materials").entries();
    let of_each_bike: Vec<Vec<u64>> = models.iter().map(|it| of_a_bike(factory, it)).collect();
    let mut all = Vec::new();
    for (place_in_file, (_, about)) in in_file.iter().enumerate() {
        let needs: Vec<u64> = of_each_bike.iter().map(|it| it[place_in_file]).collect();
        let of_all: u64 = needs.iter().sum();
        // Every model is ordered as often as the others, and every colour too: see made_up.rs.
        let bikes_a_day = factory.at("bikes_per_day").whole();
        let mut a_day = of_all as f64 * bikes_a_day as f64 / models.len() as f64;
        let its_colours = if about.at("one_for_each_colour").is_yes() {
            a_day /= colours as f64;
            (0..colours).map(Some).collect()
        } else {
            vec![None]
        };
        // At least one bike, however few are ordered: else it could never be built.
        let one_bike = needs.iter().copied().max().unwrap_or(0);
        let cm3_of_all =
            cm3(about.at("m3_for_a_bike").number()) * models_that_need(factory, about).len() as u64;
        for colour in its_colours {
            let step = about.at("step").text();
            let numbers = MaterialNumbers {
                step: steps.iter().position(|it| *it == step).unwrap_or(0),
                colour,
                needs: needs.clone(),
                place: (cm3_of_all, of_all),
                used_on_a_usual_day: a_day.max(one_bike as f64).round_ties_even() as u64,
                buy_for_days: about.at("buy_for_days").whole(),
                normal_days: about.at("normal_days").whole(),
                express_days: about.at("express_days").whole(),
            };
            all.push(Material {
                place_in_file,
                numbers,
            });
        }
    }
    all
}

/// What each material of one bike costs, in cents, and 0 for those that it doesn't need. Rounded so that
/// they add up to exactly what the money of the factory says.
fn of_a_bike(factory: &Value, model: &str) -> Vec<u64> {
    let materials = factory.at("stock").at("materials").entries().iter();
    let share = |material| match models_that_need(factory, material).contains(&model) {
        true => material.at("share_of_the_price").whole(),
        false => 0,
    };
    let shares: Vec<u64> = materials.map(|(_, material)| share(material)).collect();
    let cost = factory.at("money").at("bikes").at(model).at("materials");
    let whole = (cost.number() * 100.0).round();
    let all: u64 = shares.iter().sum();
    let (mut so_far, mut given) = (0, 0);
    let part = |share: &u64| {
        so_far += share;
        // `max(1)`: a bike that needs nothing has no shares.
        let until_here = whole * so_far as f64 / all.max(1) as f64;
        let part = until_here.round_ties_even() as u64 - given;
        given += part;
        part
    };
    shares.iter().map(part).collect()
}

pub fn cm3(m3: f64) -> u64 {
    (m3 * 1_000_000.0).round_ties_even() as u64
}
