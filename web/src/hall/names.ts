// Where the names of the steps and of the doors stand on the floor. No Three.js here.

import { middleOf } from "../focus.ts";
import { isInHall, madeFor } from "../moves.ts";
import type { Factory } from "../simulator.ts";

/** Its middle, in squares. `size`: 1 is the usual one. */
export type Spot = { x: number; row: number; size: number };
type Written = Spot & { wide: number };
type Found = { spots: Spot[]; cost: number };

const SMALLER = [1, 0.85, 0.7, 0.55];
const GAP = 0.12; // between two names

/** One spot for each step, then one for IN and one for OUT. A name belongs in the aisle where most of the
 * machines of its step are. If something is there already, it looks for a free spot near one of them.
 * `wide`: how many squares each name takes at its usual size. */
export function spotsOf(factory: Factory, wide: number[]): Spot[] {
  const doors = ["IN", "OUT"].map((sign): Spot => {
    const [x, row] = middleOf(factory, sign);
    return { x: x + 0.85, row, size: 1 };
  });
  // Who comes first gets the better spot, so both ways around are tried.
  const order = factory.areas.map((_, step) => step);
  const [one, other] = [order, order.toReversed()].map((order) =>
    find(factory, wide, doors, order),
  );
  return [...(one.cost <= other.cost ? one : other).spots, ...doors];
}

function find(factory: Factory, wide: number[], doors: Spot[], order: number[]): Found {
  const { squares, areas, machines } = factory;
  const isAisle = (row: number, x: number) => squares[Math.floor(row)]?.[Math.floor(x)] === ".";
  const taken: Written[] = doors.map((spot, n) => ({ ...spot, wide: wide[areas.length + n] }));
  const isFree = ({ x, row, size }: Spot, wide: number) => {
    const half = (wide * size) / 2;
    for (let square = Math.floor(x - half); square < x + half; square++) {
      if (!isAisle(row, square)) return false;
    }
    return taken.every(
      (one) => one.row !== row || Math.abs(one.x - x) > (one.wide * one.size) / 2 + half + GAP,
    );
  };

  const found: Found = { spots: [], cost: 0 };
  for (const step of order) {
    const own = machines.filter(
      ({ sign }, machine) => madeFor(factory, machine) === step && isInHall(factory, sign),
    );
    const things = [...own, areas[step]].map(({ sign }) => middleOf(factory, sign));
    const usual = usualSpot(things, isAisle);
    const cost = ({ x, row, size }: Spot) => {
      // Behind a machine a name is hard to read.
      const far = things.map(([thing, z]) => Math.hypot(thing - x, z - row) + (row < z ? 1 : 0));
      return Math.min(...far) + 0.2 * Math.hypot(usual.x - x, usual.row - row) + 3 * (1 - size);
    };
    let best = usual;
    if (!isFree(usual, wide[step])) {
      const spots = squares.flatMap((signs, row) =>
        signs.flatMap((_, column) =>
          [0, 0.25, 0.5, 0.75].flatMap((part) =>
            SMALLER.map((size): Spot => ({ x: column + part, row: row + 0.5, size })),
          ),
        ),
      );
      let least = Number.POSITIVE_INFINITY; // a large hall has many spots, so each is looked at once
      best = { ...usual, size: SMALLER[SMALLER.length - 1] };
      for (const spot of spots) {
        const itsCost = cost(spot);
        if (itsCost >= least || !isFree(spot, wide[step])) continue;
        [best, least] = [spot, itsCost];
      }
      if (least === Number.POSITIVE_INFINITY) found.cost += 100; // no room is left at all
    }
    taken.push({ ...best, wide: wide[step] });
    found.spots[step] = best;
    found.cost += cost(best);
  }
  return found;
}

function usualSpot(things: [number, number][], isAisle: (row: number, x: number) => boolean): Spot {
  const aisles = new Map<number, number[]>(); // row: where its machines and its area are
  for (const [x, z] of things) {
    const row = [z + 1, z - 1].find((row) => isAisle(row, x)) ?? z;
    aisles.set(row, [...(aisles.get(row) ?? []), x]);
  }
  const [row, xs] = [...aisles].sort(([, some], [, others]) => others.length - some.length)[0];
  return { x: xs.reduce((sum, one) => sum + one, 0) / xs.length, row, size: 1 };
}
