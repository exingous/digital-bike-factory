//! Plays one or several days, from event to event. No randomness and no files in here (D-020).
//!
//! The run stops at every choice. `to_plan()` is a week and a shift for which seasonal people can be asked
//! this morning, and `ask_for()` says how many come. Or `to_buy()` is the material that can be bought this morning, and
//! `buy()` says how much of it. Or `help()` is what money can do now for a broken machine: a van
//! with its part, a mechanic from home, or one who stays after his shift, and `pay_for_help()` says
//! yes or no, if this factory has any of them. Or `conversions()` lists the machines that can be turned into one for another step, and `convert()` picks one, or none.
//! Or `repairs()` lists the broken machines a mechanic can go to, and `send_mechanic()` picks one.
//! Or `trios()` lists the jobs that can start, and `choose()` picks one. All of them then run on to
//! the next choice. When there is none, the run is over.
//!
//! Where people teach each other (lessons.rs), a job doesn't start at once if somebody could learn along:
//! `could_learn()` lists them, and `teach()` picks one, or nobody.
//!
//! At a large machine (D-063) the job doesn't start at once. `trios()` then lists who else can come,
//! until there are enough people, and then which bike can go in too. `may_start()` says that there it
//! can also be nothing: the job starts with the bikes that are in.
//!
//! Where people may wait on purpose, the answer to `repairs()` and to `trios()` can also be nothing, see
//! waiting.rs. `may_wait()` says so.

pub mod monday;

use crate::accounts::{self, Accounts};
use crate::buying::{self, Purchase};
use crate::call_in::{Call, possible_call};
use crate::carts::{Carts, Ride, next_ride, who_rides_along};
use crate::changes::{Change, Doing, MachineNews, Now};
use crate::choices::{
    Jobs, Repair, Trio, free_mechanics, list_additions, list_jobs, possible_repairs,
};
use crate::conversion::{Conversion, how_many_work, possible_conversions};
use crate::counted;
use crate::express::{ExpressPart, possible_express_part};
use crate::factory::{Breakdown, Factory, MINUTES_PER_DAY, NO_STEP, Order, Shift};
use crate::floor::{
    Area, Bike, BikeState, Broken, Cart, Floor, Leg, Machine, MachineState, MechanicAtWork,
};
use crate::hiring::{self, Hiring, HiringRules, Request};
use crate::illness::Illness;
use crate::large::Loading;
use crate::lately::Lately;
use crate::learned_speeds::{Finished, Learning};
use crate::lessons::{self, LessonRules};
use crate::long_run::NOBODY_KNOWS;
use crate::made_up::{WORKING_DAYS, after_open_minutes};
use crate::mechanics::{self, repair_going_on};
use crate::money::{self, Entry, last_day_with_orders};
use crate::published;
use crate::reputation::{self, LongRun, MINUTES_PER_WEEK, Week};
use crate::rules::Rule;
use crate::score::{self, Outcome, Summary};
use crate::seasonal::{self, WeekOfShift};
use crate::sooner::Help;
use crate::stays::{cut_short, end_shift, may_stay};
use crate::stock::{self, Delivery, Used};
use crate::surprises::{Down, Surprises};
use crate::waiting::{Person, Waiting};
use crate::warehouse::{self, Warehouse};
use crate::world::{AS_IN_THE_FILE, Surprise, World};
use std::collections::BTreeMap;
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
    /// This worker was picked to help at a large machine that needs several people. The trio is that of
    /// the first bike, and of him.
    Helps {
        trio: Trio,
        options: usize,
    },
    /// This bike was picked to go in too, at a machine for several bikes.
    GoesInToo {
        trio: Trio,
        options: usize,
    },
    /// This worker was picked among `options` to learn along. It is lesson number `lesson` of this learner
    /// in this step, and the trio has the minutes that the job takes now.
    Lesson {
        trio: Trio,
        learner: usize,
        lesson: u64,
        options: usize,
    },
    /// Of several bikes on one machine each has its own event, all in the same minute. The worker is
    /// always the first one, and the minutes are those of the whole job.
    Start(Trio),
    /// The machine broke: the job stops and whoever was there is free.
    Pause(Trio),
    End(Trio),
    /// The job has ended, and with it the lesson. It counts.
    LessonOver {
        trio: Trio,
        learner: usize,
        lesson: u64,
    },
    /// Its job is done, but there is no place before its next step: it stays on the machine.
    Blocked(BlockedBike),
    /// It was blocked, and with a yes of the day (D-075) it now waits beside its machine, still without a
    /// place. The machine is free of it.
    PutBeside(BlockedBike),
    /// It has a place before its next step, but another bike still stands on the exit spot of the
    /// machine, because no cart has fetched it yet: it stays on the machine.
    SpotTaken(BlockedBike),
    /// It was blocked, or the spot was taken. Now it leaves the machine. Of one that waits beside it: now
    /// it has its place.
    MovedOn(BlockedBike),
    /// The cart sets out. The ride says when it will fetch the bike and when it will arrive.
    CartSent(Ride),
    Breakdown(Breakdown),
    /// A van brings the part of this machine. A van that nobody wanted is not written down.
    ExpressPart(ExpressPart),
    /// A mechanic who is at home is called in for this machine. Who could have been is not written
    /// down.
    CalledIn(Call),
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
    /// Material was bought (D-065). It is paid now.
    Bought(Delivery),
    /// It is in the warehouse.
    Delivered(Delivery),
    /// A job that has just started took it.
    Used(Used),
    /// The bike waits for its next step, and there is too little of this material to start it. Once
    /// for each bike, until there is enough for it.
    Missing {
        bike: usize,
        material: usize,
    },
    /// No bike waits for this material any more.
    ThereAgain(usize),
    /// Each morning: the rule for the carts today (D-075).
    CartRule {
        may_wait_beside: bool,
    },
    /// So many seasonal people come in this week, to this shift (D-073).
    AskedFor {
        when: WeekOfShift,
        people: usize,
    },
    /// So many were hired (D-078). `paid` cents now, and they start in the minute `starts`.
    Hired {
        people: usize,
        step: usize,
        shift: Shift,
        paid: u64,
        starts: u64,
    },
    /// The first morning of somebody new, by the place among the workers. A day of it costs `a_day` cents.
    Joins {
        worker: usize,
        a_day: u64,
    },
    /// The first morning without this worker, who was let go and is paid `paid` cents for that.
    Leaves {
        worker: usize,
        a_day: u64,
        paid: u64,
    },
    /// So many fewer were asked for in this shift than could leave.
    FewerLeft {
        asked: usize,
        left: usize,
        shift: Shift,
    },
    /// This worker would be here today, and is ill (D-070). Once for each day.
    Ill(usize),
    /// This person could have started something, and waits on purpose from now on.
    Waits(Person),
    /// Until now: the person starts something, goes home, or could not start anything any more.
    WaitsNoMore(Person),
    /// The boss buys, moves or sells this machine (`changes.rs`).
    Machine(MachineNews),
    /// Only in a what-if (`surprises.rs`): the machine is down, and nobody can change until when.
    Down(Down),
    /// It was down, and no mechanic of ours was needed.
    WorksAgain(usize),
    /// Only in a what-if: ill, or gone for good. Once for each day.
    Absent(Person),
    /// The director decided something (D-078): its place among `decisions()`.
    Decided(usize),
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
    /// How long the job would really take with the first bike alone.
    minutes_of_first: u64,
    /// What the job takes at speed 1.0. Only worked out where somebody learns from it.
    usual_minutes: f64,
    /// Only at a large machine: the other people, and the other bikes: as they were, and how long the
    /// job would take with each alone.
    helpers: Vec<usize>,
    others: Vec<(usize, BikeState, u64)>,
    /// Who learns along.
    learner: Option<usize>,
}

impl RunningJob {
    fn people(&self) -> impl Iterator<Item = usize> {
        std::iter::once(self.trio.worker).chain(self.helpers.iter().copied())
    }

    /// Also the one who learns along.
    fn all_who_are_busy(&self) -> impl Iterator<Item = usize> {
        self.people().chain(self.learner)
    }

    /// Who sets the speed, and that speed.
    fn slowest(&self, factory: &Factory) -> (usize, f64) {
        let Trio { machine, step, .. } = self.trio;
        let with_speed = |worker| Some((worker, factory.speed_at(machine, worker, step)?));
        let people = self.people().filter_map(with_speed);
        // Of equal ones, `min_by` takes the first.
        let slowest = people.min_by(|(_, one), (_, other)| one.total_cmp(other));
        slowest.unwrap_or((self.trio.worker, 1.0)) // can't be needed: all of them know the job
    }

    /// Of each bike on the machine the trio, how the bike was before, and how long the job would take
    /// with that bike alone.
    fn bikes(&self) -> impl Iterator<Item = (Trio, BikeState, u64)> {
        let trio = self.trio;
        let others = self.others.iter();
        let others =
            others.map(move |&(bike, before, minutes)| (Trio { bike, ..trio }, before, minutes));
        std::iter::once((trio, self.bike_before, self.minutes_of_first)).chain(others)
    }
}

/// What never changes during the run. Only the factory does: the boss has decided that before, or it is
/// learned how fast people are.
#[derive(Clone)]
struct Inputs {
    factory: Factory,
    /// `None`: everybody knows how fast they are.
    learning: Option<Learning>,
    /// In the order in which they begin.
    changes: Vec<Change>,
    /// Every bike of the run, in order of arrival. It and the other long lists are in an `Arc`: somebody
    /// who gets faster changes these inputs (`Arc::make_mut`), and a copy of them must stay small, because
    /// a long run keeps one of each week (`years.rs`).
    coming: Arc<Vec<Bike>>,
    /// Every breakdown of the run, in order of time.
    breakdowns: Arc<Vec<Breakdown>>,
    /// Everybody's illnesses of the run.
    illnesses: Arc<Vec<Illness>>,
    surprises: Surprises,
    hiring: Hiring,
    /// Real time in percent of the planned time: `percents[order in the file][step]`.
    percents: Arc<Vec<Vec<u64>>>,
    /// The reputation from which on each order comes (D-066), in the order of the file. Only looked
    /// at in a factory with that rule.
    needs_reputation: Arc<Vec<f64>>,
    /// The places in `coming` of the bikes that are due in each week, so that each Monday looks only at
    /// those of the last one. Empty without reputation.
    due_in_week: Arc<Vec<Vec<usize>>>,
    /// Midnight of the last day. After it, only started jobs go on (D-025).
    closes: u64,
    /// See `Plan::seasons_of_weeks`.
    seasons_of_weeks: Option<Vec<u64>>,
    world: World,
    boss: Option<Arc<monday::Boss>>,
}

/// The days of a run. But for `illnesses`, everybody knows all of it before the run begins.
#[cfg_attr(feature = "python", derive(pyo3::FromPyObject), pyo3(from_item_all))]
pub struct Plan {
    pub days: u64,
    /// Only the first so many of them can bring orders. Whether each of them does, nobody knows.
    pub days_with_orders: u64,
    /// See `Floor::season`.
    pub season: u64,
    /// Only the simulator knows them.
    pub illnesses: Vec<Illness>,
    /// Only a long run (`long_run.rs`): `season` of each of its weeks. Then nobody but the simulator
    /// knows when the run ends.
    #[cfg_attr(feature = "python", pyo3(default))]
    pub seasons_of_weeks: Option<Vec<u64>>,
}

/// The kinds of choices. docs/data-format.md says who takes which.
#[derive(Clone, Copy)]
pub enum Choice {
    Job,
    Repair,
    Conversion,
    ExpressPart,
    Call,
    Stay,
    Purchase,
    /// Who else comes to a large machine that needs several people?
    Helper,
    /// Which bike goes in too, or does the job start with those that are in?
    NextBike,
    /// How many seasonal people come?
    SeasonalPeople,
    /// Who learns along with this job, or nobody?
    Learner,
    /// May finished bikes wait beside their machine today?
    CartRule,
}

const KINDS_OF_CHOICES: usize = 12;

/// A run being played. `clone()` copies it, and the copy goes its own way.
#[derive(Clone)]
pub struct Simulation {
    /// `Arc` lets all copies of a run share one set of inputs instead of copying it.
    inputs: Arc<Inputs>,
    floor: Floor,
    running: Vec<RunningJob>,
    /// How many of `Inputs::breakdowns` have had their moment.
    breakdowns_past: usize,
    /// How many of `Inputs::changes` have begun, and the places of those that are not over.
    changes_begun: usize,
    changes_going_on: Vec<usize>,
    /// What this minute brings is not over: the shifts of mechanics end now, and somebody may have
    /// to say who of them stays.
    shifts_end: bool,
    /// How many of the requests that the boss plans (`hiring.rs`) have been made.
    asked: usize,
    /// Those who are hired and not there yet, the first to come first: the minute, the step, the shift.
    to_start: Vec<(u64, usize, Shift)>,
    /// What the rules of patience remember (D-081).
    past: hiring::Past,
    /// The weeks and shifts for which somebody still has to say how many seasonal people come. The
    /// first one is asked about now.
    to_plan: Vec<WeekOfShift>,
    /// The materials that somebody still has to buy this morning, or not, by their places in the
    /// factory file. The first one is asked about now.
    to_buy: Vec<usize>,
    /// Somebody still has to say the rule for the carts this morning (D-075).
    asks_about_carts: bool,
    /// The next machine to look at, by its place in the factory file: could money do something for
    /// it? It is 0 again in `ask_again`, and each time that a mechanic is sent to a repair or a
    /// conversion or that help is paid for: the other machines may have to wait longer then. A minute still
    /// ends, because each time there is a free mechanic less or a machine less to help.
    look_at: usize,
    help: Option<Help>,
    /// The kinds of conversions that nobody has wanted since `ask_again`. Only another kind is a
    /// new question.
    not_wanted: Vec<[usize; 3]>,
    conversions: Vec<Conversion>,
    /// Empty as long as there are conversions to choose from.
    repairs: Vec<Repair>,
    /// Empty as long as there is something else to choose.
    jobs: Jobs,
    /// The job that was chosen last, as long as somebody has to say who learns along, and who could.
    to_show: Option<Loading>,
    could_learn: Vec<usize>,
    /// Who waits on purpose, and whether somebody has said "nothing more now".
    waiting: Waiting,
    /// How many choices of each kind have been made, a no included. `Choice::Job as usize` is 0, its place
    /// in here, and so on.
    made: [usize; KINDS_OF_CHOICES],
    /// How many of them were about conversions of which the rule that plays got to see none: see
    /// `published.rs`.
    unseen: usize,
    /// Of a long run: what `Floor::season` was in each week so far.
    expected: Vec<u64>,
    log: Vec<Event>,
    /// What the director has bought, sold and counted. `None` in a run without one.
    in_charge: Option<Box<monday::InCharge>>,
}

