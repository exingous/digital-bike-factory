//! The ways to choose. Whoever chooses gets what can be seen and the possible trios (or
//! repairs), and answers with the place of its favourite in that list.

use crate::buying::{self, Purchase};
use crate::choices::{Jobs, Repair, Trio};
use crate::conversion::Conversion;
use crate::expert::{self, ExpertSettings};
use crate::factory::Factory;
use crate::facts::work_left;
use crate::floor::Floor;
use crate::network::Network;
use crate::published;
use crate::seasonal::{self, WeekOfShift};
use crate::sooner::Help;
use crate::weighted_sum::{self, Weights};
use std::cmp::Ordering;

/// Someone who chooses, with the settings it needs. A new way to choose is one more line here
/// and one more in `choose_job`.
pub enum Rule {
    /// First in, first out (FIFO): the bike that arrived first.
    OldestFirst,
    /// Earliest due date (EDD).
    ClosestDeadline,
    /// Shortest processing time (SPT): the bike whose next step is the shortest.
    QuickestFirst,
    /// Apparent tardiness cost with setups (ATCS), see `expert.rs`.
    Expert(ExpertSettings),
    /// The sum of the facts of D-029, each times its weight, see `weighted_sum.rs`. A `Box` keeps them
    /// elsewhere in memory: they are large, and every `Rule` would take that much room.
    WeightedSum(Box<Weights>),
    /// The neural network, see `network.rs`.
    Network(Box<Network>),
}

impl Rule {
    /// In the order of `Weights::new`.
    pub fn with_weights(all: Vec<f64>) -> Result<Rule, String> {
        Ok(Rule::WeightedSum(Box::new(Weights::new(all)?)))
    }

    /// One of the simple rules, which need no settings, by its name.
    pub fn simple(name: &str) -> Result<Rule, String> {
        match name {
            "oldest-first" => Ok(Rule::OldestFirst),
            "closest-deadline" => Ok(Rule::ClosestDeadline),
            "quickest-first" => Ok(Rule::QuickestFirst),
            _ => Err(format!("unknown rule '{name}'")),
        }
    }

    /// How many seasonal people come in this week, to this shift (D-073). Of an AI that never learned to
    /// answer this, everybody comes.
    pub fn seasonal_people(&self, factory: &Factory, floor: &Floor, when: WeekOfShift) -> usize {
        let learned = match self {
            Rule::WeightedSum(weights) => {
                weighted_sum::seasonal_people(weights, factory, floor, when)
            }
            Rule::Network(network) => network.seasonal_people(factory, floor, when),
            _ => return seasonal::enough_people(factory, floor, when),
        };
        learned.unwrap_or_else(|| seasonal::everybody(factory, when))
    }

    /// Who of `could_learn` learns along with this job, by the place in that list, or nobody (D-069). The rules by
    /// hand never teach anybody, nor does an AI that never learned to answer this.
    pub fn who_learns(
        &self,
        factory: &Factory,
        floor: &Floor,
        job: &Trio,
        could_learn: &[usize],
    ) -> Option<usize> {
        match self {
            Rule::WeightedSum(weights) => {
                weighted_sum::who_learns(weights, factory, floor, job, could_learn)
            }
            Rule::Network(network) => network.who_learns(factory, floor, job, could_learn),
            _ => None,
        }
    }

    /// May finished bikes wait beside their machine today (D-075)? For the expert rule that is a setting, the
    /// same every day. The simple rules never let them, nor does an AI that never learned to answer this.
    pub fn lets_bikes_wait_beside(&self, floor: &Floor) -> bool {
        match self {
            Rule::Expert(settings) => settings.bikes_may_wait_beside,
            Rule::WeightedSum(weights) => weighted_sum::lets_bikes_wait_beside(weights, floor),
            Rule::Network(network) => network.lets_bikes_wait_beside(floor),
            _ => false,
        }
    }

