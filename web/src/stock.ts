// What the panel says about the warehouse, from what rust/src/warehouse.rs knows at one minute. No drawing
// and no React here.

import type { Coming, Factory, Shelf, Warehouse } from "./simulator.ts";
import { capital, count } from "./words.ts";

/** One line of the panel: a material, or several colours of a paint, as many as are not short. */
export type Line = {
  name: string;
  bikes: number; // there is enough for so many
  first: Kind; // the one that is used up first
  kinds: Kind[];
};
export type Kind = Shelf & { name: string };

/** What is short comes first, and the rest stays in its order, so that nothing jumps around. */
export function linesOf(factory: Factory, { shelves }: Warehouse): { short: Line[]; rest: Line[] } {
  const { materials = [] } = factory;
  const kinds = shelves.map((shelf, number) => ({ ...shelf, name: nameOf(factory, number) }));
  const line = (name: string, some: Kind[]): Line => ({
    name,
    bikes: some.reduce((bikes, one) => bikes + one.bikes, 0),
    first: some.reduce((first, one) => (daysOf(one) < daysOf(first) ? one : first)),
    kinds: some,
  });
  const short = kinds
    .filter(isMissing)
    .sort((one, other) => other.waiting - one.waiting || daysOf(one) - daysOf(other));
  const groups = new Map<string, Kind[]>();
  kinds.forEach((kind, number) => {
    if (isMissing(kind)) return;
    const { name } = materials[number];
    groups.set(name, [...(groups.get(name) ?? []), kind]);
  });
  const rest = [...groups].map(([name, some]) =>
    line(some.length === 1 ? some[0].name : `${name}, ${some.length} colours`, some),
  );
  return { short: short.map((kind) => line(kind.name, [kind])), rest };
}

const isMissing = ({ waiting, isShort }: Shelf) => waiting > 0 || isShort;

/** "Red paint" */
export function nameOf({ materials = [] }: Factory, number: number): string {
  const { name, colour } = materials[number];
  return colour ? `${capital(colour)} ${name.toLowerCase()}` : name;
}

/** Working days until so many bikes have used it up. Infinity: nothing uses it any more. */
export const daysOf = ({ bikes, bikesADay }: Pick<Shelf, "bikes" | "bikesADay">): number =>
  bikesADay > 0 ? bikes / bikesADay : Number.POSITIVE_INFINITY;

/** A bar of this length is full. Nobody has to think about what comes after that. */
export const MOST_DAYS = 20;

export function inDays(days: number): string {
  if (days >= MOST_DAYS) return `${MOST_DAYS}+ days`;
  const number = days.toFixed(days < 9.95 ? 1 : 0).replace(".0", "");
  return `${number} ${number === "1" ? "day" : "days"}`;
}

/** Why a line stands at the top. */
export const trouble = ({ waiting }: Shelf): string =>
  waiting > 0
    ? `${capital(count(waiting, "bike"))} ${waiting === 1 ? "waits" : "wait"} for it.`
    : "Used up before more is there, if things go on like this.";

/** "No red paint", if bikes stand still because of that. */
export function emptyShelf(factory: Factory, warehouse: Warehouse): string | undefined {
  const number = awaited(warehouse);
  return number === undefined ? undefined : `No ${nameOf(factory, number).toLowerCase()}`;
}

/** The number of the material that most bikes wait for now, if any do. */
export function awaited({ shelves }: Warehouse): number | undefined {
  const most = Math.max(...shelves.map(({ waiting }) => waiting));
  return most > 0 ? shelves.findIndex(({ waiting }) => waiting === most) : undefined;
}

/** For whoever points at it. */
export function aboutWarehouse(factory: Factory, warehouse: Warehouse): string {
  const [first] = linesOf(factory, warehouse).short;
  const full = `The warehouse is ${fullOf(warehouse)} full.`;
  return first ? `${full} ${first.name} is short. ${trouble(first.first)}` : full;
}

/** In m³. What is on its way has its place already, so nothing else can be bought for it. */
export function roomOf({ holds, shelves }: Warehouse) {
  const add = (some: { m3: number }[]) => some.reduce((sum, { m3 }) => sum + m3, 0);
  const [there, coming] = [add(shelves), add(shelves.flatMap((shelf): Coming[] => shelf.coming))];
  return { there, coming, free: Math.max(holds - there - coming, 0) };
}
/** "78%": only what is really there. */
export const fullOf = (warehouse: Warehouse): string =>
  `${Math.round((100 * roomOf(warehouse).there) / warehouse.holds)}%`;
