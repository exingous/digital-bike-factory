// Where people stand at a machine, and how large they are in their hall. No Three.js here: the flat view
// lets them walk to the same places.

import { madeFor } from "./moves.ts";
import type { Factory } from "./simulator.ts";
import { largeOf } from "./why.ts";

/** From the middle of its square, in squares. `turn`: 0 looks to the front, and more is to the left. */
export type Stand = { x: number; z: number; turn: number };

// At an ordinary machine a worker looks at the bike, and a mechanic at the machine.
const WORKER: Stand = { x: -0.33, z: 0.27, turn: 1.95 };
const MECHANIC: Stand = { x: -0.14, z: 0.26, turn: 2.6 };
// Who learns along stands behind the teacher and watches the bike (D-069). In the paint cabin farther
// in: its walls and its rail are in the way there.
const LEARNER: Stand = { x: -0.42, z: -0.02, turn: 1.21 };
const LEARNER_AT_PAINT: Stand = { x: -0.27, z: -0.19, turn: 0.79 };
const back = (x: number, z: number, more = 0): Stand => ({ x, z, turn: Math.PI + more });

/** At a large machine for this step, in the order in which they came. */
const AT_LARGE: Record<string, Stand[]> = {
  Cut: [back(0.33, 0.41, 0.35)],
  Weld: [back(-0.37, 0.4, -0.2)],
  Sand: [back(0.37, 0.4, 0.35)],
  Paint: [back(-0.24, 0.41, -0.2), back(0.24, 0.41, 0.2)],
  Decals: [back(-0.2, 0.34, -0.5)],
  Wheels: [back(0, 0.38)],
  Drivetrain: [back(-0.27, 0.37), back(0.19, 0.37), back(-0.27, -0.13), back(0.19, -0.13)],
  Test: [back(0.4, 0.36, 0.6)],
};
AT_LARGE.Bend = AT_LARGE.Cut;
AT_LARGE.Assemble = AT_LARGE.Drivetrain;
const SOMEWHERE = [back(-0.3, 0.4), back(0, 0.4), back(0.3, 0.4)];

/** Where a worker stands at this machine, by the number of the one who came there, from 0. No number: a
 * mechanic. At an ordinary machine a second worker is there to learn. */
export function standAt(factory: Factory, machine: number, place?: number): Stand {
  if (largeOf(factory, machine)) {
    if (place === undefined) return back(0.05, 0.45);
    const all = AT_LARGE[factory.areas[madeFor(factory, machine)].step] ?? SOMEWHERE;
    return all[place % all.length];
  }
  const isPaint = madeFor(factory, machine) === factory.numbers.paint_step;
  const learner = isPaint ? LEARNER_AT_PAINT : LEARNER;
  const { x, z, turn } = place === undefined ? MECHANIC : place === 0 ? WORKER : learner;
  const size = sizeIn(factory);
  return { x: x * size, z: z * size, turn };
}

/** How large people, bikes and ordinary machines are drawn, in squares. In a hall with larger squares
 * they are smaller, but never so small that one doesn't see what they do. */
export function sizeIn({ numbers }: Factory): number {
  const metres = numbers.carts?.map.metres_per_square ?? USUAL;
  return Math.min(Math.max(USUAL / metres, 0.6), 1);
}
const USUAL = 6; // metres of a square in the small factory
