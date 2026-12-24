// A bike that grows with each step. Its front points to the right (x), its wheels stand on y = 0.

import * as THREE from "three";
import type { Look } from "./looks.ts";
import { Crowd, type Kind, Model, type Shape, type Spot } from "./shapes.ts";

const WHEEL = 0.094;
const REAR: Spot = [-0.138, WHEEL, 0];
const FRONT: Spot = [0.142, WHEEL, 0];
const PEDALS: Spot = [-0.024, 0.078, 0];
const SEAT: Spot = [-0.064, 0.2, 0]; // top of the seat tube
const NECK: Spot = [0.088, 0.21, 0]; // top of the head tube
const CHIN: Spot = [0.1, 0.168, 0]; // its lower end
const TUBE = 0.0155;

const side = ([x, y]: Spot, z: number): Spot => [x, y, z];

/** Shortened at both ends, so that the tubes of a new frame don't touch yet. */
function apart(from: Spot, to: Spot, gap = 0.11): [Spot, Spot] {
  const mix = (share: number) =>
    from.map((value, axis) => value + (to[axis] - value) * share) as Spot;
  return [mix(gap), mix(1 - gap)];
}

function shapes(look: Look): Record<string, Shape> {
  const loose = new Model(look);
  for (const [from, to] of [
    [PEDALS, SEAT],
    [SEAT, NECK],
    [PEDALS, CHIN],
    [REAR, PEDALS],
    [REAR, SEAT],
    [CHIN, FRONT],
  ]) {
    loose.rod("plain", ...apart(from, to), TUBE);
  }

  const frame = new Model(look)
    .rod("plain", PEDALS, SEAT, TUBE)
    .rod("plain", SEAT, NECK, TUBE)
    .rod("plain", PEDALS, CHIN, TUBE * 1.2)
    .rod(
      "plain",
      [CHIN[0] + 0.003, CHIN[1] - 0.012, 0],
      [NECK[0] - 0.003, NECK[1] + 0.01, 0],
      0.016,
    )
    .ball("plain", 0.018, PEDALS);
  for (const z of [-0.016, 0.016]) {
    frame
      .rod("plain", side(REAR, z * 1.3), side(PEDALS, z), 0.0095, 6)
      .rod(
        "plain",
        side(REAR, z * 1.3),
        side([SEAT[0] + 0.004, SEAT[1] - 0.014, 0], z * 0.6),
        0.0095,
        6,
      )
      .rod("plain", side([CHIN[0], CHIN[1] - 0.006, 0], z * 0.8), side(FRONT, z * 1.2), 0.0105, 6);
  }

  // Two bands around the lower tube, and one around the seat tube.
  const [low, high] = apart(PEDALS, CHIN, 0.36);
  const decals = new Model(look).rod("plain", low, high, TUBE * 1.42, 8);

  const wheel = new Model(look)
    .ring("rubber", WHEEL - 0.0125, 0.0125, [0, 0, 0])
    .ring("steel", WHEEL - 0.028, 0.006, [0, 0, 0])
    .rod("steel", [0, 0, -0.02], [0, 0, 0.02], 0.011);
  for (let spoke = 0; spoke < 4; spoke++) {
    const angle = (spoke / 4) * Math.PI;
    const [x, y] = [Math.cos(angle) * 0.07, Math.sin(angle) * 0.07];
    wheel.rod("steel", [-x, -y, 0], [x, y, 0], 0.0022, 4);
  }

  const crank = new Model(look)
    .gear("steel", 0.034, 14, 0.006, [0, 0, 0.022], 0.14)
    .rod("dark", [0, 0, 0.03], [0.03, -0.04, 0.03], 0.006, 5)
    .rod("dark", [0, 0, -0.03], [-0.03, 0.04, -0.03], 0.006, 5)
    .box("rubber", [0.034, 0.01, 0.026], [0.03, -0.046, 0.045])
    .box("rubber", [0.034, 0.01, 0.026], [-0.03, 0.035, -0.045]);
  const [chainX, chainY] = [(PEDALS[0] + REAR[0]) / 2, (PEDALS[1] + REAR[1]) / 2];
  const slope = Math.atan2(PEDALS[1] - REAR[1], PEDALS[0] - REAR[0]);
  const chain = new Model(look)
    .loop("dark", PEDALS[0] - REAR[0], 0.022, 0.007, 0.007, [chainX, chainY, 0.024], [0, 0, slope])
    .disc("steel", 0.02, 0.01, side(REAR, 0.024), "z", 12);

  const [barX, barY] = [0.092, 0.254];
  const top = new Model(look)
    .rod("steel", SEAT, [-0.074, 0.236, 0], 0.0085)
    .box("rubber", [0.078, 0.017, 0.036], [-0.08, 0.234, 0], [0, 0, 0.04])
    .rod("dark", NECK, [0.084, 0.24, 0], 0.01)
    .rod("dark", [0.084, 0.24, 0], [barX + 0.012, barY, 0], 0.009)
    .rod("dark", [barX + 0.012, barY, -0.05], [barX + 0.012, barY, 0.05], 0.0075)
    .rod("rubber", [barX + 0.012, barY, 0.045], [barX - 0.028, barY + 0.006, 0.085], 0.0105)
    .rod("rubber", [barX + 0.012, barY, -0.045], [barX - 0.028, barY + 0.006, -0.085], 0.0105);

  const stand = new Model(look)
    .disc("dark", 0.058, 0.014, [-0.024, 0.007, 0], "y", 18)
    .rod("dark", [-0.024, 0, 0], [-0.024, 0.066, 0], 0.009);
  const pennant = new Model(look)
    .rod("dark", [-0.15, 0.09, -0.02], [-0.19, 0.4, -0.02], 0.004, 5)
    .box("shirt", [0.085, 0.05, 0.006], [-0.226, 0.345, -0.02], [0, 0, 0.12]);
  const late = new Model(look)
    .rod("plain", [0, 0.345, 0], [0, 0.42, 0], 0.011, 10, 0.02)
    .ball("plain", 0.016, [0, 0.312, 0], [1, 1, 1], 10);
  return {
    late: late.done(),
    loose: loose.done(),
    frame: frame.done(),
    raw: frame.done(), // the same, bare metal
    decals: decals.done(),
    wheel: wheel.done(),
    crank: crank.done(),
    chain: chain.done(),
    top: top.done(),
    stand: stand.done(),
    pennant: pennant.done(),
  };
}

