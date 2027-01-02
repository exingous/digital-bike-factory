//! Material: what is in the warehouse, what is on its way, and what each job uses up (D-065).
//!
//! **An amount of a material is what it costs at the normal price, in cents.** A dear bike uses more
//! of it than a cheap one, so the materials of a bike cost exactly what the money of the factory file
//! says. Whole numbers everywhere: nothing gets lost by rounding.

use crate::factory::{Factory, MINUTES_PER_DAY, Order};
use crate::floor::{Bike, BikeState, Floor};
use crate::seasons::{USUAL, in_season};
use crate::world::AS_IN_THE_FILE;

/// The season that the simple rule and the expert rule buy for. Never less than for usual days: in a
/// quiet season the warehouse has room, and what lies in it costs nothing (D-065). To buy less then
/// would only mean to run out sooner.
pub fn buys_for(season: u64) -> u64 {
    season.max(USUAL)
}

/// The part of the factory file about material.
#[derive(Clone)]
#[cfg_attr(feature = "python", derive(pyo3::FromPyObject), pyo3(from_item_all))]
pub struct StockNumbers {
    pub warehouse_cm3: u64,
    pub express_percent_more: u64,
    pub materials: Vec<MaterialNumbers>,
}

impl StockNumbers {
    /// Up to where the simple rule fills a material up in this season: for as many days as the factory
    /// file says. If the warehouse can't hold that much of everything, there is less of everything, by
    /// the same share. For usual days there is always room: the factory file is checked for that.
    pub fn filled_up(&self, material: usize, season: u64) -> u64 {
        let full = |about: &MaterialNumbers, season| about.used_a_day(season) * about.buy_for_days;
        let season = buys_for(season);
        let rooms = self
            .materials
            .iter()
            .map(|about| about.cm3(full(about, season)));
        let room: u64 = rooms.sum();
        let about = &self.materials[material];
        let wanted = full(about, season);
        if room <= self.warehouse_cm3 {
            return wanted;
        }
        let share = self.warehouse_cm3 as f64 / room as f64;
        ((share * wanted as f64) as u64).max(full(about, USUAL))
    }
}

/// One kind of material. Each colour of paint is one of its own.
#[derive(Clone)]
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

    /// The most that one bike needs.
    pub fn one_bike(&self) -> u64 {
        self.needs.iter().copied().max().unwrap_or(0)
    }

    /// What a day of this season uses, if all models are ordered equally. At least what one bike needs,
    /// or it could never be built.
    pub fn used_a_day(&self, season: u64) -> u64 {
        in_season(self.used_on_a_usual_day, season).max(self.one_bike())
    }

    /// How many bikes of such a day need it. Few for one colour of paint, so its use goes up and down
    /// more.
    pub fn bikes_a_day(&self, season: u64) -> f64 {
        let that_need_it = self.needs.iter().filter(|&&need| need > 0).count() as f64;
        let all = self.needs.iter().sum::<u64>() as f64;
        self.used_a_day(season) as f64 * that_need_it / all
    }

    pub fn delivery_days(&self, by_express: bool) -> u64 {
        if by_express {
            self.express_days
        } else {
            self.normal_days
        }
    }

    /// What so many days of this season use up.
    pub fn for_days(&self, days: f64, season: u64) -> u64 {
        (days * self.used_a_day(season) as f64) as u64
    }

    pub fn cm3(&self, amount: u64) -> u64 {
        let (cm3, of) = self.place;
        // `u128` has room for the product of two large numbers.
        (u128::from(amount) * u128::from(cm3)).div_ceil(u128::from(of)) as u64
    }

    /// The largest amount that takes no more than this.
    pub fn fits_in(&self, room: u64) -> u64 {
        let (cm3, of) = self.place;
        (u128::from(room) * u128::from(of) / u128::from(cm3)) as u64
    }
}

/// One material at one moment.
#[derive(Clone, Debug, Default)]
pub struct InStock {
    /// In the warehouse.
    pub there: u64,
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

    /// Working days until so much of it has come. Endless if that is more than what was bought.
    pub fn days_until(&self, amount: u64, now: u64) -> f64 {
        if self.there >= amount {
            return 0.0;
        }
        let mut has = self.there;
        let mut comes: Vec<&Delivery> = self.on_the_way.iter().collect();
        comes.sort_by_key(|one| one.arrives);
        let mut until = now;
        for one in comes {
            if has >= amount {
                break;
            }
            has += one.amount;
            until = one.arrives;
        }
        if has < amount {
            return f64::INFINITY;
        }
        (until - now) as f64 / MINUTES_PER_DAY as f64
    }
}

/// What was bought of one material on one morning.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Delivery {
    pub material: usize,
    pub amount: u64,
    pub paid: u64,
    /// What this amount costs at the normal price of the day when it was bought (`world.rs`).
    pub normal: u64,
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

/// This bike waits for its next step and can't start a job that goes on until the step `last`, because
/// too little of the material is there. The last step is mostly the same one.
pub fn is_missing(
    factory: &Factory,
    floor: &Floor,
    material: usize,
    bike: &Bike,
    last: usize,
) -> bool {
    let (BikeState::WaitingFor { step } | BikeState::Paused { step, .. }) = bike.state else {
        return false;
    };
    let Some(numbers) = &factory.numbers.stock else {
        return false;
    };
    let about = &numbers.materials[material];
    (step..=last).contains(&about.step)
        && about.step >= bike.has_material_until
        && about.need(&bike.order) > floor.stock[material].there
}

/// The job that starts now, with `first` and maybe later steps in one go, takes the material that the
/// bike doesn't have already.
pub fn use_up(
    factory: &Factory,
    floor: &mut Floor,
    place: usize,
    first: usize,
    last: usize,
) -> Vec<Used> {
    let mut used = Vec::new();
    let bike = &mut floor.bikes[place];
    let Some(numbers) = &factory.numbers.stock else {
        return used;
    };
    let steps = first.max(bike.has_material_until)..=last;
    for (material, about) in numbers.materials.iter().enumerate() {
        let amount = about.need(&bike.order);
        if !steps.contains(&about.step) || amount == 0 {
            continue;
        }
        floor.stock[material].there -= amount;
        bike.has_material_until = last + 1;
        used.push(Used {
            bike: place,
            material,
            amount,
        });
    }
    used
}

/// Every material as a run begins: filled up for this season, and all of it is there.
pub fn first_morning(factory: &Factory, floor: &mut Floor) -> Vec<Delivery> {
    let Some(numbers) = &factory.numbers.stock else {
        return Vec::new();
    };
    floor.stock = vec![InStock::default(); numbers.materials.len()];
    let now = floor.now;
    let mut bought = Vec::new();
    for material in 0..numbers.materials.len() {
        let up_to = numbers.filled_up(material, floor.season);
        bought.extend(buy(factory, floor, material, up_to, false, now)); // none is there yet
    }
    bought
}

/// Buys this amount, or only what still fits in the warehouse beside all that is there and on its
/// way. `None`: nothing.
pub fn buy(
    factory: &Factory,
    floor: &mut Floor,
    material: usize,
    amount: u64,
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
    let amount = amount.min(fits.saturating_sub(has));
    if amount == 0 {
        return None;
    }
    let more = if express {
        numbers.express_percent_more
    } else {
        0
    };
    let price = floor.today.price(material);
    let delivery = Delivery {
        material,
        amount,
        paid: (amount * price * (100 + more) + 50_000) / 100_000,
        normal: (amount * price + 500) / AS_IN_THE_FILE,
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
        }
        arrived.extend(here);
    }
    arrived
}
