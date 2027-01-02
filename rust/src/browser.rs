//! What a web page sees. No rules here, only the passage.

use crate::absence;
use crate::advice::Gain;
use crate::call_in::Call;
use crate::changes::{self, MachineNews, Now};
use crate::check;
use crate::choices::{Repair, Trio};
use crate::conversion::Conversion;
use crate::dates;
use crate::durations;
use crate::edit;
use crate::express::ExpressPart;
use crate::factory::Factory;
use crate::fingerprint;
use crate::format::MOST_BIKES_IN_AN_ORDER;
use crate::from_js::{FromJs, key, to_js};
use crate::genetic::{self, Evolution};
use crate::hall;
use crate::learning::{self, LearningNetwork};
use crate::long_run::Curve;
use crate::made_up::{self, DAYS_TO_FINISH, Kind, Pool, WEEKS, WORKING_DAYS};
use crate::margin;
use crate::money::Entry;
use crate::network::Network;
use crate::new_orders;
use crate::numbers::{self, list};
use crate::past_orders;
use crate::reputation::Week;
use crate::rules::Rule;
use crate::simulator::{self, BlockedBike, Event, What};
use crate::stock::Delivery;
use crate::training::{self, Played};
use crate::training_file::FactoryToLearn;
use crate::value::{Value, entries};
use crate::waiting::Person;
use crate::warehouse::{Pile, Shelf, Warehouse};
use crate::what_if;
use crate::why::{self, Drawing, Line, Mattered, Possible, Why};
use crate::years;
use wasm_bindgen::prelude::*;

// `#[wasm_bindgen]` asks for the JavaScript that connects the function to the page.
// JavaScript calls it `minutesForJob`, as is usual there.
#[wasm_bindgen(js_name = minutesForJob)]
pub fn minutes_for_job(base_minutes: f64, speed: f64) -> Result<u32, JsError> {
    // An `Err(message)` from the rule becomes a JavaScript Error.
    durations::minutes_for_job(base_minutes, speed).map_err(js_error)
}

/// The score the network gives each option of one choice, see `Network::scores`. JavaScript gives
/// and gets each list as a `Float32Array`.
#[wasm_bindgen(js_name = networkScores)]
pub fn network_scores(
    numbers: &[f32],
    are_repairs: bool,
    facts: &[f32],
) -> Result<Vec<f32>, JsError> {
    let network = Network::new(numbers).map_err(js_error)?;
    Ok(network.scores(are_repairs, facts))
}

/// One thing that can't work in a factory: where ("workers.Ana.shift"), and why.
#[wasm_bindgen(getter_with_clone)]
pub struct Mistake {
    pub place: String,
    pub sentence: String,
}

/// All that can't work in this factory, as its file describes it. The same as in Python.
#[wasm_bindgen(js_name = factoryMistakes)]
pub fn factory_mistakes(factory: &JsValue) -> Result<Vec<Mistake>, JsError> {
    let factory = FromJs::from_js(factory).map_err(js_error)?;
    let mistakes = check::mistakes(&factory).into_iter();
    let passed_on = |check::Mistake { place, sentence }| Mistake { place, sentence };
    Ok(mistakes.map(passed_on).collect())
}

/// The hall of this factory in another size, see `hall.rs`.
#[wasm_bindgen(getter_with_clone)]
pub struct Hall {
    /// As in the file: `map.squares`.
    pub squares: Vec<String>,
    #[wasm_bindgen(js_name = inTheWay)]
    pub in_the_way: Option<String>,
}

#[wasm_bindgen(js_name = hallOfSize)]
pub fn hall_of_size(factory: &JsValue, rows: usize, columns: usize) -> Result<Hall, JsError> {
    let factory = FromJs::from_js(factory).map_err(js_error)?;
    let drawing = check::drawing_of(&factory);
    let drawing = drawing.ok_or_else(|| js_error("this factory has no hall".into()))?;
    let hall = hall::of_size(&drawing, rows, columns);
    let (squares, in_the_way) = (hall.squares, hall.in_the_way);
    Ok(Hall {
        squares,
        in_the_way,
    })
}

/// "Create my factory" (edit.rs): each of these takes a factory file and gives another one.
fn edited(factory: &JsValue, how: impl FnOnce(&Value) -> Value) -> Result<JsValue, JsError> {
    let file = FromJs::from_js(factory).map_err(js_error)?;
    Ok(to_js(how(&file)))
}

#[wasm_bindgen(js_name = setPeople)]
pub fn set_people(factory: &JsValue, shift: &str, wanted: usize) -> Result<JsValue, JsError> {
    edited(factory, |file| edit::set_people(file, shift, wanted))
}

#[wasm_bindgen(js_name = setWhoKnow)]
pub fn set_who_know(
    factory: &JsValue,
    shift: &str,
    step: &str,
    wanted: usize,
) -> Result<JsValue, JsError> {
    edited(factory, |file| {
        edit::set_who_know(file, shift, step, wanted)
    })
}

#[wasm_bindgen(js_name = setMechanics)]
pub fn set_mechanics(factory: &JsValue, shift: &str, wanted: usize) -> Result<JsValue, JsError> {
    edited(factory, |file| edit::set_mechanics(file, shift, wanted))
}

#[wasm_bindgen(js_name = setMachines)]
pub fn set_machines(factory: &JsValue, step: &str, wanted: usize) -> Result<JsValue, JsError> {
    edited(factory, |file| edit::set_machines(file, step, wanted))
}

#[wasm_bindgen(js_name = addMachine)]
pub fn add_machine(
    factory: &JsValue,
    step: &str,
    row: usize,
    column: usize,
) -> Result<JsValue, JsError> {
    edited(factory, |file| edit::add_machine(file, step, (row, column)))
}

#[wasm_bindgen(js_name = takeAway)]
pub fn take_away(factory: &JsValue, row: usize, column: usize) -> Result<JsValue, JsError> {
    edited(factory, |file| edit::take_away(file, (row, column)))
}

