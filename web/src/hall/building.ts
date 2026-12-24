// The building, from the squares of the map: the floor with its names, walls that sink when they
// would hide the inside, benches for whoever is free, and what stands outside.

import * as THREE from "three";
import { mergeGeometries } from "three/examples/jsm/utils/BufferGeometryUtils.js";
import type { Factory } from "../simulator.ts";
import { FLOOR } from "./colours.ts";
import { type Materials, Model, type Shape, type Spot, solidThing } from "./shapes.ts";

export const WALL = 0.8; // height
const LOW = 0.12; // the part that never sinks
const DOOR = 0.92; // width

export type Bounds = { left: number; right: number; back: number; front: number };
/** The inside of the walls. In front there is room for the workers who are free. */
export const boundsOf = ({ squares }: Factory): Bounds => ({
  left: 0.72,
  right: squares[0].length - 0.72,
  back: 0.7,
  front: squares.length - 0.28,
});

/** The middle of the square with this sign. */
export function middleOf({ squares }: Factory, sign: string): [x: number, z: number] {
  const row = squares.findIndex((signs) => signs.includes(sign));
  return [squares[row].indexOf(sign) + 0.5, row + 0.5];
}

type Rectangle = [x: number, z: number, wide: number, deep: number];
type Name = { mesh: THREE.Mesh; middle: number }; // middle of its aisle
type Wall = { tall: THREE.Group; outside: THREE.Vector3; up: number };

export class Building {
  readonly group = new THREE.Group();
  private readonly walls: Wall[] = [];
  private readonly names: Name[];
  private readonly hands: THREE.Group[] = []; // of the clock

  constructor(factory: Factory, materials: Materials) {
    const inside = boundsOf(factory);
    this.group.add(
      ...floorOf(factory, inside),
      solidThing(benches(inside), materials),
      solidThing(outside(factory, inside), materials),
    );
    this.buildWalls(factory, inside, materials);
    this.names = namesOf(factory);
    this.group.add(...this.names.map(({ mesh }) => mesh));
  }

  /** Walls between the camera and the inside sink, and names turn so that they can be read. `way`:
   * from the hall to the camera. Says if a wall is still on its way. */
  look(way: THREE.Vector3, seconds: number): boolean {
    let isMoving = false;
    for (const wall of this.walls) {
      const wanted = wall.outside.dot(way) > -0.12 * way.length() ? 0 : 1;
      if (wall.up === wanted) continue;
      isMoving = true;
      const step = Math.min(3 * seconds, Math.abs(wanted - wall.up));
      wall.up += wanted > wall.up ? step : -step;
      wall.tall.visible = wall.up > 0;
      wall.tall.scale.y = Math.max(wall.up, 0.001);
    }
    // On the far side of the aisle, where the machines in front of it don't hide them.
    const side = way.z < 0 ? -1 : 1;
    for (const { mesh, middle } of this.names) {
      mesh.rotation.y = side === 1 ? 0 : Math.PI;
      mesh.position.z = middle - 0.24 * side;
    }
    return isMoving;
  }

  /** The clock on the wall. */
  tell(minuteOfDay: number): void {
    const [hour, minute] = this.hands;
    hour.rotation.z = (-minuteOfDay / 720) * Math.PI * 2;
    minute.rotation.z = (-minuteOfDay / 60) * Math.PI * 2;
  }

