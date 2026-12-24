// The building, from the squares of the map: floor, walls that sink when they would hide the inside,
// names on the floor, and the yard where finished bikes stand.

import * as THREE from "three";
import { mergeGeometries } from "three/examples/jsm/utils/BufferGeometryUtils.js";
import { exitSpot } from "../../../web/src/carts.ts";
import type { Factory } from "../../../web/src/simulator.ts";
import type { Look } from "./looks.ts";
import { type Kind, Model, type Shape, type Spot } from "./shapes.ts";

export const WALL = 0.92; // height
const LOW = 0.12;

export type Bounds = { left: number; right: number; back: number; front: number };
/** The inside of the walls. In front there is room for the workers who are free. */
export const boundsOf = ({ squares }: Factory): Bounds => ({
  left: 0.72,
  right: squares[0].length - 0.72,
  back: 0.66,
  front: squares.length - 0.2,
});

export function squareOf({ squares }: Factory, sign: string): [x: number, z: number] {
  const row = squares.findIndex((signs) => signs.includes(sign));
  return [squares[row].indexOf(sign) + 0.5, row + 0.5];
}

export class Hall {
  readonly group = new THREE.Group();
  private readonly walls: { tall: THREE.Group; outside: THREE.Vector3; up: number }[] = [];
  private readonly hands: THREE.Group[] = [];

  constructor(factory: Factory, look: Look, materials: Record<Kind, THREE.Material>) {
    const { squares } = factory;
    const inside = boundsOf(factory);
    const [wide, deep] = [inside.right - inside.left, inside.front - inside.back];
    const middle: Spot = [(inside.left + inside.right) / 2, 0, (inside.back + inside.front) / 2];

    const { floor } = look;
    /** Flat things of one colour, joined into one. */
    const paint = (
      colour: string,
      at: number,
      ...pieces: [x: number, z: number, wide: number, deep: number][]
    ) => {
      const shapes = pieces.map(([x, z, w, d]) =>
        new THREE.PlaneGeometry(w, d).rotateX(-Math.PI / 2).translate(x, at, z),
      );
      const material = new THREE.MeshStandardMaterial({ color: colour, roughness: 0.85 });
      const mesh = new THREE.Mesh(mergeGeometries(shapes), material);
      mesh.receiveShadow = true;
      this.group.add(mesh);
    };
    const aisles: [number, number, number, number][] = [];
    const lines: [number, number, number, number][] = [];
    const isAisle = (row: number, column: number) => squares[row]?.[column] === ".";
    squares.forEach((signs, row) => {
      signs.forEach((sign, column) => {
        if (sign !== ".") return;
        aisles.push([column + 0.5, row + 0.5, 1, 1]);
        for (const [down, right] of [
          [1, 0],
          [-1, 0],
          [0, 1],
          [0, -1],
        ]) {
          const other = squares[row + down]?.[column + right];
          if (isAisle(row + down, column + right) || other === "IN" || other === "OUT") continue;
          const [x, z] = [column + 0.5 + right * 0.5, row + 0.5 + down * 0.5];
          lines.push(right ? [x, z, 0.026, 1.026] : [x, z, 1.026, 0.026]);
        }
      });
    });
    paint(floor.hall, 0.002, [middle[0], middle[2], wide, deep]);
    paint(floor.aisle, 0.004, ...aisles);
    paint(floor.line, 0.006, ...lines);

    // The slab below the hall.
    const slab = new Model({ ...look, colours: { ...look.colours, soft: floor.slab } });
    slab.box("soft", [wide + 0.5, 0.1, deep + 0.5], [middle[0], -0.1, middle[2]]);
    this.group.add(this.meshOf(slab.done(), materials));
    // Outside: the yard for finished bikes, and new tubes beside the door where they come in.
    const [, out] = squareOf(factory, "OUT");
    paint(floor.hall, -0.096, [inside.left - 2.02, out + 0.05, 3.3, 5]);
    const [, into] = squareOf(factory, "IN");
    const tubes = new Model(look);
    for (const [pallet, layers] of [
      [0, 4],
      [1, 3],
    ]) {
      const [x, z] = [inside.left - 0.85, into - 0.25 + pallet * 0.62];
      for (const side of [-0.3, 0, 0.3]) tubes.box("wood", [0.08, 0.06, 0.5], [x + side, -0.1, z]);
      for (let layer = 0; layer < layers; layer++) {
        for (let n = 0; n < 7 - layer; n++) {
          const [high, across] = [-0.01 + layer * 0.052, z - 0.18 + n * 0.06 + layer * 0.03];
          tubes.rod("steel", [x - 0.5, high, across], [x + 0.5, high, across], 0.029, 10);
        }
      }
    }
    this.group.add(this.meshOf(tubes.done(), materials));
    const trees = new Model(look);
    for (const [x, z, size] of [
      [0.5, 0.95, 1.05],
      [1.35, 1.35, 0.8],
      [4.1, 0.95, 0.9],
      [7.5, 0.85, 0.8],
      [8.3, 1.2, 1.1],
      [14.5, -1.1, 1],
      [14.9, -2.0, 0.75],
    ]) {
      tree(trees, [inside.left + x, -0.1, inside.front + z], size);
    }
    this.group.add(this.meshOf(trees.done(), materials));

    // Four walls. On each side a low one that stays, and a tall one that sinks.
    const doors = ["IN", "OUT"].map((sign) => squareOf(factory, sign)[1] - inside.back);
    for (const [length, at, turn, gaps] of [
      [wide, [middle[0], 0, inside.back], 0, []],
      [wide, [middle[0], 0, inside.front], Math.PI, []],
      // Turned to the right, so along the wall one walks from the front to the back.
      [deep, [inside.left, 0, middle[2]], Math.PI / 2, doors.map((z) => deep - z)],
      [deep, [inside.right, 0, middle[2]], -Math.PI / 2, []],
    ] as [number, Spot, number, number[]][]) {
      const side = new THREE.Group();
      const { low, tall } = wall(look, length, gaps);
      const tallPart = this.meshOf(tall, materials);
      side.add(this.meshOf(low, materials), tallPart);
      side.position.set(...at);
      side.rotation.y = turn;
      const outside = new THREE.Vector3(0, 0, -1).applyEuler(side.rotation);
      this.walls.push({ tall: tallPart, outside, up: 1 });
      this.group.add(side);
      if (turn === 0) tallPart.add(this.clockFor(look, materials));
    }

    for (const { text, at } of namesOf(factory)) {
      this.group.add(written(text, 0.35, at, floor.text));
    }
    for (const sign of ["IN", "OUT"]) {
      const [x, z] = squareOf(factory, sign);
      const at: Spot = [x + 0.95, 0.008, z];
      this.group.add(written(sign === "IN" ? "In" : "Out", 0.35, at, floor.text));
    }
  }

