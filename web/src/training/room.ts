// What the program behind the page says and does: src/bikefactory/studio.py.

/** What the networks learn for. Only the program knows, so that it can change in one place. */
export type Aim = { name: string; unit: string; decimals: number };

export type Training = {
  name: string; // that of the file; with a folder, like final/network-1
  kind: "network";
  learned: number; // generations that are over
  result: number; // of the aim, for the best generation
  values: number[]; // of the aim, after each generation; the first has learned nothing yet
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
  others: { name: string; value: number; suits: boolean }[] | null; // null: they still play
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

export async function ask(): Promise<State> {
  return (await fetch("state")).json(); // on the public website there is no such file: an error
}

export const start = (order: Order) => send("start", order);
export const stop = () => send("stop", {});

async function send(what: string, content: object): Promise<State> {
  const answer = await fetch(what, { method: "POST", body: JSON.stringify(content) });
  const said = await answer.json();
  if (!answer.ok) throw new Error(said.problem);
  return said;
}
