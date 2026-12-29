//! What somebody who asks "why this job?" can understand (E06-S05). The AI sees about 40 facts of a job,
//! and several of them can say the same: with less time to spare a bike is also sooner too late, and wins
//! more points a minute. So a `Thing` is what is true in the factory, and the facts follow from it.
//!
//! This file is a part of facts.rs, so it can look into a `Job`.

use super::{Job, Lasts};

#[derive(Clone, Copy, Debug, PartialEq)]
pub enum Thing {
    TimeToSpare,
    Rush,
    WorkLeft,
    /// At speed 1.0: how quick the worker is, is another thing.
    Length,
    HalfDone,
    Speed,
    OtherSkills,
    NeededElsewhere,
    TimeLeftInShift,
    ColourChange,
    ColourWaits,
    ColourComes,
    WorkHere,
    FreeHere,
    Unblocks,
    RoomAtNext,
    WorkAtNext,
    LargeMachine,
    Material,
    Price,
}

use Thing::*;

/// Each with the name that web/src/why/words.ts knows. What is the same for all the jobs, like the late
/// bikes in the factory, can't be the reason for one of them, so it is not in this list.
pub const THINGS: [(Thing, &str); 20] = [
    (TimeToSpare, "time to spare"),
    (Rush, "rush"),
    (WorkLeft, "work left"),
    (Length, "length"),
    (HalfDone, "half done"),
    (Speed, "speed"),
    (OtherSkills, "other skills"),
    (NeededElsewhere, "needed elsewhere"),
    (TimeLeftInShift, "time left in the shift"),
    (ColourChange, "colour change"),
    (ColourWaits, "colour waits"),
    (ColourComes, "colour comes"),
    (WorkHere, "work here"),
    (FreeHere, "free here"),
    (Unblocks, "unblocks"),
    (RoomAtNext, "room at the next step"),
    (WorkAtNext, "work at the next step"),
    (LargeMachine, "large machine"),
    (Material, "material"),
    (Price, "price"),
];

/// All that is known about one job. `lasts`: only for an AI that learned to look at the material.
#[derive(Clone, Copy)]
pub struct Known {
    pub job: Job,
    pub lasts: Option<Lasts>,
}

impl Known {
    /// The same job, if this one thing were as it is with another job.
    pub fn with(&self, thing: Thing, other: &Known) -> Known {
        let mut new = *self;
        let (job, theirs) = (&mut new.job, &other.job);
        match thing {
            TimeToSpare => {
                job.bike.to_spare = theirs.bike.to_spare;
                job.bike.past_deadline = theirs.bike.past_deadline;
                job.bike.pressing = theirs.bike.pressing;
                job.bike.late_cost = theirs.bike.late_cost;
                job.bike.due_this_week = theirs.bike.due_this_week;
            }
            Rush => {
                job.bike.rush = theirs.bike.rush;
                job.bike.points = theirs.bike.points;
            }
            WorkLeft => {
                job.bike.work_left = theirs.bike.work_left;
                job.bike.steps_left = theirs.bike.steps_left;
            }
            // Half as fast is twice as long. The minutes at speed 1.0 stay the ones of one of the two jobs.
            Length => job.minutes = theirs.minutes * theirs.pair.speed / job.pair.speed,
            Speed => {
                job.minutes *= job.pair.speed / theirs.pair.speed;
                job.pair.speed = theirs.pair.speed;
                job.pair.slower_than_best = theirs.pair.slower_than_best;
            }
            HalfDone => job.bike.paused = theirs.bike.paused,
            OtherSkills => job.pair.skills = theirs.pair.skills,
            NeededElsewhere => job.pair.needed_elsewhere = theirs.pair.needed_elsewhere,
            TimeLeftInShift => job.pair.shift_left = theirs.pair.shift_left,
            ColourChange => {
                job.colour_change_minutes = theirs.colour_change_minutes;
                job.wait_for_lost_colour = theirs.wait_for_lost_colour;
                job.already_in_new_colour = theirs.already_in_new_colour;
            }
            ColourWaits => job.wait_for_new_colour = theirs.wait_for_new_colour,
            ColourComes => job.bike.share_of_its_colour = theirs.bike.share_of_its_colour,
            WorkHere => {
                job.bike.here.work_waiting = theirs.bike.here.work_waiting;
                job.bike.here.places_taken = theirs.bike.here.places_taken;
                job.bike.pressing_here = theirs.bike.pressing_here;
            }
            FreeHere => {
                job.bike.here.free_workers = theirs.bike.here.free_workers;
                job.bike.here.free_machines = theirs.bike.here.free_machines;
            }
            Unblocks => job.bike.can_unblock = theirs.bike.can_unblock,
            RoomAtNext => job.next.places_taken = theirs.next.places_taken,
            WorkAtNext => {
                job.next.work_waiting = theirs.next.work_waiting;
                job.next.free_machines = theirs.next.free_machines;
                job.next.broken_share = theirs.next.broken_share;
            }
            LargeMachine => {
                job.together = theirs.together;
                job.pair.room = theirs.pair.room;
                job.pair.people = theirs.pair.people;
                job.steps_done = theirs.steps_done;
            }
            Material => new.lasts = other.lasts,
            Price => job.bike.price = theirs.bike.price,
        }
        new
    }

    /// The number that says the most about this thing, for a sentence. Times are in opening minutes.
    pub fn number(&self, thing: Thing) -> f64 {
        let Job {
            bike, pair, next, ..
        } = &self.job;
        match thing {
            TimeToSpare => bike.to_spare,
            Rush => f64::from(u8::from(bike.rush)),
            WorkLeft => bike.steps_left,
            Length => self.job.minutes * pair.speed,
            HalfDone => f64::from(u8::from(bike.paused)),
            Speed => pair.speed,
            OtherSkills => pair.skills,
            NeededElsewhere => pair.needed_elsewhere,
            TimeLeftInShift => pair.shift_left,
            ColourChange => self.job.colour_change_minutes,
            ColourWaits => self.job.wait_for_new_colour,
            ColourComes => bike.share_of_its_colour,
            WorkHere => bike.here.work_waiting,
            FreeHere => bike.here.free_machines,
            Unblocks => bike.can_unblock,
            RoomAtNext => next.places_taken,
            WorkAtNext => next.work_waiting,
            LargeMachine => self.job.together,
            // In days. Much of everything is without end, and a page can't write that.
            Material => self.lasts.map_or(0.0, |lasts| lasts.scarcest.min(1000.0)),
            Price => bike.price,
        }
    }
}
