// A bike is put together from few shapes, each stretched and turned into place: a tube, a box, a wheel.
// So all models are drawn by the same few crowds, and more models cost the graphics chip nothing more.
// `partsOf` reads a build (builds.ts) and says where each of them goes.

import * as THREE from "three";
import type { At, Build, Tyre } from "./builds.ts";
import type { Role } from "./colours.ts";
import { Model, placed, type Shape, type Spot } from "./shapes.ts";

/** The radius for which the shape of a wheel is made. */
const WHEEL = 0.094;
/** How thick each tyre is: its radius seen across. */
export const TYRE: Record<Tyre, number> = {
  narrow: 0.0062,
  deep: 0.0062,
  city: 0.0112,
  gravel: 0.0128,
  knobby: 0.0142,
};
const CRANK = 0.042;

/** When a part is on the bike: from the step of this name on. "loose": only before Weld. "stand": it
 * holds a bike that has no wheels yet. "rush": on the bikes that are in a hurry. */
export type When =
  "loose" | "stand" | "rush" | "Weld" | "Decals" | "Wheels" | "Drivetrain" | "Assemble";

export type Part = {
  crowd: "tube" | "box" | "saddle" | "gear" | "arc" | `${Tyre} wheel`;
  when: When;
  /** "frame": it has the colour of the bike, or of bare metal. */
  role: Role | "frame" | "sticker";
  at: THREE.Matrix4;
  /** It turns around this point, `rate` times as far as `turned` of the bike. */
  spin?: { x: number; y: number; rate: number };
};

const UP = new THREE.Vector3(0, 1, 0);
const to3 = ([x, y]: At, z = 0): Spot => [x, y, z];
const mix = ([x, y]: At, [u, v]: At, share: number): At => [
  x + (u - x) * share,
  y + (v - y) * share,
];

/** The shape of each crowd of parts, with sides of length 1 where it gets stretched. */
export function partShapes(isSimple: boolean): Record<Part["crowd"], Shape> {
  const model = () => new Model(isSimple);
  /** A ring that is flat to the sides: a deep rim, or the light side of a tyre. */
  const band = (role: Role, radius: number, high: number, wide: number) =>
    model().loop(role, [0, radius, high, wide], [0, 0, 0]);
  const wheel = (kind: Tyre, shape = model()): Shape => {
    const tyre = TYRE[kind];
    const rim = WHEEL - 2 * tyre - 0.003;
    shape
      .ring("rubber", WHEEL - tyre, tyre, [0, 0, 0])
      .ring("steel", rim, 0.0048, [0, 0, 0])
      .rod("steel", [0, 0, -0.02], [0, 0, 0.02], 0.011);
    for (let spoke = 0; spoke < 4; spoke++) {
      const angle = (spoke * Math.PI) / 4 + 0.2;
      const [x, y] = [Math.cos(angle) * rim, Math.sin(angle) * rim];
      shape.rod("steel", [-x, -y, 0], [x, y, 0], 0.0019, 4);
    }
    return shape.done();
  };
  return {
    tube: model().rod("plain", [0, -0.5, 0], [0, 0.5, 0], 1, 8, 1, isSimple).done(),
    box: new Model(true).box("plain", [1, 1, 1], [0, -0.5, 0]).done(),
    // Wide at the back and narrow in front.
    saddle: model().rod("plain", [-0.5, 0, 0], [0.5, 0, 0], 0.5, 8, 0.2).done(),
    gear: model()
      .gear("plain", 1, isSimple ? 6 : 14, 1, [0, 0, 0], 0.14)
      .done(),
    arc: model().ring("plain", 1, 0.07, [0, 0, 0], 0.5).done(),
    "narrow wheel": wheel("narrow"),
    "deep wheel": wheel("deep", band("dark", WHEEL - 0.011, 0.026, 0.009)),
    "city wheel": wheel("city"),
    "gravel wheel": wheel("gravel", band("belt", WHEEL - 0.019, 0.011, 0.015)),
    "knobby wheel": wheel("knobby"),
  };
}

/** Collects the parts of one bike. `from` holds for all that is added after it. */
class Parts {
  readonly list: Part[] = [];
  private now: When = "Weld";