/// See `Simulation::without_bikes`.
pub struct WithoutBikes {
    run: Simulation,
    how_many: usize,
    unfinished: Vec<(BikeState, usize)>,
}

impl WithoutBikes {
    /// The run as it was. `bikes`: of the same run, at that moment or later.
    pub fn with(&self, bikes: &[Bike]) -> Simulation {
        let mut run = self.run.clone();
        run.floor.bikes = bikes[..self.how_many].to_vec();
        for (&place, &(state, has_material_until)) in
            run.floor.unfinished.iter().zip(&self.unfinished)
        {
            let bike = &mut run.floor.bikes[place];
            (bike.state, bike.has_material_until) = (state, has_material_until);
        }
        run
    }
}

/// How often a job started with a change of the paint colour, counted through the events of a run, a part
/// at a time.
#[derive(Default)]
pub struct ColourChanges {
    pub how_many: usize,
    last: Option<(u64, usize)>,
}

impl ColourChanges {
    pub fn count(&mut self, events: &[Event]) {
        for event in events {
            let What::Start(trio) = event.what else {
                continue;
            };
            // Several bikes that go in together are one change.
            let this = Some((event.minute, trio.machine));
            if trio.paint_change_minutes > 0 && this != self.last {
                self.how_many += 1;
            }
            self.last = this;
        }
    }
}

/// Empty for most runs.
#[derive(Default)]
pub struct FromTheBoss {
    /// Machines to buy, move and sell during the run (`changes.rs`).
    pub changes: Vec<Change>,
    /// The oldest first (`past_jobs.rs`). They only count where speeds are learned.
    pub past_jobs: Vec<Finished>,
    /// What nobody in the factory knows before it happens. The rush orders are among the others already.
    pub surprises: Surprises,
    /// Who is hired during the run (`hiring.rs`).
    pub hiring: Hiring,
    /// What happens in the world of a long run (`world.rs`), of which nobody is told.
    pub world: World,
    /// Who decides about machines and people each Monday, if anybody does (`director.rs`).
    pub director: Option<Arc<monday::Boss>>,
}

impl Simulation {
    /// Opens the factory and goes to the first choice.
    pub fn new(
        factory: Factory,
        orders: Vec<Order>,
        percents: Vec<Vec<u64>>,
        breakdowns: Vec<Breakdown>,
        needs_reputation: Vec<f64>,
        plan: Plan,
    ) -> Result<Simulation, String> {
        Simulation::of_a_boss(
            factory,
            FromTheBoss::default(),
            orders,
            percents,
            breakdowns,
            needs_reputation,
            plan,
        )
    }

    /// The same, with what the boss of this factory has to say.
    pub fn of_a_boss(
        mut factory: Factory,
        FromTheBoss {
            changes,
            past_jobs,
            surprises,
            hiring,
            world,
            director,
        }: FromTheBoss,
        orders: Vec<Order>,
        percents: Vec<Vec<u64>>,
        mut breakdowns: Vec<Breakdown>,
        needs_reputation: Vec<f64>,
        plan: Plan,
    ) -> Result<Simulation, String> {
        let rules = factory.numbers.reputation.as_ref();
        if rules.is_some() && needs_reputation.len() != orders.len() {
            return Err("each order must say what reputation it needs to come".into());
        }
        let starts_at = rules.map_or(reputation::BEST, |rules| rules.starts_at);
        let open_minutes = factory.numbers.open_minutes;
        let closing_of = |day: u64| day.saturating_sub(1) * MINUTES_PER_DAY + open_minutes;
        let closes = closing_of(plan.days);
        for &Breakdown { minute, .. } in &breakdowns {
            if minute % MINUTES_PER_DAY >= open_minutes || minute >= closes {
                return Err(format!(
                    "breakdown at minute {minute}: the factory is closed"
                ));
            }
        }
        for change in &changes {
            let Doing::Buy {
                breakdowns: its_own,
                ..
            } = &change.doing
            else {
                continue;
            };
            factory = factory.expect(change)?;
            breakdowns.extend(its_own);
        }
        // Breakdowns of the same minute keep their order.
        breakdowns.sort_by_key(|breakdown| breakdown.minute);

        let cart = Cart {
            before_step: None,
            ride: None,
            others: Vec::new(),
        };
        let how_many = factory.carts.as_ref().map_or(0, |carts| carts.number);
        let empty_area = |&places: &Option<usize>| Area {
            places,
            taken: 0,
            blocked: Vec::new(),
            beside: Vec::new(),
        };
        let coming = in_order_of_arrival(&factory, orders);
        let mut due_in_week = Vec::new();
        if factory.numbers.reputation.is_some() {
            for (place, bike) in coming.iter().enumerate() {
                let week = (bike.order.deadline / MINUTES_PER_WEEK) as usize;
                due_in_week.resize_with(due_in_week.len().max(week + 1), Vec::new);
                due_in_week[week].push(place);
            }
        }
        let stock = factory.numbers.stock.as_ref();
        let stocked = stock.map_or(0, |stock| stock.materials.len());
        let machines = factory.numbers.machine_steps.iter().copied().map(machine);
        // What everybody may know of the end: nothing, in a long run.
        let known = |end| match plan.seasons_of_weeks {
            Some(_) => NOBODY_KNOWS,
            None => end,
        };
        let floor = Floor {
            now: 0,
            orders_end: known(closing_of(plan.days_with_orders).min(closes)),
            closes: known(closes),
            season: plan.season,
            reputation: starts_at,
            out_late_this_week: 0,
            bikes: Vec::new(),
            unfinished: Vec::new(),
            machines: machines.collect(),
            worker_is_busy: vec![false; factory.numbers.workers.len()],
            works: [(); 2].map(|()| seasonal::all_but_seasonal(&factory)),
            has_left: vec![false; factory.numbers.workers.len()],
            is_ill: vec![false; factory.numbers.workers.len()],
            practice: match factory.numbers.lessons {
                Some(_) => {
                    vec![vec![0; factory.numbers.places.len()]; factory.numbers.workers.len()]
                }
                None => Vec::new(),
            },
            mechanic_is_missing: vec![false; factory.numbers.mechanics.len()],
            worker_until: vec![0; factory.numbers.workers.len()],
            worked_until: vec![None; factory.numbers.mechanics.len()],
            areas: factory.numbers.places.iter().map(empty_area).collect(),
            loading: None,
            may_wait_beside: false,
            carts: vec![cart; how_many],
            stock: Vec::new(),
            lately: Lately::default(),
            today: world.today(0, stocked),
        };
        let mut hiring = hiring;
        hiring.planned.extend(&surprises.people);
        hiring.planned.sort_by_key(|&(minute, _)| minute);
        let mut illnesses = plan.illnesses;
        illnesses.extend_from_slice(&hiring.illnesses); // of those who are not there yet, nobody hears
        let inputs = Inputs {
            learning: Learning::begin(&mut factory, &past_jobs),
            coming: Arc::new(coming),
            breakdowns: Arc::new(breakdowns),
            illnesses: Arc::new(illnesses),
            surprises,
            hiring,
            factory,
            changes,
            percents: Arc::new(percents),
            needs_reputation: Arc::new(needs_reputation),
            due_in_week: Arc::new(due_in_week),
            closes,
            seasons_of_weeks: plan.seasons_of_weeks,
            world,
            boss: director,
        };
        let in_charge = inputs.boss.as_ref().map(|boss| {
            let machines = inputs.factory.numbers.machine_steps.len();
            let (closes, world) = (inputs.closes, &inputs.world);
            Box::new(monday::InCharge::new(boss, machines, closes, world))
        });
        let mut run = Simulation {
            in_charge,
            inputs: Arc::new(inputs),
            floor,
            running: Vec::new(),
            breakdowns_past: 0,
            changes_begun: 0,
            changes_going_on: Vec::new(),
            shifts_end: false,
            asked: 0,
            to_start: Vec::new(),
            past: hiring::Past::default(),
            to_plan: Vec::new(),
            to_buy: Vec::new(),
            asks_about_carts: false,
            look_at: 0,
            help: None,
            repairs: Vec::new(),
            not_wanted: Vec::new(),
            conversions: Vec::new(),
            jobs: Jobs::default(),
            to_show: None,
            could_learn: Vec::new(),
            waiting: Waiting::default(),
            made: [0; KINDS_OF_CHOICES],
            expected: Vec::new(),
            unseen: 0,
            log: Vec::new(),
        };
        let bought = stock::first_morning(&run.inputs.factory, &mut run.floor);
        run.record_all(bought, What::Bought);
        run.live_through(0);
        run.run_to_next_choice();
        Ok(run)
    }

    pub fn floor(&self) -> &Floor {
        &self.floor
    }

    /// The week and the shift for which seasonal people can be asked now (D-073). Asked before everything
    /// else: each Monday morning, one shift after the other. Always `None` in a factory without them.
    pub fn to_plan(&self) -> Option<WeekOfShift> {
        self.to_plan.first().copied()
    }

    /// The material that can be bought now (D-065), by its place in the factory file. Asked before
    /// everything that follows: each morning, when the deliveries are in and the new orders of that minute
    /// are known, one material after the other. Always `None` in a factory without stock.
    pub fn to_buy(&self) -> Option<usize> {
        self.to_buy.first().copied()
    }

    /// Is the rule for the carts to be said now (D-075)? Asked each morning after what is to buy, before the
    /// first job. Always `false` in a factory without that rule.
    pub fn asks_about_carts(&self) -> bool {
        self.asks_about_carts
    }

    /// What money can do now for a broken machine (D-051). Asked before the other choices, one
    /// machine at a time: what the others should do depends on when it works again. A mechanic is
    /// asked to stay in the minute when his shift ends. A van or a mechanic from home is asked
    /// about each time that something changes for the mechanics or that a machine breaks, and again
    /// as soon as a mechanic is sent somewhere or help is paid for. Always `None` in a factory
    /// without all that.
    pub fn help(&self) -> Option<&Help> {
        self.help.as_ref()
    }

    /// All that whoever chooses can know at this moment, as one text. For the tests: nothing that nobody can
    /// know yet may change it.
    pub fn all_that_is_known(&self) -> String {
        let people = self.inputs.factory.numbers.workers.iter();
        let speeds: Vec<_> = people.map(|person| &person.speeds).collect();
        let could_learn = &self.could_learn;
        format!(
            "{:?} {:?} {could_learn:?} {speeds:?}",
            self.floor, self.jobs
        )
    }

    /// See `Learning::how_near`. `None` where everybody knows how fast people are.
    pub fn how_near(&self) -> Option<[f64; 2]> {
        let learning = self.inputs.learning.as_ref()?;
        Some(learning.how_near(&self.inputs.factory))
    }

    /// The carts of the factory and the map they drive on, if it has some.
    pub fn carts(&self) -> Option<&Carts> {
        self.inputs.factory.carts.as_ref()
    }

    /// Now, with the machines that are bought.
    pub fn factory(&self) -> &Factory {
        &self.inputs.factory
    }

    pub fn changes(&self) -> &[Change] {
        &self.inputs.changes
    }

    /// Nothing is left to choose. Then the run is over.
    pub fn is_over(&self) -> bool {
        self.to_plan.is_empty()
            && self.to_buy.is_empty()
            && !self.asks_about_carts
            && self.help.is_none()
            && self.repairs.is_empty()
            && self.conversions.is_empty()
            && self.jobs.trios.is_empty()
            && self.to_show.is_none()
    }

    /// The repairs that could start now, before the jobs of the same minute. Empty while there are
    /// conversions to choose from.
    pub fn repairs(&self) -> &[Repair] {
        &self.repairs
    }

    /// The conversions that could start now (D-048). Asked about as soon as one is possible. After
    /// a no, only when there is another kind, when something changes for the mechanics or when a
    /// machine breaks. Before the repairs, because it can be the same mechanic. Always empty in a
    /// factory that can't convert.
    pub fn conversions(&self) -> &[Conversion] {
        &self.conversions
    }

    /// The jobs that could start now. Empty while there is something else to choose. While a job at a
    /// large machine is put together, they are who or what can come to it.
    pub fn trios(&self) -> &[Trio] {
        &self.jobs.trios
    }

    /// If the next choice is which job starts: the jobs that could. Not while one at a large machine is put
    /// together, nor while it is asked who learns along with the last one.
    pub fn jobs(&self) -> Option<&Jobs> {
        let is_free = self.floor.loading.is_none() && self.to_show.is_none();
        let is_asked = is_free && !self.jobs.trios.is_empty();
        is_asked.then_some(&self.jobs)
    }

    /// The job that was just chosen, if somebody could learn along with it (D-069), and who: free, of the same
    /// shift, and not able to do it alone. Asked before everything else. Always `None` in a factory without
    /// lessons.
    pub fn could_learn(&self) -> Option<(&Trio, &[usize])> {
        let job = self.to_show.as_ref()?;
        Some((&job.trio, &self.could_learn))
    }

    /// The job at a large machine that is put together now can start as it is: enough people are
    /// there, and the bikes in `trios()` could go in too.
    pub fn may_start(&self) -> bool {
        let loading = self.floor.loading.as_ref();
        loading.is_some_and(|loading| !loading.needs_people(&self.inputs.factory))
    }

    /// "Nothing more now" is an answer to `repairs()` and to `trios()`: whoever is still free waits on
    /// purpose, until something changes. Not while a job at a large machine is put together.
    pub fn may_wait(&self) -> bool {
        self.inputs.factory.numbers.people_may_wait
            && self.floor.loading.is_none()
            && !(self.repairs.is_empty() && self.jobs.trios.is_empty())
    }

    pub fn log(&self) -> &[Event] {
        &self.log
    }

    /// Every bike of the run, in order of arrival, also those that are still to come. As they were
    /// ordered: how far one is, `floor` says.
    pub fn all_bikes(&self) -> &[Bike] {
        &self.inputs.coming
    }

