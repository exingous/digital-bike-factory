// Workers and mechanics: simple figures, 0.46 squares tall, that look towards the front (z).

import * as THREE from "three";
import type { Look } from "./looks.ts";
import { Crowd, type Kind, Model, placed, type Shape, type Spot } from "./shapes.ts";

const SKIN = ["#f3cfb0", "#e0ac84", "#c68a5e", "#94613f", "#6b4430"];
const HAIR = ["#2b2522", "#5a3b28", "#8d5f35", "#c9a262", "#4a4a4d", "#1d1a1a"];
const SHOULDER: Spot = [0.078, 0.318, 0];

function bodyOf(look: Look, clothes: "overalls" | "coat", shirt: "shirt" | "overalls"): Shape {
  const model = new Model(look);
  for (const x of [-0.034, 0.034]) {
    model
      .box("rubber", [0.05, 0.03, 0.082], [x, 0, 0.012])
      .rod(clothes, [x, 0.022, 0], [x, 0.19, 0], 0.03, 10, 0.034);
  }
  return model
    .ball(clothes, 0.066, [0, 0.2, 0], [1.02, 0.75, 0.8])
    .rod(shirt, [0, 0.19, 0], [0, 0.33, 0], 0.066, 14, 0.06)
    .ball(shirt, 0.06, [0, 0.33, 0], [1.08, 0.45, 0.9])
    .box(clothes, [0.085, 0.095, 0.02], [0, 0.2, 0.052])
    .rod(clothes, [-0.034, 0.29, 0.056], [-0.036, 0.352, 0.02], 0.007, 5)
    .rod(clothes, [0.034, 0.29, 0.056], [0.036, 0.352, 0.02], 0.007, 5)
    .ball("rubber", 0.0065, [-0.021, 0.417, 0.0555], [1, 1.25, 0.6], 6)
    .ball("rubber", 0.0065, [0.021, 0.417, 0.0555], [1, 1.25, 0.6], 6)
    .done();
}

function shapes(look: Look): Record<string, Shape> {
  const arm = (role: "shirt" | "overalls") =>
    new Model(look)
      .ball(role, 0.026, [0, 0, 0], [1, 1, 1], 8)
      .rod(role, [0, 0, 0], [0, -0.105, 0], 0.0235, 8, 0.02)
      .ball("steel", 0.025, [0, -0.122, 0], [1, 1.1, 1], 8)
      .done();
  return {
    worker: bodyOf(look, "overalls", "shirt"),
    mechanic: bodyOf(look, "coat", "overalls"),
    workerArm: arm("shirt"),
    mechanicArm: arm("overalls"),
    head: new Model(look)
      .rod("plain", [0, 0.33, 0], [0, 0.38, 0], 0.024)
      .ball("plain", 0.06, [0, 0.412, 0], [0.95, 1, 0.97], 18)
      .done(),
    hair: new Model(look).ball("plain", 0.0635, [0, 0.422, -0.0085], [1, 0.95, 1], 16).done(),
    cap: new Model(look)
      .ball("cap", 0.066, [0, 0.43, -0.002], [1, 0.75, 1], 16)
      .box("cap", [0.085, 0.01, 0.06], [0, 0.434, 0.055])
      .done(),
    mask: new Model(look)
      .box("dark", [0.105, 0.115, 0.05], [0, 0.352, 0.045])
      .ball("dark", 0.068, [0, 0.42, 0], [1, 0.95, 0.95], 14)
      .box("glass", [0.07, 0.03, 0.008], [0, 0.41, 0.069])
      .done(),
    toolbox: new Model(look)
      .box("accent", [0.14, 0.07, 0.075], [0, 0, 0])
      .box("dark", [0.146, 0.014, 0.08], [0, 0.06, 0])
      .ring("dark", 0.028, 0.006, [0, 0.076, 0], "z", 0.5)
      .done(),
  };
}

export type Figure = {
  at: Spot;
  turn: number;
  number: number; // who it is
  mechanic: boolean;
  busy: number; // how far the hands have moved, or 0: they hang down
  masked: boolean;
  size: number; // from 0 to 1, for a moment, when somebody comes or goes
};

const local = new THREE.Matrix4();
const colour = new THREE.Color();

export class People {
  readonly group = new THREE.Group();
  private readonly crowds: Record<string, Crowd> = {};

  constructor(look: Look, materials: Record<Kind, THREE.Material>, most: number) {
    for (const [name, shape] of Object.entries(shapes(look))) {
      this.crowds[name] = new Crowd(shape, materials, name.endsWith("Arm") ? most * 2 : most);
      this.group.add(this.crowds[name].group);
    }
  }

  empty(): void {
    for (const crowd of Object.values(this.crowds)) crowd.empty();
  }

  show(): void {
    for (const crowd of Object.values(this.crowds)) crowd.show();
  }

  add({ at, turn, number, mechanic, busy, masked, size }: Figure): void {
    if (size <= 0) return;
    const kind = mechanic ? "mechanic" : "worker";
    const place = placed(at, turn, size * (0.95 + 0.025 * ((number * 7) % 5)));
    this.crowds[kind].add(place);
    this.crowds.head.add(place, colour.set(SKIN[(number * 3) % SKIN.length]));
    if (masked) this.crowds.mask.add(place);
    else if (mechanic || number % 3 === 0) this.crowds.cap.add(place);
    else this.crowds.hair.add(place, colour.set(HAIR[(number * 5) % HAIR.length]));
    for (const side of [-1, 1]) {
      const lift = busy === 0 ? -0.06 : -1.05 - 0.22 * Math.sin(busy * 5 + side);
      const [x, y, z] = SHOULDER;
      local.copy(placed([side * x, y, z], 0, 1, lift, side * (busy === 0 ? 0.13 : -0.12)));
      this.crowds[`${kind}Arm`].add(local.premultiply(place));
    }
    if (mechanic) this.crowds.toolbox.add(local.copy(placed([0.17, 0, 0.02])).premultiply(place));
  }
}