  /** On each side a low wall that stays, and a tall one that sinks. */
  private buildWalls(factory: Factory, inside: Bounds, materials: Materials): void {
    const { left, right, back, front } = inside;
    const [wide, deep] = [right - left, front - back];
    const [x, z] = [(left + right) / 2, (back + front) / 2];
    // Along the left wall one walks from the front to the back.
    const doors = ["IN", "OUT"].map((sign) => front - middleOf(factory, sign)[1]);
    const sides: [length: number, at: Spot, turn: number, doors: number[]][] = [
      [wide, [x, 0, back], 0, []],
      [wide, [x, 0, front], Math.PI, []],
      [deep, [left, 0, z], Math.PI / 2, doors],
      [deep, [right, 0, z], -Math.PI / 2, []],
    ];
    for (const [length, at, turn, gaps] of sides) {
      const { low, tall } = wall(length, gaps);
      const side = new THREE.Group();
      const tallPart = solidThing(tall, materials);
      side.add(solidThing(low, materials), tallPart);
      side.position.set(...at);
      side.rotation.y = turn;
      if (turn === 0) tallPart.add(this.clock(materials));
      const outside = new THREE.Vector3(0, 0, -1).applyEuler(side.rotation);
      this.walls.push({ tall: tallPart, outside, up: 1 });
      this.group.add(side);
    }
  }

  private clock(materials: Materials): THREE.Group {
    const face = new Model()
      .disc("dark", 0.235, 0.04, [0, 0, 0], "z", 40)
      .disc("shell", 0.21, 0.046, [0, 0, 0.002], "z", 40);
    for (let hour = 0; hour < 12; hour++) {
      const angle = (hour / 12) * Math.PI * 2;
      const at: Spot = [Math.cos(angle) * 0.175, Math.sin(angle) * 0.175 - 0.006, 0.026];
      face.box("dark", [hour % 3 === 0 ? 0.045 : 0.025, 0.012, 0.004], at, [0, 0, angle]);
    }
    const clock = solidThing(face.done(), materials);
    for (const [long, thick] of [
      [0.1, 0.022],
      [0.16, 0.014],
    ]) {
      const hand = new Model().box("dark", [thick, long, 0.006], [0, -0.015, 0.03]);
      this.hands.push(solidThing(hand.done(), materials));
    }
    clock.add(...this.hands);
    clock.position.set(0, 0.54, 0.05);
    return clock;
  }
}

/** Flat things of one colour, joined into one. */
function painted(colour: string, high: number, pieces: Rectangle[]): THREE.Mesh {
  const shapes = pieces.map(([x, z, wide, deep]) =>
    new THREE.PlaneGeometry(wide, deep).rotateX(-Math.PI / 2).translate(x, high, z),
  );
  const material = new THREE.MeshStandardMaterial({ color: colour, roughness: 0.85 });
  const mesh = new THREE.Mesh(mergeGeometries(shapes), material);
  mesh.receiveShadow = true;
  return mesh;
}

/** The hall, the aisles in it and a line around them. */
function floorOf({ squares }: Factory, { left, right, back, front }: Bounds): THREE.Mesh[] {
  const aisles: Rectangle[] = [];
  const lines: Rectangle[] = [];
  const isOpen = (sign: string | undefined) => sign === "." || sign === "IN" || sign === "OUT";
  squares.forEach((signs, row) => {
    signs.forEach((sign, column) => {
      if (sign !== ".") return;
      const [x, z] = [column + 0.5, row + 0.5];
      aisles.push([x, z, 1, 1]);
      if (!isOpen(signs[column + 1])) lines.push([x + 0.5, z, 0.026, 1.026]);
      if (!isOpen(signs[column - 1])) lines.push([x - 0.5, z, 0.026, 1.026]);
      if (!isOpen(squares[row + 1]?.[column])) lines.push([x, z + 0.5, 1.026, 0.026]);
      if (!isOpen(squares[row - 1]?.[column])) lines.push([x, z - 0.5, 1.026, 0.026]);
    });
  });
  const hall: Rectangle = [(left + right) / 2, (back + front) / 2, right - left, front - back];
  return [
    painted(FLOOR.hall, 0.002, [hall]),
    painted(FLOOR.aisle, 0.004, aisles),
    painted(FLOOR.line, 0.006, lines),
  ];
}

