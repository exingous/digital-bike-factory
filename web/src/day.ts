// What is true at one whole minute. No drawing and no React here.

import { dateOfDay } from "../../rust/web/pkg/bikefactory_core.js";
import {
  type Call,
  type Conversion,
  type Express,
  factoryAt,
  isInHall,
  type Job,
  latest,
  MINUTES_PER_DAY,
  type Moves,
  type Order,
  type Results,
  type Stuck,
  stepAt,
  type Wait,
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
  | "in repair"
  | "in conversion" // a mechanic turns it into a machine for another step
  | "moving" // it is set up on its new place
  | "away"; // not in the hall: not delivered yet, or sold

export type Machine = {
  step: number; // during a conversion already the new one. -1: away
  state: State;
  conversion?: Conversion; // the one that goes on
  /** Those that are on it: several only on a large machine. Also on a broken one, if they were done and
   * could not leave. */
  bikes: (Bike & { stuck?: Stuck })[];
  job?: Job;
  stuck?: Stuck; // a bike on it is done: the one that can't leave for the longest time
  /** They wait here for a cart. Several only at a large machine. `noRoomBefore`: this one waits first for
   * a place before that step (D-075). */
  beside: (Bike & { noRoomBefore?: number })[];
  partArrives?: number;
  express?: Express; // a van brings that part, or has brought it
  call?: Call; // somebody comes from home to repair it, or is at work
  repaired?: number; // from 0 to 1
  ready?: number; // moving: until then
};

/** A machine in conversion still looks like the one that it was. */
export const looksLike = ({ step, conversion }: Machine) => conversion?.oldStep ?? step;

export type Area = {
  onPaper: number; // bikes that nobody has started
  lacking: number[]; // a material for each bike that waits here without what this step needs
  slots: (Bike | "kept" | undefined)[]; // kept: for a bike that is not here yet
  full: boolean;
};

/** A worker or a mechanic. Not on shift and at no machine: at home. */
export type Person = {
  onShift: boolean; // never when ill, nor in a week for which a seasonal worker was not asked
  machine?: number;
  place?: number; // of the people at that machine: from 0
  waits: boolean; // on purpose: there is something to do
};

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
  const now = factoryAt(moves, minute);
  const { workers, mechanics, places } = now.numbers;
  const minuteOfDay = minute % MINUTES_PER_DAY;
  const person = ({ start, end }: { start: number; end: number }, waits: Wait[]): Person => ({
    onShift: start <= minuteOfDay && minuteOfDay < end,
    waits: minute < (latest(waits, minute, ({ from }) => from)?.until ?? 0),
  });
  const today = Math.floor(minute / MINUTES_PER_DAY);
  const week = weekOf(factory, today) - 1;
  const isGone = (isWorker: boolean, number: number) =>
    moves.gone.some(
      (one) =>
        one.isWorker === isWorker &&
        one.person === number &&
        one.minute <= minute &&
        Math.floor(one.minute / MINUTES_PER_DAY) === today,
    );
  const worker = (number: number): Person => {
    const hired = moves.newcomers[number - workers.length];
    // Who is to be hired isn't there before the first day, which may be after the end of this run.
    const isToCome = number >= workers.length && !(hired && minute >= hired.from);
    if (isToCome) return { onShift: false, waits: false };
    const shift = hired?.shift ?? workers[number].shift;
    const { onShift, waits } = person(shift, moves.waits.workers[number]);
    const comes = moves.seasonal.get(number)?.includes(week) ?? true;
    const hasLeft = minute >= (moves.left.get(number) ?? Infinity);
    const isMissing = hasLeft || moves.ill[number].includes(today) || isGone(true, number);
    return { onShift: onShift && comes && !isMissing, waits };
  };
  const mechanic = (shift: { start: number; end: number }, number: number): Person => {
    const { onShift, waits } = person(shift, moves.waits.mechanics[number]);
    return { onShift: onShift && !isGone(false, number), waits };
  };
  const floor: Floor = {
    minute,
    machines: factory.machines.map(({ sign }, machine) =>
      isInHall(now, sign)
        ? { step: stepAt(factory, moves, machine, minute), state: "idle", bikes: [], beside: [] }
        : { step: -1, state: "away", bikes: [], beside: [] },
    ),
    areas: factory.areas.map(() => ({ onPaper: 0, lacking: [], slots: [], full: false })),
    // As many as there are names: of everybody who is in this factory at any time of the run.
    workers: factory.workers.map((_, number) => worker(number)),
    mechanics: mechanics.map(mechanic),
  };

  floor.machines.forEach((machine, number) => {
    const job = latest(moves.jobs[number], minute, ({ from }) => from);
    if (job !== undefined && minute < job.until) {
      machine.job = job;
      const changes = job.newColour && minute < job.newColour.until;
      machine.state = changes ? "changes colour" : "works";
      job.workers.forEach((worker, place) => {
        Object.assign(floor.workers[worker], { machine: number, place });
      });
    }
    const broken = latest(moves.repairs[number], minute, ({ from }) => from);
    if (broken !== undefined && minute < broken.until) {
      const { partArrives, visits, express, call } = broken;
      machine.partArrives = partArrives;
      machine.express = express;
      machine.call = call;
      const visit = visits.find(({ from, until }) => from <= minute && minute < until);
      if (visit) {
        machine.state = "in repair";
        machine.repaired = (minute - visit.from) / visit.minutesLeft;
        floor.mechanics[visit.mechanic].machine = number;
      } else {
        machine.state = minute < partArrives ? "waits for part" : "waits for mechanic";
      }
    }
    const conversion = latest(moves.conversions[number], minute, ({ from }) => from);
    if (conversion !== undefined && minute < conversion.until) {
      machine.state = "in conversion";
      machine.conversion = conversion;
      floor.mechanics[conversion.mechanic].machine = number;
    }
    const moving = latest(moves.movings[number], minute, ({ from }) => from);
    if (machine.state === "idle" && moving !== undefined && minute < moving.until) {
      machine.state = "moving";
      machine.ready = moving.until;
    }
  });

  for (const order of moves.orders) {
    if (order.arrives > minute || order.gone <= minute) continue;
    const bike = bikeOf(order, minute);
    const move = latest(order.moves, minute, (move) => move.minute);
    const lacks = order.lacks.find(({ from, until }) => from <= minute && minute < until);
    switch (move?.what) {
      case undefined:
        floor.areas[order.steps[0]].onPaper++;
        if (lacks) floor.areas[order.steps[0]].lacking.push(lacks.material);
        break;
      case "works":
        floor.machines[move.machine].bikes.push(bike);
        break;
      case "stuck": {
        const machine = floor.machines[move.machine];
        machine.bikes.push({ ...bike, stuck: move });
        // One without a place says more than one that only waits for a cart.
        const isWorse = ({ waitsFor, since }: Stuck) =>
          waitsFor === move.waitsFor ? since > move.since : waitsFor === "cart";
        if (machine.stuck === undefined || isWorse(machine.stuck)) machine.stuck = move;
        if (machine.state === "idle") machine.state = "blocked"; // else it is broken too
        break;
      }
      case "beside": {
        const { noRoom } = move;
        const noRoomBefore = noRoom && minute < noRoom.until ? noRoom.nextStep : undefined;
        floor.machines[move.machine].beside.push({ ...bike, noRoomBefore });
        break;
      }
    }
    const place = latest(order.places, minute, ({ from }) => from);
    if (place !== undefined && minute < place.until) {
      floor.areas[place.area].slots[place.slot] = move?.what === "waits" ? bike : "kept";
      if (lacks) floor.areas[place.area].lacking.push(lacks.material);
    }
  }
  floor.areas.forEach((area, step) => {
    const taken = area.slots.filter((slot) => slot !== undefined).length;
    area.full = taken > 0 && taken >= (places[step] ?? Number.POSITIVE_INFINITY);
  });
  floor.machines.forEach((machine, number) => {
    sayIfNoRoomBeside(floor, factory, machine, number);
  });
  return floor;
}

