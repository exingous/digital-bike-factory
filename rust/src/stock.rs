//! Material: what is in the warehouse, what is on its way, and what each job uses up (D-065).
//!
//! **An amount of a material is what it costs at the normal price, in cents.** A dear bike uses more
//! of it than a cheap one, so the materials of a bike cost exactly what the money of the factory file
//! says. Whole numbers everywhere: nothing gets lost by rounding.

use crate::factory::{Factory, MINUTES_PER_DAY, Order};
use crate::floor::{Bike, BikeState, Floor};

/// The part of the factory file about material.
#[cfg_attr(feature = "python", derive(pyo3::FromPyObject), pyo3(from_item_all))]
pub struct StockNumbers {
    pub warehouse_cm3: u64,
    pub express_percent_more: u64,
    pub materials: Vec<MaterialNumbers>,
}

/// One kind of material. Each colour of paint is one of its own.
#[cfg_attr(feature = "python", derive(pyo3::FromPyObject), pyo3(from_item_all))]
pub struct MaterialNumbers {
    /// A job at this step uses it up.
    pub step: usize,
    /// `None`: for bikes of all colours.
    pub colour: Option<usize>,
    /// What one bike of each model needs. 0: nothing.
    pub needs: Vec<u64>,
    /// So many cm³ hold such an amount.
    pub place: (u64, u64),
    pub used_on_a_usual_day: u64,
    /// The simple rule fills it up to so many usual days.
    pub buy_for_days: u64,
    /// Working days from the morning when it is bought to the morning when it is there.
    pub normal_days: u64,
    pub express_days: u64,
}

impl MaterialNumbers {
    /// What this bike needs of it, at the step that uses it.
    pub fn need(&self, order: &Order) -> u64 {
        if self.colour.is_some() && self.colour != order.colour {
            return 0;
        }
        self.needs[order.model]
    }

    fn cm3(&self, amount: u64) -> u64 {
        let (cm3, of) = self.place;
        // `u128` has room for the product of two large numbers.
        (u128::from(amount) * u128::from(cm3)).div_ceil(u128::from(of)) as u64
    }

    /// The largest amount that takes no more than this.
    fn fits_in(&self, room: u64) -> u64 {
        let (cm3, of) = self.place;
        (u128::from(room) * u128::from(of) / u128::from(cm3)) as u64
    }
}

/// One material at one moment.
#[derive(Clone, Debug, Default)]
pub struct InStock {
    /// In the warehouse.
    pub there: u64,
    /// What was paid for that. More than `there` if some of it came by express.
    pub paid: u64,
    /// Bought and not there yet. Its place in the warehouse is kept free.
    pub on_the_way: Vec<Delivery>,
    /// The bikes that wait for it, as places in `Floor::bikes`: they could start their step, but too
    /// little of it is there.
    pub missing_for: Vec<usize>,
}

impl InStock {
    pub fn with_what_is_on_the_way(&self) -> u64 {
        self.there + self.on_the_way.iter().map(|one| one.amount).sum::<u64>()
    }
}

/// What was bought of one material on one morning.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Delivery {
    pub material: usize,
    pub amount: u64,
    pub paid: u64,
    pub express: bool,
    /// The morning when it is there, before anybody works.
    pub arrives: u64,
}

/// What one job took out of the warehouse.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Used {
    pub bike: usize,
    pub material: usize,
    pub amount: u64,
    /// Its share of what was paid for all that was there.
    pub paid: u64,
}

/// The materials of which there is too little for some bikes. Mostly none, and then nobody has to look
/// at each bike. Always none in a factory without stock.
pub fn low(factory: &Factory, floor: &Floor) -> Vec<usize> {
    let Some(numbers) = &factory.numbers.stock else {
        return Vec::new();
    };
    let is_low = |&material: &usize| {
        let there = floor.stock[material].there;
        let needs = &numbers.materials[material].needs;
        needs.iter().any(|&need| need > there)
    };
    (0..floor.stock.len()).filter(is_low).collect()
}

/// This bike waits for its next step and can't start, because too little of the material is there.
pub fn is_missing(factory: &Factory, floor: &Floor, material: usize, bike: &Bike) -> bool {
    let BikeState::WaitingFor { step } = bike.state else {
        return false; // the rest of a stopped job needs nothing more
    };
    let Some(numbers) = &factory.numbers.stock else {
        return false;
    };
    let about = &numbers.materials[material];
    about.step == step
        && !bike.has_material
        && about.need(&bike.order) > floor.stock[material].there
}

