// What the program behind the page says and does: src/bikefactory/studio.py.

import type { Aim, Learned, Other } from "../learning.ts";
import type { Factory, Method, Week } from "../simulator.ts";

export type Training = Learned & {
  name: string; // that of the file; with a folder, like final/network-1
  kind: "network";
  result: number; // of the aim, for the best generation
  best: number; // which generation
  seconds: number;
  took: number[]; // seconds, each generation
  seed: number;
  from_nothing: boolean;
  same_factory: boolean;
  refused: string | null; // why it can't go on
  becomes_a_copy: boolean; // when it goes on
  lately: { generations: number; seconds: number; gain: number; share: number } | null;
};

/** Files that this page can't train further. */
export type OtherFile =
  | {
      name: string;
      kind: "genetic algorithm" | "saving paint";
      learned: number;
      result: number;
      seconds: number;
      refused: string;
    }
  | { name: string; kind: "unknown"; refused: string };

export type Running = {
  name: string;
  learned_before: number;
  until: number | null; // this generation, or
  seconds: number | null; // for this long
  seconds_passed: number;
  seconds_left: number | null; // null: too early to say
  cores: number;
};

export type State = {
  aim: Aim;
  others: (Other & { suits: boolean })[] | null; // null: they still play
  cores: { usual: number; most: number };
  usual_generations: number;
  trainings: (Training | OtherFile)[];
  running: Running | null;
  elsewhere: string[]; // in training, but not from this page
  ended: {
    name: string;
    how: "finished" | "stopped" | "failed";
    problem: string | null;
  } | null;
  in_menu: InMenu[];
};

/** A network that the website of this computer has in its menu. `suits`: made for its factory. */
export type InMenu = { training: string; generation: number; suits: boolean };

/** One generation, and how it did on average on the weeks that all generations play. */
export type Network = {
  rule: Method["rule"];
  value: number; // of the aim
  on_time: number; // of the accepted orders, from 0 to 1
  refused: number; // orders in a week
  hours: number; // that a bike is in the factory
  colour_changes: number; // in a week
};

export type Order = {
  go_on: string | null;
  name: string;
  generations?: number;
  hours?: number;
  cores: number;
};

export const isNetwork = (training: Training | OtherFile): training is Training =>
  training.kind === "network";

export const ask = () => send<State>("state"); // on the public website there is no such file: an error
/** Null: it has no map, so it can't be drawn. */
export const askFactory = () => send<Factory | null>("factory");
export const askWeek = (number: number) => send<Week>(`week?number=${number}`);
export const askNetwork = (training: string, generation: number) =>
  send<Network>(`network?training=${encodeURIComponent(training)}&number=${generation}`);

export const start = (order: Order) => send<State>("start", order);
export const stop = () => send<State>("stop", {});
/** In the menu of the website on this computer. Without a generation: out of it. */
export const menu = (training: string, generation?: number) =>
  send<State>("menu", { training, generation });

async function send<Answer>(what: string, content?: object): Promise<Answer> {
  const order = content && { method: "POST", body: JSON.stringify(content) };
  const answer = await fetch(what, order);
  const said = await answer.json();
  if (!answer.ok) throw new Error(said.problem);
  return said;
}