    /// What happens in the world, of which nobody is told before.
    pub fn world(&self) -> &World {
        &self.inputs.world
    }

    /// Midnight of the last day.
    pub fn closes(&self) -> u64 {
        self.inputs.closes
    }

    /// The events before this minute, which the run then forgets. For a long run that keeps no events
    /// (`years.rs`): whoever takes them has to count what is to be counted of them.
    pub fn take_events_before(&mut self, minute: u64) -> Vec<Event> {
        let past = self.log.partition_point(|event| event.minute < minute);
        self.log.drain(..past).collect()
    }

    /// A copy of this run with this log, for who has kept some events of it (`years.rs`).
    pub fn with_log(&self, log: Vec<Event>) -> Simulation {
        let mut run = self.clone();
        run.log = log;
        run
    }

    /// Forgets all events but those from the minute `from` until before `until`.
    pub fn keep_events(&mut self, from: u64, until: u64) {
        self.log
            .truncate(self.log.partition_point(|event| event.minute < until));
        self.take_events_before(from);
    }

    /// A copy without the list of bikes, which is most of its size in a long run. Of the bikes that are
    /// still to finish it keeps what can have changed by the end. Nothing changes a finished one, or one
    /// that never came.
    pub fn without_bikes(&mut self) -> WithoutBikes {
        let bikes = std::mem::take(&mut self.floor.bikes);
        let of_one = |&place: &usize| (bikes[place].state, bikes[place].has_material_until);
        let unfinished = self.floor.unfinished.iter().map(of_one).collect();
        let how_many = bikes.len();
        let run = self.clone();
        self.floor.bikes = bikes;
        WithoutBikes {
            run,
            how_many,
            unfinished,
        }
    }

    /// What has happened in the world by now (`world.rs`): the week, from 1, and the sentence.
    pub fn what_happened(&self) -> Vec<(u64, String)> {
        let now = self.floor.now;
        let by_now = |it: &&Surprise| it.week * MINUTES_PER_WEEK <= now;
        let came = self.came();
        let happened = self.inputs.world.happens.iter().filter(by_now);
        happened
            .map(|it| {
                let stayed_away = it.large.is_some_and(|(first, _)| !came[first]);
                let went = match stayed_away {
                    true => ", but goes elsewhere: the reputation is too bad",
                    false => "",
                };
                (it.week + 1, format!("{}{went}", it.said))
            })
            .collect()
    }

    /// Which orders came, in the order of the day file: all but those that needed a better reputation
    /// than the factory had (D-066). One that is still to come counts too.
    pub fn came(&self) -> Vec<bool> {
        let mut came = vec![true; self.inputs.coming.len()];
        for bike in &self.floor.bikes {
            came[bike.number] = bike.state != BikeState::NeverCame;
        }
        came
    }

    /// How the reputation went, week by week, in a run that is over, and until it is back at its
    /// best. `None` in a factory without that rule.
    pub fn reputation(&self) -> Option<Vec<Week>> {
        let numbers = &self.inputs.factory.numbers;
        let (rules, money) = (numbers.reputation.as_ref()?, numbers.money.as_ref()?);
        let closes = self.inputs.closes;
        // What was expected then is what a late bike was counted against.
        let seasons = self.inputs.seasons_of_weeks.as_ref();
        let long = seasons.map(|_| LongRun {
            closes,
            seasons_of_weeks: &self.expected,
        });
        // A long run brings orders until its end.
        let last_day = match long {
            Some(_) => closes / MINUTES_PER_DAY,
            None => last_day_with_orders(&self.inputs.coming, closes),
        };
        let with_orders = last_day / WORKING_DAYS + 1;
        let bikes = &self.floor.bikes;
        // Those after the last closing count as not built, here as in the score.
        let too_late = &self.inputs.coming[bikes.len()..];
        let bikes: Vec<&Bike> = bikes.iter().chain(too_late).collect();
        let open_minutes = numbers.open_minutes;
        Some(rules.weeks(&bikes, with_orders, long, money, open_minutes))
    }

    /// What was in the warehouse at this minute, with nothing from the time after it. `None` in a factory
    /// without stock.
    pub fn warehouse(&self, now: u64) -> Option<Warehouse> {
        warehouse::at(&self.inputs.factory, &self.floor, &self.log, now)
    }

    /// What an average bike leaves after its material, in cents. `None` without money.
    pub fn a_bike_leaves(&self) -> Option<f64> {
        let money = self.inputs.factory.numbers.money.as_ref()?;
        Some(reputation::a_bike_leaves(money))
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
        self.open_minutes_since(|order| order.deadline, &finished, self.inputs.closes)
    }

    /// How long each order was in the factory, from its arrival until it was finished, in the
    /// order of the day file. An unfinished one is there until the last closing time of the run.
    /// So nobody gets a better number by leaving a bike unfinished: finishing it any time before
    /// that takes less.
    pub fn minutes_in_factory(&self) -> Vec<u64> {
        let finished = self.finish_minutes();
        self.open_minutes_since(|order| order.release, &finished, self.inputs.closes)
    }

    /// The minutes that the factory was open, from a moment of each order until it was finished, or
    /// until `now`.
    fn open_minutes_since(
        &self,
        moment: impl Fn(&Order) -> u64,
        finished: &[Option<u64>],
        now: u64,
    ) -> Vec<u64> {
        let open_each_day = self.inputs.factory.numbers.open_minutes;
        let mut minutes = vec![0; finished.len()];
        for bike in self.inputs.coming.iter() {
            let done = finished[bike.number].unwrap_or(now);
            minutes[bike.number] =
                score::open_minutes_between(moment(&bike.order), done, open_each_day);
        }
        minutes
    }

    /// How often a job started with a change of the paint colour.
    pub fn colour_changes(&self) -> usize {
        let mut changes = ColourChanges::default();
        changes.count(&self.log);
        changes.how_many
    }

    /// Which orders were finished on time, in the order of the day file.
    pub fn on_time(&self) -> Vec<bool> {
        let outcomes = self.outcomes().into_iter();
        outcomes
            .map(|outcome| outcome.is_some_and(|it| it.on_time()))
            .collect()
    }

    /// Points won out of 100 (D-027), or `None` for a run without orders. Before the end of
    /// the run: the score if nothing more were finished.
    pub fn score(&self) -> Option<f64> {
        // `flatten` leaves out the orders that never came.
        let outcomes: Vec<Outcome> = self.outcomes().into_iter().flatten().collect();
        score::score(&self.inputs.factory.numbers.score, &outcomes)
    }

    /// The run in a few numbers, or `None` for a run without orders.
    pub fn summary(&self) -> Option<Summary> {
        self.summary_with(self.colour_changes(), self.profit())
    }

