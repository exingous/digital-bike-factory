//! The factory floor at one moment: all that whoever chooses may see.

use crate::factory::{Factory, Order};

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
    /// The waiting area before each step.
    pub areas: Vec<Area>,
}

impl Floor {
    /// Also true for a machine that broke after its bike was done.
    pub fn holds_a_blocked_bike(&self, here: usize) -> bool {
        let mut blocked = self.areas.iter().flat_map(|area| &area.blocked);
        blocked.any(|&bike| match self.bikes[bike].state {
            BikeState::Blocked { machine, .. } => machine == here,
            _ => false,
        })
    }
}

/// Where bikes wait for one step (D-030).
#[derive(Clone, Debug)]
pub struct Area {
    /// How many bikes fit. `None`: no limit.
    pub places: Option<usize>,
    /// How many are here. More than `places` if some were put aside because their machine broke.
    /// An order waits on paper until its first job starts, so it is not counted before that.
    pub taken: usize,
    /// The bikes that are blocked on a machine because this area is full, as places in
    /// `Floor::bikes`. The first one gets the next place.
    pub blocked: Vec<usize>,
}

impl Area {
    pub fn has_room(&self) -> bool {
        self.places.is_none_or(|places| self.taken < places)
    }
}

/// One order on the floor: one bike, or two that move together (D-010).
#[derive(Clone, Debug)]
pub struct Bike {
    /// The place of its order in the day file.
    pub number: usize,
    pub order: Order,
    pub state: BikeState,
}

impl Bike {
    /// Does it take a place in a waiting area? An order that nobody has started is only on paper.
    pub fn stands_in_area(&self, factory: &Factory) -> bool {
        match self.state {
            BikeState::WaitingFor { step } => factory.next_step(self.order.model, 0) != Some(step),
            BikeState::Paused { .. } => true,
            _ => false,
        }
    }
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
    /// Done at this machine since that minute, but still on it: the area before its next step is
    /// full.
    Blocked {
        machine: usize,
        next_step: usize,
        since: u64,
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
    /// Its bike is done and has nowhere to go. A blocked machine that breaks is `Broken`, and the
    /// state of the bike still says where it is.
    Blocked,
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
