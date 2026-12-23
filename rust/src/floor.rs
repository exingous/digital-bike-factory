//! The factory floor at one moment: all that whoever chooses may see.

use crate::factory::Order;

/// Everything that whoever chooses may see. The real length of a job, the orders still to come
/// and the breakdowns still to come are not in here, so no rule can use them by accident.
#[derive(Clone, Debug)]
pub struct Floor {
    /// Minutes since the first morning of the run.
    pub now: u64,
    /// In order of arrival.
    pub bikes: Vec<Bike>,
    /// The places in `bikes` of those that are not finished, also in order of arrival. Late in a
    /// week most bikes are finished, and looking at all of them at every choice takes long.
    pub unfinished: Vec<usize>,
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
    WaitingFor {
        step: usize,
    },
    InWork {
        step: usize,
    },
    /// Its machine broke in the middle of a job. Everybody can see how much is left:
    /// `minutes_left` for a worker as fast as `worker`, who had started it.
    Paused {
        step: usize,
        minutes_left: u64,
        worker: usize,
    },
    Finished {
        minute: u64,
    },
}

#[derive(Clone, Debug)]
pub struct Machine {
    pub state: MachineState,
    /// The last colour painted. Always `None` for a machine that doesn't paint.
    pub colour: Option<usize>,
}

#[derive(Clone, Copy, Debug, PartialEq)]
pub enum MachineState {
    Free,
    InWork,
    Broken(Broken),
}

/// What everybody knows as soon as a machine breaks (D-023).
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Broken {
    pub since: u64,
    /// Small, medium or large, as its place in the factory file.
    pub size: usize,
    /// Nobody can repair it before this minute. Without a part to wait for, it is `since`.
    pub part_arrives: u64,
    /// The mechanic's work that is left. While a mechanic is there: what was left on arrival.
    pub minutes_left: u64,
    pub mechanic: Option<MechanicAtWork>,
}

#[derive(Clone, Copy, Debug, PartialEq)]
pub struct MechanicAtWork {
    pub mechanic: usize,
    pub since: u64,
}