/** The name of each step, in the aisle where most of its machines are, and of both doors. */
function namesOf(factory: Factory): Name[] {
  const { squares, areas, machines, numbers } = factory;
  const names = areas.map(({ sign, step }, number) => {
    const own = machines.filter((_, machine) => numbers.machine_steps[machine] === number);
    const aisles = new Map<number, number[]>(); // row: where its machines and its area are
    for (const { sign: one } of [...own, { sign }]) {
      const [x, z] = middleOf(factory, one);
      const isBelow = squares[Math.floor(z) + 1]?.[Math.floor(x)] === ".";
      const row = isBelow ? z + 1 : z - 1;
      aisles.set(row, [...(aisles.get(row) ?? []), x]);
    }
    const [row, xs] = [...aisles].sort(([, some], [, others]) => others.length - some.length)[0];
    const x = xs.reduce((sum, one) => sum + one, 0) / xs.length;
    return written(`${number + 1} ${step}`, x, row);
  });
  for (const [sign, text] of [
    ["IN", "In"],
    ["OUT", "Out"],
  ]) {
    const [x, z] = middleOf(factory, sign);
    names.push(written(text, x + 0.85, z));
  }
  return names;
}

/** Letters painted on the floor. */
function written(text: string, x: number, middle: number): Name {
  const canvas = document.createElement("canvas");
  const pen = canvas.getContext("2d") as CanvasRenderingContext2D;
  const size = 160; // pixels: sharp also from near
  const font = `600 ${size}px "Avenir Next", "Segoe UI", system-ui, sans-serif`;
  pen.font = font;
  canvas.width = Math.ceil(pen.measureText(text).width) + 20;
  canvas.height = size * 1.3;
  pen.font = font; // a new size of the canvas forgets it
  pen.fillStyle = FLOOR.text;
  pen.textBaseline = "middle";
  pen.fillText(text, 10, canvas.height / 2);
  const map = new THREE.CanvasTexture(canvas);
  map.colorSpace = THREE.SRGBColorSpace;
  map.anisotropy = 16; // sharp when seen from the side
  const high = 0.4;
  const mesh = new THREE.Mesh(
    new THREE.PlaneGeometry((canvas.width / canvas.height) * high, high).rotateX(-Math.PI / 2),
    new THREE.MeshStandardMaterial({ map, transparent: true, roughness: 0.9, depthWrite: false }),
  );
  mesh.position.set(x, 0.008, middle);
  mesh.receiveShadow = true;
  mesh.renderOrder = 1;
  return { mesh, middle };
}

/** Benches and plants in front, where the free workers are. */
function benches({ left, right, front }: Bounds): Shape {
  const model = new Model();
  const z = front - 0.13;
  for (let x = left + 1.2; x < right - 0.8; x += 2.4) {
    model
      .box("wood", [0.8, 0.025, 0.15], [x, 0.11, z])
      .box("dark", [0.03, 0.11, 0.12], [x - 0.32, 0, z])
      .box("dark", [0.03, 0.11, 0.12], [x + 0.32, 0, z]);
    const pot = x + 1.2;
    if (pot > right - 0.5) continue;
    model
      .rod("shell", [pot, 0, z], [pot, 0.13, z], 0.065, 16, 0.085)
      .ball("leaf", 0.1, [pot, 0.24, z], [1, 1.1, 1])
      .ball("leaf", 0.07, [pot + 0.05, 0.33, z + 0.02], [1, 1.1, 1])
      .ball("leaf", 0.065, [pot - 0.05, 0.31, z - 0.02], [1, 1.1, 1]);
  }
  return model.done();
}

