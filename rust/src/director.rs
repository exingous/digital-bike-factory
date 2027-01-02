//! The director decides about machines and people (D-078): before the opening and every Monday morning.
//! It never sees or names a person. Who comes and who leaves, `hiring.rs` says.
//!
//! - **The questions**: for each step "one more machine", "one fewer" and "move one", for each step and shift
//!   "one more person", and for each shift "one fewer". People are hired for a step, but whoever leaves is the last one
//!   who came (`hiring.rs`), so there is no "one fewer for Weld". In a large factory "one" is a chunk of about
//!   5% of what is there.
//! - **Moving** is yes or no too: which machine of a step and to which square is worked out by the factory,
//!   from the ways on its map (`Relocation`). Always one machine, never a chunk.
//! - **Asking**: of all answers that can be done, the one with the highest number above "nothing" is carried
//!   out. Then everything is worked out anew, and it is asked again, until nothing wins.
//! - **Trying ideas first** (D-078): a director can have the factory play its ideas for a year in made-up
//!   futures, and then only takes one that earns clearly more than doing nothing there.
//! - **No rule says what is wise** (D-052): only what can't be done is not offered.
//!
//! Everything here works from the `Situation` alone, so it doesn't matter which factory fills it: the
//! simulator (`simulator/monday.rs`), a factory file before the opening (`director_opening.rs`), or later
//! the factory that thinks in weeks.

/// How much of what is there one answer changes, in a large factory.
const CHUNK: f64 = 0.05;
/// How many facts each question has.
pub const FACTS: usize = 21;
/// How many kinds of questions there are: each has weights of its own.
pub const KINDS: usize = 5;
/// Weeks of the typed curve that "later" looks at: half a year.
pub const LATER_WEEKS: u64 = 26;
/// How many ideas are tried, at most, of a director that has its own. Of trying every question, how many are
/// tried again after the first one was taken.
const BEST_FEW: usize = 5;
/// An idea is clearly better than nothing if it earns more by this many standard errors of the difference,
/// over the futures.
const CLEAR: f64 = 1.0;
/// So many ideas are carried out at most on one Monday after trying, so that it stays quick: less than a
/// second in the browser.
const MOST_AFTER_TRYING: usize = 10;

/// The factory as the director sees it. Minutes are of work at the usual speed, in a week.
#[derive(Clone, Debug)]
pub struct Situation {
    pub opening: bool,
    /// Free to spend, in cents. It can be below 0.
    pub money: i64,
    /// Wages and fixed costs of a week, in cents.
    pub costs_a_week: i64,
    /// What a minute of work leaves of the price of a bike after its material, in cents.
    pub earns_a_minute: f64,
    /// Share of the price of a bike that its material takes today.
    pub material_share: f64,
    /// Wages of today against those of the file: 1 is as there.
    pub wages: f64,
    /// 0 to 1, of the best.
    pub reputation: f64,
    /// Share of the bikes that were due lately and came late.
    pub late: f64,
    /// Places for machines in the hall, and how many of them are free.
    pub hall: usize,
    pub free: usize,
    /// How many times the orders of now are usual when somebody hired now would start.
    pub growth_at_hire: f64,
    /// The most that the typed curve asks in the next half year, against now.
    pub growth_later: f64,
    /// What a usual day brought on average over the Mondays of the last year, and the most, against now.
    pub mean_of_the_year: f64,
    pub most_of_the_year: f64,
    /// How many Mondays that is, at most 52. Only for the rule by hand: it says nothing about the end.
    pub weeks_seen: usize,
    pub weeks_until_hired: f64,
    /// `None`: nobody can be hired or let go here.
    pub hiring: Option<HiringCosts>,
    /// Is this a week in which the people are looked at (D-081)? Machines are looked at every week.
    pub looks_at_people: bool,
    /// How long until somebody can be hired, and let go, as a share of the whole patience: 0 is now.
    pub wait_to_hire: f64,
    pub wait_to_let_go: f64,
    pub steps: Vec<Step>,
    pub teams: Vec<Team>,
}

