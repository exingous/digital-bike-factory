// What is true at one whole minute. No drawing and no React here.

import {
  type Job,
  latest,
  MINUTES_PER_DAY,
  type Moves,
  type Order,
  type Results,
} from "./moves.ts";
import type { Factory } from "./simulator.ts";

export type Bike = {
  number: number;
  colour: string | null; // null: not painted yet
  rush: boolean;
  late: boolean;
};

export type State =
  | "idle"
  | "works"
  | "changes colour"
  | "blocked" // done, but the bike can't leave
  | "waits for part" // these three: it is broken
  | "waits for mechanic"
  | "in repair";

export type Machine = {
  state: State;
  bike?: Bike; // also on a broken machine, if it was done and could not leave
  job?: Job;
  stuckFor?: number; // minutes since the bike was done
  beside?: Bike; // waits here for a cart
  partArrives?: number;
  repaired?: number; // from 0 to 1
};

export type Area = {
  onPaper: number; // orders that nobody has started
  slots: (Bike | "kept" | undefined)[]; // kept: for a bike that is not here yet
  full: boolean;
};

/** A worker or a mechanic. Not on shift and at no machine: at home. */
export type Person = { onShift: boolean; machine?: number };

export type Floor = {
  minute: number;
  machines: Machine[];
  areas: Area[];
  workers: Person[];
  mechanics: Person[];
};

/** Where everything is at this minute. Only the carts are missing: carts.ts says where they are at
 * any moment, also between two minutes. */
export function floorAt(factory: Factory, moves: Moves, minute: number): Floor {
  const { workers, mechanics, places } = factory.numbers;
  const minuteOfDay = minute % MINUTES_PER_DAY;
  const person = ({ start, end }: { start: number; end: number }): Person => ({
    onShift: start <= minuteOfDay && minuteOfDay < end,
  });
  const floor: Floor = {
    minute,
    machines: factory.machines.map(() => ({ state: "idle" })),
    areas: factory.areas.map(() => ({ onPaper: 0, slots: [], full: false })),
    workers: workers.map(({ shift }) => person(shift)),
    mechanics: mechanics.map(person),
  };

  floor.machines.forEach((machine, number) => {
    const job = latest(moves.jobs[number], minute, ({ from }) => from);
    if (job !== undefined && minute < job.until) {
      machine.job = job;
      const changes = job.newColour && minute < job.newColour.until;
      machine.state = changes ? "changes colour" : "works";
      floor.workers[job.worker].machine = number;
    }
    const broken = latest(moves.repairs[number], minute, ({ from }) => from);
    if (broken !== undefined && minute < broken.until) {
      const { partArrives, visits } = broken;
      const visit = visits.find(({ from, until }) => from <= minute && minute < until);
      if (visit) {
        machine.state = "in repair";
        machine.repaired = (minute - visit.from) / visit.minutesLeft;
        floor.mechanics[visit.mechanic].machine = number;
      } else {
        machine.state = minute < partArrives ? "waits for part" : "waits for mechanic";
        machine.partArrives = partArrives;
      }
    }
  });

  for (const order of moves.orders) {
    if (order.arrives > minute || order.gone <= minute) continue;
    const bike = bikeOf(order, minute);
    const move = latest(order.moves, minute, (move) => move.minute);
    switch (move?.what) {
      case undefined:
        floor.areas[order.steps[0]].onPaper++;
        break;
      case "works":
        floor.machines[move.machine].bike = bike;
        break;
      case "stuck": {
        const machine = floor.machines[move.machine];
        machine.bike = bike;
        machine.stuckFor = minute - move.since;
        if (machine.state === "idle") machine.state = "blocked"; // else it is broken too
        break;
      }
      case "beside":
        floor.machines[move.machine].beside = bike;
        break;
    }
    const place = latest(order.places, minute, ({ from }) => from);
    if (place !== undefined && minute < place.until) {
      floor.areas[place.area].slots[place.slot] = move?.what === "waits" ? bike : "kept";
    }
  }
  floor.areas.forEach((area, step) => {
    const taken = area.slots.filter((slot) => slot !== undefined).length;
    area.full = taken >= (places[step] ?? Number.POSITIVE_INFINITY);
  });
  return floor;
}

/** Asks `floorAt`, and remembers the last two answers: the page asks again and again for the same
 * minute, and for the one before. */
export function rememberFloors(factory: Factory, moves: Moves): (minute: number) => Floor {
  let known: Floor[] = [];
  return (minute) => {
    const floor = known.find((one) => one.minute === minute) ?? floorAt(factory, moves, minute);
    if (!known.includes(floor)) known = [floor, ...known.slice(0, 1)];
    return floor;
  };
}

export function bikeOf(order: Order, minute: number): Bike {
  return {
    number: order.number,
    colour: order.painted <= minute ? order.colour : null,
    rush: order.rush,
    late: order.deadline < minute,
  };
}

export type Numbers = { late: number; blockedHours: number; finished: number };

/** The results from the opening until this minute. */
export function numbersAt(results: Results, minute: number): Numbers {
  const until = (minutes: number[]) => minutes.filter((when) => when <= minute).length;
  const blocked = results.blocked.map(([from, to]) => Math.max(Math.min(to, minute) - from, 0));
  return {
    late: until(results.late),
    blockedHours: blocked.reduce((sum, minutes) => sum + minutes, 0) / 60,
    finished: until(results.finished),
  };
}

/** Minute 560 of a day that opens at 08:00 is "17:20". */
export function clock(factory: Factory, minuteOfDay: number): string {
  const total = factory.opens + minuteOfDay;
  const two = (number: number) => String(number).padStart(2, "0");
  return `${two(Math.floor(total / 60))}:${two(total % 60)}`;
}