/** The ground that carries the hall, new tubes beside the door where they come in, and trees. */
function outside(factory: Factory, { left, right, back, front }: Bounds): Shape {
  const [wide, deep] = [right - left + 0.5, front - back + 0.5];
  const model = new Model().box(
    "slab",
    [wide, 0.1, deep],
    [(left + right) / 2, -0.1, (back + front) / 2],
  );
  const [, door] = middleOf(factory, "IN");
  for (const [z, layers] of [
    [door - 1.05, 4],
    [door - 1.68, 3],
  ]) {
    const x = left - 0.85;
    for (const side of [-0.3, 0, 0.3]) model.box("wood", [0.08, 0.06, 0.5], [x + side, -0.1, z]);
    for (let layer = 0; layer < layers; layer++) {
      for (let n = 0; n < 7 - layer; n++) {
        const [high, across] = [-0.01 + layer * 0.052, z - 0.18 + n * 0.06 + layer * 0.03];
        model.rod("steel", [x - 0.5, high, across], [x + 0.5, high, across], 0.029, 10);
      }
    }
  }
  for (const [x, z, size] of [
    [left + 0.5, front + 0.85, 1.05],
    [left + 1.4, front + 1.25, 0.8],
    [left + 7.5, front + 0.8, 0.8],
    [left + 8.3, front + 1.2, 1.1],
    [right + 0.95, front - 1.4, 1],
    [right + 1.3, front - 2.3, 0.75],
  ]) {
    model.rod("wood", [x, -0.1, z], [x, 0.2, z], 0.028 * size, 8, 0.02 * size);
    for (const [dx, y, dz, radius] of [
      [0, 0.42, 0, 0.17],
      [0.09, 0.54, 0.04, 0.13],
      [-0.08, 0.56, -0.03, 0.125],
      [0.01, 0.67, 0, 0.1],
    ]) {
      const at: Spot = [x + dx * size, y * size - 0.1, z + dz * size];
      model.ball("leaf", radius * size, at);
    }
  }
  return model.done();
}

/** A wall along x, seen from the inside. `doors`: the middle of each, from its left end. */
function wall(length: number, doors: number[]): { low: Shape; tall: Shape } {
  const [low, tall] = [new Model(), new Model()];
  const place = (along: number) => along - length / 2;
  const ends = [
    0,
    ...doors.sort((one, other) => one - other).flatMap((d) => [d - DOOR / 2, d + DOOR / 2]),
    length,
  ];
  for (let piece = 0; piece < ends.length; piece += 2) {
    const [start, end] = [ends[piece], ends[piece + 1]];
    const [middle, wide] = [place((start + end) / 2), end - start];
    low.box("accent", [wide, LOW, 0.07], [middle, 0, 0]);
    tall
      .box("wall", [wide, 0.18, 0.055], [middle, LOW, 0])
      .box("wall", [wide, 0.12, 0.055], [middle, WALL - 0.12, 0]);
    // A window between two posts, as often as there is room.
    const windows = Math.max(1, Math.round(wide / 1.15));
    for (let post = 0; post <= windows; post++) {
      const x = place(start + (wide * post) / windows);
      const inward = post === 0 ? 0.03 : post === windows ? -0.03 : 0;
      tall.box("wall", [0.07, WALL - LOW, 0.06], [x + inward, LOW, 0]);
      if (post === windows) continue;
      const centre = x + wide / windows / 2;
      tall
        .box("glass", [wide / windows - 0.06, WALL - 0.4, 0.008], [centre, 0.29, 0])
        .box("wall", [0.018, WALL - 0.4, 0.02], [centre, 0.29, 0]);
    }
  }
  for (const door of doors) {
    const x = place(door);
    tall.box("accent", [DOOR + 0.06, 0.05, 0.08], [x, WALL - 0.05, 0]);
    for (const side of [-1, 1]) {
      tall.box("accent", [0.05, WALL - LOW, 0.08], [x + side * (DOOR / 2 + 0.005), LOW, 0]);
    }
  }
  return { low: low.done(), tall: tall.done() };
}

/** Where finished bikes stand outside: a ground for them, in front of the door. */
export function yard(factory: Factory): { ground: THREE.Mesh; corner: Spot } {
  const { left } = boundsOf(factory);
  const [, door] = middleOf(factory, "OUT");
  const ground = painted(FLOOR.hall, -0.096, [[left - 2.02, door + 0.05, 3.3, 5]]);
  return { ground, corner: [left - 0.68, -0.094, door + 2.38] };
}
