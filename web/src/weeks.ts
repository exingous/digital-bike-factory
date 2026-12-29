// Plays the weeks of the website in the browser, with the Rust simulator. No React here.

import type { PastOrders, Simulation } from "../../rust/web/pkg/bikefactory_core.js";
import { rivalOf } from "./brains.ts";
import type { Change } from "./break/changes.ts";
import { type Learning, playerOf } from "./learning.ts";
import { type Answer, type Effect, lastBatch } from "./live/order.ts";
import { type Books, booksOf } from "./money.ts";
import { MINUTES_PER_DAY, type Moves, movesOf } from "./moves.ts";
import {
  type Factory,
  type Method,
  openWeek,
  type PlayedWeek,
  playWeek,
  type Week,
} from "./simulator.ts";

/** How many a visitor can watch, from number 1 on. They are made up in the browser, in a pool of
 * their own: no method learned from them, was tuned on them or was chosen by them. */
export const WEEKS_TO_WATCH = 12;

/** What the visitor has chosen: which week, and who runs the factory. `moment`: the network as
 * it was at a moment of its learning. `changes`: what the visitor breaks or adds in this week, and
 * `file`, the factory file, which has the names in them. */
export type Choice = {
  week: number;
  who: string;
  moment?: Moment;
  changes?: Change[];
  file?: object;
};
export type Moment = { learning: Learning; generation: number };
/** The same week, played twice: by the one who was chosen, and by another one to compare with. No rival
 * where only one can run the factory. */
export type Game = {
  choice: Choice;
  week: Week;
  start: Simulation; // before the first choice
  who: Played;
  rival?: Played;
  /** With changes: the same week without them, played by `who` and `rival`, in this order. */
  plain?: Played[];
  /** With orders that were added: what the last ones did, as `who` runs the factory. */
  answer?: Answer;
};
export type Played = {
  method: Method;
  moves: Moves;
  booksAt: (minute: number) => Books;
  /** How the whole week ends. */
  end: { profit: number; lateBikes: number };
} & Pick<PlayedWeek, "warehouseAt" | "reputation" | "run">;

/** `start`: the week before the first choice. No answer as soon as it is no longer wanted. */
export async function letPlay(
  factory: Factory,
  week: Week,
  start: Simulation,
  method: Method,
  isWanted: () => boolean,
): Promise<Played | undefined> {
  const run = await playWeek(start, method, isWanted);
  if (run === undefined) return undefined;
  const moves = movesOf(factory, week, run, run.findWay);
  const { moneyUntil, warehouseAt, reputation, run: inRust } = run;
  const closes = (week.days - 1) * MINUTES_PER_DAY + factory.numbers.open_minutes;
  const booksAt = (minute: number) => booksOf(moneyUntil(minute), minute, minute >= closes);
  const end = { profit: run.profit ?? 0, lateBikes: run.lateBikes };
  const kept = { warehouseAt: remembered(warehouseAt), reputation, run: inRust };
  return { method, moves, booksAt, end, ...kept };
}

/** The picture asks in each frame for the same minutes. */
function remembered(warehouseAt: PlayedWeek["warehouseAt"]): PlayedWeek["warehouseAt"] {
  const known = new Map<number, ReturnType<PlayedWeek["warehouseAt"]>>();
  return (minute) => {
    if (known.size > 9) known.clear();
    if (!known.has(minute)) known.set(minute, warehouseAt(minute));
    return known.get(minute);
  };
}

export async function read<Content>(file: string): Promise<Content> {
  const answer = await fetch(file);
  if (!answer.ok) throw new Error(`${file}: ${answer.status}`);
  return answer.json();
}

const REMEMBERED = 8; // who played the open week: each holds all that happened in it

type Open = {
  number: number;
  changes: string; // all sentences, one a line
  week: Week;
  start: Simulation;
  played: Map<string, Played>;
};

export class Weeks {
  private readonly factory: Factory;
  private readonly methods: Method[];
  private readonly past?: PastOrders;
  private plain?: Open;
  private changed: Open[] = []; // the newest changes, and those before

