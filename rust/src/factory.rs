//! The factory and its orders, as numbers. Python turns names into positions in a list
//! ("Ana" is worker 0) before they get here.

use crate::call_in::CallRules;
use crate::carts::{CartNumbers, Carts};
use crate::conversion::ConversionRules;
use crate::durations::{ExactSpeed, divide_rounding_up, minutes_for_job, minutes_for_rest};
use crate::express::ExpressRules;
use crate::large::{self, Large, LargeNumbers, Usual};
use crate::learned_speeds::LearningNumbers;
use crate::lessons::LessonRules;
use crate::money::MoneyNumbers;
use crate::reputation::ReputationRules;
use crate::score::ScoreRules;
use crate::seasonal::SeasonalNumbers;
use crate::stays::StayRules;
use crate::stock::StockNumbers;

pub const MINUTES_PER_DAY: u64 = 24 * 60;

/// The step of a machine that is not in the hall: not delivered yet, or sold (`changes.rs`). It keeps its
/// place in all lists, and since it does no step, whoever counts machines never counts it.
pub const NO_STEP: usize = usize::MAX;

// The `cfg_attr` lines only count when building for Python: PyO3 then writes the code that
// fills the struct from a Python dict with the same keys.

/// The factory file (D-008). A step, a machine, a model or a worker is its place in the list.
#[derive(Clone)]
#[cfg_attr(feature = "python", derive(pyo3::FromPyObject), pyo3(from_item_all))]
pub struct FactoryNumbers {
    /// The usual step of each machine. One that was converted has another one: see `Machine::step`.
    pub machine_steps: Vec<usize>,
    /// Minutes for one bike: `base_minutes[model][step]`, `None` if the model skips the step.
    pub base_minutes: Vec<Vec<Option<f64>>>,
    pub workers: Vec<Worker>,
    /// How many bikes can wait before each step, for all its machines together (D-030). `None`:
    /// no limit.
    pub places: Vec<Option<usize>>,
    /// `None`: a bike is at its next step as soon as there is a place for it.
    pub carts: Option<CartNumbers>,
    /// Mechanics only differ by their shift.
    pub mechanics: Vec<Shift>,
    /// How long the factory is open each day: from the first shift to midnight.
    pub open_minutes: u64,
    pub paint_step: usize,
    pub paint_change_minutes: u64,
    pub score: ScoreRules,
    /// What an average day brings to each step, in base minutes. A season brings more or less (D-072).
    pub usual_work: Vec<f64>,
    /// `None`: no machine can be converted.
    pub conversions: Option<ConversionRules>,
    /// `None`: a broken machine waits for its usual part. Then the files of the website leave it out.
    #[cfg_attr(feature = "python", pyo3(default))]
    pub express_parts: Option<ExpressRules>,
    /// `None`: every mechanic goes home when the shift ends. Left out of those files too.
    #[cfg_attr(feature = "python", pyo3(default))]
    pub mechanic_stays: Option<StayRules>,
    /// `None`: nobody is called in from home. Left out of those files too.
    #[cfg_attr(feature = "python", pyo3(default))]
    pub mechanic_called_in: Option<CallRules>,
    /// `None`: all material is always there. Left out of those files too.
    #[cfg_attr(feature = "python", pyo3(default))]
    pub stock: Option<StockNumbers>,
    /// `None`: every order comes, however many bikes were late. Left out of those files too.
    #[cfg_attr(feature = "python", pyo3(default))]
    pub reputation: Option<ReputationRules>,
    /// Those that do more than 1 step for 1 bike with 1 person (D-063). `None`: there are none. Left
    /// out of those files too.
    #[cfg_attr(feature = "python", pyo3(default))]
    pub large_machines: Option<Vec<LargeNumbers>>,
    /// Whoever runs the factory may start nothing although something could start, see waiting.rs. Left
    /// out of those files too if not.
    #[cfg_attr(feature = "python", pyo3(default))]
    pub people_may_wait: bool,
    /// Somebody says each morning whether a finished bike may wait beside its machine when the area before
    /// its next step is full (D-075). Left out of those files too if not.
    #[cfg_attr(feature = "python", pyo3(default))]
    pub bikes_may_wait_beside: bool,
    /// Those who only work in the weeks when they are asked for (D-073). `None`: everybody always works.
    /// Left out of those files too.
    #[cfg_attr(feature = "python", pyo3(default))]
    pub seasonal: Option<SeasonalNumbers>,
    /// Nobody knows how fast people are, it is found out during the run, see learned_speeds.rs. `None`:
    /// everybody knows it. Left out of those files too.
    #[cfg_attr(feature = "python", pyo3(default))]
    pub learned_speeds: Option<LearningNumbers>,
    /// One person can teach another, see lessons.rs. `None`: what people can do never changes. Left out of
    /// those files too.
    #[cfg_attr(feature = "python", pyo3(default))]
    pub lessons: Option<LessonRules>,
    /// `None`: the factory file has no money, so nobody can say what a run earns.
    pub money: Option<MoneyNumbers>,
}

