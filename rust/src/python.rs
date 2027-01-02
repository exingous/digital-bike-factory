//! What Python sees: `import bikefactory_core`. No rules here, only the passage.

use crate::value::Value;
use pyo3::exceptions::{PyRuntimeError, PyTypeError};
use pyo3::prelude::*;
use pyo3::types::{PyBool, PyDict, PyFloat, PyInt, PyList, PyString, PyTuple};

pyo3::create_exception!(bikefactory_core, PoolError, PyRuntimeError);

/// What Python has read from a JSON file, as it is.
impl<'a, 'py> FromPyObject<'a, 'py> for Value {
    type Error = PyErr;

    fn extract(object: Borrowed<'a, 'py, PyAny>) -> PyResult<Value> {
        if object.is_none() {
            return Ok(Value::Nothing);
        }
        // Before the numbers: for Python, True is one of them.
        if let Ok(yes) = object.cast::<PyBool>() {
            return Ok(Value::YesOrNo(yes.is_true()));
        }
        if object.is_instance_of::<PyInt>() || object.is_instance_of::<PyFloat>() {
            // Python has whole numbers of any size. One that doesn't fit is as good as endless.
            return Ok(Value::Number(object.extract().unwrap_or(f64::INFINITY)));
        }
        if let Ok(text) = object.cast::<PyString>() {
            return Ok(Value::Text(one_spelling(&text)?));
        }
        if object.is_instance_of::<PyList>() || object.is_instance_of::<PyTuple>() {
            return Ok(Value::List(object.extract()?));
        }
        if let Ok(entries) = object.cast::<PyDict>() {
            let entry = |(name, value): (Bound<PyAny>, Bound<PyAny>)| {
                Ok((one_spelling(name.cast()?)?, value.extract()?))
            };
            let entries: PyResult<_> = entries.iter().map(entry).collect();
            return Ok(Value::Entries(entries?));
        }
        let message = format!("no JSON file has a {}", object.get_type());
        Err(PyTypeError::new_err(message))
    }
}

/// The other way: `numbers.rs` gives entries, and Python wants a dict.
impl<'py> IntoPyObject<'py> for Value {
    type Target = PyAny;
    type Output = Bound<'py, PyAny>;
    type Error = PyErr;

    fn into_pyobject(self, py: Python<'py>) -> PyResult<Bound<'py, PyAny>> {
        Ok(match self {
            Value::Nothing => py.None().into_bound(py),
            Value::YesOrNo(yes) => yes.into_pyobject(py)?.to_owned().into_any(),
            // Python tells 8 and 8.0 apart, and where a whole number is needed it must be 8.
            Value::Number(number) if number.fract() == 0.0 => {
                (number as i64).into_pyobject(py)?.into_any()
            }
            Value::Number(number) => number.into_pyobject(py)?.into_any(),
            Value::Text(text) => text.into_pyobject(py)?.into_any(),
            // A pair must be a tuple, and any other list may be one.
            Value::List(values) => PyTuple::new(py, values)?.into_any(),
            Value::Entries(entries) => {
                let dict = PyDict::new(py);
                for (name, value) in entries {
                    dict.set_item(name, value)?;
                }
                dict.into_any()
            }
        })
    }
}

/// There are two ways to write "é", which look the same: one sign, or an "e" and an accent. Here both
/// become the first one (Unicode calls it NFC), so that they are one name. Half a sign becomes `\u{FFFD}`.
fn one_spelling(text: &Bound<PyString>) -> PyResult<String> {
    if let Ok(text) = text.to_str()
        && text.is_ascii()
    {
        return Ok(text.to_string()); // nearly always
    }
    let unicode = text.py().import("unicodedata")?;
    let text = unicode.call_method1("normalize", ("NFC", text))?;
    let text = text.cast::<PyString>()?.to_string_lossy();
    // Python gives three for half a sign, and a browser one.
    Ok(text.replace("\u{FFFD}\u{FFFD}\u{FFFD}", "\u{FFFD}"))
}

// `#[...]` lines ask PyO3 to write the code that connects the function to Python.
#[pymodule]
mod bikefactory_core {
    use crate::absence;
    use crate::accounts::Accounts;
    use crate::advice;
    use crate::buying::Purchase;
    use crate::call_in::Call;
    use crate::carts::Ride;
    use crate::changes::{self, Change, Doing, MachineNews, Now};
    use crate::check;
    use crate::choices::{Repair, Trio};
    use crate::conversion::Conversion;
    use crate::director::{self, Ask, Decision, Director, Idea};
    use crate::director_opening;
    use crate::durations;
    use crate::expert::ExpertSettings;
    use crate::express::ExpressPart;
    use crate::factory::{Breakdown, Factory, FactoryNumbers, Order};
    use crate::facts::{self, FactNumbers, of_kind};
    use crate::fingerprint;
    use crate::format;
    use crate::genetic::{self, Evolution};
    use crate::hiring::{self, Hiring};
    use crate::illness::Illness;
    use crate::large;
    use crate::learning::{self, LearningNetwork};
    use crate::lessons;
    use crate::long_run::{self, Curve};
    use crate::made_up::{self, BreakdownSize, Kind, LuckNumbers, Pool};
    use crate::map;
    use crate::margin;
    use crate::needs;
    use crate::network::Network;
    use crate::numbers;
    use crate::orders;
    use crate::past_jobs;
    use crate::past_orders;
    use crate::play_many::{self, Game};
    use crate::rules::Rule;
    use crate::score::Summary;
    use crate::seasons;
    use crate::simulator::monday::Boss;
    use crate::simulator::{self, BlockedBike, What};
    use crate::sooner::Help;
    use crate::stock::{Delivery, Used};
    use crate::surprises::Surprises;
    use crate::training::{self, Played};
    use crate::training_file::{self, FactoryToLearn};
    use crate::value::Value;
    use crate::waiting::Person;
    use crate::weeks;
    use crate::what_if::{self, Weeks};
    use crate::who_can::{self, Chooser};
    use crate::world;
    use crate::years;
    use pyo3::exceptions::PyValueError;
    use pyo3::prelude::*;
    use std::sync::Arc;

    #[pymodule_export]
    const MINUTES_PER_DAY: u64 = crate::factory::MINUTES_PER_DAY;
    #[pymodule_export]
    const WORKING_DAYS: u64 = made_up::WORKING_DAYS;
    #[pymodule_export]
    const WEEKS: u64 = made_up::WEEKS;
    #[pymodule_export]
    const DAYS_TO_FINISH: u64 = made_up::DAYS_TO_FINISH;

    /// The most weeks that a long run can have (`long_run.rs`).
    #[pymodule_export]
    const MOST_WEEKS: u64 = long_run::MOST_WEEKS;
    #[pymodule_export]
    const USUAL_SEASON: u64 = seasons::USUAL;
    #[pymodule_export]
    const MOST_BIKES_IN_AN_ORDER: u64 = format::MOST_BIKES_IN_AN_ORDER;
    /// How many `with training` blocks are open. An environment variable, because the processes
    /// started inside a block get a copy of it: their test runs are closed too.
    #[pymodule_export]
    const OPEN_TRAININGS: &str = "BIKEFACTORY_OPEN_TRAININGS";

    /// A test run asked for during training, or a training run outside of it.
    #[pymodule_export]
    use super::PoolError;

    #[pyfunction]
    fn minutes_for_job(base_minutes: f64, speed: f64) -> PyResult<u32> {
        // An `Err(message)` from the rule becomes a Python ValueError.
        durations::minutes_for_job(base_minutes, speed).map_err(PyValueError::new_err)
    }

    // The rules of `orders.rs`.

    #[pyfunction]
    fn minute_of_day(clock: &str) -> PyResult<u64> {
        orders::minute(clock).map_err(PyValueError::new_err)
    }

