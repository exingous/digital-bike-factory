// What the picture of the warehouse shows at one moment: what lies in which place of the shelves, and
// where the truck is. No drawing here.

import { MINUTES_PER_DAY } from "./moves.ts";
import type { Factory, Warehouse } from "./simulator.ts";
import { partOf } from "./stock.ts";

export type WarehouseAt = (minute: number) => Warehouse | undefined;

export const LEVELS = 5; // places above each other

// In minutes after the opening. What the truck brings counts as there from the opening on. So until the
// truck is empty, a part of what is there is still in it, and not in the shelves.
const [STANDS, IS_EMPTY, LEAVES, IS_GONE] = [5, 25, 28, 33];

/** The truck of this morning: how far it is from its door (0: it stands there, 1: out of sight), and how
 * many m³ of each material are still in it. Nothing if nothing comes today, or if it has left. */
export function truckAt(warehouseAt: WarehouseAt, now: number) {
  const opens = Math.floor(now / MINUTES_PER_DAY) * MINUTES_PER_DAY;
  const minute = now - opens;
  if (opens === 0 || minute >= IS_GONE) return undefined;
  const brings = warehouseAt(opens - 1)?.shelves.map(({ coming }) =>
    coming.reduce((sum, { arrives, m3 }) => sum + (arrives === opens ? m3 : 0), 0),
  );
  if (!brings?.some((m3) => m3 > 0)) return undefined;
  const isLeft = Math.min((IS_EMPTY - minute) / (IS_EMPTY - STANDS), 1);
  return {
    away: Math.max(1 - minute / STANDS, (minute - LEAVES) / (IS_GONE - LEAVES), 0),
    holds: brings.map((m3) => m3 * Math.max(isLeft, 0)),
  };
}

/** The columns of the shelves that each material gets, from and until: each at least one, and the more m³
 * of it there were on the first morning, the more. The kinds of one part stand next to each other. A
 * colour of paint needs so little room that it has a small shelf of its own. */
export function columnsOf({ materials = [] }: Factory, begins: Warehouse, columns: number) {
  const parts = materials.map(partOf);
  const order = parts.map((_, number) => number);
  order.sort((one, other) => parts.indexOf(parts[one]) - parts.indexOf(parts[other]));
  const m3 = begins.shelves.map((shelf, number) => (materials[number].colour ? 0 : shelf.m3));
  const stored = order.filter((number) => !materials[number].colour);
  const least = columns >= stored.length ? 1 : 0;
  const all = m3.reduce((sum, one) => sum + one, 0) || 1;
  const found: [from: number, until: number][] = [];
  let [from, sure, sum] = [0, 0, 0];
  for (const number of order) {
    if (!materials[number].colour) sure += least;
    sum += m3[number];
    const until = sure + Math.round(((columns - least * stored.length) * sum) / all);
    found[number] = [from, until];
    from = until;
  }
  return found;
}

/** A place is empty, or this material lies there, or it is kept for what is on its way. */
export type Place = { material: number; isThere: boolean } | undefined;

/** Column by column, each from below. All places together hold what the whole warehouse holds, so they are
 * as full as it is. What has no room in the columns of its material lies where there is some, if it may
 * `spill`. Where parts come in kinds it may not: the empty shelf of one kind would look full. */
export function onShelves(
  { holds, shelves }: Warehouse,
  columns: [from: number, until: number][],
  inTruck: number[] = [],
  spill = true,
): Place[] {
  const most = Math.max(...columns.flat()) * LEVELS;
  const places: Place[] = Array.from({ length: most });
  const inPlaces = (m3: number) => Math.ceil((m3 / holds) * most - 0.001);
  /** Gives how many found no room. */
  const fill = (place: Place, wanted: number, [from, until]: [number, number]) => {
    for (let level = 0; level < LEVELS; level++) {
      for (let at = from * LEVELS + level; at < until * LEVELS && wanted > 0; at += LEVELS) {
        if (places[at]) continue;
        places[at] = place;
        wanted--;
      }
    }
    return wanted;
  };
  const left = shelves.flatMap(({ m3, coming }, material) => {
    if (columns[material][0] === columns[material][1]) return [];
    const there = inPlaces(Math.max(m3 - (inTruck[material] ?? 0), 0));
    const all = inPlaces(coming.reduce((sum, one) => sum + one.m3, m3));
    const [lies, comes] = [true, false].map((isThere) => ({ material, isThere }));
    return [
      { place: lies, places: fill(lies, there, columns[material]) },
      { place: comes, places: fill(comes, all - there, columns[material]) },
    ];
  });
  if (spill) for (const { place, places } of left) fill(place, places, [0, most / LEVELS]);
  return places;
}
