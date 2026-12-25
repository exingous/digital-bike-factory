//! Plays one or several days, from event to event. No randomness and no files in here (D-020).
//!
//! The run stops at every choice. `express_part()` is a part that a machine that has just broken could
//! get by van, and `order_express()` says yes or no, if this factory has express parts. Or `call()` is a
//! mechanic who could be called in for it, and `call_in()` says yes or no. Or `offer()` is
//! an order that has just arrived, and `answer()` accepts or refuses it, if this factory may refuse
//! orders. Or `repairs()` lists the broken machines a mechanic can go to, and `send_mechanic()` picks
//! one. Or `conversions()` lists the machines that can be turned into one for another step, and
//! `convert()` picks one, or none. Or `trios()` lists the jobs that can start, and `choose()` picks one.
//! All of them then run on to the next choice. When there is none, the run is over.

use crate::call_in::{Call, possible_call};
use crate::carts::{Carts, Ride, next_ride};
use crate::choices::{Repair, Trio, broken_machines, possible_repairs, possible_trios};
use crate::conversion::{Conversion, possible_conversions, steps_that_miss_a_machine};
use crate::express::{self, ExpressPart, possible_express_part};
use crate::factory::{Breakdown, Factory, MINUTES_PER_DAY, Order};
use crate::floor::{
    Area, Bike, BikeState, Broken, Cart, Floor, Leg, Machine, MachineState, MechanicAtWork,
};
use crate::money::{Entry, last_day_with_orders};
use crate::rules::Rule;
use crate::score::{self, Outcome, Summary};
use crate::sooner::Sooner;
use crate::stays::stays;
use std::sync::Arc;

#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Event {
    pub minute: u64,
    pub what: What,
}

#[derive(Clone, Copy, Debug, PartialEq)]
pub enum What {
    /// This order was refused when it arrived. One that is accepted is not written down.
    Refused {
        bike: usize,
    },
    /// The trio was picked among `options`.
    Choice {
        trio: Trio,
        options: usize,
    },
    Start(Trio),
    /// The machine broke: the job stops and the worker is free.
    Pause(Trio),
    End(Trio),
    /// Its job is done, but there is no place before its next step: it stays on the machine.
    Blocked(BlockedBike),
    /// It has a place before its next step, but another bike still stands on the exit spot of the
    /// machine, because no cart has fetched it yet: it stays on the machine.
    SpotTaken(BlockedBike),
    /// It was blocked, or the spot was taken. Now it leaves the machine.
    MovedOn(BlockedBike),
    /// The cart sets out. The ride says when it will fetch the bike and when it will arrive.
    CartSent(Ride),
    Breakdown(Breakdown),
    /// A van brings the part of this machine. `by_hand`: whoever plays never learned to answer that, so the
    /// rule by hand did.
    ExpressPart {
        part: ExpressPart,
        by_hand: bool,
    },
    /// The van was offered, and the machine waits for the usual part all the same.
    UsualPart {
        part: ExpressPart,
        by_hand: bool,
    },
    /// A mechanic who is at home is called in for this machine. `by_hand`: as for an express part.
    CalledIn {
        call: Call,
        by_hand: bool,
    },
    /// He could have been, and the machine waits for our own mechanic.
    NotCalledIn {
        call: Call,
        by_hand: bool,
    },
    /// He is there, and starts.
    CameIn(Repair),
    /// The repair was picked among `options`, and the mechanic starts.
    Sent {
        repair: Repair,
        options: usize,
    },
    /// The mechanic's shift ended first.
    Stopped(Repair),
    /// It ended first, and he stays until the repair is done (D-051): `minutes_left` from now.
    Stays(Repair),
    Repaired(Repair),
    /// The conversion was picked among `options`, or nothing, and the mechanic starts.
    Converting {
        conversion: Conversion,
        options: usize,
    },
    Converted(Conversion),
    /// The machine broke before that: it is again one for its old step, and the conversion is lost.
    NotConverted(Conversion),
}

