//! Which machine to buy or to sell first (D-059). Every purchase and every sale is tried: the same weeks are
//! played with it and without it. The best one stays if it clearly pays. Then all are tried again with that
//! machine there, until the money is spent or the best one doesn't clearly pay any more.
//!
//! **What a machine is worth.** It is there, or gone, from the first day of a run. So the difference between
//! the two is what it brings in a week, however long the run is. Its price comes in by what it wears off
//! (`changes.rs`): one of $35,000 that wears off $550 a week lasts 64 weeks.
//! - Bought: what it brings, less what it wears off. That is more than nothing only if the machine brings its
//!   price before it is worn out.
//! - Sold: the money for it, spread over the weeks that it would still have lasted, less what it no longer
//!   brings. So a sale that only looks good because a run is short never pays (D-072).
//!
//! **Which weeks.** Whoever tries 20 things finds a lucky one. So some runs only choose the best, and others
//! judge if it clearly pays. Only what these say is shown. Both are a whole year: each part of it comes as often, from the
//! quietest seasons to the busiest.
//!
//! Like a training it doesn't play by itself, because many cores have to share that: `games` is how many it
//! needs now, `play` plays one of them, and `go_on` gets how all of them ended.

use crate::changes::{self, Doing, Kind as Machine, do_the_same};
use crate::check::drawing_of;
use crate::factory::{Factory, FactoryNumbers};
use crate::made_up::{Kind, LuckNumbers, MadeUpRun, Pool, WEEKS, WORKING_DAYS};
use crate::map::{self, Square, signs_in};
use crate::money::Reason;
use crate::rules::Rule;
use crate::seasons::USUAL;
use crate::value::{Value, entries};

/// The first tuning run that chooses, and the first that judges. Nothing was ever tuned on them.
const FIRST_RUNS: [u64; 2] = [20_001, 30_001];

/// The seasons are cut into so many parts, from the quietest to the busiest.
const PARTS_OF_A_YEAR: u64 = 4;

/// With more, whoever runs the factory would have to learn it again first (D-060).
const MOST_CHANGES: usize = 4;

/// These depend on how long a run is.
const PRICES: [Reason; 4] = [
    Reason::MachineBought,
    Reason::WorthOfBought,
    Reason::MachineSold,
    Reason::WorthOfSold,
];

pub struct Advice {
    /// As in the file of the boss.
    offers: Vec<Value>,
    /// That file, but every machine is delivered at once and money doesn't matter.
    file: Value,
    factory: FactoryNumbers,
    luck: LuckNumbers,
    rule: Rule,
    /// Those that choose, then those that judge.
    runs: [Vec<u64>; 2],
    is_judged: bool,
    /// In cents.
    money_left: u64,
    /// What was found, one after the other. It stays in the factory while the next one is looked for.
    found: Vec<Try>,
    tries: Vec<Try>,
    /// Who plays now beside the factory without any try, by the places in `tries`.
    playing: Vec<usize>,
    /// What the runs that choose like best.
    best: Option<usize>,
    /// All that was tried first, as the runs that judge see it.
    table: Vec<Value>,
}

/// One machine more or one less.
#[derive(Clone)]
struct Try {
    /// As the boss would say it, see `changes.rs`.
    sentence: String,
    /// The offer, or the machine that is sold, as in the file.
    what: Value,
    is_sale: bool,
    machine: Machine,
    extra: Gain,
}

/// More profit a week. Over endlessly many weeks it would be within that margin, 95 times out of 100. Whole
/// dollars, or whatever the file counts in, and the margin rounded up: so everybody sees from the two numbers
/// what is clear and what is a tie.
#[derive(Clone, Copy, Default)]
pub(crate) struct Gain {
    pub average: f64,
    pub margin: f64,
}

