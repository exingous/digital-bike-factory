//! The factory and its orders, as numbers. Python turns names into positions in a list
//! ("Ana" is worker 0) before they get here.

use crate::durations::minutes_for_job;

// The `cfg_attr` lines only count when building for Python: PyO3 then writes the code that
// fills the struct from a Python dict with the same keys.

/// The factory file (D-008). A step, a machine, a model or a worker is its place in the list.
#[cfg_attr(feature = "python", derive(pyo3::FromPyObject), pyo3(from_item_all))]
pub struct FactoryNumbers {
    /// The step of each machine.
    pub machine_steps: Vec<usize>,
    /// Minutes for one bike: `base_minutes[model][step]`, `None` if the model skips the step.
    pub base_minutes: Vec<Vec<Option<f64>>>,
    pub workers: Vec<Worker>,
    pub paint_step: usize,
    pub paint_change_minutes: u64,
}

/// Every time is in minutes since the factory opened.
#[cfg_attr(feature = "python", derive(pyo3::FromPyObject), pyo3(from_item_all))]
pub struct Worker {
    pub shift_start: u64,
    pub shift_end: u64,
    /// One speed per step, `None` for a step this worker cannot do.
    pub speeds: Vec<Option<f64>>,
}

/// One line of the day file. Its bikes move together as one batch (D-010).
#[derive(Clone, Debug)]
#[cfg_attr(feature = "python", derive(pyo3::FromPyObject), pyo3(from_item_all))]
pub struct Order {
    pub model: usize,
    pub quantity: u64,
    pub release: u64,
    pub deadline: u64,
    pub colour: Option<usize>,
}

/// The factory, ready to be used: the planned minutes are worked out once, at the start.
pub struct Factory {
    pub numbers: FactoryNumbers,
    /// Minutes for one bike: `planned[worker][model][step]`.
    planned: Vec<Vec<Vec<Option<u64>>>>,
}

impl Factory {
    pub fn new(numbers: FactoryNumbers) -> Result<Factory, String> {
        let mut planned = Vec::new();
        for worker in &numbers.workers {
            let mut by_model = Vec::new();
            for base_minutes in &numbers.base_minutes {
                by_model.push(planned_by_step(base_minutes, &worker.speeds)?);
            }
            planned.push(by_model);
        }
        Ok(Factory { numbers, planned })
    }

    /// What anyone expects this job to take, or `None` if the worker cannot do it.
    pub fn planned_minutes(&self, worker: usize, step: usize, order: &Order) -> Option<u64> {
        let one_bike = self.planned[worker][order.model][step]?;
        Some(order.quantity * one_bike)
    }

    /// The first step a model needs, looking from `step` on. `None`: nothing left to do.
    pub fn next_step(&self, model: usize, step: usize) -> Option<usize> {
        let minutes = &self.numbers.base_minutes[model];
        (step..minutes.len()).find(|&later| minutes[later].is_some())
    }

    /// At 16:00 exactly the morning worker has left and the evening worker is there (D-022).
    pub fn is_present(&self, worker: usize, minute: u64) -> bool {
        let worker = &self.numbers.workers[worker];
        worker.shift_start <= minute && minute < worker.shift_end
    }
}

fn planned_by_step(
    base_minutes: &[Option<f64>],
    speeds: &[Option<f64>],
) -> Result<Vec<Option<u64>>, String> {
    let mut planned = Vec::new();
    for (base, speed) in base_minutes.iter().zip(speeds) {
        planned.push(match (base, speed) {
            // The one rule for minutes (D-009). `?` passes an error on to our caller.
            (Some(base), Some(speed)) => Some(u64::from(minutes_for_job(*base, *speed)?)),
            _ => None, // the model skips this step, or the worker cannot do it
        });
    }
    Ok(planned)
}
