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

/// A cart that fetches a bike at a machine and brings it to the area before its next step. All of it
/// is known as soon as the cart sets out. Those that stand beside a large machine for the same step
/// ride along: see `who_rides_along`.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Ride {
    pub cart: usize,
    pub bike: usize,
    pub machine: usize,
    pub next_step: usize,
    /// LAB: it stands in the area before this step, and not at `machine`.
    pub from_area: Option<usize>,
    /// LAB: the area where it is put.
    pub to_area: usize,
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
type Rank = (u64, u64, u64, u64, u64);

/// LAB: mixes two numbers, for an order that means nothing.
fn mixed(number: u64, luck: u64) -> u64 {
    if luck == 0 {
        return number;
    }
    let mut x = number.wrapping_add(luck.wrapping_mul(0x9E37_79B9_7F4A_7C15));
    x = (x ^ (x >> 30)).wrapping_mul(0xBF58_476D_1CE4_E5B9);
    x = (x ^ (x >> 27)).wrapping_mul(0x94D0_49BB_1331_11EB);
    x ^ (x >> 31)
}

/// LAB: the lowest is fetched first, whatever the distance.
fn priority(floor: &Floor, waiting: &[u64], bike: usize, place: usize, next_step: usize, since: u64) -> u64 {
    let order = &floor.bikes[bike].order;
    let in_area = floor.bikes[bike].via.is_some() && matches!(floor.bikes[bike].state, BikeState::OnTheWay { leg: Leg::Area { .. }, .. });
    // Is the machine stuck because this bike stands there? Not from an area.
    let blocks = !in_area && floor.waits_for_the_spot(place).is_some();
    let machines = floor.machines.iter().filter(|machine| machine.step == next_step);
    let idle = || waiting[next_step] == 0 && machines.clone().any(|machine| machine.state == crate::floor::MachineState::Free);
    match floor.rules.first {
        0 => 0,
        1 => since,
        2 => order.deadline,
        3 => !order.rush as u64,
        4 => !blocks as u64,
        5 => !idle() as u64,
        6 => 2 * !blocks as u64 + !idle() as u64,
        7 => waiting[next_step] * 100 / machines.count().max(1) as u64,
        _ => {
            // How soon the machine needs the spot.
            let machine = &floor.machines[place];
            match machine.state {
                _ if in_area => 1_000_000,
                _ if blocks => 0,
                crate::floor::MachineState::InWork => machine.until.saturating_sub(floor.now),
                _ => 1_000_000,
            }
        }
    }
}

/// The next cart to set out now, or `None` if no cart is idle or no bike waits for one: of all
/// idle carts and waiting bikes, the two that are the closest. Of equal ones, the bike that has
/// stood on its exit spot the longest, then the bike that arrived first, then the first cart.
pub fn next_ride(factory: &Factory, floor: &Floor) -> Option<Ride> {
    let carts = factory.carts.as_ref()?;
    let metres = &carts.map.metres;
    // Its rank, and between which machine and which step.
    let mut best: Option<(Rank, usize, usize, Option<usize>)> = None;
    if floor.carts.iter().all(|cart| cart.ride.is_some()) {
        return None;
    }
    let mut waiting = vec![0; floor.areas.len()];
    if matches!(floor.rules.first, 5..=7) {
        for &bike in &floor.unfinished {
            if let BikeState::WaitingFor { step } = floor.bikes[bike].state
                && floor.bikes[bike].stands_in_area(factory)
            {
                waiting[step] += 1;
            }
        }
    }
    let spots = floor.machines.iter().enumerate();
    let on_spots = spots.flat_map(|(n, it)| it.exit_spot.iter().map(move |b| (n, b)));
    let in_areas = floor.areas.iter().flat_map(|area| area.elsewhere.iter()).map(|b| (usize::MAX, b));
    for (spot, &bike) in on_spots.chain(in_areas) {
        let (next_step, since, machine, from_area) = match floor.bikes[bike].state {
            BikeState::OnTheWay {
                next_step,
                leg: Leg::ExitSpot { since, cart: None },
                ..
            } if spot != usize::MAX => (next_step, since, spot, None),
            BikeState::OnTheWay {
                next_step,
                leg: Leg::Area { since, ready: true, cart: None },
                ..
            } if spot == usize::MAX => {
                let area = floor.bikes[bike].via.expect("it stands in one");
                (next_step, since, carts.map.area(area), Some(area))
            }
            _ => continue, // a cart is already coming for it
        };
        let first = priority(floor, &waiting, bike, machine, next_step, since);
        for (cart, this) in floor.carts.iter().enumerate() {
            if this.ride.is_some() {
                continue;
            }
            let here = match this.before_step {
                Some(step) => carts.map.area(step),
                None => carts.map.entrance(),
            };
            let luck = floor.rules.luck;
            let since = if luck == 0 { since } else { mixed(bike as u64, luck) };
            let rank = (first, metres[here][machine], since, bike as u64, mixed(cart as u64, luck));
            if best.is_none_or(|(first, ..)| rank < first) {
                best = Some((rank, machine, next_step, from_area));
            }
        }
    }
    let ((_, empty_metres, _, bike, cart), machine, next_step, from_area) = best?;
    let bike = bike as usize;
    let cart = (0..floor.carts.len()).find(|&c| mixed(c as u64, floor.rules.luck) == cart)?;
    let to_area = if from_area.is_some() { next_step } else { floor.bikes[bike].via.unwrap_or(next_step) };
    let loaded_metres = metres[machine][carts.map.area(to_area)];
    Some(Ride {
        cart,
        bike,
        machine,
        next_step,
        from_area,
        to_area,
        empty_metres,
        loaded_metres,
        // LAB: a cart that stands beside a bike in an area needs a minute too.
        fetches: floor.now + carts.minutes(empty_metres).max(1),
        // Both ways together, then rounded up: 1.2 and 1.3 minutes are 3 minutes, not 4.
        arrives: floor.now + carts.minutes(empty_metres + loaded_metres),
    })
}

/// The other bikes that this cart takes: all that stand on the same exit spot, go to the same step and
/// have no cart yet. So 12 bikes that leave a tunnel together need one cart, not twelve.
pub fn who_rides_along(floor: &Floor, ride: &Ride) -> Vec<usize> {
    if ride.from_area.is_some() || ride.to_area != ride.next_step {
        return Vec::new();
    }
    let rides_along = |&&bike: &&usize| {
        let BikeState::OnTheWay { next_step, leg, .. } = floor.bikes[bike].state else {
            return false;
        };
        let has_no_cart = matches!(leg, Leg::ExitSpot { cart: None, .. });
        bike != ride.bike && next_step == ride.next_step && has_no_cart && floor.bikes[bike].via.is_none()
    };
    let there = floor.machines[ride.machine].exit_spot.iter();
    there.filter(rides_along).copied().collect()
}
