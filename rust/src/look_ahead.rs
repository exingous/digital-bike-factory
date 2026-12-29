//! THROWAWAY (E15-S10): a slow player that looks ahead. Not part of the program.
//!
//! At a choice it copies the run, draws a future of its own for each copy (`imagined`: nothing of
//! the real one stays), tries each answer on the same few futures, plays on with the expert rule and
//! takes the answer that earns the most on average.

use super::*;
use crate::luck::{Luck, number_of};
use crate::made_up::{LuckNumbers, MadeUpRun, WORKING_DAYS};
use crate::rules::Rule;
use crate::{buying, expert, made_up};

pub const KINDS: [&str; 13] = [
    "job", "waiting", "repair", "conversion", "express part", "call in", "stay", "buying",
    "seasonal people", "lessons", "carts", "helper", "next bike",
];

#[derive(Clone, Copy, Debug, PartialEq)]
pub enum Answer {
    Teach(Option<usize>),
    People(usize),
    Buy(u64, u64),
    Carts(bool),
    Help(bool),
    Convert(Option<usize>),
    Repair(Option<usize>),
    Job(Option<usize>),
}

/// How much to look, for each kind of choice.
pub struct Look {
    pub kind: usize,
    /// Every how manyth choice of this kind, roughly, and at most so many in a run.
    pub every: u64,
    pub at_most: usize,
}

pub struct Player {
    pub looks: Vec<Look>,
    pub futures: usize,
    /// Orders come for so many more days in an imagined future. 0: as long as in the real run.
    pub days: u64,
    /// It leaves the expert's answer only if the other one is better by so many standard errors.
    pub sure: f64,
}

#[derive(Default)]
pub struct Played {
    pub expert: f64,
    pub player: f64,
    /// Of each kind: choices met, looked at, answered otherwise than the expert rule.
    pub met: [usize; 13],
    pub looked: [usize; 13],
    pub changed: [usize; 13],
    pub examples: Vec<String>,
}

impl Simulation {
    /// The choice that waits now: its kind and what the expert rule says. The order of `play`.
    fn decision(&self, rule: &Rule) -> Option<(usize, Answer)> {
        let factory = &self.inputs.factory;
        let floor = &self.floor;
        Some(if let Some((job, who)) = self.could_learn() {
            (9, Answer::Teach(rule.who_learns(factory, floor, job, who)))
        } else if let Some(when) = self.to_plan() {
            (8, Answer::People(rule.seasonal_people(factory, floor, when)))
        } else if let Some(material) = self.to_buy() {
            let it = rule.buys(factory, floor, material);
            (7, Answer::Buy(it.by_express, it.normally))
        } else if self.asks_about_carts {
            (10, Answer::Carts(rule.lets_bikes_wait_beside(floor)))
        } else if let Some(help) = &self.help {
            let kind = match help {
                Help::Express(_) => 4,
                Help::Call(_) => 5,
                Help::Stay(_) => 6,
            };
            (kind, Answer::Help(rule.pays_for(factory, floor, help)))
        } else if !self.conversions.is_empty() {
            let it = rule.choose_conversion(factory, floor, &self.conversions);
            (3, Answer::Convert(it))
        } else if !self.repairs.is_empty() {
            let place = if self.may_wait() {
                rule.repair_or_wait(factory, floor, &self.repairs)
            } else {
                Some(rule.choose_repair(factory, floor, &self.repairs))
            };
            (2, Answer::Repair(place))
        } else if self.jobs.trios.is_empty() {
            return None;
        } else if self.may_start() {
            let kind = match &self.floor.loading {
                Some(loading) if loading.needs_people(factory) => 11,
                _ => 12,
            };
            (kind, Answer::Job(rule.choose_next_bike(factory, floor, &self.jobs)))
        } else if self.may_wait() {
            (0, Answer::Job(rule.job_or_wait(factory, floor, &self.jobs)))
        } else {
            (0, Answer::Job(Some(rule.choose_job(factory, floor, &self.jobs))))
        })
    }

