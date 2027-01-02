//! Three years without filling the memory (D-077).
//!
//! The events are what fills it: a week of the small factory has some 40,000 of them. So a long run that
//! is played here forgets them week by week. It keeps the money, what is counted of them, and a copy of
//! the factory as it was on each Monday. Whoever wants to look at a week plays it again from its Monday:
//! the same rule, from the same state, chooses the same.

use crate::accounts::{Accounts, Adding};
use crate::director::Decision;
use crate::money::{Carried, Ends};
use crate::reputation::MINUTES_PER_WEEK;
use crate::rules::Rule;
use crate::score::Summary;
use crate::simulator::{ColourChanges, Event, Simulation, What, WithoutBikes};
use crate::why::play_to;

/// A long run that is over and keeps no events.
pub struct Years {
    /// The run at its end. It has all bikes, and nothing of what happened.
    end: Simulation,
    rule: Rule,
    /// The run at the first choice of each week.
    mondays: Vec<WithoutBikes>,
    colour_changes: usize,
    /// The events about who was hired, came and left (D-078): a handful, so all of them are kept.
    people: Vec<Event>,
    /// What the director decided (`director.rs`), kept for the same reason.
    decisions: Vec<Decision>,
    /// `None` without money.
    accounts: Option<Accounts>,
}

impl Years {
    /// Plays a long run (`long_run.rs`) to its end. `run`: at its first choice.
    pub fn play(mut run: Simulation, rule: Rule) -> Result<Years, String> {
        if !run.ends_by_the_clock() {
            return Err("only a long run is played week by week".into());
        }
        // Around the clock the run closes at a midnight that ends its last week: no week comes after it.
        let weeks = run.closes().div_ceil(MINUTES_PER_WEEK);
        let mut books = Books::new(&run);
        let mut colour_changes = ColourChanges::default();
        let mut people = Vec::new();
        let mut decisions = Vec::new();
        let mut mondays = vec![run.without_bikes()];
        for week in 0..weeks {
            let is_last = week + 1 == weeks;
            // The last week also has what ends after the last closing.
            let next_monday = if is_last {
                u64::MAX
            } else {
                (week + 1) * MINUTES_PER_WEEK
            };
            play_to(&mut run, &rule, next_monday, usize::MAX)?;
            let events = run.take_events_before(next_monday);
            colour_changes.count(&events);
            people.extend(
                events
                    .iter()
                    .filter(|event| is_about_people(event))
                    .cloned(),
            );
            if let Some(books) = &mut books {
                books.add(&run, &events);
            }
            // Those of next Monday stay in the run, which is kept as that week begins.
            decisions.extend(run.take_decisions_before(next_monday));
            if !is_last {
                mondays.push(run.without_bikes());
            }
        }
        let accounts = books.map(|books| books.close(&run));
        Ok(Years {
            end: run,
            rule,
            mondays,
            colour_changes: colour_changes.how_many,
            people,
            decisions,
            accounts,
        })
    }

    /// The run at its end, for what can be seen of its bikes. Its log is empty, so nothing that is worked
    /// out from the events may be asked of it: that is here.
    pub fn end(&self) -> &Simulation {
        &self.end
    }

    pub fn weeks(&self) -> u64 {
        self.mondays.len() as u64
    }

    /// This week played again, from 0: its log holds the events of the week, the same as the first time.
    /// The run stands somewhere after the week.
    pub fn week(&self, week: u64) -> Result<Simulation, String> {
        let weeks = self.weeks();
        let monday = self.mondays.get(week as usize);
        let monday = monday.ok_or_else(|| format!("the run has weeks 1 to {weeks}"))?;
        let until = if week + 1 == weeks {
            u64::MAX
        } else {
            (week + 1) * MINUTES_PER_WEEK
        };
        let mut run = monday.with(&self.end.floor().bikes);
        play_to(&mut run, &self.rule, until, usize::MAX)?;
        run.keep_events(week * MINUTES_PER_WEEK, until);
        Ok(run)
    }

    /// The run at its end, with a log of only who was hired, came and left in all its weeks.
    pub fn people(&self) -> Simulation {
        self.end.with_log(self.people.clone())
    }

    /// All that the director decided, in all weeks.
    pub fn decisions(&self) -> &[Decision] {
        &self.decisions
    }

    pub fn accounts(&self) -> Option<&Accounts> {
        self.accounts.as_ref()
    }

    pub fn summary(&self) -> Option<Summary> {
        let profit = self.accounts.as_ref();
        let profit = profit.map(|accounts| accounts.profit as f64 / 100.0);
        self.end.summary_with(self.colour_changes, profit)
    }
}

fn is_about_people(event: &Event) -> bool {
    matches!(
        event.what,
        What::Hired { .. } | What::Joins { .. } | What::Leaves { .. } | What::FewerLeft { .. }
    )
}

/// The money while the run goes on.
struct Books {
    carried: Carried,
    adding: Adding,
}

impl Books {
    fn new(run: &Simulation) -> Option<Books> {
        let numbers = &run.factory().numbers;
        numbers.money.as_ref()?;
        let bikes = run.all_bikes();
        Some(Books {
            carried: Carried::new(
                numbers.machine_steps.len(),
                bikes.len(),
                run.closes(),
                run.world(),
            ),
            adding: Adding::new(numbers, bikes, run.closes()),
        })
    }

    fn add(&mut self, run: &Simulation, events: &[Event]) {
        let numbers = &run.factory().numbers;
        let Some(money) = &numbers.money else {
            return;
        };
        let (bikes, changes) = (&run.floor().bikes, run.changes());
        let closes = run.closes();
        // A long run pays until its end.
        let carried = &mut self.carried;
        let entries = money.of_a_part(numbers, changes, bikes, events, None, closes, carried);
        let used = events.iter().filter_map(|event| match event.what {
            What::Used(used) => {
                let worth = run.world().worth(&used, event.minute);
                Some((bikes[used.bike].number, worth))
            }
            _ => None,
        });
        self.adding.add(&entries, used);
    }

    fn close(mut self, run: &Simulation) -> Accounts {
        let numbers = &run.factory().numbers;
        let (came, finished) = (run.came(), run.finish_minutes());
        if let Some(money) = &numbers.money {
            let entries = money.of_the_end(
                numbers,
                &run.floor().bikes,
                &came,
                &finished,
                &run.minutes_late(),
                Ends {
                    closes: run.closes(),
                    by_the_clock: true,
                },
                None,
                run.closes(),
                &self.carried,
            );
            self.adding.add(&entries, std::iter::empty());
        }
        let wages_change = self.carried.wages_change();
        self.adding
            .done(numbers, run.all_bikes(), &came, &finished, wages_change)
    }
}
