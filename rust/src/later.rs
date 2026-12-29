//! What is known about the next hours, for whoever can wait on purpose (waiting.rs): would this
//! job or this repair be better later? Only plans count: when a job should be over, where a
//! bike goes next, when a part comes. How long it will really take, what breaks and which orders
//! come is in nobody's plan.

use crate::choices::{Repair, Trio, broken_machines};
use crate::factory::Factory;
use crate::facts::{Job, Mending, Moment};
use crate::floor::{BikeState, Floor, Leg, MachineState};
use crate::stock::InStock;

const HOUR: f64 = 60.0;
/// Nothing to wait for.
const NEVER: f64 = f64::INFINITY;

/// What is known about starting a job later than now. Times are in minutes from now, and `NEVER`
/// if there is no such thing.
pub struct Later {
    pub job: Job,
    /// How long the change of colour takes.
    pub colour_change: f64,
    /// Until another machine that has the colour of this bike already is free.
    pub right_colour_in: f64,
    /// Until a bike comes here in the colour that would be lost.
    pub lost_colour_in: f64,
    /// How much faster the best colleague is who is free within the hour. 0 if nobody is faster.
    pub faster_colleague: f64,
    /// Of the bikes that come here within the hour: their points, less if they have time to spare.
    pub pressing_soon: f64,
    /// Share of the machine that the bikes which are here leave empty.
    pub empty: f64,
    /// Share of it that bikes on their way here could still fill, and until the first of them is
    /// here.
    pub can_be_filled: f64,
    pub next_that_fits_in: f64,
    /// The large machine that this worker could work at the soonest, if it is not the one of this
    /// job.
    pub elsewhere: LargeSoon,
}

/// A large machine, and the bikes that wait for it.
#[derive(Clone, Copy)]
pub struct LargeSoon {
    machine: usize,
    step: usize,
    /// How many people it still lacks. Below 0 if more of them are free than it needs.
    pub lacks: f64,
    /// Until it is free, and enough people who know it.
    pub starts_in: f64,
    /// Share of it that the bikes fill which wait here and fit together.
    pub filled: f64,
}

/// What is known about starting a repair later than now.
pub struct RepairLater {
    pub repair: Mending,
    /// Minutes of it that this mechanic can't do before the shift ends.
    pub after_the_shift: f64,
    /// Until the part of the next broken machine is there, and the work to come at the step of
    /// that one.
    pub next_part_in: f64,
    pub work_to_come_there: f64,
}

/// A bike that is not here yet: the step that it does now, the one it comes to, and in how many
/// minutes.
struct Coming {
    bike: usize,
    done: usize,
    step: usize,
    minutes: f64,
}

/// Bikes of the same model and colour that wait for the same step.
struct Alike {
    step: usize,
    first: usize,
    bikes: usize,
}

/// The next hours, worked out once for all the options of one choice.
pub struct Ahead<'a> {
    factory: &'a Factory,
    floor: &'a Floor,
    moment: &'a Moment<'a>,
    /// Until each worker and each machine is free.
    workers: Vec<f64>,
    machines: Vec<f64>,
    coming: Vec<Coming>,
    large: Vec<LargeSoon>,
}

