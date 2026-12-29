//! Why did the network start this job, and not another one (E06-S05)? Measured, not guessed: one thing
//! about the chosen job after the other is made as it is with each other job, and the network gives its
//! scores again. The more the score falls, the more this thing mattered. If the network would then
//! choose something else, it decided.
//!
//! "Another one" is one that needs the same person, the same bike or the same machine: a rival. Most jobs of a
//! choice are none. They start in the same minute too, right before or after this one, so choosing this one
//! first says little about them.
//!
//! Nothing of this is kept while a week plays: the run is played again up to the choice (`look_for`).
//! What goes through the network for each job that is shown is in why/drawn.rs.

mod drawn;

pub use drawn::{Drawing, Line};

use crate::choices::{Jobs, Trio};
use crate::factory::Factory;
use crate::facts::Moment;
use crate::facts::things::{Known, THINGS, Thing};
use crate::floor::Floor;
use crate::network::{JobsRead, Network, Units};
use crate::rules::Rule;
use crate::simulator::Simulation;

/// The highest scores that are shown.
const SHOWN: usize = 5;

/// A possible job, with 0 points for the worst one of this choice and 100 for the chosen one. The numbers
/// of the network itself mean nothing to anybody: only which is higher counts.
#[derive(Clone, Copy)]
pub struct Possible {
    pub trio: Trio,
    pub points: f64,
}

/// How much one thing mattered.
pub struct Mattered {
    pub thing: &'static str,
    /// It decided: as it is with most of the rivals, one of them would have won.
    pub decided: bool,
    /// Its number for the chosen job, and the usual one of those where it makes the chosen one better.
    pub here: f64,
    pub others: f64,
}

pub struct Why {
    /// How many jobs could start, and how many of them were rivals.
    pub options: usize,
    pub rivals: usize,
    /// Rivals with a higher score that the network wants to start later (D-052).
    pub put_off: usize,
    /// The chosen one first, then its best rivals.
    pub best: Vec<Possible>,
    /// The network with the signals of each of those, in the same order.
    pub drawings: Vec<Drawing>,
    /// The one of all these that the expert rule likes best. `None`: it would have let everybody wait.
    pub expert: Option<Possible>,
    /// What spoke for the job, the most important one first. Empty without a rival.
    pub mattered: Vec<Mattered>,
    /// Neither of the first two decided alone, but both together did.
    pub two_decided: bool,
}

/// Plays on until the job that this machine started in this minute is the next choice, and gives its
/// place in `Simulation::jobs`. `None`: it started none then. `rule` has to be the one that played.
pub fn look_for(
    run: &mut Simulation,
    rule: &Rule,
    minute: u64,
    machine: usize,
) -> Result<Option<usize>, String> {
    while run.floor().now <= minute && !run.is_over() {
        if run.floor().now == minute
            && let Some(jobs) = run.jobs()
        {
            let (factory, floor) = (run.factory(), run.floor());
            let place = if run.may_wait() {
                rule.job_or_wait(factory, floor, jobs)
            } else {
                Some(rule.choose_job(factory, floor, jobs))
            };
            if let Some(place) = place.filter(|&place| jobs.trios[place].machine == machine) {
                return Ok(Some(place));
            }
        }
        play_one(run, rule)?;
    }
    Ok(None)
}

/// Plays on to this minute, but only so many choices. Then a page can do something else in between.
/// Says whether it is there.
pub fn play_to(
    run: &mut Simulation,
    rule: &Rule,
    minute: u64,
    choices: usize,
) -> Result<bool, String> {
    for _ in 0..choices {
        if run.floor().now >= minute || run.is_over() {
            return Ok(true);
        }
        play_one(run, rule)?;
    }
    Ok(false)
}

fn play_one(run: &mut Simulation, rule: &Rule) -> Result<(), String> {
    let made: usize = run.choices_made().iter().sum();
    run.play(rule, Some(made + 1))
}

/// Why the network chose the job at this place. `run` stands before the choice.
pub fn why(network: &Network, expert: &Rule, run: &Simulation, chosen: usize) -> Option<Why> {
    let (factory, floor, jobs) = (run.factory(), run.floor(), run.jobs()?);
    let choice = Choice::new(network, factory, floor, jobs, chosen);
    let all = choice.with_rivals();
    // `bikes` is only for a network.
    let these = Jobs {
        trios: all.iter().map(|&place| choice.trios[place]).collect(),
        bikes: Vec::new(),
    };
    let expert = if run.may_wait() {
        expert.job_or_wait(factory, floor, &these)
    } else {
        Some(expert.choose_job(factory, floor, &these))
    };
    let (mattered, two_decided) = choice.what_mattered();
    Some(Why {
        options: jobs.trios.len(),
        rivals: all.len() - 1,
        put_off: choice.put_off.len(),
        best: choice
            .best()
            .iter()
            .map(|&place| choice.option(place))
            .collect(),
        drawings: choice
            .best()
            .iter()
            .map(|&place| choice.drawing(place))
            .collect(),
        expert: expert.map(|place| choice.option(all[place])),
        mattered,
        two_decided,
    })
}

/// One choice of the network. Here a place is one in the order in which it reads the jobs.
struct Choice<'a> {
    network: &'a Network,
    trios: Vec<Trio>,
    known: Vec<Known>,
    read: JobsRead,
    scores: Vec<f32>,
    chosen: usize,
    rivals: Vec<usize>,
    /// Those that it wants to start later: only they have a higher score. They are not in `rivals`.
    put_off: Vec<usize>,
}