/// `undefined`: there is no machine on this square.
#[wasm_bindgen(js_name = machineAt)]
pub fn machine_at(factory: &JsValue, row: usize, column: usize) -> Result<JsValue, JsError> {
    let file = FromJs::from_js(factory).map_err(js_error)?;
    let machine = edit::machine_at(&file, (row, column));
    Ok(machine.map_or(JsValue::UNDEFINED, to_js))
}

#[wasm_bindgen(js_name = emptyHall)]
pub fn empty_hall(factory: &JsValue) -> Result<JsValue, JsError> {
    edited(factory, edit::empty_hall)
}

#[wasm_bindgen(js_name = withPrices)]
pub fn with_prices(factory: &JsValue, examples: &JsValue) -> Result<JsValue, JsError> {
    let examples = FromJs::from_js(examples).map_err(js_error)?;
    edited(factory, |file| edit::with_prices(file, &examples))
}

/// What the page draws of a factory, as its file describes it, and the numbers for the simulator: `Factory`
/// in web/src/simulator.ts. It may still have mistakes. An error if it can't be drawn.
#[wasm_bindgen(js_name = pageNumbers)]
pub fn page_numbers(factory: &JsValue) -> Result<JsValue, JsError> {
    let factory = FromJs::from_js(factory).map_err(js_error)?;
    numbers::of_page(&factory).map(to_js).map_err(js_error)
}

/// A JavaScript class around a made-up run that nobody has played yet: the same run as in Python.
#[wasm_bindgen]
pub struct MadeUpRun(made_up::MadeUpRun);

#[wasm_bindgen]
impl MadeUpRun {
    /// A web page is always "during a training": it may train at any moment, so it can make training
    /// runs and never a test run.
    #[wasm_bindgen(constructor)]
    pub fn new(
        luck: &JsValue,
        pool: &str,
        number: &JsValue,
        kind: &str,
    ) -> Result<MadeUpRun, JsError> {
        let numbers = FromJs::from_js(luck).map_err(js_error)?;
        let number = FromJs::from_js(number).map_err(js_error)?;
        let pool = Pool::called(pool).map_err(js_error)?;
        let kind = Kind::called(kind).map_err(js_error)?;
        let days = WEEKS * WORKING_DAYS;
        made_up::MadeUpRun::new(&numbers, pool, number, kind, days, true)
            .map(MadeUpRun)
            .map_err(js_error)
    }

    /// A run of the website with so many weeks of orders, which is over on its last day (D-077,
    /// `long_run.rs`). `curve`: as for the terminal, like "day 1: 100, day 260: 150".
    pub fn long(
        luck: &JsValue,
        number: u32,
        weeks: u32,
        curve: Option<String>,
    ) -> Result<MadeUpRun, JsError> {
        let numbers = FromJs::from_js(luck).map_err(js_error)?;
        let curve = curve.map(|curve| Curve::read(&curve)).transpose();
        let curve = curve.map_err(js_error)?;
        let (number, weeks, kind) = (number.into(), weeks.into(), Kind::Normal);
        let curve = curve.as_ref();
        made_up::MadeUpRun::long(&numbers, Pool::Website, number, kind, weeks, curve, true)
            .map(MadeUpRun)
            .map_err(js_error)
    }

    /// Those with new orders and those to finish them.
    pub fn days(&self) -> u32 {
        self.0.days as u32
    }

    /// 6 numbers each, one order after the other like in `log`: how many bikes, the model, when it
    /// comes and when it is due, the colour, and 1 for a rush order.
    pub fn orders(&self) -> Vec<u32> {
        let orders = self.0.orders.iter();
        let numbers = orders.flat_map(|order| {
            let each = &order.each;
            [
                order.quantity as u32,
                each.model as u32,
                each.release as u32,
                each.deadline as u32,
                each.colour.map_or(0, |colour| colour as u32), // a made-up order always has one
                each.rush.into(),
            ]
        });
        numbers.collect()
    }

    /// From a minute on something happens that nobody expected, as these sentences say it (`surprises.rs`).
    /// Before that minute the run stays the same. `file`: of the factory. Before `orders` and `start`.
    #[wasm_bindgen(js_name = whatIf)]
    pub fn what_if(
        &mut self,
        luck: &JsValue,
        file: &JsValue,
        changes: Vec<String>,
    ) -> Result<(), JsError> {
        let numbers = FromJs::from_js(luck).map_err(js_error)?;
        let file: Value = FromJs::from_js(file).map_err(js_error)?;
        self.0.what_if(&numbers, &file, &changes).map_err(js_error)
    }

    /// The run at its first choice, in the factory with these numbers. `file`: the whole file of the factory,
    /// if machines come, move or leave as it plans.
    pub fn start(&self, factory: &JsValue, file: &JsValue) -> Result<Simulation, JsError> {
        let factory = FromJs::from_js(factory).and_then(Factory::new);
        let file: Value = FromJs::from_js(file).map_err(js_error)?;
        let started = factory.and_then(|factory| self.0.start_as_planned(factory, &file));
        started.map(Simulation).map_err(js_error)
    }
}

/// A long run that is over and has kept no events (`years.rs`).
#[wasm_bindgen]
pub struct Years(years::Years);

#[wasm_bindgen]
impl Years {
    pub fn weeks(&self) -> u32 {
        self.0.weeks() as u32
    }

    /// This week played again, from 0. Its `log` holds only the events of the week.
    pub fn week(&self, week: u32) -> Result<Simulation, JsError> {
        let played = self.0.week(week.into());
        played.map(Simulation).map_err(js_error)
    }

    /// 3 numbers for each week: what came in and what went out, in cents, and the bikes built. Empty for
    /// a factory file without money.
    pub fn money(&self) -> Vec<f64> {
        let days = self.0.accounts().map_or(&[][..], |accounts| &accounts.days);
        let weeks = days.chunks(WORKING_DAYS as usize).flat_map(|week| {
            let comes_in: i64 = week.iter().map(|day| day.comes_in).sum();
            let goes_out: i64 = week.iter().map(|day| day.goes_out).sum();
            let bikes: u64 = week.iter().map(|day| day.bikes).sum();
            [comes_in as f64, goes_out as f64, bikes as f64]
        });
        weeks.collect()
    }

