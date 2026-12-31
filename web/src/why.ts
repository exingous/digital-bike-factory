// Why a machine stands still at one minute, and where a jam begins. Only from what everybody in the
// factory can know then: planned times, not real ones. words.ts says it in sentences.
// No drawing and no React here.

import type { Bike, Floor } from "./day.ts";
import { latest, MINUTES_PER_DAY, type Moves, type Order, type Stuck } from "./moves.ts";
import type { Factory, Warehouse } from "./simulator.ts";

/** What the page knows at one minute. `warehouse`: only in a factory with stock. */
export type Here = { factory: Factory; moves: Moves; floor: Floor; warehouse?: Warehouse };

/** What one can click on: a machine or an area, by its sign on the map, a bike: "bike 411", an order
 * of a customer: "order 87", or a worker or a mechanic: "person Noah". */
const BIKE = "bike ";
const ORDER = "order ";
export const thingOf = (bike: number) => `${BIKE}${bike}`;
export const thingOfOrder = (order: number) => `${ORDER}${order}`;
const numberIn = (thing: string | undefined, what: string) =>
  thing?.startsWith(what) ? Number(thing.slice(what.length)) : undefined;
/** Its number, if this thing is a bike. */
export const bikeIn = (thing: string | undefined) => numberIn(thing, BIKE);
/** Its number, if this thing is an order. */
export const orderIn = (thing: string | undefined) => numberIn(thing, ORDER);

const PERSON = "person ";
export const thingOfPerson = (name: string) => `${PERSON}${name}`;
/** The name, if this thing is a person. */
export const personIn = (thing: string | undefined) =>
  thing?.startsWith(PERSON) ? thing.slice(PERSON.length) : undefined;

/** Where the person of this name is in the lists of a floor. */
export function findPerson({ workers, mechanics }: Factory, floor: Floor, name: string) {
  const worker = workers.indexOf(name);
  const isMechanic = worker < 0;
  const person = isMechanic ? floor.mechanics[mechanics.indexOf(name)] : floor.workers[worker];
  return { isMechanic, person };
}

/** The names of those who are at this machine now. */
export const peopleAt = ({ workers, mechanics }: Factory, floor: Floor, machine: number) => [
  ...workers.filter((_, one) => floor.workers[one].machine === machine),
  ...mechanics.filter((_, one) => floor.mechanics[one].machine === machine),
];

/** Where this bike is, by the sign on the map. Nowhere: not ordered yet, on a cart, or finished. */
export function signAt({ factory, moves, floor }: Here, bike: number): string | undefined {
  const { steps, arrives, moves: all, places } = moves.orders[bike];
  const move = latest(all, floor.minute, ({ minute }) => minute);
  switch (move?.what) {
    case undefined:
      return arrives <= floor.minute ? factory.areas[steps[0]].sign : undefined;
    case "works":
    case "stuck":
    case "beside":
      return factory.machines[move.machine].sign;
    case "waits": {
      const place = latest(places, floor.minute, ({ from }) => from);
      return factory.areas[place?.area ?? steps[0]].sign;
    }
    default:
      return undefined;
  }
}

/** The orders of customers with bikes that nobody has started, the one that is due first first. */
export function ordersOnPaper({ orders }: Moves, minute: number): number[] {
  const isOnPaper = ({ arrives, moves: [first] }: Order) =>
    arrives <= minute && (first === undefined || first.minute > minute);
  const due = new Map(orders.filter(isOnPaper).map(({ of, deadline }) => [of, deadline]));
  return [...due].sort((one, other) => one[1] - other[1]).map(([of]) => of);
}

/** The bikes of an order of a customer. */
export const bikesOf = ({ orders }: Moves, order: number) =>
  orders.filter(({ of }) => of === order);