    /// The same, where the events are gone (`years.rs`): what was counted of them.
    pub fn summary_with(&self, colour_changes: usize, profit: Option<f64>) -> Option<Summary> {
        let came = self.came();
        let bikes = came.iter().filter(|&&yes| yes).count() as f64;
        let on_time = self.on_time().into_iter().filter(|&yes| yes).count();
        let in_factory = self.minutes_in_factory().into_iter().zip(came);
        let minutes: u64 = in_factory.map(|(it, came)| if came { it } else { 0 }).sum();
        Some(Summary {
            score: self.score()?, // `?`: without a score, `None` is also the answer here
            on_time: on_time as f64 / bikes,
            hours_in_factory: minutes as f64 / 60.0 / bikes,
            colour_changes,
            profit,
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

    /// To count a run that is over: `counted.rs`.
    pub fn over(&self) -> counted::Run<'_> {
        counted::Run {
            factory: &self.inputs.factory.numbers,
            log: &self.log,
            bikes: &self.floor.bikes,
            closes: self.inputs.closes,
        }
    }

    /// All the money of a run that is over, added up once. `None` without money.
    pub fn accounts(&self) -> Option<Accounts> {
        let Inputs {
            factory,
            coming,
            closes,
            ..
        } = &*self.inputs;
        let used = self.log.iter().filter_map(|event| match event.what {
            What::Used(used) => {
                let worth = self.inputs.world.worth(&used, event.minute);
                Some((self.floor.bikes[used.bike].number, worth))
            }
            _ => None,
        });
        Some(accounts::add_up(
            &factory.numbers,
            &self.entries()?,
            coming,
            &self.came(),
            &self.finish_minutes(),
            used,
            *closes,
            // Are the wages of a day not the same all the time?
            self.inputs.world.wages_at(*closes) != AS_IN_THE_FILE
                || (self.log.iter())
                    .any(|event| matches!(event.what, What::Joins { .. } | What::Leaves { .. })),
        ))
    }

    /// Is it a long run, which ends on its last day whatever is left (D-077)?
    pub fn ends_by_the_clock(&self) -> bool {
        self.inputs.seasons_of_weeks.is_some()
    }

    /// Until which minute wages and rent are paid in a run that is over, and how many days have new orders
    /// (D-067): `money.rs`.
    pub fn wages_go_on(&self) -> (u64, u64) {
        let Inputs { coming, closes, .. } = &*self.inputs;
        let by_the_clock = self.ends_by_the_clock();
        let (came, finished) = (self.came(), self.finish_minutes());
        money::paid_until(coming, &came, &finished, *closes, by_the_clock)
    }

    /// What one more working day costs for these late orders at this minute, in cents, by their places in
    /// the day file. 0 without money.
    pub fn one_more_day(&self, orders: &[usize], now: u64) -> u64 {
        let numbers = &self.inputs.factory.numbers;
        let Some(money) = &numbers.money else {
            return 0;
        };
        let coming = self.inputs.coming.iter();
        let wanted = coming.filter(|bike| orders.contains(&bike.number));
        wanted
            .map(|bike| money.one_more_day(&bike.order, now, numbers.open_minutes))
            .sum()
    }

    fn entries_at(&self, now: Option<u64>) -> Option<Vec<Entry>> {
        let Inputs {
            factory,
            changes,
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
        let came = self.came();
        let ends = money::Ends {
            closes: *closes,
            by_the_clock: self.ends_by_the_clock(),
        };
        let mut entries = money.entries(
            numbers,
            changes,
            coming,
            &self.log,
            &came,
            &finished,
            &late,
            ends,
            now,
            &self.inputs.world,
        );
        // At the very end: until then nobody knows how long the customers will stay away.
        if now.is_none() {
            let weeks = self.reputation().unwrap_or_default();
            entries.extend(money::of_lost_customers(&weeks, *closes));
        }
        Some(entries)
    }

    /// What came in, less what went out, in the currency of the factory file. Not for a run that still
    /// goes on: before the end it already holds the rent of all days, and the highest penalty of each
    /// order that is not finished, even of those that have not arrived.
    pub fn profit(&self) -> Option<f64> {
        let cents: i64 = self.entries()?.iter().map(|entry| entry.cents).sum();
        Some(cents as f64 / 100.0)
    }

    /// How each order ended, in the order of the day file. `None`: it never came.
    fn outcomes(&self) -> Vec<Option<Outcome>> {
        let mut rush = vec![false; self.inputs.coming.len()];
        for bike in self.inputs.coming.iter() {
            rush[bike.number] = bike.order.rush;
        }
        let ends = self.finish_minutes().into_iter().zip(self.minutes_late());
        (rush.into_iter().zip(ends).zip(self.came()))
            .map(|((rush, (finished, minutes_late)), came)| {
                came.then_some(Outcome {
                    rush,
                    finished: finished.is_some(),
                    minutes_late,
                })
            })
            .collect()
    }

    /// How many choices of each kind have been made, in the order of `Choice`.
    pub fn choices_made(&self) -> [usize; KINDS_OF_CHOICES] {
        self.made
    }

    pub fn conversions_unseen(&self) -> usize {
        self.unseen
    }

    /// So many more who know this step, in this shift (D-078): the price is paid now, and they start some
    /// weeks later. `hiring.rs` says who comes. For the plan of the boss, and later for a method.
    pub fn hire(&mut self, people: usize, step: usize, shift: Shift) -> Result<(), String> {
        let rules = self.inputs.hiring.rules.ok_or("nobody can be hired here")?;
        let week = self.floor.now / MINUTES_PER_WEEK;
        let from = self.past.may_hire_from(&rules);
        if week < from {
            let request = Request::Hire {
                people,
                step,
                shift,
            };
            return Err(hiring::too_soon(&request, from, &rules));
        }
        self.past.hire(week);
        let morning = self.floor.now - self.floor.now % MINUTES_PER_DAY;
        let starts = morning + rules.weeks_until_start * MINUTES_PER_WEEK;
        self.to_start.extend(vec![(starts, step, shift); people]);
        self.record(What::Hired {
            people,
            step,
            shift,
            paid: people as u64 * rules.price_of_a_hire,
            starts,
        });
        Ok(())
    }

    /// So many fewer work in this shift from today on. `hiring.rs` says who leaves. For the plan of the boss,
    /// and later for a method.
    pub fn let_go(&mut self, people: usize, shift: Shift) -> Result<(), String> {
        let rules = self
            .inputs
            .hiring
            .rules
            .ok_or("nobody can be let go here")?;
        let from = self.past.may_let_go_from(&rules);
        if self.floor.now / MINUTES_PER_WEEK < from {
            let request = Request::LetGo { people, shift };
            return Err(hiring::too_soon(&request, from, &rules));
        }
        for left in 0..people {
            let factory = &self.inputs.factory;
            let Some(worker) = hiring::who_leaves(factory, &self.floor, shift) else {
                self.record(What::FewerLeft {
                    asked: people,
                    left,
                    shift,
                });
                break;
            };
            self.say_goodbye(worker, rules);
        }
        Ok(())
    }

    /// So many seasonal people come in the week and to the shift that `to_plan()` names, those who are the
    /// first in the factory file. Then it runs to the next choice.
    pub fn ask_for(&mut self, people: usize) -> Result<(), String> {
        let rules = self.inputs.factory.numbers.seasonal.as_ref();
        let (Some(when), Some(rules)) = (self.to_plan(), rules) else {
            return Err("no seasonal people can be asked now".into());
        };
        let all = &rules.shifts[when.shift].people;
        let Some(who) = all.get(..people) else {
            let there_are = all.len();
            return Err(format!("{people} people asked for: there are {there_are}"));
        };
        // 0 is this week, and 1 the next one.
        let week = (when.week - self.floor.now / MINUTES_PER_WEEK) as usize;
        let mut who = who.to_vec();
        let today = self.floor.now / MINUTES_PER_DAY;
        let surprises = &self.inputs.surprises;
        who.retain(|&person| !surprises.has_left(Person::Worker(person), today));
        let people = who.len();
        self.record(What::AskedFor { when, people });
        for person in who {
            self.floor.works[week][person] = true;
            if week == 0 && self.floor.is_ill[person] {
                self.record(What::Ill(person));
            }
        }
        self.made[Choice::SeasonalPeople as usize] += 1;
        self.to_plan.remove(0);
        self.run_to_next_choice();
        Ok(())
    }

    /// Buys this much of the material that `to_buy()` names, or what of it still fits in the
    /// warehouse, then runs to the next choice.
    pub fn buy(&mut self, purchase: Purchase) -> Result<(), String> {
        let Some(material) = self.to_buy() else {
            return Err("nothing can be bought now".into());
        };
        let bought = buying::order(&self.inputs.factory, &mut self.floor, material, purchase);
        self.record_all(bought, What::Bought);
        self.made[Choice::Purchase as usize] += 1;
        self.to_buy.remove(0);
        self.run_to_next_choice();
        Ok(())
    }

    /// From now until the next morning a finished bike may wait beside its machine, or not. Bikes that wait
    /// there already stay. Then it runs to the next choice.
    pub fn say_for_carts(&mut self, may_wait_beside: bool) -> Result<(), String> {
        if !self.asks_about_carts {
            return Err("the rule for the carts can't be said now".into());
        }
        self.asks_about_carts = false;
        self.floor.may_wait_beside = may_wait_beside;
        self.made[Choice::CartRule as usize] += 1;
        self.record(What::CartRule { may_wait_beside });
        self.send_carts();
        self.run_to_next_choice();
        Ok(())
    }

    /// Pays for what `help()` offers, or not, then runs to the next choice.
    pub fn pay_for_help(&mut self, yes: bool) -> Result<(), String> {
        let Some(help) = self.help.take() else {
            return Err("money can't help any machine now".into());
        };
        let kind = match help {
            Help::Express(_) => Choice::ExpressPart,
            Help::Call(_) => Choice::Call,
            Help::Stay(_) => Choice::Stay,
        };
        self.made[kind as usize] += 1;
        if yes {
            self.look_at = 0;
        }
        match help {
            Help::Stay(repair) => self.end_shift(repair, yes),
            Help::Express(part) if yes => {
                if let MachineState::Broken(broken) = &mut self.floor.machines[part.machine].state {
                    broken.part_arrives = part.arrives;
                }
                self.record(What::ExpressPart(part));
            }
            Help::Call(call) if yes => {
                if let MachineState::Broken(broken) = &mut self.floor.machines[call.machine].state {
                    broken.mechanic = Some(MechanicAtWork {
                        mechanic: call.mechanic,
                        since: call.arrives,
                        until_done: true,
                    });
                }
                self.floor.worked_until[call.mechanic] = Some(call.arrives + call.repair_minutes);
                self.record(What::CalledIn(call));
            }
            Help::Express(_) | Help::Call(_) => {} // the machine waits, as it would have
        }
        self.run_to_next_choice();
        Ok(())
    }

    /// Starts the trio at this place in the list, then runs to the next choice. At a large machine it
    /// comes to the job that is put together. `None`: nothing more, if `may_start()` or `may_wait()`.
    pub fn choose(&mut self, place: Option<usize>) -> Result<(), String> {
        let options = self.jobs.trios.len();
        let trio = match place {
            Some(place) => Some(*self.jobs.trios.get(place).ok_or_else(|| {
                format!("no trio {place}: there are {options}") // only made if it is needed
            })?),
            None if self.may_start() && options > 0 => None,
            None if self.may_wait() && options > 0 => {
                let workers = self.jobs.trios.iter().map(|trio| trio.worker);
                let workers = workers.map(Person::Worker).collect();
                self.wait(Choice::Job, workers);
                return Ok(());
            }
            None => return Err("no job is waiting to start".into()),
        };
        if let Some(trio) = trio {
            self.waits_no_more(|person| person == Person::Worker(trio.worker));
        }
        let may_start = self.may_start();
        let kind = match (&mut self.floor.loading, trio) {
            (None, Some(trio)) => {
                self.record(What::Choice { trio, options });
                let job = self.first_of(trio);
                let factory = &self.inputs.factory;
                self.could_learn = lessons::could_learn(factory, &self.floor, &trio);
                if factory.large(trio.machine).is_some() {
                    self.floor.loading = Some(job);
                } else if self.could_learn.is_empty() {
                    self.start(job);
                } else {
                    self.to_show = Some(job); // it starts when it is known who learns along
                }
                Choice::Job
            }
            (Some(loading), Some(trio)) if !may_start => {
                loading.helpers.push(trio.worker);
                loading.trio.planned_minutes = trio.planned_minutes;
                self.floor.worker_is_busy[trio.worker] = true;
                self.record(What::Helps { trio, options });
                Choice::Helper
            }
            (Some(loading), Some(trio)) => {
                loading.others.push(trio.bike);
                loading.trio.planned_minutes = trio.planned_minutes;
                self.lay_out_material(trio);
                self.record(What::GoesInToo { trio, options });
                Choice::NextBike
            }
            (_, None) => {
                self.start_what_is_loaded();
                Choice::NextBike
            }
        };
        self.made[kind as usize] += 1;
        self.run_to_next_choice();
        Ok(())
    }

    /// The one at this place in `could_learn()` learns along with the job, or nobody. Then the job starts, and it
    /// runs to the next choice.
    pub fn teach(&mut self, place: Option<usize>) -> Result<(), String> {
        let options = self.could_learn.len();
        let learner = match place {
            Some(place) => Some(*self.could_learn.get(place).ok_or_else(|| {
                format!("nobody at place {place} who could learn: there are {options}")
            })?),
            None => None,
        };
        let Some(mut job) = self.to_show.take() else {
            return Err("no job is waiting for somebody to learn along".into());
        };
        if let (Some(learner), Some(rules)) = (learner, &self.inputs.factory.numbers.lessons) {
            job.learner = Some(learner);
            job.trio.planned_minutes = rules.with_a_learner(job.trio.planned_minutes);
            self.floor.worker_is_busy[learner] = true;
            self.waits_no_more(|person| person == Person::Worker(learner));
            self.record(What::Lesson {
                trio: job.trio,
                learner,
                lesson: self.floor.practice[learner][job.trio.step] + 1,
                options,
            });
        }
        self.made[Choice::Learner as usize] += 1;
        self.start(job);
        self.run_to_next_choice();
        Ok(())
    }

    /// A job with its first bike and its first worker. At an ordinary machine that is all.
    fn first_of(&mut self, trio: Trio) -> Loading {
        self.floor.worker_is_busy[trio.worker] = true;
        let last = self.inputs.factory.last_step(trio.machine, trio.step);
        Loading {
            trio,
            helpers: Vec::new(),
            learner: None,
            others: Vec::new(),
            used: stock::use_up(
                &self.inputs.factory,
                &mut self.floor,
                trio.bike,
                trio.step,
                last,
            ),
        }
    }

    /// Takes the material for one more bike, so that nobody else counts on it.
    fn lay_out_material(&mut self, trio: Trio) {
        let factory = &self.inputs.factory;
        let last = factory.last_step(trio.machine, trio.step);
        let used = stock::use_up(factory, &mut self.floor, trio.bike, trio.step, last);
        if let Some(loading) = &mut self.floor.loading {
            loading.used.extend(used);
        }
    }

    fn start_what_is_loaded(&mut self) {
        if let Some(loading) = self.floor.loading.take() {
            self.start(loading);
        }
    }

    /// Starts the repair at this place in the list, then runs to the next choice. `None`: nothing more, if
    /// `may_wait()`.
    pub fn send_mechanic(&mut self, place: Option<usize>) -> Result<(), String> {
        let options = self.repairs.len();
        let Some(place) = place else {
            if !self.may_wait() || options == 0 {
                return Err("no mechanic may wait now".into());
            }
            let mechanics = free_mechanics(&self.inputs.factory, &self.floor).into_iter();
            self.wait(Choice::Repair, mechanics.map(Person::Mechanic).collect());
            return Ok(());
        };
        let Some(&repair) = self.repairs.get(place) else {
            return Err(format!("no repair {place}: there are {options}"));
        };
        self.waits_no_more(|person| person == Person::Mechanic(repair.mechanic));
        self.made[Choice::Repair as usize] += 1;
        self.record(What::Sent { repair, options });
        mechanics::begin(&mut self.floor, &repair);
        self.look_at = 0;
        self.run_to_next_choice();
        Ok(())
    }

    /// "Nothing more now", to the jobs or to the repairs. These people could have started one.
    fn wait(&mut self, no_more: Choice, people: Vec<Person>) {
        self.made[no_more as usize] += 1;
        let is_worker = matches!(no_more, Choice::Job);
        if is_worker {
            self.waiting.no_more_jobs = true;
        } else {
            self.waiting.no_more_repairs = true;
        }
        self.waits_no_more(|person| person.is_worker() == is_worker && !people.contains(&person));
        for person in people {
            if !self.waiting.people.contains(&person) {
                self.waiting.people.push(person);
                self.record(What::Waits(person));
            }
        }
        self.run_to_next_choice();
    }

    fn waits_no_more(&mut self, is_one: impl Fn(Person) -> bool) {
        for person in std::mem::take(&mut self.waiting.people) {
            if is_one(person) {
                self.record(What::WaitsNoMore(person));
            } else {
                self.waiting.people.push(person);
            }
        }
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
            self.look_at = 0;
            self.waits_no_more(|person| person == Person::Mechanic(conversion.mechanic));
            self.record(What::Converting {
                conversion,
                options,
            });
        }
        self.made[Choice::Conversion as usize] += 1;
        if place.is_none() {
            let factory = &self.inputs.factory;
            let kinds = self.conversions.iter().map(|one| one.kind(factory));
            self.not_wanted.extend(kinds);
        }
        self.run_to_next_choice();
        Ok(())
    }

    /// Lets a rule answer all the questions and choose the repairs, the conversions and the jobs, until
    /// the run is over or until `stop_at` choices of all kinds have been made since the start.
    pub fn play(&mut self, rule: &Rule, stop_at: Option<usize>) -> Result<(), String> {
        while stop_at.is_none_or(|stop| self.made.iter().sum::<usize>() < stop) {
            let factory = &self.inputs.factory;
            if let Some((job, who)) = self.could_learn() {
                self.teach(rule.who_learns(factory, &self.floor, job, who))?;
            } else if let Some(when) = self.to_plan() {
                self.ask_for(rule.seasonal_people(factory, &self.floor, when))?;
            } else if let Some(material) = self.to_buy() {
                self.buy(rule.buys(factory, &self.floor, material))?;
            } else if self.asks_about_carts {
                self.say_for_carts(rule.lets_bikes_wait_beside(&self.floor))?;
            } else if let Some(help) = &self.help {
                self.pay_for_help(rule.pays_for(factory, &self.floor, help))?;
            } else if !self.conversions.is_empty() {
                if published::sees_none(rule, factory, &self.floor, &self.conversions) {
                    self.unseen += 1;
                }
                self.convert(rule.choose_conversion(factory, &self.floor, &self.conversions))?;
            } else if !self.repairs.is_empty() {
                let place = if self.may_wait() {
                    rule.repair_or_wait(factory, &self.floor, &self.repairs)
                } else {
                    Some(rule.choose_repair(factory, &self.floor, &self.repairs))
                };
                self.send_mechanic(place)?;
            } else if self.jobs.trios.is_empty() {
                break;
            } else if self.may_start() {
                self.choose(rule.choose_next_bike(factory, &self.floor, &self.jobs))?;
            } else if self.may_wait() {
                self.choose(rule.job_or_wait(factory, &self.floor, &self.jobs))?;
            } else {
                self.choose(Some(rule.choose_job(factory, &self.floor, &self.jobs)))?;
            }
        }
        Ok(())
    }

    /// Moves the clock until something can be chosen, or until nothing more will happen.
    fn run_to_next_choice(&mut self) {
        loop {
            if self.shifts_end {
                self.end_shifts_of_mechanics();
                if self.help.is_some() {
                    return; // what else this minute brings has to wait for the answer
                }
                self.shifts_end = false;
                self.live_through_the_rest();
            }
            self.list_choices();
            if !self.is_over() {
                return;
            }
            // Nothing can start, so whoever still waited has nothing to wait for.
            let Waiting {
                no_more_jobs,
                no_more_repairs,
                ..
            } = self.waiting;
            self.waits_no_more(|person| match person {
                Person::Worker(_) => !no_more_jobs,
                Person::Mechanic(_) => !no_more_repairs,
            });
            let Some(minute) = self.next_change() else {
                return;
            };
            self.live_through(minute);
        }
    }

    fn list_choices(&mut self) {
        self.repairs = Vec::new();
        self.conversions = Vec::new();
        self.jobs.clear();
        if self.to_show.is_some() {
            return; // everything else has to wait for the answer
        }
        if let Some(loading) = &self.floor.loading {
            let factory = &self.inputs.factory;
            list_additions(factory, &self.floor, loading, &mut self.jobs);
            if !self.jobs.trios.is_empty() {
                return;
            }
            self.start_what_is_loaded(); // it is full, or nothing more fits
        }
        self.go_on_with_changes();
        if !(self.to_plan.is_empty() && self.to_buy.is_empty()) || self.asks_about_carts {
            return; // the rest of the morning has to wait for the answer
        }
        if self.floor.now >= self.inputs.closes {
            return; // a very long job can end the morning after the last day: too late
        }
        self.look_for_help();
        if self.help.is_some() {
            return; // what is possible depends on the answer
        }
        let factory = &self.inputs.factory;
        let conversions = possible_conversions(factory, &self.floor);
        let is_new = |one: &Conversion| !self.not_wanted.contains(&one.kind(factory));
        if conversions.iter().any(is_new) {
            self.conversions = conversions;
        }
        if self.conversions.is_empty() && !self.waiting.no_more_repairs {
            self.repairs = possible_repairs(factory, &self.floor);
        }
        let is_all = self.conversions.is_empty() && self.repairs.is_empty();
        if is_all && !self.waiting.no_more_jobs {
            list_jobs(factory, &self.floor, &mut self.jobs);
        }
    }

    /// Goes on to the next machine that a van or a mechanic from home could help. It is never both:
    /// one is for a part that is missing, the other for hands.
    fn look_for_help(&mut self) {
        let factory = &self.inputs.factory;
        while self.help.is_none() && self.look_at < self.floor.machines.len() {
            let machine = self.look_at;
            self.look_at += 1;
            let part = possible_express_part(factory, &self.floor, machine);
            let call = possible_call(factory, &self.floor, machine);
            self.help = part.map(Help::Express).or(call.map(Help::Call));
        }
    }

    /// Everything that happens in this minute, before the first choice of it. The order
    /// matters: a job or a repair that ends in the minute of a breakdown ends first, and an exit spot
    /// that a cart empties in this minute is free for the bike whose job ends. Carts are sent when
    /// all that is over, so that it does not matter which of two jobs ended first. A shift
    /// that starts and a part that arrives need no action: the choices look at the clock.
    ///
    /// It stops half-way, where shifts end: `run_to_next_choice` goes on when it is known who
    /// stays.
    fn live_through(&mut self, minute: u64) {
        let factory = &self.inputs.factory;
        // `mechanics` knows nothing of those who wait. When one goes home, another could be called in.
        let mechanic_goes = |(who, end): (Person, u64)| !who.is_worker() && end == minute;
        let one_goes = self
            .waiting
            .ends(factory, self.floor.now)
            .any(mechanic_goes);
        if one_goes || mechanics::next_change(factory, &self.floor) == Some(minute) {
            self.ask_again();
        }
        self.waiting.no_more_jobs = false;
        self.waiting.no_more_repairs = false;
        self.floor.now = minute;
        self.move_carts();
        self.end_jobs();
        self.end_repairs();
        self.end_conversions();
        self.shifts_end = true;
    }

    fn live_through_the_rest(&mut self) {
        self.begin_repairs_of_those_called_in();
        self.break_machines();
        self.take_machines_down();
        self.judge_the_last_week();
        self.receive_orders();
        self.send_carts();
        let (now, closes) = (self.floor.now, self.inputs.closes);
        if now.is_multiple_of(MINUTES_PER_DAY) && now < closes {
            self.people_come_and_are_asked_for();
        }
        if now.is_multiple_of(MINUTES_PER_WEEK) {
            self.floor.out_late_this_week = 0;
            self.begin_the_week();
            if now < closes {
                self.ask_the_director();
            }
        }
        if now.is_multiple_of(MINUTES_PER_DAY) && now < closes {
            self.hear_who_is_ill();
            self.open_the_warehouse();
            self.asks_about_carts = self.inputs.factory.numbers.bikes_may_wait_beside;
        }
        self.send_home();
        self.look_for_missing_material();
    }

    /// What the boss decided before the run (`changes.rs`): what begins this morning, then all that can go
    /// on now.
    fn go_on_with_changes(&mut self) {
        let now = self.floor.now;
        while let Some(change) = self.inputs.changes.get(self.changes_begun)
            && change.minute <= now
        {
            let change = change.clone();
            let price = change.about.price;
            match change.doing {
                Doing::Buy { arrives, .. } => {
                    self.record(change.news(Now::Ordered { price, arrives }));
                }
                Doing::Move { .. } => {} // the news is when it is taken down
                Doing::Sell { ref stay } => {
                    self.record(change.news(Now::OnSale));
                    Arc::make_mut(&mut self.inputs).factory.stay.extend(stay);
                }
            }
            self.changes_going_on.push(self.changes_begun);
            self.changes_begun += 1;
        }
        // Again and again until nothing happens: one can make room for another.
        let mut before = usize::MAX;
        while !self.changes_going_on.is_empty() && self.log.len() != before {
            before = self.log.len();
            for place in std::mem::take(&mut self.changes_going_on) {
                let change = self.inputs.changes[place].clone();
                if !self.carry_out(&change) {
                    self.changes_going_on.push(place);
                }
            }
        }
    }

    /// Is this machine still to be moved, or on its way to its new square?
    fn is_to_be_moved(&self, machine: usize) -> bool {
        let changes = self.inputs.changes.iter().enumerate();
        let mut moves = changes.filter(|(_, it)| matches!(it.doing, Doing::Move { .. }));
        moves.any(|(place, it)| {
            let is_open = place >= self.changes_begun || self.changes_going_on.contains(&place);
            it.machine == machine && is_open
        })
    }

    /// Does what can be done now for this change, and says whether that was the end of it. Whatever has to
    /// wait is tried again as soon as something happens in the factory.
    fn carry_out(&mut self, change: &Change) -> bool {
        let now = self.floor.now;
        let factory = &self.inputs.factory;
        let open = factory.numbers.open_minutes;
        let place = change.machine;
        // An `Err` means that the new square is not free yet.
        match (&change.doing, self.floor.machines[place].state) {
            (Doing::Buy { arrives, .. }, _) if now >= *arrives => {
                let Ok(factory) = factory.with(change) else {
                    return false;
                };
                self.floor.machines[place] = machine(change.about.step);
                self.record(change.news(Now::Delivered));
                self.work_on_in(factory);
                true
            }
            (Doing::Move { minutes, .. }, MachineState::Free) => {
                let Ok(factory) = factory.moved(change) else {
                    return false;
                };
                // At night it waits until the morning, like everybody.
                let night = now - now % MINUTES_PER_DAY + open;
                let ready = after_open_minutes(open, now.min(night), *minutes);
                self.floor.machines[place].state = MachineState::Moving { until: ready };
                self.record(change.news(Now::TakenDown { ready }));
                self.work_on_in(factory);
                false
            }
            (Doing::Move { .. }, MachineState::Moving { until }) if now >= until => {
                self.floor.machines[place].state = MachineState::Free;
                self.record(change.news(Now::Moved));
                true
            }
            (Doing::Sell { .. }, MachineState::Free) if self.is_not_missed(place) => {
                let Ok(factory) = factory.without(change) else {
                    return false;
                };
                let this = &mut self.floor.machines[place];
                (this.state, this.step, this.colour) = (MachineState::Away, NO_STEP, None);
                let price = change.about.sold_for;
                self.record(change.news(Now::Sold { price }));
                self.work_on_in(factory);
                true
            }
            _ => false,
        }
    }

    /// Does another machine work at each step that this one does now, or needs no bike that step?
    fn is_not_missed(&self, place: usize) -> bool {
        let (factory, floor) = (&self.inputs.factory, &self.floor);
        let steps = factory.steps_of(place, &floor.machines[place]).iter();
        let mut needed = steps.filter(|&&step| {
            let mut models = factory.numbers.base_minutes.iter();
            models.any(|minutes| minutes[step].is_some())
        });
        needed.all(|&step| how_many_work(factory, floor, step) > 1)
    }

    /// The hall has changed, and with it the ways and the places where bikes wait.
    fn work_on_in(&mut self, factory: Factory) {
        for (step, &places) in factory.numbers.places.iter().enumerate() {
            self.floor.areas[step].places = places;
        }
        // Copies of this run may go on with the old factory: then `make_mut` makes one of its own.
        Arc::make_mut(&mut self.inputs).factory = factory;
        for step in 0..self.floor.areas.len() {
            while self.let_one_in(step) {}
        }
        self.send_carts();
        self.ask_again();
    }

    /// On Monday morning, before anybody orders: was every bike out that was due last week?
    fn judge_the_last_week(&mut self) {
        let now = self.floor.now;
        let numbers = &self.inputs.factory.numbers;
        if let Some(rules) = &numbers.reputation
            && now.is_multiple_of(MINUTES_PER_WEEK)
            && now > 0
        {
            let last_week = now / MINUTES_PER_WEEK - 1;
            let due = self.inputs.due_in_week.get(last_week as usize);
            let came = |&&place: &&usize| place < self.floor.bikes.len();
            let bikes = due.into_iter().flatten().filter(came);
            let bikes = bikes.map(|&place| &self.floor.bikes[place]);
            let (_, late) = reputation::due_in(last_week, bikes, numbers.open_minutes);
            // Before the season of the new week is heard: it is still the one of the week judged.
            let level = self.floor.usual_week_percent();
            let before = self.floor.reputation;
            self.floor.reputation = rules.after(before, late.len() as u64, level);
        }
    }

    /// Each morning: the new ones who start today, then what the boss asks for today.
    fn people_come_and_are_asked_for(&mut self) {
        let now = self.floor.now;
        while let Some(&(starts, step, shift)) = self.to_start.first()
            && starts <= now
        {
            self.to_start.remove(0);
            self.take_on(step, shift);
        }
        while let Some(&(minute, request)) = self.inputs.hiring.planned.get(self.asked)
            && minute <= now
        {
            self.asked += 1;
            // Can't fail: `hiring::read` has seen to it that the factory has `hiring`.
            let _ = match request {
                Request::Hire {
                    people,
                    step,
                    shift,
                } => self.hire(people, step, shift),
                Request::LetGo { people, shift } => self.let_go(people, shift),
            };
        }
    }

    /// Somebody is here no more, from this morning on. A job that this person is at, is finished first.
    fn say_goodbye(&mut self, worker: usize, rules: HiringRules) {
        let shift = self.inputs.factory.numbers.workers[worker].shift;
        let a_day = money::minutes_at(shift.end - shift.start, rules.price_of_an_hour);
        self.floor
            .works
            .iter_mut()
            .for_each(|week| week[worker] = false);
        self.floor.has_left[worker] = true;
        let week = self.floor.now / MINUTES_PER_WEEK;
        let paid = self.past.let_go(week, a_day, &rules);
        self.record(What::Leaves {
            worker,
            a_day,
            paid,
        });
    }

    /// Somebody new is there: one more at the end of every list of workers.
    fn take_on(&mut self, step: usize, shift: Shift) {
        let (factory, floor) = (&self.inputs.factory, &self.floor);
        let Some(rules) = self.inputs.hiring.rules else {
            return;
        };
        let lessons = factory.numbers.lessons.as_ref();
        let had = lessons.map_or(0, |lessons| lessons.lessons_needed);
        let first_speed = lessons.and_then(|lessons| lessons.speed_after(had));
        let speed = first_speed.unwrap_or(1.0);
        let new = hiring::skills_of_new(factory, floor, step, shift, speed, rules.other_steps);
        let practice = |speed: &Option<f64>| speed.map_or(0, |_| had);
        let practice = new.speeds.iter().map(practice).collect();
        let shift_minutes = shift.end - shift.start;
        let a_day = money::minutes_at(shift_minutes, rules.price_of_an_hour);

        // Copies of this run may go on without this person: then `make_mut` makes inputs of its own.
        let inputs = Arc::make_mut(&mut self.inputs);
        let mut person = new.clone();
        if let Some(learning) = &mut inputs.learning {
            learning.take_on(new.speeds);
            for speed in person.speeds.iter_mut().flatten() {
                *speed = 1.0; // nobody knows it yet: average, as everybody at the start
            }
        }
        let Ok(factory) = inputs.factory.with_worker(person) else {
            return; // can't be: its minutes are about those of the others
        };
        inputs.factory = factory;

        let floor = &mut self.floor;
        let worker = floor.worker_is_busy.len();
        floor.worker_is_busy.push(false);
        floor.works.iter_mut().for_each(|week| week.push(true));
        floor.has_left.push(false);
        floor.is_ill.push(false);
        floor.worker_until.push(0);
        if inputs.factory.numbers.lessons.is_some() {
            floor.practice.push(practice);
        }
        self.record(What::Joins { worker, a_day });
    }

    /// The seasonal people who were asked for a week ago are here now. For the week after this one somebody
    /// has to say how many come.
    fn begin_the_week(&mut self) {
        let week = (self.floor.now / MINUTES_PER_WEEK) as usize;
        let seasons = self.inputs.seasons_of_weeks.as_deref();
        // Past its end, a long run stays in the season that it was in.
        if let Some(known) = seasons.filter(|seasons| week < seasons.len()) {
            let bikes = &self.floor.bikes;
            self.floor.season = self.inputs.world.expected(week as u64, known, bikes);
            self.expected.push(self.floor.season);
        }
        let factory = &self.inputs.factory;
        self.floor.today = self.inputs.world.today(week as u64, self.floor.stock.len());
        let mut not_known_yet = seasonal::all_but_seasonal(factory);
        for (works, &has_left) in not_known_yet.iter_mut().zip(&self.floor.has_left) {
            *works &= !has_left;
        }
        self.floor.works.swap(0, 1);
        self.floor.works[1] = not_known_yet;
        self.to_plan = seasonal::to_plan(factory, &self.floor);
    }

    /// Each morning, for all shifts. Whoever wouldn't be here anyway is not missing.
    fn hear_who_is_ill(&mut self) {
        let today = self.floor.now / MINUTES_PER_DAY;
        self.floor.is_ill.fill(false);
        self.floor.mechanic_is_missing.fill(false);
        for illness in self.inputs.illnesses.iter() {
            // Some are of people who aren't here yet (`hiring.rs`).
            if let Some(is_ill) = self.floor.is_ill.get_mut(illness.worker) {
                *is_ill |= illness.includes(today);
            }
        }
        for worker in 0..self.floor.is_ill.len() {
            if self.floor.is_ill[worker] && self.floor.works[0][worker] {
                self.record(What::Ill(worker));
            }
        }
        let missing: Vec<Person> = self.inputs.surprises.is_missing(today).collect();
        for person in missing {
            match person {
                Person::Worker(place) => self.floor.is_ill[place] = true,
                Person::Mechanic(place) => self.floor.mechanic_is_missing[place] = true,
            }
            self.record(What::Absent(person));
        }
    }

    /// Each morning: what was bought for today arrives, then somebody has to say what to buy.
    fn open_the_warehouse(&mut self) {
        let arrived = stock::receive(&mut self.floor);
        self.record_all(arrived, What::Delivered);
        self.to_buy = buying::who_is_first(&self.inputs.factory, &self.floor);
    }

    /// Notes which bikes wait for material of their next step, and when none does any more. A machine
    /// that does more steps in one go needs more, but another machine may do that step alone.
    fn look_for_missing_material(&mut self) {
        let low = stock::low(&self.inputs.factory, &self.floor);
        for material in 0..self.floor.stock.len() {
            let before = std::mem::take(&mut self.floor.stock[material].missing_for);
            let mut now = Vec::new();
            if low.contains(&material) {
                now.clone_from(&self.floor.unfinished);
                now.retain(|&place| {
                    let bike = &self.floor.bikes[place];
                    let (BikeState::WaitingFor { step } | BikeState::Paused { step, .. }) =
                        bike.state
                    else {
                        return false;
                    };
                    stock::is_missing(&self.inputs.factory, &self.floor, material, bike, step)
                });
            }
            // Both lists are in order of arrival, so looking in one of them is quick.
            for &bike in now.iter().filter(|it| before.binary_search(it).is_err()) {
                self.record(What::Missing { bike, material });
            }
            if now.is_empty() && !before.is_empty() {
                self.record(What::ThereAgain(material));
            }
            self.floor.stock[material].missing_for = now;
        }
    }

    /// The next minute when something may become possible.
    fn next_change(&self) -> Option<u64> {
        let now = self.floor.now;
        let numbers = &self.inputs.factory.numbers;
        let shifts = numbers.workers.iter().map(|worker| &worker.shift);
        let morning = (now / MINUTES_PER_DAY + 1) * MINUTES_PER_DAY;
        let monday = (now / MINUTES_PER_WEEK + 1) * MINUTES_PER_WEEK;
        let arrival = self.inputs.coming.get(self.floor.bikes.len());
        let breakdown = self.inputs.breakdowns.get(self.breakdowns_past);
        let waits_end = self
            .waiting
            .ends(&self.inputs.factory, now)
            .map(|(_, end)| end);
        let before_closing = shifts
            .map(|shift| shift.next_start(now))
            .chain(mechanics::next_change(&self.inputs.factory, &self.floor))
            .chain(arrival.map(|bike| bike.order.release))
            .chain(breakdown.map(|breakdown| breakdown.minute))
            .chain(self.next_change_of_the_boss())
            .chain(self.inputs.surprises.next_change(now))
            .chain((!self.floor.stock.is_empty()).then_some(morning))
            .chain((!self.inputs.illnesses.is_empty()).then_some(morning))
            .chain((self.hears_of_mondays()).then_some(monday))
            // The others are asked again when somebody who waits goes home.
            .chain(waits_end)
            .filter(|&minute| minute <= self.inputs.closes);

        let job_ends = self.running.iter().map(|job| job.end);
        let rides = self.floor.carts.iter().filter_map(|cart| cart.ride);
        let cart_moments = rides.flat_map(|ride| [ride.fetches, ride.arrives]);
        // A started job and a ride go on after the last closing.
        let after_closing = job_ends.chain(cart_moments.filter(|&minute| minute > now));
        after_closing.chain(before_closing).min()
    }

    /// Does a new week change anything by itself?
    fn hears_of_mondays(&self) -> bool {
        let numbers = &self.inputs.factory.numbers;
        let has_rules = numbers.reputation.is_some() || numbers.seasonal.is_some();
        has_rules || self.inputs.seasons_of_weeks.is_some()
    }

    /// The next morning when something begins, a machine is delivered or somebody new starts.
    /// `mechanics::next_change` knows when
    /// one that is moved is ready.
    fn next_change_of_the_boss(&self) -> Option<u64> {
        let changes = self.inputs.changes.iter();
        let mornings = changes.flat_map(|change| match change.doing {
            Doing::Buy { arrives, .. } => [change.minute, arrives],
            _ => [change.minute; 2],
        });
        let asked = self.inputs.hiring.planned.iter().map(|&(minute, _)| minute);
        let starts = self.to_start.iter().map(|&(minute, ..)| minute);
        let mornings = mornings.chain(asked).chain(starts);
        mornings.filter(|&minute| minute > self.floor.now).min()
    }

    /// The orders that arrive now. One that needs a better reputation never comes. The bikes of one
    /// order need the same, so they all come or none does.
    fn receive_orders(&mut self) {
        let now = self.floor.now;
        // They are in order of arrival, so after one that comes later all the others do too.
        while let Some(bike) = self.inputs.coming.get(self.floor.bikes.len())
            && bike.order.release <= now
        {
            let mut bike = bike.clone();
            let needs = self.inputs.needs_reputation.get(bike.number);
            // After the last closing there is nobody to hear of an order: it counts as not built.
            if bike.order.release <= self.inputs.closes
                && needs.is_some_and(|&needs| needs > self.floor.reputation)
            {
                bike.state = BikeState::NeverCame;
            }
            self.receive(bike);
        }
    }

    fn receive(&mut self, bike: Bike) {
        if bike.state != BikeState::NeverCame {
            let lately = &mut self.floor.lately;
            lately.came(&self.inputs.factory, &bike.order);
        }
        if !matches!(
            bike.state,
            BikeState::Finished { .. } | BikeState::NeverCame
        ) {
            self.floor.unfinished.push(self.floor.bikes.len());
        }
        self.floor.bikes.push(bike);
    }

    /// Everybody and everything is there. How long it really takes is the luck of the first bike for
    /// which the job begins, at its first step. The rest of a stopped job holds no surprise: how much is
    /// left was seen.
    fn start(&mut self, loading: Loading) {
        let factory = &self.inputs.factory;
        let Loading { trio, .. } = loading;
        let step = trio.step;
        let bikes = &self.floor.bikes;
        let is_a_rest = |place: usize| {
            let rest = factory.minutes_of_the_rest(trio.machine, trio.worker, &bikes[place]);
            rest.is_some()
        };
        let begins = loading.bikes().find(|&place| !is_a_rest(place));
        let percent = begins.map_or(100, |place| self.inputs.percents[bikes[place].number][step]);
        // With this bike alone. All of them together take as long as the longest.
        let learning = self.inputs.learning.as_ref();
        let lesson = rules_of_a_lesson(factory, loading.learner);
        let minutes_of = |place: usize| {
            let bike = &bikes[place];
            let of = |worker| match learning {
                Some(learning) => learning.true_minutes(factory, trio.machine, worker, step, bike),
                None => factory.minutes_here(trio.machine, worker, step, bike),
            };
            let planned = loading.people().filter_map(of).max().unwrap_or(0);
            let planned = lesson.map_or(planned, |rules| rules.with_a_learner(planned));
            if is_a_rest(place) {
                planned
            } else {
                real_minutes(planned, percent)
            }
        };
        let work_starts = self.floor.now + trio.paint_change_minutes;
        let first = &bikes[trio.bike];
        let others = loading.others.iter();
        let mut job = RunningJob {
            trio,
            work_starts,
            end: work_starts,
            bike_before: first.state,
            colour_before: self.floor.machines[trio.machine].colour,
            minutes_of_first: minutes_of(trio.bike),
            usual_minutes: 0.0,
            helpers: loading.helpers.clone(),
            learner: loading.learner,
            others: others
                .map(|&bike| (bike, bikes[bike].state, minutes_of(bike)))
                .collect(),
        };
        job.end += job.bikes().map(|(.., minutes)| minutes).max().unwrap_or(0);
        if learning.is_some() {
            let work = |place: usize| factory.work_here(trio.machine, step, &bikes[place]);
            let minutes = loading.bikes().filter_map(work).map(|it| it.minutes_here());
            job.usual_minutes = minutes.fold(0.0, f64::max); // the bike that takes the longest counts
        }
        let planned_end = work_starts + trio.planned_minutes;
        for person in job.all_who_are_busy() {
            self.floor.worker_until[person] = planned_end;
        }
        let machine = &mut self.floor.machines[trio.machine];
        machine.state = MachineState::InWork;
        machine.until = planned_end;
        machine.bikes_on_it = 1 + job.others.len();
        if let Some(colour) = factory.colour_from(trio.machine, step, &first.order) {
            machine.colour = Some(colour);
        }
        let last = factory.last_step(trio.machine, step);
        let count_for = factory.counts_for(trio.machine, machine, last);
        let in_work = BikeState::InWork {
            step: last,
            speed: job.slowest(factory).1 / lesson.map_or(1.0, LessonRules::times_as_long),
            counts_for: count_for / machine.bikes_on_it as f64,
            planned_end,
        };
        for place in loading.bikes() {
            let bike = &mut self.floor.bikes[place];
            if bike.stands_in_area(factory) {
                self.floor.areas[step].taken -= 1;
            }
            bike.state = in_work;
        }
        for (trio, ..) in job.bikes() {
            self.record(What::Start(trio));
        }
        self.running.push(job);
        self.record_all(loading.used, What::Used);
        for _ in 0..=loading.others.len() {
            self.let_one_in(step);
        }
        self.send_carts();
        self.look_for_missing_material();
    }

    /// If there is a free place before this step, one of the bikes that wait for it gets it: first one whose
    /// leaving frees a machine, and of those the one that has waited the longest. Then the others, which wait
    /// beside a machine that works on (D-075). A bike that could not leave its machine even with a place gets
    /// none. Called for each bike that starts, and that frees one place at most. `false`: nobody got it.
    fn let_one_in(&mut self, step: usize) -> bool {
        let area = &self.floor.areas[step];
        if !area.has_room() {
            return false;
        }
        // The lowest is first: `false` before `true`, then the earlier minute.
        let rank = |&place: &usize| match self.floor.bikes[place].state {
            BikeState::Blocked { machine, since, .. } => self
                .can_get_away(machine)
                .then_some(((false, since), place)),
            BikeState::OnTheWay {
                machine,
                leg: Leg::Beside { since },
                ..
            } => {
                let blocks_nobody = self.floor.machines[machine].state != MachineState::Blocked;
                Some(((blocks_nobody, since), place))
            }
            _ => None, // cannot happen: only those are in the two lists
        };
        let all = area.blocked.iter().chain(&area.beside);
        // Of equal ones, `min_by_key` takes the first.
        let Some((_, first)) = all.filter_map(rank).min_by_key(|&(rank, _)| rank) else {
            return false;
        };
        self.give_a_place(first, step);
        true
    }

    /// This bike, which waits for a place before `step`, gets it.
    fn give_a_place(&mut self, place: usize, step: usize) {
        let area = &mut self.floor.areas[step];
        area.taken += 1;
        area.blocked.retain(|&other| other != place);
        area.beside.retain(|&other| other != place);
        match self.floor.bikes[place].state {
            BikeState::Blocked { machine, .. } => {
                let bike = BlockedBike {
                    bike: place,
                    machine,
                    next_step: step,
                };
                if self.set_off(bike) {
                    self.record(What::MovedOn(bike));
                }
            }
            // It is off its machine already, and now waits for a cart like the others beside one.
            BikeState::OnTheWay {
                machine,
                next_step,
                leg: Leg::Beside { since },
            } => {
                let leg = Leg::ExitSpot { since, cart: None };
                self.floor.bikes[place].state = BikeState::OnTheWay {
                    machine,
                    next_step,
                    leg,
                };
                self.record(What::MovedOn(BlockedBike {
                    bike: place,
                    machine,
                    next_step,
                }));
            }
            _ => {} // cannot happen: it waited for a place
        }
    }

    /// Can a finished bike leave this machine, now or once a cart has come? Not if its exit spot is full
    /// of bikes without a place (D-075): no cart comes for them. So it gets no place before its next step
    /// either, which it could only keep from others.
    fn can_get_away(&self, machine: usize) -> bool {
        let spot = &self.floor.machines[machine].exit_spot;
        spot.len() < self.inputs.factory.bikes_at_once(machine)
            || !spot.iter().all(|&bike| self.floor.has_no_place(bike))
    }

    /// With the rule for the carts (D-075) places are handed out not only when a job starts, and a blocked
    /// bike goes beside its machine as soon as the rule of the day and the room there allow it. Again and
    /// again until nothing happens: one makes room for another. Nothing to do without that rule.
    fn look_for_room(&mut self) {
        if !self.inputs.factory.numbers.bikes_may_wait_beside {
            return;
        }
        let mut before = usize::MAX;
        while self.log.len() != before {
            before = self.log.len();
            for step in 0..self.floor.areas.len() {
                while self.let_one_in(step) {}
                if !self.floor.may_wait_beside {
                    continue;
                }
                for place in self.floor.areas[step].blocked.clone() {
                    let BikeState::Blocked {
                        machine,
                        next_step,
                        since,
                    } = self.floor.bikes[place].state
                    else {
                        continue; // cannot happen
                    };
                    let spot = &self.floor.machines[machine].exit_spot;
                    if spot.len() < self.inputs.factory.bikes_at_once(machine) {
                        let bike = BlockedBike {
                            bike: place,
                            machine,
                            next_step,
                        };
                        self.put_beside(bike, since);
                    }
                }
            }
        }
    }

    /// The blocked bike leaves its machine, without a place anywhere (D-075).
    fn put_beside(&mut self, bike: BlockedBike, since: u64) {
        let BlockedBike {
            bike: place,
            machine,
            next_step,
        } = bike;
        let area = &mut self.floor.areas[next_step];
        area.blocked.retain(|&other| other != place);
        area.beside.push(place);
        self.floor.machines[machine].exit_spot.push(place);
        self.floor.bikes[place].state = BikeState::OnTheWay {
            machine,
            next_step,
            leg: Leg::Beside { since },
        };
        self.one_is_off(machine);
        self.record(What::PutBeside(bike));
    }

    /// The bike is done and has got a place before its next step. Without carts it is there at once.
    /// With carts it waits for one on the exit spot of its machine. In both cases it is off the machine
    /// and the answer is `true`. `false`: the spot is full, so it stays on the machine.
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
        if self.floor.carts.is_empty() {
            self.floor.bikes[place].state = BikeState::WaitingFor { step: next_step };
        } else if this.exit_spot.len() < self.inputs.factory.bikes_at_once(machine) {
            this.exit_spot.push(place);
            let since = self.floor.now;
            self.floor.bikes[place].state = on_the_way(Leg::ExitSpot { since, cart: None });
        } else {
            self.floor.bikes[place].state = on_the_way(Leg::Machine);
            if !matches!(this.state, MachineState::Broken(_)) {
                this.state = MachineState::Blocked;
            }
            self.record(What::SpotTaken(bike));
            return false;
        }
        self.one_is_off(machine);
        true
    }

    /// One bike less on this machine. Only the last one makes it free: nothing goes in while another
    /// one is still on it. A broken machine stays broken.
    fn one_is_off(&mut self, machine: usize) {
        let this = &mut self.floor.machines[machine];
        this.bikes_on_it -= 1;
        if !matches!(this.state, MachineState::Broken(_)) {
            this.state = if this.bikes_on_it == 0 {
                MachineState::Free
            } else {
                MachineState::Blocked
            };
        }
    }

    /// Sends idle carts to the bikes that wait for one, as long as there are both.
    fn send_carts(&mut self) {
        self.look_for_room();
        while let Some(ride) = next_ride(&self.inputs.factory, &self.floor) {
            let others = who_rides_along(&self.floor, &ride);
            for bike in std::iter::once(ride.bike).chain(others.iter().copied()) {
                if let BikeState::OnTheWay {
                    leg: Leg::ExitSpot { cart, .. },
                    ..
                } = &mut self.floor.bikes[bike].state
                {
                    *cart = Some(ride.cart);
                }
                self.record(What::CartSent(Ride { bike, ..ride }));
            }
            let cart = &mut self.floor.carts[ride.cart];
            (cart.ride, cart.others) = (Some(ride), others);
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
                let others = std::mem::take(&mut self.floor.carts[cart].others);
                for bike in std::iter::once(ride.bike).chain(others) {
                    self.floor.bikes[bike].state = BikeState::WaitingFor {
                        step: ride.next_step,
                    };
                }
                self.floor.carts[cart] = Cart {
                    before_step: Some(ride.next_step),
                    ride: None,
                    others: Vec::new(),
                };
            }
        }
    }