    /// What to buy this morning of this material (D-065). Whoever never learned it leaves it to the
    /// simple rule, or a factory with stock would stand still for that reason alone.
    pub fn buys(&self, factory: &Factory, floor: &Floor, material: usize) -> Purchase {
        let learned = match self {
            Rule::WeightedSum(weights) => weighted_sum::buys(weights, factory, floor, material),
            Rule::Network(network) => network.buys(factory, floor, material),
            Rule::Expert(settings) => expert::buys(settings, factory, floor, material),
            _ => None,
        };
        learned.unwrap_or_else(|| buying::simple_rule(factory, floor, material))
    }

    /// Is it worth its price that a machine works again sooner: by a van, by a mechanic who is
    /// called in or by one who stays (D-051)? The simple rules know nothing of money: they never
    /// pay. Nor does an AI that never learned to answer this.
    pub fn pays_for(&self, factory: &Factory, floor: &Floor, help: &Help) -> bool {
        match self {
            Rule::Expert(settings) => expert::pays_for(settings, factory, floor, help),
            Rule::WeightedSum(weights) => weighted_sum::pays_for(weights, factory, floor, help),
            Rule::Network(network) => network.pays_for(factory, floor, help),
            Rule::OldestFirst | Rule::ClosestDeadline | Rule::QuickestFirst => false,
        }
    }

    /// The place in `Jobs::trios` of the job to start. There is always one.
    pub fn choose_job(&self, factory: &Factory, floor: &Floor, jobs: &Jobs) -> usize {
        let bikes = &floor.bikes;
        let trios = &jobs.trios;
        match self {
            // `|trio| ...` is a small function: it gives the number that has to be the lowest.
            Rule::OldestFirst => lowest_bike(trios, |trio| bikes[trio.bike].order.release as f64),
            Rule::ClosestDeadline => {
                lowest_bike(trios, |trio| bikes[trio.bike].order.deadline as f64)
            }
            Rule::QuickestFirst => lowest_bike(trios, |trio| {
                work_left(factory, &bikes[trio.bike]).map_or(0.0, |left| left.here)
            }),
            Rule::Expert(settings) => expert::choose_job(settings, factory, floor, trios),
            Rule::WeightedSum(weights) => weighted_sum::choose_job(weights, factory, floor, trios),
            Rule::Network(network) => network.choose_job(factory, floor, jobs),
        }
    }

    /// Like `choose_job`, where people may wait on purpose (see waiting.rs): whoever learned that goes through
    /// the jobs from the best one to the worst, and starts the first that is not better started later.
    /// `None`: all of them are, so nothing more now.
    pub fn job_or_wait(&self, factory: &Factory, floor: &Floor, jobs: &Jobs) -> Option<usize> {
        match self {
            Rule::WeightedSum(weights) => {
                weighted_sum::job_or_wait(weights, factory, floor, &jobs.trios)
            }
            Rule::Network(network) => network.job_or_wait(factory, floor, jobs),
            Rule::Expert(settings) => expert::job_or_wait(settings, factory, floor, &jobs.trios),
            _ => Some(self.choose_job(factory, floor, jobs)),
        }
    }

    /// The same for the repairs.
    pub fn repair_or_wait(
        &self,
        factory: &Factory,
        floor: &Floor,
        repairs: &[Repair],
    ) -> Option<usize> {
        match self {
            Rule::WeightedSum(weights) => {
                weighted_sum::repair_or_wait(weights, factory, floor, repairs)
            }
            Rule::Network(network) => network.repair_or_wait(factory, floor, repairs),
            _ => Some(self.choose_repair(factory, floor, repairs)),
        }
    }

    /// The place in `Jobs::trios` of the bike that goes into a large machine too (D-063), or `None`: the
    /// job starts with those that are in. All of them can go in. Whoever never learned this fills the
    /// machine up with the bikes that it would start first, like all the rules.
    pub fn choose_next_bike(&self, factory: &Factory, floor: &Floor, jobs: &Jobs) -> Option<usize> {
        let trios = &jobs.trios;
        let learned = match self {
            Rule::WeightedSum(weights) => {
                weighted_sum::choose_next_bike(weights, factory, floor, trios)
            }
            Rule::Network(network) => network.choose_next_bike(factory, floor, trios),
            _ => None,
        };
        learned.unwrap_or_else(|| Some(self.choose_job(factory, floor, jobs)))
    }

