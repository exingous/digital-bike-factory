// Plays the weeks of the website in the browser, with the Rust simulator. No React here.

import type { Simulation } from "../../rust/web/pkg/bikefactory_core.js";
import { rivalOf } from "./brains.ts";
import { type Learning, playerOf } from "./learning.ts";
import { type Books, booksOf } from "./money.ts";
import { MINUTES_PER_DAY, type Moves, movesOf } from "./moves.ts";
import { type Factory, type Method, openWeek, playWeek, type Week, waysOf } from "./simulator.ts";

/** The files of the weeks, by number. Each is loaded when it is wanted. */
const FILES = new Map(
  Object.entries(
    import.meta.glob<string>("./files/week-*.json", {
      query: "?url",
      import: "default",
      eager: true,
    }),
  ).map(([name, address]) => [Number(name.replace(/\D/g, "")), address]),
);

/** What the visitor has chosen: which week, and who runs the factory. `moment`: the network as
 * it was at a moment of its learning. */
export type Choice = { week: number; who: string; moment?: Moment };
export type Moment = { learning: Learning; generation: number };
/** The same week, played twice: by the one who was chosen, and by another one to compare with. */
export type Game = { choice: Choice; week: Week; who: Played; rival: Played };
export type Played = { method: Method; moves: Moves; booksAt: (minute: number) => Books };

/** `start`: the week before the first choice. No answer as soon as it is no longer wanted. */
export async function letPlay(
  factory: Factory,
  week: Week,
  start: Simulation,
  method: Method,
  isWanted: () => boolean,
): Promise<Played | undefined> {
  const run = await playWeek(start, method, 0, isWanted);
  if (run === undefined) return undefined;
  const moves = movesOf(factory, week, run.events, waysOf(start));
  const { moneyUntil } = run;
  const closes = (week.days - 1) * MINUTES_PER_DAY + factory.numbers.open_minutes;
  const booksAt = (minute: number) => booksOf(moneyUntil(minute), minute, minute >= closes);
  return { method, moves, booksAt };
}

export async function read<Content>(file: string): Promise<Content> {
  const answer = await fetch(file);
  if (!answer.ok) throw new Error(`${file}: ${answer.status}`);
  return answer.json();
}

const REMEMBERED = 8; // who played the open week: each holds all that happened in it

export class Weeks {
  private readonly numbers = [...FILES.keys()].sort((one, other) => one - other);
  private readonly factory: Factory;
  private readonly methods: Method[];
  private open?: { number: number; week: Week; start: Simulation; played: Map<string, Played> };

  constructor(factory: Factory, methods: Method[]) {
    this.factory = factory;
    this.methods = methods;
  }

  /** Another one at each visit, but the week with this number if it exists. */
  first(wanted: number): number {
    if (this.numbers.includes(wanted)) return wanted;
    return this.numbers[Math.floor(Math.random() * this.numbers.length)];
  }

  /** Every week comes once before the first one comes again. */
  after(number: number): number {
    return this.numbers[(this.numbers.indexOf(number) + 1) % this.numbers.length];
  }

  /** No answer if the visitor has chosen something else before the end. */
  async play(choice: Choice, isWanted = () => true): Promise<Game | undefined> {
    const open = await this.weekOf(choice.week);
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
    return { choice, week, who: both[0], rival: both[1] };
  }

  /** Next to a strong one stands the other (D-043). Next to a generation stands the trained network,
   * and next to that one how it began. */
  private playersOf({ who, moment }: Choice): Method[] {
    if (moment) {
      const { learning, generation } = moment;
      const other = generation === learning.published ? 0 : learning.published;
      return [generation, other].map((one) => playerOf(learning, one));
    }
    return [who, rivalOf(who)].map((name) => {
      const method = this.methods.find((method) => method.name === name);
      if (method === undefined) throw new Error(`nobody is called ${name}`);
      return method;
    });
  }

  /** Only one week is kept: all of them, played by everybody, would fill the memory of a phone. */
  private async weekOf(number: number) {
    if (this.open?.number === number) return this.open;
    const file = FILES.get(number);
    if (file === undefined) throw new Error(`there is no week ${number}`);
    const week = await read<Week>(file);
    this.open = { number, week, start: openWeek(this.factory, week), played: new Map() };
    return this.open;
  }
}