  /** Walls between the camera and the inside sink. */
  look(from: THREE.Vector3, at: THREE.Vector3, seconds: number): void {
    const way = from.clone().sub(at).setY(0).normalize();
    for (const wall of this.walls) {
      const wanted = wall.outside.dot(way) > -0.12 ? 0 : 1;
      wall.up += (wanted - wall.up) * Math.min(seconds * 7, 1);
      wall.tall.visible = wall.up > 0.02;
      wall.tall.scale.y = Math.max(wall.up, 0.02);
    }
  }

  /** The clock on the wall. */
  tell(minuteOfDay: number, opens: number): void {
    const minutes = minuteOfDay + opens;
    const [hour, minute] = this.hands;
    hour.rotation.z = (-minutes / 720) * Math.PI * 2;
    minute.rotation.z = (-minutes / 60) * Math.PI * 2;
  }

  private clockFor(look: Look, materials: Record<Kind, THREE.Material>): THREE.Group {
    const clock = new THREE.Group();
    const face = new Model(look)
      .disc("dark", 0.235, 0.04, [0, 0, 0], "z", 40)
      .disc("shell", 0.21, 0.046, [0, 0, 0.002], "z", 40);
    for (let hour = 0; hour < 12; hour++) {
      const angle = (hour / 12) * Math.PI * 2;
      const at: Spot = [Math.cos(angle) * 0.175, Math.sin(angle) * 0.175 - 0.006, 0.026];
      face.box("dark", [hour % 3 === 0 ? 0.045 : 0.025, 0.012, 0.004], at, [0, 0, angle]);
    }
    clock.add(this.meshOf(face.done(), materials));
    for (const [long, thick] of [
      [0.1, 0.022],
      [0.16, 0.014],
    ]) {
      const hand = this.meshOf(
        new Model(look).box("dark", [thick, long, 0.006], [0, -0.015, 0.03]).done(),
        materials,
      );
      this.hands.push(hand);
      clock.add(hand);
    }
    clock.position.set(0, 0.62, 0.05);
    return clock;
  }

  private meshOf(shape: Shape, materials: Record<Kind, THREE.Material>): THREE.Group {
    const group = new THREE.Group();
    for (const kind of Object.keys(shape) as Kind[]) {
      const mesh = new THREE.Mesh(shape[kind], materials[kind]);
      mesh.castShadow = kind === "solid";
      mesh.receiveShadow = kind === "solid";
      group.add(mesh);
    }
    return group;
  }
}

function tree(model: Model, [x, y, z]: Spot, size: number): void {
  model.rod("wood", [x, y, z], [x, y + 0.3 * size, z], 0.028 * size, 8, 0.02 * size);
  for (const [dx, dy, dz, r] of [
    [0, 0.42, 0, 0.17],
    [0.09, 0.54, 0.04, 0.13],
    [-0.08, 0.56, -0.03, 0.125],
    [0.01, 0.67, 0, 0.1],
  ]) {
    model.ball("leaf", r * size, [x + dx * size, y + dy * size, z + dz * size], [1, 1, 1], 14);
  }
}

