// Lets one generation of a network play one week, in this browser: the program behind the page only
// gives its numbers, so the training loses no time. No React here.

import type { Simulation } from "../../../rust/web/pkg/bikefactory_core.js";
import { movesOf } from "../moves.ts";
import { type Factory, openWeek, type Week, waysOf } from "../simulator.ts";
import { letPlay, type Played, WEEKS_TO_WATCH } from "../weeks.ts";
import { askNetwork, type Network } from "./room.ts";

/** Without a training nobody chooses, so nobody works. */
export type Choice = { training: string | null; generation: number; week: number };
type One = Pick<Played, "moves" | "booksAt"> &
  Partial<Pick<Played, "warehouseAt">> & { generation: number; network?: Network };
/** The same week played by the generation that was chosen, and by another one to compare with. */
export type Game = { choice: Choice; week: Week; who: One; rival?: One };

/** Made up like the weeks of the public page, but none of those. */
export const newWeek = () => WEEKS_TO_WATCH + 1 + Math.floor(Math.random() * 999_987);

const REMEMBERED = 12; // each holds all that happened in a week

export class Games {
  private readonly factory: Factory;
  private open?: { number: number; week: Week; start: Simulation; played: Map<string, One> };

  constructor(factory: Factory) {
    this.factory = factory;
  }

  /** No answer if something else is wanted before the end. */
  async play(
    choice: Choice,
    rival: number | undefined,
    isWanted: () => boolean,
  ): Promise<Game | undefined> {
    if (this.open?.number !== choice.week) {
      this.open?.start.free(); // the browser doesn't clean up Rust's memory by itself
      const { week, start } = openWeek(this.factory, choice.week);
      this.open = { number: choice.week, week, start, played: new Map() };
    }
    const { week, start, played } = this.open;
    if (choice.training === null) {
      const moves = movesOf(this.factory, week, { events: [], neverOrdered: [] }, waysOf(start));
      const booksAt = (minute: number) => ({ minute, earned: 0, entries: [], inWork: [] });
      return { choice, week, who: { generation: 0, moves, booksAt } };
    }

    const both: One[] = [];
    for (const generation of rival === undefined
      ? [choice.generation]
      : [choice.generation, rival]) {
      const name = `${generation} ${choice.training}`;
      let one = played.get(name);
      if (one === undefined) {
        const network = await askNetwork(choice.training, generation);
        if (!isWanted()) return undefined;
        const method = { name, title: name, rule: network.rule };
        const run = await letPlay(this.factory, week, start, method, isWanted);
        if (run === undefined) return undefined;
        one = { ...run, generation, network };
        const [oldest] = played.keys();
        if (played.size >= REMEMBERED) played.delete(oldest);
        played.set(name, one);
      }
      both.push(one);
    }
    return { choice, week, who: both[0], rival: both[1] };
  }
}
