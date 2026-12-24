// The generations of a network, as both pages show them.

import type { Method } from "./simulator.ts";

/** What the networks learn for. Only the program knows, so that it can change in one place. */
export type Aim = { name: string; unit: string; decimals: number };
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
  others: Other[];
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

export const amount = (value: number, aim: Aim) =>
  value.toLocaleString("en", {
    minimumFractionDigits: aim.decimals,
    maximumFractionDigits: aim.decimals,
  });
