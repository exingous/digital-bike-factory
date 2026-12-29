// The jams of a week, as `bikefactory run` counts them: rust/src/counted.rs says which bikes are one jam,
// and how long each machine stood still.
// No words, no drawing and no React here.

import type { Floor } from "./day.ts";
import type { Block, Moves } from "./moves.ts";
import type { Factory } from "./simulator.ts";
import type { Played } from "./weeks.ts";
import { waitingAt } from "./why.ts";

/** The jam before this step at this minute, and what is known of it then. `from`: since then there was
 * always a bike without a place. `first`: the machines where it began. */
export type Jam = { from: number; first: number[]; machines: number[] };

export function jamAt({ blocks }: Moves, step: number, minute: number): Jam | undefined {
  const known = blocks.filter(({ before, from }) => before === step && from <= minute);
  const now = known.filter(({ until }) => until > minute);
  if (now.length === 0) return undefined;
  const jam = known.filter((block) => block.jam === now[0].jam);
  const [{ from }] = jam; // they are in order of time
  const machines = (some: Block[]) => [...new Set(some.map(({ machine }) => machine))];
  return { from, first: machines(jam.filter((b) => b.from === from)), machines: machines(now) };
}

/** How long machines stood still because their bike could not leave, in opening minutes of the whole
 * week. Not while they were broken too: then they would have stood still anyway. */
export type Waits = {
  before: number[]; // each step had no free place
  cart: number; // no cart had come
  machines: number[]; // the same minutes, by the machine that stood still
};

export function waitsOf(factory: Factory, { blocks }: Moves): Waits {
  const waits: Waits = {
    before: factory.areas.map(() => 0),
    cart: 0,
    machines: factory.machines.map(() => 0),
  };
  for (const { machine, before, lost } of blocks) {
    waits.machines[machine] += lost;
    if (before === null) waits.cart += lost;
    else waits.before[before] += lost;
  }
  return waits;
}

/** The late bikes that wait before these steps, or on a machine for a place there, and what one more
 * working day costs for them, in cents (rust/src/money.rs). */
export function lateIn(floor: Floor, steps: number[], run: Played["run"]) {
  // Also those that wait beside a machine for a place there (D-075).
  const stuck = floor.machines.flatMap(({ bikes, beside }) => [
    ...bikes.filter(({ stuck }) => stuck?.waitsFor === "room" && steps.includes(stuck.nextStep)),
    ...beside.filter(({ noRoomBefore: step }) => step !== undefined && steps.includes(step)),
  ]);
  const late = [...steps.flatMap((step) => waitingAt(floor, step)), ...stuck].filter(
    (bike) => bike.late,
  );
  const numbers = Uint32Array.from(late, ({ number }) => number);
  return { bikes: late.length, aDay: run.oneMoreDay(numbers, floor.minute) };
}