#[derive(Clone)]
#[cfg_attr(feature = "python", derive(pyo3::FromPyObject), pyo3(from_item_all))]
pub struct Worker {
    pub shift: Shift,
    /// One speed per step, `None` for a step this worker cannot do.
    pub speeds: Vec<Option<f64>>,
}

/// The same hours every day, in minutes since the factory opened that day.
#[derive(Clone, Copy, Debug, PartialEq)]
#[cfg_attr(feature = "python", derive(pyo3::FromPyObject), pyo3(from_item_all))]
pub struct Shift {
    pub start: u64,
    pub end: u64,
}

impl Shift {
    /// At 16:00 exactly the morning shift has left and the evening shift is there (D-022).
    /// `minute` counts from the first morning of the run, so `%` leaves the time of the day.
    pub fn includes(&self, minute: u64) -> bool {
        let today = minute % MINUTES_PER_DAY;
        self.start <= today && today < self.end
    }

    /// When it starts next, later than `minute`: today or tomorrow.
    pub fn next_start(&self, minute: u64) -> u64 {
        let today = minute - minute % MINUTES_PER_DAY + self.start;
        if today > minute {
            today
        } else {
            today + MINUTES_PER_DAY
        }
    }

    /// How many of the minutes between these two fall in this shift, on any day.
    pub fn minutes_within(&self, start: u64, end: u64) -> u64 {
        let on = |day: u64| {
            let morning = day * MINUTES_PER_DAY;
            let (comes, goes) = (morning + self.start, morning + self.end);
            goes.min(end).saturating_sub(comes.max(start))
        };
        (start / MINUTES_PER_DAY..=end / MINUTES_PER_DAY)
            .map(on)
            .sum()
    }

    /// When the shift that is going on at `minute` ends.
    pub fn end_after(&self, minute: u64) -> u64 {
        minute - minute % MINUTES_PER_DAY + self.end
    }
}

/// One bike. The other ones of the same order (D-061) look the same, and go their own way.
#[derive(Clone, Debug, PartialEq, Eq, PartialOrd, Ord)]
#[cfg_attr(feature = "python", derive(pyo3::FromPyObject), pyo3(from_item_all))]
pub struct Order {
    pub model: usize,
    /// This and the deadline count from the first morning of the run.
    pub release: u64,
    pub deadline: u64,
    pub colour: Option<usize>,
    /// Seen by whoever chooses, like the rest of the order. Counts 3 times (D-027).
    pub rush: bool,
}

/// One breakdown to come, drawn before the run starts (D-023).
#[derive(Clone, Copy, Debug, PartialEq)]
#[cfg_attr(feature = "python", derive(pyo3::FromPyObject), pyo3(from_item_all))]
pub struct Breakdown {
    pub minute: u64,
    pub machine: usize,
    /// Small, medium or large, as its place in the factory file.
    pub size: usize,
    pub hands_on_minutes: u64,
    pub wait_for_part_minutes: u64,
}

/// The factory, ready to be used: the planned minutes are worked out once, at the start.
#[derive(Clone)]
pub struct Factory {
    pub numbers: FactoryNumbers,
    pub carts: Option<Carts>,
    /// Machines that a sale left as the last ones made for their step: they stay with it (`changes.rs`).
    pub stay: Vec<usize>,
    /// Each at its place in the factory file, `None` for the ordinary ones. Empty if all are.
    pub(crate) large: Vec<Option<Large>>,
    /// How long the steps take where the usual machines of this factory do them.
    pub usual: Usual,
    /// `speeds[worker][step]`, exact.
    speeds: Vec<Vec<Option<ExactSpeed>>>,
    /// Minutes for one bike: `planned[worker][model][step]`.
    planned: Vec<Vec<Vec<Option<u64>>>>,
    /// Usual minutes of all the steps after this one, for one bike: `later[model][step]`.
    later: Vec<Vec<f64>>,
    /// The usual minutes of all the ways after this step, with each machine at its usual step:
    /// `ways[model][step]`.
    ways: Vec<Vec<f64>>,
}

impl Factory {
    pub fn new(numbers: FactoryNumbers) -> Result<Factory, String> {
        // `transpose` turns "maybe a result" into "a result, maybe of nothing", so that `?` can pass
        // a mistake on.
        let carts = numbers.carts.as_ref().map(Carts::new).transpose()?;
        Factory::with_carts(numbers, carts)
    }