    /// What the whole run earned, or `undefined` for a factory file without money.
    pub fn profit(&self) -> Option<f64> {
        self.0
            .accounts()
            .map(|accounts| accounts.profit as f64 / 100.0)
    }
}

/// What the page says about the plan in this file: `Plan` in web/src/create/plan.ts. `past`: how many days the
/// weeks with the own orders have. Made-up ones: always the same.
#[wasm_bindgen(js_name = plannedChanges)]
pub fn planned_changes(factory: &JsValue, past: Option<u32>) -> Result<JsValue, JsError> {
    let file = FromJs::from_js(factory).map_err(js_error)?;
    let made_up = WEEKS * WORKING_DAYS + DAYS_TO_FINISH;
    let days = past.map_or(made_up, u64::from);
    Ok(to_js(changes::for_page(&file, days)))
}

/// The factory of a run that is over, and how it was before each machine that came, moved or left. 0: as the
/// run began, then one more after each of these events in the log.
#[wasm_bindgen]
pub struct Halls(Vec<(u64, Factory)>);

#[wasm_bindgen]
impl Halls {
    /// How many bikes can wait before each step. -1: all that come.
    pub fn places(&self, hall: usize) -> Vec<i32> {
        let places = self.0[hall].1.numbers.places.iter();
        places
            .map(|places| places.map_or(-1, |it| it as i32))
            .collect()
    }

    /// The way that a cart takes between two signs of the map, like "w" and "P1": row and column of
    /// each square, one after the other. As long as the metres in the log. Empty without carts.
    pub fn way(&self, hall: usize, from: &str, to: &str) -> Result<Vec<u32>, JsError> {
        // One that has left has no sign any more, but its bike still stands there.
        let place = |sign: &str| {
            let mut all = self.0.iter().flat_map(|(_, factory)| &factory.carts);
            let found = all.find_map(|carts| carts.map.place(sign));
            found.ok_or_else(|| js_error(format!("nothing on the map has the sign '{sign}'")))
        };
        let Some(carts) = &self.0[hall].1.carts else {
            return Ok(Vec::new());
        };
        let way = carts.map.way(place(from)?, place(to)?);
        let numbers = way.into_iter().flat_map(|(r, c)| [r as u32, c as u32]);
        Ok(numbers.collect())
    }
}

/// The factory that somebody learns to run, or in which somebody is missing, from its file.
fn to_learn(file: &JsValue) -> Result<FactoryToLearn, JsError> {
    let file = FromJs::from_js(file).map_err(js_error)?;
    let numbers = FromJs::from_js(&to_js(numbers::of_factory(&file))).map_err(js_error)?;
    let luck = FromJs::from_js(&to_js(numbers::of_luck(&file))).map_err(js_error)?;
    Ok(FactoryToLearn {
        file,
        numbers,
        luck,
    })
}

/// The file of a new training, of the "neural network" or the "genetic algorithm": the same as in Python.
/// `factory`: its whole file, without mistakes.
#[wasm_bindgen(js_name = beginTraining)]
pub fn begin_training(who: &str, factory: &JsValue, seed: &JsValue) -> Result<JsValue, JsError> {
    let factory = to_learn(factory)?;
    let seed = FromJs::from_js(seed).map_err(js_error)?;
    let choices = factory.kinds_of_choices();
    let file = match who {
        "neural network" => {
            let numbers = learning::new_network(seed, choices);
            factory.new_file(&LearningNetwork::new(seed, "nothing".into(), numbers))
        }
        "genetic algorithm" => {
            let (generations, weeks) = (training::GENERATIONS, genetic::WEEKS);
            factory.new_file(&Evolution::new(seed, choices, generations, weeks))
        }
        _ => Err(format!("nobody called '{who}' learns")),
    };
    file.map(to_js).map_err(js_error)
}

/// The place of the generation whose leader is kept, by the `profit` of each of them.
#[wasm_bindgen(js_name = bestGeneration)]
pub fn best_generation(profits: &[f64]) -> Option<usize> {
    training::best(profits)
}

/// The tuning runs that judge every generation. Whoever plays them too can be compared with it.
#[wasm_bindgen(js_name = judgingRuns)]
pub fn judging_runs() -> Vec<u32> {
    training::JUDGING_RUNS.map(|run| run as u32).collect()
}

/// 100 tuning runs that nobody has used before: the first of those on which `bikefactory train` compares.
#[wasm_bindgen(js_name = unseenRuns)]
pub fn unseen_runs() -> Vec<u32> {
    let first = training::UNSEEN_RUNS.take(100);
    first.map(|run| run as u32).collect()
}

/// How much more somebody earns a week than somebody else on the same runs, and the margin of error of that.
#[wasm_bindgen(js_name = moreProfit)]
pub fn more_profit(earned: &[f64], other: &[f64]) -> Vec<f64> {
    let more = Gain::of(earned, other, 0.0);
    vec![more.average, more.margin]
}

/// "better", "worse" or "tie": see `margin.rs`.
#[wasm_bindgen(js_name = verdictOf)]
pub fn verdict_of(average: f64, margin: f64) -> String {
    margin::verdict(average, margin).into()
}

/// Whether going on with a training is still worth it. `profits`: of all its generations. `undefined`: it is
/// too early to say.
#[wasm_bindgen(js_name = stillLearns)]
pub fn still_learns(profits: &[f64]) -> Option<bool> {
    training::still_learns(profits)
}

/// What stands in the file of a training about its factory: another one as soon as something is another.
#[wasm_bindgen(js_name = factoryFingerprint)]
pub fn factory_fingerprint(factory: &JsValue) -> Result<String, JsError> {
    let file = FromJs::from_js(factory).map_err(js_error)?;
    Ok(fingerprint::of_factory(&file))
}