    fn answer(&mut self, answer: Answer) -> Result<(), String> {
        match answer {
            Answer::Teach(who) => self.teach(who),
            Answer::People(people) => self.ask_for(people),
            Answer::Buy(by_express, normally) => self.buy(Purchase { by_express, normally }),
            Answer::Carts(yes) => self.say_for_carts(yes),
            Answer::Help(yes) => self.pay_for_help(yes),
            Answer::Convert(place) => self.convert(place),
            Answer::Repair(place) => self.send_mechanic(place),
            Answer::Job(place) => self.choose(place),
        }
    }

    /// The answers worth trying for this kind of choice, the expert's first. Fewer than 2: nothing to
    /// look at.
    fn answers(&self, rule: &Rule, kind: usize, theirs: Answer) -> Vec<Answer> {
        let factory = &self.inputs.factory;
        let floor = &self.floor;
        let Rule::Expert(settings) = rule else {
            return Vec::new();
        };
        let mut all = vec![theirs];
        let mut add = |one: Answer| {
            if !all.contains(&one) {
                all.push(one);
            }
        };
        match (kind, theirs) {
            (0, Answer::Job(Some(_))) | (11 | 12, _) => {
                if !matches!(theirs, Answer::Job(None)) {
                    for place in expert::best_jobs(settings, factory, floor, &self.jobs.trios, 4) {
                        add(Answer::Job(Some(place)));
                    }
                }
                if kind == 12 {
                    add(Answer::Job(None));
                }
            }
            (1, Answer::Job(Some(_))) => add(Answer::Job(None)),
            (1, Answer::Job(None)) => {
                add(Answer::Job(Some(rule.choose_job(factory, floor, &self.jobs))));
            }
            (2, _) => {
                for place in 0..self.repairs.len().min(5) {
                    add(Answer::Repair(Some(place)));
                }
                if self.may_wait() {
                    add(Answer::Repair(None));
                }
            }
            (3, _) => {
                add(Answer::Convert(None));
                let mut seen = Vec::new();
                for (place, one) in self.conversions.iter().enumerate() {
                    let this = one.kind(factory);
                    if !seen.contains(&this) && seen.len() < 6 {
                        seen.push(this);
                        add(Answer::Convert(Some(place)));
                    }
                }
            }
            (4..=6, Answer::Help(yes)) => add(Answer::Help(!yes)),
            (7, Answer::Buy(express, normal)) => {
                let material = self.to_buy[0];
                let simple = buying::simple_rule(factory, floor, material);
                add(Answer::Buy(0, 0));
                if express + normal == 0 {
                    add(Answer::Buy(0, simple.normally));
                    add(Answer::Buy(0, simple.normally * 2));
                    add(Answer::Buy(simple.by_express, simple.normally));
                } else {
                    add(Answer::Buy(express, normal * 2 + express));
                    add(Answer::Buy(express, normal / 2));
                    add(Answer::Buy(0, normal + express));
                    add(Answer::Buy(express * 2, normal));
                }
            }
            (8, Answer::People(people)) => {
                if let (Some(when), Some(rules)) = (self.to_plan(), &factory.numbers.seasonal) {
                    let most = rules.shifts[when.shift].people.len();
                    for other in [0, people.saturating_sub(2), (people + 2).min(most), most] {
                        add(Answer::People(other));
                    }
                }
            }
            (9, _) => {
                add(Answer::Teach(None));
                for place in 0..self.could_learn.len().min(4) {
                    add(Answer::Teach(Some(place)));
                }
            }
            (10, Answer::Carts(yes)) => add(Answer::Carts(!yes)),
            _ => {}
        }
        all
    }

