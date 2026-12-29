//! The factory floor at one moment: all that whoever chooses may see.

use crate::carts::Ride;
use crate::conversion::Conversion;
use crate::factory::{Factory, Order};
use crate::large::Loading;
use crate::reputation::MINUTES_PER_WEEK;
use crate::stock::InStock;

/// Everything that whoever chooses may see. The real length of a job, the orders still to come
/// and the breakdowns still to come are not in here, so no rule can use them by accident.
#[derive(Clone, Debug)]
pub struct Floor {
    /// Minutes since the first morning of the run.
    pub now: u64,
    /// The closing of the last day that can bring orders. A factory knows on Friday that nothing new
    /// comes on Saturday. It is planned: that the last such days happen to bring none, nobody knows.
    pub orders_end: u64,
    /// The last closing of the run. From then on nobody works any more.
    pub closes: u64,
    /// What this season brings, in percent of what is usual (D-072). Everybody in a factory knows
    /// that. With `orders_end` it is all that is known of the orders to come. 100 where they don't go
    /// up and down.
    pub season: u64,
    /// In points, since the last Monday morning (D-066). Always 100 in a factory without that rule.
    pub reputation: f64,
    /// In order of arrival.
    pub bikes: Vec<Bike>,
    /// The places in `bikes` of those that are still to finish, also in order of arrival. Late in a
    /// week most bikes are finished, and looking at all of them at every choice takes long.
    pub unfinished: Vec<usize>,
    pub machines: Vec<Machine>,
    pub worker_is_busy: Vec<bool>,
    /// Who works here this week, and who next week: everybody but the seasonal people who are not asked for
    /// (D-073), or not yet.
    pub works: [Vec<bool>; 2],
    /// Who is ill today. For how long, nobody knows (D-070).
    pub is_ill: Vec<bool>,
    /// When the job of each busy worker should be over, as planned. It can take longer: then this is past.
    /// Means nothing for one who isn't busy.
    pub worker_until: Vec<u64>,
    /// Until when each mechanic last works outside the shift: stays, or was called in (D-051). `None`: never
    /// yet.
    pub worked_until: Vec<Option<u64>>,
    /// The waiting area before each step.
    pub areas: Vec<Area>,
    /// The job at a large machine that is being put together now (D-063). Nobody can choose anything
    /// else before it starts.
    pub loading: Option<Loading>,
    /// Empty in a factory without carts.
    pub carts: Vec<Cart>,
    /// Each material of the factory file. Empty in a factory without stock.
    pub stock: Vec<InStock>,
    /// LAB: the rules that the carts follow now.
    pub rules: CartRules,
    /// LAB: bikes were put elsewhere at least once in this run.
    pub ever_elsewhere: bool,
}

/// LAB (DBF-1512). All 0 is the rule of D-035.
#[derive(Clone, Copy, Debug, Default, PartialEq)]
pub struct CartRules {
    /// Which bike is fetched first, see `carts::priority`.
    pub first: u8,
    /// Where a bike goes whose area is full. 0: it stays on its machine. 1: beside its machine.
    /// 2: into another area. 3: beside, and into another area as soon as it stands in the way there.
    pub put: u8,
    /// Another area must have more free places than this, after it. At least 1, or all could stand still.
    /// 150: half of its places.
    pub keep: u8,
    /// Not 0: another order among equally close bikes. A rule that means nothing, to see what luck brings.
    pub luck: u64,
    /// Who gets a place that becomes free before a full step. 0: who has waited the longest. 1: the closest
    /// deadline. 2: a rush order. 3, before Paint: a colour that a machine there has now. 4, before Paint: the
    /// colour that most bikes there have. 5: a bike that stands in another area, before one that blocks its machine.
    pub gets: u8,
    /// Only bikes that go to these steps may stand beside: bit 4 is step 4. 0: all.
    pub steps: u16,
}

impl Floor {
    /// Is this worker here now, at work or free?
    pub fn is_there(&self, factory: &Factory, worker: usize) -> bool {
        self.works[0][worker]
            && !self.is_ill[worker]
            && factory.numbers.workers[worker].shift.includes(self.now)
    }