  /** `past`: the orders of a company, instead of made-up ones. Then another week is only other luck. */
  constructor(factory: Factory, methods: Method[], past?: PastOrders) {
    this.past = past;
    this.factory = factory;
    this.methods = methods;
  }

  /** Another one at each visit, but the week with this number if it exists. */
  first(wanted: number): number {
    if (Number.isInteger(wanted) && wanted >= 1 && wanted <= WEEKS_TO_WATCH) return wanted;
    return 1 + Math.floor(Math.random() * WEEKS_TO_WATCH);
  }

  /** Every week comes once before the first one comes again. */
  after(number: number): number {
    return (number % WEEKS_TO_WATCH) + 1;
  }

  /** No answer if the visitor has chosen something else before the end. */
  async play(choice: Choice, isWanted = () => true): Promise<Game | undefined> {
    const open = this.weekOf(choice.week, choice);
    const players = this.playersOf(choice);
    const both = await this.playedIn(open, players, isWanted);
    if (both === undefined) return undefined;
    let plain: Played[] | undefined;
    if (open.changes) {
      plain = await this.playedIn(this.weekOf(choice.week), players, isWanted);
      if (plain === undefined) return undefined;
    }
    const { week, start } = open;
    let answer: Answer | undefined;
    const batch = lastBatch(choice.changes);
    if (batch !== undefined) {
      const others = choice.changes?.filter((change) => change.batch !== batch);
      const without = this.weekOf(choice.week, { ...choice, changes: others });
      const [before] = (await this.playedIn(without, players.slice(0, 1), isWanted)) ?? [];
      if (before === undefined) return undefined;
      const effect: Effect = both[0].run.changedSince(before.run);
      // The orders that were said last are the last ones of the week.
      const added = week.orders.length - without.week.orders.length;
      const orders = Array.from({ length: added }, (_, n) => week.orders.length - added + n);
      answer = { ...effect, orders };
    }
    return { choice, week, start, who: both[0], rival: both[1], plain, answer };
  }

  private async playedIn({ week, start, played }: Open, who: Method[], isWanted: () => boolean) {
    const all: Played[] = [];
    for (const method of who) {
      let one = played.get(method.name);
      if (one === undefined) {
        one = await letPlay(this.factory, week, start, method, isWanted);
        if (one === undefined) return undefined;
        const [oldest] = played.keys();
        if (played.size >= REMEMBERED) played.delete(oldest);
        played.set(method.name, one);
      }
      all.push(one);
    }
    return all;
  }

  /** Next to a strong one stands the other (D-043). Next to a generation stands the trained network,
   * and next to that one how it began. */
  private playersOf({ who, moment }: Choice): Method[] {
    if (moment) {
      const { learning, generation } = moment;
      const other = generation === learning.published ? 0 : learning.published;
      return [generation, other].map((one) => playerOf(learning, one));
    }
    if (this.methods.length === 1) return this.methods;
    return [who, rivalOf(who)].map((name) => {
      const method = this.methods.find((method) => method.name === name);
      if (method === undefined) throw new Error(`nobody is called ${name}`);
      return method;
    });
  }

  /** Only one week is kept, as it is and with the newest changes and those before: all of them, played by
   * everybody, would fill the memory of a phone. */
  private weekOf(number: number, { changes = [], file }: Partial<Choice> = {}): Open {
    if (this.plain && this.plain.number !== number) {
      this.plain = undefined;
      this.changed = [];
    }
    const sentences = changes.map(({ sentence }) => sentence);
    const key = sentences.join("\n");
    const known = key ? this.changed : [this.plain];
    const kept = known.find((one) => one?.number === number && one.changes === key);
    if (kept) return kept;
    const what = key && file ? { sentences, file } : undefined;
    const opened = openWeek(this.factory, number, this.past, what);
    const open = { number, changes: key, ...opened, played: new Map() };
    if (key) this.changed = [open, ...this.changed.slice(0, 1)];
    else this.plain = open;
    return open;
  }
}
