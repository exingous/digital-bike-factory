// Where each part of the network goes in the drawing (HowItCame.tsx). Only places: all the numbers come
// from Rust. No React here.

import type { Drawing, Line } from "./ask.ts";
import { FACTS, GROUPS } from "./names.ts";

export type Point = { x: number; y: number };
/** Something that was looked at: a fact, or the average of all jobs. */
export type Input = Point & { key: string; words: string };
export type Wire = { from: string; to: string; adds: number; path: string };

export type Placed = {
  width: number;
  height: number;
  labelWidth: number;
  row: number; // the height of the row of a label
  headings: { y: number; words: string }[];
  inputs: Input[];
  units: (Point & { key: string })[];
  score: Point;
  columns: [units: number, score: number]; // where the middle and the right column are
  wires: [Wire[], Wire[], Wire[]]; // from the left to the right
};

const HEADING = 22;
const TOP = 6;

export function place(drawing: Drawing, width: number, allJobs: string): Placed {
  const narrow = width < 560;
  const row = narrow ? 36 : 32;
  const labelWidth = Math.round(narrow ? width * 0.44 : Math.min(width * 0.34, 260));
  const start = labelWidth + 10; // the dots of what was looked at
  const score = { x: width - (narrow ? 34 : 56), y: 0 };
  const end = score.x - (narrow ? 32 : 52); // the left side of the box of the score
  const first = start + (end - start) * 0.38;
  const second = start + (end - start) * 0.72;

  const headings: Placed["headings"] = [];
  const inputs: Input[] = [];
  let y = TOP;
  const heading = (words: string) => {
    headings.push({ y: y + HEADING / 2, words });
    y += HEADING;
  };
  const input = (key: string, words: string) => {
    inputs.push({ key, words, x: start, y: y + row / 2 });
    y += row;
  };
  for (const [group, words] of GROUPS) {
    const facts = [...drawing.facts.entries()].filter(([, fact]) => fact.group === group);
    facts.sort(([, one], [, other]) => Math.abs(other.adds) - Math.abs(one.adds));
    if (facts.length > 0) heading(words);
    for (const [fact, { name }] of facts) input(`f${fact}`, FACTS[name] ?? name);
  }
  const factsEnd = y;
  if (drawing.toSecond.some(({ from }) => from === null)) {
    y += 8;
    heading("The other jobs");
    input("a", allJobs);
  }
  const height = y + TOP;
  score.y = height / 2;

  // Each unit goes near what it reads, so that the lines cross less. Then they are spread evenly.
  const points = new Map<string, Point>(inputs.map((one) => [one.key, one]));
  const units: Placed["units"] = [];
  const column = (lines: Line[], x: number, letter: string, from: string, bottom: number) => {
    const count = 1 + Math.max(-1, ...lines.map(({ to }) => to));
    const middle = (unit: number) => {
      const into = lines.filter(({ to }) => to === unit);
      const weights = into.map((line) => Math.abs(line.adds));
      const ys = into.map((line) => points.get(keyOf(line, from))?.y ?? 0);
      const all = weights.reduce((sum, weight) => sum + weight, 0);
      return ys.reduce((sum, one, at) => sum + one * weights[at], 0) / all;
    };
    const order = [...Array(count).keys()].sort((one, other) => middle(one) - middle(other));
    order.forEach((unit, at) => {
      const point = { key: `${letter}${unit}`, x, y: TOP + ((at + 0.5) * bottom) / count };
      points.set(point.key, point);
      units.push(point);
    });
  };
  column(drawing.toFirst, first, "u", "f", factsEnd - TOP);
  column(drawing.toSecond, second, "v", "u", height - 2 * TOP);
  points.set("s", { x: end, y: score.y });

  const wire = (from: string, to: string, adds: number): Wire => {
    const [a, b] = [points.get(from), points.get(to)];
    if (!a || !b) return { from, to, adds, path: "" };
    // The average has to pass the first units: it goes level until it is by them.
    const bend = from === "a" ? first : (a.x + b.x) / 2;
    const half = from === "a" ? (second - first) / 2 : 0;
    const path = `M${a.x} ${a.y}C${bend + half} ${a.y} ${bend + half} ${b.y} ${b.x} ${b.y}`;
    return { from, to, adds, path };
  };
  const wires: Placed["wires"] = [
    drawing.toFirst.map((line) => wire(keyOf(line, "f"), `u${line.to}`, line.adds)),
    drawing.toSecond.map((line) => wire(keyOf(line, "u"), `v${line.to}`, line.adds)),
    drawing.toScore.map((line) => wire(keyOf(line, "v"), "s", line.adds)),
  ];
  const columns: Placed["columns"] = [(first + second) / 2, score.x];
  return { width, height, labelWidth, row, headings, inputs, units, score, columns, wires };
}

const keyOf = ({ from }: Line, letter: string) => (from === null ? "a" : `${letter}${from}`);

/** All the parts that are on a way through this one: what goes into it, and where it goes. */
export function onTheWay(wires: Wire[], part: string): Set<string> {
  const found = new Set([part]);
  for (const [before, after] of [["from", "to"] as const, ["to", "from"] as const]) {
    const next = [part];
    for (const one of next) {
      for (const wire of wires.filter((wire) => wire[before] === one)) {
        found.add(wire[after]);
        next.push(wire[after]);
      }
    }
  }
  return found;
}