export type BikeLook = {
  colour: string | null; // null: bare metal
  painted: number; // from 0 to 1: how far the paint has covered it
  stage: number; // the number of steps that are done
  rush: boolean;
  late: string | null; // the colour of the sign above it
  rolling: number; // how far its wheels have turned
};

/** After which step a part is there. */
export type Growth = {
  welded: number;
  decals: number;
  wheels: number;
  drivetrain: number;
  top: number;
};

const local = new THREE.Matrix4();
const colour = new THREE.Color();
const paint = new THREE.Color();

export class Bikes {
  readonly group = new THREE.Group();
  private readonly crowds: Record<string, Crowd> = {};
  private readonly look: Look;
  private readonly growth: Growth;

  /** `metal`: for what is not painted yet. */
  constructor(
    look: Look,
    growth: Growth,
    materials: Record<Kind, THREE.Material>,
    metal: THREE.Material,
    most: number,
  ) {
    this.look = look;
    this.growth = growth;
    for (const [name, shape] of Object.entries(shapes(look))) {
      const own = name === "raw" || name === "loose" ? { ...materials, solid: metal } : materials;
      this.crowds[name] = new Crowd(shape, own, name === "wheel" ? most * 2 : most);
      this.group.add(this.crowds[name].group);
    }
  }

  empty(): void {
    for (const crowd of Object.values(this.crowds)) crowd.empty();
  }

  show(): void {
    for (const crowd of Object.values(this.crowds)) crowd.show();
  }

  /** `held`: something holds it already, so it needs no stand of its own. */
  add(place: THREE.Matrix4, bike: BikeLook, held = false): void {
    const { stage, rolling } = bike;
    const { welded, decals, wheels, drivetrain, top } = this.growth;
    colour.set(this.look.bare);
    if (bike.colour !== null) {
      colour.lerp(paint.set(this.look.paint[bike.colour] ?? this.look.bare), bike.painted);
    }
    const isBare = bike.colour === null || bike.painted <= 0;
    this.crowds[stage < welded ? "loose" : isBare ? "raw" : "frame"].add(place, colour);
    if (stage >= decals && bike.colour !== null) {
      const dark = bike.colour === "white";
      this.crowds.decals.add(place, paint.set(dark ? this.look.colours.accent : "#ffffff"));
    }
    if (stage >= wheels) {
      for (const [x, y, z] of [REAR, FRONT]) {
        local.makeRotationZ(-rolling).setPosition(x, y, z).premultiply(place);
        this.crowds.wheel.add(local);
      }
    } else if (!held) this.crowds.stand.add(place);
    if (stage >= drivetrain) {
      this.crowds.chain.add(place);
      local
        .makeRotationZ(-rolling / 2.5)
        .setPosition(...PEDALS)
        .premultiply(place);
      this.crowds.crank.add(local);
    }
    if (stage >= top) this.crowds.top.add(place);
    if (bike.rush) this.crowds.pennant.add(place);
    if (bike.late) this.crowds.late.add(place, colour.set(bike.late));
  }
}