/// In cents, for one person.
#[derive(Clone, Copy, Debug)]
pub struct HiringCosts {
    pub to_hire: i64,
    pub to_leave: i64,
    pub a_week: i64,
}

#[derive(Clone, Debug, Default)]
pub struct Step {
    /// What the orders of now ask of it.
    pub work: f64,
    /// Work of the bikes that are ordered and not through it.
    pub waiting: f64,
    /// Usual orders when a machine bought now would be there, against now.
    pub growth_at_delivery: f64,
    pub weeks_until_there: f64,
    /// Machines that stand here (not on sale), and those bought and not there yet.
    pub machines: usize,
    pub coming: usize,
    pub minutes: f64,
    pub coming_minutes: f64,
    /// Of one more.
    pub one_minutes: f64,
    /// Of one machine, in cents. 0: none is offered.
    pub price: i64,
    pub sold_for: i64,
    /// The machine that could stand somewhere better. `None`: none can, or one of this step is on its way
    /// already.
    pub relocation: Option<Relocation>,
}

/// The one machine of a step whose place costs the most way, and the free square that saves the most.
#[derive(Clone, Debug, PartialEq)]
pub struct Relocation {
    /// Of the machine.
    pub name: String,
    /// Squares of the map: row and column, from 0.
    pub from: (usize, usize),
    pub to: (usize, usize),
    /// What a cart drives for one bike of it, there and here (`carts::ride_metres`).
    pub metres: (f64, f64),
    /// How long it stands still, in minutes of opening time, and as a share of a week.
    pub minutes: u64,
    pub of_a_week: f64,
}

impl Relocation {
    /// The share of the way that it saves.
    pub fn saves(&self) -> f64 {
        let (before, after) = self.metres;
        (before - after) / before.max(1e-9)
    }
}

#[derive(Clone, Debug, Default)]
pub struct Team {
    /// Which part of the work of a day falls in this shift.
    pub share: f64,
    /// Those who work here, and those who are hired and not there yet.
    pub people: usize,
    pub there: usize,
    /// For each step, what these people can do: see `share_out`.
    pub minutes: Vec<f64>,
    /// The same without those who are not there yet.
    pub there_minutes: Vec<f64>,
    /// Of one person, at speed 1.0.
    pub person_minutes: f64,
    /// Can somebody be let go without a step being left with nobody?
    pub can_lose: bool,
}

/// What each person can do, for each step. People know several steps: each splits the week between them
/// so that what is asked of every step is met as evenly as can be. `minutes[person][step]`: how much the
/// person could do in a week if only doing that step, 0 if not known.
pub fn share_out(minutes: &[Vec<f64>], work: &[f64]) -> Vec<f64> {
    // Start in proportion to the work, then again and again move time to the steps that are tight.
    let mut parts: Vec<Vec<f64>> = minutes
        .iter()
        .map(|one| {
            let known = one
                .iter()
                .zip(work)
                .map(|(&m, &w)| if m > 0.0 { w } else { 0.0 });
            known.collect()
        })
        .collect();
    let mut done = vec![0.0; work.len()];
    for _ in 0..30 {
        done = vec![0.0; work.len()];
        for (one, parts) in minutes.iter().zip(&mut parts) {
            let all: f64 = parts.iter().sum();
            for step in 0..work.len() {
                if all > 0.0 {
                    parts[step] /= all;
                    done[step] += one[step] * parts[step];
                }
            }
        }
        for parts in &mut parts {
            for step in 0..work.len() {
                parts[step] *= load(work[step], done[step]).sqrt();
            }
        }
    }
    done
}