impl Gain {
    /// Run by run: a hard week is hard for both, and that cancels out. `beside` comes in each week too.
    pub fn of(with_it: &[f64], without: &[f64], beside: f64) -> Gain {
        let Gain { average, margin } = Gain::not_rounded(with_it, without);
        Gain {
            average: (average + beside).round(),
            // The last digits of a sum are never exact, and must not become a whole dollar.
            margin: (margin - 1e-6).ceil().max(0.0),
        }
    }

    pub fn not_rounded(with_it: &[f64], without: &[f64]) -> Gain {
        let gaps = with_it.iter().zip(without).map(|(with, not)| with - not);
        let gaps: Vec<f64> = gaps.collect();
        let how_many = gaps.len() as f64;
        let average = gaps.iter().sum::<f64>() / how_many;
        let squares = gaps.iter().map(|gap| (gap - average) * (gap - average));
        let spread = (squares.sum::<f64>() / (how_many - 1.0)).sqrt();
        // Student's t: 1.96 for endlessly many runs, 2.04 for 32.
        let margins_wide = 1.96 + 2.4 / (how_many - 1.0);
        let margin = margins_wide * spread / how_many.sqrt();
        Gain { average, margin }
    }

    fn clearly_pays(self) -> bool {
        self.average > self.margin
    }

    fn clearly_costs(self) -> bool {
        self.average < -self.margin
    }
}

impl Try {
    fn price(&self) -> f64 {
        self.machine.price as f64 / 100.0
    }

    fn sold_for(&self) -> f64 {
        self.machine.sold_for as f64 / 100.0
    }

    /// In a week.
    fn wears_off(&self) -> f64 {
        (self.machine.wears_off_in_a_day * WORKING_DAYS) as f64 / 100.0
    }

    /// What each week brings beside the work of the factory.
    fn beside(&self) -> f64 {
        match self.is_sale {
            // It would still last price / wears_off weeks.
            true => self.sold_for() * self.wears_off() / self.price(),
            false => -self.wears_off(),
        }
    }

    /// From the order on. `None`: never, or it isn't clear.
    fn weeks_until_paid_back(&self) -> Option<f64> {
        if !self.extra.clearly_pays() {
            return None;
        }
        let work_brings = self.extra.average - self.beside();
        let weeks = match self.is_sale {
            // One gets less for it than it costs new, but it doesn't wear off any more.
            true => (self.price() - self.sold_for()) / (self.wears_off() + work_brings),
            false => self.weeks_until_it_is_there() + self.price() / work_brings,
        };
        Some(weeks.ceil())
    }

    fn weeks_until_it_is_there(&self) -> f64 {
        self.what.at("there_after_working_days").number() / WORKING_DAYS as f64
    }

    /// In cents.
    fn needs(&self) -> u64 {
        if self.is_sale { 0 } else { self.machine.price }
    }

    fn for_the_reader(&self, money_left: u64) -> Value {
        entries! {
            "is_sale": self.is_sale, "name": self.what.at("id").text(), "sentence": &*self.sentence,
            "price": self.price(), "sold_for": self.sold_for(),
            "is_too_expensive": self.needs() > money_left,
            "extra": self.extra.average, "margin": self.extra.margin,
            "pays": self.extra.clearly_pays(), "costs": self.extra.clearly_costs(),
            "wears_off": self.wears_off().round(), "weeks_until_it_is_there": self.weeks_until_it_is_there(),
            "weeks_until_paid_back": self.weeks_until_paid_back(),
        }
    }
}

