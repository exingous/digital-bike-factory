//! People who are ill (D-070). Only where the factory file has `illness`.
//!
//! - **Drawn before the run**, like the breakdowns, for each person with luck of their own. So every method
//!   meets the same ill people on the same days.
//! - **Known in the morning**, when the factory opens, and only for today: `Floor::is_ill`. Nobody is told how
//!   long it lasts, so nobody counts on an ill person before that person is back.
//! - **An ill person does nothing** and is paid all the same (money.rs doesn't even look). A seasonal person
//!   who was asked for and is ill is paid too. A job that goes on past midnight is still finished.
//! - **Mechanics are never ill here.** With one in each shift, a real factory makes sure that somebody takes
//!   over, from the other shift or from another firm.

use crate::luck::Luck;
use crate::made_up::WORKING_DAYS;

/// Days on which the factory is open. Here nobody goes on holiday.
const WORKING_DAYS_A_YEAR: f64 = (52 * WORKING_DAYS) as f64;

/// The part of the factory file about it, to make up a run.
#[cfg_attr(feature = "python", derive(pyo3::FromPyObject), pyo3(from_item_all))]
pub struct IllnessNumbers {
    pub people: usize,
    /// Working days, for each person, on average.
    pub days_a_year: f64,
    /// The shortest and the longest illness, in working days. Each length between them is as likely.
    pub working_days: (u64, u64),
}

/// This worker is ill on so many days in a row, from this one on. 0 is the first day of the run.
#[derive(Clone, Debug, PartialEq)]
#[cfg_attr(feature = "python", derive(pyo3::FromPyObject), pyo3(from_item_all))]
pub struct Illness {
    pub worker: usize,
    pub first_day: u64,
    pub days: u64,
}

impl Illness {
    pub fn includes(&self, day: u64) -> bool {
        (self.first_day..self.first_day + self.days).contains(&day)
    }
}

/// Who is ill during `days` days in a row. A longer run begins with the same illnesses. `whose` luck it is.
pub fn illnesses(numbers: &IllnessNumbers, days: u64, whose: &str) -> Vec<Illness> {
    let (shortest, longest) = numbers.working_days;
    let each_time = (shortest + longest) as f64 / 2.0;
    let well = WORKING_DAYS_A_YEAR - numbers.days_a_year;
    let times_a_day = numbers.days_a_year / each_time / well;
    let mut illnesses = Vec::new();
    for worker in 0..numbers.people {
        let mut luck = Luck::of(&format!("illnesses of {whose}, worker {worker}"));
        // It begins `longest` days before the run, so somebody can be ill already on the first morning.
        let mut moment = luck.time_until(times_a_day);
        while moment < (longest + days) as f64 {
            let first = moment as u64;
            let back = first + luck.between(shortest, longest);
            if back > longest {
                illnesses.push(Illness {
                    worker,
                    first_day: first.saturating_sub(longest),
                    days: back - first.max(longest),
                });
            }
            moment = back as f64 + luck.time_until(times_a_day);
        }
    }
    illnesses
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn everybody_is_ill_about_as_many_days_a_year_as_the_file_says() {
        let numbers = IllnessNumbers {
            people: 40,
            days_a_year: 7.0,
            working_days: (1, 5),
        };
        // 1,000 runs of 26 days: 1,040,000 days of a person, 4,000 years. So 28,000 of them are ill.
        let (mut ill, mut on_the_first) = (0, 0);
        for run in 0..1000 {
            for illness in illnesses(&numbers, 26, &format!("test of illness {run}")) {
                ill += (0..26).filter(|&day| illness.includes(day)).count();
                on_the_first += usize::from(illness.includes(0));
            }
        }
        assert!((27_000..29_000).contains(&ill), "{ill}");
        // On the first morning as many as on any other: 1.08 of 40.
        assert!((950..1200).contains(&on_the_first), "{on_the_first}");
    }
}