/// Says how anybody's weeks go in a factory, to compare them on the same runs.
#[wasm_bindgen]
pub struct Judge(FactoryToLearn);

#[wasm_bindgen]
impl Judge {
    /// `factory`: its whole file, without mistakes.
    #[wasm_bindgen(constructor)]
    pub fn new(factory: &JsValue) -> Result<Judge, JsError> {
        to_learn(factory).map(Judge)
    }

    /// What a week of this tuning run brings: `Week` in web/src/train/file.ts.
    pub fn week(&self, rule: &JsValue, run: u32) -> Result<JsValue, JsError> {
        let rule = read_rule(rule).map_err(js_error)?;
        self.0.week(&rule, run.into()).map(to_js).map_err(js_error)
    }
}

/// A JavaScript class around a training that goes on: see training.rs. Each Web Worker can have one of
/// the same file and play a part of the games. When all of them get all the answers, they stay the same.
#[wasm_bindgen]
pub struct Training(training::Training);

#[wasm_bindgen]
impl Training {
    /// `factory`: its whole file. `file`: that of the training. Only `about` and `now` are read, and
    /// `generations` are over in it. An Error if it can't go on in this factory: it says why.
    #[wasm_bindgen(constructor)]
    pub fn new(factory: &JsValue, file: &JsValue, generations: u32) -> Result<Training, JsError> {
        let (about, now) = (key(file, "about"), key(file, "now"));
        let (about, now): (Value, Value) = (about.unwrap_or_default(), now.unwrap_or_default());
        let file = entries! { "about": about, "now": now };
        let judging_runs = training::JUDGING_RUNS.collect();
        training::Training::new(to_learn(factory)?, judging_runs, &file, generations.into())
            .map(Training)
            .map_err(js_error)
    }

    /// How many it needs now.
    pub fn games(&self) -> usize {
        self.0.games()
    }

    /// How many play them: see `Training::players` in training.rs.
    pub fn players(&self) -> usize {
        self.0.players()
    }

    /// Plays those from this place on, but not the one at `end`. 5 numbers each, one after the other.
    pub fn play(&self, start: usize, end: usize) -> Result<Vec<f64>, JsError> {
        let played: Result<Vec<Played>, _> = (start..end).map(|place| self.0.play(place)).collect();
        Ok(played.map_err(js_error)?.concat())
    }

    /// `played` has the numbers of all games, in the order of their places. Gives the generation when it
    /// is over, for the `generations` of the file once it has its `seconds`. Else `undefined`.
    #[wasm_bindgen(js_name = goOn)]
    pub fn go_on(&mut self, played: &[f64]) -> Result<JsValue, JsError> {
        let (games, _) = played.as_chunks();
        let over = self.0.go_on(games).map_err(js_error)?;
        Ok(over.map_or(JsValue::UNDEFINED, to_js))
    }

    /// For the file: with `about`, all that it needs to go on.
    pub fn now(&self) -> JsValue {
        to_js(self.0.now())
    }
}

/// What one can say of a person without playing: `Skills` in web/src/absence.ts. `undefined`: nobody has this
/// name. `factory`: its whole file.
#[wasm_bindgen(js_name = skillsOf)]
pub fn skills_of(factory: &JsValue, name: &str) -> Result<JsValue, JsError> {
    let file = FromJs::from_js(factory).map_err(js_error)?;
    Ok(absence::skills(&file, name).map_or(JsValue::UNDEFINED, to_js))
}

/// A JavaScript class around the runs without somebody: see absence.rs. Like for a training, each Web Worker
/// can have one, and all get all the answers.
#[wasm_bindgen]
pub struct Absence(absence::Absence);

#[wasm_bindgen]
impl Absence {
    /// `factory`: its whole file, without mistakes. `days`: `undefined` for good. `runs`: how many judge.
    #[wasm_bindgen(constructor)]
    pub fn new(
        factory: &JsValue,
        rule: &JsValue,
        usual_lessons: &JsValue,
        name: &str,
        days: Option<u32>,
        runs: usize,
    ) -> Result<Absence, JsError> {
        let rule = read_rule(rule).map_err(js_error)?;
        let lessons = FromJs::from_js(usual_lessons).map_err(js_error)?;
        let days = days.map(u64::from);
        absence::Absence::new(to_learn(factory)?, rule, lessons, name, days, runs)
            .map(Absence)
            .map_err(js_error)
    }

    /// How many it needs now. 0: it is over.
    pub fn games(&self) -> usize {
        self.0.games()
    }

    /// Plays those from this place on, but not the one at `end`. 3 numbers each, one after the other.
    pub fn play(&self, start: usize, end: usize) -> Result<Vec<f64>, JsError> {
        let played: Result<Vec<absence::Went>, _> =
            (start..end).map(|place| self.0.play(place)).collect();
        Ok(played.map_err(js_error)?.concat())
    }

    /// `played` has the numbers of all games, in the order of their places. Gives all that is known by then.
    #[wasm_bindgen(js_name = goOn)]
    pub fn go_on(&mut self, played: &[f64]) -> Result<JsValue, JsError> {
        let (games, _) = played.as_chunks();
        self.0.go_on(games).map(to_js).map_err(js_error)
    }
}

/// The orders of a file that somebody has opened, see `past_orders.rs`.
#[wasm_bindgen]
pub struct PastOrders(past_orders::PastOrders);

#[wasm_bindgen]
impl PastOrders {
    /// An Error with one line for each thing that makes no sense.
    #[wasm_bindgen(constructor)]
    pub fn new(text: &str, factory: &JsValue) -> Result<PastOrders, JsError> {
        let factory = FromJs::from_js(factory).map_err(js_error)?;
        let read = past_orders::read(text, &factory);
        read.map(PastOrders).map_err(|why| js_error(why.join("\n")))
    }

    #[wasm_bindgen(js_name = inWords)]
    pub fn in_words(&self) -> String {
        self.0.in_words()
    }