    /// The first minute from this one on when this worker is here, as far as anybody knows. `None`: not
    /// this week, nor in the next one, or ill now.
    pub fn next_there(&self, factory: &Factory, worker: usize, minute: u64) -> Option<u64> {
        if self.is_ill[worker] {
            return None;
        }
        let shift = &factory.numbers.workers[worker].shift;
        let next = if shift.includes(minute) {
            minute
        } else {
            shift.next_start(minute)
        };
        let monday = (self.now / MINUTES_PER_WEEK + 1) * MINUTES_PER_WEEK;
        if next < monday && self.works[0][worker] {
            return Some(next);
        }
        self.works[1][worker].then_some(next.max(monday + shift.start))
    }

    /// The first bike that is done and still on this machine only because its exit spot was full.
    pub fn waits_for_the_spot(&self, here: usize) -> Option<usize> {
        let waits = |&bike: &usize| match self.bikes[bike].state {
            BikeState::OnTheWay { machine, leg, .. } => machine == here && leg == Leg::Machine,
            _ => false,
        };
        self.unfinished.iter().copied().find(waits)
    }

    /// The last bike before this one that is equal to it: which of the two is started makes no
    /// difference. All that can be seen of them is the same: the whole order, the step they wait for,
    /// whether they have its material and, of a stopped job, what is left and who had started it. How
    /// long their jobs will really take can differ. Nobody knows that, and it is not looked at here.
    pub fn equal_before(&self, place: usize) -> Option<usize> {
        let bike = &self.bikes[place];
        let mut earlier = bike.same_order_before;
        let seen = |bike: &Bike| (bike.state, bike.has_material_until);
        while let Some(other) = earlier
            && seen(&self.bikes[other]) != seen(bike)
        {
            earlier = self.bikes[other].same_order_before;
        }
        earlier
    }
}

/// Where bikes wait for one step (D-030).
#[derive(Clone, Debug)]
pub struct Area {
    /// How many bikes fit. `None`: no limit.
    pub places: Option<usize>,
    /// How many are here, or on their way with a place kept here: `BikeState` says which. More than
    /// `places` if some were put aside because their machine broke. An order waits on paper until its
    /// first job starts, so it is not counted before that.
    pub taken: usize,
    /// The bikes that are blocked on a machine because no place here is free, as places in
    /// `Floor::bikes`. The first one gets the next place.
    pub blocked: Vec<usize>,
    /// LAB: bikes that have to come here and have no place here yet, but are off their machine.
    pub elsewhere: Vec<usize>,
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
    /// The last bike before it whose order says exactly the same, as its place in `Floor::bikes`.
    pub same_order_before: Option<usize>,
    /// The material of all steps before this one was taken out of the warehouse for it. So it has that
    /// for the step it waits for if its machine broke before the work began. Always 0 in a
    /// factory without stock.
    pub has_material_until: usize,
    pub state: BikeState,
    /// LAB: the area of another step where it has a place, or stands.
    pub via: Option<usize>,
    /// LAB: since when it wants a place before its next step.
    pub asks_since: u64,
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
    /// `planned_end`: when the job should be over, change of colour included. When it really is,
    /// nobody knows. `step` is the last one of the job and `speed` that of the slowest person at it.
    /// The machine works like so many ordinary ones on each of its bikes: `counts_for`.
    InWork {
        step: usize,
        speed: f64,
        counts_for: f64,
        planned_end: u64,
    },
    /// Done at this machine since that minute, but still on it: the area before its next step is
    /// full.
    Blocked {
        machine: usize,
        next_step: usize,
        since: u64,
    },
    /// Done at this machine, and a place before its next step is kept for it. A cart brings it there
    /// (D-035). It can only be started once it has arrived: then it is `WaitingFor` that step.
    OnTheWay {
        machine: usize,
        next_step: usize,
        leg: Leg,
    },
    /// Its machine broke in the middle of a job. Everybody can see how much is left:
    /// `minutes_left` for a worker as fast as `worker`, the slowest one who was at it. `None`: at speed
    /// 1.0, where nobody knows how fast people are. `large` says at which large machine that was,
    /// `None` at an ordinary one: see large.rs.
    Paused {
        step: usize,
        minutes_left: u64,
        worker: Option<usize>,
        large: Option<usize>,
    },
    Finished {
        minute: u64,
    },
    /// The reputation was too low for this customer, who went somewhere else (D-066). Nobody in the
    /// factory ever hears of it. It only keeps its place in the list, so that every bike has the same
    /// place in all runs with these orders.
    NeverCame,
}

