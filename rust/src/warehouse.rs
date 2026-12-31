//! What stands in the warehouse at one minute of a run (D-065), for whoever looks at the factory. The
//! rules of buying and using are in `stock.rs` and `buying.rs`: here the log is only read again, up to that
//! minute, so nothing in it knows what comes later.

use crate::factory::{Factory, MINUTES_PER_DAY};
use crate::floor::{BikeState, Floor};
use crate::score::open_minutes_until;
use crate::simulator::{Event, What};
use crate::stock::{Delivery, MaterialNumbers};

/// "As things go now" means as in the last so many working days. That is half a day wrong on average, and
/// 0.8 days for one colour of paint. Counting usual days instead was wrong by a whole day.
const DAYS_LOOKED_BACK: u64 = 5;

pub struct Warehouse {
    pub holds_cm3: u64,
    pub shelves: Vec<Shelf>,
    /// Everything that was bought by express, with the minute when.
    pub by_express: Vec<(u64, Delivery, Pile)>,
    /// What was bought on the day of `now`. With it: how many bikes that were ordered when it was bought
    /// still needed this material.
    pub bought_today: Vec<(Delivery, Pile, usize)>,
}

/// One material.
pub struct Shelf {
    pub there: Pile,
    pub on_the_way: Vec<(Delivery, Pile)>,
    /// What a day uses, as things go now, in bikes like `Pile`.
    pub bikes_a_day: f64,
    /// If that goes on, it is used up before more can be there. And there are orders that need it.
    pub is_short: bool,
    /// So many bikes stand still now, because too little of it is there.
    pub waiting: usize,
}

/// Some of a material, in words that anybody understands.
#[derive(Clone, Copy)]
pub struct Pile {
    /// Enough for so many average ones of the bikes that need it.
    pub bikes: f64,
    pub cm3: u64,
}

impl Pile {
    fn of(about: &MaterialNumbers, amount: u64) -> Pile {
        let that_need_it = about.needs.iter().filter(|&&need| need > 0).count();
        let of_all: u64 = about.needs.iter().sum();
        Pile {
            bikes: amount as f64 * that_need_it as f64 / of_all.max(1) as f64,
            cm3: about.cm3(amount),
        }
    }
}

/// What the log says about one material.
#[derive(Default)]
struct Read {
    bought: Vec<Delivery>,
    used: u64,
    used_lately: u64,
    /// As places in `Floor::bikes`.
    waiting: Vec<usize>,
    /// The same, of those that have taken theirs.
    has_it: Vec<usize>,
}

/// `floor` and `log`: of a run that may already be farther on than `now`. `None` for a factory without stock.
pub fn at(factory: &Factory, floor: &Floor, log: &[Event], now: u64) -> Option<Warehouse> {
    let stock = factory.numbers.stock.as_ref()?;
    let look_back_to = now as i64 - (DAYS_LOOKED_BACK * MINUTES_PER_DAY) as i64;
    let mut read: Vec<Read> = stock.materials.iter().map(|_| Read::default()).collect();
    let mut by_express = Vec::new();
    let mut bought_today = Vec::new();
    for Event { minute, what } in log.iter().take_while(|event| event.minute <= now) {
        match what {
            What::Bought(one) => {
                let read = &mut read[one.material];
                read.bought.push(*one);
                let about = &stock.materials[one.material];
                let pile = Pile::of(about, one.amount);
                if one.express {
                    by_express.push((*minute, *one, pile));
                }
                // What a run begins with is in the log as bought and there at once: no purchase of that
                // morning.
                let is_today = minute / MINUTES_PER_DAY == now / MINUTES_PER_DAY;
                if is_today && one.arrives > *minute {
                    let needs = still_needed(about, floor, &read.has_it, *minute);
                    let bikes = needs.iter().filter(|&&need| need > 0).count();
                    bought_today.push((*one, pile, bikes));
                }
            }
            What::Used(one) => {
                let read = &mut read[one.material];
                read.used += one.amount;
                if *minute as i64 > look_back_to {
                    read.used_lately += one.amount;
                }
                read.has_it.push(one.bike);
                read.waiting.retain(|&bike| bike != one.bike);
            }
            What::Missing { bike, material } => read[*material].waiting.push(*bike),
            What::ThereAgain(material) => read[*material].waiting.clear(),
            _ => {}
        }
    }
    let open = factory.numbers.open_minutes;
    let days_until = |minute| open_minutes_until(minute, open) as f64 / open as f64;
    let days_over = days_until(now).min(DAYS_LOOKED_BACK as f64);
    let tomorrow = (now / MINUTES_PER_DAY + 1) * MINUTES_PER_DAY;
    let shelf = |(about, read): (&MaterialNumbers, Read)| {
        let (here, coming): (Vec<Delivery>, Vec<Delivery>) =
            read.bought.iter().partition(|one| one.arrives <= now);
        let there = here.iter().map(|one| one.amount).sum::<u64>() - read.used;
        // The days before the run count as usual ones of this season.
        let before = about.used_a_day(floor.season) as f64 * (DAYS_LOOKED_BACK as f64 - days_over);
        let a_day = (read.used_lately as f64 + before) / DAYS_LOOKED_BACK as f64;
        // Nothing is on its way: then it could be bought by express tomorrow.
        let by_express = tomorrow + about.express_days * MINUTES_PER_DAY;
        let next = coming.iter().map(|one| one.arrives).min();
        let until_more = days_until(next.unwrap_or(by_express)) - days_until(now);
        Shelf {
            there: Pile::of(about, there),
            bikes_a_day: a_day * Pile::of(about, 1).bikes,
            is_short: (there as f64) < until_more * a_day
                && there < still_needed(about, floor, &read.has_it, now).iter().sum(),
            waiting: read.waiting.len(),
            on_the_way: (coming.iter())
                .map(|one| (*one, Pile::of(about, one.amount)))
                .collect(),
        }
    };
    Some(Warehouse {
        holds_cm3: stock.warehouse_cm3,
        shelves: stock.materials.iter().zip(read).map(shelf).collect(),
        by_express,
        bought_today,
    })
}

/// What each bike still needs of it, by the orders that have come until now. 0: nothing, also for a
/// bike that has taken its own.
fn still_needed(about: &MaterialNumbers, floor: &Floor, has_it: &[usize], now: u64) -> Vec<u64> {
    let mut needs = vec![0; floor.bikes.len()];
    for (need, bike) in needs.iter_mut().zip(&floor.bikes) {
        if bike.order.release <= now && bike.state != BikeState::NeverCame {
            *need = about.need(&bike.order);
        }
    }
    for &bike in has_it {
        needs[bike] = 0;
    }
    needs
}
