// What a visitor changes while a week runs. The page only says it in a sentence: what it means, Rust
// decides (rust/src/surprises.rs). No React here.

import type { FactoryFile } from "../create/file.ts";
import { clock, dayName } from "../day.ts";
import { MINUTES_PER_DAY } from "../moves.ts";
import type { Factory, Week } from "../simulator.ts";

export type Change = {
  minute: number; // from then on
  sentence: string; // as Rust reads it
  words: string; // as the visitor reads it
  person?: string; // who goes home
  batch?: number; // of an order that the boss typed in or loaded (live/order.ts)
};

/** One size of breakdown of this factory, and how long it takes. */
export type Size = { name: string; takes: string };

type FromTo = { shortest: number; longest: number };
/** What the page itself reads of a factory file. */
type Orders = { new_orders?: { due_after_working_days: { rush: FromTo } } };
type Breakdowns = {
  breakdowns?: Record<string, { hands_on_minutes: FromTo; wait_for_part_hours?: FromTo | null }>;
};

export function sizesOf(file: FactoryFile & Breakdowns): Size[] {
  const sizes = Object.entries(file.breakdowns ?? {});
  return sizes.map(([name, { hands_on_minutes: work, wait_for_part_hours: wait }]) => {
    const minutes = work.longest <= 60;
    const of = `${fromTo(work, minutes ? 1 : 60)} ${minutes ? "minutes" : "hours"} of work`;
    return { name, takes: wait ? `${fromTo(wait, 1)} hours for a part, then ${of}` : of };
  });
}

function fromTo({ shortest, longest }: FromTo, unit: number): string {
  const [from, to] = [shortest / unit, longest / unit];
  return from === to ? `${from}` : `${from} to ${to}`;
}

/** The first minute after `now` when the factory is open. None after the last day. */
export function nextMinute(factory: Factory, now: number, days: number): number | undefined {
  const day = Math.floor(now / MINUTES_PER_DAY);
  const isOpen = (now % MINUTES_PER_DAY) + 1 < factory.numbers.open_minutes;
  const next = isOpen ? now + 1 : (day + 1) * MINUTES_PER_DAY;
  return next < days * MINUTES_PER_DAY ? next : undefined;
}

/** Do orders still come at this minute? Until the day of the last one. Then only the last bikes are
 * finished. */
export function isOrderDay({ orders }: Week, minute: number): boolean {
  const last = orders.reduce((latest, { release }) => Math.max(latest, release), 0);
  return Math.floor(minute / MINUTES_PER_DAY) <= Math.floor(last / MINUTES_PER_DAY);
}

/** How a sentence for Rust begins. */
function from(factory: Factory, minute: number): string {
  const day = Math.floor(minute / MINUTES_PER_DAY) + 1;
  return `day ${day} at ${clock(factory, minute % MINUTES_PER_DAY)}`;
}

/** "Wednesday of week 1, 10:01" */
export function atWords(factory: Factory, minute: number): string {
  const day = dayName(factory, Math.floor(minute / MINUTES_PER_DAY));
  return `${day}, ${clock(factory, minute % MINUTES_PER_DAY)}`;
}

/** `machine`: its place in the list. `id`: its name in the factory file, which Rust reads. */
export function breakdown(
  factory: Factory,
  { machine, id }: { machine: number; id: string },
  size: string,
  minute: number,
): Change {
  return {
    minute,
    sentence: `${from(factory, minute)}: ${id} has a ${size} breakdown`,
    words: `${factory.machines[machine].name} has a ${size} breakdown.`,
  };
}

export function goesHome(factory: Factory, name: string, minute: number): Change {
  const sentence = `${from(factory, minute)}: ${name} goes home`;
  return { minute, sentence, words: `${name} goes home for the day.`, person: name };
}

export function rushOrders(factory: Factory, orders: number, minute: number): Change {
  const sentence = `${from(factory, minute)}: ${orders} more rush orders`;
  return { minute, sentence, words: `${orders} more rush orders come in.` };
}

/** Is this person sent home already, on the day of this minute? */
export function isGone(changes: Change[], name: string, minute: number): boolean {
  const day = (at: number) => Math.floor(at / MINUTES_PER_DAY);
  return changes.some((one) => one.person === name && day(one.minute) === day(minute));
}

/** "2 to 3": the working days until a rush order is due, as the factory file says. */
export function rushWait(file: FactoryFile & Orders): string {
  const wait = file.new_orders?.due_after_working_days.rush;
  return wait ? fromTo(wait, 1) : "a few";
}
