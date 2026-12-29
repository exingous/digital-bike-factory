//! May a finished bike wait beside its machine when the area before its next step is full (D-075)? Somebody
//! says it every morning for the whole factory. Here is what one can look at for that. What happens to the
//! bikes then is in `simulator.rs`.

use crate::floor::{Floor, MachineState};

/// What a boss would look at in the morning. `CART_FACTS` are made of it.
pub struct Morning {
    pub season: u64,
    /// Of all places in the waiting areas, the share that is taken. Areas without a limit don't count.
    pub places_taken: f64,
    /// Of the machines in the hall, the share that stands still with a finished bike on it.
    pub blocked: f64,
}

impl Morning {
    pub fn new(floor: &Floor) -> Morning {
        let limited = floor
            .areas
            .iter()
            .filter_map(|area| Some((area.taken, area.places?)));
        let (taken, places) = limited.fold((0, 0), |(all_taken, all), (taken, places)| {
            (all_taken + taken, all + places)
        });
        let machines = floor.machines.iter();
        let there = machines.filter(|machine| machine.state != MachineState::Away);
        let blocked = there.clone().filter(|it| it.state == MachineState::Blocked);
        Morning {
            season: floor.season,
            places_taken: taken as f64 / places.max(1) as f64,
            blocked: blocked.count() as f64 / there.count().max(1) as f64,
        }
    }
}
