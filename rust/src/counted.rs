//! What is counted of a run that is over: who was busy, the jams, the rides, the breakdowns and the
//! warehouse. The terminal and the page ask once for all of it and only print or draw it.

use crate::changes::Now;
use crate::factory::{FactoryNumbers, MINUTES_PER_DAY, Shift};
use crate::floor::{Bike, BikeState};
use crate::made_up::WORKING_DAYS;
use crate::numbers::list;
use crate::simulator::{Event, What};
use crate::value::{Value, entries};
use std::collections::{HashMap, HashSet};

/// From this minute to that one.
type Span = (u64, u64);

/// A run that is over. Machines, steps and materials are their places in the factory file.
pub struct Run<'a> {
    pub factory: &'a FactoryNumbers,
    pub log: &'a [Event],
    /// All bikes of the run. The log knows a bike by its place in here.
    pub bikes: &'a [Bike],
    /// The last closing time of the run.
    pub closes: u64,
}

/// One bike that stayed on its machine because the area before its next step was full, or the exit spot
/// was taken.
struct Block {
    machine: usize,
    /// `None`: it had a place, but the exit spot was taken, because no cart had come.
    before: Option<usize>,
    span: Span,
    /// The span without the times when the machine was broken, or when another bike that was on it
    /// together with this one counts already.
    stood_still: Vec<Span>,
    /// Which jam it is part of. Bikes that had no place before the same step, or all those that no cart
    /// came for, together or one after the other without a minute in between, are one jam.
    jam: usize,
}

/// One breakdown. `part_wait + mechanic_wait + work` is the whole time the machine was out, until it was
/// repaired or the run ended.
struct Downtime {
    machine: usize,
    size: usize,
    broke: u64,
    /// When a mechanic first arrived.
    came: Option<u64>,
    repaired: Option<u64>,
    part_wait: u64,
    /// The part is there, but no mechanic is on it: also after a shift ended.
    mechanic_wait: u64,
    /// Hands-on work done.
    work: u64,
    work_needed: u64,
    visits: usize,
}

impl Downtime {
    fn span(&self) -> Span {
        let out = self.part_wait + self.mechanic_wait + self.work;
        (self.broke, self.broke + out)
    }
}

