//! Plays one or several days, from event to event. No randomness and no files in here (D-020).
//!
//! The run stops at every choice. Either `repairs()` lists the broken machines a mechanic can
//! go to, and `send_mechanic()` picks one; or `trios()` lists the jobs that can start, and
//! `choose()` picks one. Both then run on to the next choice. Both lists are empty when the
//! run is over.

use crate::choices::{Repair, Trio, broken_machines, possible_repairs, possible_trios};
use crate::factory::{Breakdown, Factory, MINUTES_PER_DAY, Order};
use crate::floor::{Bike, BikeState, Broken, Floor, Machine, MachineState, MechanicAtWork};
use crate::rules::Rule;
use crate::score::{self, Outcome};
use std::sync::Arc;

#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Event {
    pub minute: u64,
    pub what: What,
}

#[derive(Clone, Copy, Debug, PartialEq)]
pub enum What {
    /// The trio was picked among `options`.
    Choice {
        trio: Trio,
        options: usize,
    },
    Start(Trio),
    /// The machine broke: the job stops and the worker is free.
    Pause(Trio),
    End(Trio),
    Breakdown(Breakdown),
    /// The repair was picked among `options`, and the mechanic starts.
    Sent {
        repair: Repair,
        options: usize,
    },
    /// The mechanic's shift ended first.
    Stopped(Repair),
    Repaired(Repair),
}

/// A started job. Only the simulator knows `end`, the real one.
#[derive(Clone)]
struct RunningJob {
    trio: Trio,
    /// Later than the start of the job if the paint colour has to be changed first.
    work_starts: u64,
    end: u64,
    /// The bike and the colour of the machine as they were, for a machine that breaks before
    /// the work has started.
    bike_before: BikeState,
    colour_before: Option<usize>,
}

/// What never changes during the run.
struct Inputs {
    factory: Factory,
    /// Every bike of the run, in order of arrival.
    coming: Vec<Bike>,
    /// Every breakdown of the run, in order of time.
    breakdowns: Vec<Breakdown>,
    /// Real time in percent of the planned time: `percents[order in the file][step]`.
    percents: Vec<Vec<u64>>,
    /// Midnight of the last day. After it, only started jobs go on (D-025).
    closes: u64,
}

/// A run being played. `clone()` copies it, and the copy goes its own way.
#[derive(Clone)]
pub struct Simulation {
    /// `Arc` lets all copies of a run share one set of inputs instead of copying it.
    inputs: Arc<Inputs>,
    floor: Floor,
    running: Vec<RunningJob>,
    /// How many of `Inputs::breakdowns` have had their moment.
    breakdowns_past: usize,
    repairs: Vec<Repair>,
    /// Empty as long as there are repairs to choose from.
    trios: Vec<Trio>,
    choices_made: usize,
    log: Vec<Event>,
}

impl Simulation {
    /// Opens the factory for a run of `days` days and goes to the first choice.
    pub fn new(
        factory: Factory,
        orders: Vec<Order>,
        percents: Vec<Vec<u64>>,
        mut breakdowns: Vec<Breakdown>,
        days: u64,
    ) -> Result<Simulation, String> {
        let open_minutes = factory.numbers.open_minutes;
        let closes = days.saturating_sub(1) * MINUTES_PER_DAY + open_minutes;
        for &Breakdown { minute, .. } in &breakdowns {
            if minute % MINUTES_PER_DAY >= open_minutes || minute >= closes {
                return Err(format!(
                    "breakdown at minute {minute}: the factory is closed"
                ));
            }
        }
        // Breakdowns of the same minute keep their order.
        breakdowns.sort_by_key(|breakdown| breakdown.minute);

        let machine = Machine {
            state: MachineState::Free,
            colour: None,
        };
        let floor = Floor {
            now: 0,
            bikes: Vec::new(),
            unfinished: Vec::new(),
            machines: vec![machine; factory.numbers.machine_steps.len()],
            worker_is_busy: vec![false; factory.numbers.workers.len()],
        };
        let inputs = Inputs {
            coming: in_order_of_arrival(&factory, orders),
            breakdowns,
            factory,
            percents,
            closes,
        };
        let mut run = Simulation {
            inputs: Arc::new(inputs),
            floor,
            running: Vec::new(),
            breakdowns_past: 0,
            repairs: Vec::new(),
            trios: Vec::new(),
            choices_made: 0,
            log: Vec::new(),
        };
        run.live_through(0);
        run.run_to_next_choice();
        Ok(run)
    }

