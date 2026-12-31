// The warehouse in the flat view: a bar above the hall, as full as the shelves are in 3D. Where parts come
// in kinds, a row below it has a small column for each kind.

import { font, PAPER, type Pen, TEXT } from "./figures.ts";
import type { Factory, Warehouse } from "./simulator.ts";
import {
  daysOf,
  emptyShelf,
  fullOf,
  hasKinds,
  linesOf,
  MOST_DAYS,
  partOf,
  roomOf,
} from "./stock.ts";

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
  // Before a bike waits for it, the picture of the kinds below needs the name of the one that is short.
  const soon = warehouse && hasKinds(factory) && linesOf(factory, warehouse).short[0]?.name;
  const trouble = isShort || (soon && `Short of ${soon}`);
  const full = warehouse ? ` ${fullOf(warehouse)} full` : "";
  const words = `Warehouse${full}${trouble ? `, ${trouble.toLowerCase()}` : ""}`;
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

const FULL = MOST_DAYS / 2; // days: a column of a kind is full then, so that a few days can be seen

/** For each part its name and a column for each of its kinds, as high as the days that it lasts. One
 * that is short has a dark edge. Which one it is, the words in the bar above say. */
export function drawKinds(
  pen: Pen,
  factory: Factory,
  { shelves }: Warehouse,
  [left, top, wide, high]: [number, number, number, number],
): void {
  const parts = new Map<string, number[]>();
  factory.materials?.forEach((material, number) => {
    if (material.kindOf === undefined) return;
    const part = partOf(material);
    parts.set(part, [...(parts.get(part) ?? []), number]);
  });
  pen.save();
  pen.fillStyle = "rgba(255,255,255,.5)";
  pen.beginPath();
  pen.roundRect(left, top, wide, high, high * 0.14);
  pen.fill();
  pen.font = font(Math.max(high * 0.5, 10));
  pen.textAlign = "left";
  pen.textBaseline = "middle";
  const [width, gap, tall] = [Math.max(high * 0.34, 5), Math.max(high * 0.12, 2), high * 0.76];
  [...parts].forEach(([part, numbers], at) => {
    const columns = numbers.length * (width + gap);
    const room = wide / parts.size;
    const x = left + at * room + gap * 2;
    const [word] = part.split(" "); // "Saddle" of "Saddle and brakes"
    pen.fillStyle = TEXT;
    pen.fillText(word, x, top + high / 2, room - columns - gap * 4);
    const after = x + Math.min(pen.measureText(word).width, room - columns - gap * 4) + gap * 2;
    numbers.forEach((number, place) => {
      const shelf = shelves[number];
      const [from, floor] = [after + place * (width + gap), top + (high + tall) / 2];
      pen.fillStyle = "rgba(42,106,110,.18)";
      pen.fillRect(from, floor - tall, width, tall);
      const full = Math.min(daysOf(shelf) / FULL, 1) * tall;
      pen.fillStyle = "#2a6a6e";
      pen.fillRect(from, floor - full, width, full);
      if (shelf.isShort || shelf.waiting > 0) {
        pen.strokeStyle = TEXT;
        pen.lineWidth = 1.5;
        pen.strokeRect(from, floor - tall, width, tall);
      }
    });
  });
  pen.restore();
}
