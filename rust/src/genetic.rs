//! The genetic algorithm. It finds how much each fact counts (D-029) by letting many candidates compete,
//! keeping the best, and mixing them with small random changes, again and again.

use crate::facts::{
    BUYING_FACTS, BUYING_FACTS_LATELY, BUYING_FACTS_WITH_REPUTATION, BUYING_FACTS_WITH_SEASON,
    CART_FACTS, CONVERSION_FACTS, CONVERSION_FACTS_WITH_SEASON, JOB_FACTS, JOB_FACTS_WITH_LARGE,
    JOB_FACTS_WITH_REPUTATION, JOB_FACTS_WITH_STOCK, JOB_LATER_FACTS, LESSON_FACTS,
    NEXT_BIKE_FACTS, REPAIR_FACTS, REPAIR_LATER_FACTS, SEASONAL_FACTS,
    SEASONAL_FACTS_WITH_REPUTATION, SOONER_FACTS,
};
use crate::luck::Luck;
use crate::rules::Rule;
use crate::training::{Learner, Player, new_runs, numbers_in, rounded};
use crate::value::{Value, entries};

const CANDIDATES: usize = 60;
/// The best ones, whose weights go on.
const PARENTS: usize = 12;
/// The very best, which also stay as they are.
const SURVIVORS: usize = 4;
/// Of orders, that each candidate gets if nobody says otherwise. All get the same, and each generation
/// new ones.
pub const WEEKS: u64 = 6;
/// How much a weight changes at random: large steps to explore, then small ones to settle.
const FIRST_CHANGE: f64 = 0.3;
const LAST_CHANGE: f64 = 0.07;
/// Of each weight.
const DECIMALS: u32 = 3;

pub struct Evolution {
    seed: u64,
    /// How many there will be is fixed at the start, because the changes get smaller towards the last.
    generations: u64,
    weeks: u64,
    /// Who plays the next lesson, one weight per fact. After a lesson, the best one of it is the first.
    candidates: Vec<Vec<f64>>,
}

/// How large each weight of a first candidate should typically be. `choices`: see `kinds_of_choices` in
/// training_file.rs.
///
/// Like a new network, they begin without converting a machine or paying to have one back sooner, they
/// fill up a large one, and nobody waits on purpose: see `first_sizes` in network.rs. Nor does the
/// season change anything at first, all seasonal people come, nobody teaches anybody, and no bike waits beside
/// its machine.
fn first_sizes(choices: usize) -> Vec<f64> {
    let of_kind = |kind: usize, facts: usize| if choices >= kind { facts } else { 0 };
    let later = JOB_LATER_FACTS.len() + REPAIR_LATER_FACTS.len();
    let season = CONVERSION_FACTS_WITH_SEASON.len() + BUYING_FACTS_WITH_SEASON.len();
    let sizes = [
        (JOB_FACTS.len() + REPAIR_FACTS.len(), 1.0),
        (of_kind(1, CONVERSION_FACTS.len()), 0.0),
        (of_kind(2, SOONER_FACTS.len()), 0.0),
        (of_kind(3, JOB_FACTS_WITH_STOCK.len()), 1.0),
        (of_kind(3, BUYING_FACTS.len()), 1.0),
        (of_kind(4, JOB_FACTS_WITH_LARGE.len()), 1.0),
        (of_kind(4, NEXT_BIKE_FACTS.len()), 0.0),
        (of_kind(5, later), 0.0),
        (of_kind(6, season), 0.0),
        (of_kind(7, SEASONAL_FACTS.len()), 0.0),
        (of_kind(8, LESSON_FACTS.len()), 0.0),
        (of_kind(9, CART_FACTS.len()), 0.0),
        (of_kind(10, SEASONAL_FACTS_WITH_REPUTATION.len()), 0.0),
        (of_kind(10, JOB_FACTS_WITH_REPUTATION.len()), 1.0),
        (of_kind(10, BUYING_FACTS_WITH_REPUTATION.len()), 1.0),
        (of_kind(11, BUYING_FACTS_LATELY.len()), 1.0),
    ];
    let all = sizes.into_iter();
    all.flat_map(|(facts, size)| vec![size; facts]).collect()
}

