//! Plays one day, from event to event. No randomness and no files in here (D-020).
//!
//! The day stops at every choice: `trios()` lists what could start now, and `choose()` starts
//! one of them and runs on to the next choice. The list is empty when the day is over.

use crate::factory::{Factory, Order};
use std::sync::Arc;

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

/// A job that could start now: this worker, on this bike, at this machine (D-021).
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Trio {
    pub worker: usize,
    /// Its place in `Floor::bikes`.
    pub bike: usize,
    pub machine: usize,
    /// Without the change of colour, which comes on top.
    pub planned_minutes: u64,
    pub paint_change_minutes: u64,
}

#[derive(Clone, Debug, PartialEq)]
pub struct Event {
    pub minute: u64,
    pub kind: EventKind,
    pub trio: Trio,
}

#[derive(Clone, Copy, Debug, PartialEq)]
pub enum EventKind {
    /// The trio was picked among this many.
    Choice {
        options: usize,
    },
    Start,
    End,
}

/// A started job. Only the simulator knows `end`, the real one.
#[derive(Clone)]
struct RunningJob {
    trio: Trio,
    end: u64,
}

/// What never changes during the day.
struct Inputs {
    factory: Factory,
    /// Every bike of the day, in order of arrival.
    coming: Vec<Bike>,
    /// Real time in percent of the planned time: `percents[order in the file][step]`.
    percents: Vec<Vec<u64>>,
}

/// A day being played. `clone()` copies it, and the copy goes its own way.
#[derive(Clone)]
pub struct Simulation {
    /// `Arc` lets all copies of a day share one set of inputs instead of copying it.
    inputs: Arc<Inputs>,
    floor: Floor,
    running: Vec<RunningJob>,
    trios: Vec<Trio>,
    choices_made: usize,
    log: Vec<Event>,
}

impl Simulation {
    /// Opens the factory and runs to the first choice.
    pub fn new(factory: Factory, orders: Vec<Order>, percents: Vec<Vec<u64>>) -> Simulation {
        let floor = Floor {
            now: 0,
            bikes: Vec::new(),
            machines: vec![
                Machine {
                    is_busy: false,
                    colour: None
                };
                factory.numbers.machine_steps.len()
            ],
            worker_is_busy: vec![false; factory.numbers.workers.len()],
        };
        let inputs = Inputs {
            coming: in_order_of_arrival(&factory, orders),
            factory,
            percents,
        };
        let mut day = Simulation {
            inputs: Arc::new(inputs),
            floor,
            running: Vec::new(),
            trios: Vec::new(),
            choices_made: 0,
            log: Vec::new(),
        };
        day.receive_orders();
        day.run_to_next_choice();
        day
    }

    pub fn floor(&self) -> &Floor {
        &self.floor
    }

    /// What could start now. Empty when the day is over.
    pub fn trios(&self) -> &[Trio] {
        &self.trios
    }

    pub fn log(&self) -> &[Event] {
        &self.log
    }

    /// When each order was finished, in the order of the day file; `None` if it was not.
    pub fn finish_minutes(&self) -> Vec<Option<u64>> {
        let mut minutes = vec![None; self.inputs.coming.len()];
        for bike in &self.floor.bikes {
            if let BikeState::Finished { minute } = bike.state {
                minutes[bike.number] = Some(minute);
            }
        }
        minutes
    }

    /// Starts the trio at this place in the list, then runs to the next choice.
    pub fn choose(&mut self, place: usize) -> Result<(), String> {
        let options = self.trios.len();
        let Some(&trio) = self.trios.get(place) else {
            return Err(format!("no trio {place}: there are {options}"));
        };
        self.choices_made += 1;
        self.record(EventKind::Choice { options }, trio);
        self.start(trio);
        self.run_to_next_choice();
        Ok(())
    }

    /// Lets a rule choose until the day is over, or until `stop_at` choices have been made
    /// since the morning. `impl Fn(...)` accepts any function of that shape.
    pub fn play(
        &mut self,
        rule: impl Fn(&Factory, &Floor, &[Trio]) -> usize,
        stop_at: Option<usize>,
    ) -> Result<(), String> {
        while !self.trios.is_empty() && stop_at.is_none_or(|stop| self.choices_made < stop) {
            self.choose(rule(&self.inputs.factory, &self.floor, &self.trios))?;
        }
        Ok(())
    }