/// How far a bike on its way has come.
#[derive(Clone, Copy, Debug, PartialEq)]
pub enum Leg {
    /// Still on the machine, which it blocks: the bike before it stands on the exit spot.
    Machine,
    /// On the exit spot since that minute. The machine is free. `cart` is the one that is coming
    /// for it, if there is one already.
    ExitSpot { since: u64, cart: Option<usize> },
    /// On this cart. `Floor::carts` says when it arrives.
    Cart(usize),
    /// LAB: on the exit spot, without a place anywhere. No cart comes.
    Beside,
    /// LAB: in the area `Bike::via`. `ready`: it has a place before its next step now.
    Area { since: u64, ready: bool, cart: Option<usize> },
}

#[derive(Clone, Debug)]
pub struct Cart {
    /// It stands in the waiting area before this step, where it unloaded. `None`: at the door IN,
    /// where all carts begin. While it drives: where it set out from.
    pub before_step: Option<usize>,
    pub ride: Option<Ride>,
    /// The bikes that ride along with that of the ride, from the same large machine to the same step.
    pub others: Vec<usize>,
}

#[derive(Clone, Debug)]
pub struct Machine {
    /// Another one than usual after a conversion. While it is being converted: already the new one.
    pub step: usize,
    pub state: MachineState,
    /// The last colour painted. Always `None` for a machine that doesn't paint.
    pub colour: Option<usize>,
    /// The bikes that stand beside it until a cart fetches them. There is room for as many as the
    /// machine does at once: one, if it is no large machine.
    pub exit_spot: Vec<usize>,
    /// How many bikes are on it: in work, or done and stuck. It can only start again with none.
    pub bikes_on_it: usize,
    /// While it is `InWork`: when that should be over, like `Floor::worker_until`.
    pub until: u64,
}

#[derive(Clone, Copy, Debug, PartialEq)]
pub enum MachineState {
    Free,
    InWork,
    /// Its bike is done but can't leave: no place before its next step is free, or its exit spot is
    /// full. Of several bikes, at least one can't leave. A blocked machine that breaks is `Broken`, and the state of the bike still says
    /// where it is.
    Blocked,
    Broken(Broken),
    /// A mechanic turns it into a machine for another step, until this minute (D-048).
    Converting {
        conversion: Conversion,
        until: u64,
    },
    /// Taken down, and set up on another square until this minute (`changes.rs`).
    Moving {
        until: u64,
    },
    /// Not in the hall: bought and not delivered yet, or sold. Its step is `NO_STEP`.
    Away,
}

impl MachineState {
    /// It doesn't work: broken, or still being converted or moved.
    pub fn is_out(&self) -> bool {
        matches!(
            self,
            MachineState::Broken(_) | MachineState::Converting { .. } | MachineState::Moving { .. }
        )
    }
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

impl Broken {
    /// The mechanic's work that is left at this minute, also in the middle of it.
    pub fn work_left(&self, now: u64) -> u64 {
        // `saturating_sub` stops at 0: whoever was called in may still be on the way.
        let done = |at_work: MechanicAtWork| now.saturating_sub(at_work.since);
        self.minutes_left - self.mechanic.map_or(0, done)
    }
}

#[derive(Clone, Copy, Debug, PartialEq)]
pub struct MechanicAtWork {
    pub mechanic: usize,
    /// Later than now if he was called in and is on the way.
    pub since: u64,
    /// It is not his shift: he stays, or was called in, and goes home when this repair is done (D-051).
    pub until_done: bool,
}