    #[wasm_bindgen(js_name = leftOut)]
    pub fn left_out(&self) -> Option<String> {
        self.0.left_out.clone()
    }

    #[wasm_bindgen(js_name = bikesPerDay)]
    pub fn bikes_per_day(&self) -> u32 {
        self.0.bikes_per_day() as u32
    }

    /// With those to finish the last orders.
    pub fn days(&self) -> u32 {
        (self.0.weeks * WORKING_DAYS + DAYS_TO_FINISH) as u32
    }

    /// Like "2026-03-02".
    #[wasm_bindgen(js_name = firstMonday)]
    pub fn first_monday(&self) -> String {
        self.0.first_monday.in_numbers()
    }

    /// The same as `bikefactory run <file> --seed <number>` in Python.
    pub fn run(&self, luck: &JsValue, number: u32) -> Result<MadeUpRun, JsError> {
        let numbers = FromJs::from_js(luck).map_err(js_error)?;
        Ok(MadeUpRun(self.0.run(&numbers, &number.to_string())))
    }
}

/// The date of a day of the weeks that began on `firstMonday`, written like it.
#[wasm_bindgen(js_name = dateOfDay)]
pub fn date_of_day(first_monday: &str, day: u32) -> Result<String, JsError> {
    let monday = dates::read(first_monday, None).map_err(js_error)?;
    Ok(past_orders::date_of_day(monday, day.into()).in_numbers())
}

/// As many bikes can one order have, see `format.rs`: the form of a new order stops there.
#[wasm_bindgen(js_name = mostBikesInAnOrder)]
pub fn most_bikes_in_an_order() -> u32 {
    MOST_BIKES_IN_AN_ORDER as u32
}

/// The orders in a table that somebody opens while a week runs, see `new_orders.rs`: `NewOrder[]` in
/// web/src/live/order.ts. `today`, `last`: the days of the run, from 1. An Error with one line for each thing
/// that makes no sense.
#[wasm_bindgen(js_name = newOrdersIn)]
pub fn new_orders_in(
    text: &str,
    factory: &JsValue,
    today: u32,
    last: u32,
    first_monday: Option<String>,
) -> Result<JsValue, JsError> {
    let factory = FromJs::from_js(factory).map_err(js_error)?;
    let days = (today.into(), last.into());
    let lines = new_orders::read(text, &factory, days, first_monday.as_deref())
        .map_err(|why| js_error(why.join("\n")))?;
    Ok(to_js(Value::List(list(&lines, |line| {
        entries! {
            "model": &*line.model, "colour": &*line.colour, "bikes": line.bikes, "due": line.due,
            "rush": line.rush,
        }
    }))))
}

/// The text of a file with orders for this factory, to see how it must be.
#[wasm_bindgen(js_name = exampleOrders)]
pub fn example_orders(factory: &JsValue, luck: &JsValue) -> Result<String, JsError> {
    let factory = FromJs::from_js(factory).map_err(js_error)?;
    let numbers = FromJs::from_js(luck).map_err(js_error)?;
    past_orders::example(&factory, &numbers).map_err(js_error)
}

/// A JavaScript class around the simulator, the twin of the Python class in `python.rs`.
#[wasm_bindgen]
pub struct Simulation(simulator::Simulation);

#[wasm_bindgen]
impl Simulation {
    /// Takes the same things as the Python class, with the same keys.
    #[wasm_bindgen(constructor)]
    pub fn new(
        factory: &JsValue,
        orders: &JsValue,
        percents: &JsValue,
        breakdowns: &JsValue,
        needs_reputation: &JsValue,
        plan: &JsValue,
    ) -> Result<Simulation, JsError> {
        let factory = FromJs::from_js(factory).and_then(Factory::new);
        simulator::Simulation::new(
            factory.map_err(js_error)?,
            FromJs::from_js(orders).map_err(js_error)?,
            FromJs::from_js(percents).map_err(js_error)?,
            FromJs::from_js(breakdowns).map_err(js_error)?,
            FromJs::from_js(needs_reputation).map_err(js_error)?,
            FromJs::from_js(plan).map_err(js_error)?,
        )
        .map(Simulation)
        .map_err(js_error)
    }

    /// The same run at the same moment, which then goes its own way.
    pub fn copy(&self) -> Simulation {
        Simulation(self.0.clone())
    }

    /// Plays a long run, at its first choice, to its end without keeping its events. This run stays
    /// as it is.
    pub fn years(&self, rule: &JsValue) -> Result<Years, JsError> {
        let rule = read_rule(rule).map_err(js_error)?;
        let played = years::Years::play(self.0.clone(), rule);
        played.map(Years).map_err(js_error)
    }

    /// Lets a rule choose until the run is over, or until `stop_at` choices have been made since the
    /// start. A rule looks as in Python: a name, a list of weights, or an object with the numbers of
    /// a network or the settings of the expert rule.
    pub fn play(&mut self, rule: &JsValue, stop_at: Option<usize>) -> Result<(), JsError> {
        let rule = read_rule(rule).map_err(js_error)?;
        self.0.play(&rule, stop_at).map_err(js_error)
    }

    /// Plays on to this minute, but only so many choices at once. Says whether it is there.
    #[wasm_bindgen(js_name = playTo)]
    pub fn play_to(
        &mut self,
        rule: &JsValue,
        minute: u32,
        choices: usize,
    ) -> Result<bool, JsError> {
        let rule = read_rule(rule).map_err(js_error)?;
        why::play_to(&mut self.0, &rule, minute.into(), choices).map_err(js_error)
    }

