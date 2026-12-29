// What the reputation is at one minute, and which late orders changed it. rust/src/reputation.rs works it
// out for each week. No drawing and no React here.

import { weekOf } from "./day.ts";
import { MINUTES_PER_DAY, type Moves } from "./moves.ts";
import type { Factory, Reputation } from "./simulator.ts";

/** One week, and what it does to the reputation on the Monday after it. */
export type Judged = {
  week: number; // from 1
  before: number;
  after?: number; // of this week nobody knows it yet
  late: number; // bikes
  points: number; // that they take off
  orders: { order: number; bikes: number; points: number }[]; // the ones with the most late bikes first
};

/** From Monday to Monday. Today's one first, with those that are late by now. */
export function judged(
  ...[factory, moves, { aLateBikeCosts, weeks }, now]: [Factory, Moves, Reputation, number]
): Judged[] {
  const thisWeek = weekAt(factory, now);
  const all = weeks.slice(0, thisWeek + 1).map((week, number): Judged => {
    const late = week.late.filter((bike) => moves.orders[bike].deadline < now);
    const byOrder = new Map<number, number>();
    for (const bike of late) {
      const { of } = moves.orders[bike];
      byOrder.set(of, (byOrder.get(of) ?? 0) + 1);
    }
    const orders = [...byOrder]
      .map(([order, bikes]) => ({ order, bikes, points: bikes * aLateBikeCosts }))
      .sort((one, other) => other.bikes - one.bikes);
    const after = number < thisWeek ? reputationIn(weeks, number + 1) : undefined;
    const points = late.length * aLateBikeCosts;
    return { week: number + 1, before: week.reputation, after, late: late.length, points, orders };
  });
  return all.reverse();
}

/** From 0. */
const weekAt = (factory: Factory, now: number) =>
  weekOf(factory, Math.floor(now / MINUTES_PER_DAY)) - 1;

/** The list ends when it is back at its best and no bike is due any more. */
const reputationIn = (weeks: Reputation["weeks"], week: number) => weeks[week]?.reputation ?? 100;

export const reputationAt = (factory: Factory, { weeks }: Reputation, now: number): number =>
  reputationIn(weeks, weekAt(factory, now));

/** The customers who stayed away in the weeks that are over. */
export function lostUntil(factory: Factory, { weeks }: Reputation, now: number) {
  const over = weeks.slice(0, weekAt(factory, now)).filter(({ bringsOrders }) => bringsOrders);
  return {
    bikes: over.reduce((sum, { stayedAway }) => sum + stayedAway, 0),
    cents: over.reduce((sum, { lost }) => sum + lost, 0),
  };
}

/** "96.88", with as many digits as it needs. */
export const inPoints = (points: number): string =>
  points.toLocaleString("en-US", { maximumFractionDigits: 2 });