    pub(crate) fn with_carts(
        numbers: FactoryNumbers,
        carts: Option<Carts>,
    ) -> Result<Factory, String> {
        let large = numbers.large_machines.clone().unwrap_or_default();
        let large = large::ready(&numbers, large)?;
        let usual = Usual::new(&numbers, &large);
        let mut planned = Vec::new();
        let mut speeds = Vec::new();
        for worker in &numbers.workers {
            let exact = |speed: &Option<f64>| speed.and_then(ExactSpeed::new);
            speeds.push(worker.speeds.iter().map(exact).collect());
            let mut by_model = Vec::new();
            for base_minutes in &numbers.base_minutes {
                by_model.push(planned_by_step(base_minutes, &worker.speeds)?);
            }
            planned.push(by_model);
        }
        // `flatten` skips the steps this model does not need.
        let after = |minutes: &[Option<f64>]| minutes.iter().flatten().sum();
        let later_steps = |minutes: &Vec<Option<f64>>| {
            let steps = 0..minutes.len();
            steps.map(|step| after(&minutes[step + 1..])).collect()
        };
        let ways_of = |minutes: &Vec<Option<f64>>| {
            ways_by_step(minutes, &numbers.machine_steps, &large, carts.as_ref())
        };
        Ok(Factory {
            stay: Vec::new(),
            later: usual.minutes.iter().map(later_steps).collect(),
            ways: numbers.base_minutes.iter().map(ways_of).collect(),
            carts,
            large,
            usual,
            numbers,
            speeds,
            planned,
        })
    }

    /// How long this step usually takes this bike, at speed 1.0; `None` if the model skips it. Where
    /// only ordinary machines do the step, that is its base minutes.
    pub fn usual_minutes(&self, step: usize, order: &Order) -> Option<f64> {
        self.usual.minutes[order.model][step]
    }

    /// The same for all the steps after this one.
    pub fn work_after(&self, step: usize, order: &Order) -> f64 {
        self.later[order.model][step]
    }

    /// The usual minutes of all the ways that a bike still has to go after this step, the wait for
    /// each cart included. 0 without carts: then a bike is at its next step at once.
    pub fn ways_after(&self, step: usize, order: &Order) -> f64 {
        self.ways[order.model][step]
    }

    /// What anyone expects this job to take, or `None` if the worker cannot do it.
    pub fn planned_minutes(&self, worker: usize, step: usize, order: &Order) -> Option<u64> {
        self.planned[worker][order.model][step]
    }

    /// From now on everybody takes this worker to be so fast at this step (learned_speeds.rs). All that was
    /// worked out from the speed before is worked out again, so that no answer is older than it.
    pub fn take_as_known(&mut self, worker: usize, step: usize, speed: f64) {
        let exact = ExactSpeed::new(speed);
        self.numbers.workers[worker].speeds[step] = Some(speed);
        self.speeds[worker][step] = exact;
        for (planned, base) in self.planned[worker]
            .iter_mut()
            .zip(&self.numbers.base_minutes)
        {
            let minutes = |base| divide_rounding_up(base as u128, exact?);
            planned[step] = base[step].and_then(minutes).map(u64::from);
        }
        for large in self.large.iter_mut().flatten() {
            large.take_as_known(worker, step, &self.numbers.workers[worker].speeds);
        }
    }

    /// What the rest of a stopped job takes, when `minutes_left` were left to worker `before`, or to
    /// somebody of speed 1.0. `None` if this worker cannot do the step.
    pub fn minutes_for_rest(
        &self,
        worker: usize,
        step: usize,
        minutes_left: u64,
        before: Option<usize>,
    ) -> Option<u64> {
        let before = match before {
            Some(before) => self.speeds[before][step]?,
            None => ExactSpeed::ONE,
        };
        Some(minutes_for_rest(
            minutes_left,
            before,
            self.speeds[worker][step]?,
        ))
    }

    /// The step that a model needs before this one.
    pub fn step_before(&self, model: usize, step: usize) -> usize {
        let minutes = &self.numbers.base_minutes[model];
        // `unwrap_or` can't be needed: a bike that goes to its next step has done one.
        let is_needed = |earlier: &usize| minutes[*earlier].is_some();
        (0..step).rev().find(is_needed).unwrap_or(0)
    }

    /// The first step a model needs, looking from `step` on. `None`: nothing left to do.
    pub fn next_step(&self, model: usize, step: usize) -> Option<usize> {
        let minutes = &self.numbers.base_minutes[model];
        (step..minutes.len()).find(|&later| minutes[later].is_some())
    }
}

/// For each step, the minutes of the ways after it, for a model with these base minutes.
fn ways_by_step(
    base_minutes: &[Option<f64>],
    machine_steps: &[usize],
    large: &[Option<Large>],
    carts: Option<&Carts>,
) -> Vec<f64> {
    let mut ways = vec![0.0; base_minutes.len()];
    let Some(carts) = carts else {
        return ways;
    };
    // From the last step to the first: the ways after a step are the next one and those after that.
    let mut so_far = 0.0;
    let mut next = None;
    for step in (0..base_minutes.len()).rev() {
        if base_minutes[step].is_some() {
            if let Some(next) = next {
                let is_here = |&machine: &usize| match large.get(machine) {
                    _ if machine_steps[machine] == NO_STEP => false,
                    Some(Some(large)) => large.does(step),
                    _ => machine_steps[machine] == step,
                };
                let machines: Vec<usize> = (0..machine_steps.len()).filter(is_here).collect();
                // No ride is needed where a machine does the next step in the same go. That is only
                // a minute or two, so it is counted all the same.
                so_far += carts.usual_minutes(&machines, next);
            }
            next = Some(step);
        }
        ways[step] = so_far;
    }
    ways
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