    #[pyfunction]
    fn opens(starts: Vec<String>) -> String {
        let starts: Vec<&str> = starts.iter().map(String::as_str).collect();
        orders::opens(&starts).to_string()
    }

    #[pyfunction]
    fn open_minutes(opens: &str) -> PyResult<u64> {
        let opens = orders::minute(opens).map_err(PyValueError::new_err)?;
        Ok(orders::open_minutes(opens))
    }

    #[pyfunction]
    fn since_opening(clock: &str, opens: &str) -> PyResult<u64> {
        orders::since_opening(clock, opens).map_err(PyValueError::new_err)
    }

    #[pyfunction]
    fn unknown_model(model: &str, known: Vec<String>) -> Option<String> {
        let known: Vec<&str> = known.iter().map(String::as_str).collect();
        orders::unknown_model(model, &known)
    }

    #[pyfunction]
    fn no_paint(colour: Option<&str>, bought: Vec<String>, by_colour: bool) -> Option<String> {
        let bought: Vec<&str> = bought.iter().map(String::as_str).collect();
        orders::no_paint(colour, &bought, by_colour)
    }

    #[pyfunction]
    fn due_too_early(order: &str, release: u128, deadline: u128) -> Option<String> {
        orders::due_too_early(order, release, deadline)
    }

    #[pyfunction]
    fn bike_names(order: &str, quantity: u64) -> Vec<String> {
        orders::bike_names(order, quantity)
    }

    #[pyfunction]
    fn day_mistakes(bikes: Vec<String>, says_where_from: bool) -> Vec<String> {
        let bikes: Vec<&str> = bikes.iter().map(String::as_str).collect();
        orders::day_mistakes(&bikes, says_where_from)
    }

    #[pyfunction]
    fn in_a_run(order: &str, day: u64, days: u64) -> (String, u64) {
        orders::in_a_run(order, day, days)
    }

    #[pyfunction]
    fn weeks_of_orders(brings_orders: Vec<bool>) -> u64 {
        orders::weeks_of_orders(&brings_orders)
    }

    /// The facts that come with this kind of choice, in the order of the weights. 0: about a job, then
    /// about a repair. See `facts::of_kind`.
    #[pyfunction]
    fn facts_of(kind: usize) -> Vec<FactNumbers> {
        of_kind(kind)
    }

    #[pymodule_export]
    const KINDS_OF_CHOICES: usize = facts::KINDS_OF_CHOICES;

    /// All that can't work in this factory, as its file describes it: where, and a sentence.
    #[pyfunction]
    fn factory_mistakes(factory: Value) -> Vec<(String, String)> {
        let mistakes = check::mistakes(&factory).into_iter();
        mistakes.map(|it| (it.place, it.sentence)).collect()
    }

    /// The three of `numbers.rs`, each of a factory without mistakes.
    #[pyfunction]
    fn factory_numbers(factory: Value) -> Value {
        numbers::of_factory(&factory)
    }

    #[pyfunction]
    fn luck_numbers(factory: Value) -> Value {
        numbers::of_luck(&factory)
    }

    #[pyfunction]
    fn page_numbers(factory: Value) -> PyResult<Value> {
        numbers::of_page(&factory).map_err(PyValueError::new_err)
    }

    /// See `Kind::limits`.
    #[pyfunction]
    fn factory_limits() -> Vec<format::PlaceAndLimit> {
        format::FACTORY.limits(&[])
    }

    /// Its place in the factory file, its colour, what a bike of each model needs, the place that it
    /// takes, and what a usual day uses: see `MaterialNumbers`.
    type NeedNumbers = (usize, Option<usize>, Vec<u64>, (u64, u64), u64);

    /// What the bikes of this factory need of each material. It must be one without mistakes.
    #[pyfunction]
    fn materials(factory: Value) -> Vec<NeedNumbers> {
        let materials = needs::materials(&factory).into_iter();
        let numbers = materials.map(
            |needs::Material {
                 place_in_file,
                 numbers,
             }| {
                (
                    place_in_file,
                    numbers.colour,
                    numbers.needs,
                    numbers.place,
                    numbers.used_on_a_usual_day,
                )
            },
        );
        numbers.collect()
    }

    /// The score the network gives each option of one choice, see `Network::scores`.
    #[pyfunction]
    fn network_scores(numbers: Vec<f32>, are_repairs: bool, facts: Vec<f32>) -> PyResult<Vec<f32>> {
        let network = Network::new(&numbers).map_err(PyValueError::new_err)?;
        Ok(network.scores(are_repairs, &facts))
    }

    /// Score, share of the bikes on time, hours in the factory, colour changes, profit.
    type SummaryNumbers = (f64, f64, f64, usize, Option<f64>);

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
            .detach(|| play_many::play_games(&games, cores))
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

    /// Machine, mechanic, when he is there, when our own one would come, minutes of the repair.
    type CallNumbers = (usize, usize, u64, u64, u64);

    /// Order, the machine it is on, the step it has to go to.
    type BlockedNumbers = (usize, usize, usize);

    /// Order, cart, machine, next step, metres empty, metres loaded, when it fetches the bike, when
    /// it arrives.
    type RideNumbers = (usize, usize, usize, usize, u64, u64, u64, u64);

    /// See `reputation::Week`: reputation, due, late, ordered, stayed away, lost.
    type WeekNumbers = (f64, u64, u64, Option<u64>, f64, u64);

    /// Material, amount, paid, by express, when it arrives.
    type DeliveryNumbers = (usize, u64, u64, bool, u64);

    /// Order, material, amount.
    type UsedNumbers = (usize, usize, u64);

    /// The order that waits, or `None` if none does any more, and the material.
    type MissingNumbers = (Option<usize>, usize);

    /// Is it a worker? If not, it is a mechanic. Then the place in the list of those.
    type PersonNumbers = (bool, usize);

    /// The week, the shift of `SeasonalNumbers`, and how many people come.
    type AskedForNumbers = (u64, usize, usize);

    /// The job, who learns along, and the number of this lesson.
    type LessonNumbers = (TrioNumbers, usize, u64);

    /// Machine, its square, the price, and when it is ready.
    type MachineNumbers = (usize, Option<(usize, usize)>, Option<u64>, Option<u64>);

    /// There, and what is on its way.
    type InStockNumbers = (u64, Vec<DeliveryNumbers>);

    /// Minute, machine, size, hands-on minutes, wait for part minutes.
    type BreakdownNumbers = (u64, usize, usize, u64, u64);
    /// Worker, first day from 0, how many days.
    type IllnessDays = (usize, u64, u64);

    /// A moved machine: its name, the squares from and to, the metres of a ride to it and on before and
    /// after, and the open minutes that it stands still.
    type MovedNumbers = (String, (usize, usize), (usize, usize), (f64, f64), u64);

    /// The morning, what was asked, the step and the shift if the question has one, how many, what it
    /// costs in cents (below 0: it brings money), the facts behind it, and the machine if one is moved.
    type DecisionNumbers = (
        u64,
        &'static str,
        Option<usize>,
        Option<usize>,
        usize,
        i64,
        Vec<f64>,
        Option<MovedNumbers>,
    );

    /// What is asked, its step and its shift.
    fn asked(ask: Ask) -> (&'static str, Option<usize>, Option<usize>) {
        match ask {
            Ask::MoreMachines { step } => ("more machines", Some(step), None),
            Ask::FewerMachines { step } => ("fewer machines", Some(step), None),
            Ask::MorePeople { step, shift } => ("more people", Some(step), Some(shift)),
            Ask::FewerPeople { shift } => ("fewer people", None, Some(shift)),
            Ask::Move { step } => ("move a machine", Some(step), None),
        }
    }

    /// What is asked, step, shift, how many, what it earns more in a week and the standard error of that, in
    /// cents, and whether that is clearly more than nothing.
    type IdeaNumbers = (
        &'static str,
        Option<usize>,
        Option<usize>,
        usize,
        f64,
        f64,
        bool,
    );