    /// A copy of this run at the same moment, with a future of its own: orders, step times,
    /// breakdowns, illnesses, how long running jobs still take, who needs which reputation. What has
    /// happened stays. It knows speeds only as far as they are learned.
    pub fn imagined(&self, numbers: &LuckNumbers, name: &str, days: u64) -> Simulation {
        let mut copy = self.clone();
        let inputs = Arc::make_mut(&mut copy.inputs);
        let now = self.floor.now;
        let today = now / MINUTES_PER_DAY;
        // Where shifts end, the rest of the minute has not happened yet.
        let after = if self.shifts_end { now.saturating_sub(1) } else { now };
        inputs.learning = None;

        let mut made = MadeUpRun::imagined(numbers, name, self.floor.season, 3 * WORKING_DAYS);
        let last_order_day = if days == 0 { u64::MAX } else { today + days };
        made.orders.retain(|order| {
            let release = order.each.release;
            release > after && release / MINUTES_PER_DAY <= last_order_day
        });

        // The bikes that are here stay. All others are new.
        let here = self.floor.bikes.len();
        let mut coming: Vec<Bike> = inputs.coming[..here].to_vec();
        let used = coming.iter().map(|bike| bike.number + 1).max().unwrap_or(0);
        let steps = factory_steps(&inputs.factory);
        let new: Vec<(Order, f64)> = made
            .orders
            .iter()
            .flat_map(|order| {
                (0..order.quantity).map(|_| (order.each.clone(), order.needs_reputation))
            })
            .collect();
        let percents = made_up::step_times(
            used + new.len(),
            steps,
            numbers.step_time_variation_percent,
            name,
        );
        let mut last: BTreeMap<Order, usize> = BTreeMap::new();
        for (place, bike) in coming.iter().enumerate() {
            last.insert(bike.order.clone(), place);
        }
        let mut needs = vec![0.0; used];
        for bike in &coming {
            needs[bike.number] = inputs.needs_reputation.get(bike.number).copied().unwrap_or(0.0);
        }
        for (place, (order, its_need)) in new.into_iter().enumerate() {
            let state = state_from(&inputs.factory, &order, 0, order.release);
            let same_order_before = last.insert(order.clone(), here + place);
            needs.push(its_need);
            coming.push(Bike {
                number: used + place,
                order,
                same_order_before,
                has_material_until: 0,
                state,
            });
        }
        inputs.coming = coming;
        inputs.needs_reputation = needs;
        inputs.percents = percents;

        inputs.breakdowns.truncate(self.breakdowns_past);
        let fresh = made.breakdowns.iter().filter(|it| it.minute > after);
        inputs.breakdowns.extend(fresh.cloned());

        // Who is ill today is seen, not for how much longer.
        if let Some(rules) = &numbers.illness {
            let (shortest, longest) = rules.working_days;
            let mut luck = Luck::of(&format!("how long the ill stay away in {name}"));
            inputs.illnesses.retain(|it| it.first_day <= today);
            for illness in &mut inputs.illnesses {
                if illness.includes(today) {
                    let so_far = today - illness.first_day + 1;
                    illness.days = luck.between(so_far.max(shortest), longest.max(so_far));
                }
            }
            let later = made.illnesses.iter().filter(|it| it.first_day > today);
            inputs.illnesses.extend(later.cloned());
        }

        let percents = &inputs.percents;
        for job in &mut copy.running {
            let number = copy.floor.bikes[job.trio.bike].number;
            let planned = job.trio.planned_minutes;
            let begins = !matches!(job.bike_before, BikeState::Paused { .. });
            let percent = if begins { percents[number][job.trio.step] } else { 100 };
            let end = job.work_starts + real_minutes(planned, percent);
            job.end = end.max(now + 1);
            let minutes = job.end - job.work_starts;
            job.minutes_of_first = minutes;
            for other in &mut job.others {
                other.2 = minutes;
            }
        }
        copy
    }

