// The passage to the simulator, which is written in Rust and is the one that Python uses too (D-020).
// It only knows numbers: a machine, an order or a worker is its place in a list.

import {
  type Halls,
  MadeUpRun,
  type PastOrders,
  type Simulation,
} from "../../rust/web/pkg/bikefactory_core.js";
import type { Block } from "./moves.ts";

// Two files, written by src/bikefactory/website_files.py. What Rust gets of them (`numbers`, `luck`
// and `rule`) goes there as it is. rust/src/factory.rs and made_up.rs explain it; here is only what
// the page reads too.

export type Factory = {
  opens: number; // minutes after midnight
  bikesPerDay: number; // that are ordered, on average
  workingDays: string[]; // of a week: the page skips the others
  squares: string[][]; // the map: rows of signs
  /** `step`: only of those that are bought while it plays. They come last, and Rust has no numbers of them. */
  machines: { sign: string; name: string; step?: number }[];
  /** Where machines stood that have left the hall. */
  left?: Map<string, Square>;
  /** The whole file, if machines come, move or leave: Rust reads there which ones. */
  file?: object;
  areas: { sign: string; step: string }[]; // one before each step
  /** In a factory with stock. Each colour of a paint is one of its own; others have none. `kindOf`:
   * the part that it is one kind of, like "Wheels", if there are several. */
  materials?: { name: string; colour: string | null; kindOf?: string }[];
  workers: string[]; // their names
  mechanics: string[];
  models: string[];
  colours: string[];
  /** Like "2026-03-02", if the weeks are not made up: the orders are those that a company had. */
  firstMonday?: string;
  /** What Rust needs to make up weeks for it. `orders_vary` is missing if every week brings as many
   * orders (D-072). */
  luck: { orders_vary?: object };
  currency: string; // "$"
  numbers: {
    machine_steps: number[]; // as the week begins. A machine can be converted: see `stepAt`
    base_minutes: (number | null)[][]; // of each model, for each step; null: skips it
    workers: { shift: Shift; speeds: (number | null)[] }[]; // for each step; null: does not know it
    mechanics: Shift[];
    places: (number | null)[]; // before each step; null: no limit
    carts: {
      number: number;
      metres_per_minute: number;
      map: { metres_per_square: number };
    } | null;
    open_minutes: number; // each day
    paint_step: number;
    /** One person can teach another (D-069). Missing: what people can do never changes. */
    lessons?: { lessons_needed: number; jobs_to_usual_speed: number };
    conversions: { minutes: number } | null; // null: no machine can be converted
    /** In cents, on top of the usual price. Missing: no van brings a part sooner. */
    express_parts?: { price: number };
    /** Whoever has a repair in hand when the shift ends stays, if so little is missing. In cents, on top
     * of the wages. Missing: everybody goes home. */
    mechanic_stays?: { at_most_minutes: number; price_of_an_hour: number };
    /** One who is at home can be called in for a repair. In cents. Missing: nobody is called. */
    mechanic_called_in?: { paid_at_least_minutes: number; price_of_an_hour: number };
    /** Material that has to be bought (D-065). Missing: all of it is always there. */
    stock?: {
      express_percent_more: number;
      /** `needs`: what one bike of each model takes of it. 0: nothing. In the order of `materials`. */
      materials: { needs: number[] }[];
    };
    /** For several steps, bikes or people at once (D-063). Missing: there are none. */
    large_machines?: LargeMachine[];
    /** Who only comes in the weeks for which somebody asked, the first ones first (D-073). Missing: all
     * of them always come. */
    seasonal?: { shifts: { people: number[] }[] };
    /** Late orders cost reputation, and with it future orders (D-066). Missing: every order comes. */
    reputation?: { falls_if_all_are_late: number };
    /** In cents. Rust works with it; the page only says how much something costs. */
    money: {
      prices: number[]; // of each model
      rush_order_pays_percent_more: number;
      late_order_costs_percent: { each_day: number; at_most: number };
      paint_for_a_colour_change: number;
      energy_for_a_machine_hour: number;
      conversion_of_a_machine: number;
    };
  };
};