    /// Moves the clock until something can start, or until nothing more will happen.
    fn run_to_next_choice(&mut self) {
        self.trios = possible_trios(&self.inputs.factory, &self.floor);
        while self.trios.is_empty() {
            let Some(minute) = self.next_change() else {
                return;
            };
            // Everything that happens in this minute comes before the first choice of it. A
            // shift that starts needs no action: `is_present` looks at the clock.
            self.floor.now = minute;
            self.end_jobs();
            self.receive_orders();
            self.trios = possible_trios(&self.inputs.factory, &self.floor);
        }
    }

    /// The next minute when a job ends, an order arrives or a shift starts.
    fn next_change(&self) -> Option<u64> {
        let ends = self.running.iter().map(|job| job.end);
        let arrival = self.inputs.coming.get(self.floor.bikes.len());
        let workers = &self.inputs.factory.numbers.workers;
        let shifts = workers.iter().map(|worker| worker.shift_start);
        ends.chain(arrival.map(|bike| bike.order.release))
            .chain(shifts.filter(|&start| start > self.floor.now))
            .min()
    }

    fn receive_orders(&mut self) {
        let arrived = self.floor.bikes.len();
        for bike in &self.inputs.coming[arrived..] {
            if bike.order.release > self.floor.now {
                break; // they are in order of arrival, so the others come later too
            }
            self.floor.bikes.push(bike.clone());
        }
    }

    fn start(&mut self, trio: Trio) {
        let factory = &self.inputs.factory;
        let step = factory.numbers.machine_steps[trio.machine];
        let bike = &mut self.floor.bikes[trio.bike];
        let machine = &mut self.floor.machines[trio.machine];

        bike.state = BikeState::InWork { step };
        machine.is_busy = true;
        if step == factory.numbers.paint_step && bike.order.colour.is_some() {
            machine.colour = bike.order.colour;
        }
        self.floor.worker_is_busy[trio.worker] = true;

        let percent = self.inputs.percents[bike.number][step];
        let minutes = real_minutes(trio.planned_minutes, percent) + trio.paint_change_minutes;
        let end = self.floor.now + minutes;
        self.running.push(RunningJob { trio, end });
        self.record(EventKind::Start, trio);
    }

    fn end_jobs(&mut self) {
        let now = self.floor.now;
        // `take` moves the list out and leaves an empty one, which gets the unfinished jobs.
        for job in std::mem::take(&mut self.running) {
            if job.end > now {
                self.running.push(job);
                continue;
            }
            let trio = job.trio;
            let step = self.inputs.factory.numbers.machine_steps[trio.machine];
            let bike = &mut self.floor.bikes[trio.bike];
            bike.state = state_from(&self.inputs.factory, &bike.order, step + 1, now);
            self.floor.machines[trio.machine].is_busy = false;
            self.floor.worker_is_busy[trio.worker] = false;
            self.record(EventKind::End, trio);
        }
    }

    fn record(&mut self, kind: EventKind, trio: Trio) {
        let minute = self.floor.now;
        self.log.push(Event { minute, kind, trio });
    }
}

fn in_order_of_arrival(factory: &Factory, orders: Vec<Order>) -> Vec<Bike> {
    let mut bikes = Vec::new();
    for (number, order) in orders.into_iter().enumerate() {
        let state = state_from(factory, &order, 0, order.release);
        bikes.push(Bike {
            number,
            order,
            state,
        });
    }
    // Orders of the same minute keep the order of the file.
    bikes.sort_by_key(|bike| bike.order.release);
    bikes
}

/// Waiting for the first step this bike needs from `step` on, or finished if there is none.
fn state_from(factory: &Factory, order: &Order, step: usize, minute: u64) -> BikeState {
    match factory.next_step(order.model, step) {
        Some(step) => BikeState::WaitingFor { step },
        None => BikeState::Finished { minute },
    }
}

