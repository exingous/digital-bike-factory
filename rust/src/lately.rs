//! What came lately (D-080). Where what customers want moves slowly, the last weeks say something about
//! the next ones. So of each material, what the bikes of the last weeks need of it is compared with what
//! a usual bike needs, when all models are asked for equally: a rise can be seen. Only orders that have
//! come are counted, never one that will come.

use crate::factory::{Factory, MINUTES_PER_DAY, Order};
use crate::made_up::WORKING_DAYS;
use crate::stock::MaterialNumbers;
use std::collections::VecDeque;

/// So many working days are kept: four weeks.
pub const LONGEST: u64 = 4 * WORKING_DAYS;

/// Counted as the orders come, so nobody has to look through the bikes again.
#[derive(Clone, Debug, Default)]
pub struct Lately {
    /// The last days on which orders came, the oldest first.
    days: VecDeque<Day>,
}

#[derive(Clone, Debug)]
struct Day {
    day: u64,
    bikes: u64,
    /// Of each material of the factory: what these bikes need, as an amount (see `stock.rs`).
    needed: Vec<u64>,
}

impl Lately {
    /// A bike of this order has come. Nothing to do in a factory without stock.
    pub fn came(&mut self, factory: &Factory, order: &Order) {
        let Some(stock) = &factory.numbers.stock else {
            return;
        };
        let day = order.release / MINUTES_PER_DAY;
        if self.days.back().is_none_or(|last| last.day != day) {
            while (self.days.front()).is_some_and(|old| old.day + LONGEST <= day) {
                self.days.pop_front();
            }
            self.days.push_back(Day {
                day,
                bikes: 0,
                needed: vec![0; stock.materials.len()],
            });
        }
        // `if let`: there is one, it was just put there.
        if let Some(today) = self.days.back_mut() {
            today.bikes += 1;
            for (needed, about) in today.needed.iter_mut().zip(&stock.materials) {
                *needed += about.need(order);
            }
        }
    }

    /// How much more of this material than usual the bikes need that came in the last `days` working
    /// days, `today` included: 0.25 is a quarter more, -0.5 half as much. 0 if none came.
    pub fn more_than_usual(
        &self,
        factory: &Factory,
        material: usize,
        today: u64,
        days: u64,
    ) -> f64 {
        let Some(stock) = &factory.numbers.stock else {
            return 0.0;
        };
        let (mut bikes, mut needed) = (0, 0);
        for one in self.days.iter().filter(|one| one.day + days > today) {
            bikes += one.bikes;
            needed += one.needed[material];
        }
        if bikes == 0 {
            return 0.0;
        }
        needed as f64 / bikes as f64 / a_usual_bike(&stock.materials, material) - 1.0
    }
}

/// What a bike needs of it on average, if all models are asked for equally, and all colours.
fn a_usual_bike(materials: &[MaterialNumbers], material: usize) -> f64 {
    let about = &materials[material];
    let of_all: u64 = about.needs.iter().sum();
    // A paint in colours is one material for each, all at the same step.
    let is_a_colour = |other: &&MaterialNumbers| other.colour.is_some() && other.step == about.step;
    let colours = materials.iter().filter(is_a_colour).count();
    let colours = if about.colour.is_some() { colours } else { 1 };
    of_all as f64 / about.needs.len() as f64 / colours as f64
}