/** `also`: the steps that it does besides its own one, for a bike in one go or for one step in each job. */
export type LargeMachine = {
  machine: number;
  also: number[];
  in_one_go: boolean;
  bikes: number; // so many fit in it
  people: number; // that it needs
};

/** Minutes after the opening, on every day. */
type Shift = { start: number; end: number };

/** Some weeks of new orders, and then the days to finish them. Minutes count from the first morning. */
export type Week = {
  week: number;
  colours: string[];
  orders: Order[];
  days: number;
};

/** What one customer wants: some bikes that are all the same, due at the same time. */
export type Order = {
  model: number;
  quantity: number;
  release: number;
  deadline: number;
  colour: number;
  rush: boolean;
};

export type Method = {
  name: string;
  title: string;
  rule: Rule;
  /** Which choices of this factory it can't take, in words. Empty if it takes them all. A file in
   *  my-networks/ that is older doesn't say it. */
  cant?: string;
  /** When it lets people wait on purpose, if this factory allows it and somebody can say it. */
  waits?: string;
  /** It learned with orders that were not like the ones of this factory. */
  otherOrders?: boolean;
  /** Only the expert rule: as tuned for the small factory of the website, and only for that one. */
  inSmall?: Pick<Method, "rule" | "cant" | "waits" | "otherOrders">;
  /** Only the network of the website: what it earns more than the expert rule, in whole dollars, on
   * average over `runs` of `weeks` of orders that nobody had met, with the 95% margin. */
  gain?: { weeks: number; runs: number; more: number; margin: number };
};
/** A name, a list of weights, or the settings of the expert rule: only Rust looks inside. */
type Rule = string | number[] | Record<string, number> | NetworkRule;
type NetworkRule = { numbers: number[] };

/** What happened in one minute. src/bikefactory/simulator.py explains the same events. */
export type Event = { minute: number } & (
  | JobEvent
  | BlockedEvent
  | RideEvent
  | RepairEvent
  | ConversionEvent
  | ExpressEvent
  | CallEvent
  | MaterialEvent
  | WaitEvent
  | AskedForEvent
  | IllEvent
  | AbsentEvent
  | LessonEvent
  | CartRuleEvent
  | JoinsEvent
  | LeavesEvent
  | MachineEvent
);
// `order` is one bike in all of them: to Rust each bike is an order of its own. Those of
// one order follow each other, here and in `movesOf`.
type JobEvent = {
  // Helps, goes in too: before the job at a large machine starts (D-063). Then each of its bikes has a
  // start and an end of its own, in the same minute, and all of them name the first worker.
  what: "choice" | "helps" | "goes in too" | "start" | "pause" | "end";
  order: number;
  worker: number;
  machine: number;
  step: number;
  plannedMinutes: number;
  paintChangeMinutes: number;
  options: number; // what was picked: among how many; else 0
};
type BlockedEvent = {
  // Put beside: it leaves its machine without a place before its next step, and waits beside it for one
  // (D-075). "moved on" of such a bike only says that it has its place now.
  what: "blocked" | "spot taken" | "moved on" | "put beside";
  order: number;
  machine: number;
  nextStep: number;
};
type RideEvent = {
  what: "cart sent";
  order: number;
  cart: number;
  machine: number;
  nextStep: number;
  emptyMetres: number;
  loadedMetres: number;
  fetches: number; // the minute when it takes the bike
  arrives: number;
};
type RepairEvent =
  | {
      what: "breakdown";
      machine: number;
      size: number;
      handsOnMinutes: number;
      waitForPartMinutes: number;
    }
  | {
      // Stays: after the shift, for the minutes left. Came in: somebody who was called in from home.
      what: "sent" | "stopped" | "stays" | "came in" | "repaired";
      machine: number;
      mechanic: number;
      size: number;
      brokenSince: number;
      minutesLeft: number;
      options: number; // sent: among how many repairs; else 0
    };

/** A mechanic turns a machine into one for another step (D-048). */
type ConversionEvent = {
  what: "converting" | "converted" | "not converted"; // not: the machine broke first
  machine: number;
  mechanic: number;
  oldStep: number;
  newStep: number;
  options: number; // converting: among how many; else 0
};

