// Tools to model with: simple shapes, joined into one, and one shape drawn in many places.
// One unit is one square of the map (6 metres). x goes right, z towards the front, y up.

import * as THREE from "three";
import { RoundedBoxGeometry } from "three/examples/jsm/geometries/RoundedBoxGeometry.js";
import { mergeGeometries } from "three/examples/jsm/utils/BufferGeometryUtils.js";
import { COLOURS, type Role } from "./colours.ts";

export type Spot = [x: number, y: number, z: number];
type Axis = "x" | "y" | "z";
type Turn = [x: number, y: number, z: number];

/** What needs a material of its own. "back" is solid from the front, and gets see-through for
 * somebody who looks from behind (view.ts). */
export type Kind = "solid" | "back" | "glass" | "light";
export type Shape = Partial<Record<Kind, THREE.BufferGeometry>>;
export type Materials = Record<Kind, THREE.Material>;

const UP = new THREE.Vector3(0, 1, 0);
const LYING: Record<Axis, Turn> = {
  x: [0, 0, Math.PI / 2],
  y: [0, 0, 0],
  z: [Math.PI / 2, 0, 0],
};

/** Collects simple shapes. `done` joins them, so that the graphics chip draws them at once. */
export class Model {
  private readonly parts: Record<Kind, THREE.BufferGeometry[]> = {
    solid: [],
    back: [],
    glass: [],
    light: [],
  };
  private kind: Kind = "solid";
  private readonly isSimple: boolean;

  /** `isSimple`: with few corners, for what is small and there many hundred times. */
  constructor(isSimple = false) {
    this.isSimple = isSimple;
  }

  /** All that is added from now on would hide the bike from somebody behind the machine. */
  back(): this {
    this.kind = "back";
    return this;
  }

  /** `at` is the middle of its lower side. */
  box(role: Role, [w, h, d]: Spot, [x, y, z]: Spot, turn?: Turn): this {
    const round = Math.min(Math.min(w, h, d) * 0.28, 0.016);
    const shape = this.isSimple
      ? new THREE.BoxGeometry(w, h, d)
      : new RoundedBoxGeometry(w, h, d, 1, round);
    return this.add(role, shape, [x, y + h / 2, z], turn);
  }

  /** A round bar from one point to another. `open`: without its two ends, where nobody sees them. */
  rod(
    role: Role,
    from: Spot,
    to: Spot,
    radius: number,
    sides = 8,
    end = radius,
    open = false,
  ): this {
    const [one, other] = [new THREE.Vector3(...from), new THREE.Vector3(...to)];
    const way = other.clone().sub(one);
    const around = this.isSimple ? Math.min(sides, 5) : sides;
    const shape = new THREE.CylinderGeometry(end, radius, way.length(), around, 1, open);
    shape.applyQuaternion(new THREE.Quaternion().setFromUnitVectors(UP, way.normalize()));
    return this.add(role, shape, one.add(other).multiplyScalar(0.5).toArray());
  }

  /** `at` is its middle. */
  disc(role: Role, radius: number, thick: number, at: Spot, axis: Axis = "y", sides = 28): this {
    const shape = new THREE.CylinderGeometry(radius, radius, thick, sides);
    return this.add(role, shape, at, LYING[axis]);
  }

  ring(role: Role, radius: number, thick: number, at: Spot, part = 1): this {
    const [around, sides] = this.isSimple ? [4, 16] : [6, Math.max(8, Math.round(26 * part))];
    const shape = new THREE.TorusGeometry(radius, thick, around, sides, Math.PI * 2 * part);
    return this.add(role, shape, at);
  }

  ball(role: Role, radius: number, at: Spot, stretch: Spot = [1, 1, 1], fine = 14): this {
    const detail = this.isSimple ? 6 : fine;
    const shape = new THREE.SphereGeometry(radius, detail, Math.round(detail * 0.7));
    return this.add(role, shape.scale(...stretch), at);
  }