    /// Why the network started the job that this machine began in this minute: `Why` in
    /// web/src/why/ask.ts. This run must not be past that minute. `undefined`: it began none, or `rule` is
    /// no network.
    #[wasm_bindgen(js_name = whyThisJob)]
    pub fn why_this_job(
        &mut self,
        rule: &JsValue,
        expert: &JsValue,
        minute: u32,
        machine: usize,
    ) -> Result<JsValue, JsError> {
        let rule = read_rule(rule).map_err(js_error)?;
        let expert = read_rule(expert).map_err(js_error)?;
        let place = why::look_for(&mut self.0, &rule, minute.into(), machine).map_err(js_error)?;
        let (Some(place), Rule::Network(network)) = (place, &rule) else {
            return Ok(JsValue::UNDEFINED);
        };
        let why = why::why(network, &expert, &self.0, place);
        Ok(why.map_or(JsValue::UNDEFINED, |why| to_js(self.in_words(&why))))
    }

    #[wasm_bindgen(js_name = isOver)]
    pub fn is_over(&self) -> bool {
        self.0.is_over()
    }

    /// The bikes of customers who went somewhere else because the reputation was too low (D-066), by
    /// their places in the week, as in `log`. Only ask when the run is over.
    #[wasm_bindgen(js_name = neverOrdered)]
    pub fn never_ordered(&self) -> Vec<u32> {
        let came = self.0.came().into_iter().enumerate();
        came.filter(|(_, came)| !came)
            .map(|(bike, _)| bike as u32)
            .collect()
    }

    /// Points won out of 100, or `undefined` for a run without orders.
    pub fn score(&self) -> Option<f64> {
        self.0.score()
    }

    /// How many bikes were not done when they were due. Only ask when the run is over.
    #[wasm_bindgen(js_name = lateBikes)]
    pub fn late_bikes(&self) -> usize {
        what_if::late_bikes(&self.0)
    }

    #[wasm_bindgen(js_name = colourChanges)]
    pub fn colour_changes(&self) -> usize {
        self.0.colour_changes()
    }

    /// What the run earned, or `undefined` for a factory file without money. Only ask when the run is
    /// over: before that, all the rent and a penalty for each order not finished are already in it.
    pub fn profit(&self) -> Option<f64> {
        self.0.profit()
    }

    /// What has come in and gone out until this minute, as 6 numbers each, one after the other like in
    /// `log`: the minute, the reason, the cents, the order and the machine, or -1, and 1 for the material
    /// of a bike that is not sold yet. Empty for a factory file without money.
    pub fn money(&self, until: u32) -> Vec<i32> {
        let entries = self.0.entries_until(until.into()).unwrap_or_default();
        let place = |place: Option<usize>| place.map_or(-1, |place| place as i32);
        let numbers = entries.into_iter().flat_map(|entry| {
            let Entry { minute, reason, .. } = entry;
            let about = [place(entry.order), place(entry.machine)];
            [
                minute as i32,
                reason as i32,      // its place in the list of money.rs, from 0
                entry.cents as i32, // enough for 21 million dollars
                about[0],
                about[1],
                entry.in_work.into(),
            ]
        });
        numbers.collect()
    }

    /// Each bike of a run that is over that stayed on a machine: `Block` in web/src/moves.ts.
    pub fn blocks(&self) -> JsValue {
        to_js(self.0.over().blocks_for_page())
    }

    /// What one more working day costs for these late orders at this minute, in cents. By their places in
    /// the week.
    #[wasm_bindgen(js_name = oneMoreDay)]
    pub fn one_more_day(&self, orders: &[u32], now: u32) -> u32 {
        let orders: Vec<usize> = orders.iter().map(|&order| order as usize).collect();
        self.0.one_more_day(&orders, now.into()) as u32
    }

    /// What was in the warehouse at this minute (D-065): `Warehouse` in web/src/simulator.ts. `undefined`
    /// for a factory without stock.
    pub fn warehouse(&self, now: u32) -> JsValue {
        let warehouse = self.0.warehouse(now.into());
        warehouse.map_or(JsValue::UNDEFINED, |one| to_js(in_warehouse(&one)))
    }

    /// Each week of a run that is over (D-066): `Reputation` in web/src/simulator.ts. `undefined` for a
    /// factory without reputation.
    pub fn reputation(&self) -> JsValue {
        let rules = &self.0.factory().numbers.reputation;
        let (Some(rules), Some(weeks)) = (rules, self.0.reputation()) else {
            return JsValue::UNDEFINED;
        };
        to_js(entries! {
            "aLateBikeCosts": rules.costs_a_late_bike(),
            "weeks": list(&weeks, of_week),
        })
    }

    /// What orders that somebody added did: this run and `without` them, both over. `Effect` in
    /// web/src/live/order.ts.
    #[wasm_bindgen(js_name = changedSince)]
    pub fn changed_since(&self, without: &Simulation) -> JsValue {
        let effect = new_orders::effect(&without.0, &self.0);
        let done = |minute: &Option<u64>| minute.map_or(Value::from(-1.0), Value::from);
        to_js(entries! {
            "done": effect.done.iter().map(done).collect::<Vec<_>>(),
            "paid": effect.paid as f64,
            "later": effect.later, "sooner": effect.sooner,
            "nowLate": effect.now_late, "nowOnTime": effect.now_on_time,
            "money": effect.money as f64, "eachDay": effect.each_day as f64,
        })
    }

    /// Of this run before its first choice: how the hall changed until `played`, a copy of it, was over.
    pub fn halls(&self, played: &Simulation) -> Result<Halls, JsError> {
        let (changes, log) = (played.0.changes(), played.0.log());
        let halls = changes::factories(self.0.factory().clone(), changes, log);
        halls.map(Halls).map_err(js_error)
    }

    /// Every event, as 11 numbers each, one event after the other in one long list: the minute,
    /// what happened, among how many options it was chosen (0: it was no choice), and up to 8
    /// numbers about it, filled up with zeros. One list of numbers is copied in one go, which is
    /// much faster than 36,000 objects. `web/src/simulator.ts` gives the numbers their names back.
    pub fn log(&self) -> Vec<u32> {
        let events = self.0.log().iter();
        events.flat_map(|event| self.event_numbers(event)).collect()
    }
}

const NUMBERS_PER_EVENT: usize = 11;