/** A van brings the part of a broken machine. */
type ExpressEvent = {
  what: "express part";
  machine: number;
  arrives: number; // the van
  insteadOf: number; // then the usual part arrives
};

/** A mechanic who is at home comes for this repair. */
type CallEvent = {
  what: "called in";
  machine: number;
  mechanic: number;
  arrives: number;
  insteadOf: number; // then one on shift would have time, as far as anybody knows now
  repairMinutes: number;
};

/** Only in a factory with stock. An amount is what it costs at the normal price, in cents. */
type MaterialEvent =
  | {
      what: "bought" | "delivered";
      material: number;
      amount: number;
      paid: number;
      express: boolean;
      arrives: number;
    }
  | { what: "used"; order: number; material: number; amount: number }
  | { what: "missing"; order: number; material: number } // too little of it for this bike
  | { what: "there again"; material: number }; // no bike waits for it any more

/** Somebody who could have started a job or a repair waits on purpose from now on, or no more. */
type WaitEvent = { what: "waits" | "waits no more"; isWorker: boolean; person: number };

/** So many seasonal people come in this week, from 0, to this shift of those that have some (D-073). */
type AskedForEvent = { what: "asked for"; week: number; shift: number; people: number };

/** This worker would be here today, and is ill (D-070). Once for each day, when it opens. */
type IllEvent = { what: "ill"; worker: number };

/** A visitor has sent this person home, until the next morning. */
type AbsentEvent = { what: "absent"; isWorker: boolean; person: number };

/** Somebody learns along with this job (D-069): chosen, just before it starts, or it has ended and counts. */
type LessonEvent = {
  what: "lesson" | "lesson over";
  worker: number; // the teacher
  machine: number;
  step: number;
  learner: number;
  lesson: number; // the first one of this learner and this step is 1
};

/** Each morning: may finished bikes wait beside their machine today? Only in a factory with that rule. */
type CartRuleEvent = { what: "cart rule"; mayWaitBeside: boolean };
/** The first morning of somebody who was hired: rust/src/hiring.rs. `worker` is one more at the end.
 * `knows`: the steps, one bit each. */
type JoinsEvent = {
  what: "joins";
  worker: number;
  shift: { start: number; end: number };
  knows: number;
};
/** The first morning without somebody who was let go. */
type LeavesEvent = { what: "leaves"; worker: number };

/** The boss buys, moves or sells a machine: rust/src/changes.rs. */
export type MachineEvent = {
  what: (typeof NEWS_OF_MACHINES)[number];
  machine: number;
  square: Square; // where it stands from now on, or will stand
  until: number; // ordered: it arrives then. Taken down: it can be used again
};

const NUMBERS_PER_ORDER = 6;

/** Makes up the weeks with this number, the same as `--pool website` in Python. `start`: the first
 * Monday morning, before the first choice. Rust knows there how long each step will take and what
 * will break; the page doesn't get to see it. With `past` the orders are always these, and only the rest
 * is made up. `changes`: what happens during the week that nobody expects, with the factory file that has
 * the names in its sentences. */
export function openWeek(
  factory: Factory,
  number: number,
  past?: PastOrders,
  changes?: { sentences: string[]; file: object },
): { week: Week; start: Simulation } {
  const { luck } = factory;
  const run = past?.run(luck, number) ?? new MadeUpRun(luck, "website", number, "normal");
  if (changes) run.whatIf(luck, changes.file, changes.sentences);
  const numbers = run.orders();
  const orders = Array.from({ length: numbers.length / NUMBERS_PER_ORDER }, (_, n) => {
    const first = n * NUMBERS_PER_ORDER;
    return {
      quantity: numbers[first],
      model: numbers[first + 1],
      release: numbers[first + 2],
      deadline: numbers[first + 3],
      colour: numbers[first + 4],
      rush: numbers[first + 5] === 1,
    };
  });
  const week = { week: number, colours: factory.colours, orders, days: run.days() };
  const start = run.start(factory.numbers, factory.file);
  run.free(); // the browser doesn't clean up Rust's memory by itself
  return { week, start };
}

