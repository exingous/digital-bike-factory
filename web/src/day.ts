// What is true at one minute of the day. No drawing and no React here.

import type { Moves, Results } from "./moves.ts";
import type { Factory } from "./simulator.ts";

export type Bike = {
  number: number;
  colour: string | null; // null: not painted yet
  rush: boolean;
  late: boolean;
};

export type Floor = {
  machines: { bike?: Bike; blockedFor?: number; beside?: Bike; broken: boolean }[];
  areas: { bikes: Bike[]; full: boolean }[];
  carts: { at: "machine" | "area"; place: number; bike?: Bike }[];
};

/** Where everything is at this minute. */
export function floorAt(factory: Factory, played: Moves, minute: number): Floor {
  const floor: Floor = {
    machines: factory.machines.map((_, machine) => ({
      broken: played.broken.some(
        ([which, from, to]) => which === machine && from <= minute && minute < to,
      ),
    })),
    areas: factory.areas.map(() => ({ bikes: [], full: false })),
    // A cart that has not moved since Monday morning has no stop, and is not drawn.
    carts: played.carts.flatMap((stops) => {
      const [, at, place] = latest(stops, minute) ?? [];
      return at === undefined || place === undefined ? [] : [{ at, place }];
    }),
  };
  // Places in an area are kept for the bikes on their way to it, so they count too.
  const taken = factory.areas.map(() => 0);
  for (const order of played.orders) {
    const move = latest(order.moves, minute);
    if (move === undefined || move[1] === "gone") continue;
    const bike = {
      number: order.number,
      colour: order.painted !== null && order.painted <= minute ? order.colour : null,
      rush: order.rush,
      late: order.deadline < minute,
    };
    switch (move[1]) {
      case "works":
        floor.machines[move[2]].bike = bike;
        break;
      case "blocked":
        floor.machines[move[2]].bike = bike;
        floor.machines[move[2]].blockedFor = minute - move[0];
        break;
      case "beside":
        floor.machines[move[2]].beside = bike;
        taken[move[3]]++;
        break;
      case "rides":
        floor.carts[move[2]].bike = bike;
        taken[move[3]]++;
        break;
      case "waits":
        floor.areas[move[2]].bikes.push(bike);
        taken[move[2]]++;
        break;
    }
  }
  floor.areas.forEach((area, step) => {
    const places = factory.numbers.places[step];
    area.full = places !== null && taken[step] >= places;
  });
  return floor;
}

/** The last one that has begun at this minute. They are in order of time. */
function latest<Timed extends [minute: number, ...rest: unknown[]]>(
  list: Timed[],
  minute: number,
): Timed | undefined {
  return list.findLast(([begins]) => begins <= minute);
}

export type Numbers = { late: number; blockedHours: number; finished: number };

/** The results from the opening until this minute. */
export function numbersAt(results: Results, minute: number): Numbers {
  const until = (minutes: number[]) => minutes.filter((when) => when <= minute).length;
  const blocked = results.blocked.map(([from, to]) => Math.max(Math.min(to, minute) - from, 0));
  return {
    late: until(results.late),
    blockedHours: blocked.reduce((sum, minutes) => sum + minutes, 0) / 60,
    finished: until(results.finished),
  };
}

/** Minute 560 of a day that opens at 08:00 is "17:20". */
export function clock(factory: Factory, minute: number): string {
  const total = factory.opens + minute;
  const two = (number: number) => String(number).padStart(2, "0");
  return `${two(Math.floor(total / 60))}:${two(total % 60)}`;
}