    fn decision_numbers(decision: &Decision) -> DecisionNumbers {
        let (what, step, shift) = asked(decision.ask);
        let &Decision {
            minute,
            how_many,
            cost,
            facts,
            ..
        } = decision;
        let moved = decision.relocation.as_ref().map(|it| {
            let metres = it.metres;
            (it.name.clone(), it.from, it.to, metres, it.minutes)
        });
        (
            minute,
            what,
            step,
            shift,
            how_many,
            cost,
            facts.to_vec(),
            moved,
        )
    }

    /// The director fills an empty hall (`director_opening.rs`): the factory file, what its machines and
    /// 4 weeks of wages cost and what is left, in cents, and what was decided.
    #[pyfunction]
    fn director_opens(
        director: &str,
        data: Value,
        size: (u64, u64),
        money: f64,
        curve: &str,
    ) -> PyResult<(Value, u64, u64, u64, Vec<DecisionNumbers>)> {
        let director = director::called(director).map_err(PyValueError::new_err)?;
        let curve = Curve::read(curve).map_err(PyValueError::new_err)?;
        let opened = director_opening::director_opens(&director, &data, size, money, &curve);
        let (opened, decided) = opened.map_err(PyValueError::new_err)?;
        let decided = decided.iter().map(decision_numbers).collect();
        let (cost, wages) = (opened.machines_cost, opened.wages_of_4_weeks);
        Ok((opened.file, cost, wages, opened.left, decided))
    }

    /// What a director would know of each question about a factory file before its first morning, with
    /// this money in the bank: the kind of question, step and shift, and the facts.
    #[pyfunction]
    fn director_facts(file: Value, money: f64) -> Vec<(String, Vec<f64>)> {
        let cents = (money * 100.0).round() as i64;
        let s = director_opening::situation(&file, cents, None);
        let asks = Ask::all(&s).into_iter();
        asks.map(|ask| (format!("{ask:?}"), director::facts(&s, ask).to_vec()))
            .collect()
    }

    /// What an event is about. Python gets the numbers inside, without this wrapping.
    #[derive(IntoPyObject)]
    enum Subject {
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
        ExpressPart(ExpressNumbers),
        #[pyo3(transparent)]
        Call(CallNumbers),
        #[pyo3(transparent)]
        Delivery(DeliveryNumbers),
        #[pyo3(transparent)]
        Used(UsedNumbers),
        #[pyo3(transparent)]
        Missing(MissingNumbers),
        #[pyo3(transparent)]
        Person(PersonNumbers),
        /// A worker, by the place: who is ill, or who is new.
        #[pyo3(transparent)]
        Ill(usize),
        /// How many, for which step, the start of their shift, and the minute when they start.
        #[pyo3(transparent)]
        Hired((usize, usize, u64, u64)),
        #[pyo3(transparent)]
        FewerLeft((usize, usize, u64)),
        #[pyo3(transparent)]
        Lesson(LessonNumbers),
        #[pyo3(transparent)]
        AskedFor(AskedForNumbers),
        #[pyo3(transparent)]
        Machine(MachineNumbers),
        #[pyo3(transparent)]
        Decided(DecisionNumbers),
        /// Python gets `None`: the name of what happened says it all.
        #[pyo3(transparent)]
        Nothing(()),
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
        fn chooser(&self) -> Chooser {
            match self {
                PythonRule::Simple(_) => Chooser::Simple,
                PythonRule::Expert(settings) => Chooser::Expert {
                    buys: settings.days_to_spare.is_some(),
                },
                PythonRule::WeightedSum(all) => Chooser::weights(all.len()),
                PythonRule::Network { numbers } => Chooser::network(numbers.len()),
            }
        }