export type Square = [row: number, column: number];
/** The way of a cart between two signs of the map, with both ends. `hall`: after so many machines that
 * came, moved or left. */
export type FindWay = (from: string, to: string, hall: number) => Square[];

/** In the hall as this run begins. */
export const waysOf = (start: Simulation): FindWay => waysIn(start.halls(start));

/** Rust finds the ways, with the same code that counts their metres. Each is asked for once. */
function waysIn(halls: Halls): FindWay {
  const known = new Map<string, Square[]>();
  return (from, to, hall) => {
    const name = `${hall} ${from} ${to}`;
    let way = known.get(name);
    if (way === undefined) {
      const numbers = halls.way(hall, from, to); // row, column, row, column...
      way = Array.from({ length: numbers.length / 2 }, (_, n) => [
        numbers[2 * n],
        numbers[2 * n + 1],
      ]);
      known.set(name, way);
    }
    return way;
  };
}

/** One amount, as in rust/src/money.rs. */
export type Entry = {
  minute: number;
  reason: Reason;
  cents: number; // above 0 it comes in, below 0 it goes out
  order?: number;
  machine?: number;
  /** The material of a bike that is not sold yet, and may still be: it stands in the factory. */
  inWork: boolean;
};

// In the order of `Reason` in rust/src/money.rs.
const REASONS = [
  "sale",
  "materials",
  "late",
  "paint",
  "energy",
  "repair parts",
  "express part",
  "work after the shift",
  "mechanic who stays",
  "mechanic called in",
  "conversion",
  "wages",
  "rent",
  "wear of the machines",
  "insurance and office",
  "express material",
  "material left",
  "lost customers",
  "seasonal people",
  "machine bought",
  "machine sold",
  "worth of a bought machine",
  "worth of a sold machine",
  "unfinished bikes",
  "hiring",
  "leaving",
] as const;
export type Reason = (typeof REASONS)[number];
const NUMBERS_PER_ENTRY = 6;

/** What was in the warehouse at one minute, as in rust/src/warehouse.rs. An amount is said in bikes: it is
 * enough for so many average ones. */
export type Warehouse = {
  holds: number; // m³
  shelves: Shelf[]; // of each material
  byExpress: { minute: number; material: number; bikes: number; paid: number; more: number }[]; // cents
  /** What was bought on the day of that minute. `ordered`: how many bikes that were ordered when it
   * was bought still needed this material. */
  boughtToday: { material: number; bikes: number; express: boolean; ordered: number }[];
};
export type Shelf = {
  bikes: number;
  m3: number;
  bikesADay: number; // that is used, as things go now
  isShort: boolean; // then it is used up before more can be there
  waiting: number; // bikes that stand still now, because too little is there
  coming: Coming[];
};
/** Bought, and not there yet. The warehouse keeps its place free. */
export type Coming = {
  bikes: number;
  m3: number;
  paid: number; // cents
  express: boolean;
  arrives: number; // a morning
};

/** How the reputation went, as in rust/src/reputation.rs: in points, 100 is the best. */
export type Reputation = { aLateBikeCosts: number; weeks: WeekOfReputation[] };
type WeekOfReputation = {
  reputation: number; // from Monday morning on
  due: number;
  late: number[]; // of these the bikes that were not out in time
  bringsOrders: boolean;
  stayedAway: number; // bikes of customers who went somewhere else
  lost: number; // what those would have left, in cents
};

export type PlayedWeek = {
  events: Event[];
  /** Bikes of the week that nobody ordered, because the reputation was too low by then. */
  neverOrdered: number[];
  findWay: FindWay;
  /** How many bikes can wait before each step, after so many machines that came, moved or left. */
  placesIn: (hall: number) => (number | null)[];
  /** What has come in and gone out until this minute, with nothing from the time after it. */
  moneyUntil: (minute: number) => Entry[];
  /** Nothing in a factory where all material is always there. */
  warehouseAt: (minute: number) => Warehouse | undefined;
  /** Nothing in a factory where late orders cost none. All weeks: the page only says what was known. */
  reputation?: Reputation;
  score: number;
  colourChanges: number;
  // In the currency of the factory file, if it has one. Of the whole week.
  profit?: number;
  lateBikes: number; // of the whole week: not done when they were due
  /** In Rust, to compare it with another run of the same week. */
  run: Simulation;
  /** Each bike that stayed on its machine, in the order in which it got away. */
  blocks: Block[];
};

