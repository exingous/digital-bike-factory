// The orders of the week as they are at one minute. Only from what has happened by then. No React here.

import type { Moves, Order } from "../moves.ts";

export type State = "late" | "in work" | "not started" | "done";

/** One order of a customer. `started`: the first job on one of its bikes. `done`: the last bike is out.
 * Both can be after the minute that the page shows: ask `stateAt`. */
export type Line = {
  order: number;
  bikes: Order[];
  arrives: number;
  deadline: number;
  started: number;
  done: number;
};

/** The newest first. Worked out once for a run: then each minute only asks `stateAt`. */
export function linesOf({ orders }: Moves): Line[] {
  const of = new Map<number, Order[]>();
  for (const bike of orders) {
    const bikes = of.get(bike.of);
    if (bikes) bikes.push(bike);
    else of.set(bike.of, [bike]);
  }
  const lines = [...of].map(([order, bikes]) => ({
    ...{ order, bikes, arrives: bikes[0].arrives, deadline: bikes[0].deadline },
    started: Math.min(...bikes.map(({ moves }) => moves[0]?.minute ?? Number.POSITIVE_INFINITY)),
    done: Math.max(...bikes.map(({ gone }) => gone)),
  }));
  return lines.sort((one, other) => other.arrives - one.arrives || other.order - one.order);
}

/** Nothing before the order has come. Late: due, and not all of its bikes are out. */
export function stateAt(line: Line, minute: number): State | undefined {
  const { arrives, started, done, deadline } = line;
  if (arrives > minute) return undefined;
  if (done <= minute) return "done";
  if (deadline < minute) return "late";
  return started <= minute ? "in work" : "not started";
}

/** Those that have come whose number begins with these digits, the one with exactly this number first. */
export function found(lines: Line[], digits: string, minute: number): Line[] {
  const isIt = ({ order }: Line) => String(order + 1) === digits;
  return lines
    .filter((line) => line.arrives <= minute && String(line.order + 1).startsWith(digits))
    .sort((one, other) => Number(isIt(other)) - Number(isIt(one)));
}