impl Run<'_> {
    /// All that `bikefactory run` prints in numbers, but for what it only reads in the log.
    pub fn counted(&self) -> Value {
        let days = self.days();
        // Up to the last day that brought new orders. The days after it only finish what is left, so they
        // would make all look idle.
        let releases = self.bikes.iter().map(|bike| bike.order.release);
        let last_order = releases.max().unwrap_or(self.closes);
        let busy_days = (last_order / MINUTES_PER_DAY + 1).min(days);
        let downtimes = self.downtimes();
        let blocks = self.blocks(&downtimes);
        entries! {
            "weeks": self.weeks(),
            "busy": self.busy(busy_days, &blocks, &downtimes),
            "jams": self.jams(&blocks),
            "travel": self.travel(busy_days),
            "downtimes": list(&downtimes, of_downtime),
            "warehouse": self.warehouse(busy_days),
        }
    }

    /// Each bike that stayed on a machine, in the order in which it got away, for the page: which jam it
    /// was part of, and how long the machine stood still in opening hours.
    pub fn blocks_for_page(&self) -> Value {
        let hours = self.shift_hours();
        let blocks = self.blocks(&self.downtimes());
        Value::List(list(&blocks, |block| {
            let lost = |&span: &Span| minutes_within(span, &hours, self.days());
            entries! {
                "machine": block.machine,
                "before": block.before,
                "from": block.span.0,
                "until": block.span.1,
                "lost": block.stood_still.iter().map(lost).sum::<u64>(),
                "jam": block.jam,
            }
        }))
    }

    fn days(&self) -> u64 {
        self.closes / MINUTES_PER_DAY + 1
    }

    /// Bikes ordered and built each week, and those left when it is over, until none is left or the run
    /// is over.
    pub fn weeks(&self) -> Vec<Value> {
        let a_week = WORKING_DAYS * MINUTES_PER_DAY;
        let how_many = self.days().div_ceil(WORKING_DAYS) as usize;
        let mut ordered = vec![0u64; how_many];
        let mut built = vec![0u64; how_many];
        for bike in self.bikes {
            if bike.state == BikeState::NeverCame {
                continue;
            }
            ordered[(bike.order.release / a_week) as usize] += 1;
            // Midnight between two weeks is the end of the first one, where the factory never closes.
            if let BikeState::Finished { minute } = bike.state {
                // A job that was begun can end after the last closing, in no week of the run any more.
                built[(((minute - 1) / a_week) as usize).min(how_many - 1)] += 1;
            }
        }
        let last_order = ordered.iter().rposition(|&bikes| bikes > 0).unwrap_or(0);
        let mut weeks = Vec::new();
        let mut left = 0;
        for (week, (&ordered, &built)) in ordered.iter().zip(&built).enumerate() {
            if left == 0 && week > last_order {
                break;
            }
            left = left + ordered - built;
            weeks.push(Value::from(vec![ordered.into(), built.into(), left.into()]));
        }
        weeks
    }

    fn downtimes(&self) -> Vec<Downtime> {
        let mut downtimes = Vec::new();
        let mut part_there = Vec::new(); // of each breakdown
        let mut hands_on = Vec::new(); // of each: from when until when a mechanic was on it
        // A machine can't break while broken, so each repair belongs to its last breakdown.
        let mut latest = vec![0; self.factory.machine_steps.len()];
        for event in self.log {
            match event.what {
                What::Breakdown(broken) => {
                    latest[broken.machine] = downtimes.len();
                    part_there.push(broken.minute + broken.wait_for_part_minutes);
                    hands_on.push(Vec::new());
                    downtimes.push(Downtime {
                        machine: broken.machine,
                        size: broken.size,
                        broke: broken.minute,
                        came: None,
                        repaired: None,
                        part_wait: 0,
                        mechanic_wait: 0,
                        work: 0,
                        work_needed: broken.hands_on_minutes,
                        visits: 0,
                    });
                }
                What::ExpressPart(part) => part_there[latest[part.machine]] = part.arrives,
                What::Sent { repair, .. } | What::CameIn(repair) => {
                    let one = latest[repair.machine];
                    downtimes[one].came.get_or_insert(event.minute);
                    downtimes[one].visits += 1;
                    hands_on[one].push((event.minute, event.minute));
                }
                What::Stopped(repair) | What::Repaired(repair) => {
                    let one = latest[repair.machine];
                    if let Some(visit) = hands_on[one].last_mut() {
                        visit.1 = event.minute;
                    }
                    if matches!(event.what, What::Repaired(_)) {
                        downtimes[one].repaired = Some(event.minute);
                    }
                }
                _ => {}
            }
        }
        for ((down, part_there), visits) in downtimes.iter_mut().zip(part_there).zip(hands_on) {
            let out = down.repaired.unwrap_or(self.closes) - down.broke;
            down.part_wait = (part_there - down.broke).min(out);
            down.work = visits.iter().map(|&(from, until)| until - from).sum();
            down.mechanic_wait = out - down.part_wait - down.work;
        }
        downtimes
    }

    fn blocks(&self, downtimes: &[Downtime]) -> Vec<Block> {
        // Those that are on their machine now, in the order in which they began to stay there.
        let mut since: Vec<(usize, Option<usize>, usize, u64)> = Vec::new(); // bike, before, machine, from
        let mut ended = Vec::new();
        for event in self.log {
            let (stuck, begins) = match event.what {
                What::Blocked(stuck) => (stuck, Some(Some(stuck.next_step))),
                What::SpotTaken(stuck) => (stuck, Some(None)),
                // The machine is free of it.
                What::PutBeside(stuck) | What::MovedOn(stuck) => (stuck, None),
                _ => continue,
            };
            if let Some(place) = since.iter().position(|&(bike, ..)| bike == stuck.bike) {
                ended.push((since.remove(place), event.minute));
            }
            if let Some(before) = begins {
                since.push((stuck.bike, before, stuck.machine, event.minute));
            }
        }
        ended.extend(since.into_iter().map(|one| (one, self.closes)));

        let mut counted = vec![Vec::new(); self.factory.machine_steps.len()]; // on each machine
        for down in downtimes {
            counted[down.machine].push(down.span());
        }
        let mut blocks = Vec::new();
        for ((_, before, machine, from), until) in ended {
            // Not one that got a place in the same minute, nor a job that ended after the last closing.
            if until <= from {
                continue;
            }
            let mut others = merged(&counted[machine]);
            blocks.push(Block {
                machine,
                before,
                span: (from, until),
                stood_still: outside((from, until), &others),
                jam: 0,
            });
            others.push((from, until));
            counted[machine] = others;
        }

        let mut by_time: Vec<usize> = (0..blocks.len()).collect();
        by_time.sort_by_key(|&place| blocks[place].span);
        // The last jam before each step: its number, and when it ends.
        let mut latest: HashMap<Option<usize>, (usize, u64)> = HashMap::new();
        let mut jams = 0;
        for place in by_time {
            let block = &mut blocks[place];
            let (from, until) = block.span;
            let jam = match latest.get(&block.before) {
                Some(&(jam, end)) if from <= end => (jam, end.max(until)),
                _ => {
                    jams += 1;
                    (jams - 1, until)
                }
            };
            block.jam = jam.0;
            latest.insert(block.before, jam);
        }
        blocks
    }

    /// The one that cost the most first. A jam that only lasts a night costs nothing, and is left out.
    fn jams(&self, blocks: &[Block]) -> Vec<Value> {
        let hours = self.shift_hours();
        let mut in_order: Vec<&Block> = blocks.iter().collect();
        in_order.sort_by_key(|block| (block.jam, block.span));
        let mut jams = Vec::new();
        for jam in in_order.chunk_by(|one, other| one.jam == other.jam) {
            // Minutes of opening hours that each machine stood still.
            let mut lost: Vec<(usize, u64)> = Vec::new();
            for block in jam {
                for &span in &block.stood_still {
                    let minutes = minutes_within(span, &hours, self.days());
                    match lost
                        .iter_mut()
                        .find(|(machine, _)| *machine == block.machine)
                    {
                        Some((_, sum)) => *sum += minutes,
                        None => lost.push((block.machine, minutes)),
                    }
                }
            }
            lost.retain(|&(_, minutes)| minutes > 0);
            let all_lost: u64 = lost.iter().map(|&(_, minutes)| minutes).sum();
            if all_lost == 0 {
                continue;
            }
            let pair = |&(machine, minutes): &(usize, u64)| pair(machine as u64, minutes);
            let jam = entries! {
                "before": jam[0].before,
                "start": jam[0].span.0,
                "end": jam.iter().map(|block| block.span.1).max(),
                "lost": list(&lost, pair),
            };
            jams.push((all_lost, jam));
        }
        jams.sort_by_key(|&(all_lost, _)| std::cmp::Reverse(all_lost));
        jams.into_iter().map(|(_, jam)| jam).collect()
    }

    /// Which step each machine is at, from when until when. `None` while it is being converted, and
    /// nothing at all while it is moved or not there.
    fn steps_of_machines(&self) -> Vec<Vec<(Option<usize>, Span)>> {
        let mut its_step = self.factory.machine_steps.clone();
        let at_first = its_step.iter().map(|&step| Some((Some(step), 0)));
        let mut since: Vec<Option<(Option<usize>, u64)>> = at_first.collect();
        for event in self.log {
            if let What::Machine(news) = event.what
                && matches!(news.now, Now::Ordered { .. })
            {
                since[news.machine] = None; // bought: it is not there yet
            }
        }
        let mut steps = vec![Vec::new(); its_step.len()];
        for &Event { minute, ref what } in self.log {
            match *what {
                What::Machine(news) => match news.now {
                    Now::Delivered | Now::Moved => {
                        since[news.machine] = Some((Some(its_step[news.machine]), minute));
                    }
                    Now::TakenDown { .. } | Now::Sold { .. } => {
                        if let Some((step, from)) = since[news.machine].take() {
                            its_step[news.machine] = step.unwrap_or(its_step[news.machine]);
                            steps[news.machine].push((step, (from, minute)));
                        }
                    }
                    Now::Ordered { .. } | Now::OnSale => {}
                },
                What::Converting { conversion, .. }
                | What::Converted(conversion)
                | What::NotConverted(conversion) => {
                    let machine = conversion.machine;
                    if let Some((step, from)) = since[machine] {
                        steps[machine].push((step, (from, minute)));
                    }
                    let now = match what {
                        What::Converted(_) => Some(conversion.to),
                        What::NotConverted(_) => Some(conversion.from),
                        _ => None,
                    };
                    since[machine] = Some((now, minute));
                }
                _ => {}
            }
        }
        for (machine, since) in since.into_iter().enumerate() {
            if let Some((step, from)) = since {
                steps[machine].push((step, (from, self.closes)));
            }
        }
        steps
    }

    /// When somebody is on shift on one day, in minutes since the factory opened.
    fn shift_hours(&self) -> Vec<Span> {
        let workers = self.factory.workers.iter().map(|worker| &worker.shift);
        let seasonal = self.factory.seasonal.iter().flat_map(|it| &it.shifts);
        let all = workers.chain(seasonal.map(|it| &it.shift));
        let spans: Vec<Span> = all.map(|shift| (shift.start, shift.end)).collect();
        merged(&spans)
    }

    /// Shares of the shift hours spent on jobs, on the first `days` days. Colour changes count as busy, and
    /// so does a job until its machine breaks. A job finished after the shift has left counts up to then.
    fn busy(&self, days: u64, blocks: &[Block], downtimes: &[Downtime]) -> Value {
        let factory = self.factory;
        let hours = self.shift_hours();
        let steps_of = self.steps_of_machines();
        // The last one that it was ready for by then. A job can end after the end of the run.
        let step_at = |machine: usize, minute: u64| {
            let mut ready = steps_of[machine].iter().rev();
            let found = ready.find_map(|&(step, (from, _))| step.filter(|_| from <= minute));
            found.unwrap_or(factory.machine_steps[machine])
        };
        // A machine for several steps counts for the first one in the file, busy or not.
        let mut counts_for = vec![None; steps_of.len()];
        for large in factory.large_machines.iter().flatten() {
            if !large.also.is_empty() {
                counts_for[large.machine] = Some(factory.machine_steps[large.machine]);
            }
        }
        let steps = factory.places.len();
        let mut busy = vec![0; steps]; // minutes, by step
        let mut blocked = vec![0; steps];
        let mut broken = vec![0; steps];
        let mut workers = 0;
        let mut started = vec![None; steps_of.len()]; // on each machine: the start of its job
        let mut people = vec![Vec::new(); steps_of.len()]; // all who are at its job
        for event in self.log {
            match event.what {
                What::Choice { trio, .. } => people[trio.machine] = vec![trio.worker],
                What::Helps { trio, .. } => people[trio.machine].push(trio.worker),
                What::Lesson { trio, learner, .. } => people[trio.machine].push(learner),
                What::Start(trio) => started[trio.machine] = Some(event.minute),
                // Of several bikes that end together the first one says it.
                What::Pause(trio) | What::End(trio) => {
                    let Some(start) = started[trio.machine].take() else {
                        continue;
                    };
                    let job = (start, event.minute);
                    let step = counts_for[trio.machine].unwrap_or(trio.step);
                    busy[step] += minutes_within(job, &hours, days);
                    for &worker in &people[trio.machine] {
                        let Shift { start, end } = factory.workers[worker].shift;
                        workers += minutes_within(job, &[(start, end)], days);
                    }
                }
                _ => {}
            }
        }
        for block in blocks {
            for &span in &block.stood_still {
                blocked[step_at(block.machine, span.0)] += minutes_within(span, &hours, days);
            }
        }
        for down in downtimes {
            broken[step_at(down.machine, down.broke)] += minutes_within(down.span(), &hours, days);
        }
        let mut at_step = vec![0; steps]; // minutes, of all its machines
        let mut of_machines = 0;
        for &(step, span) in steps_of.iter().flatten() {
            let minutes = minutes_within(span, &hours, days);
            of_machines += minutes;
            if let Some(step) = step {
                at_step[step] += minutes;
            }
        }
        let share = |part: u64, of: u64| part as f64 / of as f64;
        let of_step = (0..steps).filter(|&step| at_step[step] > 0).map(|step| {
            let did = |minutes: &[u64]| Value::from(share(minutes[step], at_step[step]));
            Value::from(vec![step.into(), did(&busy), did(&blocked), did(&broken)])
        });
        entries! {
            "days": days,
            "machines": share(busy.iter().sum(), of_machines),
            "workers": share(workers, self.minutes_on_shift(days)),
            "steps": of_step.collect::<Vec<_>>(),
        }
    }

    /// How long all workers together are on shift on these days.
    fn minutes_on_shift(&self, days: u64) -> u64 {
        let factory = self.factory;
        let shifts = factory.seasonal.iter().flat_map(|it| &it.shifts);
        let seasonal: HashSet<usize> = shifts.flat_map(|shift| &shift.people).copied().collect();
        let length = |shift: &Shift| shift.end - shift.start;
        let workers = factory.workers.iter().enumerate();
        let always = workers.filter(|(worker, _)| !seasonal.contains(worker));
        let mut minutes = days * always.map(|(_, it)| length(&it.shift)).sum::<u64>();
        for event in self.log {
            match event.what {
                // They are only there in the weeks when they come.
                What::AskedFor { when, people } => {
                    let days_there = days.saturating_sub(when.week * WORKING_DAYS);
                    let rules = factory.seasonal.as_ref();
                    let each_day = rules.map_or(0, |it| length(&it.shifts[when.shift].shift));
                    minutes += people as u64 * days_there.min(WORKING_DAYS) * each_day;
                }
                // Not before the first day of somebody who was hired.
                What::Joins { worker, .. } => {
                    let before = (event.minute / MINUTES_PER_DAY).min(days);
                    minutes -= before * length(&factory.workers[worker].shift);
                }
                // Nor from the day on when somebody was let go.
                What::Leaves { worker, .. } => {
                    let after = days.saturating_sub(event.minute / MINUTES_PER_DAY);
                    minutes -= after * length(&factory.workers[worker].shift);
                }
                What::Ill(worker) if event.minute < days * MINUTES_PER_DAY => {
                    minutes -= length(&factory.workers[worker].shift);
                }
                _ => {}
            }
        }
        minutes
    }

    /// The rides of the whole run. Nothing without carts, or without one ride.
    fn travel(&self, days: u64) -> Value {
        let Some(carts) = &self.factory.carts else {
            return Value::Nothing;
        };
        let hours = self.shift_hours();
        // Several bikes of a large machine can ride together: a cart sets out once in a minute.
        let mut of_the_carts = HashMap::new();
        let mut left_machine = vec![0; self.bikes.len()]; // since when it stands on an exit spot
        let mut metres = vec![0; self.bikes.len()]; // of each bike, with a cart
        let mut waits = Vec::new();
        for event in self.log {
            match event.what {
                What::End(trio) => left_machine[trio.bike] = event.minute,
                What::MovedOn(stuck) => left_machine[stuck.bike] = event.minute,
                What::CartSent(ride) => {
                    of_the_carts.insert((event.minute, ride.cart), ride);
                    waits.push(ride.fetches - left_machine[ride.bike]);
                    metres[ride.bike] += ride.loaded_metres;
                }
                _ => {}
            }
        }
        if waits.is_empty() {
            return Value::Nothing;
        }
        let rides = of_the_carts.iter();
        let driving: u64 = rides
            .map(|(&(minute, _), ride)| minutes_within((minute, ride.arrives), &hours, days))
            .sum();
        let finished = |bike: &Bike| matches!(bike.state, BikeState::Finished { .. });
        let whole_way = self.bikes.iter().zip(&metres);
        let whole_way: Vec<u64> = whole_way
            .filter(|(bike, _)| finished(bike))
            .map(|(_, &metres)| metres)
            .collect();
        let on_shift = days * hours.iter().map(|(from, until)| until - from).sum::<u64>();
        let average = |all: &[u64]| all.iter().sum::<u64>() as f64 / all.len().max(1) as f64;
        entries! {
            "rides": of_the_carts.len(),
            "bikes": waits.len(),
            "loaded_metres": of_the_carts.values().map(|ride| ride.loaded_metres).sum::<u64>(),
            "empty_metres": of_the_carts.values().map(|ride| ride.empty_metres).sum::<u64>(),
            "metres_of_a_bike": average(&whole_way),
            "waited": average(&waits),
            "longest_wait": waits.iter().max().copied(),
            "busy": driving as f64 / (carts.number as u64 * on_shift) as f64,
        }
    }

    /// What was bought, how full the warehouse was in m³ when the factory opens and has bought, on the
    /// days with orders, and which materials jobs had to wait for (D-065). Nothing without stock.
    fn warehouse(&self, busy_days: u64) -> Value {
        let Some(stock) = &self.factory.stock else {
            return Value::Nothing;
        };
        let size = |material: usize, amount: u64| {
            let (cm3, of) = stock.materials[material].place;
            amount as f64 * (cm3 as f64 / of as f64 / 1_000_000.0)
        };
        let mut bought = Vec::new(); // when, and what
        let mut used = Vec::new(); // when, and how much room it took
        for event in self.log {
            match event.what {
                What::Bought(delivery) => bought.push((event.minute, delivery)),
                What::Used(one) => used.push((event.minute, size(one.material, one.amount))),
                _ => {}
            }
        }
        // What is on its way has its place already. The first jobs of a morning start after the delivery.
        let (mut there, mut everything) = (Vec::new(), Vec::new());
        for day in 0..busy_days {
            let morning = day * MINUTES_PER_DAY;
            let (mut came, mut coming) = (0.0, 0.0);
            for (_, one) in bought.iter().filter(|(minute, _)| *minute <= morning) {
                if one.arrives <= morning {
                    came += size(one.material, one.amount);
                } else {
                    coming += size(one.material, one.amount);
                }
            }
            let gone = used.iter().filter(|(minute, _)| *minute < morning);
            let now = came - gone.map(|(_, size)| size).sum::<f64>();
            there.push(now);
            everything.push(now + coming);
        }
        let average = |all: &[f64]| all.iter().sum::<f64>() / busy_days as f64;
        entries! {
            "ran_out": self.ran_out(),
            "purchases": bought.len(),
            "by_express": bought.iter().filter(|(_, one)| one.express).count(),
            "paid": bought.iter().map(|(_, one)| one.paid).sum::<u64>(),
            "express_paid": bought.iter().map(|(_, one)| one.paid - one.amount).sum::<u64>(),
            "average": average(&everything),
            "fullest": everything.iter().copied().fold(0.0, f64::max),
            "average_there": average(&there),
        }
    }

    /// Each material that jobs had to wait for, the longest first: from when until when, the opening
    /// minutes of that, and how many bikes waited.
    fn ran_out(&self) -> Vec<Value> {
        let mut since: Vec<(usize, u64)> = Vec::new(); // missing now: since when
        let mut bikes: HashMap<usize, HashSet<usize>> = HashMap::new();
        let mut ended = Vec::new(); // material, and from when until when
        for event in self.log {
            match event.what {
                What::Missing { bike, material } => {
                    if since.iter().all(|&(known, _)| known != material) {
                        since.push((material, event.minute));
                    }
                    bikes.entry(material).or_default().insert(bike);
                }
                What::ThereAgain(material) => {
                    if let Some(place) = since.iter().position(|&(known, _)| known == material) {
                        ended.push((material, (since.remove(place).1, event.minute)));
                    }
                }
                _ => {}
            }
        }
        let still = since.into_iter();
        ended.extend(still.map(|(material, from)| (material, (from, self.closes))));

        let mut spans: Vec<(usize, Vec<Span>)> = Vec::new(); // of each material
        for (material, span) in ended {
            let known = spans.iter().position(|(known, _)| *known == material);
            let place = known.unwrap_or_else(|| {
                spans.push((material, Vec::new()));
                spans.len() - 1
            });
            // A delivery that was too small ends one time and begins the next in the same minute: that
            // is one time.
            match spans[place].1.last_mut() {
                Some(last) if last.1 == span.0 => last.1 = span.1,
                _ => spans[place].1.push(span),
            }
        }
        let open = [(0, self.factory.open_minutes)];
        let mut ran_out = Vec::new();
        for (material, times) in spans {
            let minutes = times
                .iter()
                .map(|&span| minutes_within(span, &open, self.days()));
            let minutes: u64 = minutes.sum();
            let times = list(&times, |&(from, until)| pair(from, until));
            let waited = bikes[&material].len();
            let one = vec![material.into(), times.into(), minutes.into(), waited.into()];
            ran_out.push((minutes, Value::from(one)));
        }
        ran_out.sort_by_key(|&(minutes, _)| std::cmp::Reverse(minutes));
        ran_out.into_iter().map(|(_, one)| one).collect()
    }
}