  from(when: When): this {
    this.now = when;
    return this;
  }

  add(crowd: Part["crowd"], role: Part["role"], at: THREE.Matrix4, spin?: Part["spin"]): this {
    this.list.push({ crowd, role, at, when: this.now, spin });
    return this;
  }

  /** A round bar from one point to another. `deep`: to the sides, if it is not round. */
  tube(
    role: Part["role"],
    from: Spot,
    to: Spot,
    radius: number,
    deep = radius,
    spin?: Part["spin"],
  ): this {
    const [one, other] = [new THREE.Vector3(...from), new THREE.Vector3(...to)];
    const way = other.clone().sub(one);
    const long = way.length();
    const at = new THREE.Matrix4().compose(
      one.add(other).multiplyScalar(0.5),
      new THREE.Quaternion().setFromUnitVectors(UP, way.normalize()),
      new THREE.Vector3(radius, long, deep),
    );
    return this.add("tube", role, at, spin);
  }

  /** Several bars, one after the other, which overlap a little where they bend. */
  line(role: Part["role"], points: Spot[], radius: number): this {
    for (let n = 1; n < points.length; n++) {
      const [from, to] = [points[n - 1], points[n]];
      const long = Math.hypot(to[0] - from[0], to[1] - from[1], to[2] - from[2]);
      const more = (0.4 * radius) / long;
      const at = (share: number) => from.map((far, axis) => far + (to[axis] - far) * share) as Spot;
      this.tube(role, at(n > 1 ? -more : 0), at(n < points.length - 1 ? 1 + more : 1), radius);
    }
    return this;
  }

  /** The same on the left and on the right. */
  pair(role: Part["role"], points: [At, number][], radius: number): this {
    for (const side of [-1, 1]) {
      this.line(
        role,
        points.map(([at, z]) => to3(at, side * z)),
        radius,
      );
    }
    return this;
  }

  /** `at` is its middle. `lean`: turned around the axis that goes to the front. */
  box(role: Part["role"], size: Spot, at: Spot, lean = 0, spin?: Part["spin"]): this {
    const place = placed(at, 0, 1, 0, lean).scale(new THREE.Vector3(...size));
    return this.add("box", role, place, spin);
  }

  /** A wheel with teeth, which faces the side. */
  gear(role: Role, radius: number, at: Spot, spin?: Part["spin"], thick = 0.005): this {
    const place = placed(at).scale(new THREE.Vector3(radius, radius, thick));
    return this.add("gear", role, place, spin);
  }
}

/** All parts of a bike of this build, from the empty stand to the flag. */
export function partsOf(build: Build): Part[] {
  const parts = new Parts();
  frame(parts, build);
  wheels(parts, build);
  drive(parts, build);
  finish(parts, build);
  extras(parts, build);
  return parts.list;
}

