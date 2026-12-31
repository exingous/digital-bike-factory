// What the panel says about the warehouse, from what rust/src/warehouse.rs knows at one minute. No drawing
// and no React here.

import type { Coming, Factory, Shelf, Warehouse } from "./simulator.ts";
import { capital, count, inBikes, nameOf } from "./words.ts";

/** One line of the panel: a material, or the colours of a paint or the kinds of a part, as many of them
 * as are not short. */
export type Line = {
  name: string;
  bikes: number; // there is enough for so many
  first: Kind; // the one that is used up first
  kinds: Kind[];
};
export type Kind = Shelf & { name: string; number: number }; // of the material

/** What is short comes first, and the rest stays in its order, so that nothing jumps around. */
export function linesOf(factory: Factory, { shelves }: Warehouse): { short: Line[]; rest: Line[] } {
  const { materials = [] } = factory;
  const kinds = shelves.map((shelf, number) => ({
    ...shelf,
    number,
    name: nameOf(factory, number),
  }));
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
    const part = partOf(materials[number]);
    groups.set(part, [...(groups.get(part) ?? []), kind]);
  });
  const isPaint = (part: string) =>
    materials.some((one) => partOf(one) === part && one.colour !== null);
  const rest = [...groups].map(([part, some]) => {
    const many = `${part}, ${some.length} ${isPaint(part) ? "colours" : "kinds"}`;
    return line(some.length === 1 ? some[0].name : many, some);
  });
  return { short: short.map((kind) => line(kind.name, [kind])), rest };
}

/** What a material is one kind of, like "Wheels". One without kinds is its own part. */
export const partOf = ({ name, kindOf }: { name: string; kindOf?: string }): string =>
  kindOf ?? name;

export const hasKinds = ({ materials = [] }: Factory): boolean =>
  materials.some(({ kindOf }) => kindOf !== undefined);

/** The models that take a material, unless that says nothing: all of them do, or it is a colour of
 * paint, which its name says already. */
export function takenBy({ materials = [], models, numbers }: Factory, material: number): string[] {
  const needs = numbers.stock?.materials[material].needs ?? [];
  const some = models.filter((_, model) => needs[model] > 0);
  return materials[material]?.colour || some.length === models.length ? [] : some;
}

/** What was bought this morning, what is short first, and then the most. What is less than one bike
 * only tops up. */
export function boughtToday({ boughtToday, shelves }: Warehouse) {
  const isShort = ({ material }: { material: number }) => Number(isMissing(shelves[material]));
  return boughtToday
    .filter(({ bikes }) => bikes >= 1)
    .sort((one, other) => isShort(other) - isShort(one) || other.bikes - one.bikes);
}

const isMissing = ({ waiting, isShort }: Shelf) => waiting > 0 || isShort;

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

/** For whoever points at it, and maybe at the shelves of one material. */
export function aboutWarehouse(factory: Factory, warehouse: Warehouse, pointed?: number): string {
  const [first] = linesOf(factory, warehouse).short;
  const full = `The warehouse is ${fullOf(warehouse)} full.`;
  const said = first ? `${full} ${first.name} is short. ${trouble(first.first)}` : full;
  const shelf = pointed === undefined ? undefined : warehouse.shelves[pointed];
  if (pointed === undefined || !shelf) return said;
  const name = nameOf(factory, pointed);
  return `${said} These shelves: ${name}, enough for ${inBikes(shelf.bikes)}.`;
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