        fn into_rule(self) -> Result<Rule, String> {
            match self {
                PythonRule::Simple(name) => Rule::simple(&name),
                PythonRule::Expert(settings) => Ok(Rule::Expert(settings)),
                PythonRule::WeightedSum(all) => Rule::with_weights(all),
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
        fn new(factory: Value) -> PyResult<FloorMap> {
            let no_map = || PyValueError::new_err("this factory has no map");
            let drawing = check::drawing_of(&factory).ok_or_else(no_map)?;
            let made = map::FloorMap::new(&drawing).map(FloorMap);
            made.map_err(|mistakes| PyValueError::new_err(map::sentences(mistakes)))
        }

        /// Of the machines as in the factory file, then of the waiting area of each step, then
        /// IN and OUT.
        fn signs(&self) -> Vec<String> {
            self.0.signs().map(String::from).collect()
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

    fn during_a_training() -> bool {
        std::env::var(OPEN_TRAININGS).is_ok_and(|open| open != "0")
    }

    #[pymodule_export]
    const GENERATIONS: u64 = training::GENERATIONS;
    #[pymodule_export]
    const WEEKS_A_CANDIDATE: u64 = genetic::WEEKS;
    #[pymodule_export]
    const JUDGING_RUNS: (u64, u64) = (training::JUDGING_RUNS.start, training::JUDGING_RUNS.end);
    #[pymodule_export]
    const UNSEEN_RUNS: (u64, u64) = (training::UNSEEN_RUNS.start, training::UNSEEN_RUNS.end);

    #[pyfunction]
    fn new_network(seed: u64, choices: usize) -> Vec<f64> {
        learning::new_network(seed, choices)
    }

    /// A whole factory file for an empty hall, what its machines and 4 weeks of wages cost, and what is
    /// left, in cents (`open.rs`).
    #[pyfunction]
    fn open_factory(
        data: Value,
        size: (u64, u64),
        money: f64,
        bikes_per_day: u64,
        machines: crate::open::Machines,
        people: crate::open::People,
    ) -> PyResult<(Value, u64, u64, u64)> {
        let wish = crate::open::Wish {
            size,
            money,
            bikes_per_day,
            machines,
            people,
        };
        let opened = crate::open::open(&data, &wish).map_err(PyValueError::new_err)?;
        let (cost, wages) = (opened.machines_cost, opened.wages_of_4_weeks);
        Ok((opened.file, cost, wages, opened.left))
    }

    /// The machines and people that so many bikes a day need.
    #[pyfunction]
    fn reckon_factory(
        data: Value,
        bikes_per_day: u64,
    ) -> PyResult<(crate::open::Machines, crate::open::People)> {
        crate::open::reckon(&data, bikes_per_day).map_err(PyValueError::new_err)
    }

    #[pyfunction]
    fn factory_fingerprint(factory: Value) -> String {
        fingerprint::of_factory(&factory)
    }

    #[pyfunction]
    fn facts_fingerprint(py: Python<'_>, factory: Value) -> PyResult<String> {
        let kinds = to_learn(py, factory)?.kinds_of_choices();
        Ok(fingerprint::of_facts(kinds))
    }

    #[pyfunction]
    fn runs_fingerprint(luck: LuckNumbers, has_reputation: bool) -> PyResult<String> {
        fingerprint::of_runs(&luck, has_reputation).map_err(PyValueError::new_err)
    }

    #[pyfunction]
    fn kinds_of_choices(py: Python<'_>, factory: Value) -> PyResult<usize> {
        Ok(to_learn(py, factory)?.kinds_of_choices())
    }

    /// The questions of who_can.rs.
    #[pyfunction]
    fn can_choose(rule: PythonRule, choice: &str) -> bool {
        rule.chooser().can_choose(choice)
    }

    #[pyfunction]
    fn choices_left_out(
        py: Python<'_>,
        factory: Value,
        rule: PythonRule,
    ) -> PyResult<Vec<&'static str>> {
        let there = to_learn(py, factory)?.choices_there();
        Ok(rule.chooser().leaves_out(there))
    }

    #[pyfunction]
    fn learned_from_few(rule: PythonRule) -> bool {
        rule.chooser().learned_from_few()
    }

    #[pyfunction]
    fn are_all_the_facts(names: Vec<String>) -> bool {
        who_can::are_all_the_facts(&names)
    }

    /// Whether it does anything that an ordinary machine doesn't, see check.rs.
    #[pyfunction]
    fn is_large(machine: Value) -> bool {
        !check::is_ordinary(&machine)
    }

    #[pyfunction]
    fn steps_of_a_job(
        steps: Vec<String>,
        of_machine: Vec<String>,
        in_one_go: bool,
        of_model: Vec<String>,
        first: &str,
    ) -> Vec<String> {
        large::steps_of_a_job(&steps, &of_machine, in_one_go, &of_model, first)
    }

    #[pymodule_export]
    const AIM: &str = training::AIM_NAME;
    #[pymodule_export]
    const NO_AIM: &str = training::NO_AIM;

    #[pyfunction]
    fn are_todays_facts(fingerprint: &str) -> bool {
        fingerprint::are_todays_facts(fingerprint)
    }

    /// Of what two trainings are `about`, see training_file.rs.
    #[pyfunction]
    fn differences(was: Value, wanted: Value) -> Vec<String> {
        training_file::differences(&was, &wanted)
    }

    #[pyfunction]
    fn best_generation(profits: Vec<f64>) -> Option<usize> {
        training::best(&profits)
    }

    #[pyfunction]
    fn middle_training(profits: Vec<f64>) -> Option<usize> {
        training::middle(&profits)
    }

    /// The margins of margin.rs.
    #[pyfunction]
    fn margin_of(gaps: Vec<f64>) -> f64 {
        margin::of(&gaps)
    }

    #[pyfunction]
    fn margin_of_trainings(gaps: Vec<f64>, mine: Vec<f64>, theirs: Vec<f64>) -> PyResult<f64> {
        margin::of_trainings(&gaps, &mine, &theirs).map_err(PyValueError::new_err)
    }

    #[pyfunction]
    fn verdict(average: f64, margin: f64) -> &'static str {
        margin::verdict(average, margin)
    }

    #[pymodule_export]
    const TRAININGS_WITH_A_MARGIN: (usize, usize) = margin::TRAININGS;

    /// PyO3 fills our structs from what Python has, so the numbers of `numbers.rs` go through a dict.
    fn to_learn(py: Python<'_>, file: Value) -> PyResult<FactoryToLearn> {
        let numbers = numbers::of_factory(&file).into_pyobject(py)?.extract()?;
        let luck = numbers::of_luck(&file).into_pyobject(py)?.extract()?;
        Ok(FactoryToLearn {
            file,
            numbers,
            luck,
        })
    }

    /// The file of a new training. `start`: another name than "nothing", and the numbers of the network
    /// that it goes on with.
    #[pyfunction]
    fn begin_network(
        py: Python<'_>,
        factory: Value,
        seed: u64,
        start: Option<(String, Vec<f64>)>,
    ) -> PyResult<Value> {
        let factory = to_learn(py, factory)?;
        if let Some((_, numbers)) = &start {
            let why = who_can::why_it_cant_go_on(numbers.len(), factory.kinds_of_choices());
            why.map_or(Ok(()), |why| Err(PyValueError::new_err(why)))?;
        }
        let new = || {
            let choices = factory.kinds_of_choices();
            ("nothing".into(), learning::new_network(seed, choices))
        };
        let (started_from, numbers) = start.unwrap_or_else(new);
        let file = factory.new_file(&LearningNetwork::new(seed, started_from, numbers));
        file.map_err(PyValueError::new_err)
    }

    #[pyfunction]
    fn begin_genetic(
        py: Python<'_>,
        factory: Value,
        seed: u64,
        generations: u64,
        weeks: u64,
    ) -> PyResult<Value> {
        let factory = to_learn(py, factory)?;
        let choices = factory.kinds_of_choices();
        let file = factory.new_file(&Evolution::new(seed, choices, generations, weeks));
        file.map_err(PyValueError::new_err)
    }

    /// A Python class around a training that goes on.
    #[pyclass]
    struct Training(training::Training);

    #[pymethods]
    impl Training {
        #[new]
        fn new(
            py: Python<'_>,
            factory: Value,
            judging_runs: Vec<u64>,
            file: Value,
            generations: u64,
        ) -> PyResult<Training> {
            training::Training::new(to_learn(py, factory)?, judging_runs, &file, generations)
                .map(Training)
                .map_err(PyValueError::new_err)
        }

        /// All the games that it needs now.
        fn play(&self, py: Python<'_>, cores: usize) -> PyResult<Vec<Played>> {
            if !during_a_training() {
                let message = "a training only plays inside `with training(factory)`, which keeps \
                               the test runs closed meanwhile";
                return Err(PoolError::new_err(message));
            }
            let play = |place| self.0.play(place);
            // See `play_games`.
            py.detach(|| play_many::on_many_cores(self.0.games(), cores, play))
                .map_err(PyValueError::new_err)
        }

        fn go_on(&mut self, played: Vec<Played>) -> PyResult<Option<Value>> {
            self.0.go_on(&played).map_err(PyValueError::new_err)
        }

        fn now(&self) -> Value {
            self.0.now()
        }
    }

    /// A Python class around the search for the machine to buy, see `advice.rs`.
    #[pyclass]
    struct Advice(advice::Advice);

    #[pymethods]
    impl Advice {
        /// `file`: the factory as it was read. `judging`: how many runs judge.
        #[new]
        fn new(
            file: Value,
            factory: FactoryNumbers,
            luck: LuckNumbers,
            rule: PythonRule,
            judging: usize,
        ) -> PyResult<Advice> {
            let rule = rule.into_rule().map_err(PyValueError::new_err)?;
            advice::Advice::new(&file, factory, luck, rule, judging)
                .map(Advice)
                .map_err(PyValueError::new_err)
        }

        /// How many it needs now.
        fn games(&self) -> usize {
            self.0.games()
        }

        /// What each of these games earns. Only some of them, so that Python can be stopped in between.
        fn play(
            &self,
            py: Python<'_>,
            first: usize,
            how_many: usize,
            cores: usize,
        ) -> PyResult<Vec<f64>> {
            let play = |place| self.0.play(first + place);
            // See `play_games`.
            py.detach(|| play_many::on_many_cores(how_many, cores, play))
                .map_err(PyValueError::new_err)
        }

        fn go_on(&mut self, earned: Vec<f64>) -> PyResult<Option<Value>> {
            self.0.go_on(&earned).map_err(PyValueError::new_err)
        }
    }

    /// A Python class around the runs with and without a change, see `what_if.rs`.
    #[pyclass]
    struct WhatIf(what_if::WhatIf);

    #[pymethods]
    impl WhatIf {
        /// `file`: the factory as it was read. `changes`: sentences. `runs`: how many.
        #[new]
        fn new(
            file: Value,
            factory: FactoryNumbers,
            luck: LuckNumbers,
            rules: Vec<PythonRule>,
            changes: Vec<String>,
            runs: usize,
        ) -> PyResult<WhatIf> {
            let rules = rules.into_iter().map(PythonRule::into_rule);
            let rules: Result<Vec<Rule>, String> = rules.collect();
            rules
                .and_then(|rules| what_if::WhatIf::new(file, factory, luck, rules, &changes, runs))
                .map(WhatIf)
                .map_err(PyValueError::new_err)
        }

        fn games(&self) -> usize {
            self.0.games()
        }

        /// How each of these games went. Only some of them, so that Python can be stopped in between.
        fn play(
            &self,
            py: Python<'_>,
            first: usize,
            how_many: usize,
            cores: usize,
        ) -> PyResult<Vec<Weeks>> {
            let play = |place| self.0.play(first + place);
            // See `play_games`.
            py.detach(|| play_many::on_many_cores(how_many, cores, play))
                .map_err(PyValueError::new_err)
        }

        fn answer(&self, played: Vec<Weeks>) -> PyResult<Value> {
            self.0.answer(&played).map_err(PyValueError::new_err)
        }
    }

    /// One week of the website, with these changes or as it is without any: the profit, the late bikes and
    /// the changes in words. See `what_if.rs`.
    #[pyfunction]
    fn week_of_the_website(
        file: Value,
        factory: FactoryNumbers,
        luck: LuckNumbers,
        number: u64,
        changes: Vec<String>,
        rule: PythonRule,
    ) -> PyResult<(f64, usize, Vec<String>)> {
        let rule = rule.into_rule().map_err(PyValueError::new_err)?;
        what_if::week_of_the_website(factory, &luck, &file, number, &changes, &rule)
            .map_err(PyValueError::new_err)
    }

    /// What one can say of a person without playing. `None`: nobody has this name.
    #[pyfunction]
    fn skills(file: Value, name: &str) -> Option<Value> {
        absence::skills(&file, name)
    }

    /// A Python class around the runs without somebody, see `absence.rs`.
    #[pyclass]
    struct Absence(absence::Absence);

    #[pymethods]
    impl Absence {
        /// `file`: the factory as it was read. `days`: `None` for good. `runs`: how many judge.
        #[new]
        fn new(
            py: Python<'_>,
            file: Value,
            rule: PythonRule,
            usual_lessons: Value,
            name: &str,
            days: Option<u64>,
            runs: usize,
        ) -> PyResult<Absence> {
            let rule = rule.into_rule().map_err(PyValueError::new_err)?;
            absence::Absence::new(to_learn(py, file)?, rule, usual_lessons, name, days, runs)
                .map(Absence)
                .map_err(PyValueError::new_err)
        }

        /// How many it needs now. 0: it is over.
        fn games(&self) -> usize {
            self.0.games()
        }

        /// How each of these games went. Only some of them, so that Python can be stopped in between.
        fn play(
            &self,
            py: Python<'_>,
            first: usize,
            how_many: usize,
            cores: usize,
        ) -> PyResult<Vec<absence::Went>> {
            let play = |place| self.0.play(first + place);
            // See `play_games`.
            py.detach(|| play_many::on_many_cores(how_many, cores, play))
                .map_err(PyValueError::new_err)
        }

        fn go_on(&mut self, played: Vec<absence::Went>) -> PyResult<Value> {
            self.0.go_on(&played).map_err(PyValueError::new_err)
        }
    }

    /// How many bikes, model, release, deadline, colour, rush.
    type OrderNumbers = (u64, usize, u64, u64, Option<usize>, bool);

    /// A Python class around a made-up run that nobody has played yet.
    #[pyclass]
    struct MadeUpRun(made_up::MadeUpRun);

    #[pymethods]
    impl MadeUpRun {
        #[new]
        fn new(
            numbers: LuckNumbers,
            pool: &str,
            number: u64,
            kind: &str,
            days: u64,
        ) -> PyResult<MadeUpRun> {
            let pool = Pool::called(pool).map_err(PyValueError::new_err)?;
            let kind = Kind::called(kind).map_err(PyValueError::new_err)?;
            made_up::MadeUpRun::new(&numbers, pool, number, kind, days, during_a_training())
                .map(MadeUpRun)
                .map_err(PoolError::new_err)
        }

        /// A run of so many weeks of orders, which is over on its last day (D-077, `long_run.rs`).
        /// `curve`: like "day 1: 100, day 260: 150", the bikes of a usual day. A ValueError if it
        /// makes no sense.
        #[staticmethod]
        fn long(
            numbers: LuckNumbers,
            pool: &str,
            number: u64,
            kind: &str,
            weeks: u64,
            curve: Option<&str>,
        ) -> PyResult<MadeUpRun> {
            let pool = Pool::called(pool).map_err(PyValueError::new_err)?;
            let kind = Kind::called(kind).map_err(PyValueError::new_err)?;
            let curve = curve.map(Curve::read).transpose();
            let curve = curve.map_err(PyValueError::new_err)?;
            let curve = curve.as_ref();
            let training = during_a_training();
            made_up::MadeUpRun::long(&numbers, pool, number, kind, weeks, curve, training)
                .map(MadeUpRun)
                .map_err(PoolError::new_err)
        }

        /// By time, with minutes from the first morning.
        fn orders(&self) -> Vec<OrderNumbers> {
            let orders = self.0.orders.iter();
            let numbers = orders.map(|order| {
                let Order {
                    model,
                    release,
                    deadline,
                    colour,
                    rush,
                } = order.each;
                (order.quantity, model, release, deadline, colour, rush)
            });
            numbers.collect()
        }

        /// Where each of these stands as a day file has it, see `orders::in_their_days`.
        fn in_their_days(&self) -> Vec<(u64, String, u64, u64)> {
            orders::in_their_days(&self.0.orders)
        }

        /// Of each order, as `orders` lists them.
        fn needs_reputation(&self) -> Vec<f64> {
            let orders = self.0.orders.iter();
            orders.map(|order| order.needs_reputation).collect()
        }

        fn season(&self) -> u64 {
            self.0.season
        }

        fn seasons_of_weeks(&self) -> Option<Vec<u64>> {
            self.0.seasons_of_weeks.clone()
        }

        fn percents(&self) -> Vec<Vec<u64>> {
            self.0.percents.clone()
        }

        fn breakdowns(&self) -> Vec<BreakdownNumbers> {
            self.0.breakdowns.iter().map(breakdown_numbers).collect()
        }

        fn illnesses(&self) -> Vec<IllnessDays> {
            self.0.illnesses.iter().map(illness_days).collect()
        }

        /// What happens in the world of a long run (`world.rs`), for `Simulation`. `None` where
        /// nothing can.
        fn world(&self) -> Option<world::World> {
            Some(self.0.world.clone()).filter(world::World::can_change)
        }

        /// Of each thing that happens: the week from 1, "demand", "price", "wages" or "large order",
        /// and how large, in percent or days of orders. For whoever judges the run afterwards: no
        /// method gets it.
        fn surprises(&self) -> Vec<(u64, String, i64)> {
            let happens = self.0.world.happens.iter();
            happens
                .map(|it| (it.week + 1, it.kind.clone(), it.size))
                .collect()
        }

        /// At its first choice, without a way back through Python.
        #[pyo3(signature = (factory, changes = None, past_jobs = None))]
        fn start(
            &self,
            factory: FactoryNumbers,
            changes: Option<&Changes>,
            past_jobs: Option<&PastJobs>,
        ) -> PyResult<Simulation> {
            let factory = Factory::new(factory).map_err(PyValueError::new_err)?;
            let hiring = changes.map_or_else(Hiring::default, |changes| changes.1.clone());
            let director = changes.and_then(|changes| changes.2.clone());
            let changes = changes.map_or(Vec::new(), |changes| changes.0.clone());
            let past_jobs = past_jobs.map_or(Vec::new(), |jobs| jobs.0.finished.clone());
            let run = &self.0;
            let started = run.start_of_a_boss(factory, changes, hiring, past_jobs, director);
            started.map(Simulation).map_err(PyValueError::new_err)
        }
    }

    /// A Python class around the orders of a file, see `past_orders.rs`.
    #[pyclass]
    struct PastOrders(past_orders::PastOrders);

    #[pymethods]
    impl PastOrders {
        /// A ValueError with one line for each thing that makes no sense.
        #[new]
        fn new(text: &str, factory: Value) -> PyResult<PastOrders> {
            let read = past_orders::read(text, &factory);
            read.map(PastOrders)
                .map_err(|why| PyValueError::new_err(why.join("\n")))
        }

        fn in_words(&self) -> String {
            self.0.in_words()
        }

        fn left_out(&self) -> Option<String> {
            self.0.left_out.clone()
        }

        fn bikes_per_day(&self) -> u64 {
            self.0.bikes_per_day()
        }

        /// Of new orders.
        fn weeks(&self) -> u64 {
            self.0.weeks
        }

        fn run(&self, numbers: LuckNumbers, seed: &str) -> MadeUpRun {
            MadeUpRun(self.0.run(&numbers, seed))
        }
    }

    /// The step times of days that were not made up, for `bikes` bikes. A seed of one's own can't
    /// give the luck of a pool: that has other names.
    #[pyfunction]
    fn step_times(bikes: usize, steps: usize, typical_gap: f64, seed: &str) -> Vec<Vec<u64>> {
        made_up::step_times(bikes, steps, typical_gap, &format!("own days {seed}"))
    }

    /// Who is ill on these days.
    #[pyfunction]
    fn illnesses(numbers: LuckNumbers, days: u64, seed: &str) -> Vec<IllnessDays> {
        let drawn = numbers.who_is_ill(days, &format!("own days {seed}"));
        drawn.iter().map(illness_days).collect()
    }

    /// The same for their breakdowns.
    #[pyfunction]
    fn breakdowns(
        sizes: Vec<BreakdownSize>,
        machines: u64,
        open_minutes: u64,
        days: u64,
        seed: &str,
    ) -> Vec<BreakdownNumbers> {
        let whose = format!("own days {seed}");
        let drawn = made_up::breakdowns(&sizes, machines, open_minutes, days, &whose);
        drawn.iter().map(breakdown_numbers).collect()
    }

    /// A Python class around what the boss buys, moves and sells, see `changes.rs`.
    #[pyclass]
    struct Changes(Vec<Change>, Hiring, Option<Arc<Boss>>);

    #[pymethods]
    impl Changes {
        /// A ValueError with the reason if one of them can't be done.
        ///
        /// `director`: who decides about machines and people each Monday (`director.rs`), and the curve
        /// of the bikes a usual day, as the boss typed it.
        #[new]
        #[pyo3(signature = (factory, sentences, days, whose_luck, director = None))]
        fn new(
            py: Python,
            factory: Value,
            sentences: Vec<String>,
            days: (u64, u64),
            whose_luck: &str,
            director: Option<(String, Option<String>)>,
        ) -> PyResult<Changes> {
            let changes = changes::read(&factory, &sentences, days, whose_luck)
                .map_err(PyValueError::new_err)?;
            let hiring = hiring::read(&factory, &sentences, days.0, whose_luck)
                .map_err(PyValueError::new_err)?;
            let director = match director {
                None => None,
                Some(_) if !changes.is_empty() || !hiring.planned.is_empty() => {
                    let why = "with a director, plan no changes: it buys and hires";
                    return Err(PyValueError::new_err(why));
                }
                Some(_) if !factory.has("money") || !factory.has("machines_to_buy") => {
                    let why = "a director needs a factory with `money` and `machines_to_buy`";
                    return Err(PyValueError::new_err(why));
                }
                Some((name, curve)) => {
                    let curve = curve.as_deref().map(Curve::read).transpose();
                    let curve = curve.map_err(PyValueError::new_err)?;
                    let director = director::called(&name).map_err(PyValueError::new_err)?;
                    let mut luck = None;
                    if matches!(director, Director::Try(_)) {
                        let numbers = numbers::of_luck(&factory).into_pyobject(py)?;
                        let mut of_a_future: LuckNumbers = numbers.extract()?;
                        // The seasons to come are unknown, and so are surprises.
                        if let Some(vary) = &mut of_a_future.orders_vary {
                            vary.season_percent = 0;
                        }
                        of_a_future.surprises = None;
                        luck = Some(of_a_future);
                    }
                    let boss = Boss::new(director, &factory, curve, whose_luck, luck);
                    Some(Arc::new(boss))
                }
            };
            Ok(Changes(changes, hiring, director))
        }

        /// The name and the shift of each person who is hired, in the order in which they come.
        fn newcomers(&self, factory: Value) -> Vec<(String, String)> {
            let new = hiring::newcomers(&factory, &self.1.planned).into_iter();
            new.map(|(name, shift)| (name, shift.to_string())).collect()
        }

        /// The name of each machine that is bought, and that of the offer.
        fn bought(&self) -> Vec<(&str, &str)> {
            let bought = self.0.iter().filter_map(|change| match &change.doing {
                Doing::Buy { offer, .. } => Some((&*change.name, &**offer)),
                _ => None,
            });
            bought.collect()
        }
    }

    #[pymodule_export]
    const FITTED: [(&str, f64, f64, f64); 6] = weeks::FITTED;

    /// The quick factory that thinks in weeks (`weeks.rs`), with a factory file and the orders of a long run.
    #[pyclass]
    struct InWeeks(weeks::InWeeks);

    #[pymethods]
    impl InWeeks {
        #[new]
        fn new(file: Value, run: &MadeUpRun) -> PyResult<InWeeks> {
            let made = weeks::InWeeks::new(&file, &run.0).map_err(PyValueError::new_err)?;
            Ok(InWeeks(made))
        }

        /// Profit a week, share of the finished bikes in time, and finished bikes. `numbers`: instead of
        /// those of the expert rule, in the order of `FITTED`.
        #[pyo3(signature = (plan, numbers=None))]
        fn play(&self, plan: Vec<String>, numbers: Option<Vec<f64>>) -> PyResult<(f64, f64, f64)> {
            let plan = self.0.plan(&plan).map_err(PyValueError::new_err)?;
            let fitted = numbers.map_or(weeks::EXPERT_RULE, |it| weeks::Fitted::of(&it));
            let played = self.0.play(&plan, &fitted);
            Ok((played.profit_a_week, played.on_time, played.bikes_done))
        }
    }

    /// A Python class around the finished jobs of a table, see `past_jobs.rs`.
    #[pyclass]
    struct PastJobs(past_jobs::PastJobs);

    #[pymethods]
    impl PastJobs {
        /// A ValueError with one line for each thing that makes no sense.
        #[new]
        fn new(text: &str, factory: Value) -> PyResult<PastJobs> {
            let read = past_jobs::read(text, &factory);
            read.map(PastJobs)
                .map_err(|why| PyValueError::new_err(why.join("\n")))
        }

        fn in_words(&self) -> String {
            self.0.in_words()
        }

        fn left_out(&self) -> Option<String> {
            self.0.left_out.clone()
        }
    }

    /// A Python class around the simulator.
    #[pyclass]
    struct Simulation(simulator::Simulation);

    #[pymethods]
    impl Simulation {
        #[new]
        #[allow(clippy::too_many_arguments)] // Python gives each one by its name
        fn new(
            factory: FactoryNumbers,
            orders: Vec<Order>,
            percents: Vec<Vec<u64>>,
            breakdowns: Vec<Breakdown>,
            needs_reputation: Vec<f64>,
            plan: simulator::Plan,
            changes: Option<&Changes>,
            past_jobs: Option<&PastJobs>,
            world: Option<world::World>,
        ) -> PyResult<Simulation> {
            let factory = Factory::new(factory).map_err(PyValueError::new_err)?;
            let needs = needs_reputation;
            let from_the_boss = simulator::FromTheBoss {
                changes: changes.map_or(Vec::new(), |changes| changes.0.clone()),
                past_jobs: past_jobs.map_or(Vec::new(), |jobs| jobs.0.finished.clone()),
                surprises: Surprises::default(),
                hiring: changes.map_or_else(Hiring::default, |changes| changes.1.clone()),
                world: world.unwrap_or_default(),
                director: changes.and_then(|changes| changes.2.clone()),
            };
            simulator::Simulation::of_a_boss(
                factory,
                from_the_boss,
                orders,
                percents,
                breakdowns,
                needs,
                plan,
            )
            .map(Simulation)
            .map_err(PyValueError::new_err)
        }

        fn copy(&self) -> Simulation {
            Simulation(self.0.clone())
        }

        fn now(&self) -> u64 {
            self.0.floor().now
        }

        fn season(&self) -> u64 {
            self.0.floor().season
        }

        fn what_happened(&self) -> Vec<(u64, String)> {
            self.0.what_happened()
        }

        /// What the director decided until now (D-078).
        fn decisions(&self) -> Vec<DecisionNumbers> {
            self.0.decisions().iter().map(decision_numbers).collect()
        }

        /// What the director tried on the Monday of this week, counted from 0: the best idea first.
        fn ideas(&self, week: u64) -> Vec<IdeaNumbers> {
            let numbers = |idea: &Idea| {
                let (what, step, shift) = asked(idea.ask);
                let clear = idea.is_clear();
                let (how_many, more, error) = (idea.how_many, idea.more, idea.error);
                (what, step, shift, how_many, more, error, clear)
            };
            self.0.ideas(week).iter().map(numbers).collect()
        }

        /// The name and the offer of each machine that the director has bought, and when the shift of
        /// each worker starts, the new ones at the end.
        fn added(&self) -> (Vec<(String, String)>, Vec<u64>) {
            let changes = self.0.changes().iter();
            let bought = changes.filter_map(|change| match &change.doing {
                Doing::Buy { offer, .. } => Some((change.name.clone(), offer.clone())),
                _ => None,
            });
            let workers = self.0.factory().numbers.workers.iter();
            (bought.collect(), workers.map(|it| it.shift.start).collect())
        }

        fn all_that_is_known(&self) -> String {
            self.0.all_that_is_known()
        }

        fn ends_by_the_clock(&self) -> bool {
            self.0.ends_by_the_clock()
        }

        fn how_near(&self) -> Option<[f64; 2]> {
            self.0.how_near()
        }

        /// The kind of help, as the log names it, and the numbers of the part, the call or the
        /// repair.
        fn help(&self) -> Option<(&str, Subject)> {
            Some(match self.0.help()? {
                Help::Express(part) => ("express part", express_part(part)),
                Help::Call(call) => ("called in", call_in(call)),
                Help::Stay(repair) => ("stays", Subject::Repair(repair_numbers(repair))),
            })
        }

        /// By its place in the factory file.
        fn to_plan(&self) -> Option<(u64, usize)> {
            self.0.to_plan().map(|when| (when.week, when.shift))
        }

        fn ask_for(&mut self, people: usize) -> PyResult<()> {
            self.0.ask_for(people).map_err(PyValueError::new_err)
        }

        fn to_buy(&self) -> Option<usize> {
            self.0.to_buy()
        }

        fn buy(&mut self, by_express: u64, normally: u64) -> PyResult<()> {
            let purchase = Purchase {
                by_express,
                normally,
            };
            self.0.buy(purchase).map_err(PyValueError::new_err)
        }

        fn asks_about_carts(&self) -> bool {
            self.0.asks_about_carts()
        }

        fn say_for_carts(&mut self, may_wait_beside: bool) -> PyResult<()> {
            self.0
                .say_for_carts(may_wait_beside)
                .map_err(PyValueError::new_err)
        }

        fn pay_for_help(&mut self, yes: bool) -> PyResult<()> {
            self.0.pay_for_help(yes).map_err(PyValueError::new_err)
        }

        /// In the order of `Choice` in simulator.rs.
        fn choices_made(&self) -> Vec<usize> {
            self.0.choices_made().to_vec()
        }

        fn conversions_unseen(&self) -> usize {
            self.0.conversions_unseen()
        }

        /// The job, and who could learn along.
        fn could_learn(&self) -> Option<(TrioNumbers, Vec<usize>)> {
            let (job, who) = self.0.could_learn()?;
            Some((self.trio_numbers(job), who.to_vec()))
        }

        fn teach(&mut self, place: Option<usize>) -> PyResult<()> {
            self.0.teach(place).map_err(PyValueError::new_err)
        }

        /// Learner, step, teacher, how many lessons.
        fn who_taught_whom(&self) -> Vec<(usize, usize, usize, u64)> {
            let taught = lessons::who_taught_whom(self.0.log()).into_iter();
            taught
                .map(|it| (it.learner, it.step, it.teacher, it.lessons))
                .collect()
        }

        /// How fast each worker is at each step now, as far as anybody knows.
        fn speeds(&self) -> Vec<Vec<Option<f64>>> {
            let workers = self.0.factory().numbers.workers.iter();
            // Who was let go can do nothing here any more (D-078).
            let workers = workers.zip(&self.0.floor().has_left);
            let speeds = workers.map(|(worker, &has_left)| {
                let gone = vec![None; worker.speeds.len()];
                if has_left {
                    gone
                } else {
                    worker.speeds.clone()
                }
            });
            speeds.collect()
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

        fn may_start(&self) -> bool {
            self.0.may_start()
        }

        fn may_wait(&self) -> bool {
            self.0.may_wait()
        }

        fn choose(&mut self, place: Option<usize>) -> PyResult<()> {
            self.0.choose(place).map_err(PyValueError::new_err)
        }

        fn send_mechanic(&mut self, place: Option<usize>) -> PyResult<()> {
            self.0.send_mechanic(place).map_err(PyValueError::new_err)
        }

        fn play(&mut self, rule: PythonRule, stop_at: Option<usize>) -> PyResult<()> {
            let rule = rule.into_rule().map_err(PyValueError::new_err)?;
            self.0.play(&rule, stop_at).map_err(PyValueError::new_err)
        }

        /// Each material, in the order of the factory file.
        fn stock(&self) -> Vec<InStockNumbers> {
            let numbers = self.0.floor().stock.iter().map(|stock| {
                let on_the_way = stock.on_the_way.iter().map(delivery_numbers);
                (stock.there, on_the_way.collect())
            });
            numbers.collect()
        }

        fn came(&self) -> Vec<bool> {
            self.0.came()
        }

        fn reputation(&self) -> Option<Vec<WeekNumbers>> {
            week_numbers(&self.0)
        }

        fn a_bike_leaves(&self) -> Option<f64> {
            self.0.a_bike_leaves()
        }

        fn finish_minutes(&self) -> Vec<Option<u64>> {
            self.0.finish_minutes()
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

        fn counted(&self) -> Value {
            self.0.over().counted()
        }

        fn accounts(&self) -> Option<Accounts> {
            self.0.accounts()
        }

        fn wages_go_on(&self) -> (u64, u64) {
            self.0.wages_go_on()
        }

        fn entries(&self) -> Option<Vec<EntryNumbers>> {
            let entries = self.0.entries()?.into_iter();
            let numbers = entries.map(|entry| {
                (
                    entry.minute,
                    entry.reason.name(),
                    entry.cents,
                    entry.order,
                    entry.machine,
                )
            });
            Some(numbers.collect())
        }

        /// Minute, what happened, to what, and for a choice the number of options. Without the first
        /// `since` events, for whoever has read them already.
        #[pyo3(signature = (since = 0))]
        fn log(&self, since: usize) -> Vec<(u64, &str, Subject, Option<usize>)> {
            let job = |trio: &Trio| Subject::Job(self.trio_numbers(trio));
            let blocked = |blocked: &BlockedBike| Subject::Blocked(self.blocked_numbers(blocked));
            let repair = |repair: &Repair| Subject::Repair(repair_numbers(repair));
            let breakdown = |b: &Breakdown| Subject::Breakdown(breakdown_numbers(b));
            let conversion = |c: &Conversion| Subject::Conversion(conversion_numbers(c));
            let delivery = |one: &Delivery| Subject::Delivery(delivery_numbers(one));
            let person = |person: &Person| {
                Subject::Person(match *person {
                    Person::Worker(place) => (true, place),
                    Person::Mechanic(place) => (false, place),
                })
            };
            let lesson = |trio: &Trio, learner: usize, number: u64| {
                Subject::Lesson((self.trio_numbers(trio), learner, number))
            };
            let mut events = Vec::new();
            for event in self.0.log().iter().skip(since) {
                let (what, subject, options) = match &event.what {
                    What::Choice { trio, options } => ("choice", job(trio), Some(*options)),
                    What::Helps { trio, options } => ("helps", job(trio), Some(*options)),
                    What::GoesInToo { trio, options } => ("goes in too", job(trio), Some(*options)),
                    What::Start(trio) => ("start", job(trio), None),
                    What::Pause(trio) => ("pause", job(trio), None),
                    What::End(trio) => ("end", job(trio), None),
                    What::Blocked(b) => ("blocked", blocked(b), None),
                    What::SpotTaken(b) => ("spot taken", blocked(b), None),
                    What::PutBeside(b) => ("put beside", blocked(b), None),
                    What::MovedOn(b) => ("moved on", blocked(b), None),
                    What::CartSent(r) => ("cart sent", Subject::Ride(self.ride_numbers(r)), None),
                    What::Breakdown(b) => ("breakdown", breakdown(b), None),
                    What::ExpressPart(part) => ("express part", express_part(part), None),
                    What::CalledIn(call) => ("called in", call_in(call), None),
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
                    What::Bought(one) => ("bought", delivery(one), None),
                    What::Delivered(one) => ("delivered", delivery(one), None),
                    What::Used(one) => ("used", Subject::Used(self.used_numbers(one)), None),
                    What::Missing { bike, material } => {
                        let about = (Some(self.order(*bike)), *material);
                        ("missing", Subject::Missing(about), None)
                    }
                    What::ThereAgain(material) => {
                        ("there again", Subject::Missing((None, *material)), None)
                    }
                    What::Waits(who) => ("waits", person(who), None),
                    What::WaitsNoMore(who) => ("waits no more", person(who), None),
                    What::AskedFor { when, people } => {
                        let about = (when.week, when.shift, *people);
                        ("asked for", Subject::AskedFor(about), None)
                    }
                    What::Ill(worker) => ("ill", Subject::Ill(*worker), None),
                    What::Decided(number) => {
                        let about = decision_numbers(self.0.decision(*number));
                        ("decided", Subject::Decided(about), None)
                    }
                    What::Hired {
                        people,
                        step,
                        shift,
                        starts,
                        ..
                    } => {
                        let about = (*people, *step, shift.start, *starts);
                        ("hired", Subject::Hired(about), None)
                    }
                    What::Joins { worker, .. } => ("joins", Subject::Ill(*worker), None),
                    What::Leaves { worker, .. } => ("leaves", Subject::Ill(*worker), None),
                    What::FewerLeft { asked, left, shift } => {
                        let about = (*asked, *left, shift.start);
                        ("fewer left", Subject::FewerLeft(about), None)
                    }
                    What::CartRule { may_wait_beside } => {
                        let what = match may_wait_beside {
                            true => "may wait beside",
                            false => "may not wait beside",
                        };
                        (what, Subject::Nothing(()), None)
                    }
                    What::Lesson {
                        trio,
                        learner,
                        lesson: number,
                        options,
                    } => ("lesson", lesson(trio, *learner, *number), Some(*options)),
                    What::LessonOver {
                        trio,
                        learner,
                        lesson: number,
                    } => ("lesson over", lesson(trio, *learner, *number), None),
                    // Only in a what-if: Python gets its result, and never such a run.
                    What::Down(_) | What::WorksAgain(_) | What::Absent(_) => continue,
                    What::Machine(news) => {
                        let (what, numbers) = machine_news(news);
                        (what, Subject::Machine(numbers), None)
                    }
                };
                events.push((event.minute, what, subject, options));
            }
            events
        }
    }

    /// A long run that is over and has kept no events (`years.rs`).
    #[pyclass]
    struct Years(years::Years);

    #[pymethods]
    impl Years {
        /// Plays a long run, which stands at its first choice, to its end. `run` stays as it is.
        #[new]
        fn new(run: &Simulation, rule: PythonRule) -> PyResult<Years> {
            let rule = rule.into_rule().map_err(PyValueError::new_err)?;
            let played = years::Years::play(run.0.clone(), rule);
            played.map(Years).map_err(PyValueError::new_err)
        }

        fn weeks(&self) -> u64 {
            self.0.weeks()
        }

        /// What the director decided in all weeks (D-078).
        fn decisions(&self) -> Vec<DecisionNumbers> {
            self.0.decisions().iter().map(decision_numbers).collect()
        }

        /// This week played again, from 0. Its log holds only the events of the week.
        fn week(&self, week: u64) -> PyResult<Simulation> {
            let played = self.0.week(week);
            played.map(Simulation).map_err(PyValueError::new_err)
        }

        /// A run whose log has only who was hired, came and left, in all weeks.
        fn people(&self) -> Simulation {
            Simulation(self.0.people())
        }

        fn accounts(&self) -> Option<Accounts> {
            self.0.accounts().cloned()
        }

        fn summary(&self) -> Option<SummaryNumbers> {
            self.0.summary().map(summary_numbers)
        }

        fn came(&self) -> Vec<bool> {
            self.0.end().came()
        }

        fn finish_minutes(&self) -> Vec<Option<u64>> {
            self.0.end().finish_minutes()
        }

        fn minutes_late(&self) -> Vec<u64> {
            self.0.end().minutes_late()
        }

        fn on_time(&self) -> Vec<bool> {
            self.0.end().on_time()
        }

        fn reputation(&self) -> Option<Vec<WeekNumbers>> {
            week_numbers(self.0.end())
        }

        /// Bikes ordered and built each week, and those left at its end (`counted.rs`).
        fn weeks_of_bikes(&self) -> Value {
            Value::List(self.0.end().over().weeks())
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

        fn used_numbers(&self, used: &Used) -> UsedNumbers {
            (self.order(used.bike), used.material, used.amount)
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

    fn week_numbers(run: &simulator::Simulation) -> Option<Vec<WeekNumbers>> {
        let numbers = run.reputation()?.into_iter().map(|week| {
            (
                week.reputation,
                week.due,
                week.late.len() as u64,
                week.ordered,
                week.stayed_away,
                week.lost,
            )
        });
        Some(numbers.collect())
    }

    fn machine_news(news: &MachineNews) -> (&'static str, MachineNumbers) {
        let (what, price, minute) = match news.now {
            Now::Ordered { price, arrives } => ("machine ordered", Some(price), Some(arrives)),
            Now::Delivered => ("machine delivered", None, None),
            Now::TakenDown { ready } => ("machine taken down", None, Some(ready)),
            Now::Moved => ("machine moved", None, None),
            Now::OnSale => ("machine on sale", None, None),
            Now::Sold { price } => ("machine sold", Some(price), None),
        };
        (what, (news.machine, news.square, price, minute))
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

    fn express_part(part: &ExpressPart) -> Subject {
        Subject::ExpressPart((part.machine, part.arrives, part.instead_of))
    }

    fn call_in(call: &Call) -> Subject {
        Subject::Call((
            call.machine,
            call.mechanic,
            call.arrives,
            call.instead_of,
            call.repair_minutes,
        ))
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

    fn delivery_numbers(one: &Delivery) -> DeliveryNumbers {
        let Delivery {
            material,
            amount,
            paid,
            express,
            arrives,
            ..
        } = *one;
        (material, amount, paid, express, arrives)
    }

    fn illness_days(illness: &Illness) -> IllnessDays {
        (illness.worker, illness.first_day, illness.days)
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