    pub fn floor(&self) -> &Floor {
        &self.floor
    }

    /// The repairs that could start now. They are chosen before the jobs of the same minute.
    pub fn repairs(&self) -> &[Repair] {
        &self.repairs
    }

    /// The jobs that could start now. Empty while there are repairs to choose from.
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

    /// How late each order is, in the order of the day file, counting opening hours only
    /// (D-027). An unfinished one is late until the last closing time of the run.
    pub fn minutes_late(&self) -> Vec<u64> {
        let finished = self.finish_minutes();
        let open_each_day = self.inputs.factory.numbers.open_minutes;
        let mut late = vec![0; finished.len()];
        for bike in &self.inputs.coming {
            let done = finished[bike.number].unwrap_or(self.inputs.closes);
            late[bike.number] = score::minutes_late(bike.order.deadline, done, open_each_day);
        }
        late
    }

    /// Which orders were finished on time, in the order of the day file.
    pub fn on_time(&self) -> Vec<bool> {
        self.outcomes().iter().map(Outcome::on_time).collect()
    }

    /// Points won out of 100 (D-027), or `None` for a run without orders. Before the end of
    /// the run: the score if nothing more were finished.
    pub fn score(&self) -> Option<f64> {
        score::score(&self.inputs.factory.numbers.score, &self.outcomes())
    }

    /// How each order ended, in the order of the day file.
    fn outcomes(&self) -> Vec<Outcome> {
        let mut rush = vec![false; self.inputs.coming.len()];
        for bike in &self.inputs.coming {
            rush[bike.number] = bike.order.rush;
        }
        let ends = self.finish_minutes().into_iter().zip(self.minutes_late());
        (rush.into_iter().zip(ends))
            .map(|(rush, (finished, minutes_late))| Outcome {
                rush,
                finished: finished.is_some(),
                minutes_late,
            })
            .collect()
    }

    /// Starts the trio at this place in the list, then runs to the next choice.
    pub fn choose(&mut self, place: usize) -> Result<(), String> {
        let options = self.trios.len();
        let Some(&trio) = self.trios.get(place) else {
            return Err(format!("no trio {place}: there are {options}"));
        };
        self.choices_made += 1;
        self.record(What::Choice { trio, options });
        self.start(trio);
        self.run_to_next_choice();
        Ok(())
    }

    /// Starts the repair at this place in the list, then runs to the next choice.
    pub fn send_mechanic(&mut self, place: usize) -> Result<(), String> {
        let options = self.repairs.len();
        let Some(&repair) = self.repairs.get(place) else {
            return Err(format!("no repair {place}: there are {options}"));
        };
        self.choices_made += 1;
        self.record(What::Sent { repair, options });
        if let MachineState::Broken(broken) = &mut self.floor.machines[repair.machine].state {
            broken.mechanic = Some(MechanicAtWork {
                mechanic: repair.mechanic,
                since: self.floor.now,
            });
        }
        self.run_to_next_choice();
        Ok(())
    }

    /// Lets a rule choose the jobs and the repairs, until the run is over or until `stop_at`
    /// choices have been made since the start.
    pub fn play(&mut self, rule: &Rule, stop_at: Option<usize>) -> Result<(), String> {
        while stop_at.is_none_or(|stop| self.choices_made < stop) {
            let factory = &self.inputs.factory;
            if !self.repairs.is_empty() {
                self.send_mechanic(rule.choose_repair(factory, &self.floor, &self.repairs))?;
            } else if !self.trios.is_empty() {
                self.choose(rule.choose_job(factory, &self.floor, &self.trios))?;
            } else {
                break;
            }
        }
        Ok(())
    }

    /// Moves the clock until something can be chosen, or until nothing more will happen.
    fn run_to_next_choice(&mut self) {
        self.list_choices();
        while self.repairs.is_empty() && self.trios.is_empty() {
            let Some(minute) = self.next_change() else {
                return;
            };
            self.live_through(minute);
            self.list_choices();
        }
    }

    fn list_choices(&mut self) {
        self.repairs = Vec::new();
        self.trios = Vec::new();
        if self.floor.now >= self.inputs.closes {
            return; // a very long job can end the morning after the last day: too late
        }
        self.repairs = possible_repairs(&self.inputs.factory, &self.floor);
        if self.repairs.is_empty() {
            self.trios = possible_trios(&self.inputs.factory, &self.floor);
        }
    }

