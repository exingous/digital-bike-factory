//! What of the network is drawn for one job: its strongest signals. All 40 facts and 16 units with all
//! their lines would be a hairball. So it goes backwards from the score: the strongest units of the second
//! layer, the strongest lines into them, then the strongest lines into the units from which those come.
//! So no unit and no fact hangs loose.

use crate::network::{Signals, Units};

/// So many are drawn at most. Of the units of the second layer, the lines into them, and then the same for
/// the facts and the first layer.
const UNITS_DRAWN: usize = 5;
const LINES_TO_SECOND: usize = 10;
const FACTS_DRAWN: usize = 10;
const LINES_TO_FIRST: usize = 14;

pub struct Line {
    /// A place in the layer before, counted among those that are drawn. `None`: the average of all jobs.
    pub from: Option<usize>,
    pub to: usize,
    /// What it adds to the score of the job: below 0 it speaks against it.
    pub adds: f64,
}

pub struct Drawing {
    /// Group, name, and what the fact adds in all, through every unit.
    pub facts: Vec<(&'static str, &'static str, f64)>,
    /// What the average of all jobs adds in all.
    pub average: f64,
    /// From the facts to the units of the first layer, from those to the units of the second one, and from
    /// those to the score, one line each.
    pub to_first: Vec<Line>,
    pub to_second: Vec<Line>,
    pub to_score: Vec<Line>,
}

impl Drawing {
    pub fn new(signals: &Signals) -> Drawing {
        let units = 0..signals.second.len();
        // A unit that no fact reaches would hang loose.
        let has_facts: Vec<bool> = units
            .clone()
            .map(|u| signals.facts.iter().any(|fact| fact.adds[u] != 0.0))
            .collect();
        let into = |v: usize| {
            let first = units.clone().filter(|&u| has_facts[u]);
            let from_first = first.map(move |u| (Some(u), signals.first[u][v]));
            let from = from_first.chain([(None, signals.average[v])]);
            from.filter(|&(_, adds)| adds != 0.0)
                .map(move |(from, adds)| (from, v, adds))
        };

        let mut second: Vec<usize> = units
            .clone()
            .filter(|&v| into(v).next().is_some())
            .collect();
        second.retain(|&v| signals.second[v] != 0.0);
        second.sort_by(|&one, &other| stronger(signals.second[one], signals.second[other]));
        second.truncate(UNITS_DRAWN);

        let all: Vec<_> = second.iter().flat_map(|&v| into(v)).collect();
        let to_second = strongest(all, LINES_TO_SECOND);

        let mut first: Vec<usize> = to_second.iter().filter_map(|line| line.0).collect();
        first.sort_unstable();
        first.dedup();

        let totals: Vec<f32> = signals
            .facts
            .iter()
            .map(|fact| fact.adds.iter().sum())
            .collect();
        let mut all: Vec<(Option<usize>, usize, f32)> = Vec::new();
        for &u in &first {
            let facts = signals.facts.iter().enumerate();
            let lines = facts.map(|(fact, it)| (Some(fact), u, it.adds[u]));
            all.extend(lines.filter(|&(_, _, adds)| adds != 0.0));
        }
        let to_first = strongest_of_facts(all, &totals);
        let mut facts: Vec<usize> = to_first.iter().filter_map(|line| line.0).collect();
        facts.sort_unstable();
        facts.dedup();

        // From now on a line knows its ends by their places among those that are drawn.
        let place = |drawn: &[usize], one: usize| drawn.iter().position(|&it| it == one);
        let lines = |lines: Vec<(Option<usize>, usize, f32)>, before: &[usize], after: &[usize]| {
            lines
                .into_iter()
                .map(|(from, to, adds)| Line {
                    from: from.and_then(|from| place(before, from)),
                    to: place(after, to).unwrap_or_default(),
                    adds: f64::from(adds),
                })
                .collect()
        };
        Drawing {
            facts: facts
                .iter()
                .map(|&fact| {
                    let it = &signals.facts[fact];
                    (it.group, it.name, f64::from(totals[fact]))
                })
                .collect(),
            average: f64::from(signals.average.iter().sum::<f32>()),
            to_score: score_lines(&signals.second, &second),
            to_first: lines(to_first, &facts, &first),
            to_second: lines(to_second, &first, &second),
        }
    }
}

/// From where (`None`: the average), to which unit, and what it adds.
type Raw = (Option<usize>, usize, f32);

fn score_lines(adds: &Units, second: &[usize]) -> Vec<Line> {
    let line = |(place, &v): (usize, &usize)| Line {
        from: Some(place),
        to: 0,
        adds: f64::from(adds[v]),
    };
    second.iter().enumerate().map(line).collect()
}

fn stronger(one: f32, other: f32) -> std::cmp::Ordering {
    other.abs().total_cmp(&one.abs())
}

/// One line into each unit, its strongest one, and then the strongest of the others.
fn strongest(mut all: Vec<Raw>, how_many: usize) -> Vec<Raw> {
    all.sort_by(|one, other| stronger(one.2, other.2));
    let mut chosen: Vec<Raw> = Vec::new();
    for &line in &all {
        if !chosen.iter().any(|&(_, to, _)| to == line.1) {
            chosen.push(line);
        }
    }
    for &line in &all {
        if chosen.len() < how_many && !chosen.contains(&line) {
            chosen.push(line);
        }
    }
    chosen
}

/// The same for the lines from the facts, but with no more than `FACTS_DRAWN` facts. Those that add the
/// most in all, `totals`, come first: the strongest fact has to be in the drawing.
fn strongest_of_facts(mut all: Vec<Raw>, totals: &[f32]) -> Vec<Raw> {
    all.sort_by(|one, other| stronger(one.2, other.2));
    let mut chosen: Vec<Raw> = Vec::new();
    for &line in &all {
        if !chosen.iter().any(|&(_, to, _)| to == line.1) {
            chosen.push(line);
        }
    }
    let mut facts: Vec<usize> = (0..totals.len()).collect();
    facts.sort_by(|&one, &other| stronger(totals[one], totals[other]));
    let shown = |chosen: &[Raw]| {
        let mut facts: Vec<Option<usize>> = chosen.iter().map(|&(from, ..)| from).collect();
        facts.sort_unstable();
        facts.dedup();
        facts
    };
    for fact in facts {
        let now = shown(&chosen);
        let strongest = all.iter().find(|line| line.0 == Some(fact));
        if let Some(&line) = strongest
            && !now.contains(&line.0)
            && now.len() < FACTS_DRAWN
            && chosen.len() < LINES_TO_FIRST
        {
            chosen.push(line);
        }
    }
    let facts = shown(&chosen);
    for &line in &all {
        if chosen.len() < LINES_TO_FIRST && facts.contains(&line.0) && !chosen.contains(&line) {
            chosen.push(line);
        }
    }
    chosen
}
