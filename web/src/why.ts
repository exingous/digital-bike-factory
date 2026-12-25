// Why a machine stands still at one minute, and where a jam begins. Only from what everybody in the
// factory can know then: planned times, not real ones. words.ts says it in sentences.
// No drawing and no React here.

import type { Bike, Floor } from "./day.ts";
import { latest, MINUTES_PER_DAY, type Moves, type Stuck } from "./moves.ts";
import type { Factory } from "./simulator.ts";

/** What the page knows at one minute. */
export type Here = { factory: Factory; moves: Moves; floor: Floor };

/** What one can click on: a machine or an area, by its sign on the map, or a bike: "bike 411". */
const BIKE = "bike ";
export const thingOf = (bike: number) => `${BIKE}${bike}`;
/** The number of the order, if this thing is a bike. */
export const bikeIn = (thing: string | undefined) =>
  thing?.startsWith(BIKE) ? Number(thing.slice(BIKE.length)) : undefined;

export type Reason =
  | { why: "works" | "changes colour"; until: number } // as planned: it can take longer
  | ({ why: "blocked" } & Stuck)
  | { why: "waits for part"; until: number }
  // At this machine. Nowhere: nobody is on shift now. Then `lastAt` is where one still ends a repair.
  // `comesAt`: when the one is here who was called in for this machine.
  | { why: "waits for mechanic"; busyAt?: number; lastAt?: number; comesAt?: number }
  | {
      why: "in repair";
      until: number;
      isDone: boolean; // else the mechanic goes home first
      minutesAfterShift?: number; // that the mechanic stays for it
      mayStay?: true; // it is not known yet
    }
  | { why: "in conversion"; until: number }
  | { why: "nobody"; know: number } // bikes wait, but of those here who know the step, nobody is free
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
      const mechanic = floor.mechanics.find(({ onShift }) => onShift);
      if (mechanic) return { why: state, busyAt: mechanic.machine };
      const last = floor.mechanics.find(({ machine }) => machine !== undefined);
      return { why: state, lastAt: last?.machine };
    }
    case "in repair":
      return repairOf(factory, moves, floor, machine);
    case "in conversion":
      return { why: state, until: floor.machines[machine].conversion?.planned ?? floor.minute };
    default:
      if (stuck) {
        const { since, waitsFor, nextStep } = stuck;
        return { why: "blocked", since, waitsFor, nextStep };
      }
      return whyFree(factory, moves, floor, floor.machines[machine].step);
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
  const { mechanics, open_minutes, mechanic_stays } = factory.numbers;
  const { end } = mechanics[visit.mechanic];
  const goesHome = morning + end;
  if (ends <= goesHome) return { why: "in repair", until: ends, isDone: true };
  // Before midnight everybody knows who will stay: nobody comes then who could go on with it. In the
  // afternoon it depends on what else is broken at the end of the shift.
  const isKnown = end === open_minutes || goesHome <= minute;
  const minutesAfterShift = ends - goesHome;
  if (visit.staysFrom !== undefined && isKnown) {
    return { why: "in repair", until: ends, isDone: true, minutesAfterShift };
  }
  const mayStay = !isKnown && minutesAfterShift <= (mechanic_stays?.at_most_minutes ?? 0);
  return {
    ...{ why: "in repair", until: goesHome, isDone: false },
    ...(mayStay ? { mayStay } : {}),
  };
}

/** Whoever runs the factory never leaves a job undone that can start (D-021). So a free machine has no
 * bike, or no worker. */
function whyFree(factory: Factory, moves: Moves, floor: Floor, step: number): Reason {
  if (!floor.workers.some(({ onShift }) => onShift)) return { why: "closed" };
  const { onPaper, slots } = floor.areas[step];
  if (onPaper + waitingAt(floor, step).length > 0) {
    const knows = (worker: number) => factory.numbers.workers[worker].speeds[step] !== null;
    const know = floor.workers.filter(({ onShift }, worker) => onShift && knows(worker));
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
