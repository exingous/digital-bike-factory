// Turns the events of a week into where each bike, cart, worker and mechanic is, and into what the
// page counts. No drawing and no React here. Minutes count from the first morning of the week.

import type { Event, Factory, FindWay, Square, Week } from "./simulator.ts";

export const MINUTES_PER_DAY = 24 * 60;

/** How one method played the week. Every list is in order of time. */
export type Moves = {
  orders: Order[];
  jobs: Job[][]; // of each machine
  repairs: Broken[][]; // of each machine
  rides: Ride[][]; // of each cart
  blocks: Block[];
};

export type Order = {
  number: number; // in the week, from 0
  model: number;
  colour: string;
  rush: boolean;
  arrives: number; // on paper. The bike exists when its first job starts.
  deadline: number;
  painted: number; // Infinity: never
  gone: number; // finished; Infinity: never
  firstStep: number;
  moves: Move[];
  places: Place[];
};

/** From this minute on, until the next move, the bike is there. */
type Move = { minute: number } & (
  | { what: "works" | "beside"; machine: number } // beside it, until a cart comes
  // It is done, but can't leave the machine: no place before its next step, or no room beside it.
  | { what: "stuck"; machine: number; since: number; waitsFor: "room" | "cart"; nextStep: number }
  | { what: "waits"; step: number } // in the area before this step
  | { what: "rides" | "gone" }
);

/** One machine stood still because its bike could not leave. Not the time when it was broken: then
 * it would have stood still anyway. */
export type Block = {
  machine: number;
  before: number | null; // no room before this step; null: no cart had fetched the bike beside it
  from: number;
  until: number;
};

/** A place in a waiting area is kept from the moment a bike sets off to it, until its job starts. */
type Place = { area: number; from: number; until: number; slot: number };

export type Job = {
  from: number;
  until: number;
  worker: number;
  minutes: number; // what it takes if the machine doesn't break
  newColour?: { from: string; to: string; until: number }; // the paint is changed first
};

export type Broken = {
  from: number;
  until: number; // Infinity: not repaired this week
  partArrives: number; // the same as `from` if no part is needed
  visits: { from: number; until: number; mechanic: number; minutesLeft: number }[];
};

export type Ride = {
  sent: number;
  fetches: number;
  arrives: number;
  order: number;
  machine: number;
  nextStep: number;
  empty: Square[]; // the way to the machine
  loaded: Square[]; // the way from there to the next step
};

const NEVER = Number.POSITIVE_INFINITY;

export function movesOf(factory: Factory, week: Week, events: Event[], findWay: FindWay): Moves {
  const { machine_steps, base_minutes, carts, paint_step } = factory.numbers;
  const nextStep = (order: number, after: number) =>
    base_minutes[week.orders[order].model].findIndex((mins, step) => step > after && mins !== null);
  const orders: Order[] = week.orders.map((order, number) => ({
    number,
    model: order.model,
    colour: week.colours[order.colour],
    rush: order.rush,
    arrives: order.release,
    deadline: order.deadline,
    painted: NEVER,
    gone: NEVER,
    firstStep: nextStep(number, -1),
    moves: [],
    places: [],
  }));
  const jobs: Job[][] = factory.machines.map(() => []);
  const repairs: Broken[][] = factory.machines.map(() => []);
  const rides: Ride[][] = Array.from({ length: carts?.number ?? 0 }, () => []);
  const paint = factory.machines.map((): string | undefined => undefined); // on each machine now
  const keepPlace = (order: Order, area: number, from: number) =>
    order.places.push({ area, from, until: NEVER, slot: 0 });

  for (const event of events) {
    const { minute, what, machine } = event;
    switch (what) {
      case "start": {
        const order = orders[event.order];
        const { worker, plannedMinutes, paintChangeMinutes } = event;
        const minutes = plannedMinutes + paintChangeMinutes;
        const job: Job = { from: minute, until: NEVER, worker, minutes };
        if (machine_steps[machine] === paint_step) {
          const [from, to] = [paint[machine], order.colour];
          const until = minute + paintChangeMinutes;
          if (from !== undefined && until > minute) job.newColour = { from, to, until };
          paint[machine] = to;
        }
        jobs[machine].push(job);
        order.moves.push({ minute, what: "works", machine });
        const place = order.places.at(-1);
        if (place) place.until = minute;
        break;
      }
      case "pause": {
        const job = jobs[machine][jobs[machine].length - 1];
        job.until = minute;
        // The machine broke before the new colour was in it.
        if (job.newColour && minute <= job.newColour.until) paint[machine] = job.newColour.from;
        const order = orders[event.order];
        const step = machine_steps[machine];
        order.moves.push({ minute, what: "waits", step }); // put aside, before the same step
        keepPlace(order, step, minute);
        break;
      }
      case "end": {
        const job = jobs[machine][jobs[machine].length - 1];
        job.until = minute;
        job.minutes = minute - job.from;
        const order = orders[event.order];
        const step = machine_steps[machine];
        if (step === paint_step) order.painted = minute;
        const next = nextStep(event.order, step);
        if (next === -1) {
          order.gone = minute;
          order.moves.push({ minute, what: "gone" });
        } else {
          order.moves.push({ minute, what: "beside", machine });
          keepPlace(order, next, minute);
        }
        break;
      }
      case "blocked": {
        const order = orders[event.order];
        order.places.pop(); // there was none
        const { nextStep } = event;
        const stuck = { machine, since: minute, waitsFor: "room", nextStep } as const;
        order.moves.push({ minute, what: "stuck", ...stuck });
        break;
      }
      case "spot taken":
      case "moved on": {
        const order = orders[event.order];
        const before = order.moves[order.moves.length - 1];
        const since = before.what === "stuck" ? before.since : minute;
        if (what === "spot taken") {
          const { nextStep } = event;
          const stuck = { machine, since, waitsFor: "cart", nextStep } as const;
          order.moves.push({ minute, what: "stuck", ...stuck });
        } else {
          order.moves.push({ minute, what: "beside", machine });
        }
        // It was blocked, and now a place is free.
        if (order.places.at(-1)?.until !== NEVER) keepPlace(order, event.nextStep, minute);
        break;
      }
      case "cart sent": {
        const { order, cart, nextStep, fetches, arrives } = event;
        orders[order].moves.push(
          { minute: fetches, what: "rides" },
          { minute: arrives, what: "waits", step: nextStep },
        );
        const before = rides[cart].at(-1);
        const stood = before ? factory.areas[before.nextStep].sign : "IN";
        const { sign } = factory.machines[machine];
        const empty = findWay(stood, sign);
        const loaded = findWay(sign, factory.areas[nextStep].sign);
        rides[cart].push({
          sent: minute,
          fetches,
          arrives,
          order,
          machine,
          nextStep,
          empty,
          loaded,
        });
        break;
      }
      case "breakdown": {
        const partArrives = minute + event.waitForPartMinutes;
        // It can't break twice, so an event for a machine that is already broken doesn't exist.
        repairs[machine].push({ from: minute, until: NEVER, partArrives, visits: [] });
        break;
      }
      case "sent": {
        const { mechanic, minutesLeft } = event;
        const visit = { from: minute, until: NEVER, mechanic, minutesLeft };
        repairs[machine][repairs[machine].length - 1].visits.push(visit);
        break;
      }
      case "stopped":
      case "repaired": {
        const broken = repairs[machine][repairs[machine].length - 1];
        broken.visits[broken.visits.length - 1].until = minute;
        if (what === "repaired") broken.until = minute;
        break;
      }
    }
  }
  giveSlots(orders, factory.areas.length);
  const closes = (week.days - 1) * MINUTES_PER_DAY + factory.numbers.open_minutes; // the last time
  return { orders, jobs, repairs, rides, blocks: blocksOf(orders, repairs, closes) };
}