/** A wall along x, seen from the inside. `gaps`: the middles of its doors, from its left end. */
function wall(look: Look, length: number, gaps: number[]): { low: Shape; tall: Shape } {
  const coloured = {
    ...look,
    colours: { ...look.colours, soft: look.wall.inside, accent: look.wall.low },
  };
  const [low, tall] = [new Model(coloured), new Model(coloured)];
  const DOOR = 0.92;
  const x = (along: number) => along - length / 2;
  let from = 0;
  const pieces: [number, number][] = [];
  for (const gap of [...gaps].sort((one, other) => one - other)) {
    pieces.push([from, gap - DOOR / 2]);
    from = gap + DOOR / 2;
  }
  pieces.push([from, length]);
  for (const [start, end] of pieces) {
    const [middle, wide] = [x((start + end) / 2), end - start];
    low.box("accent", [wide, LOW, 0.07], [middle, 0, 0]);
    tall.box("soft", [wide, 0.2, 0.055], [middle, LOW, 0]);
    tall.box("soft", [wide, 0.16, 0.055], [middle, WALL - 0.16, 0]);
    const bays = Math.max(1, Math.round(wide / 1.15));
    for (let bay = 0; bay <= bays; bay++) {
      const at = x(start + (wide * bay) / bays);
      const inward = bay === 0 ? 0.03 : bay === bays ? -0.03 : 0;
      tall.box("soft", [0.075, WALL - LOW, 0.06], [at + inward, LOW, 0]);
      if (bay === bays) continue;
      const centre = at + wide / bays / 2;
      tall.box("glass", [wide / bays - 0.06, WALL - 0.45, 0.008], [centre, 0.3, 0]);
      tall.box("soft", [0.018, WALL - 0.45, 0.02], [centre, 0.3, 0]);
      tall.box("soft", [wide / bays - 0.06, 0.018, 0.02], [centre, 0.53, 0]);
    }
  }
  for (const gap of gaps) {
    tall.box("soft", [DOOR, WALL - 0.74, 0.055], [x(gap), 0.74, 0]);
    tall.box("accent", [DOOR + 0.06, 0.05, 0.08], [x(gap), 0.72, 0]);
    for (const side of [-1, 1]) {
      tall.box("accent", [0.05, 0.74 - LOW, 0.08], [x(gap) + side * (DOOR / 2 + 0.005), LOW, 0]);
    }
  }
  return { low: low.done(), tall: tall.done() };
}

/** The name of each step, in the aisle where most of its machines are. */
function namesOf(factory: Factory): { text: string; at: Spot }[] {
  return factory.areas.map(({ sign, step }, number) => {
    const signs = factory.machines
      .filter((_, machine) => factory.numbers.machine_steps[machine] === number)
      .map((machine) => machine.sign);
    const aisles = new Map<number, number[]>(); // row: the columns
    for (const one of [sign, ...signs]) {
      const [, y] = exitSpot(factory, one);
      const row = Math.floor(y);
      aisles.set(row, [...(aisles.get(row) ?? []), squareOf(factory, one)[0]]);
    }
    const [row, xs] = [...aisles].sort((one, other) => other[1].length - one[1].length)[0];
    const x = xs.reduce((sum, value) => sum + value, 0) / xs.length;
    return { text: `${number + 1} ${step}`, at: [x, 0.008, row + 0.27] };
  });
}

/** Letters painted on the floor. */
export function written(text: string, high: number, at: Spot, colour: string): THREE.Mesh {
  const canvas = document.createElement("canvas");
  const pen = canvas.getContext("2d") as CanvasRenderingContext2D;
  const size = 160;
  const font = `600 ${size}px "Avenir Next", "Segoe UI", system-ui, sans-serif`;
  pen.font = font;
  canvas.width = Math.ceil(pen.measureText(text).width) + 20;
  canvas.height = size * 1.3;
  pen.font = font;
  pen.fillStyle = colour;
  pen.textBaseline = "middle";
  pen.fillText(text, 10, canvas.height / 2);
  const map = new THREE.CanvasTexture(canvas);
  map.colorSpace = THREE.SRGBColorSpace;
  map.anisotropy = 16;
  const tall = high * 1.3;
  const shape = new THREE.PlaneGeometry((canvas.width / canvas.height) * tall, tall);
  const mesh = new THREE.Mesh(
    shape.rotateX(-Math.PI / 2),
    new THREE.MeshStandardMaterial({ map, transparent: true, roughness: 0.9, depthWrite: false }),
  );
  mesh.position.set(...at);
  mesh.receiveShadow = true;
  mesh.renderOrder = 1;
  return mesh;
}
