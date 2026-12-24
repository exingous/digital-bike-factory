//! Plays many runs with many rules, on all the cores of the computer at once.

use crate::rules::Rule;
use crate::simulator::Simulation;
use std::sync::atomic::{AtomicUsize, Ordering};
use std::thread;

/// One run, and who plays it.
pub type Game<'a> = (&'a Simulation, &'a Rule);

/// The score of each rule on each run: `scores[rule][run]`.
pub fn play_many(starts: &[&Simulation], rules: &[Rule]) -> Result<Vec<Vec<f64>>, String> {
    let of_rule = |rule| starts.iter().map(move |&start| (start, rule));
    let games: Vec<Game> = rules.iter().flat_map(of_rule).collect();
    let mut scores = play_games(&games)?.into_iter();
    let mut next_rule = || scores.by_ref().take(starts.len()).collect();
    Ok(rules.iter().map(|_| next_rule()).collect())
}

/// The score of each game. Every game starts from a copy of its run, so all rules that play the
/// same run meet the same.
///
/// A thread is a worker inside the program, and one per core is as fast as it gets. Like people
/// at a counter, each takes the next number, plays that game, writes down its score, and comes
/// back. Who plays which game depends on luck, but a game always ends the same and its score goes
/// to its own place, so the answer is the same with 1 core or 100.
pub fn play_games(games: &[Game]) -> Result<Vec<f64>, String> {
    // A number that several threads can count up without ever getting the same one twice.
    let next = AtomicUsize::new(0);
    let play_until_none_is_left = || {
        let mut played = Vec::new();
        loop {
            let place = next.fetch_add(1, Ordering::Relaxed);
            let Some(game) = games.get(place) else {
                return played;
            };
            played.push((place, play(game)));
        }
    };

    let cores = thread::available_parallelism().map_or(1, |cores| cores.get());
    // `scope` ends when all its threads have ended. That is why they may simply borrow the runs
    // and the rules: Rust knows that both are still there.
    let played: Vec<_> = thread::scope(|scope| {
        let threads: Vec<_> = (0..cores.min(games.len()))
            .map(|_| scope.spawn(play_until_none_is_left))
            .collect();
        let ended = threads.into_iter().map(|thread| thread.join());
        ended
            .flat_map(|played| played.expect("a thread stopped"))
            .collect()
    });

    let mut scores = vec![0.0; games.len()];
    for (place, score) in played {
        scores[place] = score?;
    }
    Ok(scores)
}

fn play(&(start, rule): &Game) -> Result<f64, String> {
    let mut run = start.clone();
    run.play(rule, None)?;
    run.score()
        .ok_or("a run without orders has no score".into())
}