/// A bike that is stuck on a machine.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct BlockedBike {
    pub bike: usize,
    pub machine: usize,
    pub next_step: usize,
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
    /// The machines that broke in this minute, until it is known whether to ask about an express part or
    /// a call.
    just_broken: Vec<usize>,
    express_part: Option<ExpressPart>,
    call: Option<Call>,
    repairs: Vec<Repair>,
    /// Is it time to ask about conversions? Each morning and after each breakdown, once: as soon as
    /// there is something to choose.
    may_convert: bool,
    /// Empty as long as there are repairs to choose from.
    conversions: Vec<Conversion>,
    /// Empty as long as there is something else to choose.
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

        let machine = |&step: &usize| Machine {
            step,
            state: MachineState::Free,
            colour: None,
            exit_spot: None,
        };
        let cart = Cart {
            before_step: None,
            ride: None,
        };
        let how_many = factory.carts.as_ref().map_or(0, |carts| carts.number);
        let empty_area = |&places: &Option<usize>| Area {
            places,
            taken: 0,
            blocked: Vec::new(),
        };
        let coming = in_order_of_arrival(&factory, orders);
        let floor = Floor {
            now: 0,
            orders_end: last_day_with_orders(&coming, closes) * MINUTES_PER_DAY + open_minutes,
            bikes: Vec::new(),
            unfinished: Vec::new(),
            machines: factory.numbers.machine_steps.iter().map(machine).collect(),
            worker_is_busy: vec![false; factory.numbers.workers.len()],
            worked_until: vec![None; factory.numbers.mechanics.len()],
            areas: factory.numbers.places.iter().map(empty_area).collect(),
            carts: vec![cart; how_many],
        };
        let inputs = Inputs {
            coming,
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
            just_broken: Vec::new(),
            express_part: None,
            call: None,
            repairs: Vec::new(),
            may_convert: false,
            conversions: Vec::new(),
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

    /// The part that a van could bring for a machine that has just broken (D-051). Asked before
    /// everything else, one machine at a time: what the others should do depends on when it works again.
    /// Always `None` in a factory without express parts.
    pub fn express_part(&self) -> Option<&ExpressPart> {
        self.express_part.as_ref()
    }

    /// The mechanic who could be called in for a machine that has just broken (D-051). Asked like
    /// `express_part`, and never about the same machine: that one lacks a part. Always `None` in a factory
    /// that calls nobody in.
    pub fn call(&self) -> Option<&Call> {
        self.call.as_ref()
    }

    /// The order that has just arrived and waits for an answer. Orders are answered one at a time, in
    /// order of arrival, before the choices below, also when nobody is on shift. Always `None` in a
    /// factory that has to accept them all.
    pub fn offer(&self) -> Option<&Bike> {
        if self.express_part.is_some() || self.call.is_some() {
            return None; // one question at a time
        }
        // `receive_orders` leaves an order here only if it may be refused.
        let next = self.inputs.coming.get(self.floor.bikes.len())?;
        (next.order.release <= self.floor.now).then_some(next)
    }

    /// The carts of the factory and the map they drive on, if it has some.
    pub fn carts(&self) -> Option<&Carts> {
        self.inputs.factory.carts.as_ref()
    }

    /// Nothing is left to choose. Then the run is over.
    pub fn is_over(&self) -> bool {
        self.express_part.is_none()
            && self.call.is_none()
            && self.offer().is_none()
            && self.repairs.is_empty()
            && self.conversions.is_empty()
            && self.trios.is_empty()
    }

    /// The repairs that could start now. They are chosen before the jobs of the same minute.
    pub fn repairs(&self) -> &[Repair] {
        &self.repairs
    }

    /// The conversions that could start now: one at most for each step that misses a machine (D-048).
    /// Asked about each morning and after each breakdown, after the repairs and before the jobs. Always
    /// empty in a factory that can't convert.
    pub fn conversions(&self) -> &[Conversion] {
        &self.conversions
    }

    /// The jobs that could start now. Empty while there is something else to choose.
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

    /// Which orders were refused, in the order of the day file.
    pub fn refused(&self) -> Vec<bool> {
        let mut refused = vec![false; self.inputs.coming.len()];
        for bike in &self.floor.bikes {
            refused[bike.number] = bike.state == BikeState::Refused;
        }
        refused
    }

    /// How late each order is, in the order of the day file, counting opening hours only
    /// (D-027). An unfinished one is late until the last closing time of the run, and a refused one
    /// never is.
    pub fn minutes_late(&self) -> Vec<u64> {
        let finished = self.finish_minutes();
        self.open_minutes_since(|order| order.deadline, &finished, self.inputs.closes)
    }

    /// How long each order was in the factory, from its arrival until it was finished, in the
    /// order of the day file. An unfinished one is there until the last closing time of the run.
    /// So nobody gets a better number by leaving a bike unfinished: finishing it any time before
    /// that takes less. A refused one was never there: 0.
    pub fn minutes_in_factory(&self) -> Vec<u64> {
        let finished = self.finish_minutes();
        self.open_minutes_since(|order| order.release, &finished, self.inputs.closes)
    }

    /// The minutes that the factory was open, from a moment of each order until it was finished, or
    /// until `now`. 0 for a refused order.
    fn open_minutes_since(
        &self,
        moment: impl Fn(&Order) -> u64,
        finished: &[Option<u64>],
        now: u64,
    ) -> Vec<u64> {
        let open_each_day = self.inputs.factory.numbers.open_minutes;
        let refused = self.refused();
        let mut minutes = vec![0; finished.len()];
        for bike in &self.inputs.coming {
            if refused[bike.number] {
                continue;
            }
            let done = finished[bike.number].unwrap_or(now);
            minutes[bike.number] =
                score::open_minutes_between(moment(&bike.order), done, open_each_day);
        }
        minutes
    }

    /// How often a job started with a change of the paint colour.
    pub fn colour_changes(&self) -> usize {
        let changes =
            |event: &&Event| matches!(event.what, What::Start(t) if t.paint_change_minutes > 0);
        self.log.iter().filter(changes).count()
    }

    /// Which orders were finished on time, in the order of the day file.
    pub fn on_time(&self) -> Vec<bool> {
        self.outcomes().iter().map(Outcome::on_time).collect()
    }

    /// Points won out of 100 (D-027), or `None` for a run without orders. Before the end of
    /// the run: the score if nothing more were finished. A refused order wins nothing, like one that
    /// is never finished, so nobody gets a better score by refusing the hard ones.
    pub fn score(&self) -> Option<f64> {
        score::score(&self.inputs.factory.numbers.score, &self.outcomes())
    }

    /// The run in a few numbers, or `None` for a run without orders.
    pub fn summary(&self) -> Option<Summary> {
        let refused = self.refused().into_iter().filter(|&yes| yes).count();
        let accepted = (self.inputs.coming.len() - refused).max(1) as f64; // never divided by 0
        let on_time = self.on_time().into_iter().filter(|&yes| yes).count();
        let minutes: u64 = self.minutes_in_factory().iter().sum();
        Some(Summary {
            score: self.score()?, // `?`: without a score, `None` is also the answer here
            on_time: on_time as f64 / accepted,
            hours_in_factory: minutes as f64 / 60.0 / accepted,
            colour_changes: self.colour_changes(),
            profit: self.profit(),
            refused,
        })
    }

    /// Every amount that came in or went out (D-045), of a run that is over. `None` if the factory
    /// file has no money.
    pub fn entries(&self) -> Option<Vec<Entry>> {
        self.entries_at(None)
    }

    /// What has come in and gone out until this minute, with nothing from the time after it. The run
    /// itself may be further. From the last closing on, the run is over: then these are all entries.
    pub fn entries_until(&self, minute: u64) -> Option<Vec<Entry>> {
        self.entries_at(Some(minute).filter(|&minute| minute < self.inputs.closes))
    }

    fn entries_at(&self, now: Option<u64>) -> Option<Vec<Entry>> {
        let Inputs {
            factory,
            coming,
            closes,
            ..
        } = &*self.inputs;
        let numbers = &factory.numbers;
        let money = numbers.money.as_ref()?;
        let mut finished = self.finish_minutes();
        if let Some(now) = now {
            for end in &mut finished {
                *end = end.filter(|&minute| minute <= now);
            }
        }
        let until = now.unwrap_or(*closes);
        let late = self.open_minutes_since(|order| order.deadline, &finished, until);
        let refused = self.refused();
        Some(money.entries(
            numbers, coming, &self.log, &refused, &finished, &late, *closes, now,
        ))
    }

    /// What came in, less what went out, in the currency of the factory file. Not for a run that still
    /// goes on: before the end it already holds the rent of all days, and the highest penalty of each
    /// order that is not finished, even of those that have not arrived.
    pub fn profit(&self) -> Option<f64> {
        let cents: i64 = self.entries()?.iter().map(|entry| entry.cents).sum();
        Some(cents as f64 / 100.0)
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

    /// Orders the part of `express_part()` by van, or waits for the usual one, then runs to the next
    /// choice. `by_hand` is only for the log, see `What::ExpressPart`.
    pub fn order_express(&mut self, yes: bool, by_hand: bool) -> Result<(), String> {
        let Some(part) = self.express_part else {
            return Err("no part could come sooner".into());
        };
        self.choices_made += 1;
        if yes {
            if let MachineState::Broken(broken) = &mut self.floor.machines[part.machine].state {
                broken.part_arrives = part.arrives;
            }
            self.record(What::ExpressPart { part, by_hand });
        } else {
            self.record(What::UsualPart { part, by_hand });
        }
        self.run_to_next_choice();
        Ok(())
    }

    /// Calls in the mechanic of `call()`, or not, then runs to the next choice.
    pub fn call_in(&mut self, yes: bool, by_hand: bool) -> Result<(), String> {
        let Some(call) = self.call else {
            return Err("nobody could be called in".into());
        };
        self.choices_made += 1;
        if yes {
            if let MachineState::Broken(broken) = &mut self.floor.machines[call.machine].state {
                broken.mechanic = Some(MechanicAtWork {
                    mechanic: call.mechanic,
                    since: call.arrives,
                    until_done: true,
                });
            }
            self.floor.worked_until[call.mechanic] = Some(call.arrives + call.repair_minutes);
            self.record(What::CalledIn { call, by_hand });
        } else {
            self.record(What::NotCalledIn { call, by_hand });
        }
        self.run_to_next_choice();
        Ok(())
    }

    /// Accepts the order of `offer()`, or refuses it, then runs to the next choice.
    pub fn answer(&mut self, accept: bool) -> Result<(), String> {
        let Some(bike) = self.offer().cloned() else {
            return Err("no order waits for an answer".into());
        };
        self.choices_made += 1;
        if accept {
            self.receive(bike);
        } else {
            let place = self.floor.bikes.len();
            let state = BikeState::Refused;
            self.floor.bikes.push(Bike { state, ..bike }); // all but the state as in `bike`
            self.record(What::Refused { bike: place });
        }
        self.run_to_next_choice();
        Ok(())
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
                until_done: false,
            });
        }
        self.run_to_next_choice();
        Ok(())
    }

    /// Starts the conversion at this place in the list, or none, then runs to the next choice.
    pub fn convert(&mut self, place: Option<usize>) -> Result<(), String> {
        let options = self.conversions.len();
        if options == 0 {
            return Err("there is nothing to convert".into());
        }
        if let Some(place) = place {
            let Some(&conversion) = self.conversions.get(place) else {
                return Err(format!("no conversion {place}: there are {options}"));
            };
            let rules = self.inputs.factory.numbers.conversions.as_ref();
            let until = self.floor.now + rules.map_or(0, |rules| rules.minutes);
            let machine = &mut self.floor.machines[conversion.machine];
            machine.step = conversion.to;
            machine.state = MachineState::Converting { conversion, until };
            self.record(What::Converting {
                conversion,
                options,
            });
        }
        self.choices_made += 1;
        self.may_convert = false; // one answer for each question
        self.run_to_next_choice();
        Ok(())
    }

    /// Lets a rule answer all the questions and choose the repairs, the conversions and the jobs, until
    /// the run is over or until `stop_at` choices of all kinds have been made since the start.
    pub fn play(&mut self, rule: &Rule, stop_at: Option<usize>) -> Result<(), String> {
        while stop_at.is_none_or(|stop| self.choices_made < stop) {
            let factory = &self.inputs.factory;
            if let Some(part) = &self.express_part {
                let sooner = Sooner::by_express(factory, &self.floor, part);
                let yes = express::yes_by_hand(&sooner);
                let (yes, by_hand) = rule.pays_for(&sooner, yes);
                self.order_express(yes, by_hand)?;
            } else if let Some(call) = &self.call {
                // By hand it is always a yes: it is only asked where our own mechanic comes late.
                let sooner = Sooner::by_call(factory, &self.floor, call);
                let (yes, by_hand) = rule.pays_for(&sooner, true);
                self.call_in(yes, by_hand)?;
            } else if let Some(bike) = self.offer() {
                self.answer(rule.accepts(factory, &self.floor, &bike.order))?;
            } else if !self.repairs.is_empty() {
                self.send_mechanic(rule.choose_repair(factory, &self.floor, &self.repairs))?;
            } else if !self.conversions.is_empty() {
                self.convert(rule.choose_conversion(factory, &self.floor, &self.conversions))?;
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
        while self.is_over() {
            let Some(minute) = self.next_change() else {
                return;
            };
            self.live_through(minute);
            self.list_choices();
        }
    }

    fn list_choices(&mut self) {
        self.express_part = None;
        self.call = None;
        self.repairs = Vec::new();
        self.conversions = Vec::new();
        self.trios = Vec::new();
        if self.floor.now >= self.inputs.closes {
            return; // a very long job can end the morning after the last day: too late
        }
        self.ask_about_the_broken_ones();
        if self.express_part.is_some() || self.call.is_some() || self.offer().is_some() {
            return; // what is possible depends on the answer
        }
        let factory = &self.inputs.factory;
        self.repairs = possible_repairs(factory, &self.floor);
        if self.repairs.is_empty() && self.may_convert {
            let missing = steps_that_miss_a_machine(factory, &self.floor);
            self.may_convert = !missing.is_empty(); // else there is nothing to ask
            self.conversions = possible_conversions(factory, &self.floor, &missing);
        }
        if self.repairs.is_empty() && self.conversions.is_empty() {
            self.trios = possible_trios(factory, &self.floor);
        }
    }

    /// Of the machines that broke in this minute, the next one with a question: about a van if its part is
    /// missing, else about another mechanic. Each is looked at once.
    fn ask_about_the_broken_ones(&mut self) {
        let factory = &self.inputs.factory;
        while !self.just_broken.is_empty() && self.express_part.is_none() && self.call.is_none() {
            let machine = self.just_broken.remove(0);
            self.express_part = possible_express_part(factory, &self.floor, machine);
            self.call = possible_call(factory, &self.floor, machine);
        }
    }

    /// Everything that happens in this minute, before the first choice of it. The order
    /// matters: a job or a repair that ends in the minute of a breakdown ends first, and an exit spot
    /// that a cart empties in this minute is free for the bike whose job ends. Carts are sent when
    /// all that is over, so that it does not matter which of two jobs ended first. A shift
    /// that starts and a part that arrives need no action: the choices look at the clock.
    fn live_through(&mut self, minute: u64) {
        self.floor.now = minute;
        if minute.is_multiple_of(MINUTES_PER_DAY) {
            self.ask_about_conversions();
        }
        self.move_carts();
        self.end_jobs();
        self.end_repairs();
        self.end_conversions();
        self.end_shifts_of_mechanics();
        self.begin_repairs_of_those_called_in();
        self.break_machines();
        self.receive_orders();
        self.send_carts();
    }

    /// The next minute when something may become possible.
    fn next_change(&self) -> Option<u64> {
        let now = self.floor.now;
        let numbers = &self.inputs.factory.numbers;
        let workers = numbers.workers.iter().map(|worker| &worker.shift);
        let shifts = workers.chain(&numbers.mechanics);
        let repairs =
            broken_machines(&self.floor).filter_map(|(_, broken)| match broken.mechanic {
                Some(at_work) if at_work.since > now => Some(at_work.since), // on the way
                Some(at_work) => {
                    let done = at_work.since + broken.minutes_left;
                    let shift = &numbers.mechanics[at_work.mechanic];
                    let goes_home = shift.end_after(at_work.since);
                    Some(if at_work.until_done {
                        done
                    } else {
                        done.min(goes_home)
                    })
                }
                None => Some(broken.part_arrives).filter(|&minute| minute > now),
            });
        let conversions = self
            .floor
            .machines
            .iter()
            .filter_map(|machine| match machine.state {
                MachineState::Converting { until, .. } => Some(until),
                _ => None,
            });
        let arrival = self.inputs.coming.get(self.floor.bikes.len());
        let breakdown = self.inputs.breakdowns.get(self.breakdowns_past);
        let before_closing = shifts
            .map(|shift| shift.next_start(now))
            .chain(repairs)
            .chain(conversions)
            .chain(arrival.map(|bike| bike.order.release))
            .chain(breakdown.map(|breakdown| breakdown.minute))
            .filter(|&minute| minute <= self.inputs.closes);

        let job_ends = self.running.iter().map(|job| job.end);
        let rides = self.floor.carts.iter().filter_map(|cart| cart.ride);
        let cart_moments = rides.flat_map(|ride| [ride.fetches, ride.arrives]);
        // A started job and a ride go on after the last closing.
        let after_closing = job_ends.chain(cart_moments.filter(|&minute| minute > now));
        after_closing.chain(before_closing).min()
    }

    /// The orders that arrive now, or none if each of them waits for its answer: see `offer`. After the
    /// last closing nobody answers any more, and nobody works on them either.
    fn receive_orders(&mut self) {
        let now = self.floor.now;
        if self.inputs.factory.numbers.orders_can_be_refused && now < self.inputs.closes {
            return;
        }
        // They are in order of arrival, so after one that comes later all the others do too.
        while let Some(bike) = self.inputs.coming.get(self.floor.bikes.len())
            && bike.order.release <= now
        {
            self.receive(bike.clone());
        }
    }

    fn receive(&mut self, bike: Bike) {
        if !matches!(bike.state, BikeState::Finished { .. }) {
            self.floor.unfinished.push(self.floor.bikes.len());
        }
        self.floor.bikes.push(bike);
    }

    fn start(&mut self, trio: Trio) {
        let factory = &self.inputs.factory;
        let bike = &mut self.floor.bikes[trio.bike];
        let machine = &mut self.floor.machines[trio.machine];
        let step = trio.step;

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

        if bike.stands_in_area(factory) {
            self.floor.areas[step].taken -= 1;
        }
        bike.state = BikeState::InWork {
            step,
            worker: trio.worker,
            planned_end: work_starts + trio.planned_minutes,
        };
        machine.state = MachineState::InWork;
        if step == factory.numbers.paint_step && bike.order.colour.is_some() {
            machine.colour = bike.order.colour;
        }
        self.floor.worker_is_busy[trio.worker] = true;
        self.record(What::Start(trio));
        self.let_one_in(step);
        self.send_carts();
    }

    /// If there is a free place before this step, the bike that has been blocked the longest gets
    /// it. Called for each job that starts, and that frees one place at most.
    fn let_one_in(&mut self, step: usize) {
        let area = &mut self.floor.areas[step];
        if area.blocked.is_empty() || !area.has_room() {
            return;
        }
        let first = area.blocked.remove(0);
        area.taken += 1;
        let BikeState::Blocked { machine, .. } = self.floor.bikes[first].state else {
            return; // cannot happen: it is in the list of the blocked ones
        };
        let bike = BlockedBike {
            bike: first,
            machine,
            next_step: step,
        };
        if self.set_off(bike) {
            self.record(What::MovedOn(bike));
        }
    }

    /// The bike is done and has got a place before its next step. Without carts it is there at once.
    /// With carts it waits for one on the exit spot of its machine. In both cases the machine is free
    /// and the answer is `true`. `false`: the spot is taken, so it stays on the machine.
    fn set_off(&mut self, bike: BlockedBike) -> bool {
        let BlockedBike {
            bike: place,
            machine,
            next_step,
        } = bike;
        let on_the_way = |leg| BikeState::OnTheWay {
            machine,
            next_step,
            leg,
        };
        let this = &mut self.floor.machines[machine];
        let is_broken = matches!(this.state, MachineState::Broken(_)); // and it stays broken
        if self.floor.carts.is_empty() {
            self.floor.bikes[place].state = BikeState::WaitingFor { step: next_step };
        } else if this.exit_spot.is_none() {
            this.exit_spot = Some(place);
            let since = self.floor.now;
            self.floor.bikes[place].state = on_the_way(Leg::ExitSpot { since, cart: None });
        } else {
            self.floor.bikes[place].state = on_the_way(Leg::Machine);
            if !is_broken {
                this.state = MachineState::Blocked;
            }
            self.record(What::SpotTaken(bike));
            return false;
        }
        if !is_broken {
            this.state = MachineState::Free;
        }
        true
    }

    /// Sends idle carts to the bikes that wait for one, as long as there are both.
    fn send_carts(&mut self) {
        while let Some(ride) = next_ride(&self.inputs.factory, &self.floor) {
            self.floor.carts[ride.cart].ride = Some(ride);
            if let BikeState::OnTheWay {
                leg: Leg::ExitSpot { cart, .. },
                ..
            } = &mut self.floor.bikes[ride.bike].state
            {
                *cart = Some(ride.cart);
            }
            self.record(What::CartSent(ride));
        }
    }

    /// Carts take the bikes they came for, and unload those they brought.
    fn move_carts(&mut self) {
        let now = self.floor.now;
        for cart in 0..self.floor.carts.len() {
            let Some(ride) = self.floor.carts[cart].ride else {
                continue;
            };
            if ride.fetches == now {
                self.fetch(ride);
            }
            if ride.arrives == now {
                self.floor.bikes[ride.bike].state = BikeState::WaitingFor {
                    step: ride.next_step,
                };
                self.floor.carts[cart] = Cart {
                    before_step: Some(ride.next_step),
                    ride: None,
                };
            }
        }
    }

    /// The cart takes the bike from the exit spot. If another one is waiting for the spot on the
    /// machine, also on a broken one, it moves there.
    fn fetch(&mut self, ride: Ride) {
        let Ride { machine, .. } = ride;
        self.floor.machines[machine].exit_spot = None;
        if let BikeState::OnTheWay { leg, .. } = &mut self.floor.bikes[ride.bike].state {
            *leg = Leg::Cart(ride.cart);
        }
        if let MachineState::Free | MachineState::InWork = self.floor.machines[machine].state {
            return; // nobody is stuck on it, and this is quicker than looking at every bike
        }
        if let Some(bike) = self.floor.stuck_on(machine)
            && let BikeState::OnTheWay { next_step, .. } = self.floor.bikes[bike].state
        {
            let bike = BlockedBike {
                bike,
                machine,
                next_step,
            };
            self.set_off(bike);
            self.record(What::MovedOn(bike));
        }
    }

    fn end_jobs(&mut self) {
        let now = self.floor.now;
        let mut ended = Vec::new();
        // `take` moves the list out and leaves an empty one, which gets the unfinished jobs.
        for job in std::mem::take(&mut self.running) {
            if job.end > now {
                self.running.push(job);
                continue;
            }
            self.floor.worker_is_busy[job.trio.worker] = false;
            self.record(What::End(job.trio));
            ended.push(job.trio);
        }
        // Several bikes may want the last place in the same minute: the one that arrived first
        // gets it, whichever job was started first.
        ended.sort_by_key(|trio| trio.bike);
        for trio in ended {
            self.leave_machine(trio.bike, trio.machine);
        }
    }

    /// The bike sets off to its next step. Without a place there, it stays and blocks the machine.
    fn leave_machine(&mut self, place: usize, machine: usize) {
        let now = self.floor.now;
        let factory = &self.inputs.factory;
        let step = self.floor.machines[machine].step;
        let bike = &mut self.floor.bikes[place];
        let next = state_from(factory, &bike.order, step + 1, now);
        let BikeState::WaitingFor { step: next_step } = next else {
            bike.state = next; // finished
            self.floor.unfinished.retain(|&other| other != place);
            self.floor.machines[machine].state = MachineState::Free;
            return;
        };
        let leaving = BlockedBike {
            bike: place,
            machine,
            next_step,
        };
        let area = &mut self.floor.areas[next_step];
        if area.has_room() {
            area.taken += 1;
            self.set_off(leaving);
            return;
        }
        area.blocked.push(place);
        bike.state = BikeState::Blocked {
            machine,
            next_step,
            since: now,
        };
        self.floor.machines[machine].state = MachineState::Blocked;
        self.record(What::Blocked(leaving));
    }

    /// The repairs that are done. All of them end before anybody is asked to stay, because that depends on
    /// who is free.
    fn end_repairs(&mut self) {
        for place in 0..self.floor.machines.len() {
            let Some((repair, _)) = self.repair_going_on(place) else {
                continue;
            };
            if repair.minutes_left > 0 {
                continue;
            }
            let is_blocked = self.floor.stuck_on(place).is_some();
            self.floor.machines[place].state = if is_blocked {
                MachineState::Blocked
            } else {
                MachineState::Free
            };
            self.record(What::Repaired(repair));
        }
    }

    /// A mechanic whose shift ends in the middle of a repair goes home, or stays until it is done.
    fn end_shifts_of_mechanics(&mut self) {
        let now = self.floor.now;
        for place in 0..self.floor.machines.len() {
            let Some((repair, at_work)) = self.repair_going_on(place) else {
                continue;
            };
            let factory = &self.inputs.factory;
            let (mechanic, minutes_left) = (repair.mechanic, repair.minutes_left);
            let shift = &factory.numbers.mechanics[mechanic];
            if at_work.until_done || now < shift.end_after(at_work.since) {
                continue;
            }
            // After the last closing nothing begins any more: nobody would use the machine.
            let is_done_before_the_end = now + minutes_left <= self.inputs.closes;
            let stays =
                is_done_before_the_end && stays(factory, &self.floor, mechanic, minutes_left);
            let MachineState::Broken(broken) = &mut self.floor.machines[place].state else {
                continue; // cannot happen: a repair goes on here
            };
            if stays {
                broken.mechanic = Some(MechanicAtWork {
                    until_done: true,
                    ..at_work
                });
                self.floor.worked_until[mechanic] = Some(now + minutes_left);
                self.record(What::Stays(repair));
            } else {
                broken.minutes_left = minutes_left;
                broken.mechanic = None;
                self.record(What::Stopped(repair));
            }
        }
    }

    /// Whoever was called in starts in the minute when he is there.
    fn begin_repairs_of_those_called_in(&mut self) {
        for place in 0..self.floor.machines.len() {
            if let Some((repair, at_work)) = self.repair_going_on(place)
                && at_work.until_done
                && at_work.since == self.floor.now
            {
                self.record(What::CameIn(repair));
            }
        }
    }

    /// What is left of the repair at this machine, and the mechanic who does it, or who is on the way.
    fn repair_going_on(&self, place: usize) -> Option<(Repair, MechanicAtWork)> {
        let MachineState::Broken(broken) = self.floor.machines[place].state else {
            return None;
        };
        let at_work = broken.mechanic?;
        let repair = Repair {
            mechanic: at_work.mechanic,
            machine: place,
            size: broken.size,
            broken_since: broken.since,
            minutes_left: broken.work_left(self.floor.now),
        };
        Some((repair, at_work))
    }

    fn ask_about_conversions(&mut self) {
        self.may_convert = self.inputs.factory.numbers.conversions.is_some();
    }

    fn end_conversions(&mut self) {
        for place in 0..self.floor.machines.len() {
            let machine = &mut self.floor.machines[place];
            if let MachineState::Converting { conversion, until } = machine.state
                && until == self.floor.now
            {
                machine.state = MachineState::Free;
                self.record(What::Converted(conversion));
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
        let before = machine.state;
        machine.state = MachineState::Broken(Broken {
            since: breakdown.minute,
            size: breakdown.size,
            part_arrives: breakdown.minute + breakdown.wait_for_part_minutes,
            minutes_left: breakdown.hands_on_minutes,
            mechanic: None,
        });
        if let MachineState::Converting { conversion, .. } = before {
            machine.step = conversion.from;
        }
        self.record(What::Breakdown(breakdown));
        if let MachineState::Converting { conversion, .. } = before {
            self.record(What::NotConverted(conversion));
        }
        self.ask_about_conversions();
        self.just_broken.push(breakdown.machine);

        let is_here = |job: &RunningJob| job.trio.machine == breakdown.machine;
        if let Some(place) = self.running.iter().position(is_here) {
            let job = self.running.remove(place);
            self.pause(job);
        }
    }

    /// Stops a job whose machine broke. If the work had not started, because the colour was
    /// still being changed, the bike and the colour are as if the job had never begun. The bike is
    /// put aside before its step, even if no place is free there.
    fn pause(&mut self, job: RunningJob) {
        let RunningJob { trio, end, .. } = job;
        let bike = &mut self.floor.bikes[trio.bike];
        if self.floor.now > job.work_starts {
            bike.state = BikeState::Paused {
                step: trio.step,
                minutes_left: end - self.floor.now,
                worker: trio.worker,
            };
        } else {
            bike.state = job.bike_before;
            self.floor.machines[trio.machine].colour = job.colour_before;
        }
        if bike.stands_in_area(&self.inputs.factory) {
            self.floor.areas[trio.step].taken += 1;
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
    use crate::carts::{CartNumbers, Carts};
    use crate::factory::{FactoryNumbers, Shift, Worker};
    use crate::map::Drawing;
    use crate::score::ScoreRules;

    #[test]
    fn whoever_chooses_sees_neither_real_times_nor_orders_and_breakdowns_to_come() {
        // One step of 10 minutes, three machines, two workers and a mechanic. The first machine
        // breaks at once: that is seen. The second order arrives while the first is in work.
        // The two runs only differ in what is still to come: how long the first job really
        // takes (6 or 14 minutes) and what breaks later.
        let second_choice = |percent: u64, later: Vec<Breakdown>| {
            let factory = factory(vec![0, 0, 0], vec![Some(10.0)], vec![None], 2);
            let orders = vec![order(0), order(5), order(50)];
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

    #[test]
    fn whoever_chooses_sees_the_room_and_which_bikes_are_blocked() {
        // Three machines for a job of 10 minutes, then one for a job of 100, with one place before
        // it. The last machine breaks at minute 15.
        let steps = vec![Some(10.0), Some(100.0)];
        let factory = factory(vec![0, 0, 0, 1], steps, vec![None, Some(1)], 5);
        let percents = vec![vec![100, 100]; 4];
        let orders = vec![order(0), order(0), order(0), order(0)];
        let mut run =
            Simulation::new(factory, orders, percents, vec![breakdown(15, 3)], 1).unwrap();
        let area = |run: &Simulation, step: usize| {
            let area = &run.floor().areas[step];
            (area.places, area.taken, area.blocked.clone())
        };
        let on_machine = |machine| BikeState::Blocked {
            machine,
            next_step: 1,
            since: 10,
        };

        // Bikes 0, 1 and 2 start on machines 0, 1 and 2, and bike 3 finds no machine. At minute 10
        // all three are done, and bike 0 gets the place. Bike 3 is only on paper.
        for _ in 0..3 {
            assert_eq!(run.floor().now, 0);
            run.choose(0).unwrap();
        }
        assert_eq!(run.floor().now, 10);
        assert_eq!(area(&run, 0), (None, 0, vec![]));
        assert_eq!(area(&run, 1), (Some(1), 1, vec![1, 2]));
        assert_eq!(run.floor().bikes[1].state, on_machine(1));
        assert_eq!(run.floor().bikes[2].state, on_machine(2));
        assert_eq!(run.floor().machines[2].state, MachineState::Blocked);
        assert!(run.trios().iter().all(|trio| [0, 3].contains(&trio.bike)));

        // Bike 0 starts on machine 3, so bike 1 gets the place and machine 1 is free again.
        run.choose(0).unwrap();
        assert_eq!(run.floor().now, 10);
        assert_eq!(area(&run, 1), (Some(1), 1, vec![2]));
        assert_eq!(run.floor().machines[1].state, MachineState::Free);

        // Bike 3 starts too. Then bike 0 is put aside because its machine broke: 2 on 1 place.
        run.choose(0).unwrap();
        assert_eq!(run.floor().now, 15);
        assert_eq!(area(&run, 1), (Some(1), 2, vec![2]));
    }

    #[test]
    fn whoever_chooses_sees_which_bikes_are_on_their_way_and_when_the_carts_arrive() {
        // A machine for a job of 10 minutes, then one for a job of 100, and a cart that needs a
        // minute for each square: 3 from the door IN to A1, and 3 from there to b.
        let steps = vec![Some(10.0), Some(100.0)];
        let mut factory = factory(vec![0, 1], steps, vec![None, Some(1)], 2);
        let rows = [
            "# # # # # #",
            "IN . . . . OUT",
            "# a A1 b B1 #",
            "# # # # # #",
        ];
        let name = |text: &str| text.to_string();
        let map = Drawing {
            rows: rows.map(name).to_vec(),
            metres_per_square: 1,
            steps: vec![(name("A"), name("Cut")), (name("B"), name("Weld"))],
            machines: vec![(name("cut"), 0), (name("weld"), 1)],
        };
        let carts = CartNumbers {
            number: 1,
            metres_per_minute: 1,
            map,
        };
        factory.carts = Some(Carts::new(&carts).unwrap());
        let percents = vec![vec![100, 100]; 2];
        let orders = vec![order(0), order(0)];
        let mut run = Simulation::new(factory, orders, percents, vec![], 1).unwrap();

        // At minute 10 bike 0 is done, and bike 1 can be started on the same machine.
        run.choose(0).unwrap();
        let floor = run.floor();
        assert_eq!(floor.now, 10);
        assert!(run.trios().iter().all(|trio| trio.bike == 1));
        assert_eq!(floor.machines[0].state, MachineState::Free);
        assert_eq!(floor.machines[0].exit_spot, Some(0));
        let on_the_way = BikeState::OnTheWay {
            machine: 0,
            next_step: 1,
            leg: Leg::ExitSpot {
                since: 10,
                cart: Some(0),
            },
        };
        assert_eq!(floor.bikes[0].state, on_the_way);
        assert_eq!(floor.areas[1].taken, 1); // its place is kept
        let ride = floor.carts[0].ride.unwrap();
        assert_eq!((ride.bike, ride.fetches, ride.arrives), (0, 13, 16));
    }

    /// One model and `workers` workers who can do all of it, for the first 8 hours.
    fn factory(
        machine_steps: Vec<usize>,
        minutes: Vec<Option<f64>>,
        places: Vec<Option<usize>>,
        workers: usize,
    ) -> Factory {
        let shift = Shift { start: 0, end: 480 };
        let worker = |_| Worker {
            shift,
            speeds: vec![Some(1.0); minutes.len()],
        };
        let numbers = FactoryNumbers {
            machine_steps,
            workers: (0..workers).map(worker).collect(),
            base_minutes: vec![minutes],
            places,
            carts: None,
            mechanics: vec![shift],
            open_minutes: 960,
            paint_step: 0,
            paint_change_minutes: 8,
            score: ScoreRules {
                rush_order_counts: 3,
                late_order_wins: 0.5,
                hours_late_to_win_nothing: 8,
            },
            orders_can_be_refused: false,
            conversions: None,
            express_parts: None,
            mechanic_stays: None,
            mechanic_called_in: None,
            money: None,
        };
        Factory::new(numbers).unwrap()
    }

    fn order(release: u64) -> Order {
        Order {
            model: 0,
            quantity: 1,
            release,
            deadline: 100,
            colour: None,
            rush: false,
        }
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
