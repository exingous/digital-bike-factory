//! Who can do what (D-052): which choices somebody who chooses has an answer to, and whether a network may
//! go on learning in a factory. The terminal, the files of the website and the trainings ask here.
//!
//! The kinds of choices are counted as in `FactoryToLearn::choices_there` (training_file.rs). Whoever learns
//! has numbers for the first so many of them.

use crate::facts::{self, KINDS_OF_CHOICES};
use crate::network::{self, UNITS};
use crate::published::{self, NEW_FACTS};
use std::collections::BTreeSet;

/// The choices beside the next job and the next repair, by the name of their facts (facts.rs), each with
/// its kind. Kind 6 is the season, 10 the reputation and 11 what came lately: something more to see, and
/// no choice.
const CHOICES: [(&str, usize); 9] = [
    ("conversion", 1),
    ("sooner for money", 2),
    ("buying", 3),
    ("goes in too", 4),
    ("job later", 5),
    ("repair later", 5),
    ("seasonal people", 7),
    ("lessons", 8),
    ("carts", 9),
];

/// Somebody who chooses, as far as this file has to know them.
#[derive(Clone, Copy)]
pub enum Chooser {
    /// Oldest first and the other rules that learn nothing.
    Simple,
    /// The expert rule: with a rule of its own for what to buy, or without.
    Expert { buys: bool },
    /// The neural network or the genetic algorithm: for how many kinds of choices it has numbers, and whether
    /// it learned before D-052 (published.rs).
    Learned { kinds: usize, from_few: bool },
}

impl Chooser {
    /// A network with so many numbers.
    pub fn network(numbers: usize) -> Chooser {
        let size = |kinds| network::first_sizes(kinds).len();
        Chooser::learned(numbers, size, UNITS)
    }

    /// The genetic algorithm with so many weights.
    pub fn weights(weights: usize) -> Chooser {
        let size = |kinds| (0..=kinds).map(|kind| facts::of_kind(kind).len()).sum();
        Chooser::learned(weights, size, 1)
    }

    /// `size`: how many numbers somebody has who learned the first so many kinds. `per_fact`: of them for
    /// each fact. `impl Fn` is a small function that is passed in.
    fn learned(numbers: usize, size: impl Fn(usize) -> usize, per_fact: usize) -> Chooser {
        // Those of before D-052 miss a few facts, so they are a little shorter than for the first kind.
        let from_few = numbers == size(1) - NEW_FACTS * per_fact;
        let kinds = (0..KINDS_OF_CHOICES).find(|&kinds| numbers <= size(kinds));
        Chooser::Learned {
            kinds: kinds.unwrap_or(KINDS_OF_CHOICES),
            from_few,
        }
    }

    /// Whether it learned when an order was one or two bikes, and only a few conversions were offered.
    pub fn learned_from_few(self) -> bool {
        matches!(self, Chooser::Learned { from_few: true, .. })
    }

    /// Whether it has an answer of its own to the questions about these facts. Whoever has none converts no
    /// machine, pays for no help, lets nobody wait, teaches nobody, lets no bike wait beside its machine and
    /// has all seasonal people come. Only what to buy is then left to the simple rule, and a large machine is
    /// filled up.
    pub fn can_choose(self, choice: &str) -> bool {
        match self {
            // They always fill a large machine, and ask for enough people.
            Chooser::Simple => matches!(choice, "goes in too" | "seasonal people"),
            Chooser::Expert { buys } => match choice {
                // Its mechanics never wait, and it teaches nobody (D-069).
                "repair later" | "lessons" => false,
                "buying" => buys,
                _ => true,
            },
            Chooser::Learned { kinds, .. } => CHOICES
                .iter()
                .any(|&(name, kind)| name == choice && kinds >= kind),
        }
    }

    /// Of the choices that a factory asks for, those that this one has no answer to. `there`: which kinds of
    /// choices the factory has.
    pub fn leaves_out(self, there: [bool; KINDS_OF_CHOICES]) -> Vec<&'static str> {
        let left = CHOICES
            .iter()
            .filter(|&&(choice, kind)| there[kind - 1] && !self.can_choose(choice));
        left.map(|&(choice, _)| choice).collect()
    }
}