// Not visible from JavaScript: this block has no `#[wasm_bindgen]`.
impl Simulation {
    fn event_numbers(&self, event: &Event) -> [u32; NUMBERS_PER_EVENT] {
        let (what, options, about) = match &event.what {
            What::Choice { trio, options } => (0, *options, self.trio_numbers(trio)),
            What::Start(trio) => (1, 0, self.trio_numbers(trio)),
            What::Pause(trio) => (2, 0, self.trio_numbers(trio)),
            What::End(trio) => (3, 0, self.trio_numbers(trio)),
            What::Blocked(bike) => (4, 0, self.blocked_numbers(bike)),
            What::SpotTaken(bike) => (5, 0, self.blocked_numbers(bike)),
            What::MovedOn(bike) => (6, 0, self.blocked_numbers(bike)),
            What::CartSent(ride) => {
                let about = vec![
                    self.order(ride.bike),
                    ride.cart as u64,
                    ride.machine as u64,
                    ride.next_step as u64,
                    ride.empty_metres,
                    ride.loaded_metres,
                    ride.fetches,
                    ride.arrives,
                ];
                (7, 0, about)
            }
            What::Breakdown(breakdown) => {
                let about = vec![
                    breakdown.machine as u64,
                    breakdown.size as u64,
                    breakdown.hands_on_minutes,
                    breakdown.wait_for_part_minutes,
                ];
                (8, 0, about)
            }
            What::Sent { repair, options } => (9, *options, repair_numbers(repair)),
            What::Stopped(repair) => (10, 0, repair_numbers(repair)),
            What::Repaired(repair) => (11, 0, repair_numbers(repair)),
            What::Converting {
                conversion,
                options,
            } => (12, *options, conversion_numbers(conversion)),
            What::Converted(conversion) => (13, 0, conversion_numbers(conversion)),
            What::NotConverted(conversion) => (14, 0, conversion_numbers(conversion)),
            What::ExpressPart(part) => (15, 0, express_numbers(part)),
            What::Stays(repair) => (16, 0, repair_numbers(repair)),
            What::CalledIn(call) => (17, 0, call_numbers(call)),
            What::CameIn(repair) => (18, 0, repair_numbers(repair)),
            What::Bought(one) => (19, 0, delivery_numbers(one)),
            What::Delivered(one) => (20, 0, delivery_numbers(one)),
            What::Used(one) => {
                let about = vec![self.order(one.bike), one.material as u64, one.amount];
                (21, 0, about)
            }
            What::Missing { bike, material } => (22, 0, vec![self.order(*bike), *material as u64]),
            What::ThereAgain(material) => (23, 0, vec![*material as u64]),
            What::Helps { trio, options } => (24, *options, self.trio_numbers(trio)),
            What::GoesInToo { trio, options } => (25, *options, self.trio_numbers(trio)),
            What::Waits(person) => (26, 0, person_numbers(person)),
            What::WaitsNoMore(person) => (27, 0, person_numbers(person)),
            What::AskedFor { when, people } => {
                (28, 0, vec![when.week, when.shift as u64, *people as u64])
            }
            What::Machine(news) => machine_numbers(news),
            What::Ill(worker) => (35, 0, vec![*worker as u64]),
            What::Lesson {
                trio,
                learner,
                lesson,
                options,
            } => (36, *options, self.lesson_numbers(trio, *learner, *lesson)),
            What::LessonOver {
                trio,
                learner,
                lesson,
            } => (37, 0, self.lesson_numbers(trio, *learner, *lesson)),
            // Only in a what-if. A page only shows the last one: it can't take a machine "down".
            What::Down(down) => (38, 0, vec![down.machine as u64, down.until]),
            What::WorksAgain(machine) => (39, 0, vec![*machine as u64]),
            What::Absent(person) => (40, 0, person_numbers(person)),
            // Only where bikes may wait beside their machine (D-075). No page shows such a factory
            // yet either.
            What::PutBeside(bike) => (41, 0, self.blocked_numbers(bike)),
            What::CartRule { may_wait_beside } => (42, 0, vec![u64::from(*may_wait_beside)]),
            What::Hired {
                people,
                step,
                starts,
                ..
            } => (43, 0, vec![*people as u64, *step as u64, *starts]),
            What::Joins { worker, .. } => {
                let new = &self.0.factory().numbers.workers[*worker];
                // The steps this person knows, one bit each: the list of numbers has no room for more.
                let steps = new.speeds.iter().enumerate();
                let knows = steps.filter(|(_, speed)| speed.is_some());
                let knows = knows.fold(0, |bits, (step, _)| bits | 1 << step);
                let shift = new.shift;
                (44, 0, vec![*worker as u64, shift.start, shift.end, knows])
            }
            What::Leaves { worker, .. } => (45, 0, vec![*worker as u64]),
            What::FewerLeft { asked, left, .. } => (46, 0, vec![*asked as u64, *left as u64]),
            // Only with a director, and the page has none yet.
            What::Decided(number) => (47, 0, vec![*number as u64]),
        };
        let mut numbers = [0; NUMBERS_PER_EVENT];
        numbers[0] = event.minute as u32;
        numbers[1] = what;
        numbers[2] = options as u32;
        for (place, number) in about.into_iter().enumerate() {
            numbers[3 + place] = number as u32;
        }
        numbers
    }

    fn in_words(&self, why: &Why) -> Value {
        let possible = |one: &Possible| {
            entries! {
                "bike": self.order(one.trio.bike),
                "worker": one.trio.worker,
                "machine": one.trio.machine,
                "step": one.trio.step,
                "points": one.points,
            }
        };
        let mattered = |one: &Mattered| {
            entries! {
                "thing": one.thing,
                "decided": one.decided,
                "here": one.here,
                "others": one.others,
            }
        };
        let line = |one: &Line| {
            entries! {
                "from": one.from,
                "to": one.to,
                "adds": one.adds,
            }
        };
        let drawing = |one: &Drawing| {
            let fact = |&(group, name, adds): &(&str, &str, f64)| {
                entries! { "group": group, "name": name, "adds": adds }
            };
            entries! {
                "facts": list(&one.facts, fact),
                "average": one.average,
                "toFirst": list(&one.to_first, line),
                "toSecond": list(&one.to_second, line),
                "toScore": list(&one.to_score, line),
            }
        };
        entries! {
            "options": why.options,
            "rivals": why.rivals,
            "putOff": why.put_off,
            "best": list(&why.best, possible),
            "drawings": list(&why.drawings, drawing),
            "expert": why.expert.as_ref().map(possible),
            "mattered": list(&why.mattered, mattered),
            "twoDecided": why.two_decided,
        }
    }