fn of_downtime(down: &Downtime) -> Value {
    entries! {
        "machine": down.machine,
        "size": down.size,
        "broke": down.broke,
        "came": down.came,
        "repaired": down.repaired,
        "part_wait": down.part_wait,
        "mechanic_wait": down.mechanic_wait,
        "work": down.work,
        "work_needed": down.work_needed,
        "visits": down.visits,
    }
}

fn pair(one: u64, other: u64) -> Value {
    Value::from(vec![one.into(), other.into()])
}

/// In order, and those that follow or overlap each other made one.
fn merged(spans: &[Span]) -> Vec<Span> {
    let mut spans = spans.to_vec();
    spans.sort_unstable();
    let mut merged: Vec<Span> = Vec::new();
    for (start, end) in spans {
        match merged.last_mut() {
            Some(last) if start <= last.1 => last.1 = last.1.max(end),
            _ => merged.push((start, end)),
        }
    }
    merged
}

/// What is left of the span. The holes are in order and don't overlap, see `merged`.
fn outside((mut start, end): Span, holes: &[Span]) -> Vec<Span> {
    let mut left = Vec::new();
    for &(hole_start, hole_end) in holes {
        if hole_start < end && hole_end > start {
            left.push((start, hole_start));
            start = hole_end;
        }
    }
    left.push((start, end));
    left.retain(|(start, end)| start < end);
    left
}

/// How much of the span falls in these hours of the first `days` days.
fn minutes_within((start, end): Span, hours: &[Span], days: u64) -> u64 {
    let of_day = |day| {
        let morning = day * MINUTES_PER_DAY;
        let within = |&(opens, closes): &Span| {
            (end.min(morning + closes)).saturating_sub(start.max(morning + opens))
        };
        hours.iter().map(within).sum::<u64>()
    };
    (0..days).map(of_day).sum()
}
