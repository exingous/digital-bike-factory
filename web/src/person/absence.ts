// What it means if one person is ill or gone (D-064). All of it is played and worked out in Rust
// (rust/src/absence.rs), by the same Web Workers as a training (train/worker.ts). No React here.

import { lessons } from "../../../data/factory-with-lessons.json";
import type { FactoryFile } from "../create/file.ts";
import type { Method } from "../simulator.ts";
import { CORES, Crew } from "../train/crew.ts";

/** What one can say without playing. The same shift is meant everywhere. */
export type Skills = {
  name: string;
  shift: string;
  is_mechanic: boolean;
  steps: { step: string; can_take_over: string[] }[];
  other_mechanics: string[];
  few_know: { step: string; people: string[] }[]; // one or two, or nobody
};

/** `average`: null if it isn't clear that it costs anything. */
export type Cost = { average: number | null; margin: number; at_most: number };
type Costs = { money: Cost; late_orders: Cost; work_days: Cost };
export type Answer = {
  days: number | null; // null: gone for good, and the costs are those of a week. Else they are all of it
  runs: number;
  lessons_needed: number;
  costs: Costs;
  lessons_tried: number;
  best_lesson?: { learner: string; step: string; saves: Costs };
};

/** It plays three rounds: what it costs, which lesson is best, and how much that one helps. */
export type News = {
  answer?: Answer; // from the second round on
  round?: number; // the one that is played now, from 1. Over: undefined
  played?: number; // of its games
  games?: number;
  why?: string; // it could not be played
};

/** The same as `bikefactory without` in a terminal, so that both say the same. */
const RUNS = 32;
const NUMBERS_PER_GAME = 3; // `Went` in rust/src/absence.rs

/** `days`: undefined for good. Tells more and more, until it is over or somebody calls the answer. */
export function playWithout(
  file: FactoryFile,
  rule: Method["rule"],
  name: string,
  days: number | undefined,
  tell: (news: News) => void,
): () => void {
  const crew = new Crew(Math.max(Math.floor(CORES / 2), 1)); // the factory goes on beside it
  let isWanted = true;
  const play = async () => {
    let [games] = await crew.all("miss", file, rule, lessons, name, days, RUNS);
    let answer: Answer | undefined;
    for (let round = 1; games > 0; round++) {
      tell({ answer, round, played: 0, games });
      const gameByGame = await crew.share(
        games,
        (helper, game) => helper.ask("playWithout", game),
        (played) => {
          if (isWanted) tell({ answer, round, played, games });
        },
      );
      const numbers = new Float64Array(games * NUMBERS_PER_GAME);
      for (const [game, one] of gameByGame.entries()) numbers.set(one, game * NUMBERS_PER_GAME);
      [{ answer, games }] = await crew.all("hear", numbers);
    }
    if (isWanted) tell({ answer });
    crew.leave();
  };
  play().catch((error: Error) => {
    crew.leave();
    if (!isWanted) return;
    console.error(error);
    tell({ why: error.message });
  });
  return () => {
    isWanted = false;
    crew.leave();
  };
}