impl Evolution {
    pub fn new(seed: u64, choices: usize, generations: u64, weeks: u64) -> Evolution {
        let sizes = first_sizes(choices);
        let mut luck = Luck::of(&format!("first candidates of genetic algorithm {seed}"));
        let mut candidate = |_| {
            let distances = luck.distances(sizes.len());
            let weights = distances.iter().zip(&sizes);
            weights
                .map(|(far, size)| rounded(far * size, DECIMALS))
                .collect()
        };
        Evolution {
            seed,
            generations,
            weeks,
            candidates: (0..CANDIDATES).map(&mut candidate).collect(),
        }
    }

    pub fn from_file(about: &Value, now: &Value) -> Result<Evolution, String> {
        let candidates = now.at("candidates").list().iter().map(numbers_in);
        let evolution = Evolution {
            seed: about.at("seed").whole(),
            generations: about.at("generations").whole(),
            weeks: about.at("weeks_a_candidate").whole(),
            candidates: candidates.collect::<Result<_, _>>()?,
        };
        if evolution.candidates.len() != CANDIDATES {
            return Err(format!(
                "this training doesn't have {CANDIDATES} candidates"
            ));
        }
        if evolution.generations == 0 || evolution.weeks == 0 {
            return Err("nobody learns in 0 generations, or from 0 weeks of orders".into());
        }
        Ok(evolution)
    }

    fn whose_luck(&self) -> String {
        format!("genetic algorithm {}", self.seed)
    }
}

impl Learner for Evolution {
    fn about(&self) -> Value {
        entries! {
            "seed": self.seed,
            "generations": self.generations,
            "candidates": CANDIDATES,
            "weeks_a_candidate": self.weeks,
            "parents": PARENTS,
            "survivors": SURVIVORS,
            "first_change": FIRST_CHANGE,
            "last_change": LAST_CHANGE,
        }
    }

    fn now(&self) -> Value {
        let candidates = self
            .candidates
            .iter()
            .map(|weights| Value::from(&**weights));
        entries! { "candidates": candidates.collect::<Vec<_>>() }
    }

    /// All of them play the same weeks, so that nobody wins by luck. Each generation gets new ones, so
    /// that nobody learns a week by heart.
    fn lesson(&self, generation: u64) -> Vec<Player> {
        let runs = new_runs(&self.whose_luck(), generation, self.weeks);
        let plays = |weights: &Vec<f64>| Player {
            numbers: weights.clone(),
            runs: runs.clone(),
        };
        self.candidates.iter().map(plays).collect()
    }

    fn learn(&mut self, generation: u64, worth: &[f64]) {
        let mut ranking: Vec<usize> = (0..CANDIDATES).collect();
        // The highest first. Equal ones stay in their order.
        ranking.sort_by(|&one, &other| worth[other].total_cmp(&worth[one]));
        let best = ranking[..PARENTS].iter();
        let parents: Vec<Vec<f64>> = best.map(|&place| self.candidates[place].clone()).collect();

        let how_far = generation as f64 / self.generations as f64;
        let change = FIRST_CHANGE * libm::pow(LAST_CHANGE / FIRST_CHANGE, how_far);
        let whose = self.whose_luck();
        let mut luck = Luck::of(&format!("children of generation {generation} of {whose}"));
        let children = (SURVIVORS..CANDIDATES).map(|_| child(&parents, change, &mut luck));
        let survivors = parents[..SURVIVORS].iter().cloned();
        self.candidates = survivors.chain(children).collect();
    }

    /// To play 6 weeks well can be luck, so the best one of each lesson is judged on other runs.
    fn leader(&self) -> &[f64] {
        &self.candidates[0]
    }

    fn generation(&self, averages: Value) -> Value {
        averages.with("weights", self.leader())
    }