impl<'a> Ahead<'a> {
    pub fn new(factory: &'a Factory, floor: &'a Floor, moment: &'a Moment<'a>) -> Ahead<'a> {
        let now = floor.now;
        let free_in = |worker: usize| {
            let is_busy = floor.worker_is_busy[worker];
            let then = if is_busy {
                now + ends_in(floor, floor.worker_until[worker])
            } else {
                now
            };
            let there = floor.next_there(factory, worker, then);
            there.map_or(NEVER, |then| (then - now) as f64)
        };
        let mut ahead = Ahead {
            factory,
            floor,
            moment,
            workers: (0..floor.worker_is_busy.len()).map(free_in).collect(),
            machines: machines_free_in(floor, moment.minutes_out()),
            coming: Vec::new(),
            large: Vec::new(),
        };
        // Bikes of a run are in the same state: if the first of them doesn't come, none does.
        let runs = moment.runs().iter();
        let coming = runs.flat_map(|run| run.iter().map_while(|&bike| ahead.comes(bike)));
        ahead.coming = coming.collect();
        if factory.has_large_machines() {
            ahead.large = ahead.large_machines_soon(&alike(factory, floor, moment.runs()));
        }
        ahead
    }

    /// `None` for a bike that waits somewhere already.
    fn comes(&self, place: usize) -> Option<Coming> {
        let bike = &self.floor.bikes[place];
        let now = self.floor.now;
        let model = bike.order.model;
        let (done, step, sets_out_in) = match bike.state {
            BikeState::InWork {
                step, planned_end, ..
            } => {
                let next = self.factory.next_step(model, step + 1)?; // `?`: it was the last one
                (step, next, planned_end.saturating_sub(now))
            }
            BikeState::Blocked { next_step, .. } | BikeState::OnTheWay { next_step, .. } => {
                (self.factory.step_before(model, next_step), next_step, 0)
            }
            _ => return None,
        };
        let ride = match bike.state {
            BikeState::OnTheWay {
                leg:
                    Leg::Cart(cart)
                    | Leg::ExitSpot {
                        cart: Some(cart), ..
                    },
                ..
            } => self.floor.carts[cart].ride,
            _ => None,
        };
        let ways = |step| self.factory.ways_after(step, &bike.order);
        Some(Coming {
            bike: place,
            done,
            step,
            minutes: match ride {
                Some(ride) => (ride.arrives - now) as f64,
                // No cart has set out for it yet: the way takes as long as usual.
                None => sets_out_in as f64 + ways(done) - ways(step),
            },
        })
    }

    fn colour_of(&self, machine: usize, step: usize, bike: usize) -> Option<usize> {
        let order = &self.floor.bikes[bike].order;
        self.factory.colour_from(machine, step, order)
    }

    /// The large machines that bikes wait for. `waiting`: see `alike`.
    ///
    /// Machines of one kind wait for the same bikes and the same people. So that is worked out once for
    /// them: only when the machine itself is free is its own.
    fn large_machines_soon(&self, waiting: &[Alike]) -> Vec<LargeSoon> {
        let (factory, floor) = (self.factory, self.floor);
        let steps_of = |machine: usize| factory.steps_of(machine, &floor.machines[machine]);
        // One machine of each kind, and what was found for it.
        let mut kinds: Vec<(usize, Option<LargeSoon>)> = Vec::new();
        let mut all = Vec::new();
        for machine in 0..floor.machines.len() {
            // The steps too: a machine that was taken out does none.
            let is_like_it = |(other, _): &&(usize, Option<LargeSoon>)| {
                factory.are_alike(floor, *other, machine) && steps_of(*other) == steps_of(machine)
            };
            let found = match kinds.iter().find(is_like_it) {
                Some(&(_, found)) => found,
                None => {
                    let found = self.large_soon(machine, waiting);
                    kinds.push((machine, found));
                    found
                }
            };
            all.extend(found.map(|soon| LargeSoon {
                machine,
                starts_in: soon.starts_in.max(self.machines[machine]),
                ..soon
            }));
        }
        all
    }

    /// `None` for an ordinary machine, and as long as no bike waits for this one. It starts when enough
    /// people are free: whether the machine is, is not looked at here.
    fn large_soon(&self, machine: usize, waiting: &[Alike]) -> Option<LargeSoon> {
        let room = self.factory.bikes_at_once(machine);
        let needs = self.factory.people_needed(machine);
        if room == 1 && needs == 1 {
            return None;
        }
        // The bikes that wait here, by what can go in together.
        let steps = self
            .factory
            .steps_of(machine, &self.floor.machines[machine]);
        let mut kinds: Vec<((usize, Option<usize>), usize)> = Vec::new();
        for alike in waiting.iter().filter(|alike| steps.contains(&alike.step)) {
            let step = alike.step;
            let kind = (step, self.colour_of(machine, step, alike.first));
            match kinds.iter_mut().find(|(other, _)| *other == kind) {
                Some((_, bikes)) => *bikes += alike.bikes,
                None => kinds.push((kind, alike.bikes)),
            }
        }
        // Of equal ones the first: `max_by_key` would take the last.
        let most = kinds.iter().rev().max_by_key(|(_, bikes)| *bikes);
        let &((step, _), bikes) = most?;
        let knows_it = |&worker: &usize| self.factory.speed_at(machine, worker, step).is_some();
        let able = (0..self.workers.len()).filter(knows_it);
        let mut free_in: Vec<f64> = able.map(|worker| self.workers[worker]).collect();
        free_in.sort_by(f64::total_cmp);
        let are_free = free_in.iter().filter(|&&minutes| minutes == 0.0).count();
        let people_in = free_in.get(needs - 1).copied().unwrap_or(NEVER);
        Some(LargeSoon {
            machine,
            step,
            lacks: needs as f64 - are_free as f64,
            starts_in: people_in,
            filled: bikes.min(room) as f64 / room as f64,
        })
    }

    pub fn job(&self, trio: &Trio) -> Later {
        let &Trio {
            worker,
            machine,
            step,
            ..
        } = trio;
        let colour = self.colour_of(machine, step, trio.bike);
        let needs_change = trio.paint_change_minutes > 0;
        let old_colour = self.floor.machines[machine].colour.filter(|_| needs_change);
        let here = || self.coming.iter().filter(|coming| coming.step == step);
        let in_colour = |colour| {
            here().filter(move |coming| self.colour_of(machine, step, coming.bike) == colour)
        };

        let speed = |worker| self.factory.speed_at(machine, worker, step).unwrap_or(0.0);
        let is_soon_free = |&other: &usize| (1.0..=HOUR).contains(&self.workers[other]);
        let colleagues = (0..self.workers.len()).filter(is_soon_free);
        let fastest = colleagues.map(speed).fold(0.0, f64::max);

        let room = self.factory.bikes_at_once(machine);
        let more = room - trio.together;
        let fits = || in_colour(colour).filter(|_| more > 0);
        let knows_it =
            |it: &&LargeSoon| self.factory.speed_at(it.machine, worker, it.step).is_some();
        let others = self.large.iter().filter(|it| it.machine != machine);
        let elsewhere = others
            .filter(knows_it)
            .min_by(|one, other| one.starts_in.total_cmp(&other.starts_in));
        Later {
            job: self.moment.job(trio),
            colour_change: trio.paint_change_minutes as f64,
            right_colour_in: right_colour_in(self.factory, self.floor, &self.machines, trio),
            lost_colour_in: match old_colour {
                Some(_) => soonest(in_colour(old_colour).map(|coming| coming.minutes)),
                None => NEVER,
            },
            faster_colleague: (fastest - speed(worker)).max(0.0),
            pressing_soon: here()
                .filter(|coming| coming.minutes <= HOUR)
                .map(|coming| {
                    let bike = &self.floor.bikes[coming.bike];
                    self.moment.pressing_after(bike, coming.done)
                })
                .sum(),
            empty: more as f64 / room as f64,
            can_be_filled: fits().count().min(more) as f64 / room as f64,
            next_that_fits_in: soonest(fits().map(|coming| coming.minutes)),
            elsewhere: elsewhere.copied().unwrap_or(LargeSoon {
                machine,
                step,
                lacks: 0.0,
                starts_in: NEVER,
                filled: 0.0,
            }),
        }
    }
}

