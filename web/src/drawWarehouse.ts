// The warehouse in the flat view: a bar above the hall, as full as the shelves are in 3D.

import { font, PAPER, type Pen, TEXT } from "./figures.ts";
import type { Factory, Warehouse } from "./simulator.ts";
import { emptyShelf, fullOf, roomOf } from "./stock.ts";

/** Dark: it is there. Light: it is on its way, and has its place already. Nobody has bought anything yet:
 * no `warehouse`. */
export function drawWarehouse(
  pen: Pen,
  factory: Factory,
  warehouse: Warehouse | undefined,
  [left, top, wide, high]: [number, number, number, number],
): void {
  const { there, coming } = warehouse ? roomOf(warehouse) : { there: 0, coming: 0 };
  const long = (m3: number) => Math.min(m3 / (warehouse?.holds ?? 1), 1) * wide;
  pen.save();
  pen.beginPath();
  pen.roundRect(left, top, wide, high, high * 0.14);
  pen.clip();
  for (const [colour, until] of [
    ["rgba(255,255,255,.5)", wide],
    ["rgba(42,106,110,.3)", long(there + coming)],
    ["#2a6a6e", long(there)],
  ] as const) {
    pen.fillStyle = colour;
    pen.fillRect(left, top, until, high);
  }
  const isShort = warehouse && emptyShelf(factory, warehouse);
  const full = warehouse ? ` ${fullOf(warehouse)} full` : "";
  const words = `Warehouse${full}${isShort ? `, ${isShort.toLowerCase()}` : ""}`;
  pen.font = font(Math.max(high * 0.46, 11));
  pen.textAlign = "left";
  pen.textBaseline = "middle";
  const [x, y] = [left + high * 0.35, top + high / 2];
  // Light on what is there, and dark beside it, also in the middle of a letter.
  for (const [colour, from, until] of [
    [PAPER, 0, long(there)],
    [TEXT, long(there), wide],
  ] as const) {
    pen.save();
    pen.beginPath();
    pen.rect(left + from, top, until - from, high);
    pen.clip();
    pen.fillStyle = colour;
    pen.fillText(words, x, y, wide - high);
    pen.restore();
  }
  pen.restore();
}