impl Advice {
    /// `factory` and `luck` are the numbers of this file. `judging`: how many runs judge, and half as many
    /// choose.
    pub fn new(
        file: &Value,
        factory: FactoryNumbers,
        luck: LuckNumbers,
        rule: Rule,
        judging: usize,
    ) -> Result<Advice, String> {
        let offers = file.at("machines_to_buy").list().to_vec();
        if offers.is_empty() {
            return Err("no machine is offered: the file has no \"machines_to_buy\"".into());
        }
        let at_once = offers.iter();
        let at_once = at_once.map(|offer| offer.with("there_after_working_days", 0.0));
        let at_once: Vec<Value> = at_once.collect();
        let [choose, judge] = FIRST_RUNS;
        let mut advice = Advice {
            offers,
            file: file
                .with("machines_to_buy", at_once)
                .with("money_to_invest", 1e12)
                .with("planned_changes", Vec::new()),
            factory,
            rule,
            runs: [
                a_year(&luck, choose, judging.div_ceil(2)),
                a_year(&luck, judge, judging),
            ],
            luck,
            is_judged: false,
            money_left: changes::in_cents(file.at("money_to_invest")),
            found: Vec::new(),
            tries: Vec::new(),
            playing: Vec::new(),
            best: None,
            table: Vec::new(),
        };
        advice.tries = advice.all_tries();
        advice.playing = (0..advice.tries.len()).collect();
        Ok(advice)
    }

    fn runs_now(&self) -> &[u64] {
        &self.runs[usize::from(self.is_judged)]
    }

    pub fn games(&self) -> usize {
        (1 + self.playing.len()) * self.runs_now().len()
    }

    /// Plays the game with this place, from 0. What the factory earned a week, without prices of machines.
    pub fn play(&self, place: usize) -> Result<f64, String> {
        let runs = self.runs_now();
        let (who, run) = (place / runs.len(), runs[place % runs.len()]);
        // The first one is the factory without any try.
        let the_try = who.checked_sub(1).map(|who| &self.tries[self.playing[who]]);
        let file = self.with_changes(the_try.map(|it| &*it.sentence));
        // `true`: as in a training, no test run can be made here.
        let days = WEEKS * WORKING_DAYS;
        let made_up = MadeUpRun::new(&self.luck, Pool::Tuning, run, Kind::Normal, days, true)?;
        let mut played = made_up.start_as_planned(Factory::new(self.factory.clone())?, &file)?;
        played.play(&self.rule, None)?;
        let entries = played.entries().ok_or("a run without money")?;
        let entries = entries.iter().filter(|it| !PRICES.contains(&it.reason));
        let cents: i64 = entries.map(|entry| entry.cents).sum();
        Ok(cents as f64 / 100.0 / WEEKS as f64)
    }

    /// `earned` is what each game earned, in the order of their places. Gives the advice when it is over.
    pub fn go_on(&mut self, earned: &[f64]) -> Result<Option<Value>, String> {
        if earned.len() != self.games() {
            let (came, needed) = (earned.len(), self.games());
            return Err(format!("{came} games were played, but {needed} are needed"));
        }
        let (without, with_it) = earned.split_at(self.runs_now().len());
        for (&place, earned) in self.playing.iter().zip(with_it.chunks(without.len())) {
            let one = &mut self.tries[place];
            one.extra = Gain::of(earned, without, one.beside());
        }
        self.is_judged = !self.is_judged;
        if self.is_judged {
            self.best = self.best_of_all();
            // The first time all are judged, for the table. Later only the best one is.
            if !self.table.is_empty() {
                self.playing = self.best.into_iter().collect();
            }
            let is_over = self.playing.is_empty();
            return Ok(is_over.then(|| self.for_the_reader(None)));
        }
        if self.table.is_empty() {
            let tries = self.tries.iter();
            self.table = tries.map(|it| it.for_the_reader(self.money_left)).collect();
        }
        let Some(best) = self.best.map(|place| self.tries[place].clone()) else {
            return Ok(Some(self.for_the_reader(None)));
        };
        if !best.extra.clearly_pays() {
            return Ok(Some(self.for_the_reader(Some(&best))));
        }
        self.money_left -= best.needs();
        if best.is_sale {
            self.money_left += best.machine.sold_for;
        }
        self.found.push(best);
        self.tries = self.all_tries();
        self.playing = (0..self.tries.len()).collect();
        let is_over = self.playing.is_empty() || self.found.len() == MOST_CHANGES;
        Ok(is_over.then(|| self.for_the_reader(None)))
    }

