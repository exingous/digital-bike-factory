// The generations of a network, as both pages show them.

import type { Method } from "./simulator.ts";

/** What the networks learn for, in money. */
export type Aim = { name: string; currency: string };
/** Somebody else, on the same weeks. */
export type Other = { name: string; value: number };

export type Learned = {
  learned: number; // generations that are over
  values: number[]; // of the aim, after each generation; the first has learned nothing yet
  kept: number[] | null; // the generations that can still play; null: all of them
};

/** How the network of the public page learned: learning.json, by src/bikefactory/website_files.py. */
export type Learning = {
  aim: Aim;
  values: number[]; // of the aim, after each generation
  others: Other[]; // none if the trained network earns something else today: then they don't compare
  changedSince: boolean; // the factory or its orders, since the curve was measured
  weeks: number; // that all of these played
  weeksPerGeneration: number; // that it learned from
  seconds: number; // that it took
  networks: number; // that learned in the same way
  published: number; // the generation that runs the factory of the page
  generations: { generation: number; rule: Method["rule"] }[]; // those that can play, until this one
};

/** This generation, as somebody who can run the factory. */
export function playerOf({ generations, published }: Learning, generation: number): Method {
  const found = generations.find((one) => one.generation === generation);
  if (found === undefined) throw new Error(`generation ${generation} was not kept`);
  const { rule } = found;
  const title =
    generation === 0
      ? "Untrained"
      : generation === published
        ? "Trained"
        : `Generation ${generation}`;
  return { name: `generation ${generation}`, title, rule };
}

/** The generation that can still play and is nearest to this one. */
export function nearest({ kept, learned }: Learned, generation: number): number {
  const wanted = Math.min(Math.max(generation, 0), learned);
  const far = (one: number) => Math.abs(one - wanted);
  return kept?.reduce((near, one) => (far(one) < far(near) ? one : near)) ?? wanted;
}

/** "$1,234" or "−$1,234", and "−$120K" where there is little room. */
export function amount(value: number, { currency }: Aim, isShort = false): string {
  const whole = Math.round(value);
  const number = Math.abs(whole).toLocaleString("en", {
    notation: isShort ? "compact" : "standard",
  });
  return `${whole < 0 ? "−" : ""}${currency}${number}`;
}
