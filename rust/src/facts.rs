//! What can be worked out from what whoever chooses may see. For any rule to use.

use crate::factory::Factory;
use crate::floor::{Bike, BikeState};

/// The work left on a bike that waits, in base minutes: at speed 1.0, whoever does it.
pub struct WorkLeft {
    /// At the step it waits for. Of a paused job, only the rest.
    pub here: f64,
    /// At that step and all the later ones.
    pub in_all: f64,
}

/// `None` for a bike that is not waiting: it is in work or finished.
pub fn work_left(factory: &Factory, bike: &Bike) -> Option<WorkLeft> {
    let base_minutes = &factory.numbers.base_minutes[bike.order.model];
    let quantity = bike.order.quantity as f64;
    let (step, here) = match bike.state {
        BikeState::WaitingFor { step } => (step, base_minutes[step]? * quantity),
        BikeState::Paused {
            step,
            minutes_left,
            worker,
        } => {
            // 10 minutes left to a worker of speed 1.2 are 12 minutes at speed 1.0.
            let speed = factory.numbers.workers[worker].speeds[step]?;
            (step, minutes_left as f64 * speed)
        }
        BikeState::InWork { .. } | BikeState::Finished { .. } => return None,
    };
    // `flatten` skips the steps this model does not need.
    let later: f64 = base_minutes[step + 1..].iter().flatten().sum();
    Some(WorkLeft {
        here,
        in_all: here + later * quantity,
    })
}
