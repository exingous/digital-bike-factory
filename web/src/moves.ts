// Turns the events of a week into where each bike, cart, worker and mechanic is, and into what the
// page counts. No drawing and no React here. Minutes count from the first morning of the week.

import type { Factory, FindWay, MachineEvent, PlayedWeek, Square, Week } from "./simulator.ts";

export const MINUTES_PER_DAY = 24 * 60;

/** How one method played the week. Every list is in order of time. */
export type Moves = {
  orders: Order[]; // each bike, those of one order of a customer one after the other
  jobs: Job[][]; // of each machine
  repairs: Broken[][]; // of each machine
  conversions: Conversion[][]; // of each machine
  movings: Wait[][]; // of each machine: it stands on its new place, and nobody can use it yet
  halls: Hall[]; // the first one from 0, then another one after each machine that came, moved or left
  rides: Ride[][]; // of each cart
  blocks: Block[];
  waits: { workers: Wait[][]; mechanics: Wait[][] }; // on purpose, of each person
  seasonal: Map<number, number[]>; // of each seasonal worker, the weeks in which they come, from 0
  ill: number[][]; // of each worker, the days when they are missing, from 0
  gone: { isWorker: boolean; person: number; minute: number }[]; // sent home, until the next morning
  learned: Learned[]; // who has had the last lesson of a step, in order of time
  /** Each morning, if the factory has that rule (D-075): may finished bikes wait beside their machine? */
  cartRules: { from: number; mayWaitBeside: boolean }[];
  closes: number; // for the last time
};

/** The factory as it is from this minute on. */
type Hall = { from: number; factory: Factory };

export type Order = {
  number: number; // of the bike, from 0
  of: number; // the order of the customer: its place in the file of the week
  model: number;
  colour: string;
  rush: boolean;
  arrives: number; // on paper. The bike exists when its first job starts. Infinity: never ordered
  deadline: number;
  painted: number; // Infinity: never
  gone: number; // finished; Infinity: never
  steps: number[]; // that its model needs
  moves: Move[];
  places: Place[];
  lacks: { material: number; from: number; until: number }[]; // too little of it for the next step
};

/** From this minute on, until the next move, the bike is there. */
type Move = { minute: number } & (
  | { what: "works"; machine: number; place: number } // of the bikes that are on it together, from 0
  /** Until a cart comes. `noRoom`: none comes yet, as there is no place before its next step (D-075). */
  | { what: "beside"; machine: number; place: number; noRoom?: { nextStep: number; until: number } }
  // It is done, but can't leave the machine: no place before its next step, or no room beside it.
  | ({ what: "stuck"; machine: number; place: number } & Stuck)
  | { what: "rides" | "waits" | "gone" }
);

/** A bike is done since this minute, but can't leave its machine. No room: in the area before its next
 * step. No cart: none has fetched yet the bike that stands beside the machine. Beside: there is room in
 * that area, but not beside the machine, where bikes wait without a place (D-075). `day.ts` says that. */
export type Stuck = { since: number; waitsFor: "room" | "cart" | "beside"; nextStep: number };

/** A place in a waiting area is kept from the moment a bike sets off to it, until its job starts. */
type Place = { area: number; from: number; until: number; slot: number };

export type Job = {
  from: number;
  until: number;
  workers: number[]; // the first one, and who helps at a large machine
  lesson?: number; // then the second one learns from the first. From 1: how many-th lesson
  bikes: number; // that went in together
  step: number;
  lastStep: number; // some large machines do several in one go. Else the same.
  minutes: number; // what it takes if the machine doesn't break. Nobody knows this before the end,
  planned: number; // but everybody knows this.
  newColour?: { from: string; to: string; until: number }; // the paint is changed first
};

/** From `from` on, this worker does the step alone: slowly at first (D-069). */
export type Learned = {
  worker: number;
  teacher: number; // of the last lesson, which was at `machine`
  step: number;
  machine: number;
  from: number;
  alone: number[]; // when each job alone ended
};

/** One machine had a bike that could not leave it. */
export type Block = {
  machine: number;
  before?: number; // the step without a free place before it. None: a cart was missing.
  from: number;
  until: number;
  number: number; // in the order in which they ended, also within a minute
};