/// The bikes that wait for a step and have the material for it, counted by step, model and colour: for
/// every large machine, those that are alike go in together or not at all.
fn alike(factory: &Factory, floor: &Floor, runs: &[&[usize]]) -> Vec<Alike> {
    let base_minutes = &factory.numbers.base_minutes;
    let (models, steps) = (base_minutes.len(), base_minutes[0].len());
    let mut all: Vec<Alike> = Vec::new();
    // The place in `all` of each step, model and colour that has one: so it is found at once, and not
    // by looking through `all` for each bike.
    let mut places: Vec<Option<usize>> = Vec::new();
    // Mostly one or two materials, or none.
    let is_short = |stock: &&InStock| !stock.missing_for.is_empty();
    let short: Vec<&InStock> = floor.stock.iter().filter(is_short).collect();
    for &run in runs {
        let place = run[0];
        let bike = &floor.bikes[place];
        let (BikeState::WaitingFor { step } | BikeState::Paused { step, .. }) = bike.state else {
            continue;
        };
        // The lists of those without material name each bike. They are in order of arrival, so looking
        // in one is quick.
        let has_it = |place: &&usize| {
            let is_in = |stock: &&InStock| stock.missing_for.binary_search(place).is_ok();
            !short.iter().any(is_in)
        };
        let there = if short.is_empty() {
            run.len()
        } else {
            run.iter().filter(has_it).count()
        };
        if there == 0 {
            continue;
        }
        // Each step, model and colour has a number of its own. 0 stands for no colour.
        let colour = bike.order.colour.map_or(0, |colour| colour + 1);
        let kind = (colour * models + bike.order.model) * steps + step;
        if places.len() <= kind {
            places.resize(kind + 1, None);
        }
        match places[kind] {
            Some(found) => all[found].bikes += there,
            None => {
                places[kind] = Some(all.len());
                all.push(Alike {
                    step,
                    first: place,
                    bikes: there,
                });
            }
        }
    }
    all
}

