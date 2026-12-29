// The jams of a week, as `bikefactory run` counts them (src/bikefactory/results.py). Bikes that found no
// place before the same step, together or one after the other, are one jam.
// No words, no drawing and no React here.

import type { Floor } from "./day.ts";
import { type Block, MINUTES_PER_DAY, type Moves } from "./moves.ts";
import type { Factory } from "./simulator.ts";
import { waitingAt } from "./why.ts";

/** The jam before this step at this minute, and what is known of it then. `from`: since then there was
 * always a bike without a place. `first`: the machines where it began. */
export type Jam = { from: number; first: number[]; machines: number[] };

export function jamAt({ blocks }: Moves, step: number, minute: number): Jam | undefined {
  const known = blocks.filter(({ before, from }) => before === step && from <= minute);
  let [from, until] = [0, -1];
  for (const block of known) {
    if (block.from > until) from = block.from;
    until = Math.max(until, block.until);
  }
  if (until <= minute) return undefined;
  const machines = (some: Block[]) => [...new Set(some.map(({ machine }) => machine))];
  return {
    from,
    first: machines(known.filter((block) => block.from === from)),
    machines: machines(known.filter((block) => block.until > minute)),
  };
}

/** How long machines stood still because their bike could not leave, in opening minutes of the whole
 * week. Not while they were broken too: then they would have stood still anyway. */
export type Waits = {
  before: number[]; // each step had no free place
  cart: number; // no cart had come
  machines: number[]; // the same minutes, by the machine that stood still
};

export function waitsOf(factory: Factory, { blocks, repairs }: Moves): Waits {
  const waits: Waits = {
    before: factory.areas.map(() => 0),
    cart: 0,
    machines: factory.machines.map(() => 0),
  };
  // Of several bikes on one machine, a minute counts for the first one that got away. So each machine
  // has its times that counted already, one after the other.
  const counted: Span[][] = factory.machines.map(() => []);
  for (const { machine, before, from, until } of blocks.toSorted((a, b) => a.number - b.number)) {
    const own = counted[machine];
    const others = own.splice(own.findLastIndex((span) => span.until < from) + 1);
    own.push({ from: Math.min(from, ...others.map((span) => span.from)), until });
    let minutes = 0;
    for (const span of without({ from, until }, [...others, ...repairs[machine]])) {
      minutes += openMinutes(factory, span.from, span.until);
    }
    waits.machines[machine] += minutes;
    if (before === undefined) waits.cart += minutes;
    else waits.before[before] += minutes;
  }
  return waits;
}

type Span = { from: number; until: number };

/** What is left of this time without the others. */
function without(time: Span, others: Span[]): Span[] {
  let left = [time];
  for (const { from, until } of others) {
    left = left
      .flatMap((span) => [
        { from: span.from, until: Math.min(span.until, from) },
        { from: Math.max(span.from, until), until: span.until },
      ])
      .filter((span) => span.from < span.until);
  }
  return left;
}

function openMinutes({ numbers }: Factory, from: number, until: number): number {
  const open = numbers.open_minutes;
  const before = (minute: number) =>
    Math.floor(minute / MINUTES_PER_DAY) * open + Math.min(minute % MINUTES_PER_DAY, open);
  return before(until) - before(from);
}

/** The late bikes that wait before these steps, or on a machine for a place there, and what one more
 * working day costs for them, in cents. Those that already cost the most are late, but cost no more. */
export function lateIn(factory: Factory, moves: Moves, floor: Floor, steps: number[]) {
  const { prices, rush_order_pays_percent_more, late_order_costs_percent } = factory.numbers.money;
  const { each_day, at_most } = late_order_costs_percent;
  // Also those that wait beside a machine for a place there (D-075).
  const stuck = floor.machines.flatMap(({ bikes, beside }) => [
    ...bikes.filter(({ stuck }) => stuck?.waitsFor === "room" && steps.includes(stuck.nextStep)),
    ...beside.filter(({ noRoomBefore: step }) => step !== undefined && steps.includes(step)),
  ]);
  const late = [...steps.flatMap((step) => waitingAt(floor, step)), ...stuck].filter(
    (bike) => bike.late,
  );
  let aDay = 0;
  for (const { number } of late) {
    const { model, rush, deadline } = moves.orders[number];
    const minutesLate = openMinutes(factory, deadline, floor.minute);
    const daysBegun = Math.ceil(minutesLate / factory.numbers.open_minutes);
    if (daysBegun * each_day >= at_most) continue;
    const price = (prices[model] * (rush ? 100 + rush_order_pays_percent_more : 100)) / 100;
    aDay += (price * each_day) / 100;
  }
  return { bikes: late.length, aDay };
}