export type Broken = {
  from: number;
  until: number; // Infinity: not repaired this week
  partArrives: number; // the same as `from` if no part is needed
  express?: Express; // a van brings the part
  call?: Call; // somebody comes from home to repair it
  visits: Visit[];
};

/** Of a mechanic. `staysFrom`: then the shift ended, and the mechanic stays until it is done, as
 * everybody does who was called in. */
type Visit = {
  from: number;
  until: number;
  mechanic: number;
  minutesLeft: number;
  staysFrom?: number;
};

export type Express = {
  insteadOf: number; // then the usual part would arrive
};

/** A mechanic who is at home was called in for one repair. */
export type Call = {
  mechanic: number;
  arrives: number;
  insteadOf: number; // then one on shift would have had time, as far as anybody knew
  repairMinutes: number;
};

/** A mechanic turns the machine into one for another step. */
export type Conversion = {
  from: number;
  until: number;
  planned: number; // until then, if the machine doesn't break first
  mechanic: number;
  oldStep: number;
  newStep: number;
  isLost: boolean; // it broke before that, so it stays what it was
};

/** A job or a repair could start, but this person waits for something better. */
export type Wait = { from: number; until: number };

export type Ride = {
  sent: number;
  fetches: number;
  arrives: number;
  orders: number[]; // several only from a large machine
  machine: number;
  nextStep: number;
  empty: Square[]; // the way to the machine
  loaded: Square[]; // the way from there to the next step
};

const NEVER = Number.POSITIVE_INFINITY;

function endAll(spans: { until: number }[], minute: number) {
  for (const span of spans) span.until = Math.min(span.until, minute);
}

