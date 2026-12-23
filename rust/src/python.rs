//! What Python sees: `import bikefactory_core`. No rules here, only the passage.

use pyo3::prelude::*;

// `#[...]` lines ask PyO3 to write the code that connects the function to Python.
#[pymodule]
mod bikefactory_core {
    use crate::choices::Trio;
    use crate::factory::{Factory, FactoryNumbers, Order};
    use crate::simulator::{self, EventKind};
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
        ) -> PyResult<Simulation> {
            let factory = Factory::new(factory).map_err(PyValueError::new_err)?;
            Ok(Simulation(simulator::Simulation::new(
                factory, orders, percents,
            )))
        }

        fn copy(&self) -> Simulation {
            Simulation(self.0.clone())
        }

        fn now(&self) -> u64 {
            self.0.floor().now
        }

        fn trios(&self) -> Vec<TrioNumbers> {
            self.0.trios().iter().map(|t| self.numbers(t)).collect()
        }

        fn choose(&mut self, place: usize) -> PyResult<()> {
            self.0.choose(place).map_err(PyValueError::new_err)
        }

        fn play(&mut self, rule: &str, stop_at: Option<usize>) -> PyResult<()> {
            let rule = rules::by_name(rule).map_err(PyValueError::new_err)?;
            self.0.play(rule, stop_at).map_err(PyValueError::new_err)
        }

        fn finish_minutes(&self) -> Vec<Option<u64>> {
            self.0.finish_minutes()
        }

        /// Minute, what happened, the trio, and for a choice the number of options.
        fn log(&self) -> Vec<(u64, &str, TrioNumbers, Option<usize>)> {
            let mut events = Vec::new();
            for event in self.0.log() {
                let (what, options) = match event.kind {
                    EventKind::Choice { options } => ("choice", Some(options)),
                    EventKind::Start => ("start", None),
                    EventKind::End => ("end", None),
                };
                events.push((event.minute, what, self.numbers(&event.trio), options));
            }
            events
        }
    }

    // Not visible from Python: this block has no `#[pymethods]`.
    impl Simulation {
        /// Python knows an order by its place in the day file, not by its arrival.
        fn numbers(&self, trio: &Trio) -> TrioNumbers {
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
}
