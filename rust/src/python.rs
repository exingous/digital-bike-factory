//! What Python sees: `import bikefactory_core`. No rules here, only the passage.

use pyo3::prelude::*;

// `#[...]` lines ask PyO3 to write the code that connects the function to Python.
#[pymodule]
mod bikefactory_core {
    use crate::choices::{Repair, Trio};
    use crate::factory::{Breakdown, Factory, FactoryNumbers, Order};
    use crate::simulator::{self, What};
    use crate::{durations, rules};
    use pyo3::exceptions::PyValueError;
    use pyo3::prelude::*;

    #[pyfunction]
    fn minutes_for_job(base_minutes: f64, speed: f64) -> PyResult<u32> {
        // An `Err(message)` from the rule becomes a Python ValueError.
        durations::minutes_for_job(base_minutes, speed).map_err(PyValueError::new_err)
    }

    /// Order, worker, machine, planned minutes, paint change minutes.
    type TrioNumbers = (usize, usize, usize, u64, u64);

    /// Machine, mechanic, size, broken since, minutes left.
    type RepairNumbers = (usize, usize, usize, u64, u64);

    /// Minute, machine, size, hands-on minutes, wait for part minutes.
    type BreakdownNumbers = (u64, usize, usize, u64, u64);

    /// What an event is about. Python gets the numbers inside, without this wrapping.
    #[derive(IntoPyObject)]
    enum Subject {
        #[pyo3(transparent)]
        Job(TrioNumbers),
        #[pyo3(transparent)]
        Repair(RepairNumbers),
        #[pyo3(transparent)]
        Breakdown(BreakdownNumbers),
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

        fn trios(&self) -> Vec<TrioNumbers> {
            let trios = self.0.trios().iter();
            trios.map(|trio| self.trio_numbers(trio)).collect()
        }

        fn repairs(&self) -> Vec<RepairNumbers> {
            self.0.repairs().iter().map(repair_numbers).collect()
        }

        fn choose(&mut self, place: usize) -> PyResult<()> {
            self.0.choose(place).map_err(PyValueError::new_err)
        }

        fn send_mechanic(&mut self, place: usize) -> PyResult<()> {
            self.0.send_mechanic(place).map_err(PyValueError::new_err)
        }

        fn play(&mut self, rule: &str, stop_at: Option<usize>) -> PyResult<()> {
            let rule = rules::by_name(rule).map_err(PyValueError::new_err)?;
            let played = self.0.play(rule, rules::broken_first, stop_at);
            played.map_err(PyValueError::new_err)
        }

        fn finish_minutes(&self) -> Vec<Option<u64>> {
            self.0.finish_minutes()
        }

        fn minutes_late(&self) -> Vec<u64> {
            self.0.minutes_late()
        }

        fn score(&self) -> Option<f64> {
            self.0.score()
        }

        /// Minute, what happened, to what, and for a choice the number of options.
        fn log(&self) -> Vec<(u64, &str, Subject, Option<usize>)> {
            let job = |trio: &Trio| Subject::Job(self.trio_numbers(trio));
            let repair = |repair: &Repair| Subject::Repair(repair_numbers(repair));
            let breakdown = |b: &Breakdown| Subject::Breakdown(breakdown_numbers(b));
            let mut events = Vec::new();
            for event in self.0.log() {
                let (what, subject, options) = match &event.what {
                    What::Choice { trio, options } => ("choice", job(trio), Some(*options)),
                    What::Start(trio) => ("start", job(trio), None),
                    What::Pause(trio) => ("pause", job(trio), None),
                    What::End(trio) => ("end", job(trio), None),
                    What::Breakdown(b) => ("breakdown", breakdown(b), None),
                    What::Sent { repair: r, options } => ("sent", repair(r), Some(*options)),
                    What::Stopped(r) => ("stopped", repair(r), None),
                    What::Repaired(r) => ("repaired", repair(r), None),
                };
                events.push((event.minute, what, subject, options));
            }
            events
        }
    }

    // Not visible from Python: this block has no `#[pymethods]`.
    impl Simulation {
        /// Python knows an order by its place in the day file, not by its arrival.
        fn trio_numbers(&self, trio: &Trio) -> TrioNumbers {
            let order = self.0.floor().bikes[trio.bike].number;
            (
                order,
                trio.worker,
                trio.machine,
                trio.planned_minutes,
                trio.paint_change_minutes,
            )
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