    /// The place of the repair to start. The simple rules all take the shortest, so that they only
    /// differ by the jobs. The expert first looks where the most machines are blocked because no
    /// place is free before the step of the broken one (D-026). `repairs` is never empty.
    pub fn choose_repair(&self, factory: &Factory, floor: &Floor, repairs: &[Repair]) -> usize {
        match self {
            Rule::WeightedSum(weights) => {
                weighted_sum::choose_repair(weights, factory, floor, repairs)
            }
            Rule::Network(network) => network.choose_repair(factory, floor, repairs),
            Rule::Expert(_) => shortest_repair(repairs, |repair| {
                let step = floor.machines[repair.machine].step;
                floor.areas[step].blocked.len()
            }),
            _ => shortest_repair(repairs, |_| 0),
        }
    }

    /// The place of the conversion to start (D-048), or `None` to leave all machines as they are. Only
    /// asked where machines can be converted. The simple rules never do it. `conversions` is never empty.
    pub fn choose_conversion(
        &self,
        factory: &Factory,
        floor: &Floor,
        conversions: &[Conversion],
    ) -> Option<usize> {
        if self.learned_from_few() {
            let few = published::offered_then(factory, floor, conversions);
            let those: Vec<Conversion> = few.iter().map(|&place| conversions[place]).collect();
            // `?`: nothing is chosen, so `None` here too.
            let chosen = self.choose_among(factory, floor, &those)?;
            return Some(few[chosen]);
        }
        self.choose_among(factory, floor, conversions)
    }

    /// See `published.rs`.
    pub fn learned_from_few(&self) -> bool {
        match self {
            Rule::WeightedSum(weights) => weights.learned_from_few(),
            Rule::Network(network) => network.learned_from_few(),
            _ => false,
        }
    }

    fn choose_among(
        &self,
        factory: &Factory,
        floor: &Floor,
        conversions: &[Conversion],
    ) -> Option<usize> {
        match self {
            Rule::Expert(settings) => {
                expert::choose_conversion(settings, factory, floor, conversions)
            }
            Rule::WeightedSum(weights) => {
                weighted_sum::choose_conversion(weights, factory, floor, conversions)
            }
            Rule::Network(network) => network.choose_conversion(factory, floor, conversions),
            Rule::OldestFirst | Rule::ClosestDeadline | Rule::QuickestFirst => None,
        }
    }
}

/// The bike with the lowest number; of equal ones, the one that arrived first. Then, for all the
/// simple rules, the worker and the machine that need the fewest minutes, change of colour
/// included; of equal ones, those that come first in the factory file.
fn lowest_bike(trios: &[Trio], number: impl Fn(&Trio) -> f64) -> usize {
    let minutes = |trio: &Trio| trio.planned_minutes + trio.paint_change_minutes;
    first_by(trios, |a, b| {
        // Each `then` only counts if everything before it is equal.
        number(a)
            .total_cmp(&number(b))
            .then(a.bike.cmp(&b.bike))
            .then(minutes(a).cmp(&minutes(b)))
            .then(a.worker.cmp(&b.worker))
            .then(a.machine.cmp(&b.machine))
    })
}

/// Of the repairs that count the most, the one with the least mechanic's work left; of equal ones,
/// the machine that broke first, then the machine and the mechanic that come first in the factory
/// file.
pub fn shortest_repair(repairs: &[Repair], counts: impl Fn(&Repair) -> usize) -> usize {
    first_by(repairs, |a, b| {
        counts(b) // b before a: here the highest number comes first
            .cmp(&counts(a))
            .then(a.minutes_left.cmp(&b.minutes_left))
            .then(a.broken_since.cmp(&b.broken_since))
            .then(a.machine.cmp(&b.machine))
            .then(a.mechanic.cmp(&b.mechanic))
    })
}

/// The place of the one that comes before all the others. `compare` never calls two of them
/// equal, so the order of the list changes nothing.
fn first_by<T>(list: &[T], compare: impl Fn(&T, &T) -> Ordering) -> usize {
    let mut best = 0;
    for place in 1..list.len() {
        if compare(&list[place], &list[best]).is_lt() {
            best = place;
        }
    }
    best
}

