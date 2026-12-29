//! How the neural network learns, from nothing and only by running the factory (D-018). Nobody tells it
//! which choice was good.
//!
//! In each generation it tries 60 small random changes of its numbers. One copy of the network adds a
//! change, another one subtracts it, and both play the same runs. If the first did better, the change
//! helps; if the second did, its opposite helps. Then the network takes one small step towards
//! everything that helped. This is known as evolution strategies.

use crate::luck::Luck;
use crate::network::{Network, about_seasonal_people, first_sizes};
use crate::rules::Rule;
use crate::training::{Learner, Player, new_runs, numbers_in, rounded};
use crate::value::{Value, entries};

/// How many changes are tried. Each is a pair of copies: one adds it, the other subtracts it.
const PAIRS: usize = 60;
/// Of orders, that both copies of a pair get. Each pair gets new ones.
const WEEKS: u64 = 3;
/// How large the change of a number typically is.
const CHANGE: f64 = 0.05;
/// How far a number moves in one generation, at most or nearly.
const STEP: f64 = 0.02;
/// How much of the numbers about seasonal people melts away in each generation. Fewer than nobody can't come:
/// far below that, every copy asks for nobody too, and there is nothing to learn from. This way a network
/// that isn't sure comes back to where a small change makes a difference.
const MELTS: f64 = 0.05;
/// Of each number of the network.
const DECIMALS: u32 = 4;

/// A network, and how it has been moving. With this memory, known as Adam, luck that pushes back and
/// forth cancels out, and a direction that keeps helping is followed.
pub struct LearningNetwork {
    seed: u64,
    /// "nothing", or which network it was before.
    started_from: String,
    numbers: Vec<f64>,
    /// The average direction over the last 10 generations or so.
    direction: Vec<f64>,
    /// The average of its square, over the last 100 or so.
    square: Vec<f64>,
}

/// Random numbers: it has learned nothing. `choices`: see `kinds_of_choices` in training_file.rs.
pub fn new_network(seed: u64, choices: usize) -> Vec<f64> {
    let has = |kind: usize| choices >= kind;
    let sizes = first_sizes(has(1), has(2), has(3), has(4), has(5), has(6), has(7));
    let luck = Luck::of(&format!("new network {seed}")).distances(sizes.len());
    let numbers = luck.iter().zip(&sizes);
    numbers
        .map(|(far, size)| rounded(far * size, DECIMALS))
        .collect()
}

impl LearningNetwork {
    pub fn new(seed: u64, started_from: String, numbers: Vec<f64>) -> LearningNetwork {
        LearningNetwork {
            seed,
            started_from,
            direction: vec![0.0; numbers.len()],
            square: vec![0.0; numbers.len()],
            numbers,
        }
    }

    pub fn from_file(about: &Value, now: &Value) -> Result<LearningNetwork, String> {
        let network = LearningNetwork {
            seed: about.at("seed").whole(),
            started_from: about.at("started_from").text().to_string(),
            numbers: numbers_in(now.at("numbers"))?,
            direction: numbers_in(now.at("direction"))?,
            square: numbers_in(now.at("square"))?,
        };
        let all = network.numbers.len();
        if all == 0 {
            let why = "to watch it, so it can't go on";
            return Err(format!(
                "this file only keeps the course of a training, {why}"
            ));
        }
        if network.direction.len() != all || network.square.len() != all {
            return Err("this is not the file of a training: its lists are not as long".into());
        }
        Ok(network)
    }

    fn whose_luck(&self) -> String {
        format!("network {} from {}", self.seed, self.started_from)
    }

    /// Of this generation, one for each pair: how much to change each number. Drawn again when it is
    /// time to learn from them, which is quicker than to keep them.
    fn changes(&self, generation: u64) -> Vec<Vec<f64>> {
        let whose = self.whose_luck();
        let mut luck = Luck::of(&format!("changes of generation {generation} of {whose}"));
        let of_a_pair = |_| luck.distances(self.numbers.len());
        (0..PAIRS).map(of_a_pair).collect()
    }
}

impl Learner for LearningNetwork {
    fn about(&self) -> Value {
        let mut about = entries! {
            "seed": self.seed,
            "started_from": &*self.started_from,
            "pairs": PAIRS,
            "weeks_a_pair": WEEKS,
            "size_of_a_change": CHANGE,
            "size_of_a_step": STEP,
        };
        let has_some = !about_seasonal_people(self.numbers.len()).is_empty();
        about.add_if_there("seasonal_people_melt", has_some.then_some(MELTS));
        about
    }

    fn now(&self) -> Value {
        entries! {
            "numbers": &*self.numbers,
            "direction": &*self.direction,
            "square": &*self.square,
        }
    }

