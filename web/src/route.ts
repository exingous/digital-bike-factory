// The way of one bike through the factory: where it was, where it is now, and which steps it skips.
// Nothing that comes later is in here. No words, no drawing and no React.

import { lastStepOf, type Moves } from "./moves.ts";
import type { Factory } from "./simulator.ts";

export type Stop = { step: number } & Where;
type Where =
  | { is: "skipped" | "to come" }
  | { is: "waits"; since: number } // here, before this step
  | { is: "on its way"; since: number } // done at the step before: a cart will bring it, or brings it
  | { is: "in work"; machine: number; since: number }
  | { is: "done"; machine: number; from: number; until: number }; // the last job of this step

/** One stop for each step of the factory. An order that nobody has started waits before its first. */
export function routeOf(factory: Factory, moves: Moves, number: number, minute: number): Stop[] {
  const order = moves.orders[number];
  const { steps, arrives } = order;
  const stops: Stop[] = factory.areas.map((_, step) => ({
    step,
    is: steps.includes(step) ? "to come" : "skipped",
  }));
  if (arrives > minute) return stops;
  let now = [steps[0]]; // several, if a large machine does them in one go
  const all = (where: Where) => {
    for (const step of now) stops[step] = { step, ...where };
  };
  all({ is: "waits", since: arrives });
  for (const move of order.moves) {
    if (move.minute > minute) break;
    const since = move.minute;
    if (move.what === "works") {
      const [first] = now;
      const last = lastStepOf(factory, move.machine, first);
      now = steps.filter((step) => first <= step && step <= last);
      all({ is: "in work", machine: move.machine, since });
      continue;
    }
    if (move.what === "waits") {
      all({ is: "to come" });
      now = now.slice(0, 1);
      all({ is: "waits", since }); // a cart brought it, or its machine broke
      continue;
    }
    const before = stops[now[0]];
    if (before.is !== "in work") continue; // it has left this step already
    all({ is: "done", machine: before.machine, from: before.since, until: since });
    const last = now[now.length - 1];
    const next = steps.find((other) => other > last);
    if (next === undefined) break;
    now = [next];
    all({ is: "on its way", since });
  }
  return stops;
}
