//! The factory floor at one moment: all that whoever chooses may see.

use crate::factory::Order;

/// Everything that whoever chooses may see. The real length of a job and the orders still to
/// come are not in here, so no rule can use them by accident.
#[derive(Clone, Debug)]
pub struct Floor {
    /// Minutes since the factory opened.
    pub now: u64,
    /// In order of arrival.
    pub bikes: Vec<Bike>,
    pub machines: Vec<Machine>,
    pub worker_is_busy: Vec<bool>,
}

/// One order on the floor: one bike, or two that move together (D-010).
#[derive(Clone, Debug)]
pub struct Bike {
    /// The place of its order in the day file.
    pub number: usize,
    pub order: Order,
    pub state: BikeState,
}

/// A bike is in exactly one of these states; each one carries its own detail.
#[derive(Clone, Copy, Debug, PartialEq)]
pub enum BikeState {
    WaitingFor { step: usize },
    InWork { step: usize },
    Finished { minute: u64 },
}

#[derive(Clone, Debug)]
pub struct Machine {
    pub is_busy: bool,
    /// The last colour painted. Always `None` for a machine that doesn't paint.
    pub colour: Option<usize>,
}