    /// The first pair, then the second and so on. In each, the one that adds comes first.
    fn lesson(&self, generation: u64) -> Vec<Player> {
        if generation == 0 {
            return Vec::new(); // what is judged first has learned nothing yet
        }
        let runs = new_runs(&self.whose_luck(), generation, PAIRS as u64 * WEEKS);
        let runs_of_pairs = runs.chunks(runs.len() / PAIRS);
        let mut copies = Vec::new();
        for (change, runs) in self.changes(generation).iter().zip(runs_of_pairs) {
            for size in [CHANGE, -CHANGE] {
                let both = self.numbers.iter().zip(change);
                copies.push(Player {
                    numbers: both.map(|(old, new)| old + size * new).collect(),
                    runs: runs.to_vec(),
                });
            }
        }
        copies
    }

    fn learn(&mut self, generation: u64, worth: &[f64]) {
        let gains: Vec<f64> = worth.chunks(2).map(|pair| pair[0] - pair[1]).collect();
        let gains = by_place(&gains);
        // So that a step is as large whatever the number of pairs.
        let squares: f64 = gains.iter().map(|gain| gain * gain).sum();
        let typical = (squares / PAIRS as f64).sqrt();
        let typical = if typical > 0.0 { typical } else { 1.0 };

        let mut helped = vec![0.0; self.numbers.len()];
        for (change, gain) in self.changes(generation).iter().zip(&gains) {
            for (sum, new) in helped.iter_mut().zip(change) {
                *sum += gain * new;
            }
        }
        // The memory began with zeros. This makes up for them as long as they still count.
        let fill = |kept: f64| 1.0 / (1.0 - libm::pow(kept, generation as f64));
        let (fill, fill_square) = (fill(0.9), fill(0.99));
        let melting = about_seasonal_people(self.numbers.len());
        for (place, sum) in helped.into_iter().enumerate() {
            let helped = sum / typical / PAIRS as f64;
            let direction = 0.9 * self.direction[place] + 0.1 * helped;
            let square = 0.99 * self.square[place] + 0.01 * (helped * helped);
            let step = STEP * fill * direction / ((fill_square * square).sqrt() + 1e-8);
            let melts = if melting.contains(&place) { MELTS } else { 0.0 };
            let before = self.numbers[place] * (1.0 - melts);
            self.numbers[place] = rounded(before + step, DECIMALS);
            self.direction[place] = direction;
            self.square[place] = square;
        }
    }

    fn leader(&self) -> &[f64] {
        &self.numbers // the only one there is
    }

    fn generation(&self, averages: Value) -> Value {
        averages.with("numbers", self.leader())
    }

    fn rule(&self, numbers: &[f64]) -> Result<Rule, String> {
        let numbers: Vec<f32> = numbers.iter().map(|&number| number as f32).collect();
        Ok(Rule::Network(Box::new(Network::new(&numbers)?)))
    }
}

/// 1 for the smallest difference that a change made, 2 for the next one and so on, and below 0 if it did
/// harm. Equal ones share their place. Counted in dollars, a few pairs would decide alone: a copy that
/// converts machines all the time can lose $588,000 a week.
fn by_place(gains: &[f64]) -> Vec<f64> {
    let place = |gain: &f64| {
        let size = gain.abs();
        let smaller = gains.iter().filter(|other| other.abs() < size).count();
        let equal = gains.iter().filter(|other| other.abs() == size).count(); // itself too
        smaller as f64 + (equal as f64 + 1.0) / 2.0
    };
    let signed = |gain: &f64| match gain {
        gain if *gain > 0.0 => place(gain),
        gain if *gain < 0.0 => -place(gain),
        _ => 0.0,
    };
    gains.iter().map(signed).collect()
}

#[cfg(test)]
mod tests {
    use super::{LearningNetwork, by_place, new_network};
    use crate::training::Learner;

    #[test]
    fn a_copy_that_loses_a_fortune_counts_as_one_place_more_and_not_as_its_dollars() {
        let gains = [300.0, -588_000.0, 0.0, -20.0, 20.0];
        assert_eq!(by_place(&gains), [4.0, -5.0, 0.0, -2.5, 2.5]);
    }

    #[test]
    fn each_change_is_added_and_subtracted_on_the_same_run_and_all_others_are_new() {
        let network = LearningNetwork::new(1, "nothing".into(), new_network(1, 0));
        let mut met: Vec<u64> = Vec::new();
        for generation in [1, 2] {
            let copies = network.lesson(generation);
            assert_eq!(copies.len(), 60 * 2);
            for pair in copies.chunks(2) {
                assert_eq!(pair[0].runs, pair[1].runs);
                met.extend(&pair[0].runs);
                for (place, before) in network.numbers.iter().enumerate() {
                    let (added, subtracted) = (pair[0].numbers[place], pair[1].numbers[place]);
                    assert!(((added + subtracted) / 2.0 - before).abs() < 1e-12);
                    assert!(added != subtracted);
                }
            }
        }
        met.sort();
        met.dedup();
        assert_eq!(met.len(), 2 * 60);
    }

    #[test]
    fn another_seed_draws_other_changes_and_other_runs() {
        let [one, other] = [1, 2].map(|seed| {
            let network = LearningNetwork::new(seed, "nothing".into(), new_network(1, 0));
            network.lesson(1).swap_remove(0)
        });
        assert!(one.numbers != other.numbers);
        assert!(one.runs != other.runs);
    }
}
