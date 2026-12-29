// Asks Rust why the network started a job: rust/src/why.rs. It plays the same week again up to that
// choice, so that a week costs nothing more to play.

import type { Simulation } from "../../../rust/web/pkg/bikefactory_core.js";
import type { Method } from "../simulator.ts";

/** A job that could start. `points`: 100 for the chosen one, 0 for the worst one. */
export type Possible = {
  bike: number;
  worker: number;
  machine: number;
  step: number;
  points: number;
};

/** One thing that spoke for the job. */
export type Mattered = {
  thing: string; // words.ts says it in words
  decided: boolean; // else a rival would have won
  here: number; // for the chosen job
  others: number; // the usual number for those that lost because of it
};

export type Why = {
  options: number; // jobs that could start
  rivals: number; // those of them that need the same person, bike or machine
  putOff: number; // rivals that the network liked better, but later
  best: Possible[]; // the chosen one first, then its best rivals
  expert: Possible | null; // of these. null: the expert rule would let everybody wait
  mattered: Mattered[]; // the most important thing first
  twoDecided: boolean; // the first two together, neither of them alone
};

/** Whether there is a network to ask: the other rules have no reasons of this kind. */
export const isNetwork = ({ rule }: Method) =>
  typeof rule === "object" && !Array.isArray(rule) && "numbers" in rule;

// As in simulator.ts: so many take a phone about 30 milliseconds.
const CHOICES_AT_ONCE = 800;

/** `start`: the week before its first choice. No answer as soon as it is no longer wanted. */
export async function askWhy(
  start: Simulation,
  [network, expert]: [Method, Method],
  job: { minute: number; machine: number },
  isWanted: () => boolean,
): Promise<Why | undefined> {
  const run = start.copy();
  try {
    while (!run.playTo(network.rule, job.minute, CHOICES_AT_ONCE)) {
      await new Promise((goOn) => setTimeout(goOn));
      if (!isWanted()) return undefined;
    }
    return run.whyThisJob(network.rule, expert.rule, job.minute, job.machine);
  } finally {
    run.free();
  }
}