function frame(parts: Parts, build: Build): void {
  const { bb, seat, head, chin, rear, front, thick } = build;
  const main: At[][] = [[bb, seat], ...build.tubes];
  // Before Weld: tubes that don't touch yet.
  parts.from("loose");
  for (const tube of main) {
    const points = [...tube];
    const last = points.length - 1;
    points[0] = mix(tube[0], tube[1], tube.length > 2 ? 0.3 : 0.11);
    points[last] = mix(tube[last], tube[last - 1], tube.length > 2 ? 0.3 : 0.11);
    parts.line(
      "frame",
      points.map((point) => to3(point)),
      thick,
    );
  }
  parts.from("Weld");
  for (const [number, tube] of main.entries()) {
    parts.line(
      "frame",
      tube.map((point) => to3(point)),
      number === 1 ? thick * 1.18 : thick,
    );
  }
  parts
    .tube("frame", to3(mix(chin, head, -0.2)), to3(mix(chin, head, 1.15)), thick * 1.12)
    .tube("frame", to3(bb, -0.02), to3(bb, 0.02), thick * 1.25); // around the axle of the pedals
  const hub: At = [rear.x, rear.radius];
  const thin = thick * 0.6;
  parts
    .pair(
      "frame",
      [
        [hub, 0.022],
        [bb, 0.016],
      ],
      thin,
    )
    .pair(
      "frame",
      [
        [hub, 0.022],
        [build.stays, 0.01],
      ],
      thin,
    );
  const axle: At = [front.x, front.radius];
  if (build.suspension) {
    const crown = mix(chin, head, -0.3);
    const middle = mix(crown, axle, 0.46);
    parts
      .tube("frame", to3(crown, -0.026), to3(crown, 0.026), thick * 0.8)
      .pair(
        "steel",
        [
          [crown, 0.024],
          [middle, 0.025],
        ],
        0.0068,
      )
      .pair(
        "dark",
        [
          [middle, 0.025],
          [axle, 0.024],
        ],
        0.0115,
      );
  } else {
    // It leaves the frame straight and bends forward near the wheel.
    const bend = mix(chin, axle, 0.6);
    parts.pair(
      "frame",
      [
        [chin, 0.016],
        [[bend[0] - 0.005, bend[1]], 0.019],
        [axle, 0.02],
      ],
      thick * 0.66,
    );
  }
  if (build.hinge) {
    const [x, y] = build.hinge;
    parts.tube("dark", [x - 0.006, y - 0.004, 0], [x + 0.006, y + 0.004, 0], 0.019);
  }
  // The sticker goes around the middle of the longest stretch of the first tube.
  const [from, to] = longest(build.tubes[0]);
  const ends = [to3(mix(from, to, 0.34)), to3(mix(from, to, 0.66))] as const;
  parts.from("Decals").tube("sticker", ...ends, thick * 1.28);
}

function longest(points: At[]): [At, At] {
  const stretches = points.slice(1).map((to, n): [At, At] => [points[n], to]);
  const long = ([[x, y], [u, v]]: [At, At]) => Math.hypot(u - x, v - y);
  return stretches.reduce((best, one) => (long(one) > long(best) ? one : best));
}

function wheels(parts: Parts, build: Build): void {
  parts.from("Wheels");
  for (const { x, radius, tyre } of [build.rear, build.front]) {
    const size = radius / WHEEL;
    const at = new THREE.Matrix4().makeScale(size, size, Math.max(size, 0.85));
    parts.add(`${tyre} wheel`, "plain", at, { x, y: radius, rate: 1 / size });
  }
}

export const RING = { single: 0.024, hub: 0.024, road: 0.032, mountain: 0.025 };
export const COG = { single: 0.013, hub: 0.012, road: 0.022, mountain: 0.038 };

function drive(parts: Parts, build: Build): void {
  const { bb, rear, drive: kind, second } = build;
  const hub: At = [rear.x, rear.radius];
  const [ring, cog] = [RING[kind], COG[kind]];
  parts.from("Drivetrain");
  const chain = (from: At, high: number, to: At, far: number, z: number) => {
    for (const side of [-1, 1]) {
      const one = to3([from[0], from[1] + side * high], z);
      parts.tube("dark", one, to3([to[0], to[1] + side * far], z), 0.0028);
    }
  };
  /** The arms with the pedals, which turn. */
  const cranks = (axle: At) => {
    const spin = { x: axle[0], y: axle[1], rate: 0.4 };
    for (const side of [-1, 1]) {
      const end: Spot = [side * CRANK * 0.62, -side * CRANK * 0.78, side * 0.034];
      parts
        .tube("dark", [0, 0, side * 0.03], end, 0.006, 0.006, spin)
        .box("rubber", [0.032, 0.01, 0.026], [end[0], end[1], side * 0.05], 0, spin);
    }
    parts.gear("steel", ring, [0, 0, 0.024], spin);
  };
  chain(bb, ring * 0.92, hub, cog * 0.92, 0.024);
  cranks(bb);
  parts.gear("steel", cog, to3(hub, 0.022), undefined, kind === "single" ? 0.006 : 0.01);
  if (kind === "hub") {
    // The gears are inside a thick hub.
    parts.tube("steel", to3(hub, -0.024), to3(hub, 0.017), 0.024);
  }
  if (kind === "road" || kind === "mountain") {
    const low: At = [hub[0] + 0.01, hub[1] - cog - (kind === "road" ? 0.016 : 0.02)];
    parts.tube("dark", to3(hub, 0.03), to3(low, 0.028), 0.0055).gear("dark", 0.01, to3(low, 0.028));
  }
  if (build.guard) {
    // Over the upper half of the chain and in front of the wheel that pulls it.
    parts
      .tube(
        "dark",
        to3([hub[0], hub[1] + cog], 0.03),
        to3([bb[0], bb[1] + ring], 0.03),
        0.009,
        0.004,
      )
      .tube("dark", to3(bb, 0.028), to3(bb, 0.033), ring + 0.004);
  }
  if (second) {
    cranks(second.bb);
    // A chain on the other side, so that both pedal together.
    chain(bb, 0.024, second.bb, 0.024, -0.026);
    for (const axle of [bb, second.bb]) parts.gear("steel", 0.026, to3(axle, -0.026));
  }
  if (build.battery) {
    // A tube that is thicker than the others, with the light that shows how full it is.
    const [from, to] = build.battery;
    const thick = build.thick * 1.6;
    const lean = Math.atan2(to[1] - from[1], to[0] - from[0]);
    const middle = to3(mix(from, to, 0.5));
    parts
      .tube("dark", to3(from), to3(to), thick)
      .box("shirt", [0.026, 0.006, thick * 2.08], middle, lean)
      .box("dark", [0.062, 0.05, 0.046], [bb[0] + 0.006, bb[1] + 0.002, 0], 0.35)
      .tube("dark", to3(bb, -0.027), to3(bb, 0.027), 0.031)
      .tube("steel", to3(bb, -0.029), to3(bb, 0.029), 0.012);
  }
}