    /// The one that earns the most, of those that there is money for. It doesn't have to be clear yet: this is
    /// only a guess, and the runs that judge have the last word.
    fn best_of_all(&self) -> Option<usize> {
        let tries = self.tries.iter().enumerate();
        let good = tries.filter(|(_, it)| it.extra.average > 0.0 && it.needs() <= self.money_left);
        let best = good.max_by(|(_, a), (_, b)| a.extra.average.total_cmp(&b.extra.average));
        best.map(|(place, _)| place)
    }

    /// `only_looked_good`: the best one of the runs that choose, if those that judge don't confirm it.
    fn for_the_reader(&self, only_looked_good: Option<&Try>) -> Value {
        let found = self.found.iter().map(|it| it.for_the_reader(u64::MAX));
        entries! {
            "found": found.collect::<Vec<_>>(),
            "there_may_be_more": self.found.len() == MOST_CHANGES,
            "only_looked_good": only_looked_good.map(|it| it.for_the_reader(u64::MAX)),
            "money_left": self.money_left as f64 / 100.0,
            "tried": self.table.clone(),
            "chosen_on": self.runs[0].len(), "judged_on": self.runs[1].len(),
            "orders_vary": self.luck.orders_vary.is_some(),
        }
    }

    /// The factory with what was found until now, and with this too.
    fn with_changes(&self, sentence: Option<&str>) -> Value {
        let found = self.found.iter().map(|it| &*it.sentence);
        let all = found.chain(sentence).map(Value::from).collect::<Vec<_>>();
        self.file.with("planned_changes", all)
    }

    /// One more of each machine on offer, and one less of each kind that is there. Nobody sells a machine to
    /// buy it again, or the other way round (D-072).
    fn all_tries(&self) -> Vec<Try> {
        let is_turned_back = |what: &Value, is_sale: bool| {
            let mut found = self.found.iter();
            found.any(|it| it.is_sale != is_sale && do_the_same(&it.what, what))
        };
        // A purchase that brought nothing can pay now: the bikes wait somewhere else since the last one. But
        // who misses a machine doesn't miss it less in a factory that builds more.
        let is_missed = |what: &Value| {
            let mut before = self.tries.iter();
            before.any(|it| it.is_sale && it.what == *what && it.extra.clearly_costs())
        };
        let offers = self.offers.iter();
        let offers = offers.filter(|offer| !is_turned_back(offer, false));
        let mut tries: Vec<Try> = offers.filter_map(|offer| self.buying(offer)).collect();

        let is_sold = |it: &Value| self.found.iter().any(|one| one.is_sale && one.what == *it);
        let mut kinds: Vec<&Value> = Vec::new();
        for machine in self.file.at("machines").list().iter().rev() {
            if is_sold(machine) || kinds.iter().any(|kind| do_the_same(kind, machine)) {
                continue;
            }
            kinds.push(machine);
            if !is_turned_back(machine, true) && !is_missed(machine) {
                let sentence = format!("day 1: sell {}", machine.at("id").text());
                tries.extend(self.if_possible(sentence, machine));
            }
        }
        tries
    }

    /// `None`: there is no place for it.
    fn buying(&self, offer: &Value) -> Option<Try> {
        let name = offer.at("id").text();
        let sentence = |place| format!("day 1: buy {name}{place}");
        let mut places = self.places_for(offer.at("step").text()).into_iter();
        places.find_map(|place| self.if_possible(sentence(place), offer))
    }

