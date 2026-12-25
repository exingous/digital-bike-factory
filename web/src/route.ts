// The way of one bike through the factory: where it was, where it is now, and which steps it skips.
// Nothing that comes later is in here. No words, no drawing and no React.

import type { Moves } from "./moves.ts";
import type { Factory } from "./simulator.ts";

export type Stop = { step: number } & (
  | { is: "skipped" | "to come" }
  | { is: "waits"; since: number } // here, before this step
  | { is: "on its way"; since: number } // done at the step before: a cart will bring it, or brings it
  | { is: "in work"; machine: number; since: number }
  | { is: "done"; machine: number; from: number; until: number } // the last job of this step
);

/** One stop for each step of the factory. An order that nobody has started waits before its first. */
export function routeOf(factory: Factory, moves: Moves, number: number, minute: number): Stop[] {
  const order = moves.orders[number];
  const { steps, arrives, refused } = order;
  const stops: Stop[] = factory.areas.map((_, step) => ({
    step,
    is: steps.includes(step) ? "to come" : "skipped",
  }));
  if (refused || arrives > minute) return stops;
  let step = steps[0];
  stops[step] = { step, is: "waits", since: arrives };
  for (const move of order.moves) {
    if (move.minute > minute) break;
    const since = move.minute;
    if (move.what === "works") {
      stops[step] = { step, is: "in work", machine: move.machine, since };
      continue;
    }
    if (move.what === "waits") {
      stops[step] = { step, is: "waits", since }; // a cart brought it, or its machine broke
      continue;
    }
    const before = stops[step];
    if (before.is !== "in work") continue; // it has left this step already
    stops[step] = { step, is: "done", machine: before.machine, from: before.since, until: since };
    const next = steps.find((other) => other > step);
    if (next === undefined) break;
    step = next;
    stops[step] = { step, is: "on its way", since };
  }
  return stops;
}