  /** A pipe that bends smoothly through these points. */
  pipe(role: Role, points: Spot[], radius: number, pieces = 20): this {
    const curve = new THREE.CatmullRomCurve3(points.map((point) => new THREE.Vector3(...point)));
    return this.add(role, new THREE.TubeGeometry(curve, pieces, radius, 7), [0, 0, 0]);
  }

  /** A wheel with teeth, which faces the front: a saw blade, a chainring. */
  gear(role: Role, radius: number, teeth: number, thick: number, at: Spot, depth = 0.12): this {
    const outline: THREE.Vector2[] = [];
    for (let tooth = 0; tooth < teeth; tooth++) {
      for (const [part, high] of [
        [0, 1 - depth],
        [0.25, 1],
        [0.55, 1],
        [0.75, 1 - depth],
      ]) {
        const angle = ((tooth + part) / teeth) * Math.PI * 2;
        const [x, y] = [Math.cos(angle) * radius * high, Math.sin(angle) * radius * high];
        outline.push(new THREE.Vector2(x, y));
      }
    }
    const options = { depth: thick, bevelEnabled: false };
    const shape = new THREE.ExtrudeGeometry(new THREE.Shape(outline), options);
    return this.add(role, shape.translate(0, 0, -thick / 2), at);
  }

  /** What a belt around two rollers looks like, its open side to the front. `length` 0: a ring. */
  loop(
    role: Role,
    [length, radius, thick, wide]: [number, number, number, number],
    at: Spot,
    turn?: Turn,
  ): this {
    const half = length / 2 + 0.0005;
    const outline = <Path extends THREE.Path>(path: Path, r: number): Path => {
      path.moveTo(-half, -r).lineTo(half, -r);
      path.absarc(half, 0, r, -Math.PI / 2, Math.PI / 2, false);
      path.lineTo(-half, r);
      path.absarc(-half, 0, r, Math.PI / 2, (Math.PI * 3) / 2, false);
      return path;
    };
    const belt = outline(new THREE.Shape(), radius);
    belt.holes.push(outline(new THREE.Path(), radius - thick));
    const options = { depth: wide, bevelEnabled: false, curveSegments: this.isSimple ? 3 : 9 };
    const shape = new THREE.ExtrudeGeometry(belt, options);
    return this.add(role, shape.translate(0, 0, -wide / 2), at, turn);
  }

  private add(role: Role, shape: THREE.BufferGeometry, at: Spot, turn: Turn = [0, 0, 0]): this {
    const flat = shape.index === null ? shape : shape.toNonIndexed();
    flat.deleteAttribute("uv");
    flat.applyMatrix4(
      new THREE.Matrix4().makeRotationFromEuler(new THREE.Euler(...turn)).setPosition(...at),
    );
    const colour = new THREE.Color(COLOURS[role]).toArray();
    const corners = flat.getAttribute("position").count;
    const colours = Float32Array.from({ length: corners * 3 }, (_, n) => colour[n % 3]);
    flat.setAttribute("color", new THREE.BufferAttribute(colours, 3));
    this.parts[role === "glass" || role === "light" ? role : this.kind].push(flat);
    return this;
  }

  done(): Shape {
    const shape: Shape = {};
    for (const kind of Object.keys(this.parts) as Kind[]) {
      if (this.parts[kind].length > 0) shape[kind] = mergeGeometries(this.parts[kind]);
    }
    return shape;
  }
}

/** A shape that stands in one place for ever. */
export function solidThing(shape: Shape, materials: Materials): THREE.Group {
  const group = new THREE.Group();
  for (const kind of Object.keys(shape) as Kind[]) {
    const mesh = new THREE.Mesh(shape[kind], materials[kind]);
    mesh.castShadow = mesh.receiveShadow = kind === "solid";
    group.add(mesh);
  }
  return group;
}

const WHITE = new THREE.Color("#ffffff");

