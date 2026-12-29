// What a visitor changes while a week runs. The page only says it in a sentence: what it means, Rust
// decides (rust/src/surprises.rs). No React here.

import type { FactoryFile } from "../create/file.ts";
import { clock, dayName } from "../day.ts";
import { MINUTES_PER_DAY } from "../moves.ts";
import type { Factory } from "../simulator.ts";

export type Change = {
  minute: number; // from then on
  sentence: string; // as Rust reads it
  words: string; // as the visitor reads it
};

/** One size of breakdown of this factory, and how long it takes. */
export type Size = { name: string; takes: string };

type FromTo = { shortest: number; longest: number };
/** What the page itself reads of the breakdowns in a factory file. */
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