export type Reason =
  | { why: "works" | "changes colour"; until: number } // as planned: it can take longer
  | ({ why: "blocked" } & Stuck)
  | { why: "waits for part"; until: number }
  // At this machine. Nowhere: nobody is on shift now. Then `lastAt` is where one still ends a repair.
  // `comesAt`: when the one is here who was called in for this machine.
  // Waits: a mechanic is free, and waits on purpose.
  | {
      why: "waits for mechanic";
      busyAt?: number;
      lastAt?: number;
      comesAt?: number;
      waits?: true;
    }
  | {
      why: "in repair";
      until: number;
      isDone: boolean; // else the mechanic goes home first
      minutesAfterShift?: number; // that the mechanic stays for it
      mayStay?: true; // somebody says so when the shift ends
    }
  | { why: "in conversion" | "moving"; until: number }
  | { why: "away" }
  | { why: "no material"; materials: number[] } // all bikes that wait need some of these
  | { why: "on purpose" } // bikes wait, and somebody who knows the step waits for something better
  | { why: "nobody"; know: number } // bikes wait, but of those here who know the step, nobody is free
  | { why: "too few"; know: number; free: number; needs: number } // a large machine needs several
  | { why: "no bike"; onTheWay: number; comes?: number } // comes: with a cart that has it, or fetches it
  | { why: "closed" };

/** The machines of one step, and the waiting area before it. */
export type Link = { step: number; machines: { machine: number; reason: Reason }[] };

/** The bikes that are here, before this step. */
export const waitingAt = ({ areas }: Floor, step: number): Bike[] =>
  areas[step].slots.filter((slot) => typeof slot === "object");

export function reasonOf(factory: Factory, moves: Moves, floor: Floor, machine: number): Reason {
  const { state, job, stuck, call } = floor.machines[machine];
  switch (state) {
    case "works":
    case "changes colour":
      return { why: state, until: (job?.from ?? 0) + (job?.planned ?? 0) };
    case "waits for part":
      return { why: state, until: floor.machines[machine].partArrives ?? floor.minute };
    case "waits for mechanic": {
      if (call) return { why: state, comesAt: call.arrives };
      if (floor.mechanics.some(({ waits }) => waits)) return { why: state, waits: true };
      const mechanic = floor.mechanics.find(({ onShift }) => onShift);
      if (mechanic) return { why: state, busyAt: mechanic.machine };
      const last = floor.mechanics.find(({ machine }) => machine !== undefined);
      return { why: state, lastAt: last?.machine };
    }
    case "in repair":
      return repairOf(factory, moves, floor, machine);
    case "in conversion":
      return { why: state, until: floor.machines[machine].conversion?.planned ?? floor.minute };
    case "moving":
      return { why: state, until: floor.machines[machine].ready ?? floor.minute };
    case "away":
      return { why: state };
    default:
      if (stuck) {
        const { since, waitsFor, nextStep } = stuck;
        return { why: "blocked", since, waitsFor, nextStep };
      }
      return whyFree(factory, moves, floor, machine);
  }
}

function repairOf(factory: Factory, moves: Moves, floor: Floor, machine: number): Reason {
  const { minute } = floor;
  const visit = latest(moves.repairs[machine], minute, ({ from }) => from)?.visits.findLast(
    ({ from }) => from <= minute,
  );
  if (visit === undefined) throw new Error("nobody repairs a machine that is in repair");
  const ends = visit.from + visit.minutesLeft;
  if (floor.machines[machine].call) return { why: "in repair", until: ends, isDone: true };
  const morning = visit.from - (visit.from % MINUTES_PER_DAY);
  const { mechanics, mechanic_stays } = factory.numbers;
  const goesHome = morning + mechanics[visit.mechanic].end;
  if (ends <= goesHome) return { why: "in repair", until: ends, isDone: true };
  const minutesAfterShift = ends - goesHome;
  if (goesHome <= minute) {
    return { why: "in repair", until: ends, isDone: true, minutesAfterShift };
  }
  const isShort = minutesAfterShift <= (mechanic_stays?.at_most_minutes ?? 0);
  const mayStay = isShort && goesHome < moves.closes; // then nobody uses the machine any more
  return {
    ...{ why: "in repair", until: goesHome, isDone: false },
    ...(mayStay ? { mayStay } : {}),
  };
}

export const largeOf = ({ numbers }: Factory, machine: number) =>
  numbers.large_machines?.find((one) => one.machine === machine);

/** What a job there is about, in the order of the work. Whoever works there has to know all of it. */
export function stepsAtOnce(factory: Factory, machine: number, step: number): number[] {
  const large = largeOf(factory, machine);
  return large?.in_one_go ? [step, ...large.also].sort((one, other) => one - other) : [step];
}