    /// The cart takes the bike from the exit spot, with those that ride along. If others are waiting
    /// for the spot on the machine, also on a broken one, they move there.
    fn fetch(&mut self, ride: Ride) {
        let Ride { machine, .. } = ride;
        let bikes = &mut self.floor.bikes;
        self.floor.machines[machine].exit_spot.retain(|&bike| {
            let BikeState::OnTheWay { leg, .. } = &mut bikes[bike].state else {
                return true; // cannot happen: it stands there until a cart comes
            }; // one without a place (`Leg::Beside`) has no cart, so it stays
            let is_taken =
                matches!(leg, Leg::ExitSpot { cart: Some(cart), .. } if *cart == ride.cart);
            if is_taken {
                *leg = Leg::Cart(ride.cart);
            }
            !is_taken
        });
        // Mostly nobody is stuck on it, and this is quicker than looking at every bike.
        while let MachineState::Blocked | MachineState::Broken(_) =
            self.floor.machines[machine].state
            && self.floor.machines[machine].exit_spot.len()
                < self.inputs.factory.bikes_at_once(machine)
            && let Some(bike) = self.floor.waits_for_the_spot(machine)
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
            for worker in job.all_who_are_busy() {
                self.floor.worker_is_busy[worker] = false;
            }
            self.learn_from(&job);
            for (trio, ..) in job.bikes() {
                self.record(What::End(trio));
                ended.push(trio);
            }
            self.practise(&job);
        }
        // Several bikes may want the last place in the same minute: the one that arrived first
        // gets it, whichever job was started first.
        ended.sort_by_key(|trio| trio.bike);
        for trio in ended {
            let last = self.inputs.factory.last_step(trio.machine, trio.step);
            self.leave_machine(trio.bike, trio.machine, last);
        }
    }

    /// It is over, so everybody knows how long it took. A lesson says nothing about the speed of anybody.
    fn learn_from(&mut self, job: &RunningJob) {
        if self.inputs.learning.is_none() || job.learner.is_some() {
            return;
        }
        // Copies of this run may know something else: then `make_mut` makes inputs of its own.
        let inputs = Arc::make_mut(&mut self.inputs);
        let (factory, learning) = (&mut inputs.factory, &mut inputs.learning);
        let Trio { machine, step, .. } = job.trio;
        let finished = Finished {
            people: job.people().collect(),
            steps: (step..=factory.last_step(machine, step)).collect(),
            usual_minutes: job.usual_minutes,
            minutes: job.end - job.work_starts,
        };
        if let Some(learning) = learning {
            learning.learn_from(factory, &finished);
        }
    }

    /// It is over: a lesson more for whoever learned along, and a job more for each at it who once learned
    /// one of its steps here.
    fn practise(&mut self, job: &RunningJob) {
        let Some(rules) = self.inputs.factory.numbers.lessons.clone() else {
            return;
        };
        let Trio { machine, step, .. } = job.trio;
        let last = self.inputs.factory.last_step(machine, step);
        let still_counts = rules.lessons_needed..rules.most_practice();
        let mut did: Vec<(usize, usize)> = Vec::new();
        for person in job.people() {
            let practice = &self.floor.practice[person];
            let steps = (step..=last).filter(|&step| still_counts.contains(&practice[step]));
            did.extend(steps.map(|step| (person, step)));
        }
        if let Some(learner) = job.learner {
            did.push((learner, step));
            self.record(What::LessonOver {
                trio: job.trio,
                learner,
                lesson: self.floor.practice[learner][step] + 1,
            });
        }
        for (person, step) in did {
            let practice = &mut self.floor.practice[person][step];
            *practice += 1;
            let Some(speed) = rules.speed_after(*practice) else {
                continue; // not alone yet
            };
            let is_new = *practice == rules.lessons_needed;
            // Copies of this run may go on without it, as in `learn_from`.
            let inputs = Arc::make_mut(&mut self.inputs);
            let factory = &mut inputs.factory;
            match &mut inputs.learning {
                None => factory.take_as_known(person, step, speed),
                Some(learning) => {
                    learning.gets_faster(person, step, speed);
                    if is_new {
                        factory.take_as_known(person, step, 1.0); // average, as everybody at the start
                    }
                }
            }
        }
    }

    /// The bike sets off to the step after `step`. Without a place there, it stays and blocks the
    /// machine. Only a machine that still does that step or a later one, in another job, can't be
    /// blocked by it, or the factory could stand still for ever: then the bike is put aside there.
    fn leave_machine(&mut self, place: usize, machine: usize, step: usize) {
        let now = self.floor.now;
        let factory = &self.inputs.factory;
        let bike = &mut self.floor.bikes[place];
        let next = state_from(factory, &bike.order, step + 1, now);
        let BikeState::WaitingFor { step: next_step } = next else {
            bike.state = next; // finished
            let is_late = reputation::is_late(bike, now, factory.numbers.open_minutes);
            if is_late && reputation::is_due_this_week(&self.floor, &self.floor.bikes[place]) {
                self.floor.out_late_this_week += 1;
            }
            self.floor.unfinished.retain(|&other| other != place);
            self.one_is_off(machine);
            return;
        };
        let leaving = BlockedBike {
            bike: place,
            machine,
            next_step,
        };
        // Would it block a machine that itself has to empty that area?
        let is_put_aside = factory.does_one_from(machine, next_step);
        let can_get_away = self.can_get_away(machine);
        let area = &mut self.floor.areas[next_step];
        if (area.has_room() && can_get_away) || is_put_aside {
            area.taken += 1;
            self.set_off(leaving);
            return;
        }
        area.blocked.push(place);
        self.floor.bikes[place].state = BikeState::Blocked {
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
            let news = match self.floor.machines[place].state {
                MachineState::Broken(broken) if broken.is_over(self.floor.now) => {
                    let by_a_mechanic = repair_going_on(&self.floor, place);
                    by_a_mechanic.map_or(What::WorksAgain(place), |(it, _)| What::Repaired(it))
                }
                _ => continue,
            };
            let is_blocked = self.floor.machines[place].bikes_on_it > 0;
            self.floor.machines[place].state = if is_blocked {
                MachineState::Blocked
            } else {
                MachineState::Free
            };
            self.record(news);
        }
    }

    /// A mechanic whose shift ends in the middle of a repair goes home. The first one who may stay
    /// is a question instead: then this is called again after the answer.
    fn end_shifts_of_mechanics(&mut self) {
        let (now, closes) = (self.floor.now, self.inputs.closes);
        for place in 0..self.floor.machines.len() {
            let factory = &self.inputs.factory;
            let Some(repair) = cut_short(factory, &self.floor, place) else {
                continue;
            };
            let Repair {
                mechanic,
                minutes_left,
                ..
            } = repair;
            // After the last closing the run is over, and nobody is asked anything.
            if now < closes && may_stay(factory, &self.floor, mechanic, minutes_left) {
                self.help = Some(Help::Stay(repair));
                return;
            }
            self.end_shift(repair, false);
        }
    }

    fn end_shift(&mut self, repair: Repair, he_stays: bool) {
        end_shift(&mut self.floor, repair.machine, he_stays);
        self.record(if he_stays {
            What::Stays(repair)
        } else {
            What::Stopped(repair)
        });
    }

    /// Whoever was called in starts in the minute when he is there.
    fn begin_repairs_of_those_called_in(&mut self) {
        for place in 0..self.floor.machines.len() {
            if let Some((repair, at_work)) = repair_going_on(&self.floor, place)
                && at_work.until_done
                && at_work.since == self.floor.now
            {
                self.record(What::CameIn(repair));
            }
        }
    }

    /// Something has changed for the mechanics, or a machine breaks: whoever runs the factory may
    /// answer otherwise now.
    fn ask_again(&mut self) {
        self.look_at = 0;
        self.not_wanted.clear();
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
        if let MachineState::Broken(_) | MachineState::Moving { .. } | MachineState::Away =
            self.floor.machines[breakdown.machine].state
        {
            return; // it cannot break twice, nor while it is moved or not here
        }
        let broken = Broken {
            since: breakdown.minute,
            size: breakdown.size,
            part_arrives: breakdown.minute + breakdown.wait_for_part_minutes,
            not_before: 0,
            minutes_left: breakdown.hands_on_minutes,
            mechanic: None,
        };
        self.stop_machine(breakdown.machine, broken, What::Breakdown(breakdown));
    }

    /// Those of a what-if who go home now. Next morning `hear_who_is_ill` has them back.
    fn send_home(&mut self) {
        let now = self.floor.now;
        let all = self.inputs.surprises.goes_home.iter();
        let now_going: Vec<Person> = all
            .filter(|it| it.minute == now)
            .map(|it| it.person)
            .collect();
        for person in now_going {
            match person {
                Person::Worker(place) => self.floor.is_ill[place] = true,
                Person::Mechanic(place) => {
                    self.floor.mechanic_is_missing[place] = true;
                    for machine in 0..self.floor.machines.len() {
                        if let Some((repair, _)) = repair_going_on(&self.floor, machine)
                            && repair.mechanic == place
                        {
                            self.end_shift(repair, false);
                        }
                    }
                    self.ask_again();
                }
            }
            self.record(What::Absent(person));
        }
    }

    /// Those of a what-if that are down from now on.
    fn take_machines_down(&mut self) {
        let now = self.floor.now;
        let down = self.inputs.surprises.down.iter().copied();
        let down: Vec<Down> = down.filter(|it| it.from == now).collect();
        for this in down {
            let Down { machine, until, .. } = this;
            if let Some((repair, _)) = repair_going_on(&self.floor, machine) {
                self.end_shift(repair, false); // our mechanic has to wait until then
            }
            match &mut self.floor.machines[machine].state {
                MachineState::Moving { .. } | MachineState::Away => {}
                MachineState::Broken(broken) => {
                    broken.part_arrives = broken.part_arrives.max(until);
                    broken.not_before = broken.not_before.max(until);
                    self.record(What::Down(this));
                    self.ask_again();
                }
                _ => {
                    let broken = Broken {
                        since: now,
                        size: 0,
                        part_arrives: until,
                        not_before: until,
                        minutes_left: 0,
                        mechanic: None,
                    };
                    self.stop_machine(machine, broken, What::Down(this));
                }
            }
        }
    }

    /// It is broken from now on, and what it was doing stops.
    fn stop_machine(&mut self, place: usize, broken: Broken, news: What) {
        let machine = &mut self.floor.machines[place];
        let before = std::mem::replace(&mut machine.state, MachineState::Broken(broken));
        if let MachineState::Converting { conversion, .. } = before {
            machine.step = conversion.from;
        }
        self.record(news);
        if let MachineState::Converting { conversion, .. } = before {
            self.record(What::NotConverted(conversion));
        }
        self.ask_again();

        let is_here = |job: &RunningJob| job.trio.machine == place;
        if let Some(place) = self.running.iter().position(is_here) {
            let job = self.running.remove(place);
            self.pause(job);
        }
    }

    /// Stops a job whose machine broke. If the work had not started, because the colour was
    /// still being changed, the bike and the colour are as if the job had never begun. The bike is
    /// put aside before its step, even if no place is free there.
    ///
    /// Of several bikes each keeps the same share of what it needed itself, and goes its own way.
    fn pause(&mut self, job: RunningJob) {
        let factory = &self.inputs.factory;
        let has_begun = self.floor.now > job.work_starts;
        let machine = &mut self.floor.machines[job.trio.machine];
        if !has_begun {
            machine.colour = job.colour_before;
        }
        machine.bikes_on_it = 0;
        let all = job.end - job.work_starts;
        let learning = self.inputs.learning.as_ref();
        let worker = match learning {
            Some(_) => None,
            None => Some(job.slowest(factory).0),
        };
        let large = factory.large(job.trio.machine).map(|_| job.trio.machine);
        let lesson = rules_of_a_lesson(factory, job.learner);
        for (trio, before, minutes) in job.bikes() {
            // The bike that takes the longest needs all that is left.
            let left = (minutes * (job.end - self.floor.now)).div_ceil(all);
            let left = lesson.map_or(left, |rules| rules.without_a_learner(left));
            let left = learning.map_or(left, |learning| {
                learning.work_left(factory, trio.machine, job.people(), trio.step, left)
            });
            let bike = &mut self.floor.bikes[trio.bike];
            bike.state = if has_begun {
                BikeState::Paused {
                    step: trio.step,
                    minutes_left: left,
                    worker,
                    large,
                }
            } else {
                before
            };
            if bike.stands_in_area(factory) {
                self.floor.areas[trio.step].taken += 1;
            }
        }
        for worker in job.all_who_are_busy() {
            self.floor.worker_is_busy[worker] = false;
        }
        for (trio, ..) in job.bikes() {
            self.record(What::Pause(trio));
        }
    }

    fn record(&mut self, what: What) {
        let minute = self.floor.now;
        self.log.push(Event { minute, what });
    }

    fn record_all<Of>(&mut self, all: Vec<Of>, what: impl Fn(Of) -> What) {
        for one in all {
            self.record(what(one));
        }
    }
}

