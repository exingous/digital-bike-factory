// The file of a training: the same one as `bikefactory train` writes, see docs/data-format.md. It is
// also kept on this device, after each round.

import { Training } from "../../../rust/web/pkg/bikefactory_core.js";
import type { FactoryFile } from "../create/file.ts";

/** What a week in the factory brings, in the names of `KEPT` in rust/src/training.rs. */
export type Week = {
  profit: number;
  on_time: number; // of 100 bikes, so many are done by their date: a share from 0 to 1
  hours_in_factory: number; // of a bike, only the hours that the factory is open
  colour_changes: number;
};
/** A page calls it a round, the file a generation. The network has `numbers`, the genetic algorithm `weights`.
 * Its older files have only the profit of a week. */
export type Round = Partial<Week> & {
  profit: number;
  seconds: number;
  numbers?: number[];
  weights?: number[];
};
export type Learned = {
  about: Record<string, string | number>;
  now: object;
  generations: Round[];
};
/** How the best round does on weeks that nobody has used before: so much more than the expert rule in a week,
 * and the margin of error. `factory`: the fingerprint of the one in which it played. */
export type Test = { round: number; factory: string; more: number; margin: number };
/** `expert`: what the expert rule earns on the weeks that judge each round. */
export type Kept = { learned: Learned; expert?: Week; test?: Test };

export type Who = "neural network" | "genetic algorithm";
export const whoLearns = ({ about }: Learned): Who =>
  "candidates" in about ? "genetic algorithm" : "neural network";

/** Why this training can't go on in this factory, in the words of Rust. */
export function whyNot(
  factory: FactoryFile,
  { about, now, generations }: Learned,
): string | undefined {
  try {
    new Training(factory, { about, now }, generations.length).free();
    return undefined;
  } catch (error) {
    return (error as Error).message;
  }
}

/** The training in this text, or an Error that says why it is none for this factory. */
export function readLearned(text: string, factory: FactoryFile): Learned {
  let learned: Learned;
  try {
    learned = JSON.parse(text);
  } catch {
    throw new Error("This is no training: a file from “Save” ends with .json.");
  }
  const isRound = (round?: Round) => Number.isFinite(round?.profit);
  if (!Array.isArray(learned?.generations) || !learned.generations.every(isRound))
    throw new Error("This is no training.");
  const why = whyNot(factory, learned);
  if (why !== undefined) throw new Error(why);
  return learned;
}

// Not in the localStorage, where the factory is: after some hundred rounds that is full.
const [PLACE, NAME] = ["my-training", "last"];

function ask<Answer>(
  mode: IDBTransactionMode,
  question: (store: IDBObjectStore) => IDBRequest<Answer>,
): Promise<Answer> {
  return new Promise((resolve, reject) => {
    const opening = indexedDB.open(PLACE);
    opening.onupgradeneeded = () => opening.result.createObjectStore(PLACE); // the first time
    opening.onerror = () => reject(opening.error);
    opening.onsuccess = () => {
      const asked = question(opening.result.transaction(PLACE, mode).objectStore(PLACE));
      asked.onsuccess = () => resolve(asked.result);
      asked.onerror = () => reject(asked.error);
      opening.result.close(); // as soon as it has the answer
    };
  });
}

export const keep = (training: Kept): Promise<unknown> =>
  ask("readwrite", (store) => store.put(training, NAME));

/** The last one on this device, if there is one and this browser can keep things. */
export const kept = (): Promise<Kept | undefined> =>
  ask<Kept | undefined>("readonly", (store) => store.get(NAME))
    // Before, only the profit of the expert rule was kept. Then it is tested again, on a click.
    .then((found) => (typeof found?.expert === "number" ? { learned: found.learned } : found))
    .catch(() => undefined);
