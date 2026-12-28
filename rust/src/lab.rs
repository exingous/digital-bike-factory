//! Throwaway (DBF-1512): the same day with each rule for the carts.

use crate::factory::MINUTES_PER_DAY;
use crate::floor::{BikeState, CartRules, MachineState};
use crate::rules::Rule;
use crate::simulator::{Simulation, What};

fn play_until(run: &mut Simulation, rule: &Rule, minute: u64) -> Result<(), String> {
    while run.floor().now < minute && !run.is_over() {
        let made = run.choices_made().iter().sum::<usize>();
        run.play(rule, Some(made + 1))?;
    }
    Ok(())
}

/// What one could look at in the morning.
fn known(run: &Simulation) -> Vec<f64> {
    let floor = run.floor();
    let mut waiting = 0.0;
    let mut on_paper = 0.0;
    let mut late_soon = 0.0;
    for &bike in &floor.unfinished {
        let bike = &floor.bikes[bike];
        match bike.state {
            BikeState::WaitingFor { .. } if !bike.stands_in_area(run.factory()) => on_paper += 1.0,
            _ => waiting += 1.0,
        }
        late_soon += (bike.order.deadline < floor.now + 2 * MINUTES_PER_DAY) as u64 as f64;
    }
    let count = |is: fn(&MachineState) -> bool| floor.machines.iter().filter(|m| is(&m.state)).count() as f64;
    let places: usize = floor.areas.iter().filter_map(|area| area.places).sum();
    let taken: usize = floor.areas.iter().filter(|area| area.places.is_some()).map(|area| area.taken).sum();
    vec![
        (floor.now / MINUTES_PER_DAY) as f64,
        (floor.now / MINUTES_PER_DAY % 5) as f64,
        floor.season as f64,
        on_paper,
        waiting,
        late_soon,
        count(|state| *state == MachineState::Blocked),
        count(|state| matches!(state, MachineState::Broken(_))),
        taken as f64 / places.max(1) as f64,
        floor.is_ill.iter().filter(|&&ill| ill).count() as f64,
    ]
}

type Day = (Vec<f64>, Vec<f64>);

/// `options[0]` is the rule of all other days. `greedy`: each day goes on with the rule that turned out best for it.
pub fn day_by_day(start: &Simulation, rule: &Rule, options: &[CartRules], greedy: bool) -> Result<(f64, Vec<Day>), String> {
    let mut run = start.clone();
    run.follow(options[0]);
    let mut days = Vec::new();
    for day in 0..15 {
        let evening = (day + 1) * MINUTES_PER_DAY;
        let facts = known(&run);
        let mut profits = Vec::new();
        for &option in options {
            let mut one = run.clone();
            one.follow(option);
            play_until(&mut one, rule, evening)?;
            one.follow(options[0]);
            one.play(rule, None)?;
            profits.push(one.profit().ok_or("no money")?);
        }
        let best = (1..options.len()).fold(0, |best, n| if profits[n] > profits[best] { n } else { best });
        run.follow(options[if greedy { best } else { 0 }]);
        play_until(&mut run, rule, evening)?;
        run.follow(options[0]);
        days.push((facts, profits));
    }
    run.play(rule, None)?;
    Ok((run.profit().ok_or("no money")?, days))
}

/// Hours in which a machine stood still with a finished bike on it, minutes in which carts drove, and rides.
pub fn jams(start: &Simulation, rule: &Rule) -> Result<(f64, f64, f64), String> {
    let mut run = start.clone();
    let open = run.factory().numbers.open_minutes;
    let (mut blocked, mut before) = (0.0, run.floor().now);
    let mut stuck = 0;
    while !run.is_over() {
        let made = run.choices_made().iter().sum::<usize>();
        run.play(rule, Some(made + 1))?;
        let floor = run.floor();
        blocked += stuck as f64 * crate::score::open_minutes_between(before, floor.now, open) as f64 / 60.0;
        before = floor.now;
        stuck = floor.machines.iter().filter(|machine| machine.state == MachineState::Blocked).count();
    }

    let (mut driven, mut rides) = (0.0, 0.0);
    for event in run.log() {
        if let What::CartSent(ride) = event.what {
            driven += (ride.arrives - event.minute) as f64;
            rides += 1.0;
        }
    }
    Ok((blocked, driven, rides))
}