/// How much of what can be done is asked for, at most 3 times.
pub fn load(work: f64, can: f64) -> f64 {
    if work <= 0.0 {
        0.0
    } else {
        (work / can.max(1e-9)).min(3.0)
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Ask {
    MoreMachines { step: usize },
    FewerMachines { step: usize },
    MorePeople { step: usize, shift: usize },
    FewerPeople { shift: usize },
    /// The machine of `Step::relocation` to its better square.
    Move { step: usize },
}

impl Ask {
    /// Its place among the kinds.
    fn kind(self) -> usize {
        match self {
            Ask::MoreMachines { .. } => 0,
            Ask::FewerMachines { .. } => 1,
            Ask::MorePeople { .. } => 2,
            Ask::FewerPeople { .. } => 3,
            Ask::Move { .. } => 4,
        }
    }

    /// How many machines or people one "yes" is: about 5% of what is there, and at least 1.
    pub fn how_many(self, s: &Situation) -> usize {
        let there = match self {
            Ask::MoreMachines { step } | Ask::FewerMachines { step } => {
                s.steps[step].machines + s.steps[step].coming
            }
            Ask::MorePeople { shift, .. } | Ask::FewerPeople { shift } => s.teams[shift].people,
            Ask::Move { .. } => return 1,
        };
        ((there as f64 * CHUNK).round() as usize).max(1)
    }

    /// What can be done now.
    pub fn all(s: &Situation) -> Vec<Ask> {
        let mut asks = Vec::new();
        for (step, one) in s.steps.iter().enumerate() {
            let n = Ask::MoreMachines { step }.how_many(s);
            if one.price > 0 {
                if s.money >= one.price * n as i64 && s.free >= n {
                    asks.push(Ask::MoreMachines { step });
                }
                // The last machine of a step stays.
                if one.machines > n {
                    asks.push(Ask::FewerMachines { step });
                }
            }
            // Not before the opening: there the squares are chosen when the machines are placed.
            if !s.opening && one.relocation.is_some() {
                asks.push(Ask::Move { step });
            }
        }
        let Some(hiring) = s.hiring.filter(|_| s.looks_at_people) else {
            return asks;
        };
        for (shift, team) in s.teams.iter().enumerate() {
            let more = Ask::MorePeople { step: 0, shift }.how_many(s);
            if s.wait_to_hire <= 0.0 && s.money >= hiring.to_hire * more as i64 {
                asks.extend((0..s.steps.len()).map(|step| Ask::MorePeople { step, shift }));
            }
            let fewer = Ask::FewerPeople { shift };
            if s.wait_to_let_go <= 0.0 && team.can_lose && team.there > fewer.how_many(s) {
                asks.push(fewer);
            }
        }
        asks
    }
}

fn machine_load(s: &Situation, step: usize, growth: f64, coming: bool) -> f64 {
    let one = &s.steps[step];
    let can = one.minutes + if coming { one.coming_minutes } else { 0.0 };
    load(one.work * growth, can)
}

fn people_load(s: &Situation, step: usize, shift: usize, growth: f64) -> f64 {
    let team = &s.teams[shift];
    load(s.steps[step].work * team.share * growth, team.minutes[step])
}

/// Of the people of all shifts.
fn all_people_load(s: &Situation, step: usize) -> f64 {
    let can: f64 = s.teams.iter().map(|team| team.minutes[step]).sum();
    load(s.steps[step].work, can)
}

fn busiest(s: &Situation) -> f64 {
    let steps = 0..s.steps.len();
    steps
        .map(|step| {
            let people = if s.hiring.is_some() {
                all_people_load(s, step)
            } else {
                0.0
            };
            machine_load(s, step, 1.0, true).max(people)
        })
        .fold(0.0, f64::max)
}

/// The work of this shift against all that its people can do.
fn team_load(s: &Situation, shift: usize, growth: f64, without: usize) -> f64 {
    let team = &s.teams[shift];
    let work: f64 = s.steps.iter().map(|one| one.work).sum();
    let can: f64 = team.minutes.iter().sum();
    load(
        work * team.share * growth,
        can - without as f64 * team.person_minutes,
    )
}

/// What the director knows about one question: shares only, never a name, a size, the date or how long the
/// run still lasts. Twice the factory with twice the orders and money gives the same numbers.
pub fn facts(s: &Situation, ask: Ask) -> [f64; FACTS] {
    let costs = s.costs_a_week.max(1) as f64;
    let money = s.money as f64;
    // What it costs to double (or what halving brings), against the money.
    let price = |cents: f64| (cents / money.max(costs)).clamp(0.0, 4.0);
    // Weeks until a fully used one has paid for itself, in years.
    let payback = |cents: i64, minutes: f64| {
        (cents as f64 / (s.earns_a_minute * minutes).max(1.0) / 52.0).clamp(0.0, 3.0)
    };
    let waiting = |work: f64, can: f64| load(work, can).min(4.0);
    let (now, then, later, there, queue, other, price_of, pays, weeks, mean, most);
    let (past_mean, past_most) = (s.mean_of_the_year, s.most_of_the_year);
    match ask {
        Ask::MoreMachines { step } | Ask::FewerMachines { step } | Ask::Move { step } => {
            let one = &s.steps[step];
            now = machine_load(s, step, 1.0, true);
            then = machine_load(s, step, one.growth_at_delivery, true);
            later = machine_load(s, step, s.growth_later, true);
            mean = machine_load(s, step, past_mean, true);
            most = machine_load(s, step, past_most, true);
            there = machine_load(s, step, 1.0, false);
            queue = waiting(one.waiting, one.minutes + one.coming_minutes);
            other = if s.hiring.is_some() {
                all_people_load(s, step)
            } else {
                0.0
            };
            let more = matches!(ask, Ask::MoreMachines { .. });
            let each = if more { one.price } else { one.sold_for };
            (price_of, pays, weeks) = match (ask, &one.relocation) {
                // Nothing is paid: the share of the way that is saved, and how long it stands still.
                (Ask::Move { .. }, it) => {
                    let saves = it.as_ref().map_or(0.0, Relocation::saves);
                    let stands = it.as_ref().map_or(0.0, |it| it.of_a_week);
                    (saves, 0.0, stands)
                }
                _ => (
                    price((each * (one.machines + one.coming) as i64) as f64),
                    payback(each, one.one_minutes),
                    if more {
                        one.weeks_until_there / 13.0
                    } else {
                        0.0
                    },
                ),
            };
        }
        Ask::MorePeople { step, shift } => {
            let team = &s.teams[shift];
            let one = &s.steps[step];
            let hiring = s.hiring.unwrap_or(HiringCosts {
                to_hire: 0,
                to_leave: 0,
                a_week: 0,
            });
            now = people_load(s, step, shift, 1.0);
            then = people_load(s, step, shift, s.growth_at_hire);
            later = people_load(s, step, shift, s.growth_later);
            mean = people_load(s, step, shift, past_mean);
            most = people_load(s, step, shift, past_most);
            there = load(one.work * team.share, team.there_minutes[step]);
            queue = waiting(one.waiting * team.share, team.minutes[step]);
            other = machine_load(s, step, 1.0, true);
            price_of = price((hiring.to_hire * team.people as i64) as f64);
            pays = payback(hiring.a_week, team.person_minutes);
            weeks = s.weeks_until_hired / 13.0;
        }
        Ask::FewerPeople { shift } => {
            let team = &s.teams[shift];
            let waiting_work: f64 = s.steps.iter().map(|one| one.waiting).sum();
            let hiring = s.hiring.unwrap_or(HiringCosts {
                to_hire: 0,
                to_leave: 0,
                a_week: 0,
            });
            now = team_load(s, shift, 1.0, 0);
            then = team_load(s, shift, s.growth_at_hire, 0);
            later = team_load(s, shift, s.growth_later, 0);
            mean = team_load(s, shift, past_mean, 0);
            most = team_load(s, shift, past_most, 0);
            let can: f64 = team.there_minutes.iter().sum();
            let work: f64 = s.steps.iter().map(|one| one.work).sum();
            there = load(work * team.share, can);
            queue = waiting(waiting_work * team.share, team.minutes.iter().sum());
            other = (0..s.steps.len())
                .map(|step| machine_load(s, step, 1.0, true))
                .fold(0.0, f64::max);
            price_of = price((hiring.to_leave * team.people as i64) as f64);
            pays = payback(hiring.a_week, team.person_minutes);
            weeks = 0.0;
        }
    }
    let taken: usize = s.steps.iter().map(|one| one.machines + one.coming).sum();
    [
        1.0,
        now,
        then,
        later,
        there,
        queue / 4.0,
        other,
        busiest(s),
        (money / costs / 26.0).clamp(-1.0, 2.0),
        price_of,
        pays,
        weeks,
        1.0 - s.reputation,
        s.late,
        taken as f64 / s.hall.max(1) as f64,
        if s.opening { 1.0 } else { 0.0 },
        mean,
        most,
        s.material_share,
        s.wages - 1.0,
        // What a hire is bound by: the letting go. Everything else: the hiring. Each kind of question has
        // weights of its own, so one place serves both.
        match ask {
            Ask::MorePeople { .. } => s.wait_to_let_go,
            _ => s.wait_to_hire,
        },
    ]
}

/// Who answers. A number above 0 says yes, and the highest wins.
#[derive(Clone, Debug)]
pub enum Director {
    /// Facts times weights, one list for each kind of question. All 0: nobody has learned anything, so
    /// nothing is done. Learning them is E24-S06.
    Weights(Box<[[f64; FACTS]; KINDS]>),
    /// A sensible boss by hand, as the opponent.
    Rule(HandRule),
    /// Tries ideas in made-up futures before it acts (`World::try_out`): the best few of the director
    /// inside, or, of none, every question. That last one is trying each purchase (D-059).
    Try(Option<Box<Director>>),
}

/// The few numbers of the rule by hand, tuned on 8 factories that no comparison uses (tuning runs 1001 to
/// 1008, one year each). Machines pay back fast here, so it buys long before a step is full: a queue forms
/// at 60% of what the machines could do, with breakdowns and changes of colour.
#[derive(Clone, Copy, Debug)]
pub struct HandRule {
    /// Buy a machine when a step would be asked more than this share of what it can do when it arrives.
    pub buy_above: f64,
    /// Sell one when the step would have been asked less than this without it, also at the most of the year.
    pub sell_below: f64,
    /// Hire when the people of a step in a shift would be asked more than this when the new one starts.
    pub hire_above: f64,
    /// Let one go when the shift would have been asked less than this without that one, also at the most of
    /// the year.
    pub fire_below: f64,
    /// Spend nothing that would leave less than so many weeks of wages and fixed costs.
    pub weeks_kept: f64,
    /// Sell and let go nothing before it has seen so many weeks: a season that is quiet now comes back.
    pub weeks_to_shrink: usize,
    /// Move a machine when that saves more than this share of its way, and its step is not full. Never: from
    /// 0 to 0.5, no number earned clearly more on the 8 tuning factories (a week, against never: at 0.15
    /// -319 ± 479, at 0.3 +195 ± 314).
    pub move_above: f64,
}

impl Default for HandRule {
    fn default() -> HandRule {
        HandRule {
            buy_above: 0.6,
            sell_below: 0.3,
            hire_above: 1.1,
            fire_below: 0.7,
            weeks_kept: 2.0,
            weeks_to_shrink: 39,
            move_above: f64::INFINITY,
        }
    }
}

impl HandRule {
    /// It reckons with what a usual day brought on average over the last year, not with the season of now,
    /// and grows with the curve that the boss typed.
    fn value(&self, s: &Situation, ask: Ask) -> f64 {
        let n = ask.how_many(s) as i64;
        let keeps = |cost: i64| {
            (s.money - cost) as f64 >= self.weeks_kept * s.costs_a_week as f64 || cost == 0
        };
        let has_seen = s.opening || s.weeks_seen >= self.weeks_to_shrink;
        // What it may still have to do: the most of the last year, or more if the curve says so.
        let most = s.most_of_the_year * s.growth_later.max(1.0);
        match ask {
            Ask::Move { step } => {
                // While it stands still the others have to do its work: not where they can't.
                let full = machine_load(s, step, 1.0, true) >= 1.0;
                let moving = s.steps[step].relocation.as_ref().filter(|_| !full);
                moving.map_or(0.0, |it| it.saves() - self.move_above)
            }
            Ask::MoreMachines { step } => {
                let one = &s.steps[step];
                if !keeps(one.price * n) {
                    return 0.0;
                }
                let growth = s.mean_of_the_year * one.growth_at_delivery;
                machine_load(s, step, growth, true) - self.buy_above
            }
            Ask::FewerMachines { step } => {
                let one = &s.steps[step];
                if !has_seen {
                    return 0.0;
                }
                let can = one.minutes + one.coming_minutes - n as f64 * one.one_minutes;
                self.sell_below - load(one.work * most, can)
            }
            Ask::MorePeople { step, shift } => {
                let hiring = s.hiring.map_or(0, |it| it.to_hire);
                if !keeps(hiring * n) {
                    return 0.0;
                }
                let growth = s.mean_of_the_year * s.growth_at_hire;
                people_load(s, step, shift, growth) - self.hire_above
            }
            Ask::FewerPeople { shift } => {
                let tight = (0..s.steps.len())
                    .any(|step| people_load(s, step, shift, most) > self.hire_above);
                if tight || !has_seen {
                    return 0.0;
                }
                self.fire_below - team_load(s, shift, most, n as usize)
            }
        }
    }
}

impl Director {
    fn value(&self, s: &Situation, ask: Ask) -> f64 {
        match self {
            Director::Weights(weights) => {
                let pairs = weights[ask.kind()].iter().zip(facts(s, ask));
                pairs.map(|(weight, fact)| weight * fact).sum()
            }
            Director::Rule(rule) => rule.value(s, ask),
            Director::Try(own) => own.as_ref().map_or(0.0, |it| it.value(s, ask)),
        }
    }
}

/// The director of this name: the rule by hand, or one that nobody has taught anything yet. With "+try"
/// behind it, it tries its ideas first.
pub fn called(name: &str) -> Result<Director, String> {
    if let Some(own) = name.strip_suffix("+try") {
        return Ok(Director::Try(Some(Box::new(called(own)?))));
    }
    match name {
        "rule" => Ok(Director::Rule(HandRule::default())),
        "try" => Ok(Director::Try(None)),
        "untrained" => Ok(Director::Weights(Box::new([[0.0; FACTS]; KINDS]))),
        _ => Err(format!(
            "there is no director '{name}' (known: rule, try, untrained)"
        )),
    }
}

/// A factory that a director can be asked about.
pub trait World {
    fn situation(&mut self) -> Situation;

    /// Does it, or says why it can't be done. What it costs, in cents: below 0 if it brings money.
    fn carry_out(&mut self, ask: Ask, how_many: usize) -> Result<i64, String>;

    /// Plays each of these ideas, and doing nothing, in the same made-up futures: how much more in a week
    /// each one earns than nothing, in cents, in each future. `None` for a factory that can't try.
    fn try_out(&mut self, _ideas: &[(Ask, usize)]) -> Option<Vec<Vec<f64>>> {
        None
    }
}

/// One idea that was tried out, and what it would earn more in a week than doing nothing, in cents.
#[derive(Clone, Copy, Debug)]
pub struct Idea {
    pub ask: Ask,
    pub how_many: usize,
    /// The average over the futures.
    pub more: f64,
    /// Its standard error: how far the futures disagree about it.
    pub error: f64,
}

impl Idea {
    fn of(ask: Ask, how_many: usize, in_each_future: &[f64]) -> Idea {
        let n = in_each_future.len().max(1) as f64;
        let more = in_each_future.iter().sum::<f64>() / n;
        let apart = in_each_future.iter().map(|it| it - more);
        let squares: f64 = apart.map(|it| it * it).sum();
        let error = (squares / (n - 1.0).max(1.0) / n).sqrt();
        Idea {
            ask,
            how_many,
            more,
            error,
        }
    }

    /// Is it clearly better than doing nothing?
    pub fn is_clear(&self) -> bool {
        self.more > CLEAR * self.error
    }
}

/// One thing that the director decided.
#[derive(Clone, Debug)]
pub struct Decision {
    /// The morning.
    pub minute: u64,
    pub ask: Ask,
    pub how_many: usize,
    /// In cents: below 0 if it brings money.
    pub cost: i64,
    pub facts: [f64; FACTS],
    /// Of `Ask::Move`: which machine, from where to where.
    pub relocation: Option<Relocation>,
}

/// What a director decided on one Monday, and the ideas that it tried before the first decision, the best
/// one first. None if it doesn't try.
pub struct Asked {
    pub decisions: Vec<Decision>,
    pub ideas: Vec<Idea>,
}

/// Asks until nothing wins, at most `rounds` times: the guard against endless buying and selling.
pub fn ask(director: &Director, world: &mut impl World, minute: u64, rounds: usize) -> Asked {
    let mut asked = Asked {
        decisions: Vec::new(),
        ideas: Vec::new(),
    };
    let mut refused = Vec::new();
    // Of trying every question: after the first round only the best few of it are tried again.
    let mut worth_a_look: Option<Vec<Ask>> = None;
    for round in 0..rounds {
        let s = world.situation();
        let mut answers: Vec<(f64, Ask)> = Ask::all(&s)
            .into_iter()
            .filter(|ask| !refused.contains(ask))
            .map(|ask| (director.value(&s, ask), ask))
            .collect();
        // The highest first, and of the same number the first question.
        answers.sort_by(|one, other| other.0.total_cmp(&one.0));

        let mut best = None;
        let mut tries = false;
        if let Director::Try(own) = director {
            match own {
                // Its ideas are what it would say yes to.
                Some(_) => {
                    answers.retain(|&(value, _)| value > 0.0);
                    answers.truncate(BEST_FEW);
                }
                None => {
                    if let Some(few) = &worth_a_look {
                        answers.retain(|(_, ask)| few.contains(ask));
                    }
                }
            }
            let ideas: Vec<(Ask, usize)> = answers
                .iter()
                .map(|&(_, ask)| (ask, ask.how_many(&s)))
                .collect();
            if let Some(gains) = world.try_out(&ideas) {
                tries = true;
                let mut tried: Vec<Idea> = ideas
                    .iter()
                    .zip(gains)
                    .map(|(&(ask, how_many), gains)| Idea::of(ask, how_many, &gains))
                    .collect();
                tried.sort_by(|one, other| other.more.total_cmp(&one.more));
                best = tried.iter().find(|it| it.is_clear()).map(|it| it.ask);
                if own.is_none() && worth_a_look.is_none() {
                    let clear = tried.iter().filter(|it| it.is_clear());
                    worth_a_look = Some(clear.take(BEST_FEW).map(|it| it.ask).collect());
                }
                if round == 0 {
                    asked.ideas = tried;
                }
            }
        }
        // Without trying, or where nothing can be tried (before the opening): what it says.
        if !tries {
            let yes = answers.iter().find(|(value, _)| *value > 0.0);
            best = yes.map(|&(_, ask)| ask);
        }
        let Some(ask) = best else {
            break;
        };
        let how_many = ask.how_many(&s);
        match world.carry_out(ask, how_many) {
            Ok(cost) => asked.decisions.push(Decision {
                minute,
                ask,
                how_many,
                cost,
                facts: facts(&s, ask),
                relocation: match ask {
                    Ask::Move { step } => s.steps[step].relocation.clone(),
                    _ => None,
                },
            }),
            Err(_) => refused.push(ask),
        }
        if tries && asked.decisions.len() == MOST_AFTER_TRYING {
            break;
        }
    }
    asked
}

#[cfg(test)]
mod tests {
    use super::*;

    /// Ten times the same step, `of` times as large.
    fn factory(of: usize) -> Situation {
        let n = of as f64;
        let step = Step {
            work: 4000.0 * n,
            waiting: 900.0 * n,
            growth_at_delivery: 1.2,
            weeks_until_there: 8.0,
            machines: 20 * of,
            coming: 0,
            minutes: 3600.0 * n,
            coming_minutes: 0.0,
            one_minutes: 180.0,
            price: 4_000_000,
            sold_for: 1_600_000,
            relocation: Some(Relocation {
                name: "Saw".into(),
                from: (1, 1),
                to: (2, 2),
                metres: (60.0, 30.0),
                minutes: 480,
                of_a_week: 0.1,
            }),
        };
        let team = Team {
            share: 0.5,
            people: 100 * of,
            there: 100 * of,
            minutes: vec![2100.0 * n; 10],
            there_minutes: vec![2100.0 * n; 10],
            person_minutes: 2400.0,
            can_lose: true,
        };
        Situation {
            opening: false,
            money: 100_000_000 * of as i64,
            costs_a_week: 5_000_000 * of as i64,
            earns_a_minute: 50.0,
            material_share: 0.7,
            wages: 1.0,
            looks_at_people: true,
            wait_to_hire: 0.0,
            wait_to_let_go: 0.0,
            reputation: 0.9,
            late: 0.1,
            hall: 400 * of,
            free: 200 * of,
            growth_at_hire: 1.1,
            growth_later: 1.3,
            mean_of_the_year: 1.1,
            most_of_the_year: 1.4,
            weeks_seen: 52,
            weeks_until_hired: 6.0,
            hiring: Some(HiringCosts {
                to_hire: 470_000,
                to_leave: 480_000,
                a_week: 120_000,
            }),
            steps: vec![step; 10],
            teams: vec![team; 2],
        }
    }

    #[test]
    fn a_factory_twice_as_large_gives_the_same_facts() {
        let (small, large) = (factory(1), factory(2));
        for ask in Ask::all(&small) {
            assert_eq!(facts(&small, ask), facts(&large, ask), "{ask:?}");
        }
    }

    #[test]
    fn nothing_learned_decides_nothing() {
        let nothing = Director::Weights(Box::new([[0.0; FACTS]; KINDS]));
        let s = factory(1);
        assert!(!Ask::all(&s).is_empty());
        assert!(
            Ask::all(&s)
                .iter()
                .all(|&ask| nothing.value(&s, ask) <= 0.0)
        );
    }

    /// Two of its ideas are worth something in four futures: one earns 1000 on average, but the futures
    /// disagree by thousands, the other 100 in every one of them.
    struct TwoIdeas(Vec<Ask>);

    impl World for TwoIdeas {
        fn situation(&mut self) -> Situation {
            factory(1)
        }

        fn carry_out(&mut self, ask: Ask, _how_many: usize) -> Result<i64, String> {
            self.0.push(ask);
            Ok(0)
        }

        fn try_out(&mut self, ideas: &[(Ask, usize)]) -> Option<Vec<Vec<f64>>> {
            let gains = ideas.iter().map(|&(ask, _)| match ask {
                Ask::MoreMachines { step: 0 } => vec![4000.0, -3000.0, 4000.0, -1000.0],
                Ask::MoreMachines { step: 1 } => vec![90.0, 110.0, 100.0, 100.0],
                _ => vec![0.0; 4],
            });
            Some(gains.collect())
        }
    }

    #[test]
    fn an_idea_is_taken_only_if_it_is_clearly_better_than_nothing() {
        let mut world = TwoIdeas(Vec::new());
        let asked = ask(&Director::Try(None), &mut world, 0, 1);
        // 1000 is more, but its standard error is about 1800: not clear. That of 100 is about 4.
        assert_eq!(world.0, [Ask::MoreMachines { step: 1 }]);
        assert_eq!(asked.ideas[0].ask, Ask::MoreMachines { step: 0 });
        assert!(!asked.ideas[0].is_clear());
    }

    #[test]
    fn people_who_know_several_steps_go_where_the_work_is() {
        // One knows step 0 only, one knows both, and step 1 asks as much: the second one does step 1.
        let done = share_out(&[vec![100.0, 0.0], vec![100.0, 100.0]], &[100.0, 100.0]);
        assert!(
            (done[0] - 100.0).abs() < 5.0 && (done[1] - 100.0).abs() < 5.0,
            "{done:?}"
        );
    }
}