    /// The free squares, those first that are the closest to where the bikes wait for this step. The first one
    /// that is possible is good enough: no other place was measurably better (research_notes/machine-choice).
    fn places_for(&self, step: &str) -> Vec<String> {
        let Some(drawing) = drawing_of(&self.file) else {
            return vec![String::new()]; // without a map nothing has a place
        };
        let rows = signs_in(&drawing.rows);
        let with_this = |sign: &str| -> Vec<Square> {
            let squares = rows.iter().enumerate();
            let all = squares.flat_map(|(r, row)| (0..row.len()).map(move |c| (r, c)));
            all.filter(|&(r, c)| rows[r][c] == sign).collect()
        };
        let letter = drawing.steps.iter().find(|(_, name)| name == step);
        let area = letter.map_or(Vec::new(), |(letter, _)| with_this(&letter.to_lowercase()));
        let mut free = with_this(map::AISLE);
        if let Some(&(row, column)) = area.first() {
            free.sort_by_key(|&(r, c)| r.abs_diff(row) + c.abs_diff(column));
        }
        let in_words = |(r, c): Square| format!(" for row {}, column {}", r + 1, c + 1);
        free.into_iter().map(in_words).collect()
    }

    /// `None`: it can't be done, like the sale of the last machine for a step.
    fn if_possible(&self, sentence: String, what: &Value) -> Option<Try> {
        let file = self.with_changes(Some(&sentence));
        let changes = changes::read(&file, &changes::planned_in(&file), (1, 1), "nobody");
        let change = changes.ok()?.pop()?;
        Some(Try {
            sentence,
            what: what.clone(),
            is_sale: matches!(change.doing, Doing::Sell { .. }),
            machine: change.about,
            extra: Gain::default(),
        })
    }
}

/// So many tuning runs from number `first` on, with as many quiet seasons as busy ones.
pub(crate) fn a_year(luck: &LuckNumbers, first: u64, how_many: usize) -> Vec<u64> {
    let mut room = [how_many.div_ceil(PARTS_OF_A_YEAR as usize); PARTS_OF_A_YEAR as usize];
    let fits = |run: &u64| {
        let Some(vary) = &luck.orders_vary else {
            return true;
        };
        let (lowest, seasons) = (USUAL - vary.season_percent, 2 * vary.season_percent + 1);
        if seasons < PARTS_OF_A_YEAR {
            return true; // they are all the same, or nearly
        }
        let season = vary.season(&Pool::Tuning.whose(*run));
        let room = &mut room[((season - lowest) * PARTS_OF_A_YEAR / seasons) as usize];
        let is_free = *room > 0;
        *room = room.saturating_sub(1);
        is_free
    };
    (first..).filter(fits).take(how_many).collect()
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::made_up::DueAfter;
    use crate::seasons::OrdersVary;

    #[test]
    fn no_run_that_chooses_also_judges_and_quiet_seasons_come_as_often_as_busy_ones() {
        let days = (10.0, 15.0);
        let luck = LuckNumbers {
            models: 1,
            colours: 1,
            steps: 1,
            open_minutes: 960,
            bikes_per_day: 200,
            orders_by_size: vec![(1, 1)],
            percent_on_monday_morning: 70.0,
            last_arrival: 840,
            rush_percent: 0.0,
            due_after_working_days: DueAfter {
                calm: days,
                normal: days,
                hard: days,
                rush: days,
            },
            step_time_variation_percent: 0.0,
            machines: 1,
            breakdowns: Vec::new(),
            // From 60% to 140% of the usual orders (D-072).
            orders_vary: Some(OrdersVary {
                season_percent: 40,
                week_percent: 15,
                model_times: 2.0,
            }),
            illness: None,
        };
        let [choose, judge] = FIRST_RUNS;
        let (choosing, judging) = (a_year(&luck, choose, 500), a_year(&luck, judge, 1000));
        assert!(choosing.iter().all(|run| !judging.contains(run)));

        // Even in a short year: a fourth of 32 runs in each fourth of the seasons.
        let vary = luck.orders_vary.as_ref().unwrap();
        let short = a_year(&luck, choose, 32);
        let seasons = short
            .iter()
            .map(|&run| vary.season(&Pool::Tuning.whose(run)));
        let seasons: Vec<u64> = seasons.collect();
        for part in [60..=80, 81..=100, 101..=120, 121..=140] {
            let how_many = seasons.iter().filter(|season| part.contains(*season));
            assert_eq!(how_many.count(), 8, "{part:?} of {seasons:?}");
        }
    }
}