/// Plays with the rules and looks after each choice: is each area's count right, is any bike in two places, is
/// any bike left at the end? Gives how often a bike stood beside a machine or in another area, seen at a choice.
pub fn check(start: &Simulation, rule: &Rule) -> Result<(usize, usize, usize), String> {
    use crate::floor::Leg;
    let mut run = start.clone();
    let (mut beside, mut elsewhere) = (0, 0);
    loop {
        let floor = run.floor();
        let mut taken = vec![0; floor.areas.len()];
        let mut foreign = vec![0; floor.areas.len()];
        for bike in &floor.bikes {
            if bike.stands_in_area(run.factory()) {
                if let BikeState::WaitingFor { step } | BikeState::Paused { step, .. } = bike.state {
                    taken[step] += 1;
                }
            }
            if let BikeState::OnTheWay { next_step, leg, .. } = bike.state {
                match leg {
                    Leg::Beside => beside += 1,
                    Leg::Area { ready, .. } => {
                        elsewhere += 1;
                        taken[bike.via.ok_or("stands nowhere")?] += 1;
                        foreign[bike.via.unwrap()] += 1;
                        taken[next_step] += ready as usize;
                    }
                    _ => taken[bike.via.unwrap_or(next_step)] += 1,
                }
            }
        }
        for (step, area) in floor.areas.iter().enumerate() {
            if area.places.is_some() && taken[step] != area.taken {
                return Err(format!("minute {}: area {step} counts {} and holds {}", floor.now, area.taken, taken[step]));
            }
            if foreign[step] > 0 && area.places.is_some_and(|places| foreign[step] >= places) {
                return Err(format!("area {step} is full of others"));
            }
        }
        if run.is_over() {
            break;
        }
        let made = run.choices_made().iter().sum::<usize>();
        run.play(rule, Some(made + 1))?;
    }
    Ok((beside, elsewhere, run.floor().unfinished.len()))
}

/// Where everything stands at this minute.
pub fn dump(start: &Simulation, rule: &Rule, minute: u64) -> Result<String, String> {
    use crate::floor::Leg;
    let mut run = start.clone();
    play_until(&mut run, rule, minute)?;
    let floor = run.floor();
    let mut text = format!("now {} unfinished {} rides {:?}\n", floor.now, floor.unfinished.len(), floor.carts.iter().filter(|c| c.ride.is_some()).count());
    for (step, area) in floor.areas.iter().enumerate() {
        let (mut waits, mut paper, mut of_others, mut ready, mut comes, mut in_the_way) = (0, 0, 0, 0, 0, 0);
        for bike in &floor.bikes {
            match bike.state {
                BikeState::WaitingFor { step: at } if at == step => {
                    if bike.stands_in_area(run.factory()) { waits += 1 } else { paper += 1 }
                }
                BikeState::OnTheWay { next_step, leg, .. } => {
                    if let Leg::Area { ready: is, .. } = leg {
                        of_others += (bike.via == Some(step)) as i32;
                        ready += (is && next_step == step) as i32;
                    } else if leg == Leg::Beside {
                        in_the_way += (next_step == step) as i32;
                    } else {
                        comes += (bike.via.unwrap_or(next_step) == step) as i32;
                    }
                }
                _ => {}
            }
        }
        let machines: Vec<_> = floor.machines.iter().enumerate().filter(|(_, m)| m.step == step).map(|(n, m)| {
            let what = match m.state { MachineState::Free => "free", MachineState::InWork => "work", MachineState::Blocked => "BLOCKED", _ => "out" };
            format!("{n}:{what}/{}on/{}spot", m.bikes_on_it, m.exit_spot.len())
        }).collect();
        text += &format!("step {step} places {:?} taken {} | paper {paper} waits {waits} others {of_others} place kept from elsewhere {ready} coming {comes} beside {in_the_way} | blocked before {} elsewhere {} | {}\n", area.places, area.taken, area.blocked.len(), area.elsewhere.len(), machines.join(" "));
    }
    Ok(text)
}
