//! Plays many games at once, on several cores of the computer.

use crate::rules::Rule;
use crate::score::Summary;
use crate::simulator::Simulation;
use std::sync::atomic::{AtomicUsize, Ordering};
use std::thread;

/// One run, and who plays it.
pub type Game<'a> = (&'a Simulation, &'a Rule);

/// How each game went. Every game starts from a copy of its run, so all rules that play the same
/// run meet the same.
pub fn play_games(games: &[Game], cores: usize) -> Result<Vec<Summary>, String> {
    on_many_cores(games.len(), cores, |place| play(&games[place]))
}

/// Does the work with the numbers from 0 up, so many of them, and gives the answers in that order.
///
/// A thread is a worker inside the program, and each keeps one core busy. Like people at a
/// counter, each takes the next number, plays that game, writes down how it went, and comes back.
/// Who plays which game depends on luck, but a game always ends the same and its numbers go to
/// their own place, so the answer is the same with 1 core or 100.
// `Send` and `Sync` are promises that threads may pass it on, and use it at the same time.
pub fn on_many_cores<Answer: Send>(
    how_many: usize,
    cores: usize,
    work: impl Fn(usize) -> Result<Answer, String> + Sync,
) -> Result<Vec<Answer>, String> {
    // A number that several threads can count up without ever getting the same one twice.
    let next = AtomicUsize::new(0);
    let play_until_none_is_left = || {
        let mut played = Vec::new();
        loop {
            let place = next.fetch_add(1, Ordering::Relaxed);
            if place >= how_many {
                return played;
            }
            played.push((place, work(place)));
        }
    };

    // `scope` ends when all its threads have ended. That is why they may simply borrow what they
    // work with: Rust knows that it is still there.
    let mut played: Vec<_> = thread::scope(|scope| {
        let threads: Vec<_> = (0..cores.clamp(1, how_many.max(1)))
            .map(|_| scope.spawn(play_until_none_is_left))
            .collect();
        let ended = threads.into_iter().map(|thread| thread.join());
        ended
            .flat_map(|played| played.expect("a thread stopped"))
            .collect()
    });
    played.sort_by_key(|(place, _)| *place);
    played.into_iter().map(|(_, answer)| answer).collect()
}

fn play(&(start, rule): &Game) -> Result<Summary, String> {
    let mut run = start.clone();
    run.play(rule, None)?;
    run.summary()
        .ok_or("a run without orders has no score".into())
}
