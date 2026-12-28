//! The jobs that people really finished, from a table with one line for each of them. Whoever has such a
//! table begins with the speeds that it shows, and not with everybody as average (learned_speeds.rs).
//!
//! - **By day.** Old jobs are forgotten, so the oldest come first, in whatever order the table has them.
//!   Those of the same day stay in the order of the table.
//! - **Refused** is a line that nobody can read, or that disagrees with the file of the factory. Then
//!   nothing of the table counts, and each such line is named with its reason (csv.rs).
//! - **Left out**, and said, is what every real table has and what says nothing about the people here: see
//!   `Why`. There may be hundreds of these lines, so nobody has to delete them first.

use crate::check::{is_large, steps_of};
use crate::csv;
use crate::dates::{self, Date, First};
use crate::learned_speeds::Finished;
use crate::past_orders::with_commas;
use crate::value::Value;

/// The first line of the table.
const COLUMNS: [&str; 5] = ["Person", "Step", "Model", "Day", "Minutes"];

/// Nobody is so many times as fast or as slow as usual. Then the minutes say something else.
const MOST_TIMES: f64 = 5.0;

/// So many examples are named of what is left out.
const MOST_EXAMPLES: usize = 5;

pub struct PastJobs {
    /// The oldest first.
    pub finished: Vec<Finished>,
    from: Date,
    to: Date,
    /// How many lines say nothing about the people here, and why. One sentence.
    pub left_out: Option<String>,
}

enum Line {
    Counts(Date, Finished),
    /// With an example to name.
    LeftOut(Why, String),
}

/// Why a line is left out.
#[derive(Clone, Copy, PartialEq)]
enum Why {
    /// Or it is a name that nobody here has.
    HasLeft,
    /// Several people may have done it together, on several bikes, and the table doesn't say so.
    LargeMachine,
    /// The clock was not stopped in the evening, or somebody else had begun the job.
    CantBeRight,
}

const IN_WORDS: [(Why, &str); 3] = [
    (Why::HasLeft, "of people who don't work here"),
    (Why::LargeMachine, "at steps that a large machine does here"),
    (Why::CantBeRight, "with minutes that can't be right"),
];

/// Or all that makes no sense in it: a sentence for each, with the line. `factory`: its file, which has no
/// mistakes.
pub fn read(text: &str, factory: &Value) -> Result<PastJobs, Vec<String>> {
    if !factory.at("learned_speeds").is_there() {
        return Err(vec![
            "This factory already knows how fast everybody is. Only one with `learned_speeds` in its \
             file finds it out from jobs"
                .into(),
        ]);
    }
    let machines = factory.at("machines").list().iter();
    let large = machines.filter(|machine| is_large(machine));
    let large: Vec<&str> = large.flat_map(steps_of).collect();
    let read = |cells: [&str; 5], first: Option<First>| read_line(cells, first, factory, &large);

    let (mut counts, mut left_out) = (Vec::new(), Vec::new());
    for line in csv::read(text, COLUMNS, &[3], read)? {
        match line {
            Line::Counts(day, job) => counts.push((day, job)),
            Line::LeftOut(why, example) => left_out.push((why, example)),
        }
    }
    let said = IN_WORDS.iter().filter_map(|(why, what)| {
        let these = left_out.iter().filter(|(its, _)| its == why);
        let examples: Vec<&str> = these.map(|(_, example)| &**example).collect();
        let how_many = jobs(examples.len());
        (!examples.is_empty()).then(|| format!("{how_many} {what} ({})", some_of(&examples)))
    });
    let said: Vec<String> = said.collect();
    let left_out = (!said.is_empty()).then(|| format!("Left out: {}", said.join(", ")));

    counts.sort_by_key(|(day, _)| *day); // those of the same day stay as they were
    let (Some(&(from, _)), Some(&(to, _))) = (counts.first(), counts.last()) else {
        let nothing = "No job in the file says how fast somebody here is".into();
        return Err([vec![nothing], left_out.into_iter().collect()].concat());
    };
    Ok(PastJobs {
        finished: counts.into_iter().map(|(_, job)| job).collect(),
        from,
        to,
        left_out,
    })
}

/// `large`: the steps that a large machine does.
fn read_line(
    cells: [&str; 5],
    first: Option<First>,
    factory: &Value,
    large: &[&str],
) -> Result<Line, String> {
    let [name, step, model, day, minutes] = cells;
    if let Some(empty) = cells.iter().position(|cell| cell.is_empty()) {
        return Err(format!("“{}” is empty", COLUMNS[empty]));
    }
    let steps = factory.at("steps").texts();
    let place = csv::one_of("step", &steps, step)?;
    let step = steps[place];
    let models = factory.at("models");
    let model = csv::one_of("model", &models.names(), model)?;
    let (model, of_model) = &models.entries()[model];
    if !of_model.at("minutes").has(step) {
        return Err(format!("a {model} never has the step {step}"));
    }
    let workers = factory.at("workers").entries();
    let person = workers.iter().position(|(it, _)| csv::is_same(it, name));
    if let Some((name, person)) = person.map(|person| &workers[person])
        && !person.at("speed").has(step)
    {
        return Err(format!(
            "{name} can't do the step {step}, says the file of the factory. One of the two is wrong"
        ));
    }
    let day = dates::read(day, first)?;
    let whole: Option<u64> = minutes.parse().ok();
    let minutes = whole.ok_or_else(|| format!("“{minutes}” is no whole number of minutes"))?;

    let Some(person) = person else {
        return Ok(Line::LeftOut(Why::HasLeft, name.into()));
    };
    if large.contains(&step) {
        return Ok(Line::LeftOut(Why::LargeMachine, step.into()));
    }
    let usual_minutes = of_model.at("minutes").at(step).number();
    let times = minutes as f64 / usual_minutes;
    if !(1.0 / MOST_TIMES..=MOST_TIMES).contains(&times) {
        let example = format!("{minutes} where {usual_minutes} are usual");
        return Ok(Line::LeftOut(Why::CantBeRight, example));
    }
    let job = Finished {
        people: vec![person],
        steps: vec![place],
        usual_minutes,
        minutes,
    };
    Ok(Line::Counts(day, job))
}

fn jobs(how_many: usize) -> String {
    let plural = if how_many == 1 { "" } else { "s" };
    format!("{} job{plural}", with_commas(how_many as u64))
}

/// Each once: "Zoe, Tom and 3 more".
fn some_of(examples: &[&str]) -> String {
    let mut named: Vec<&str> = Vec::new();
    for example in examples {
        if !named.contains(example) {
            named.push(example);
        }
    }
    match named.len().saturating_sub(MOST_EXAMPLES) {
        0 => named.join(", "),
        more => format!("{} and {more} more", named[..MOST_EXAMPLES].join(", ")),
    }
}

impl PastJobs {
    pub fn in_words(&self) -> String {
        let days = self.from.until(self.to);
        format!("{}, {days}", jobs(self.finished.len()))
    }
}