/** One shape in many places. In each frame the places are given again, so nothing has to be added or
 * removed when a bike appears or leaves. */
export class Crowd {
  readonly group = new THREE.Group();
  private readonly meshes: THREE.InstancedMesh[];
  private count = 0;
  private kept = 0; // the first ones, which stay where they are from one picture to the next
  private sent = 0; // the graphics chip has this many of them already

  constructor(shape: Shape, materials: Materials, most: number, shadows = true) {
    this.meshes = (Object.keys(shape) as Kind[]).map((kind) => {
      const mesh = new THREE.InstancedMesh(shape[kind], materials[kind], most);
      mesh.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
      mesh.setColorAt(0, WHITE); // from now on each one can have its own colour
      const hasShadow = shadows && (kind === "solid" || kind === "back");
      mesh.castShadow = mesh.receiveShadow = hasShadow;
      mesh.frustumCulled = false;
      return mesh;
    });
    this.group.add(...this.meshes);
  }

  /** Takes all away but those that are kept. */
  empty(): void {
    this.count = this.kept;
  }

  /** What is here now stays until `clear`: what never moves is put in its place only once. */
  keep(): void {
    this.kept = this.count;
    this.sent = 0;
  }

  clear(): void {
    this.count = this.kept = this.sent = 0;
  }

  add(place: THREE.Matrix4, colour: THREE.Color = WHITE): void {
    for (const mesh of this.meshes) {
      if (this.count >= mesh.instanceMatrix.count) return;
      mesh.setMatrixAt(this.count, place);
      mesh.setColorAt(this.count, colour);
    }
    this.count++;
  }

  show(): void {
    for (const mesh of this.meshes) {
      mesh.count = this.count;
      mesh.visible = this.count > 0;
      // Only what is new goes to the graphics chip: a crowd has room for many more than are in it.
      for (const [data, each] of [
        [mesh.instanceMatrix, 16],
        [mesh.instanceColor, 3],
      ] as const) {
        if (data === null) continue;
        data.clearUpdateRanges();
        data.addUpdateRange(this.sent * each, (this.count - this.sent) * each);
        data.needsUpdate = this.count > this.sent;
      }
    }
    this.sent = this.kept;
  }
}

/** All crowds of a part of the factory, by name. In each frame: `empty`, then `add`, then `show`. */
export class Crowds {
  readonly group = new THREE.Group();
  private readonly byName = new Map<string, Crowd>();
  private readonly materials: Materials;
  constructor(materials: Materials) {
    this.materials = materials;
  }

  /** `most`: how many there can be at once. */
  make(name: string, shape: Shape, most: number, shadows = true, materials = this.materials): void {
    const crowd = new Crowd(shape, materials, most, shadows);
    this.byName.set(name, crowd);
    this.group.add(crowd.group);
  }
  add(name: string, place: THREE.Matrix4, colour?: THREE.Color): void {
    const crowd = this.byName.get(name);
    if (crowd === undefined) throw new Error(`nothing is called ${name}`);
    crowd.add(place, colour);
  }
  empty(): void {
    for (const crowd of this.byName.values()) crowd.empty();
  }
  keep(): void {
    for (const crowd of this.byName.values()) crowd.keep();
  }
  clear(): void {
    for (const crowd of this.byName.values()) crowd.clear();
  }
  show(): void {
    for (const crowd of this.byName.values()) crowd.show();
  }
}

const euler = new THREE.Euler();
const turning = new THREE.Quaternion();
/** Where a thing stands: turned around y first, then leaning. */
export function placed([x, y, z]: Spot, turn = 0, size = 1, lean = 0, roll = 0): THREE.Matrix4 {
  turning.setFromEuler(euler.set(lean, turn, roll, "YXZ"));
  return new THREE.Matrix4().compose(
    new THREE.Vector3(x, y, z),
    turning,
    new THREE.Vector3(size, size, size),
  );
}
