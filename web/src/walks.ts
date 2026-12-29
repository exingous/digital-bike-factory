// Where everybody is between two minutes. For the simulator a worker needs no time to walk: a job
// begins in the minute in which it is given out. The picture shows the walk within that same minute.
// So nobody is ever seen at work before the simulator says so, and before the next minute everybody
// is there.
// No drawing and no React here.

import type { Point } from "./carts.ts";
import type { Floor, Person } from "./day.ts";
import { placeOf } from "./moves.ts";
import type { Factory, Square } from "./simulator.ts";
import { standAt } from "./stands.ts";
import { largeOf } from "./why.ts";

const PACE = 14; // squares a minute: 5 km/h, as people walk. For a long way they hurry.
const LONGEST = 0.9; // minutes

export type Walk = { way: Point[]; squares: number; minutes: number };
/** Of each worker and each mechanic. Nobody is there to see: undefined. */
export type Walks = { workers: (Walk | undefined)[]; mechanics: (Walk | undefined)[] };

/** How everybody gets from where they were a minute ago to where they are at this one. */
export function walksOf(factory: Factory, before: Floor, floor: Floor): Walks {
  const walk = (was: Person, is: Person, number: number, isMechanic: boolean) => {
    if (isHome(was) && isHome(is)) return undefined;
    const from = standOf(factory, was, number, isMechanic);
    const to = standOf(factory, is, number, isMechanic);
    const isThere = was.machine === is.machine && isHome(was) === isHome(is);
    const isNear = isThere && was.place !== is.place; // the next job at the same machine
    const way = isNear
      ? [from.at, to.at]
      : isThere
        ? [to.at]
        : wayBetween(factory, from, to, number);
    let squares = 0;
    for (let n = 1; n < way.length; n++) squares += distance(way[n - 1], way[n]);
    return { way, squares, minutes: Math.min(squares / PACE, LONGEST) };
  };
  return {
    workers: floor.workers.map((is, n) => walk(before.workers[n], is, n, false)),
    mechanics: floor.mechanics.map((is, n) => walk(before.mechanics[n], is, n, true)),
  };
}

/** Where somebody is this part of a minute after they set out. `ahead`: the next step, while walking. */
export function walkerAt(walk: Walk, minutes: number): { at: Point; ahead?: Point } {
  const { way, squares } = walk;
  if (minutes >= walk.minutes) return { at: way[way.length - 1] };
  const done = (squares * minutes) / walk.minutes;
  return { at: along(way, done), ahead: along(way, done + 0.15) };
}

/** Where each person is who can be seen, this part of a minute after the walks began. */
export function spotsOfPeople(factory: Factory, { workers, mechanics }: Walks, minutes: number) {
  const spots = (walks: (Walk | undefined)[], names: string[]) =>
    walks.flatMap((walk, one) =>
      walk ? [{ name: names[one], at: walkerAt(walk, minutes).at }] : [],
    );
  return [...spots(workers, factory.workers), ...spots(mechanics, factory.mechanics)];
}

const isHome = ({ onShift, machine }: Person) => !onShift && machine === undefined;
const distance = ([x1, y1]: Point, [x2, y2]: Point) => Math.hypot(x2 - x1, y2 - y1);

function along(way: Point[], squares: number): Point {
  let left = squares;
  for (let n = 1; n < way.length; n++) {
    const [[x1, y1], [x2, y2]] = [way[n - 1], way[n]];
    const long = distance(way[n - 1], way[n]);
    if (left < long) return [x1 + ((x2 - x1) * left) / long, y1 + ((y2 - y1) * left) / long];
    left -= long;
  }
  return way[way.length - 1];
}

/** `isBehind`: who learns along stands behind the teacher. */
type Stand = { at: Point; square: Square; isBehind?: boolean };

/** Beside the machine, or on the benches in the last row, or outside the door. */
function standOf(factory: Factory, person: Person, number: number, isMechanic: boolean): Stand {
  const { squares, machines } = factory;
  if (person.machine !== undefined) {
    const square = placeOf(factory, machines[person.machine].sign);
    const [row, column] = square;
    const { x, z } = standAt(factory, person.machine, isMechanic ? undefined : (person.place ?? 0));
    const isBehind = person.place === 1 && !largeOf(factory, person.machine) && !isMechanic;
    return { at: [column + 0.5 + x, row + 0.5 + z], square, isBehind };
  }
  if (isHome(person)) {
    const [row, column] = placeOf(factory, "IN");
    return { at: [column + 0.2 - 0.2 * (number % 20), row + 0.5], square: [row, column] };
  }
  const last = squares.length - 1;
  const [first, places] = [1.25, squares[0].length - 3.2];
  const perShift = factory.numbers.workers.length / 2;
  const x = isMechanic
    ? squares[0].length - 1.5
    : first + (places * (number % perShift)) / perShift;
  return { at: [x, last + 0.36 + 0.05 * Math.sin(number * 5)], square: [last, Math.floor(x)] };
}

/** Along the aisles, as the carts, and through the last row where the benches are. */
function wayBetween({ squares }: Factory, from: Stand, to: Stand, number: number): Point[] {
  const last = squares.length - 1;
  const isFree = ([row, column]: Square) =>
    squares[row]?.[column] === "." ||
    (row === last && column > 0 && column < squares[0].length - 1);
  // Backwards from the end, one square more in each round, until the start is reached.
  const name = ([row, column]: Square) => row * 100 + column;
  const next = new Map<number, Square | undefined>([[name(to.square), undefined]]);
  const known = [to.square];
  for (const square of known) {
    if (next.has(name(from.square))) break;
    const [row, column] = square;
    for (const other of [
      [row + 1, column],
      [row - 1, column],
      [row, column + 1],
      [row, column - 1],
    ] as Square[]) {
      if (next.has(name(other))) continue;
      if (!isFree(other) && name(other) !== name(from.square)) continue;
      next.set(name(other), square);
      known.push(other);
    }
  }
  const way: Square[] = [from.square];
  for (let at = next.get(name(from.square)); at; at = next.get(name(at))) way.push(at);
  // Not all in one line: everybody has their own side of the aisle.
  const [right, down] = [0.2 * Math.sin(number * 2.4), 0.2 * Math.sin(number * 4.1)];
  const middle = way
    .slice(1, -1)
    .map(([row, column]): Point => [column + 0.5 + right, row + 0.5 + down]);
  return [
    from.at,
    ...beside(from, way[1], squares),
    ...middle,
    ...beside(to, way[way.length - 2], squares).reverse(),
    to.at,
  ];
}

/** A worker stands in front of the machine. This is the way around it to the square next to it. */
function beside(stand: Stand, next: Square | undefined, squares: string[][]): Point[] {
  const { at, square, isBehind } = stand;
  const [row, column] = square;
  if (next === undefined || row === squares.length - 1 || squares[row][column] === "IN") return [];
  const isRight = next[0] === row && next[1] > column;
  if (isBehind && (next[0] > row || isRight)) {
    // Out to the left first, and past the teacher.
    const out: Point[] = [
      [column + 0.03, at[1]],
      [column + 0.03, row + 0.97],
    ];
    return isRight ? [...out, [column + 1, row + 0.95]] : out;
  }
  if (next[0] > row) return [[at[0], row + 1]];
  if (next[0] === row) return next[1] < column ? [] : [[column + 1, row + 0.95]];
  return [
    [column + 0.03, at[1]],
    [column + 0.03, row],
  ];
}