export function movesOf(
  factory: Factory,
  week: Week,
  run: Pick<PlayedWeek, "events" | "neverOrdered"> & Partial<Pick<PlayedWeek, "placesIn">>,
  findWay: FindWay,
): Moves {
  const { events, neverOrdered, placesIn } = run;
  const { base_minutes, carts, paint_step } = factory.numbers;
  const stepsOf = (model: number) =>
    base_minutes[model].flatMap((minutes, step) => (minutes === null ? [] : [step]));
  const bikes = week.orders.flatMap((order, of) =>
    Array.from({ length: order.quantity }, () => ({ ...order, of })),
  );
  const orders: Order[] = bikes.map((order, number) => ({
    number,
    of: order.of,
    model: order.model,
    colour: week.colours[order.colour],
    rush: order.rush,
    arrives: order.release,
    deadline: order.deadline,
    painted: NEVER,
    gone: NEVER,
    steps: stepsOf(order.model),
    moves: [],
    places: [],
    lacks: [],
  }));
  for (const bike of neverOrdered) orders[bike].arrives = NEVER;
  const jobs: Job[][] = factory.machines.map(() => []);
  const repairs: Broken[][] = factory.machines.map(() => []);
  const conversions: Conversion[][] = factory.machines.map(() => []);
  const movings: Wait[][] = factory.machines.map(() => []);
  const halls: Hall[] = [{ from: 0, factory }];
  const rides: Ride[][] = Array.from({ length: carts?.number ?? 0 }, () => []);
  const blocks: Block[] = [];
  const stands = new Map<number, Block>(); // by order: a bike that can't leave its machine now
  const getsAway = (order: number, until: number) => {
    const block = stands.get(order);
    stands.delete(order);
    if (block === undefined || until <= block.from) return; // not for a part of a minute
    blocks.push({ ...block, until, number: blocks.length });
  };
  const paint = factory.machines.map((): string | undefined => undefined); // on each machine now
  const keepPlace = (order: Order, area: number, from: number) =>
    order.places.push({ area, from, until: NEVER, slot: 0 });

  const helpers: number[][] = factory.machines.map(() => []); // who has come for the next job

  const waits: Moves["waits"] = {
    workers: factory.numbers.workers.map(() => []),
    mechanics: factory.numbers.mechanics.map(() => []),
  };

  const seasonalShifts = factory.numbers.seasonal?.shifts ?? [];
  const seasonal: Moves["seasonal"] = new Map(
    seasonalShifts.flatMap(({ people }) => people.map((worker) => [worker, []])),
  );

  const ill = factory.numbers.workers.map((): number[] => []);
  const gone: Moves["gone"] = [];
  const learned: Learned[] = [];
  const cartRules: Moves["cartRules"] = [];
  // Of each machine: who learns along with the job that starts there next.
  type Pupil = { learner: number; lesson: number };
  const pupils = factory.machines.map((): Pupil | undefined => undefined);

  for (const event of events) {
    if (event.what === "ill") {
      ill[event.worker].push(Math.floor(event.minute / MINUTES_PER_DAY));
      continue;
    }
    if (event.what === "absent") {
      gone.push(event);
      continue;
    }
    if (event.what === "cart rule") {
      cartRules.push({ from: event.minute, mayWaitBeside: event.mayWaitBeside });
      continue;
    }
    if (event.what === "lesson") {
      pupils[event.machine] = event; // it comes just before the start of its job
      continue;
    }
    if (event.what === "lesson over") {
      const { learner: worker, worker: teacher, step, machine, minute: from } = event;
      if (event.lesson !== factory.numbers.lessons?.lessons_needed) continue;
      learned.push({ worker, teacher, step, machine, from, alone: [] });
      continue;
    }
    if (event.what === "asked for") {
      const come = seasonalShifts[event.shift].people.slice(0, event.people);
      for (const worker of come) seasonal.get(worker)?.push(event.week);
      continue;
    }
    if ("isWorker" in event) {
      const own = waits[event.isWorker ? "workers" : "mechanics"][event.person];
      if (event.what === "waits") own.push({ from: event.minute, until: NEVER });
      else own[own.length - 1].until = event.minute;
      continue;
    }
    if (event.what === "missing") {
      orders[event.order].lacks.push({
        material: event.material,
        from: event.minute,
        until: NEVER,
      });
    } else if (event.what === "there again") {
      for (const { lacks } of orders) {
        const these = lacks.filter(({ material }) => material === event.material);
        endAll(these, event.minute);
      }
    }
    if (!("machine" in event)) continue; // the rest about material, which nothing here shows yet
    const { minute, what, machine } = event;
    switch (what) {
      case "helps":
        helpers[machine].push(event.worker);
        break;
      case "start": {
        const order = orders[event.order];
        const { step, worker, plannedMinutes, paintChangeMinutes } = event;
        let job = jobs[machine].at(-1);
        if (job?.until !== NEVER) {
          const minutes = plannedMinutes + paintChangeMinutes;
          const workers = [worker, ...helpers[machine].splice(0)];
          const lastStep = lastStepOf(factory, machine, step);
          const known = { minutes, planned: minutes };
          job = { from: minute, until: NEVER, workers, bikes: 0, step, lastStep, ...known };
          const pupil = pupils[machine];
          if (pupil) {
            job.workers.push(pupil.learner);
            job.lesson = pupil.lesson;
            pupils[machine] = undefined;
          }
          if (step <= paint_step && paint_step <= lastStep) {
            const [from, to] = [paint[machine], order.colour];
            const until = minute + paintChangeMinutes;
            if (from !== undefined && until > minute) job.newColour = { from, to, until };
            paint[machine] = to;
          }
          jobs[machine].push(job);
        }
        endAll(order.lacks, minute);
        order.moves.push({ minute, what: "works", machine, place: job.bikes++ });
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
        order.moves.push({ minute, what: "waits" }); // put aside, before the same step
        keepPlace(order, event.step, minute);
        break;
      }
      case "end": {
        const job = jobs[machine][jobs[machine].length - 1];
        job.until = minute;
        job.minutes = minute - job.from;
        for (const one of learned) {
          const did = job.workers.includes(one.worker) && job.step <= one.step;
          if (did && one.step <= job.lastStep) one.alone.push(minute);
        }
        const order = orders[event.order];
        if (job.step <= paint_step && paint_step <= job.lastStep) order.painted = minute;
        const next = order.steps.find((other) => other > job.lastStep);
        if (next === undefined) {
          order.gone = minute;
          order.moves.push({ minute, what: "gone" });
        } else {
          order.moves.push({ minute, what: "beside", machine, place: 0 });
          keepPlace(order, next, minute);
        }
        break;
      }
      case "blocked": {
        const order = orders[event.order];
        order.places.pop(); // there was none
        const { nextStep } = event;
        const stuck: Stuck = { since: minute, waitsFor: "room", nextStep };
        order.moves.push({ minute, what: "stuck", machine, place: placeOn(order), ...stuck });
        stands.set(event.order, {
          machine,
          before: nextStep,
          from: minute,
          until: NEVER,
          number: 0,
        });
        break;
      }
      case "put beside": {
        // The machine is free of it, but it has no place yet.
        getsAway(event.order, minute);
        const noRoom = { nextStep: event.nextStep, until: NEVER };
        orders[event.order].moves.push({ minute, what: "beside", machine, place: 0, noRoom });
        break;
      }
      case "spot taken":
      case "moved on": {
        const order = orders[event.order];
        const before = order.moves[order.moves.length - 1];
        if (before.what === "beside" && before.noRoom?.until === NEVER) {
          before.noRoom.until = minute; // it stands where it stood, and now has a place
          keepPlace(order, event.nextStep, minute);
          break;
        }
        const since = before.what === "stuck" ? before.since : minute;
        const { nextStep } = event;
        getsAway(event.order, minute);
        if (what === "spot taken") {
          stands.set(event.order, { machine, from: minute, until: NEVER, number: 0 });
          const stuck: Stuck = { since, waitsFor: "cart", nextStep };
          order.moves.push({ minute, what: "stuck", machine, place: placeOn(order), ...stuck });
        } else {
          order.moves.push({ minute, what: "beside", machine, place: 0 });
        }
        // It was blocked, and now a place is free.
        if (order.places.at(-1)?.until !== NEVER) keepPlace(order, nextStep, minute);
        break;
      }
      case "cart sent": {
        const { order, cart, nextStep, fetches, arrives } = event;
        orders[order].moves.push(
          { minute: fetches, what: "rides" },
          { minute: arrives, what: "waits" },
        );
        const before = rides[cart].at(-1);
        // One that stood beside it rides along.
        if (before?.sent === minute) {
          before.orders.push(order);
          break;
        }
        const stood = before ? factory.areas[before.nextStep].sign : "IN";
        const { sign } = factory.machines[machine];
        const hall = halls.length - 1;
        const empty = findWay(stood, sign, hall);
        const loaded = findWay(sign, factory.areas[nextStep].sign, hall);
        rides[cart].push({
          sent: minute,
          fetches,
          arrives,
          orders: [order],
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
      case "express part": {
        const broken = repairs[machine][repairs[machine].length - 1];
        broken.partArrives = event.arrives;
        broken.express = { insteadOf: event.insteadOf };
        break;
      }
      case "called in": {
        const { mechanic, arrives, insteadOf, repairMinutes } = event;
        const call = { mechanic, arrives, insteadOf, repairMinutes };
        repairs[machine][repairs[machine].length - 1].call = call;
        break;
      }
      case "came in":
      case "sent": {
        const { mechanic, minutesLeft } = event;
        const visit = { from: minute, until: NEVER, mechanic, minutesLeft };
        repairs[machine][repairs[machine].length - 1].visits.push(visit);
        break;
      }
      case "stays": {
        const { visits } = repairs[machine][repairs[machine].length - 1];
        visits[visits.length - 1].staysFrom = minute;
        break;
      }
      case "stopped":
      case "repaired": {
        const broken = repairs[machine][repairs[machine].length - 1];
        broken.visits[broken.visits.length - 1].until = minute;
        if (what === "repaired") broken.until = minute;
        break;
      }
      case "converting": {
        const { mechanic, oldStep, newStep } = event;
        const planned = minute + (factory.numbers.conversions?.minutes ?? 0);
        const about = { mechanic, oldStep, newStep, isLost: false };
        conversions[machine].push({ from: minute, until: NEVER, planned, ...about });
        break;
      }
      case "converted":
      case "not converted": {
        const conversion = conversions[machine][conversions[machine].length - 1];
        conversion.until = minute;
        conversion.isLost = what === "not converted";
        break;
      }
      case "machine taken down":
      case "machine delivered":
      case "machine sold": {
        if (what === "machine taken down")
          movings[machine].push({ from: minute, until: event.until });
        const { factory: before } = halls[halls.length - 1];
        const places = placesIn?.(halls.length) ?? before.numbers.places;
        halls.push({ from: minute, factory: hallAfter(before, event, places) });
        break;
      }
    }
  }
  giveSlots(orders, factory.areas.length);
  givePlacesBeside(orders, factory.machines.length);
  const closes = (week.days - 1) * MINUTES_PER_DAY + factory.numbers.open_minutes; // for the last time
  for (const order of [...stands.keys()]) getsAway(order, closes);
  blocks.sort((one, other) => one.from - other.from);
  const ofMachines = { jobs, repairs, conversions, movings };
  const ofPeople = { waits, seasonal, ill, gone, learned };
  return { orders, ...ofMachines, ...ofPeople, halls, rides, blocks, cartRules, closes };
}

/** The last step of a job at this machine that begins with this one. */
export function lastStepOf({ numbers }: Factory, machine: number, step: number): number {
  const large = numbers.large_machines?.find((one) => one.machine === machine);
  return large?.in_one_go ? Math.max(step, ...large.also) : step;
}

/** Which one it is of the bikes that went into its machine together. */
const placeOn = ({ moves }: Order): number =>
  moves.findLast((move) => move.what === "works")?.place ?? 0;

/** The factory after this machine came, moved or left. */
function hallAfter(
  factory: Factory,
  { what, machine, square: [row, column] }: MachineEvent,
  places: (number | null)[],
): Factory {
  const { sign } = factory.machines[machine];
  const squares = factory.squares.map((signs, r) =>
    signs.map((other, c) => {
      if (what !== "machine sold" && r === row && c === column) return sign;
      return other === sign ? "." : other;
    }),
  );
  const left = new Map(factory.left).set(sign, placeOf(factory, sign));
  return { ...factory, squares, left, numbers: { ...factory.numbers, places } };
}

/** Its hall changes when a machine comes, moves or leaves. */
export const factoryAt = ({ halls }: Moves, minute: number): Factory =>
  latest(halls, minute, ({ from }) => from)?.factory ?? halls[0].factory;

export const isInHall = ({ squares }: Factory, sign: string): boolean =>
  squares.some((signs) => signs.includes(sign));

/** The square of this sign. Of a machine that has left, the one where it stood. */
export function placeOf({ squares, left }: Factory, sign: string): Square {
  const row = squares.findIndex((signs) => signs.includes(sign));
  if (row < 0) return left?.get(sign) ?? [0, 0]; // not delivered yet, so nothing is there
  return [row, squares[row].indexOf(sign)];
}

/** Its step as the week begins, or as it is delivered. */
export const madeFor = ({ machines, numbers }: Factory, machine: number): number =>
  machines[machine].step ?? numbers.machine_steps[machine];

/** What a machine is for at this minute. During a conversion already its new step, as in Rust. */
export function stepAt(factory: Factory, moves: Moves, machine: number, minute: number): number {
  const last = latest(moves.conversions[machine], minute, ({ from }) => from);
  if (last === undefined) return madeFor(factory, machine);
  return last.isLost && last.until <= minute ? last.oldStep : last.newStep;
}

/** The same beside each machine: several bikes stand there only at a large one. */
function givePlacesBeside(orders: Order[], machines: number): void {
  const freeFrom: number[][] = Array.from({ length: machines }, () => []);
  const stands = orders.flatMap(({ moves }) =>
    moves.flatMap((move, n) => {
      const until = moves[n + 1]?.minute ?? NEVER;
      // One that can't leave its machine stood there for no time.
      return move.what === "beside" && move.minute < until ? [{ move, until }] : [];
    }),
  );
  for (const { move, until } of stands.sort((a, b) => a.move.minute - b.move.minute)) {
    const places = freeFrom[move.machine];
    const free = places.findIndex((minute) => minute <= move.minute);
    move.place = free === -1 ? places.length : free;
    places[move.place] = until;
  }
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
  late: number[]; // the minute each bike became late
  finished: number[]; // the minute each one was finished
};

/** What the page counts on the day that opens at the minute `morning`, to know the numbers of any
 * moment of it. */
export function resultsOf(factory: Factory, moves: Moves, morning: number): Results {
  const closes = morning + factory.numbers.open_minutes;
  const late: number[] = [];
  const finished: number[] = [];
  for (const { arrives, deadline, gone } of moves.orders) {
    if (arrives === NEVER || gone < morning) continue; // not here today
    if (gone <= closes) finished.push(gone);
    if (gone > deadline) late.push(Math.max(deadline + 1, morning));
  }
  return { late, finished };
}
