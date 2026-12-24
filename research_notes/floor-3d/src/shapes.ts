// Tools to model with: simple shapes, joined into one, and one shape drawn in many places.
// One unit is one square of the map (6 metres). x goes right, z towards the front, y up.

import * as THREE from "three";
import { RoundedBoxGeometry } from "three/examples/jsm/geometries/RoundedBoxGeometry.js";
import { mergeGeometries } from "three/examples/jsm/utils/BufferGeometryUtils.js";
import type { Role as Coloured, Look } from "./looks.ts";

export type Spot = [x: number, y: number, z: number];
type Role = Coloured | "plain"; // plain: gets its colour where it is placed
type Axis = "x" | "y" | "z";
type Turn = [x: number, y: number, z: number];
/** What needs a material of its own. */
export type Kind = "solid" | "glass" | "light";
export type Shape = Partial<Record<Kind, THREE.BufferGeometry>>;

const UP = new THREE.Vector3(0, 1, 0);
const LYING: Record<Axis, Turn> = {
  x: [0, 0, Math.PI / 2],
  y: [0, 0, 0],
  z: [Math.PI / 2, 0, 0],
};

export class Model {
  private readonly parts: Record<Kind, THREE.BufferGeometry[]> = {
    solid: [],
    glass: [],
    light: [],
  };
  private readonly look: Look;
  constructor(look: Look) {
    this.look = look;
  }

  /** `at` is the middle of its lower side. */
  box(role: Role, [w, h, d]: Spot, [x, y, z]: Spot, turn: Turn = [0, 0, 0]): this {
    const round = Math.min(w, h, d) * 0.28;
    const shape = new RoundedBoxGeometry(w, h, d, 1, Math.min(round, 0.016));
    return this.add(role, shape, [x, y + h / 2, z], turn);
  }

  /** A round bar from one point to another. */
  rod(role: Role, from: Spot, to: Spot, radius: number, sides = 8, end = radius): this {
    const [one, other] = [new THREE.Vector3(...from), new THREE.Vector3(...to)];
    const way = other.clone().sub(one);
    const shape = new THREE.CylinderGeometry(end, radius, way.length(), sides);
    shape.applyQuaternion(new THREE.Quaternion().setFromUnitVectors(UP, way.normalize()));
    const middle = one.add(other).multiplyScalar(0.5);
    return this.add(role, shape, [middle.x, middle.y, middle.z]);
  }

  /** `at` is its middle. */
  disc(role: Role, radius: number, thick: number, at: Spot, axis: Axis = "y", sides = 28): this {
    return this.add(
      role,
      new THREE.CylinderGeometry(radius, radius, thick, sides),
      at,
      LYING[axis],
    );
  }

  ring(role: Role, radius: number, thick: number, at: Spot, axis: Axis = "z", part = 1): this {
    const sides = Math.max(8, Math.round(26 * part));
    const shape = new THREE.TorusGeometry(radius, thick, 6, sides, Math.PI * 2 * part);
    if (axis === "x") shape.rotateY(Math.PI / 2);
    if (axis === "y") shape.rotateX(Math.PI / 2);
    return this.add(role, shape, at);
  }

  ball(role: Role, radius: number, at: Spot, stretch: Spot = [1, 1, 1], detail = 14): this {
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
    const outline = new THREE.Shape();
    for (let tooth = 0; tooth < teeth; tooth++) {
      for (const [part, share] of [
        [0, 1 - depth],
        [0.25, 1],
        [0.55, 1],
        [0.75, 1 - depth],
      ]) {
        const angle = ((tooth + part) / teeth) * Math.PI * 2;
        const [x, y] = [Math.cos(angle) * radius * share, Math.sin(angle) * radius * share];
        if (tooth === 0 && part === 0) outline.moveTo(x, y);
        else outline.lineTo(x, y);
      }
    }
    const shape = new THREE.ExtrudeGeometry(outline, { depth: thick, bevelEnabled: false });
    return this.add(role, shape.translate(0, 0, -thick / 2), at);
  }

  /** The shape that a loop around two rollers has, flat side to the front. */
  loop(
    role: Role,
    length: number,
    radius: number,
    thick: number,
    wide: number,
    at: Spot,
    turn: Turn = [0, 0, 0],
  ): this {
    const half = length / 2;
    const outline = (r: number, path: THREE.Path) => {
      path.moveTo(-half, -r);
      path.lineTo(half, -r);
      path.absarc(half, 0, r, -Math.PI / 2, Math.PI / 2, false);
      path.lineTo(-half, r);
      path.absarc(-half, 0, r, Math.PI / 2, (Math.PI * 3) / 2, false);
      return path;
    };
    const shape = new THREE.Shape();
    outline(radius, shape);
    shape.holes.push(outline(radius - thick, new THREE.Path()));
    const solid = new THREE.ExtrudeGeometry(shape, {
      depth: wide,
      bevelEnabled: false,
      curveSegments: 9,
    });
    return this.add(role, solid.translate(0, 0, -wide / 2), at, turn);
  }

  private add(role: Role, shape: THREE.BufferGeometry, at: Spot, turn: Turn = [0, 0, 0]): this {
    const flat = shape.index === null ? shape : shape.toNonIndexed();
    flat.deleteAttribute("uv");
    flat.applyMatrix4(
      new THREE.Matrix4().compose(
        new THREE.Vector3(...at),
        new THREE.Quaternion().setFromEuler(new THREE.Euler(...turn)),
        new THREE.Vector3(1, 1, 1),
      ),
    );
    const { r, g, b } = new THREE.Color(role === "plain" ? "#fff" : this.look.colours[role]);
    const count = flat.getAttribute("position").count;
    const colours = new Float32Array(count * 3);
    for (let n = 0; n < count; n++) colours.set([r, g, b], n * 3);
    flat.setAttribute("color", new THREE.BufferAttribute(colours, 3));
    this.parts[role === "glass" || role === "light" ? role : "solid"].push(flat);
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

/** One shape in many places. In each frame the places are given again, so nothing has to be added or
 * removed when a bike appears or leaves. */
export class Crowd {
  readonly group = new THREE.Group();
  private readonly meshes: THREE.InstancedMesh[];
  private count = 0;

  constructor(shape: Shape, materials: Record<Kind, THREE.Material>, most: number, shadows = true) {
    this.meshes = (Object.keys(shape) as Kind[]).map((kind) => {
      const mesh = new THREE.InstancedMesh(shape[kind], materials[kind], most);
      mesh.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
      mesh.setColorAt(0, WHITE);
      mesh.castShadow = shadows && kind === "solid";
      mesh.receiveShadow = shadows && kind === "solid";
      mesh.frustumCulled = false;
      mesh.count = 0;
      return mesh;
    });
    this.group.add(...this.meshes);
  }

  empty(): void {
    this.count = 0;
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
      mesh.instanceMatrix.needsUpdate = true;
      if (mesh.instanceColor) mesh.instanceColor.needsUpdate = true;
    }
  }
}

const WHITE = new THREE.Color(1, 1, 1);

const [position, turning, size] = [
  new THREE.Vector3(),
  new THREE.Quaternion(),
  new THREE.Vector3(),
];
const euler = new THREE.Euler();
/** Where a thing stands: turned around y first, then leaning. */
export function placed([x, y, z]: Spot, turn = 0, scale = 1, lean = 0, roll = 0): THREE.Matrix4 {
  euler.set(lean, turn, roll, "YXZ");
  return new THREE.Matrix4().compose(
    position.set(x, y, z),
    turning.setFromEuler(euler),
    size.setScalar(scale),
  );
}
