// The dots that are far from the others (Tried.tsx): which they are, and what is said about them. On one line
// with the others they would press all of those into one stack.

import { type Aim, amount } from "../learning.ts";

const FAR = 3; // so many times as far from the middle one as nine of ten are

/** -1 or 1 for one that earned so much less or more than the others that it gets a place of its own, else 0.
 * It is never more than one of ten. */
export function farFrom(profits: number[]): (value: number) => number {
  const sorted = [...profits].sort((one, other) => one - other);
  const middle = sorted[Math.floor(sorted.length / 2)];
  const off = sorted.map((value) => Math.abs(value - middle)).sort((one, other) => one - other);
  // Most of them can have earned the very same, so a twentieth of the amount at least.
  const nine = Math.max(off[Math.ceil(0.9 * off.length) - 1], 0.05 * Math.abs(middle));
  return (value) => (Math.abs(value - middle) > FAR * nine ? Math.sign(value - middle) : 0);
}

/** A sentence for each end of the line that has some, with what they really earned. */
export function farInWords(profits: number[], aim: Aim): string[] {
  const side = farFrom(profits);
  return [-1, 1].flatMap((end) => {
    const there = profits.filter((value) => side(value) === end);
    if (there.length === 0) return [];
    const [least, most] = [Math.min(...there), Math.max(...there)];
    const [furthest, nearest] = end < 0 ? [least, most] : [most, least];
    const did = end > 0 ? "earned far more" : most < 0 ? "lost far more" : "earned far less";
    const [range, dots] =
      there.length === 1
        ? [amount(furthest, aim), "Its dot is"]
        : [`from ${amount(furthest, aim)} to ${amount(nearest, aim)}`, "Their dots are"];
    const where = end < 0 ? "left" : "right";
    return `${there.length} ${did} than the others: ${range} a week. ${dots} apart, at the ${where} end.`;
  });
}