// A phone plays about this many choices in 30 milliseconds. A page that is busy for longer than
// about 50 milliseconds feels stuck.
const CHOICES_AT_ONCE = 800;

/** Rust can't read the rule of this method: it is from a version with other facts or settings. */
export class OtherVersion extends Error {}

/** Plays a copy to the end, so `start` can be used again. The page can do other things in between.
 * Gives up, without an answer, as soon as this week is no longer wanted. */
export async function playWeek(
  start: Simulation,
  method: Method,
  isWanted: () => boolean = () => true,
): Promise<PlayedWeek | undefined> {
  const run = start.copy();
  for (let choices = CHOICES_AT_ONCE; !run.isOver(); choices += CHOICES_AT_ONCE) {
    try {
      run.play(method.rule, choices);
    } catch (cause) {
      throw new OtherVersion(method.title, { cause });
    }
    await new Promise((goOn) => setTimeout(goOn));
    if (!isWanted()) {
      run.free();
      return undefined;
    }
  }
  const halls = start.halls(run);
  // Rust keeps the run, to say what is true at any minute of it. The browser frees its memory when
  // nobody holds `moneyUntil` any more.
  return {
    events: readEvents(run.log()),
    neverOrdered: [...run.neverOrdered()],
    findWay: waysIn(halls),
    placesIn: (hall) => Array.from(halls.places(hall), (places) => (places < 0 ? null : places)),
    moneyUntil: (minute) => readEntries(run.money(minute)),
    warehouseAt: (minute) => run.warehouse(minute),
    reputation: run.reputation(),
    score: run.score() ?? 0,
    colourChanges: run.colourChanges(),
    profit: run.profit(),
    lateBikes: run.lateBikes(),
    run,
    blocks: run.blocks(),
  };
}

/** Gives the numbers of `money()` in rust/src/browser.rs their names back. */
function readEntries(numbers: Int32Array): Entry[] {
  const place = (number: number) => (number < 0 ? undefined : number);
  return Array.from({ length: numbers.length / NUMBERS_PER_ENTRY }, (_, n) => {
    const first = n * NUMBERS_PER_ENTRY;
    return {
      minute: numbers[first],
      reason: REASONS[numbers[first + 1]],
      cents: numbers[first + 2],
      order: place(numbers[first + 3]),
      machine: place(numbers[first + 4]),
      inWork: numbers[first + 5] === 1,
    };
  });
}

const NEWS_OF_MACHINES = [
  "machine ordered",
  "machine delivered",
  "machine taken down",
  "machine moved",
  "machine on sale",
  "machine sold",
] as const;
// In the order of `event_numbers` in rust/src/browser.rs.
const KINDS = [
  "choice",
  "start",
  "pause",
  "end",
  "blocked",
  "spot taken",
  "moved on",
  "cart sent",
  "breakdown",
  "sent",
  "stopped",
  "repaired",
  "converting",
  "converted",
  "not converted",
  "express part",
  "stays",
  "called in",
  "came in",
  "bought",
  "delivered",
  "used",
  "missing",
  "there again",
  "helps",
  "goes in too",
  "waits",
  "waits no more",
  "asked for",
  ...NEWS_OF_MACHINES,
  "ill",
  "lesson",
  "lesson over",
  "down", // this one and the next: no page shows them yet
  "works again",
  "absent",
  "put beside",
  "cart rule",
  "hired",
  "joins",
  "leaves",
  "fewer left",
] as const;
const NUMBERS_PER_EVENT = 11;

