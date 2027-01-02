//! Which cart fetches which bike, and how long that takes (D-035). A fixed rule: whoever chooses the
//! jobs does not choose for the carts. It works from the factory and the floor only, so everybody
//! who sees the floor can know where the carts go next.

use crate::factory::Factory;
use crate::floor::{BikeState, Floor, Leg};
use crate::map::{Drawing, FloorMap, sentences};

/// What the factory file says about the carts. They need a map to drive on.
#[derive(Clone)]
#[cfg_attr(feature = "python", derive(pyo3::FromPyObject), pyo3(from_item_all))]
pub struct CartNumbers {
    pub number: usize,
    pub metres_per_minute: u64,
    pub map: Drawing,
}

/// The carts of a factory, ready to be used.
#[derive(Clone)]
pub struct Carts {
    pub number: usize,
    metres_per_minute: u64,
    pub map: FloorMap,
}

impl Carts {
    pub fn new(numbers: &CartNumbers) -> Result<Carts, String> {
        if numbers.number == 0 || numbers.metres_per_minute == 0 {
            return Err("without a cart, or with carts that stand still, no bike arrives".into());
        }
        Ok(Carts {
            number: numbers.number,
            metres_per_minute: numbers.metres_per_minute,
            map: FloorMap::new(&numbers.map).map_err(sentences)?,
        })
    }

    /// Whole minutes, rounded up. At least 1: two things on the map are never 0 m apart.
    fn minutes(&self, metres: u64) -> u64 {
        metres.div_ceil(self.metres_per_minute)
    }

    /// What to expect of the way from one of these machines to the area before a step, for a bike
    /// whose cart comes from any waiting area, each as likely. The cart that really comes is mostly a
    /// closer one, but sometimes all are busy and the bike waits: together about as long.
    pub fn usual_minutes(&self, machines: &[usize], next_step: usize) -> f64 {
        let metres = &self.map.metres;
        let to = self.map.area(next_step);
        let mut minutes = Vec::new();
        for &machine in machines {
            for from in self.map.areas() {
                minutes.push(self.minutes(metres[from][machine] + metres[machine][to]) as f64);
            }
        }
        minutes.iter().sum::<f64>() / minutes.len() as f64
    }
}

/// For each square of the map, what a cart drives for one bike of a machine that stands there: empty to it
/// from any waiting area, each as likely (as in `usual_minutes`), and with the bike to the area of its next
/// step. `next`: for each model that needs the step of the machine, the step after it, `None` if the bike is
/// done then, and no cart comes. `None` for a square that no cart reaches.
pub fn ride_metres(map: &FloorMap, next: &[Option<usize>]) -> Vec<Vec<Option<f64>>> {
    let to_squares: Vec<_> = map
        .areas()
        .map(|area| map.metres_to_squares(area))
        .collect();
    let (rows, columns) = map.size();
    let there = |row: usize, column: usize| -> Option<f64> {
        let from_each = to_squares.iter().map(|it| it[row][column]);
        let empty = from_each.sum::<Option<u64>>()? as f64 / to_squares.len() as f64;
        let mut all = 0.0;
        for &step in next.iter().flatten() {
            all += empty + to_squares[step][row][column]? as f64;
        }
        Some(all / next.len().max(1) as f64)
    };
    let row = |row| (0..columns).map(|column| there(row, column)).collect();
    (0..rows).map(row).collect()
}

/// A cart that fetches a bike at a machine and brings it to the area before its next step. All of it
/// is known as soon as the cart sets out. Those that stand beside a large machine for the same step
/// ride along: see `who_rides_along`.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Ride {
    pub cart: usize,
    pub bike: usize,
    pub machine: usize,
    pub next_step: usize,
    /// From where the cart stood to the machine.
    pub empty_metres: u64,
    /// From the machine to the area, with the bike.
    pub loaded_metres: u64,
    /// The minute it takes the bike, and the exit spot is empty again.
    pub fetches: u64,
    /// The minute the bike can be started, and the cart is free again.
    pub arrives: u64,
}

/// Metres to the bike, since when it stands there, the bike, the cart. The lowest is the best. Rust
/// compares from left to right: a number only counts if all before it are equal.
type Rank = (u64, u64, usize, usize);

/// The next cart to set out now, or `None` if no cart is idle or no bike waits for one: of all
/// idle carts and waiting bikes, the two that are the closest. Of equal ones, the bike that has
/// stood on its exit spot the longest, then the bike that arrived first, then the first cart.
pub fn next_ride(factory: &Factory, floor: &Floor) -> Option<Ride> {
    let carts = factory.carts.as_ref()?;
    let metres = &carts.map.metres;
    // Its rank, and between which machine and which step.
    let mut best: Option<(Rank, usize, usize)> = None;
    let spots = floor.machines.iter().enumerate();
    for (machine, &bike) in spots.flat_map(|(n, it)| it.exit_spot.iter().map(move |b| (n, b))) {
        let BikeState::OnTheWay {
            next_step,
            leg: Leg::ExitSpot { since, cart: None },
            ..
        } = floor.bikes[bike].state
        else {
            continue; // a cart is already coming for it
        };
        for (cart, this) in floor.carts.iter().enumerate() {
            if this.ride.is_some() {
                continue;
            }
            let here = match this.before_step {
                Some(step) => carts.map.area(step),
                None => carts.map.entrance(),
            };
            let rank = (metres[here][machine], since, bike, cart);
            if best.is_none_or(|(first, ..)| rank < first) {
                best = Some((rank, machine, next_step));
            }
        }
    }
    let ((empty_metres, _, bike, cart), machine, next_step) = best?;
    let loaded_metres = metres[machine][carts.map.area(next_step)];
    Some(Ride {
        cart,
        bike,
        machine,
        next_step,
        empty_metres,
        loaded_metres,
        fetches: floor.now + carts.minutes(empty_metres),
        // Both ways together, then rounded up: 1.2 and 1.3 minutes are 3 minutes, not 4.
        arrives: floor.now + carts.minutes(empty_metres + loaded_metres),
    })
}

/// The other bikes that this cart takes: all that stand on the same exit spot, go to the same step and
/// have no cart yet. So 12 bikes that leave a tunnel together need one cart, not twelve.
pub fn who_rides_along(floor: &Floor, ride: &Ride) -> Vec<usize> {
    let rides_along = |&&bike: &&usize| {
        let BikeState::OnTheWay { next_step, leg, .. } = floor.bikes[bike].state else {
            return false;
        };
        let has_no_cart = matches!(leg, Leg::ExitSpot { cart: None, .. });
        bike != ride.bike && next_step == ride.next_step && has_no_cart
    };
    let there = floor.machines[ride.machine].exit_spot.iter();
    there.filter(rides_along).copied().collect()
}
