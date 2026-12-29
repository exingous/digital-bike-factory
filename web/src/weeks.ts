// Plays the weeks of the website in the browser, with the Rust simulator. No React here.

import type { PastOrders, Simulation } from "../../rust/web/pkg/bikefactory_core.js";
import { rivalOf } from "./brains.ts";
import { type Learning, playerOf } from "./learning.ts";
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
 * it was at a moment of its learning. */
export type Choice = { week: number; who: string; moment?: Moment };
export type Moment = { learning: Learning; generation: number };
/** The same week, played twice: by the one who was chosen, and by another one to compare with. No rival
 * where only one can run the factory. */
export type Game = {
  choice: Choice;
  week: Week;
  start: Simulation; // before the first choice
  who: Played;
  rival?: Played;
};
export type Played = { method: Method; moves: Moves; booksAt: (minute: number) => Books } & Pick<
  PlayedWeek,
  "warehouseAt" | "reputation"
>;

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
  const { moneyUntil, warehouseAt, reputation } = run;
  const closes = (week.days - 1) * MINUTES_PER_DAY + factory.numbers.open_minutes;
  const booksAt = (minute: number) => booksOf(moneyUntil(minute), minute, minute >= closes);
  return { method, moves, booksAt, warehouseAt: remembered(warehouseAt), reputation };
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

export class Weeks {
  private readonly factory: Factory;
  private readonly methods: Method[];
  private readonly past?: PastOrders;
  private open?: { number: number; week: Week; start: Simulation; played: Map<string, Played> };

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
    const open = this.weekOf(choice.week);
    const { week, start, played } = open;
    const both: Played[] = [];
    for (const method of this.playersOf(choice)) {
      let one = played.get(method.name);
      if (one === undefined) {
        one = await letPlay(this.factory, week, start, method, isWanted);
        if (one === undefined) return undefined;
        const [oldest] = played.keys();
        if (played.size >= REMEMBERED) played.delete(oldest);
        played.set(method.name, one);
      }
      both.push(one);
    }
    return { choice, week, start, who: both[0], rival: both[1] };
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

  /** Only one week is kept: all of them, played by everybody, would fill the memory of a phone. */
  private weekOf(number: number) {
    if (this.open?.number === number) return this.open;
    this.open = { number, ...openWeek(this.factory, number, this.past), played: new Map() };
    return this.open;
  }
}