    /// Everything that happens in this minute, before the first choice of it. The order
    /// matters: a job or a repair that ends in the minute of a breakdown ends first. A shift
    /// that starts and a part that arrives need no action: the choices look at the clock.
    fn live_through(&mut self, minute: u64) {
        self.floor.now = minute;
        self.end_jobs();
        self.end_repairs();
        self.break_machines();
        self.receive_orders();
    }

    /// The next minute when something may become possible.
    fn next_change(&self) -> Option<u64> {
        let now = self.floor.now;
        let numbers = &self.inputs.factory.numbers;
        let workers = numbers.workers.iter().map(|worker| &worker.shift);
        let shifts = workers.chain(&numbers.mechanics);
        let repairs =
            broken_machines(&self.floor).filter_map(|(_, broken)| match broken.mechanic {
                Some(at_work) => {
                    let shift = &numbers.mechanics[at_work.mechanic];
                    Some((at_work.since + broken.minutes_left).min(shift.end_after(at_work.since)))
                }
                None => Some(broken.part_arrives).filter(|&minute| minute > now),
            });
        let arrival = self.inputs.coming.get(self.floor.bikes.len());
        let breakdown = self.inputs.breakdowns.get(self.breakdowns_past);
        let before_closing = shifts
            .map(|shift| shift.next_start(now))
            .chain(repairs)
            .chain(arrival.map(|bike| bike.order.release))
            .chain(breakdown.map(|breakdown| breakdown.minute))
            .filter(|&minute| minute <= self.inputs.closes);

        let job_ends = self.running.iter().map(|job| job.end);
        job_ends.chain(before_closing).min()
    }

    fn receive_orders(&mut self) {
        let arrived = self.floor.bikes.len();
        for bike in &self.inputs.coming[arrived..] {
            if bike.order.release > self.floor.now {
                break; // they are in order of arrival, so the others come later too
            }
            if !matches!(bike.state, BikeState::Finished { .. }) {
                self.floor.unfinished.push(self.floor.bikes.len());
            }
            self.floor.bikes.push(bike.clone());
        }
    }

