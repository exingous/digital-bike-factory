// The recorded day, and what is true at one minute of it. No drawing and no React here.
// src/bikefactory/recorded_day.py writes the file.

/** Minutes count from the opening in the morning; what began on an earlier day is below 0.
 * Machines, areas and carts are named by their place in the lists of the day. */
export type Day = {
  week: number;
  opens: number; // minutes after midnight
  minutes: number; // from opening to closing
  workers: number;
  ordersPerDay: number;
  squares: string[][]; // the map: rows of signs
  machines: { sign: string; name: string }[];
  areas: { sign: string; places: number | null }[]; // one before each step; null: no limit
  sides: Side[];
  expert: Results;
};

export type Side = {
  name: string;
  orders: Order[];
  carts: Stop[][];
  broken: [machine: number, from: number, to: number][];
  results: Results;
};

type Order = {
  number: number; // in the week, from 0
  colour: string;
  rush: boolean;
  deadline: number;
  painted: number | null;
  moves: Move[];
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

export type Results = {
  late: number[]; // the minute each order became late
  finished: number[]; // the minute each bike was finished
  blocked: [from: number, to: number][]; // one machine stood still
};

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
export function floorAt(day: Day, side: Side, minute: number): Floor {
  const floor: Floor = {
    machines: day.machines.map((_, machine) => ({
      broken: side.broken.some(
        ([which, from, to]) => which === machine && from <= minute && minute < to,
      ),
    })),
    areas: day.areas.map(() => ({ bikes: [], full: false })),
    // A cart that has not moved since Monday morning has no stop, and is not drawn.
    carts: side.carts.flatMap((stops) => {
      const [, at, place] = latest(stops, minute) ?? [];
      return at === undefined || place === undefined ? [] : [{ at, place }];
    }),
  };
  // Places in an area are kept for the bikes on their way to it, so they count too.
  const taken = day.areas.map(() => 0);
  for (const order of side.orders) {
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
    const places = day.areas[step].places;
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
export function clock(day: Day, minute: number): string {
  const total = day.opens + minute;
  const two = (number: number) => String(number).padStart(2, "0");
  return `${two(Math.floor(total / 60))}:${two(total % 60)}`;
}