export const SADDLES = {
  comfort: [0.07, 0.026, 0.052],
  sport: [0.082, 0.017, 0.038],
  small: [0.056, 0.02, 0.034],
} as const;

/** Half of each handlebar, from the middle outwards, and where the hand is. A dropped one is all grip.
 * Upright: wide and swept back, to sit up straight. */
// biome-ignore format: a table of points
const BARS: Record<Build["bars"]["kind"], { role: Role; line: Spot[]; grip?: [Spot, Spot] }> = {
  flat: { role: "dark", line: [[0, 0, 0], [-0.004, 0, 1]], grip: [[-0.003, 0, 0.68], [-0.004, 0, 1.05]] },
  riser: { role: "dark", line: [[0, 0, 0], [0, 0, 0.3], [-0.008, 0.02, 0.65], [-0.01, 0.022, 1]], grip: [[-0.01, 0.022, 0.68], [-0.01, 0.022, 1.05]] },
  upright: { role: "steel", line: [[0, 0, 0], [0.002, 0.004, 0.55], [-0.02, 0.006, 0.95], [-0.048, 0.002, 1]], grip: [[-0.03, 0.004, 0.98], [-0.056, 0.001, 1.02]] },
  drop: { role: "rubber", line: [[0, 0, 0], [0, 0, 1], [0.022, -0.002, 1.02], [0.031, -0.016, 1.08], [0.024, -0.034, 1.14], [0, -0.038, 1.18]] },
  flared: { role: "rubber", line: [[0, 0, 0], [0, 0, 1], [0.022, -0.002, 1.02], [0.031, -0.016, 1.32], [0.024, -0.034, 1.39], [0, -0.038, 1.44]] },
  high: { role: "steel", line: [[0, 0, 0], [0, 0.008, 0.3], [-0.014, 0.068, 0.55], [-0.016, 0.074, 1]], grip: [[-0.016, 0.074, 0.66], [-0.016, 0.074, 1.06]] },
};