/// The job that starts now takes its material, if the bike doesn't have it already.
pub fn use_up(factory: &Factory, floor: &mut Floor, place: usize, step: usize) -> Vec<Used> {
    let mut used = Vec::new();
    let bike = &mut floor.bikes[place];
    let Some(numbers) = &factory.numbers.stock else {
        return used;
    };
    if bike.has_material {
        return used;
    }
    for (material, about) in numbers.materials.iter().enumerate() {
        let amount = about.need(&bike.order);
        if about.step != step || amount == 0 {
            continue;
        }
        let stock = &mut floor.stock[material];
        // To the nearest cent. The last job gets all that is left, so nothing is lost.
        let paid = (stock.paid * amount + stock.there / 2) / stock.there;
        stock.there -= amount;
        stock.paid -= paid;
        bike.has_material = true;
        used.push(Used {
            bike: place,
            material,
            amount,
            paid,
        });
    }
    used
}

/// Every material as a run begins: filled up, and all of it is there.
pub fn first_morning(factory: &Factory, floor: &mut Floor) -> Vec<Delivery> {
    let Some(numbers) = &factory.numbers.stock else {
        return Vec::new();
    };
    floor.stock = vec![InStock::default(); numbers.materials.len()];
    let now = floor.now;
    let mut bought = Vec::new();
    for (material, about) in numbers.materials.iter().enumerate() {
        let up_to = about.used_on_a_usual_day * about.buy_for_days;
        bought.extend(buy(factory, floor, material, up_to, false, now));
    }
    bought
}

/// What the simple rule buys on a morning. It buys for every method, until they learn to do it
/// themselves (E21-S03), and only knows what a usual day needs.
///
/// It fills up each material, with what is on its way, for as many days as the factory file says. All of
/// them together fit in the warehouse, so none takes the place of another one. It buys by express what
/// would be missing before the next express delivery could be there, and the rest at the normal price.
pub fn buy_for_everybody(factory: &Factory, floor: &mut Floor) -> Vec<Delivery> {
    let Some(numbers) = &factory.numbers.stock else {
        return Vec::new();
    };
    let mut bought = Vec::new();
    for (material, about) in numbers.materials.iter().enumerate() {
        let full = about.used_on_a_usual_day * about.buy_for_days;
        let by_express = floor.now + about.express_days * MINUTES_PER_DAY;
        let normally = floor.now + about.normal_days * MINUTES_PER_DAY;
        // Today is a day too.
        let needed_until_then = about.used_on_a_usual_day * (about.express_days + 1);
        let on_the_way = floor.stock[material].on_the_way.iter();
        let too_late = on_the_way.filter(|one| one.arrives > by_express);
        let too_late: u64 = too_late.map(|one| one.amount).sum();
        let up_to = full.min(needed_until_then + too_late);
        bought.extend(buy(factory, floor, material, up_to, true, by_express));
        bought.extend(buy(factory, floor, material, full, false, normally));
    }
    bought
}

/// Buys what is missing up to this amount, with what is on its way, or only what still fits in the
/// warehouse. `None`: nothing.
fn buy(
    factory: &Factory,
    floor: &mut Floor,
    material: usize,
    up_to: u64,
    express: bool,
    arrives: u64,
) -> Option<Delivery> {
    let numbers = factory.numbers.stock.as_ref()?;
    let has = floor.stock[material].with_what_is_on_the_way();
    let of_the_others: u64 = (numbers.materials.iter().zip(&floor.stock).enumerate())
        .filter(|(other, _)| *other != material)
        .map(|(_, (about, stock))| about.cm3(stock.with_what_is_on_the_way()))
        .sum();
    let room = numbers.warehouse_cm3.saturating_sub(of_the_others);
    let fits = numbers.materials[material].fits_in(room);
    // `saturating_sub` stops at 0.
    let amount = up_to.min(fits).saturating_sub(has);
    if amount == 0 {
        return None;
    }
    let more = if express {
        numbers.express_percent_more
    } else {
        0
    };
    let delivery = Delivery {
        material,
        amount,
        paid: (amount * (100 + more) + 50) / 100,
        express,
        arrives,
    };
    floor.stock[material].on_the_way.push(delivery);
    Some(delivery)
}

/// What arrives now goes into the warehouse.
pub fn receive(floor: &mut Floor) -> Vec<Delivery> {
    let now = floor.now;
    let mut arrived = Vec::new();
    for stock in &mut floor.stock {
        let (here, later) = (stock.on_the_way.iter()).partition(|one| one.arrives <= now);
        stock.on_the_way = later;
        for one in &here {
            stock.there += one.amount;
            stock.paid += one.paid;
        }
        arrived.extend(here);
    }
    arrived
}