    /// The page knows an order by its place in the week, not by its arrival.
    fn order(&self, bike: usize) -> u64 {
        self.0.floor().bikes[bike].number as u64
    }

    fn trio_numbers(&self, trio: &Trio) -> Vec<u64> {
        vec![
            self.order(trio.bike),
            trio.worker as u64,
            trio.machine as u64,
            trio.step as u64,
            trio.planned_minutes,
            trio.paint_change_minutes,
        ]
    }

    fn lesson_numbers(&self, trio: &Trio, learner: usize, lesson: u64) -> Vec<u64> {
        let mut numbers = self.trio_numbers(trio);
        numbers.extend([learner as u64, lesson]);
        numbers
    }

    fn blocked_numbers(&self, blocked: &BlockedBike) -> Vec<u64> {
        vec![
            self.order(blocked.bike),
            blocked.machine as u64,
            blocked.next_step as u64,
        ]
    }
}

/// The square is 0, 0 if the news is about none: that is a corner of the walls. The last number says when it
/// is delivered, or ready again.
fn machine_numbers(news: &MachineNews) -> (u32, usize, Vec<u64>) {
    let (what, until) = match news.now {
        Now::Ordered { arrives, .. } => (29, arrives),
        Now::Delivered => (30, 0),
        Now::TakenDown { ready } => (31, ready),
        Now::Moved => (32, 0),
        Now::OnSale => (33, 0),
        Now::Sold { .. } => (34, 0),
    };
    let (row, column) = news.square.unwrap_or_default();
    let about = vec![news.machine as u64, row as u64, column as u64, until];
    (what, 0, about)
}

fn repair_numbers(repair: &Repair) -> Vec<u64> {
    vec![
        repair.machine as u64,
        repair.mechanic as u64,
        repair.size as u64,
        repair.broken_since,
        repair.minutes_left,
    ]
}

fn conversion_numbers(conversion: &Conversion) -> Vec<u64> {
    vec![
        conversion.machine as u64,
        conversion.mechanic as u64,
        conversion.from as u64,
        conversion.to as u64,
    ]
}

fn express_numbers(part: &ExpressPart) -> Vec<u64> {
    vec![part.machine as u64, part.arrives, part.instead_of]
}

fn call_numbers(call: &Call) -> Vec<u64> {
    vec![
        call.machine as u64,
        call.mechanic as u64,
        call.arrives,
        call.instead_of,
        call.repair_minutes,
    ]
}

fn delivery_numbers(one: &Delivery) -> Vec<u64> {
    vec![
        one.material as u64,
        one.amount,
        one.paid,
        one.express.into(),
        one.arrives,
    ]
}

fn in_warehouse(warehouse: &Warehouse) -> Value {
    let m3 = |cm3: u64| cm3 as f64 / 1e6;
    let coming = |(one, pile): &(Delivery, Pile)| {
        entries! {
            "bikes": pile.bikes,
            "m3": m3(pile.cm3),
            "paid": one.paid,
            "express": one.express,
            "arrives": one.arrives,
        }
    };
    let shelf = |shelf: &Shelf| {
        entries! {
            "bikes": shelf.there.bikes,
            "m3": m3(shelf.there.cm3),
            "bikesADay": shelf.bikes_a_day,
            "isShort": shelf.is_short,
            "waiting": shelf.waiting,
            "coming": list(&shelf.on_the_way, coming),
        }
    };
    let express = |(minute, one, pile): &(u64, Delivery, Pile)| {
        entries! {
            "minute": *minute,
            "material": one.material,
            "bikes": pile.bikes,
            "paid": one.paid,
            "more": one.paid - one.amount,
        }
    };
    let bought = |(one, pile, ordered): &(Delivery, Pile, usize)| {
        entries! {
            "material": one.material,
            "bikes": pile.bikes,
            "express": one.express,
            "ordered": *ordered,
        }
    };
    entries! {
        "holds": m3(warehouse.holds_cm3),
        "shelves": list(&warehouse.shelves, shelf),
        "byExpress": list(&warehouse.by_express, express),
        "boughtToday": list(&warehouse.bought_today, bought),
    }
}

fn of_week(week: &Week) -> Value {
    entries! {
        "reputation": week.reputation,
        "due": week.due,
        "late": list(&week.late, |&bike| bike),
        "bringsOrders": week.ordered.is_some(),
        "stayedAway": week.stayed_away,
        "lost": week.lost,
    }
}

/// 1 for a worker or 0 for a mechanic, then the place in the list of those.
fn person_numbers(person: &Person) -> Vec<u64> {
    match *person {
        Person::Worker(place) => vec![1, place as u64],
        Person::Mechanic(place) => vec![0, place as u64],
    }
}

fn read_rule(rule: &JsValue) -> Result<Rule, String> {
    if rule.is_string() {
        return Rule::simple(&String::from_js(rule)?);
    }
    if rule.is_array() {
        return Rule::with_weights(Vec::from_js(rule)?);
    }
    if JsValue::from_str("numbers").js_in(rule) {
        let numbers: Vec<f32> = key(rule, "numbers")?;
        let network = Network::new(&numbers)?;
        return Ok(Rule::Network(Box::new(network)));
    }
    FromJs::from_js(rule).map(Rule::Expert)
}

fn js_error(message: String) -> JsError {
    JsError::new(&message)
}