/// Whether these are the names of all the weights that somebody can have learned: the facts of the first so
/// many kinds of choices, all of them, or those of before D-052.
pub fn are_all_the_facts(names: &[String]) -> bool {
    let given: BTreeSet<&str> = names.iter().map(String::as_str).collect();
    let mut first = BTreeSet::new();
    let of_first_kinds = (0..=KINDS_OF_CHOICES).any(|kind| {
        first.extend(facts::of_kind(kind).into_iter().map(|fact| fact.0));
        given == first
    });
    of_first_kinds || given == published::names_of_the_facts()
}

/// For each kind of choice, in its order: what a network has learned that has numbers for it, and what a factory
/// is like that has no such choice. Then the same the other way round.
const KNOWS: [[&str; 4]; KINDS_OF_CHOICES] = [
    [
        "learned to convert machines",
        "none can be converted",
        "never learned to convert machines",
        "it has to decide that",
    ],
    [
        "learned to pay for a machine to work again sooner",
        "nothing like that is for sale",
        "never learned to pay for a machine to work again sooner",
        "it has to decide that",
    ],
    [
        "learned to buy material",
        "all of it is always there",
        "never learned to buy material",
        "it has to decide that",
    ],
    [
        "learned with large machines",
        "there is none",
        "never learned with large machines",
        "there are some",
    ],
    [
        "learned to let people wait on purpose",
        "nobody may",
        "never learned to let people wait on purpose",
        "it has to decide that",
    ],
    [
        "learned with orders that go up and down",
        "every week brings as many",
        "never learned with orders that go up and down",
        "they do",
    ],
    [
        "learned with seasonal people",
        "there are none",
        "never learned how many seasonal people to ask for",
        "it has to decide that",
    ],
    [
        "learned where people teach each other",
        "they can't",
        "never learned who should teach whom",
        "it has to decide that",
    ],
    [
        "learned where bikes may wait beside their machine",
        "they may not",
        "never learned whether bikes may wait beside",
        "it has to decide that",
    ],
    [
        "learned where late bikes cost reputation",
        "they don't",
        "never learned what late bikes do to the reputation",
        "it has to see that",
    ],
    [
        "learned where what customers want moves slowly",
        "it is drawn anew each week",
        "never learned to see what came lately",
        "it moves slowly",
    ],
];

/// Why a network with so many numbers can't go on learning in a factory with so many kinds of choices
/// (`kinds_of_choices`). `None`: it can. Its facts have to be those of this factory, no more and no fewer.
pub fn why_it_cant_go_on(numbers: usize, factory: usize) -> Option<String> {
    let network = Chooser::network(numbers);
    // `let ... else`: take the two numbers out, which a network always has.
    let Chooser::Learned { kinds, from_few } = network else {
        unreachable!("a network learns");
    };
    let (knows, here) = if from_few {
        (
            "learned when only a few conversions were offered",
            "all of them are",
        )
    } else if kinds == factory {
        return None;
    } else {
        // The last kind that one of the two has: the other doesn't, and all before it come with it.
        let [learned, without, never, with] = KNOWS[kinds.max(factory) - 1];
        if kinds > factory {
            (learned, without)
        } else {
            (never, with)
        }
    };
    Some(format!(
        "The network to start from {knows}, but in this factory {here}. The facts that it knows don't \
         fit, so it can't go on learning here. Train a new one from nothing: without --start-from"
    ))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_network_goes_on_learning_only_where_the_choices_are_those_that_it_knows() {
        let numbers = |kinds| network::first_sizes(kinds).len();
        for network in 0..=KINDS_OF_CHOICES {
            for factory in 0..=KINDS_OF_CHOICES {
                let why = why_it_cant_go_on(numbers(network), factory);
                assert_eq!(why.is_none(), network == factory, "{network} in {factory}");
            }
        }
        // It learned about the carts (9), in a factory that has nothing but jobs and repairs.
        let why = why_it_cant_go_on(numbers(9), 0).unwrap_or_default();
        assert!(why.contains("may wait beside their machine, but in this factory they may not"));
    }
}