/// Until this job should be over. One that takes longer than planned can end any minute.
fn ends_in(floor: &Floor, planned: u64) -> u64 {
    planned.max(floor.now + 1) - floor.now
}

/// Until each machine is free. `minutes_out`: how long each one is still broken or converted, see
/// outlook.rs.
pub fn machines_free_in(floor: &Floor, minutes_out: &[f64]) -> Vec<f64> {
    let machines = floor.machines.iter().zip(minutes_out);
    let free_in = machines.map(|(machine, &out)| match machine.state {
        MachineState::Free => 0.0,
        MachineState::InWork => ends_in(floor, machine.until) as f64,
        state if state.is_out() => out,
        _ => NEVER, // blocked, and nobody knows until when. Or not in the hall
    });
    free_in.collect()
}

/// Until a machine is free that has the colour of this bike already. `NEVER` if this job needs no
/// change of colour.
pub fn right_colour_in(factory: &Factory, floor: &Floor, free_in: &[f64], trio: &Trio) -> f64 {
    if trio.paint_change_minutes == 0 {
        return NEVER;
    }
    let order = &floor.bikes[trio.bike].order;
    let colour = factory.colour_from(trio.machine, trio.step, order);
    let is_right = |&other: &usize| {
        let this = &floor.machines[other];
        this.colour == colour && factory.steps_of(other, this).contains(&trio.step)
    };
    let right = (0..free_in.len()).filter(is_right);
    soonest(right.map(|other| free_in[other]))
}

fn soonest(minutes: impl Iterator<Item = f64>) -> f64 {
    minutes.fold(NEVER, f64::min)
}

/// What is known about starting this repair later.
pub fn repair_later(
    factory: &Factory,
    floor: &Floor,
    moment: &Moment,
    repair: &Repair,
) -> RepairLater {
    let now = floor.now;
    let end = factory.numbers.mechanics[repair.mechanic].end_after(now);
    let waits_for_part = broken_machines(floor)
        .filter(|(_, broken)| broken.mechanic.is_none() && broken.part_arrives > now);
    let next = waits_for_part.min_by_key(|(_, broken)| broken.part_arrives);
    RepairLater {
        repair: moment.repair(repair),
        after_the_shift: repair.minutes_left.saturating_sub(end - now) as f64,
        next_part_in: next.map_or(NEVER, |(_, broken)| (broken.part_arrives - now) as f64),
        work_to_come_there: next.map_or(0.0, |(machine, _)| moment.work_to_come(machine)),
    }
}