    /// Changes all that really comes later, in another way than `imagined` does, for the proof that
    /// the player sees none of it.
    fn tamper(&self) -> Simulation {
        let mut copy = self.clone();
        let inputs = Arc::make_mut(&mut copy.inputs);
        let now = self.floor.now;
        let today = now / MINUTES_PER_DAY;
        let after = if self.shifts_end { now.saturating_sub(1) } else { now };
        let here = self.floor.bikes.len();
        let mut left = 0;
        // Every other bike to come never comes, and the others are due a day later.
        let mut needs = Vec::new();
        let mut coming = Vec::new();
        for (place, mut bike) in std::mem::take(&mut inputs.coming).into_iter().enumerate() {
            if place >= here {
                left += 1;
                if left % 2 == 1 {
                    continue;
                }
                bike.order.deadline += MINUTES_PER_DAY;
                bike.same_order_before = None;
            }
            needs.push(inputs.needs_reputation.get(bike.number).copied().unwrap_or(0.0));
            // A number is a place among all that come: the bikes that are here keep theirs.
            if place >= here {
                bike.number = coming.len();
            }
            coming.push(bike);
        }
        inputs.coming = coming;
        inputs.needs_reputation = needs;
        for row in &mut inputs.percents {
            row.fill(190);
        }
        inputs.breakdowns.truncate(self.breakdowns_past);
        for day in today + 1..today + 8 {
            inputs.breakdowns.push(Breakdown {
                minute: day * MINUTES_PER_DAY + 30,
                machine: (day % self.floor.machines.len() as u64) as usize,
                size: 0,
                hands_on_minutes: 600,
                wait_for_part_minutes: 600,
            });
        }
        inputs.breakdowns.retain(|it| it.minute < inputs.closes && it.minute > 0);
        for illness in &mut inputs.illnesses {
            if illness.includes(today) {
                illness.days += 6;
            } else if illness.first_day > today {
                illness.first_day += 2;
            }
        }
        for job in &mut copy.running {
            job.end += 500;
        }
        let _ = after;
        copy
    }

    fn earns(mut self, rule: &Rule, answer: Answer) -> Result<f64, String> {
        self.answer(answer)?;
        self.play(rule, None)?;
        self.profit().ok_or("no profit at the end".into())
    }
}

fn factory_steps(factory: &Factory) -> usize {
    factory.numbers.base_minutes[0].len()
}

/// What each answer earns in each future: `[future][answer]`.
fn try_all(
    run: &Simulation,
    rule: &Rule,
    numbers: &LuckNumbers,
    name: &str,
    answers: &[Answer],
    player: &Player,
) -> Result<Vec<Vec<f64>>, String> {
    (0..player.futures)
        .map(|future| {
            let base = run.imagined(numbers, &format!("{name}, future {future}"), player.days);
            answers
                .iter()
                .map(|&answer| base.clone().earns(rule, answer))
                .collect()
        })
        .collect()
}

/// The answer with the best average, if it is surely enough better than the expert's (the first).
fn best(earned: &[Vec<f64>], sure: f64) -> (usize, f64) {
    let n = earned.len() as f64;
    let (mut place, mut gain) = (0, 0.0);
    for answer in 1..earned[0].len() {
        let more: Vec<f64> = earned.iter().map(|one| one[answer] - one[0]).collect();
        let mean = more.iter().sum::<f64>() / n;
        let spread = more.iter().map(|it| (it - mean) * (it - mean)).sum::<f64>();
        let error = if n > 1.0 { (spread / (n - 1.0) / n).sqrt() } else { 0.0 };
        if mean > gain && mean > sure * error {
            (place, gain) = (answer, mean);
        }
    }
    (place, gain)
}

/// A way to run one day: other settings of the expert rule, or a lesson at one step for whoever can.
pub struct Variant {
    pub rule: Rule,
    pub teach: Option<usize>,
}

impl Simulation {
    /// What this variant says to the choice that waits.
    fn says(&self, variant: &Variant) -> Option<Answer> {
        let (kind, theirs) = self.decision(&variant.rule)?;
        let is_its_step = self
            .could_learn()
            .is_some_and(|(job, _)| Some(job.step) == variant.teach);
        Some(if kind == 9 && is_its_step {
            Answer::Teach(Some(0))
        } else {
            theirs
        })
    }

