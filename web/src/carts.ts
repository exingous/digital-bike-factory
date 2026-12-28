// Where the carts are at any moment. The simulator says when a cart sets out, when it takes the bike
// and when it arrives, in whole minutes, and which squares it drives over. In between, it drives
// evenly along these squares. No canvas and no React here.

import { latest, placeOf, type Ride } from "./moves.ts";
import type { Factory, Square } from "./simulator.ts";

/** In squares, from the upper left corner of the map: the middle of the first square is 0.5, 0.5. */
export type Point = [x: number, y: number];
export type Cart = { at: Point; carries: number[] }; // the numbers of the bikes

/** Every cart at this moment. */
export function cartsAt(factory: Factory, rides: Ride[][], now: number): Cart[] {
  return rides.map((own, cart) => {
    const ride = latest(own, now, ({ sent }) => sent);
    if (ride === undefined) return { at: standsAt(factory, "IN", cart), carries: [] };
    const { sent, arrives, orders, empty, loaded } = ride;
    const fetches = fetchedAt(ride);
    if (now < fetches) {
      return { at: along(factory, empty, (now - sent) / (fetches - sent), cart), carries: [] };
    }
    if (now < arrives) {
      const share = (now - fetches) / (arrives - fetches);
      return { at: along(factory, loaded, share, cart), carries: orders };
    }
    return { at: along(factory, loaded, 1, cart), carries: [] };
  });
}

/** Both ways together are rounded up to whole minutes. So a short ride can fetch and arrive in the
 * same minute. Then the bike is taken a little earlier, within the minute before: at every whole
 * minute it still is where the simulator has it. */
function fetchedAt({ sent, fetches, arrives, empty, loaded }: Ride): number {
  if (fetches < arrives) return fetches;
  const [there, back] = [empty.length - 1, loaded.length - 1]; // squares
  return sent + ((arrives - sent) * there) / (there + back);
}

/** This share of a way, from 0 to 1. */
function along(factory: Factory, way: Square[], share: number, cart: number): Point {
  const done = share * (way.length - 1); // squares
  const before = Math.min(Math.floor(done), way.length - 2);
  const [one, other] = [corner(factory, way, before, cart), corner(factory, way, before + 1, cart)];
  const part = done - before;
  const bend = bendAfter(factory, way, before);
  if (bend === undefined) return between(one, other, part);
  return part < 0.5 ? between(one, bend, part * 2) : between(bend, other, part * 2 - 1);
}

/** The line on which this cart drives a way. */
export const laneOf = (factory: Factory, way: Square[], cart: number): Point[] =>
  way.flatMap((_, place) => {
    const bend = place < way.length - 1 ? bendAfter(factory, way, place) : undefined;
    return [corner(factory, way, place, cart), ...(bend ? [bend] : [])];
  });

/** Between this square of the way and the next one. */
function bendAfter(factory: Factory, way: Square[], place: number): Point | undefined {
  const last = way.length - 1;
  if (place === 0) return around(factory, way[0], way[1]);
  return place === last - 1 ? around(factory, way[last], way[last - 1]) : undefined;
}

const between = ([x1, y1]: Point, [x2, y2]: Point, part: number): Point => [
  x1 + (x2 - x1) * part,
  y1 + (y2 - y1) * part,
];

/** Carts stand in front of a machine or an area. If the way ends beside it, this is the point where
 * the cart goes around the edge. */
function around({ squares }: Factory, thing: Square, end: Square): Point | undefined {
  const [row, column] = thing;
  const front = frontOf(squares, thing);
  const [down, right] = [end[0] - row + front[0] - row, end[1] - column + front[1] - column];
  if (down === 0 || right === 0) return undefined; // the way ends in front of it
  return [column + 0.5 + 0.62 * right, row + 0.5 + 0.62 * down];
}

const LANE = 0.16; // carts drive on the right, so two that meet don't touch

function corner(factory: Factory, way: Square[], place: number, cart: number): Point {
  const [row, column] = way[place];
  // At both ends it stands in the aisle, in front of the machine or the area.
  if (place === 0 || place === way.length - 1) {
    const sign = factory.squares[row][column];
    if (sign === ".") return [column + 0.5, row + 0.5]; // its machine has just moved or left
    return standsAt(factory, sign, cart);
  }
  const [backRow, backColumn] = way[place - 1];
  const [nextRow, nextColumn] = way[place + 1];
  const [right, down] = [Math.sign(nextColumn - backColumn), Math.sign(nextRow - backRow)];
  return [column + 0.5 - LANE * down, row + 0.5 + LANE * right];
}

/** Where this cart stands at a machine, an area or the door. */
function standsAt(factory: Factory, sign: string, cart: number): Point {
  if (sign === "IN") {
    const [x, y] = inFrontOf(factory, sign);
    return [x + 0.2 + 0.4 * (cart % 2), y + 0.12 + 0.35 * (Math.floor(cart / 2) % 2)];
  }
  if (factory.areas.some((area) => area.sign === sign)) {
    const [x, y] = inFrontOf(factory, sign);
    const apart = factory.numbers.large_machines ? 0.32 : 0.24; // there they are wider: hall/carts.ts
    return [x + apart * ((cart % 4) - 1.5), y]; // side by side
  }
  return exitSpot(factory, sign);
}

/** Beside a machine, where a finished bike waits for its cart. Those of a large machine stand in two
 * rows, each on its place. */
export function exitSpot(factory: Factory, sign: string, place = 0): Point {
  const [x, y] = inFrontOf(factory, sign);
  const back = Math.floor(place / 2);
  return [x + 0.22 - 0.38 * (place % 2), y + 0.08 * Math.ceil(back / 2) * (back % 2 ? 1 : -1)];
}

/** The point in the aisle next to a machine, an area or a door. */
function inFrontOf(factory: Factory, sign: string): Point {
  const [row, column] = placeOf(factory, sign);
  const [frontRow, frontColumn] = frontOf(factory.squares, [row, column]);
  return [column + 0.5 + 0.72 * (frontColumn - column), row + 0.5 + 0.72 * (frontRow - row)];
}

/** The square below it if that is an aisle, else the one above, else on its right or left. */
function frontOf(squares: string[][], [row, column]: Square): Square {
  const isAisle = (r: number, c: number) => squares[r]?.[c] === ".";
  if (isAisle(row + 1, column)) return [row + 1, column];
  if (isAisle(row - 1, column)) return [row - 1, column];
  return isAisle(row, column + 1) ? [row, column + 1] : [row, column - 1];
}
