// One Web Worker: a program of its own beside the page, so that the page stays quick while this one
// plays. It answers one question after the other. All of them learn the same, in Rust, so whoever is
// free can play the next game. Also the weeks without one person are played here (person/absence.ts).

import startRust, { Absence, Judge, Training } from "../../../rust/web/pkg/bikefactory_core.js";
import type { FactoryFile } from "../create/file.ts";
import type { Answer } from "../person/absence.ts";
import type { Method } from "../simulator.ts";
import type { Learned, Round, Week } from "./file.ts";

let factory: FactoryFile;
let judge: Judge;
let training: Training;
let absence: Absence;

/** What the page can ask, see crew.ts. */
const answers = {
  enter(file: FactoryFile): void {
    factory = file;
    judge = new Judge(file);
  },

  /** What somebody's week in this tuning run brings. */
  week: (rule: unknown, run: number): Week => judge.week(rule, run),

  /** Goes on from there. Answers how many games it needs, as `learn` does. */
  goOn(file: Pick<Learned, "about" | "now">, rounds: number): number {
    training = new Training(factory, file, rounds);
    return training.games();
  },

  play: (game: number): Float64Array => training.play(game, game + 1),

  /** `played`: the numbers of all games, one after the other. `over`: the round that is over with them. */
  learn(played: Float64Array): { games: number; over?: { round: Round; now: object } } {
    const round: Round | undefined = training.goOn(played);
    return { games: training.games(), over: round && { round, now: training.now() } };
  },

  /** What it means without this person. Answers how many games it needs. `days`: undefined for good. */
  miss(
    ...[file, rule, lessons, name, days, runs]: [
      FactoryFile,
      Method["rule"],
      object,
      string,
      number | undefined,
      number,
    ]
  ): number {
    absence = new Absence(file, rule, lessons, name, days, runs);
    return absence.games();
  },

  playWithout: (game: number): Float64Array => absence.play(game, game + 1),

  /** `played`: the numbers of all games. Answers all that is known by then, and how many it needs next. */
  hear(played: Float64Array): { answer: Answer; games: number } {
    const answer: Answer = absence.goOn(played);
    return { answer, games: absence.games() };
  },
};
export type Answers = typeof answers;

const isReady = startRust();
addEventListener("message", async ({ data: [question, ...about] }) => {
  try {
    await isReady;
    const answer = (answers[question as keyof Answers] as (...about: unknown[]) => unknown)(
      ...about,
    );
    postMessage({ answer });
  } catch (error) {
    postMessage({ why: (error as Error).message });
  }
});