/** A free place is not given to a bike that could not leave its machine anyway: the room beside it is
 * full of bikes without a place (D-075). Then that is what it waits for. */
function sayIfNoRoomBeside(floor: Floor, factory: Factory, machine: Machine, number: number) {
  const { beside, bikes } = machine;
  const large = factory.numbers.large_machines?.find((one) => one.machine === number);
  const isFull = beside.length >= (large?.bikes ?? 1);
  if (!isFull || beside.some(({ noRoomBefore }) => noRoomBefore === undefined)) return;
  for (const bike of bikes) {
    const { stuck } = bike;
    if (stuck?.waitsFor !== "room" || floor.areas[stuck.nextStep].full) continue;
    bike.stuck = { ...stuck, waitsFor: "beside" };
    if (machine.stuck === stuck) machine.stuck = bike.stuck;
  }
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

export type Numbers = { late: number; finished: number };

/** The results from the opening until this minute. */
export function numbersAt(results: Results, minute: number): Numbers {
  const until = (minutes: number[]) => minutes.filter((when) => when <= minute).length;
  return { late: until(results.late), finished: until(results.finished) };
}

/** "Thursday", or "Thursday of week 3" with the week. There is no Saturday: day 5 is a Monday. */
export function dayName(factory: Factory, day: number, withWeek = true): string {
  const { workingDays } = factory;
  const name = workingDays[day % workingDays.length];
  if (!withWeek) return name;
  const date = dateOf(factory, day);
  return date === undefined
    ? `${name} of week ${weekOf(factory, day)}`
    : `${name.slice(0, 3)} ${date}`;
}
/** "9 March". Made-up weeks have no dates. rust/src/past_orders.rs says which day of the calendar it is. */
export function dateOf({ firstMonday }: Factory, day: number): string | undefined {
  if (firstMonday === undefined) return undefined;
  const date = new Date(dateOfDay(firstMonday, day)); // at midnight in Greenwich, and read there again
  return date.toLocaleDateString("en-GB", { day: "numeric", month: "long", timeZone: "UTC" });
}
export const weekOf = ({ workingDays }: Pick<Factory, "workingDays">, day: number) =>
  Math.floor(day / workingDays.length) + 1;

/** Minute 560 of a day that opens at 08:00 is "17:20". */
export function clock(factory: Factory, minuteOfDay: number): string {
  const total = factory.opens + minuteOfDay;
  const two = (number: number) => String(number).padStart(2, "0");
  return `${two(Math.floor(total / 60))}:${two(total % 60)}`;
}
