// Turns the events of a week into where each bike and each cart is, and into what the page counts.
// No drawing and no React here.

import type { Event, Factory, Week } from "./simulator.ts";

/** How one method played the week. Minutes count from the opening on the morning of the day that is
 * shown; what happened on the days before is below 0. */
export type Moves = {
  orders: Order[];
  carts: Stop[][];
  broken: Broken[];
  results: Results;
};

type Order = {
  number: number; // in the week, from 0
  colour: string;
  rush: boolean;
  deadline: number;
  painted: number | null;
  moves: Move[]; // in order of time. Empty until its first job starts.
};

/** From this minute on, until the next move, the bike is there. */
type Move =
  | [minute: number, what: "works", machine: number]
  | [minute: number, what: "blocked", machine: number, nextArea: number]
  | [minute: number, what: "beside", machine: number, nextArea: number] // until a cart comes
  | [minute: number, what: "rides", cart: number, nextArea: number]
  | [minute: number, what: "waits", area: number]
  | [minute: number, what: "gone"];

type Stop = [minute: number, at: "machine" | "area", place: number];
type Broken = [machine: number, from: number, to: number];

export type Results = {
  late: number[]; // the minute each order became late
  finished: number[]; // the minute each bike was finished
  blocked: [from: number, to: number][]; // one machine stood still
};

export function movesOf(factory: Factory, week: Week, events: Event[]): Moves {
  const { machine_steps, base_minutes, carts, paint_step, open_minutes } = factory.numbers;
  const orders: Order[] = week.orders.map((order, number) => ({
    number,
    colour: week.colours[order.colour],
    rush: order.rush,
    deadline: order.deadline - week.morning,
    painted: null,
    moves: [],
  }));
  const stops: Stop[][] = Array.from({ length: carts?.number ?? 0 }, () => []);
  const broken: Broken[] = [];
  const broke = new Map<number, number>(); // machine -> since when
  for (const event of events) {
    const now = event.minute - week.morning;
    const { what, machine } = event;
    switch (what) {
      case "start":
        orders[event.order].moves.push([now, "works", machine]);
        break;
      case "pause": // put aside, before the same step
        orders[event.order].moves.push([now, "waits", machine_steps[machine]]);
        break;
      case "end": {
        const step = machine_steps[machine];
        if (step === paint_step) orders[event.order].painted = now;
        const minutes = base_minutes[week.orders[event.order].model];
        const next = minutes.findIndex((needed, later) => later > step && needed !== null);
        orders[event.order].moves.push(
          next === -1 ? [now, "gone"] : [now, "beside", machine, next],
        );
        break;
      }
      case "blocked":
      case "spot taken":
        orders[event.order].moves.push([now, "blocked", machine, event.nextStep]);
        break;
      case "moved on":
        orders[event.order].moves.push([now, "beside", machine, event.nextStep]);
        break;
      case "cart sent": {
        const [fetches, arrives] = [event.fetches - week.morning, event.arrives - week.morning];
        const { order, cart, nextStep } = event;
        orders[order].moves.push([fetches, "rides", cart, nextStep], [arrives, "waits", nextStep]);
        stops[cart].push([fetches, "machine", machine], [arrives, "area", nextStep]);
        break;
      }
      case "breakdown":
        broke.set(machine, now);
        break;
      case "repaired":
        broken.push([machine, broke.get(machine) ?? now, now]);
        broke.delete(machine);
        break;
    }
  }
  // Not repaired before the end of the week.
  for (const [machine, since] of broke) broken.push([machine, since, Number.POSITIVE_INFINITY]);
  return { orders, carts: stops, broken, results: results(orders, broken, open_minutes) };
}

/** The minutes that the page counts to know the numbers of any moment of the day. */
function results(orders: Order[], broken: Broken[], closes: number): Results {
  const late: number[] = [];
  const finished: number[] = [];
  const blocked: Results["blocked"] = [];
  for (const { deadline, moves } of orders) {
    const last = moves.at(-1);
    const done = last?.[1] === "gone" ? last[0] : Number.POSITIVE_INFINITY;
    if (done < 0) continue; // not here today
    if (done <= closes) finished.push(done);
    if (done > deadline) late.push(Math.max(deadline + 1, 0));
    moves.forEach(([start, what, machine], place) => {
      if (what !== "blocked") return;
      const end = Math.min(moves[place + 1]?.[0] ?? closes, closes);
      blocked.push(...withoutRepairs(machine, Math.max(start, 0), end, broken));
    });
  }
  return { late, finished, blocked };
}

/** What is left of the time from `start` to `end` without the times when this machine was broken:
 * then it would have stood still anyway. */
function withoutRepairs(
  machine: number,
  start: number,
  end: number,
  broken: Broken[],
): Results["blocked"] {
  const spans: Results["blocked"] = [];
  let left = start;
  for (const [which, broke, repaired] of broken) {
    if (which !== machine || broke >= end || repaired <= left) continue;
    spans.push([left, broke]);
    left = repaired;
  }
  spans.push([left, end]);
  return spans.filter(([from, to]) => from < to);
}