/// `None` if nobody learns along.
fn rules_of_a_lesson(factory: &Factory, learner: Option<usize>) -> Option<&LessonRules> {
    learner.and(factory.numbers.lessons.as_ref())
}

/// One of this step, as it is before anybody has used it.
fn machine(step: usize) -> Machine {
    let state = match step {
        NO_STEP => MachineState::Away,
        _ => MachineState::Free,
    };
    Machine {
        step,
        state,
        colour: None,
        exit_spot: Vec::new(),
        bikes_on_it: 0,
        until: 0,
    }
}

fn in_order_of_arrival(factory: &Factory, orders: Vec<Order>) -> Vec<Bike> {
    let mut bikes = Vec::new();
    for (number, order) in orders.into_iter().enumerate() {
        let state = state_from(factory, &order, 0, order.release);
        bikes.push(Bike {
            number,
            order,
            same_order_before: None,
            has_material_until: 0,
            state,
        });
    }
    // Orders of the same minute keep the order of the file.
    bikes.sort_by_key(|bike| bike.order.release);
    // `insert` gives back what it replaces: the last bike with the same order.
    let mut last = BTreeMap::new();
    let places = bikes.iter().enumerate();
    let before: Vec<Option<usize>> = places
        .map(|(place, bike)| last.insert(&bike.order, place))
        .collect();
    for (bike, before) in bikes.iter_mut().zip(before) {
        bike.same_order_before = before;
    }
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
    use crate::buying::Supply;
    use crate::carts::{CartNumbers, Carts};
    use crate::factory::{FactoryNumbers, Shift, Worker};
    use crate::facts::work_ahead;
    use crate::large::LargeNumbers;
    use crate::map::Drawing;
    use crate::reputation::{ReputationRules, ThisWeek};
    use crate::score::ScoreRules;
    use crate::seasons::USUAL;
    use crate::stock::{MaterialNumbers, StockNumbers};
    use crate::surprises;
    use crate::value::{Value, entries};

    fn usual_days(days: u64) -> Plan {
        Plan {
            days,
            days_with_orders: days,
            season: USUAL,
            illnesses: Vec::new(),
            seasons_of_weeks: None,
        }
    }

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
            let mut run =
                Simulation::new(factory, orders, percents, breakdowns, vec![], usual_days(1))
                    .unwrap();
            run.send_mechanic(Some(0)).unwrap();
            run.choose(Some(0)).unwrap();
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
    fn whoever_buys_sees_no_order_to_come() {
        // One material, and a bike needs 100 of it. A usual day is one bike, and the warehouse is filled
        // up for 4 days. The two runs only differ in how many bikes will be ordered on days 2 to 4.
        let morning_of_day_2 = |later: Vec<Order>| {
            let mut factory = factory(vec![0], vec![Some(10.0)], vec![None], 1);
            factory.numbers.stock = Some(StockNumbers {
                warehouse_cm3: 1000,
                express_percent_more: 30,
                materials: vec![MaterialNumbers {
                    step: 0,
                    colour: None,
                    needs: vec![100],
                    place: (1, 1),
                    used_on_a_usual_day: 100,
                    buy_for_days: 4,
                    normal_days: 3,
                    express_days: 1,
                }],
            });
            // Three bikes on day 1, and one more on the morning of day 2.
            let today = [0, 0, 0, MINUTES_PER_DAY].map(order).to_vec();
            let orders = [today, later].concat();
            let percents = vec![vec![100]; orders.len()];
            let mut run =
                Simulation::new(factory, orders, percents, vec![], vec![], usual_days(5)).unwrap();
            run.buy(Purchase::default()).unwrap(); // the warehouse is full
            for _ in 0..3 {
                run.choose(Some(0)).unwrap();
            }
            run // it stops on day 2 and asks how much to buy
        };
        // Everybody knows on which day the last orders come, so that is the same.
        let calm = morning_of_day_2(vec![order(3 * MINUTES_PER_DAY + 60)]);
        let five_a_day = (0..15).map(|n| order((1 + n / 5) * MINUTES_PER_DAY + 60));
        let busy = morning_of_day_2(five_a_day.collect());

        assert_eq!(calm.floor().now, MINUTES_PER_DAY);
        assert_eq!(calm.to_buy(), Some(0));
        assert_eq!(calm.log(), busy.log());
        let seen = |run: &Simulation| format!("{:?}", run.floor());
        assert_eq!(seen(&calm), seen(&busy));
        // What a learner gets to see: the bike of this morning needs one usual day.
        let factory = &calm.inputs.factory;
        let [express, normal] = Supply::both_ways(factory, calm.floor(), 0).unwrap();
        assert_eq!([express.there, express.needed], [1.0, 1.0]);
        assert_eq!([express.delivery_days, normal.delivery_days], [1.0, 3.0]);
    }

    #[test]
    fn a_bike_that_went_out_late_still_counts_for_its_week_and_not_for_the_next() {
        // One machine, 10 minutes a bike. The first is due after 5 minutes, so it goes out late.
        let mut factory = factory(vec![0], vec![Some(10.0)], vec![None], 1);
        factory.numbers.reputation = Some(ReputationRules {
            starts_at: 100.0,
            falls_if_all_are_late: 25.0,
            rises_if_none_is_late: 2.0,
            bikes_per_day: 2, // 10 in a usual week
        });
        let monday = 5 * MINUTES_PER_DAY;
        let due = |release, deadline| Order {
            deadline,
            ..order(release)
        };
        let orders = vec![due(0, 5), due(0, 100), due(monday, monday + 100)];
        let (percents, needs) = (vec![vec![100]; 3], vec![1.0; 3]);
        let mut run =
            Simulation::new(factory, orders, percents, vec![], needs, usual_days(10)).unwrap();
        let week = |run: &Simulation| {
            let floor = run.floor();
            let week = ThisWeek::count(&run.inputs.factory, floor, floor.equal_runs());
            [week.lost, week.late, week.open]
        };

        assert_eq!(week(&run), [0.0, 0.0, 0.2]); // two are due, none is late yet
        run.choose(Some(0)).unwrap();
        assert_eq!(run.floor().now, 10);
        assert_eq!(week(&run), [0.0, 0.1, 0.1]);
        run.choose(Some(0)).unwrap();
        // Monday: one late bike in a week of 10 took 25 / 10 points, and a new week begins.
        assert_eq!(run.floor().now, monday);
        assert_eq!(week(&run), [2.5, 0.0, 0.1]);
    }

    #[test]
    fn whoever_chooses_sees_the_room_and_which_bikes_are_blocked() {
        // Three machines for a job of 10 minutes, then one for a job of 100, with one place before
        // it. The last machine breaks at minute 15.
        let steps = vec![Some(10.0), Some(100.0)];
        let factory = factory(vec![0, 0, 0, 1], steps, vec![None, Some(1)], 5);
        let percents = vec![vec![100, 100]; 4];
        let orders = vec![order(0), order(0), order(0), order(0)];
        let mut run = Simulation::new(
            factory,
            orders,
            percents,
            vec![breakdown(15, 3)],
            vec![],
            usual_days(1),
        )
        .unwrap();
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
            run.choose(Some(0)).unwrap();
        }
        assert_eq!(run.floor().now, 10);
        assert_eq!(area(&run, 0), (None, 0, vec![]));
        assert_eq!(area(&run, 1), (Some(1), 1, vec![1, 2]));
        assert_eq!(run.floor().bikes[1].state, on_machine(1));
        assert_eq!(run.floor().bikes[2].state, on_machine(2));
        assert_eq!(run.floor().machines[2].state, MachineState::Blocked);
        assert!(run.trios().iter().all(|trio| [0, 3].contains(&trio.bike)));

        // Bike 0 starts on machine 3, so bike 1 gets the place and machine 1 is free again.
        run.choose(Some(0)).unwrap();
        assert_eq!(run.floor().now, 10);
        assert_eq!(area(&run, 1), (Some(1), 1, vec![2]));
        assert_eq!(run.floor().machines[1].state, MachineState::Free);

        // Bike 3 starts too. Then bike 0 is put aside because its machine broke: 2 on 1 place.
        run.choose(Some(0)).unwrap();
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
        let mut run =
            Simulation::new(factory, orders, percents, vec![], vec![], usual_days(1)).unwrap();

        // At minute 10 bike 0 is done, and bike 1 can be started on the same machine.
        run.choose(Some(0)).unwrap();
        let floor = run.floor();
        assert_eq!(floor.now, 10);
        assert!(run.trios().iter().all(|trio| trio.bike == 1));
        assert_eq!(floor.machines[0].state, MachineState::Free);
        assert_eq!(floor.machines[0].exit_spot, [0]);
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

    #[test]
    fn a_job_on_a_large_machine_counts_as_the_work_that_it_keeps_the_machine_from() {
        // One step of 10 minutes. The first machine does it for 4 bikes at once, like 4 ordinary ones.
        let mut numbers = factory(vec![0, 0], vec![Some(10.0)], vec![None], 2).numbers;
        numbers.large_machines = Some(vec![LargeNumbers {
            machine: 0,
            also: vec![],
            in_one_go: false,
            bikes: 4,
            people: 1,
            minutes: Some(10.0),
            paint_change_minutes: None,
        }]);
        let orders = vec![order(0), order(0), order(5)];
        let percents = vec![vec![100]; 3];
        let factory = Factory::new(numbers).unwrap();
        let mut run =
            Simulation::new(factory, orders, percents, vec![], vec![], usual_days(1)).unwrap();
        run.choose(Some(0)).unwrap(); // the first bike goes to the large machine
        run.choose(Some(0)).unwrap(); // the second one too, and nobody else is there: it starts

        // The third bike comes at minute 5 and brings 10 minutes. The large machine is busy for 5 more, and
        // in that time it could do 4 x 5 minutes of work. That it is only half full doesn't help.
        assert_eq!(
            (run.floor().now, run.floor().machines[0].bikes_on_it),
            (5, 2)
        );
        assert_eq!(work_ahead(&run.inputs.factory, run.floor()), [10.0 + 20.0]);
    }

    /// A run of three days with a job of 20 minutes, two machines and two workers, and what a what-if does
    /// to it.
    fn surprised(broken: Vec<Breakdown>, down: Vec<Down>, missing: &str) -> Simulation {
        let factory = factory(vec![0, 0], vec![Some(20.0)], vec![None], 2);
        let people = |names: &[&str]| {
            let all = names.iter().map(|name| (name.to_string(), Value::Nothing));
            Value::Entries(all.collect())
        };
        let file = entries! { "workers": people(&["Ana", "Ben"]), "mechanics": people(&["Max"]) };
        let missing = if missing.is_empty() {
            vec![]
        } else {
            vec![missing.to_string()]
        };
        let surprises = surprises::read(&file, &missing, 3).unwrap();
        let from_the_boss = FromTheBoss {
            surprises: Surprises { down, ..surprises },
            ..FromTheBoss::default()
        };
        let (orders, percents) = (vec![order(110), order(119)], vec![vec![100]; 2]);
        let plan = usual_days(3);
        Simulation::of_a_boss(
            factory,
            from_the_boss,
            orders,
            percents,
            broken,
            vec![],
            plan,
        )
        .unwrap()
    }

    fn minutes(run: &Simulation, is_it: impl Fn(&What) -> bool) -> Vec<u64> {
        let events = run.log().iter().filter(|event| is_it(&event.what));
        events.map(|event| event.minute).collect()
    }

    #[test]
    fn a_machine_that_goes_down_in_a_what_if_pauses_its_job_and_nobody_knew_it_before() {
        // The example of D-022: 20 minutes from minute 110 on, and at 120 the machine is down for an hour.
        let down = Down {
            machine: 0,
            from: 120,
            until: 180,
        };
        let mut both = [vec![], vec![down]].map(|down| surprised(vec![], down, ""));
        for run in &mut both {
            run.choose(Some(0)).unwrap();
        }
        let [calm, surprised] = &mut both;
        assert_eq!((calm.floor().now, surprised.floor().now), (119, 119));
        assert_eq!(calm.log(), surprised.log());
        assert_eq!(calm.all_that_is_known(), surprised.all_that_is_known());

        // Bike 1 is on the other machine until 139. Then somebody does the 10 minutes left of bike 0 there.
        surprised.play(&Rule::OldestFirst, None).unwrap();
        assert_eq!(
            minutes(surprised, |what| matches!(what, What::Pause(_))),
            [120]
        );
        assert_eq!(surprised.finish_minutes(), [Some(149), Some(139)]);
        let again = |what: &What| *what == What::WorksAgain(0);
        assert_eq!(minutes(surprised, again), [180]);
    }

    #[test]
    fn a_missing_mechanic_repairs_nothing_until_he_is_back() {
        let repaired = |missing| {
            let mut run = surprised(vec![breakdown(5, 0)], vec![], missing);
            run.play(&Rule::OldestFirst, None).unwrap();
            minutes(&run, |what| matches!(what, What::Repaired(_)))
        };
        let at_once = repaired("")[0];
        assert!(at_once < 480);
        // Ill on days 1 and 2: he begins on the morning of day 3.
        let morning = 2 * MINUTES_PER_DAY;
        assert_eq!(
            repaired("day 1: Max is ill for 2 days"),
            [morning + at_once - 5]
        );
        assert_eq!(repaired("day 1: Max leaves"), []);
        assert_eq!(repaired("day 1: Ana is ill"), [at_once]);
    }

    #[test]
    fn a_machine_that_is_broken_already_is_down_for_as_long_as_the_boss_says() {
        let down = Down {
            machine: 0,
            from: 6,
            until: 300,
        };
        // Max is at it when it happens. He has done one minute, and does the others after that.
        let mut run = surprised(vec![breakdown(5, 0)], vec![down], "");
        run.play(&Rule::OldestFirst, None).unwrap();
        assert_eq!(
            minutes(&run, |what| matches!(what, What::Sent { .. })),
            [5, 300]
        );
        let left = breakdown(5, 0).hands_on_minutes - 1;
        assert_eq!(
            minutes(&run, |what| matches!(what, What::Repaired(_))),
            [300 + left]
        );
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
            usual_work: vec![0.0; minutes.len()],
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

    fn order(release: u64) -> Order {
        Order {
            model: 0,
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
