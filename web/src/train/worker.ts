// One Web Worker: a program of its own beside the page, so that the page stays quick while this one
// plays. It answers one question after the other. All of them learn the same, in Rust, so whoever is
// free can play the next game.

import startRust, { Judge, Training } from "../../../rust/web/pkg/bikefactory_core.js";
import type { FactoryFile } from "../create/file.ts";
import type { Learned, Round } from "./file.ts";

let factory: FactoryFile;
let judge: Judge;
let training: Training;

/** What the page can ask, see crew.ts. */
const answers = {
  enter(file: FactoryFile): void {
    factory = file;
    judge = new Judge(file);
  },

  /** What somebody earns a week in this tuning run. */
  earns: (rule: unknown, run: number): number => judge.earns(rule, run),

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