function blocksOf(orders: Order[], repairs: Broken[][], closes: number): Block[] {
  return orders.flatMap(({ moves }) =>
    moves.flatMap((move, place) => {
      if (move.what !== "stuck") return [];
      const { machine, waitsFor, nextStep } = move;
      const end = moves[place + 1]?.minute ?? closes;
      const before = waitsFor === "room" ? nextStep : null;
      return withoutRepairs(move.minute, end, repairs[machine]).map(([from, until]) => ({
        machine,
        before,
        from,
        until,
      }));
    }),
  );
}

/** Each bike gets the first free slot of its area and keeps it, so that it doesn't jump around when
 * another one leaves. */
function giveSlots(orders: Order[], areas: number): void {
  const freeFrom: number[][] = Array.from({ length: areas }, () => []); // each slot of each area
  const places = orders.flatMap((order) => order.places);
  for (const place of places.sort((one, other) => one.from - other.from)) {
    const slots = freeFrom[place.area];
    const free = slots.findIndex((minute) => minute <= place.from);
    place.slot = free === -1 ? slots.length : free;
    slots[place.slot] = place.until;
  }
}

/** The last one that has begun at this minute, of a list in order of time. */
export function latest<Item>(
  list: Item[],
  minute: number,
  begins: (item: Item) => number,
): Item | undefined {
  // Halve the part where it can be, until nothing is left: 10 looks for 1000 items.
  let [low, high] = [0, list.length];
  while (low < high) {
    const middle = (low + high) >> 1;
    if (begins(list[middle]) <= minute) low = middle + 1;
    else high = middle;
  }
  return list[low - 1];
}

export type Results = {
  late: number[]; // the minute each order became late
  finished: number[]; // the minute each bike was finished
  blocked: Span[]; // one machine stood still
};
type Span = [from: number, until: number];

/** What the page counts on the day that opens at the minute `morning`, to know the numbers of any
 * moment of it. */
export function resultsOf(factory: Factory, moves: Moves, morning: number): Results {
  const closes = morning + factory.numbers.open_minutes;
  const late: number[] = [];
  const finished: number[] = [];
  for (const { deadline, gone } of moves.orders) {
    if (gone < morning) continue; // not here today
    if (gone <= closes) finished.push(gone);
    if (gone > deadline) late.push(Math.max(deadline + 1, morning));
  }
  const blocked = moves.blocks
    .map(({ from, until }): Span => [Math.max(from, morning), Math.min(until, closes)])
    .filter(([from, until]) => from < until);
  return { late, finished, blocked };
}

/** What is left of the time from `start` to `end` without the times when the machine was broken. */
function withoutRepairs(start: number, end: number, repairs: Broken[]): Span[] {
  const spans: Span[] = [];
  let left = start;
  for (const { from, until } of repairs) {
    if (from >= end || until <= left) continue;
    spans.push([left, from]);
    left = until;
  }
  spans.push([left, end]);
  return spans.filter(([from, to]) => from < to);
}