    fn rule(&self, numbers: &[f64]) -> Result<Rule, String> {
        Rule::with_weights(numbers.to_vec())
    }
}

/// Each weight comes from one of two parents, with a small change.
fn child(parents: &[Vec<f64>], change: f64, luck: &mut Luck) -> Vec<f64> {
    let mut parent = || &parents[luck.below(parents.len() as u64) as usize];
    let (one, other) = (parent(), parent());
    let pairs = one.iter().zip(other);
    let mixed: Vec<f64> = pairs
        .map(|(one, other)| if luck.below(2) == 0 { *one } else { *other })
        .collect();
    let distances = luck.distances(mixed.len());
    let changed = mixed.iter().zip(distances);
    changed
        .map(|(weight, far)| rounded(weight + change * far, DECIMALS))
        .collect()
}

#[cfg(test)]
mod tests {
    use super::Evolution;
    use crate::training::Learner;

    #[test]
    fn all_candidates_meet_the_same_runs_and_each_generation_new_ones() {
        let evolution = Evolution::new(1, 0, 150, 6);
        let lessons = [0, 1].map(|generation| evolution.lesson(generation));
        for lesson in &lessons {
            assert_eq!(lesson.len(), 60);
            assert!(lesson.iter().all(|one| one.runs == lesson[0].runs));
        }
        let mut met = [&*lessons[0][0].runs, &*lessons[1][0].runs].concat();
        met.sort();
        met.dedup();
        assert_eq!(met.len(), 2 * 2); // 6 weeks are 2 runs
    }

    #[test]
    fn another_seed_draws_other_runs_and_other_children() {
        let first = Evolution::new(1, 0, 150, 6).candidates;
        let [one, other] = [1, 2].map(|seed| {
            let mut evolution = Evolution::new(seed, 0, 150, 6);
            evolution.candidates = first.clone(); // so that only what comes after them can differ
            let runs = evolution.lesson(0).swap_remove(0).runs;
            evolution.learn(0, &[0.0; 60]);
            (runs, evolution.candidates)
        });
        assert!(one.0 != other.0);
        assert!(one.1 != other.1);
    }

    #[test]
    fn a_file_with_0_generations_or_0_weeks_is_refused() {
        for (generations, weeks, is_fine) in [(150, 6, true), (0, 6, false), (150, 0, false)] {
            let saved = Evolution::new(1, 0, generations, weeks);
            let read = Evolution::from_file(&saved.about(), &saved.now());
            assert_eq!(read.is_ok(), is_fine);
        }
    }

    #[test]
    fn the_4_best_stay_and_the_others_are_mixed_from_the_12_best() {
        let mut evolution = Evolution::new(1, 0, 150, 6);
        // Each has one weight, 100 times its place, so that a child shows who its parents were.
        for (place, weights) in evolution.candidates.iter_mut().enumerate() {
            weights.fill(100.0 * place as f64);
        }
        // The later in the list, the better: 59 is the best one, and 48 the last of the 12.
        let worth: Vec<f64> = (0..60).map(f64::from).collect();
        evolution.learn(0, &worth);

        let first = evolution.candidates.iter().map(|weights| weights[0]);
        assert_eq!(
            first.take(4).collect::<Vec<_>>(),
            [5900.0, 5800.0, 5700.0, 5600.0]
        );
        assert_eq!(evolution.leader(), [5900.0; 41]);
        let parents_of = |child: &Vec<f64>| {
            let mut parents: Vec<i64> = child.iter().map(|w| (w / 100.0).round() as i64).collect();
            parents.sort();
            parents.dedup();
            parents
        };
        let children = evolution.candidates[4..].iter().map(parents_of);
        let children: Vec<_> = children.collect();
        assert_eq!(children.len(), 56);
        assert!(
            children
                .iter()
                .all(|parents| parents.len() <= 2 && parents[0] >= 48)
        );
        assert!(children.iter().any(|parents| parents.len() == 2));
    }
}
