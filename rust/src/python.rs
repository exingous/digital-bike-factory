//! What Python sees: `import bikefactory_core`. No rules here, only the passage.

use pyo3::prelude::*;

// `#[...]` lines ask PyO3 to write the code that connects the function to Python.
#[pymodule]
mod bikefactory_core {
    use crate::call_in::Call;
    use crate::carts::Ride;
    use crate::choices::{Repair, Trio};
    use crate::conversion::Conversion;
    use crate::durations;
    use crate::expert::ExpertSettings;
    use crate::express::ExpressPart;
    use crate::factory::{Breakdown, Factory, FactoryNumbers, Order};
    use crate::facts::{
        CONVERSION_FACTS, Fact, JOB_FACTS, ORDER_FACTS, REPAIR_FACTS, SOONER_FACTS,
    };
    use crate::map;
    use crate::money::Reason;
    use crate::network::{self, Network};
    use crate::play_many::Game;
    use crate::rules::Rule;
    use crate::score::Summary;
    use crate::simulator::{self, BlockedBike, What};
    use crate::weighted_sum::Weights;
    use pyo3::exceptions::PyValueError;
    use pyo3::prelude::*;

    #[pyfunction]
    fn minutes_for_job(base_minutes: f64, speed: f64) -> PyResult<u32> {
        // An `Err(message)` from the rule becomes a Python ValueError.
        durations::minutes_for_job(base_minutes, speed).map_err(PyValueError::new_err)
    }

    /// Name, group, what it is divided by, lowest and highest value.
    type FactNumbers = (&'static str, &'static str, f64, f64, f64);

    /// The facts in the order of the weights: about a job, then about a repair.
    #[pyfunction]
    fn facts() -> Vec<FactNumbers> {
        let jobs = JOB_FACTS.iter().map(fact_numbers);
        jobs.chain(REPAIR_FACTS.iter().map(fact_numbers)).collect()
    }

    /// Those about an order that has just arrived, then about a conversion. They only count where orders
    /// can be refused or machines converted.
    #[pyfunction]
    fn more_facts() -> Vec<FactNumbers> {
        let orders = ORDER_FACTS.iter().map(fact_numbers);
        orders
            .chain(CONVERSION_FACTS.iter().map(fact_numbers))
            .collect()
    }

    /// Those about a machine that could work again sooner for money. They only count where there are
    /// express parts or where a mechanic can be called in.
    #[pyfunction]
    fn sooner_facts() -> Vec<FactNumbers> {
        SOONER_FACTS.iter().map(fact_numbers).collect()
    }

    fn fact_numbers<Of>(fact: &Fact<Of>) -> FactNumbers {
        let (lowest, highest) = fact.limits;
        (fact.name, fact.group, fact.divided_by, lowest, highest)
    }

    /// How large each number of a new network should typically be.
    #[pyfunction]
    fn network_first_sizes(with_more: bool, with_sooner: bool) -> Vec<f64> {
        network::first_sizes(with_more, with_sooner)
    }

    /// The score the network gives each option of one choice, see `Network::scores`.
    #[pyfunction]
    fn network_scores(numbers: Vec<f32>, are_repairs: bool, facts: Vec<f32>) -> PyResult<Vec<f32>> {
        let network = Network::new(&numbers).map_err(PyValueError::new_err)?;
        Ok(network.scores(are_repairs, &facts))
    }

    /// Score, share of the accepted orders on time, hours in the factory, colour changes, profit,
    /// refused orders.
    type SummaryNumbers = (f64, f64, f64, usize, Option<f64>, usize);

    /// The first run with the first rule, the second with the second, and so on. The runs
    /// themselves stay as they are.
    #[pyfunction]
    fn play_games(
        py: Python<'_>,
        runs: Vec<PyRef<'_, Simulation>>,
        rules: Vec<PythonRule>,
        cores: usize,
    ) -> PyResult<Vec<SummaryNumbers>> {
        let rules: Result<Vec<Rule>, String> =
            rules.into_iter().map(PythonRule::into_rule).collect();
        let rules = rules.map_err(PyValueError::new_err)?;
        if runs.len() != rules.len() {
            let message = format!("{} runs for {} rules", runs.len(), rules.len());
            return Err(PyValueError::new_err(message));
        }
        let starts = runs.iter().map(|run| &run.0);
        let games: Vec<Game> = starts.zip(&rules).collect();
        // Python has one lock, and only the thread that holds it may run Python. We hold it
        // here. `detach` puts it down while we play, because no Python is needed for that, and
        // takes it back at the end. Rust refuses to compile this if a Python object gets in.
        let played = py
            .detach(|| crate::play_many::play_games(&games, cores))
            .map_err(PyValueError::new_err)?;
        Ok(played.into_iter().map(summary_numbers).collect())
    }

