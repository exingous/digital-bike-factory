// What stands out in the picture after a click, while everything else steps back.
// No drawing and no React here.

import { cartsAt, exitSpot, laneOf, type Point } from "./carts.ts";
import type { Floor } from "./day.ts";
import type { Waits } from "./jams.ts";
import { isInHall, latest, type Moves, placeOf } from "./moves.ts";
import { routeOf } from "./route.ts";
import type { Factory, Square } from "./simulator.ts";
import {
  bikeIn,
  bikesOf,
  chainBehind,
  type Here,
  isEnd,
  orderIn,
  personIn,
  reasonOf,
  signAt,
  thingOf,
} from "./why.ts";
import { bikeName, capital, duration } from "./words.ts";

export type Focus = {
  signs: string[]; // of the machines and areas that stand out, first the one that was clicked
  bike?: number; // it stands out wherever it goes, and so does the way that it has made
  heat?: Map<string, number>; // of a sign: from 0 to 1
  notes: Note[];
};
/** A few words above a thing. `short` is for a place where they would touch others. */
export type Note = { of: string; text: string; short: string };

/** The jam behind this machine or area, the way of this bike, or where the bikes of this order are. */
export function focusOn(here: Here, thing: string): Focus | undefined {
  const { factory, moves, floor } = here;
  if (personIn(thing) !== undefined) return undefined; // only their name goes with them
  const bike = bikeIn(thing);
  if (bike !== undefined) {
    const signs = routeOf(factory, moves, bike, floor.minute).flatMap((stop) => {
      if (stop.is === "skipped") return [];
      const isAt = stop.is === "done" || stop.is === "in work";
      return [isAt ? factory.machines[stop.machine].sign : factory.areas[stop.step].sign];
    });
    const text = capital(bikeName(bike));
    return { signs, bike, notes: [{ of: thing, text, short: text }] };
  }
  const order = orderIn(thing);
  if (order !== undefined) {
    const all = bikesOf(moves, order).map(({ number }) => signAt(here, number));
    const signs = [...new Set(all.filter((sign) => sign !== undefined))];
    return signs.length > 0 ? { signs, notes: [] } : undefined;
  }
  const machine = factory.machines.findIndex(({ sign }) => sign === thing);
  const reason = machine < 0 ? undefined : reasonOf(factory, moves, floor, machine);
  if (reason?.why === "waits for mechanic" && reason.busyAt !== undefined) {
    return { signs: [thing, factory.machines[reason.busyAt].sign], notes: [] };
  }
  const links = chainBehind(here, thing);
  if (links.length === 0) return undefined;
  const signs = links.flatMap(({ step, machines }) => [
    factory.areas[step].sign,
    ...machines.map(({ machine }) => factory.machines[machine].sign),
  ]);
  const steps = links.map(({ step }) => step);
  const waiting = floor.machines.flatMap(({ stuck }, number) =>
    stuck?.waitsFor === "room" && steps.includes(stuck.nextStep)
      ? [factory.machines[number].sign]
      : [],
  );
  const isJam = links.some(({ step }) => floor.areas[step].full);
  const notes = links.filter(isEnd).map(({ step }) => ({
    ...{ of: factory.areas[step].sign, text: "The jam begins here", short: "Begins here" },
  }));
  return { signs: [thing, ...signs, ...waiting], notes: isJam ? notes : [] };
}

/** Where bikes waited the most in all the weeks, in the same measure for areas and machines. */
export function heatOf(factory: Factory, waits: Waits): Focus {
  const all = [
    ...factory.areas.map(({ sign }, step) => [sign, waits.before[step]] as const),
    ...factory.machines.map(({ sign }, machine) => [sign, waits.machines[machine]] as const),
  ];
  const minutes = new Map(all.filter(([sign]) => isInHall(factory, sign)));
  const most = Math.max(...minutes.values(), 1);
  const notes = [...minutes]
    .filter(([, waited]) => waited >= Math.max(most / 10, 1)) // the others would only hide these
    .map(([of, waited]) => ({ of, text: duration(waited), short: `${Math.round(waited / 60)}h` }));
  return {
    signs: [],
    heat: new Map([...minutes].map(([sign, waited]) => [sign, waited / most])),
    notes,
  };
}

/** Where the bike is, in squares. Nowhere: only on paper, or finished. */
export function spotOf(factory: Factory, moves: Moves, bike: number, now: number) {
  const cart = cartsAt(factory, moves.rides, now).find(({ carries }) => carries.includes(bike));
  if (cart) return cart.at;
  const order = moves.orders[bike];
  const move = latest(order.moves, now, ({ minute }) => minute);
  switch (move?.what) {
    case "works":
    case "stuck":
      return middleOf(factory, factory.machines[move.machine].sign);
    case "beside":
      return exitSpot(factory, factory.machines[move.machine].sign, move.place);
    case "waits": {
      const place = latest(order.places, now, ({ from }) => from);
      return place && middleOf(factory, factory.areas[place.area].sign);
    }
    default:
      return undefined;
  }
}

/** It stands behind the hall, so it has no square of the map. */
export const WAREHOUSE = "warehouse";
/** Its floor in the 3D picture, in squares. Left of it is the way of the truck. */
export function warehouseOf({ squares }: Factory) {
  const right = squares[0].length - 0.47;
  return { left: Math.min(3.6, right - 5), right, back: -0.95, front: 0.45 };
}

/** Of the square with this sign, or with this name: also an empty one has a name (`squareName`). */
export function middleOf(factory: Factory, thing: string): Point {
  if (thing === WAREHOUSE) {
    const { left, right, back } = warehouseOf(factory);
    return [(left + right) / 2, back + 0.3];
  }
  if (thing.includes(",")) {
    const [row, column] = thing.split(",").map(Number);
    return [column + 0.5, row + 0.5];
  }
  const [row, column] = placeOf(factory, thing);
  return [column + 0.5, row + 0.5];
}
export const squareName = ([row, column]: Square): string => `${row},${column}`;

/** The rides of this bike until now, each as the line that its cart drove. */
export const tracksOf = (factory: Factory, moves: Moves, bike: number, now: number): Point[][] =>
  moves.rides.flatMap((own, cart) =>
    own
      .filter(({ orders, fetches }) => orders.includes(bike) && fetches <= now)
      .map(({ loaded }) => laneOf(factory, loaded, cart)),
  );

/** The machine, the area, the bike in an aisle or the warehouse at this point of the map. */
export function thingAt(
  ...[factory, moves, floor, now, [x, y]]: [Factory, Moves, Floor, number, Point]
): string | undefined {
  const isBehind = y < 0.9 && y > -2.2 && x > 1 && x < factory.squares[0].length;
  if (factory.materials && isBehind) return WAREHOUSE;
  const sign = factory.squares[Math.floor(y)]?.[Math.floor(x)];
  if (sign === undefined || sign === "#") return undefined;
  if (![".", "IN", "OUT"].includes(sign)) return sign;
  const bikes = [
    ...cartsAt(factory, moves.rides, now).flatMap(({ carries }) => carries),
    ...floor.machines.flatMap(({ beside }) => beside.map(({ number }) => number)),
  ];
  let [nearest, distance] = [undefined as string | undefined, 0.45];
  for (const bike of bikes) {
    const at = spotOf(factory, moves, bike, now);
    if (at === undefined) continue;
    const far = Math.hypot(at[0] - x, at[1] - y);
    if (far < distance) [nearest, distance] = [thingOf(bike), far];
  }
  return nearest;
}
