// An order that the boss has in hand while the week runs. The page only says it in a sentence, like all
// that a visitor changes: what it means, and what it does to the others, Rust decides
// (rust/src/surprises.rs, new_orders.rs). No React here.

import type { Change } from "../break/changes.ts";
import { clock, dayName } from "../day.ts";
import { MINUTES_PER_DAY } from "../moves.ts";
import type { Factory } from "../simulator.ts";

/** `due`: the day of the run on which it is due, from 1. */
export type NewOrder = { model: string; colour: string; bikes: number; due: number; rush: boolean };

/** What the orders that were added last did: `changed_since` in rust/src/browser.rs. */
export type Effect = {
  done: number[]; // of each of their bikes, the minute when it is done; -1: not before the run ends
  paid: number; // cents
  later: number; // other bikes that are done on a later day
  sooner: number;
  nowLate: number; // of the others
  nowOnTime: number;
  money: number; // cents: so much more is earned with them, without what each day costs anyway
  eachDay: number; // cents: so much more is paid for days, because the weeks end later
};

/** `orders`: their places among the orders of the week. */
export type Answer = Effect & { orders: number[] };

/** `batch`: those that were added together are answered together. */
export function asChange(factory: Factory, order: NewOrder, minute: number, batch: number): Change {
  const { model, colour, bikes, due, rush } = order;
  const day = Math.floor(minute / MINUTES_PER_DAY) + 1;
  const when = `day ${day} at ${clock(factory, minute % MINUTES_PER_DAY)}`;
  const kind = rush ? "a rush order" : "an order";
  const what = `${bikes} ${model} ${bikes === 1 ? "bike" : "bikes"} in ${colour}`;
  return {
    minute,
    batch,
    sentence: `${when}: ${kind} for ${what}, due day ${due}`,
    words: `${rush ? "A rush order" : "An order"} comes in: ${what}, due ${dayName(factory, due - 1)}.`,
  };
}

/** The orders that were added last, if there are any. */
export function lastBatch(changes: Change[] = []): number | undefined {
  const batches = changes.flatMap(({ batch }) => batch ?? []);
  return batches.length > 0 ? Math.max(...batches) : undefined;
}