    fn summary_numbers(run: Summary) -> SummaryNumbers {
        (
            run.score,
            run.on_time,
            run.hours_in_factory,
            run.colour_changes,
            run.profit,
            run.refused,
        )
    }

    /// Minute, reason, cents, order, machine.
    type EntryNumbers = (u64, &'static str, i64, Option<usize>, Option<usize>);

    /// Order, worker, machine, step, planned minutes, paint change minutes.
    type TrioNumbers = (usize, usize, usize, usize, u64, u64);

    /// Machine, mechanic, size, broken since, minutes left.
    type RepairNumbers = (usize, usize, usize, u64, u64);

    /// Machine, mechanic, old step, new step.
    type ConversionNumbers = (usize, usize, usize, usize);

    /// Machine, when the van is there, when the usual part is there.
    type ExpressNumbers = (usize, u64, u64);

    /// The same, and whether the rule by hand answered.
    type AnsweredNumbers = (usize, u64, u64, bool);

    /// Machine, mechanic, when he is there, when our own one would come, minutes of the repair.
    type CallNumbers = (usize, usize, u64, u64, u64);

    /// The same, and whether the rule by hand answered.
    type AnsweredCallNumbers = (usize, usize, u64, u64, u64, bool);

    /// Order, the machine it is on, the step it has to go to.
    type BlockedNumbers = (usize, usize, usize);

    /// Order, cart, machine, next step, metres empty, metres loaded, when it fetches the bike, when
    /// it arrives.
    type RideNumbers = (usize, usize, usize, usize, u64, u64, u64, u64);

    /// Minute, machine, size, hands-on minutes, wait for part minutes.
    type BreakdownNumbers = (u64, usize, usize, u64, u64);

    /// What an event is about. Python gets the numbers inside, without this wrapping.
    #[derive(IntoPyObject)]
    enum Subject {
        #[pyo3(transparent)]
        Order(usize),
        #[pyo3(transparent)]
        Job(TrioNumbers),
        #[pyo3(transparent)]
        Blocked(BlockedNumbers),
        #[pyo3(transparent)]
        Ride(RideNumbers),
        #[pyo3(transparent)]
        Repair(RepairNumbers),
        #[pyo3(transparent)]
        Breakdown(BreakdownNumbers),
        #[pyo3(transparent)]
        Conversion(ConversionNumbers),
        #[pyo3(transparent)]
        ExpressPart(AnsweredNumbers),
        #[pyo3(transparent)]
        Call(AnsweredCallNumbers),
    }

    /// How Python says who chooses: a name, the settings of the expert rule, one weight per fact, or
    /// the numbers of a network.
    #[derive(FromPyObject)]
    enum PythonRule {
        #[pyo3(transparent)]
        Simple(String),
        #[pyo3(transparent)]
        Expert(ExpertSettings),
        #[pyo3(transparent)]
        WeightedSum(Vec<f64>),
        #[pyo3(from_item_all)]
        Network { numbers: Vec<f32> },
    }

    impl PythonRule {
        fn into_rule(self) -> Result<Rule, String> {
            match self {
                PythonRule::Simple(name) => Rule::simple(&name),
                PythonRule::Expert(settings) => Ok(Rule::Expert(settings)),
                PythonRule::WeightedSum(all) => Weights::new(all).map(Rule::WeightedSum),
                PythonRule::Network { numbers } => {
                    Ok(Rule::Network(Box::new(Network::new(&numbers)?)))
                }
            }
        }
    }

    /// A Python class around the map.
    #[pyclass]
    struct FloorMap(map::FloorMap);

    #[pymethods]
    impl FloorMap {
        #[new]
        fn new(drawing: map::Drawing) -> PyResult<FloorMap> {
            let made = map::FloorMap::new(&drawing).map(FloorMap);
            made.map_err(|mistakes| PyValueError::new_err(mistakes.join("\n")))
        }

        /// Of the machines as in the factory file, then of the waiting area of each step, then
        /// IN and OUT.
        fn signs(&self) -> Vec<String> {
            self.0.signs.clone()
        }

        /// Between two signs of the map.
        fn metres(&self, from: &str, to: &str) -> PyResult<u64> {
            let place = |sign: &str| {
                let message = || PyValueError::new_err(format!("nothing has the sign '{sign}'"));
                self.0.place(sign).ok_or_else(message)
            };
            Ok(self.0.metres[place(from)?][place(to)?])
        }
    }

    /// A Python class around the simulator.
    #[pyclass]
    struct Simulation(simulator::Simulation);

    #[pymethods]
    impl Simulation {
        #[new]
        fn new(
            factory: FactoryNumbers,
            orders: Vec<Order>,
            percents: Vec<Vec<u64>>,
            breakdowns: Vec<Breakdown>,
            days: u64,
        ) -> PyResult<Simulation> {
            let factory = Factory::new(factory).map_err(PyValueError::new_err)?;
            simulator::Simulation::new(factory, orders, percents, breakdowns, days)
                .map(Simulation)
                .map_err(PyValueError::new_err)
        }

        fn copy(&self) -> Simulation {
            Simulation(self.0.clone())
        }

        fn now(&self) -> u64 {
            self.0.floor().now
        }

        /// The part that a van could bring.
        fn express_part(&self) -> Option<ExpressNumbers> {
            let part = self.0.express_part()?;
            Some((part.machine, part.arrives, part.instead_of))
        }

        fn order_express(&mut self, yes: bool) -> PyResult<()> {
            let ordered = self.0.order_express(yes, false);
            ordered.map_err(PyValueError::new_err)
        }

        /// The mechanic who could be called in.
        fn call(&self) -> Option<CallNumbers> {
            let call = self.0.call()?;
            Some((
                call.machine,
                call.mechanic,
                call.arrives,
                call.instead_of,
                call.repair_minutes,
            ))
        }

        fn call_in(&mut self, yes: bool) -> PyResult<()> {
            self.0.call_in(yes, false).map_err(PyValueError::new_err)
        }

        /// The order that waits for an answer.
        fn offer(&self) -> Option<usize> {
            self.0.offer().map(|bike| bike.number)
        }

        fn answer(&mut self, accept: bool) -> PyResult<()> {
            self.0.answer(accept).map_err(PyValueError::new_err)
        }

        fn trios(&self) -> Vec<TrioNumbers> {
            let trios = self.0.trios().iter();
            trios.map(|trio| self.trio_numbers(trio)).collect()
        }

        fn repairs(&self) -> Vec<RepairNumbers> {
            self.0.repairs().iter().map(repair_numbers).collect()
        }

        fn conversions(&self) -> Vec<ConversionNumbers> {
            let conversions = self.0.conversions().iter();
            conversions.map(conversion_numbers).collect()
        }

        fn convert(&mut self, place: Option<usize>) -> PyResult<()> {
            self.0.convert(place).map_err(PyValueError::new_err)
        }

        fn choose(&mut self, place: usize) -> PyResult<()> {
            self.0.choose(place).map_err(PyValueError::new_err)
        }

        fn send_mechanic(&mut self, place: usize) -> PyResult<()> {
            self.0.send_mechanic(place).map_err(PyValueError::new_err)
        }

        fn play(&mut self, rule: PythonRule, stop_at: Option<usize>) -> PyResult<()> {
            let rule = rule.into_rule().map_err(PyValueError::new_err)?;
            self.0.play(&rule, stop_at).map_err(PyValueError::new_err)
        }

        fn finish_minutes(&self) -> Vec<Option<u64>> {
            self.0.finish_minutes()
        }

        fn refused(&self) -> Vec<bool> {
            self.0.refused()
        }

        fn minutes_late(&self) -> Vec<u64> {
            self.0.minutes_late()
        }

        fn on_time(&self) -> Vec<bool> {
            self.0.on_time()
        }

        fn score(&self) -> Option<f64> {
            self.0.score()
        }

        fn summary(&self) -> Option<SummaryNumbers> {
            self.0.summary().map(summary_numbers)
        }

        fn entries(&self) -> Option<Vec<EntryNumbers>> {
            let entries = self.0.entries()?.into_iter();
            let numbers = entries.map(|entry| {
                let reason = reason_name(entry.reason);
                (
                    entry.minute,
                    reason,
                    entry.cents,
                    entry.order,
                    entry.machine,
                )
            });
            Some(numbers.collect())
        }

        /// Minute, what happened, to what, and for a choice the number of options.
        fn log(&self) -> Vec<(u64, &str, Subject, Option<usize>)> {
            let job = |trio: &Trio| Subject::Job(self.trio_numbers(trio));
            let blocked = |blocked: &BlockedBike| Subject::Blocked(self.blocked_numbers(blocked));
            let repair = |repair: &Repair| Subject::Repair(repair_numbers(repair));
            let breakdown = |b: &Breakdown| Subject::Breakdown(breakdown_numbers(b));
            let conversion = |c: &Conversion| Subject::Conversion(conversion_numbers(c));
            let express = |part: &ExpressPart, by_hand: bool| {
                Subject::ExpressPart((part.machine, part.arrives, part.instead_of, by_hand))
            };
            let call = |call: &Call, by_hand: bool| {
                Subject::Call((
                    call.machine,
                    call.mechanic,
                    call.arrives,
                    call.instead_of,
                    call.repair_minutes,
                    by_hand,
                ))
            };
            let mut events = Vec::new();
            for event in self.0.log() {
                let (what, subject, options) = match &event.what {
                    What::Refused { bike } => ("refused", Subject::Order(self.order(*bike)), None),
                    What::Choice { trio, options } => ("choice", job(trio), Some(*options)),
                    What::Start(trio) => ("start", job(trio), None),
                    What::Pause(trio) => ("pause", job(trio), None),
                    What::End(trio) => ("end", job(trio), None),
                    What::Blocked(b) => ("blocked", blocked(b), None),
                    What::SpotTaken(b) => ("spot taken", blocked(b), None),
                    What::MovedOn(b) => ("moved on", blocked(b), None),
                    What::CartSent(r) => ("cart sent", Subject::Ride(self.ride_numbers(r)), None),
                    What::Breakdown(b) => ("breakdown", breakdown(b), None),
                    What::ExpressPart { part, by_hand } => {
                        ("express part", express(part, *by_hand), None)
                    }
                    What::UsualPart { part, by_hand } => {
                        ("usual part", express(part, *by_hand), None)
                    }
                    What::CalledIn { call: c, by_hand } => ("called in", call(c, *by_hand), None),
                    What::NotCalledIn { call: c, by_hand } => {
                        ("not called in", call(c, *by_hand), None)
                    }
                    What::CameIn(r) => ("came in", repair(r), None),
                    What::Sent { repair: r, options } => ("sent", repair(r), Some(*options)),
                    What::Stopped(r) => ("stopped", repair(r), None),
                    What::Stays(r) => ("stays", repair(r), None),
                    What::Repaired(r) => ("repaired", repair(r), None),
                    What::Converting {
                        conversion: c,
                        options,
                    } => ("converting", conversion(c), Some(*options)),
                    What::Converted(c) => ("converted", conversion(c), None),
                    What::NotConverted(c) => ("not converted", conversion(c), None),
                };
                events.push((event.minute, what, subject, options));
            }
            events
        }
    }

    // Not visible from Python: this block has no `#[pymethods]`.
    impl Simulation {
        /// Python knows an order by its place in the day file, not by its arrival.
        fn order(&self, bike: usize) -> usize {
            self.0.floor().bikes[bike].number
        }

        fn trio_numbers(&self, trio: &Trio) -> TrioNumbers {
            (
                self.order(trio.bike),
                trio.worker,
                trio.machine,
                trio.step,
                trio.planned_minutes,
                trio.paint_change_minutes,
            )
        }

        fn blocked_numbers(&self, blocked: &BlockedBike) -> BlockedNumbers {
            (self.order(blocked.bike), blocked.machine, blocked.next_step)
        }

        fn ride_numbers(&self, ride: &Ride) -> RideNumbers {
            (
                self.order(ride.bike),
                ride.cart,
                ride.machine,
                ride.next_step,
                ride.empty_metres,
                ride.loaded_metres,
                ride.fetches,
                ride.arrives,
            )
        }
    }

    fn reason_name(reason: Reason) -> &'static str {
        match reason {
            Reason::Sale => "sale",
            Reason::Materials => "materials",
            Reason::Late => "late",
            Reason::Paint => "paint",
            Reason::Energy => "energy",
            Reason::RepairParts => "repair parts",
            Reason::ExpressPart => "express part",
            Reason::WorkAfterTheShift => "work after the shift",
            Reason::MechanicStays => "mechanic who stays",
            Reason::MechanicCalledIn => "mechanic called in",
            Reason::Conversion => "conversion",
            Reason::Wages => "wages",
            Reason::Rent => "rent",
            Reason::WearOfTheMachines => "wear of the machines",
            Reason::InsuranceAndOffice => "insurance and office",
        }
    }

    fn repair_numbers(repair: &Repair) -> RepairNumbers {
        (
            repair.machine,
            repair.mechanic,
            repair.size,
            repair.broken_since,
            repair.minutes_left,
        )
    }

    fn conversion_numbers(conversion: &Conversion) -> ConversionNumbers {
        let Conversion {
            mechanic,
            machine,
            from,
            to,
        } = *conversion;
        (machine, mechanic, from, to)
    }

    fn breakdown_numbers(breakdown: &Breakdown) -> BreakdownNumbers {
        (
            breakdown.minute,
            breakdown.machine,
            breakdown.size,
            breakdown.hands_on_minutes,
            breakdown.wait_for_part_minutes,
        )
    }
}
