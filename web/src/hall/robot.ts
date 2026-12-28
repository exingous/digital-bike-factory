// A robot arm on a turning foot: two long parts and a hand that points down. Say where its tool should
// be, and `reach` says where each part is.

import type * as THREE from "three";
import type { Role } from "./colours.ts";
import { Model, placed, type Shape, type Spot } from "./shapes.ts";

const [SHOULDER, LOWER, UPPER, HAND] = [0.15, 0.25, 0.25, 0.085];

/** What does not move. */
export const robotFoot = (model: Model, [x, y, z]: Spot): Model =>
  model
    .disc("dark", 0.085, 0.024, [x, y + 0.012, z], "y", 22)
    .rod("dark", [x, y, z], [x, y + 0.065, z], 0.062, 18, 0.056);

/** The parts, in the order of `reach`. `tool`: what is at the end of the hand, from its middle down. */
export function robotParts(tool: (hand: Model) => Model, colour: Role = "shirt"): Shape[] {
  const turret = new Model()
    .disc(colour, 0.062, 0.05, [0, 0.09, 0], "y", 20)
    .box(colour, [0.075, 0.1, 0.1], [0, 0.085, 0])
    .disc("dark", 0.036, 0.13, [0, SHOULDER, 0], "z", 18);
  const lower = new Model()
    .box(colour, [LOWER, 0.056, 0.052], [LOWER / 2, -0.028, 0])
    .disc(colour, 0.046, 0.066, [0, 0, 0], "z", 18)
    .disc(colour, 0.04, 0.066, [LOWER, 0, 0], "z", 18)
    .disc("dark", 0.024, 0.078, [LOWER, 0, 0], "z", 14)
    .rod("dark", [0.03, 0.034, 0.018], [LOWER - 0.03, 0.034, 0.018], 0.009, 6);
  const upper = new Model()
    .box(colour, [0.085, 0.062, 0.058], [-0.025, -0.03, 0])
    .rod("dark", [-0.1, 0, 0], [-0.065, 0, 0], 0.026, 14)
    .rod(colour, [0.01, 0, 0], [UPPER - 0.02, 0, 0], 0.029, 12, 0.02)
    .ball("dark", 0.026, [UPPER, 0, 0], [1, 1, 1], 12);
  const hand = tool(new Model().rod("dark", [0, 0, 0], [0, -0.035, 0], 0.018, 10));
  return [turret, lower, upper, hand].map((part) => part.done());
}

/** Where the parts are when the tool of the robot that stands `from` here is at `to`. */
export function reach([x, y, z]: Spot, to: Spot): THREE.Matrix4[] {
  const [dx, dz] = [to[0] - x, to[2] - z];
  const turn = Math.atan2(-dz, dx);
  // Seen from the side: how far away the wrist is, and how much higher than the shoulder.
  const [far, high] = [Math.hypot(dx, dz), to[1] + HAND - y - SHOULDER];
  const long = Math.min(Math.hypot(far, high), 0.99 * (LOWER + UPPER));
  // A triangle of which all three sides are known: its elbow points up.
  const bent = Math.acos((LOWER ** 2 + long ** 2 - UPPER ** 2) / (2 * LOWER * long));
  const up = Math.atan2(high, far);
  const lean = up + bent;
  const at = (out: number, above: number): Spot => [
    x + Math.cos(turn) * out,
    y + SHOULDER + above,
    z - Math.sin(turn) * out,
  ];
  const elbow = [Math.cos(lean) * LOWER, Math.sin(lean) * LOWER] as const;
  const wrist = [Math.cos(up) * long, Math.sin(up) * long] as const;
  const down = Math.atan2(wrist[1] - elbow[1], wrist[0] - elbow[0]);
  return [
    placed([x, y, z], turn),
    placed(at(0, 0), turn, 1, 0, lean),
    placed(at(...elbow), turn, 1, 0, down),
    placed(at(...wrist), turn),
  ];
}

/** Softly from one of these spots to the next, at each of them a little longer. `share`: from 0 to 1. */
export function along(spots: Spot[], share: number): Spot {
  const way = Math.min(Math.max(share, 0), 1) * (spots.length - 1);
  const before = Math.min(Math.floor(way), spots.length - 2);
  const part = way - before;
  const soft = part * part * (3 - 2 * part);
  const [from, to] = [spots[before], spots[before + 1]];
  return from.map((one, axis) => one + (to[axis] - one) * soft) as Spot;
}