    fn play_until(&mut self, variant: &Variant, minute: u64) -> Result<(), String> {
        while self.floor.now < minute
            && let Some(answer) = self.says(variant)
        {
            self.answer(answer)?;
        }
        Ok(())
    }
}

impl Player {
    /// Each morning it tries every variant for that day on imagined futures, plays on with the
    /// expert rule, and runs the real day with the best one. The first variant is the expert rule.
    pub fn play_mornings(
        &self,
        start: &Simulation,
        variants: &[Variant],
        numbers: &LuckNumbers,
        run_name: &str,
    ) -> Result<Played, String> {
        let rule = &variants[0].rule;
        let mut played = Played::default();
        let mut plain = start.clone();
        plain.play(rule, None)?;
        played.expert = plain.profit().ok_or("no profit")?;

        let mut run = start.clone();
        let (mut today, mut current) = (u64::MAX, 0);
        while run.says(&variants[current]).is_some() {
            let day = run.floor.now / MINUTES_PER_DAY;
            if day != today && day < 3 * WORKING_DAYS + 2 {
                today = day;
                let tomorrow = (day + 1) * MINUTES_PER_DAY;
                let name = format!("look ahead in {run_name}, morning {day}");
                let mut earned = Vec::new();
                for future in 0..self.futures {
                    let name = format!("{name}, future {future}");
                    let base = run.imagined(numbers, &name, self.days);
                    let mut row = Vec::new();
                    for variant in variants {
                        let mut copy = base.clone();
                        copy.play_until(variant, tomorrow)?;
                        copy.play(rule, None)?;
                        row.push(copy.profit().ok_or("no profit")?);
                    }
                    earned.push(row);
                }
                let (place, gain) = best(&earned, self.sure);
                current = place;
                played.met[0] += 1;
                played.looked[0] += 1;
                if place > 0 {
                    played.changed[0] += 1;
                    played.examples.push(format!("{place}|{gain:.0}|day={day}"));
                }
            }
            let answer = run.says(&variants[current]).ok_or("no choice")?;
            run.answer(answer)?;
        }
        played.player = run.profit().ok_or("no profit")?;
        Ok(played)
    }

    fn look_of(&self, kind: usize) -> Option<&Look> {
        self.looks.iter().find(|look| look.kind == kind)
    }

    /// One run, played with looking ahead. `tried`: see `proof`.
    pub fn play(
        &self,
        start: &Simulation,
        rule: &Rule,
        numbers: &LuckNumbers,
        run_name: &str,
    ) -> Result<Played, String> {
        let mut played = Played::default();
        let mut plain = start.clone();
        plain.play(rule, None)?;
        played.expert = plain.profit().ok_or("no profit")?;

        let mut run = start.clone();
        let mut count = 0u64;
        while let Some((kind, theirs)) = run.decision(rule) {
            count += 1;
            let mut taken = theirs;
            // Waiting is its own kind at the same moment as the choice of a job.
            let waits = kind == 0 && run.may_wait();
            for kind in [Some(kind), waits.then_some(1)].into_iter().flatten() {
                played.met[kind] += 1;
                let Some(look) = self.look_of(kind) else {
                    continue;
                };
                let name = format!("look ahead in {run_name} at {count} {}", KINDS[kind]);
                // Waiting is only a question where the expert waits or would change a colour.
                let changes_colour = match theirs {
                    Answer::Job(Some(place)) => run.jobs.trios[place].paint_change_minutes > 0,
                    _ => true,
                };
                if (kind == 1 && !changes_colour)
                    || played.looked[kind] >= look.at_most
                    || number_of(&name) % look.every != 0
                    || taken != theirs
                {
                    continue;
                }
                let answers = run.answers(rule, kind, theirs);
                if answers.len() < 2 {
                    continue;
                }
                played.looked[kind] += 1;
                let earned = try_all(&run, rule, numbers, &name, &answers, self)?;
                let (place, gain) = best(&earned, self.sure);
                if place > 0 {
                    taken = answers[place];
                    played.changed[kind] += 1;
                    if played.examples.len() < 400 {
                        let what = run.describe(theirs, taken);
                        played.examples.push(format!("{kind}|{gain:.0}|{what}"));
                    }
                }
            }
            run.answer(taken)?;
        }
        played.player = run.profit().ok_or("no profit")?;
        Ok(played)
    }