/// Every trio that could start now (D-021). It only gets the factory and the floor, so the
/// list cannot give away anything hidden.
fn possible_trios(factory: &Factory, floor: &Floor) -> Vec<Trio> {
    let mut trios = Vec::new();
    let workers = free_workers(factory, floor);
    if workers.is_empty() {
        return trios;
    }
    let machines = different_free_machines(factory, floor);
    for (place, bike) in floor.bikes.iter().enumerate() {
        let BikeState::WaitingFor { step } = bike.state else {
            continue;
        };
        for &machine in &machines {
            if factory.numbers.machine_steps[machine] != step {
                continue;
            }
            let paint_change_minutes = paint_change(factory, &floor.machines[machine], bike);
            for &worker in &workers {
                if let Some(planned_minutes) = factory.planned_minutes(worker, step, &bike.order) {
                    trios.push(Trio {
                        worker,
                        bike: place,
                        machine,
                        planned_minutes,
                        paint_change_minutes,
                    });
                }
            }
        }
    }
    trios
}

fn free_workers(factory: &Factory, floor: &Floor) -> Vec<usize> {
    (0..floor.worker_is_busy.len())
        .filter(|&worker| !floor.worker_is_busy[worker] && factory.is_present(worker, floor.now))
        .collect()
}

/// Free machines, without those that change nothing to the choice: of several with the same
/// step and the same last colour, only the first one in the factory file.
fn different_free_machines(factory: &Factory, floor: &Floor) -> Vec<usize> {
    let steps = &factory.numbers.machine_steps;
    let mut different: Vec<usize> = Vec::new();
    for (machine, state) in floor.machines.iter().enumerate() {
        let is_the_same = |&other: &usize| {
            steps[other] == steps[machine] && floor.machines[other].colour == state.colour
        };
        if !state.is_busy && !different.iter().any(is_the_same) {
            different.push(machine);
        }
    }
    different
}

/// The first colour on a machine is free, and so is a bike without a colour (D-025).
fn paint_change(factory: &Factory, machine: &Machine, bike: &Bike) -> u64 {
    match (machine.colour, bike.order.colour) {
        (Some(last), Some(next)) if last != next => factory.numbers.paint_change_minutes,
        _ => 0,
    }
}

/// The planned minutes varied, to the nearest minute (D-025): 17 at 110% is 18.7, so 19.
/// Whole numbers only, and at least 1 minute.
fn real_minutes(planned: u64, percent: u64) -> u64 {
    ((planned * percent + 50) / 100).max(1)
}

// Only compiled by `cargo test`. Python tests the rest of the simulator; what a rule gets to
// see can only be looked at from here.
#[cfg(test)]
mod tests {
    use super::*;
    use crate::factory::{FactoryNumbers, Worker};

    #[test]
    fn whoever_chooses_sees_neither_the_real_times_nor_the_orders_to_come() {
        // One step of 10 minutes, two machines and two workers. The second order arrives
        // while the first is in work: at 60% that takes 6 minutes, at 140% it takes 14.
        let second_choice = |percent: u64| {
            let worker = || Worker {
                shift_start: 0,
                shift_end: 480,
                speeds: vec![Some(1.0)],
            };
            let numbers = FactoryNumbers {
                machine_steps: vec![0, 0],
                base_minutes: vec![vec![Some(10.0)]],
                workers: vec![worker(), worker()],
                paint_step: 0,
                paint_change_minutes: 8,
            };
            let order = |release: u64| Order {
                model: 0,
                quantity: 1,
                release,
                deadline: 100,
                colour: None,
            };
            let orders = vec![order(0), order(5), order(50)];
            let factory = Factory::new(numbers).unwrap();
            let mut day = Simulation::new(factory, orders, vec![vec![percent]; 3]);
            day.choose(0).unwrap();
            day
        };
        let (fast, slow) = (second_choice(60), second_choice(140));

        assert_eq!(fast.floor().now, 5);
        assert_eq!(fast.floor().bikes.len(), 2); // nothing about the third order
        assert_eq!(fast.trios(), slow.trios());
        assert_eq!(fast.log(), slow.log());
        // `{:?}` writes out every field, also those somebody adds later.
        assert_eq!(format!("{:?}", fast.floor()), format!("{:?}", slow.floor()));
    }
}