/** Gives the numbers of `log()` in rust/src/browser.rs their names back. */
function readEvents(log: Uint32Array): Event[] {
  const events: Event[] = [];
  for (let first = 0; first < log.length; first += NUMBERS_PER_EVENT) {
    const minute = log[first];
    const what = KINDS[log[first + 1]];
    const options = log[first + 2];
    const about = (place: number) => log[first + 3 + place];
    switch (what) {
      case "choice":
      case "helps":
      case "goes in too":
      case "start":
      case "pause":
      case "end":
        events.push({
          minute,
          what,
          order: about(0),
          worker: about(1),
          machine: about(2),
          step: about(3),
          plannedMinutes: about(4),
          paintChangeMinutes: about(5),
          options,
        });
        break;
      case "waits":
      case "waits no more":
        events.push({ minute, what, isWorker: about(0) === 1, person: about(1) });
        break;
      case "ill":
        events.push({ minute, what, worker: about(0) });
        break;
      case "absent":
        events.push({ minute, what, isWorker: about(0) === 1, person: about(1) });
        break;
      case "cart rule":
        events.push({ minute, what, mayWaitBeside: about(0) === 1 });
        break;
      case "joins":
        events.push({
          minute,
          what,
          worker: about(0),
          shift: { start: about(1), end: about(2) },
          knows: about(3),
        });
        break;
      case "down":
      case "works again":
      case "hired": // shown by its money; the person, from "joins" on
      case "fewer left": // no page shows why yet
        break;
      case "leaves":
        events.push({ minute, what, worker: about(0) });
        break;
      case "lesson":
      case "lesson over":
        events.push({
          minute,
          what,
          worker: about(1),
          machine: about(2),
          step: about(3),
          learner: about(6),
          lesson: about(7),
        });
        break;
      case "asked for":
        events.push({ minute, what, week: about(0), shift: about(1), people: about(2) });
        break;
      case "blocked":
      case "spot taken":
      case "moved on":
      case "put beside":
        events.push({ minute, what, order: about(0), machine: about(1), nextStep: about(2) });
        break;
      case "cart sent":
        events.push({
          minute,
          what,
          order: about(0),
          cart: about(1),
          machine: about(2),
          nextStep: about(3),
          emptyMetres: about(4),
          loadedMetres: about(5),
          fetches: about(6),
          arrives: about(7),
        });
        break;
      case "breakdown":
        events.push({
          minute,
          what,
          machine: about(0),
          size: about(1),
          handsOnMinutes: about(2),
          waitForPartMinutes: about(3),
        });
        break;
      case "converting":
      case "converted":
      case "not converted":
        events.push({
          minute,
          what,
          machine: about(0),
          mechanic: about(1),
          oldStep: about(2),
          newStep: about(3),
          options,
        });
        break;
      case "express part":
        events.push({
          minute,
          what,
          machine: about(0),
          arrives: about(1),
          insteadOf: about(2),
        });
        break;
      case "called in":
        events.push({
          minute,
          what,
          machine: about(0),
          mechanic: about(1),
          arrives: about(2),
          insteadOf: about(3),
          repairMinutes: about(4),
        });
        break;
      case "bought":
      case "delivered":
        events.push({
          minute,
          what,
          material: about(0),
          amount: about(1),
          paid: about(2),
          express: about(3) === 1,
          arrives: about(4),
        });
        break;
      case "used":
        events.push({ minute, what, order: about(0), material: about(1), amount: about(2) });
        break;
      case "missing":
        events.push({ minute, what, order: about(0), material: about(1) });
        break;
      case "there again":
        events.push({ minute, what, material: about(0) });
        break;
      case "machine ordered":
      case "machine delivered":
      case "machine taken down":
      case "machine moved":
      case "machine on sale":
      case "machine sold": {
        const square: Square = [about(1), about(2)];
        events.push({ minute, what, machine: about(0), square, until: about(3) });
        break;
      }
      default:
        events.push({
          minute,
          what,
          machine: about(0),
          mechanic: about(1),
          size: about(2),
          brokenSince: about(3),
          minutesLeft: about(4),
          options,
        });
    }
  }
  return events;
}