/** Saddle and handlebar, with the posts that hold them. */
function finish(parts: Parts, build: Build): void {
  const { seat, head, bars, second } = build;
  parts.from("Assemble");
  const saddle = (at: At, top: At) => {
    const [long, high, wide] = SADDLES[build.saddle.kind];
    parts.tube("steel", to3(top), to3([at[0] + 0.004, at[1] - 0.006]), 0.0082);
    const place = placed(to3(at)).scale(new THREE.Vector3(long, high, wide));
    parts.add("saddle", "rubber", place);
  };
  saddle(build.saddle.at, seat);
  if (second) {
    const [x, y] = second.saddle;
    saddle(second.saddle, second.seat);
    // The one behind holds on to bars below the saddle of the one in front.
    parts
      .tube("dark", to3([x + 0.012, y - 0.04]), to3(second.bars), 0.0075)
      .tube("dark", to3(second.bars, -0.05), to3(second.bars, 0.05), 0.007);
    for (const side of [-1, 1]) {
      parts.tube("rubber", to3(second.bars, side * 0.03), to3(second.bars, side * 0.056), 0.01);
    }
  }
  const [x, y] = bars.at;
  if (build.stem) parts.tube("dark", to3(build.stem), to3(bars.at), 0.0092);
  else parts.line("dark", [to3(head), to3([x - 0.006, y - 0.006]), to3(bars.at)], 0.0092);
  /** A point of the handlebar: from its middle, and to the side as a share of its width. */
  const on = ([dx, dy, share]: Spot, side: number): Spot => [
    x + dx,
    y + dy,
    side * share * bars.wide,
  ];
  const { role, line, grip } = BARS[bars.kind];
  for (const side of [-1, 1]) {
    parts.line(
      role,
      line.map((point) => on(point, side)),
      0.0075,
    );
    if (grip) parts.tube("rubber", on(grip[0], side), on(grip[1], side), 0.0105);
  }
  // A bar across, as a BMX has it.
  if (bars.kind === "high") {
    parts.tube("steel", on([-0.01, 0.048, 0.47], -1), on([-0.01, 0.048, 0.47], 1), 0.0058);
  }
}

function extras(parts: Parts, build: Build): void {
  const { rear, front, box, bb } = build;
  parts.from("Assemble");
  if (build.mudguards) {
    for (const [{ x, radius }, from] of [
      [rear, 0.12],
      [front, 0.5],
    ] as const) {
      const far = radius + 0.011;
      const size = new THREE.Vector3(far, far, far * 2.3);
      parts.add("arc", "frame", placed([x, radius, 0], 0, 1, 0, from).scale(size));
    }
  }
  if (build.rack) {
    const y = 2 * rear.radius + 0.022;
    const [from, to] = [rear.x - 0.05, rear.x + 0.058];
    parts
      .pair(
        "dark",
        [
          [[from, y], 0.024],
          [[to, y], 0.024],
          [build.stays, 0.012],
        ],
        0.0048,
      )
      .pair(
        "dark",
        [
          [[rear.x, rear.radius], 0.024],
          [[rear.x - 0.012, y], 0.024],
        ],
        0.0048,
      );
    for (const x of [from, rear.x, to]) {
      parts.tube("dark", [x, y, -0.026], [x, y, 0.026], 0.0045);
    }
  }
  if (box) {
    const { from, to, floor, high } = box;
    const [long, middle] = [to - from, (from + to) / 2];
    parts.box("wood", [long, 0.012, 0.11], [middle, floor + 0.006, 0]);
    for (const side of [-1, 1]) {
      parts
        .box("wood", [long, high, 0.009], [middle, floor + high / 2, side * 0.052])
        .box("wood", [0.009, high, 0.11], [middle + (side * long) / 2, floor + high / 2, 0])
        .tube("dark", [from, floor + high, side * 0.053], [to, floor + high, side * 0.053], 0.0062)
        .tube(
          "dark",
          [middle + (side * long) / 2, floor + high, -0.055],
          [middle + (side * long) / 2, floor + high, 0.055],
          0.0062,
        );
    }
  }
  if (build.pegs) {
    for (const { x, radius } of [rear, front]) {
      parts.tube("steel", [x, radius, -0.056], [x, radius, 0.056], 0.0085);
    }
  }
  // What holds a bike that has no wheels yet, and the flag of one that is in a hurry.
  const under = build.second ? (bb[0] + build.second.bb[0]) / 2 : bb[0];
  parts
    .from("stand")
    .tube("dark", [under, 0, 0], [under, 0.014, 0], 0.058)
    .tube("dark", [under, 0, 0], [under, bb[1] - 0.012, 0], 0.009);
  const back = rear.x;
  parts
    .from("rush")
    .tube("dark", [back - 0.012, 0.09, -0.02], [back - 0.042, 0.42, -0.02], 0.005)
    .box("shirt", [0.13, 0.075, 0.008], [back - 0.105, 0.378, -0.02], 0.1);
}