    /// At the choices it would look at: (looked, its numbers were the same after `tamper`, the same
    /// for a player that sees the real future).
    pub fn proof(
        &self,
        start: &Simulation,
        rule: &Rule,
        numbers: &LuckNumbers,
        run_name: &str,
    ) -> Result<(usize, usize, usize), String> {
        let (mut looked, mut same, mut cheat_same) = (0, 0, 0);
        let mut seen = [0usize; 13];
        let mut run = start.clone();
        let mut count = 0u64;
        while let Some((kind, theirs)) = run.decision(rule) {
            count += 1;
            if let Some(look) = self.look_of(kind) {
                let name = format!("look ahead in {run_name} at {count} {}", KINDS[kind]);
                let answers = run.answers(rule, kind, theirs);
                if seen[kind] < look.at_most
                    && number_of(&name) % look.every == 0
                    && answers.len() >= 2
                {
                    seen[kind] += 1;
                    looked += 1;
                    let other = run.tamper();
                    let one = try_all(&run, rule, numbers, &name, &answers, self)?;
                    let two = try_all(&other, rule, numbers, &name, &answers, self)?;
                    same += usize::from(one == two);
                    let real = |run: &Simulation| -> Result<Vec<f64>, String> {
                        let each = answers.iter().map(|&a| run.clone().earns(rule, a));
                        each.collect()
                    };
                    cheat_same += usize::from(real(&run)? == real(&other)?);
                }
            }
            run.answer(theirs)?;
        }
        Ok((looked, same, cheat_same))
    }
}

impl Simulation {
    /// Places in the factory file, for Python to put names to.
    fn describe(&self, theirs: Answer, taken: Answer) -> String {
        let now = self.floor.now;
        let (day, clock) = (now / MINUTES_PER_DAY, now % MINUTES_PER_DAY);
        let job = |answer: Answer| match answer {
            Answer::Job(Some(place)) => {
                let trio = self.jobs.trios[place];
                let order = &self.floor.bikes[trio.bike].order;
                let left = (order.deadline as i64 - now as i64) / 60;
                format!(
                    "job(worker={},machine={},step={},model={},rush={},hours_to_deadline={},minutes={},paint_change={})",
                    trio.worker, trio.machine, trio.step, order.model, order.rush, left,
                    trio.planned_minutes, trio.paint_change_minutes
                )
            }
            Answer::Job(None) => "wait".into(),
            Answer::Convert(Some(place)) => {
                let it = self.conversions[place];
                format!("convert(machine={},from={},to={})", it.machine, it.from, it.to)
            }
            Answer::Repair(Some(place)) => {
                let it = self.repairs[place];
                format!(
                    "repair(mechanic={},machine={},step={},minutes={})",
                    it.mechanic, it.machine, self.floor.machines[it.machine].step, it.minutes_left
                )
            }
            Answer::Teach(Some(place)) => format!("teach(worker={})", self.could_learn[place]),
            other => format!("{other:?}"),
        };
        let about = match (&self.help, self.to_buy.first(), self.to_plan.first()) {
            (Some(help), ..) => {
                let machine = help.machine();
                format!(" help(machine={},step={})", machine, self.floor.machines[machine].step)
            }
            (None, Some(material), _) if matches!(theirs, Answer::Buy(..)) => {
                let there = self.floor.stock[*material].there;
                format!(" material={material} there={there}")
            }
            (None, _, Some(when)) if matches!(theirs, Answer::People(_)) => {
                format!(" shift={} week={}", when.shift, when.week)
            }
            _ => String::new(),
        };
        format!("day={day} minute={clock}{about}|{}|{}", job(theirs), job(taken))
    }
}