// Only compiled by `cargo test`: Python cannot hand a rule the same jobs in another order.
#[cfg(test)]
mod tests {
    use super::*;
    use crate::choices::{possible_jobs, possible_repairs};
    use crate::factory::{FactoryNumbers, Order, Shift, Worker};
    use crate::facts::{Fact, JOB_FACTS, REPAIR_FACTS};
    use crate::floor::{Area, Bike, BikeState, Broken, Machine, MachineState};
    use crate::network::first_sizes;
    use crate::score::ScoreRules;

    #[test]
    fn the_order_in_which_the_choices_are_listed_changes_nothing() {
        let factory = factory();
        let floor = floor();
        let facts = JOB_FACTS.len() + REPAIR_FACTS.len();
        let rules = [
            Rule::OldestFirst,
            Rule::ClosestDeadline,
            Rule::QuickestFirst,
            Rule::Expert(expert()),
            // Without weights all options are equal, and with these a few are.
            Rule::with_weights(vec![0.0; facts]).unwrap(),
            Rule::with_weights(vec![0.1; facts]).unwrap(),
            // Without numbers all options are equal.
            Rule::Network(Box::new(network(&[]))),
            Rule::Network(Box::new(farthest_from_average())),
        ];
        let mut jobs = possible_jobs(&factory, &floor);
        let mut repairs = possible_repairs(&factory, &floor);
        for rule in &rules {
            let job = jobs.trios[rule.choose_job(&factory, &floor, &jobs)];
            for _ in 0..jobs.trios.len() {
                jobs.trios.rotate_left(1);
                assert_eq!(jobs.trios[rule.choose_job(&factory, &floor, &jobs)], job);
                jobs.trios.reverse();
                assert_eq!(jobs.trios[rule.choose_job(&factory, &floor, &jobs)], job);
            }
            let repair = repairs[rule.choose_repair(&factory, &floor, &repairs)];
            repairs.reverse();
            assert_eq!(
                repairs[rule.choose_repair(&factory, &floor, &repairs)],
                repair
            );
        }
    }

    #[test]
    fn the_expert_repairs_a_converted_machine_for_its_step_of_now() {
        let (factory, mut floor) = (factory(), floor());
        let expert = Rule::Expert(expert());
        let first = |floor: &Floor| {
            let repairs = possible_repairs(&factory, floor);
            repairs[expert.choose_repair(&factory, floor, &repairs)].machine
        };
        // Machines 2 and 3 are broken, and other machines are blocked because of their step.
        assert_eq!(first(&floor), 2);
        floor.machines[2].step = 0; // nothing is blocked there
        assert_eq!(first(&floor), 3);
    }

    fn expert() -> ExpertSettings {
        ExpertSettings {
            work_takes_times: 2.0,
            long_job_costs: 1.0,
            hour_to_spare_costs: 1.0,
            must_go_now_wins: 1.0,
            too_late_costs: 1.0,
            paint_change_minute_costs: 0.1,
            speed_wins: 1.0,
            next_area_full_costs: 1.0,
            blocked_machine_wins: 1.0,
            conversion_must_ease: 1.0,
            help_must_win_hours: 1.0,
            waits_times_the_colour_change: 2.0,
            days_to_spare: None,
            express_days_to_spare: None,
            bikes_may_wait_beside: false,
            lends_only_if_two_stay: false,
            takes_lent_machines_back: false,
            leaves_room_for_each_material: false,
        }
    }

    /// Chooses the option that is the farthest from the average. For half of the jobs below the
    /// first unit gives 0.3, for the others 1.2, because their machine broke. So all of them are as
    /// far, and only the last digit of the average decides: this network notices everything.
    fn farthest_from_average() -> Network {
        let is_paused = |fact: &Fact<_>| fact.name == "half done, its machine broke";
        let paused = JOB_FACTS.iter().position(is_paused).unwrap();
        let start = JOB_FACTS.len() + REPAIR_FACTS.len() + 1;
        let (own, average, last) = (start + 1, start + 17, start + 34);
        network(&[
            (paused, 0, 0.9),
            (start, 0, 0.3),
            // Second layer: one unit for how far above the average, one for how far below.
            (own, 0, 1.0),
            (average, 0, -1.0),
            (own, 1, -1.0),
            (average, 1, 1.0),
            (last, 0, 1.0),
            (last, 1, 1.0),
        ])
    }