impl Choice<'_> {
    fn new<'a>(
        network: &'a Network,
        factory: &Factory,
        floor: &Floor,
        jobs: &Jobs,
        chosen: usize,
    ) -> Choice<'a> {
        let moment = Moment::of_jobs(factory, floor, &jobs.trios);
        let (order, read) = network.read_jobs(factory, floor, &moment, jobs);
        let trios: Vec<Trio> = order.iter().map(|&place| jobs.trios[place]).collect();
        let scores = network.scores_read(&read);
        let chosen = place_in(&order, chosen);
        let this = trios[chosen];
        let is_rival = |&place: &usize| {
            let Trio {
                worker,
                bike,
                machine,
                ..
            } = trios[place];
            place != chosen
                && (worker == this.worker || bike == this.bike || machine == this.machine)
        };
        let (rivals, put_off) = (0..trios.len())
            .filter(is_rival)
            .partition(|&place| scores[place] <= scores[chosen]);
        Choice {
            network,
            known: network.known_of(factory, floor, &trios),
            rivals,
            put_off,
            trios,
            read,
            scores,
            chosen,
        }
    }

    fn with_rivals(&self) -> Vec<usize> {
        let mut all = [&[self.chosen], &self.rivals[..], &self.put_off].concat();
        all.sort_unstable(); // the first one of equal ones wins
        all
    }

    fn option(&self, place: usize) -> Possible {
        let highest = f64::from(self.scores[self.chosen]);
        let lowest = self.scores.iter().copied().fold(f32::INFINITY, f32::min);
        let all = highest - f64::from(lowest);
        let above = f64::from(self.scores[place]) - f64::from(lowest);
        Possible {
            trio: self.trios[place],
            // One that is better later has more than the chosen one.
            points: if all > 0.0 {
                (100.0 * above / all).min(100.0)
            } else {
                100.0
            },
        }
    }

    /// The places of the jobs that are shown: the chosen one, then its best rivals.
    fn best(&self) -> Vec<usize> {
        let mut rivals = self.rivals.clone();
        // Of equal ones, those that the network reads first stay first.
        rivals.sort_by(|&one, &other| self.scores[other].total_cmp(&self.scores[one]));
        let places = std::iter::once(self.chosen).chain(rivals);
        places.take(SHOWN).collect()
    }

    fn drawing(&self, place: usize) -> Drawing {
        let signals = self.network.signals(&self.read, place, &self.known[place]);
        Drawing::new(&signals)
    }

    /// What spoke for the job, and whether the first two of it only decided together.
    fn what_mattered(&self) -> (Vec<Mattered>, bool) {
        let this = &self.known[self.chosen];
        let mut all: Vec<(Thing, f64, Mattered)> = Vec::new();
        for (thing, name) in THINGS {
            let tried = self.try_with(&[thing]);
            let falls = tried.iter().map(|one| one.falls).sum::<f64>() / tried.len().max(1) as f64;
            if falls <= 0.0 {
                continue; // it made no difference, or spoke against the job
            }
            let worse = tried.iter().filter(|one| one.falls > 0.0);
            let theirs = worse.map(|one| self.known[one.rival].number(thing));
            let mattered = Mattered {
                thing: name,
                decided: mostly_lost(&tried),
                here: this.number(thing),
                others: middle(theirs.collect()),
            };
            all.push((thing, falls, mattered));
        }
        all.sort_by(|(_, one, _), (_, other, _)| other.total_cmp(one));
        let two_decided = match &all[..] {
            [(first, _, one), (second, _, other), ..] => {
                !one.decided && !other.decided && mostly_lost(&self.try_with(&[*first, *second]))
            }
            _ => false,
        };
        let mattered = all.into_iter().map(|(_, _, mattered)| mattered);
        (mattered.collect(), two_decided)
    }

    /// The chosen job with these things as they are with each rival.
    fn try_with(&self, things: &[Thing]) -> Vec<Tried> {
        let this = &self.known[self.chosen];
        // Many jobs are alike in one thing: the network is asked only once for each number.
        let mut asked: Vec<(Units, f64, bool)> = Vec::new();
        let one = |&rival: &usize| {
            let theirs = &self.known[rival];
            let change = |known: Known, &thing: &Thing| known.with(thing, theirs);
            let new = things.iter().fold(*this, change);
            let units = self.network.units_of(&new);
            let place = asked.iter().position(|(known, ..)| *known == units);
            let place = place.unwrap_or_else(|| {
                let scores = self.network.scores_with(&self.read, self.chosen, units);
                let score = scores[self.chosen];
                let falls = f64::from(self.scores[self.chosen]) - f64::from(score);
                let is_best = self.rivals.iter().all(|&rival| scores[rival] < score);
                let is_lost = falls > 0.0 && !is_best;
                asked.push((units, falls, is_lost));
                asked.len() - 1
            });
            let (_, falls, is_lost) = asked[place];
            Tried {
                rival,
                falls,
                is_lost,
            }
        };
        self.rivals.iter().map(one).collect()
    }
}

/// The chosen job with something of a rival.
struct Tried {
    rival: usize,
    /// How much lower its score is then.
    falls: f64,
    /// It is not the best one any more, because of that.
    is_lost: bool,
}

fn mostly_lost(tried: &[Tried]) -> bool {
    2 * tried.iter().filter(|one| one.is_lost).count() > tried.len()
}

fn middle(mut numbers: Vec<f64>) -> f64 {
    numbers.sort_by(f64::total_cmp);
    numbers.get(numbers.len() / 2).copied().unwrap_or(0.0)
}

fn place_in(order: &[usize], place: usize) -> usize {
    order.iter().position(|&one| one == place).unwrap_or(0)
}