    fn start(&mut self, trio: Trio) {
        let factory = &self.inputs.factory;
        let step = factory.numbers.machine_steps[trio.machine];
        let bike = &mut self.floor.bikes[trio.bike];
        let machine = &mut self.floor.machines[trio.machine];

        let minutes = match bike.state {
            // How much is left was seen, so it holds no surprise.
            BikeState::Paused { .. } => trio.planned_minutes,
            _ => real_minutes(
                trio.planned_minutes,
                self.inputs.percents[bike.number][step],
            ),
        };
        let work_starts = self.floor.now + trio.paint_change_minutes;
        self.running.push(RunningJob {
            trio,
            work_starts,
            end: work_starts + minutes,
            bike_before: bike.state,
            colour_before: machine.colour,
        });

        bike.state = BikeState::InWork { step };
        machine.state = MachineState::InWork;
        if step == factory.numbers.paint_step && bike.order.colour.is_some() {
            machine.colour = bike.order.colour;
        }
        self.floor.worker_is_busy[trio.worker] = true;
        self.record(What::Start(trio));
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
            if matches!(bike.state, BikeState::Finished { .. }) {
                self.floor.unfinished.retain(|&place| place != trio.bike);
            }
            self.floor.machines[trio.machine].state = MachineState::Free;
            self.floor.worker_is_busy[trio.worker] = false;
            self.record(What::End(trio));
        }
    }

    /// Ends the repairs that are finished, and stops those whose mechanic goes home.
    fn end_repairs(&mut self) {
        let now = self.floor.now;
        for place in 0..self.floor.machines.len() {
            let machine = &mut self.floor.machines[place];
            let MachineState::Broken(broken) = &mut machine.state else {
                continue;
            };
            let Some(MechanicAtWork { mechanic, since }) = broken.mechanic else {
                continue;
            };
            let minutes_left = broken.minutes_left - (now - since);
            let shift = &self.inputs.factory.numbers.mechanics[mechanic];
            let goes_home = now >= shift.end_after(since);
            if minutes_left > 0 && !goes_home {
                continue;
            }
            let repair = Repair {
                mechanic,
                machine: place,
                size: broken.size,
                broken_since: broken.since,
                minutes_left,
            };
            if minutes_left == 0 {
                machine.state = MachineState::Free;
                self.record(What::Repaired(repair));
            } else {
                broken.minutes_left = minutes_left;
                broken.mechanic = None;
                self.record(What::Stopped(repair));
            }
        }
    }

    fn break_machines(&mut self) {
        while let Some(&breakdown) = self.inputs.breakdowns.get(self.breakdowns_past) {
            if breakdown.minute > self.floor.now {
                break; // they are in order of time
            }
            self.breakdowns_past += 1;
            self.break_machine(breakdown);
        }
    }

    fn break_machine(&mut self, breakdown: Breakdown) {
        let machine = &mut self.floor.machines[breakdown.machine];
        if let MachineState::Broken(_) = machine.state {
            return; // it cannot break twice
        }
        machine.state = MachineState::Broken(Broken {
            since: breakdown.minute,
            size: breakdown.size,
            part_arrives: breakdown.minute + breakdown.wait_for_part_minutes,
            minutes_left: breakdown.hands_on_minutes,
            mechanic: None,
        });
        self.record(What::Breakdown(breakdown));

        let is_here = |job: &RunningJob| job.trio.machine == breakdown.machine;
        if let Some(place) = self.running.iter().position(is_here) {
            let job = self.running.remove(place);
            self.pause(job);
        }
    }

    /// Stops a job whose machine broke. If the work had not started, because the colour was
    /// still being changed, the bike and the colour are as if the job had never begun.
    fn pause(&mut self, job: RunningJob) {
        let RunningJob { trio, end, .. } = job;
        let bike = &mut self.floor.bikes[trio.bike];
        if self.floor.now > job.work_starts {
            bike.state = BikeState::Paused {
                step: self.inputs.factory.numbers.machine_steps[trio.machine],
                minutes_left: end - self.floor.now,
                worker: trio.worker,
            };
        } else {
            bike.state = job.bike_before;
            self.floor.machines[trio.machine].colour = job.colour_before;
        }
        self.floor.worker_is_busy[trio.worker] = false;
        self.record(What::Pause(trio));
    }

    fn record(&mut self, what: What) {
        let minute = self.floor.now;
        self.log.push(Event { minute, what });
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
    use crate::factory::{FactoryNumbers, Shift, Worker};
    use crate::score::ScoreRules;

    #[test]
    fn whoever_chooses_sees_neither_real_times_nor_orders_and_breakdowns_to_come() {
        // One step of 10 minutes, three machines, two workers and a mechanic. The first machine
        // breaks at once: that is seen. The second order arrives while the first is in work.
        // The two runs only differ in what is still to come: how long the first job really
        // takes (6 or 14 minutes) and what breaks later.
        let second_choice = |percent: u64, later: Vec<Breakdown>| {
            let shift = Shift { start: 0, end: 480 };
            let worker = || Worker {
                shift,
                speeds: vec![Some(1.0)],
            };
            let numbers = FactoryNumbers {
                machine_steps: vec![0, 0, 0],
                base_minutes: vec![vec![Some(10.0)]],
                workers: vec![worker(), worker()],
                mechanics: vec![shift],
                open_minutes: 960,
                paint_step: 0,
                paint_change_minutes: 8,
                score: ScoreRules {
                    rush_order_counts: 3,
                    late_order_wins: 0.5,
                    hours_late_to_win_nothing: 8,
                },
            };
            let order = |release: u64| Order {
                model: 0,
                quantity: 1,
                release,
                deadline: 100,
                colour: None,
                rush: false,
            };
            let orders = vec![order(0), order(5), order(50)];
            let factory = Factory::new(numbers).unwrap();
            let breakdowns = [vec![breakdown(0, 0)], later].concat();
            let percents = vec![vec![percent]; 3];
            let mut run = Simulation::new(factory, orders, percents, breakdowns, 1).unwrap();
            run.send_mechanic(0).unwrap();
            run.choose(0).unwrap();
            run
        };
        let calm = second_choice(60, vec![]);
        let unlucky = second_choice(140, vec![breakdown(6, 1), breakdown(6, 2)]);

        assert_eq!(calm.floor().now, 5);
        assert_eq!(calm.floor().bikes.len(), 2); // nothing about the third order
        assert_eq!(calm.trios(), unlucky.trios());
        assert_eq!(calm.log(), unlucky.log());
        // `{:?}` writes out every field, also those somebody adds later.
        let seen = |run: &Simulation| format!("{:?}", run.floor());
        assert_eq!(seen(&calm), seen(&unlucky));
    }

    fn breakdown(minute: u64, machine: usize) -> Breakdown {
        Breakdown {
            minute,
            machine,
            size: 0,
            hands_on_minutes: 60,
            wait_for_part_minutes: 0,
        }
    }
}