/** A free machine has no bike, no material or no worker, or whoever could work there waits on purpose. */
function whyFree(factory: Factory, moves: Moves, floor: Floor, machine: number): Reason {
  const { step } = floor.machines[machine];
  if (!floor.workers.some(({ onShift }) => onShift)) return { why: "closed" };
  const { onPaper, lacking, slots } = floor.areas[step];
  const bikes = onPaper + waitingAt(floor, step).length;
  if (bikes > 0 && bikes <= lacking.length) {
    return { why: "no material", materials: [...new Set(lacking)] };
  }
  if (bikes > 0) {
    const steps = stepsAtOnce(factory, machine, step);
    const { workers } = factory.numbers;
    // Who was hired is after them, and has other steps.
    const knewAtFirst = (worker: number, step: number) =>
      worker < workers.length
        ? workers[worker].speeds[step] !== null
        : (moves.newcomers[worker - workers.length].knows & (1 << step)) !== 0;
    const knows = (worker: number) =>
      steps.every((one) => {
        const learned = moves.learned.some(
          (it) => it.worker === worker && it.step === one && it.from <= floor.minute,
        );
        return learned || knewAtFirst(worker, one);
      });
    const know = floor.workers.filter(({ onShift }, worker) => onShift && knows(worker));
    // Only if a job could start here. For several steps in one go the page can't tell: that also needs the
    // material of the later ones.
    const needs = largeOf(factory, machine)?.people ?? 1;
    const areEnough = know.filter(({ waits }) => waits).length >= needs;
    if (areEnough && steps.length === 1) return { why: "on purpose" };
    const free = know.filter(({ machine }) => machine === undefined).length;
    if (0 < free && free < needs) return { why: "too few", know: know.length, free, needs };
    return { why: "nobody", know: know.length };
  }
  const arrivals = ridesAt(moves, floor.minute)
    .filter(({ nextStep }) => nextStep === step)
    .map(({ arrives }) => arrives);
  const onTheWay = slots.filter((slot) => slot === "kept").length;
  return { why: "no bike", onTheWay, comes: arrivals.length ? Math.min(...arrivals) : undefined };
}

/** Of the carts that drive now, to a bike or with it. */
export const ridesAt = (moves: Moves, minute: number) =>
  moves.rides.flatMap((own) => {
    const ride = latest(own, minute, ({ sent }) => sent);
    return ride && minute < ride.arrives ? [ride] : [];
  });

/** Why bikes wait before this step: what its machines do. If one of them is blocked too, because the
 * area behind it is full, the machines there come next, and so on: the jam begins where none is. */
export function chainFrom(factory: Factory, moves: Moves, floor: Floor, first: number): Link[] {
  const steps = [first];
  const links: Link[] = [];
  for (const step of steps) {
    const machines = floor.machines.flatMap((one, machine) =>
      one.step === step ? [{ machine, reason: reasonOf(factory, moves, floor, machine) }] : [],
    );
    links.push({ step, machines });
    for (const { reason } of machines) {
      if (reason.why !== "blocked" || reason.waitsFor !== "room") continue;
      if (!steps.includes(reason.nextStep)) steps.push(reason.nextStep);
    }
  }
  return links.sort((one, other) => one.step - other.step);
}

/** None of its machines waits for a place farther on. */
export const isEnd = ({ machines }: Link) =>
  !machines.some(({ reason }) => reason.why === "blocked" && reason.waitsFor === "room");

/** Why the bike on this machine can't leave, or why the bikes in this area wait. Empty: they don't. */
export function chainBehind({ factory, moves, floor }: Here, sign: string): Link[] {
  const machine = factory.machines.findIndex((one) => one.sign === sign);
  if (machine >= 0) {
    const reason = reasonOf(factory, moves, floor, machine);
    const waits = reason.why === "blocked" && reason.waitsFor === "room";
    return waits ? chainFrom(factory, moves, floor, reason.nextStep) : [];
  }
  const step = factory.areas.findIndex((one) => one.sign === sign);
  const { onPaper, full } = floor.areas[step];
  const waits = full || onPaper + waitingAt(floor, step).length > 0;
  return waits ? chainFrom(factory, moves, floor, step) : [];
}