    /// Row, unit, number; see `Network::new`. The others are 0.
    fn network(numbers: &[(usize, usize, f32)]) -> Network {
        let mut all = vec![0.0; first_sizes(0).len()];
        for (row, unit, number) in numbers {
            all[row * 16 + unit] = *number;
        }
        Network::new(&all).unwrap()
    }

    /// Everything twice: machines, workers and mechanics.
    fn factory() -> Factory {
        let shift = |end| Shift { start: 0, end };
        let worker = || Worker {
            shift: shift(960),
            speeds: vec![Some(1.0), Some(0.7)],
        };
        let numbers = FactoryNumbers {
            machine_steps: vec![0, 0, 1, 1],
            base_minutes: vec![vec![Some(10.0), Some(10.0)]],
            workers: vec![worker(), worker()],
            places: vec![None, None],
            carts: None,
            mechanics: vec![shift(960), shift(900)],
            open_minutes: 960,
            paint_step: 0,
            paint_change_minutes: 8,
            score: ScoreRules {
                rush_order_counts: 3,
                late_order_wins: 0.5,
                hours_late_to_win_nothing: 8,
            },
            usual_work: vec![0.0; 2],
            conversions: None,
            express_parts: None,
            mechanic_stays: None,
            mechanic_called_in: None,
            stock: None,
            reputation: None,
            large_machines: None,
            people_may_wait: false,
            bikes_may_wait_beside: false,
            seasonal: None,
            learned_speeds: None,
            lessons: None,
            money: None,
        };
        Factory::new(numbers).unwrap()
    }

    /// The third morning. Equal bikes, some due two days ago, and a stopped job of 1 minute.
    fn floor() -> Floor {
        let paused = BikeState::Paused {
            step: 0,
            minutes_left: 1,
            worker: Some(0),
            large: None,
        };
        let waiting = |step| BikeState::WaitingFor { step };
        let states = [waiting(0), waiting(0), paused, paused, waiting(1)];
        let bikes = (states.into_iter().cycle().take(15).enumerate()).map(|(number, state)| Bike {
            number,
            order: Order {
                model: 0,
                release: 0,
                deadline: [0, 2900, 9000][number / 5],
                colour: [None, Some(0), Some(1)][number % 3],
                rush: false,
            },
            same_order_before: None,
            has_material_until: 0,
            state,
        });
        let machine = |step, state, colour| Machine {
            step,
            state,
            colour,
            exit_spot: vec![],
            bikes_on_it: 0,
            until: 0,
        };
        let area = |places, blocked| Area {
            places,
            taken: 3,
            blocked,
            beside: vec![],
        };
        let broken = MachineState::Broken(Broken {
            since: 5,
            size: 0,
            part_arrives: 5,
            not_before: 0,
            minutes_left: 60,
            mechanic: None,
        });
        Floor {
            now: 2 * 1440,
            orders_end: 2 * 1440 + 960,
            closes: 2 * 1440 + 960,
            season: 100,
            reputation: 100.0,
            out_late_this_week: 0,
            bikes: bikes.collect(),
            unfinished: (0..15).collect(),
            machines: vec![
                machine(0, MachineState::Free, Some(0)),
                machine(0, MachineState::Free, Some(1)),
                machine(1, broken, None),
                machine(1, broken, None),
            ],
            worker_is_busy: vec![false; 2],
            works: [vec![true; 2], vec![true; 2]],
            has_left: vec![false; 2],
            is_ill: vec![false; 2],
            practice: vec![],
            mechanic_is_missing: vec![false; 3],
            worker_until: vec![0; 2],
            worked_until: vec![None; 2],
            // No place is free before the second step, and two bikes are blocked because of it.
            areas: vec![area(None, vec![]), area(Some(3), vec![4, 9])],
            loading: None,
            may_wait_beside: false,
            carts: vec![],
            stock: vec![],
            lately: Default::default(),
            today: Default::default(),
        }
    }
}
