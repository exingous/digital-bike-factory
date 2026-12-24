// After a click, some things stand out: a thin veil in the colour of the sky lies over all the others.
// It is drawn over the finished picture, with a hole for each thing, so no other part of the 3D has to
// know about it. Also here: the way of a bike as a line on the floor, and heat on the squares.

import * as THREE from "three";
import { type Focus, spotOf, tracksOf } from "../focus.ts";
import type { Moves } from "../moves.ts";
import type { Factory } from "../simulator.ts";
import { middleOf } from "./building.ts";
import { COLOURS, FLOOR, TROUBLE } from "./colours.ts";
import { Crowds, type Materials, Model, placed } from "./shapes.ts";

const THICK = 0.62; // the veil, from 0 to 1
const [HOLE, BIKE_HOLE] = [0.62, 0.45]; // their heights

const colour = new THREE.Color();
const hot = new THREE.Color(TROUBLE);
/** From the colour of the floor to orange. */
export const heatColour = (share: number) => colour.set(FLOOR.pad).lerp(hot, share);

export class Spotlight {
  readonly group = new THREE.Group();
  private readonly factory: Factory;
  private readonly crowds: Crowds;
  private readonly holes: THREE.InstancedMesh;
  private readonly veil: THREE.Mesh<THREE.PlaneGeometry, THREE.ShaderMaterial>;
  private strength = 0;
  private wanted = 0;

  constructor(factory: Factory, materials: Materials) {
    this.factory = factory;
    this.crowds = new Crowds(materials);
    // Seen through the machines, so that one can follow it.
    const see = { transparent: true, depthTest: false };
    const track = new THREE.MeshBasicMaterial({ color: COLOURS.accent, ...see });
    const line = { solid: new THREE.BoxGeometry(1, 0.012, 0.09).translate(0.5, 0, 0) };
    this.crowds.make("track", line, 400, false, { ...materials, solid: track });
    const tile = new Model().box("plain", [0.97, 0.016, 0.97], [0, 0, 0]).done();
    this.crowds.make("tile", tile, factory.areas.length + factory.machines.length, false);

    // A hole is a box around the thing. It has no colour: it only marks its part of the picture.
    const mark = new THREE.MeshBasicMaterial({
      ...{ colorWrite: false, depthWrite: false, depthTest: false, transparent: true },
      ...{ stencilWrite: true, stencilRef: 1, stencilZPass: THREE.ReplaceStencilOp },
    });
    const box = new THREE.BoxGeometry(1, 1, 1).translate(0, 0.5, 0);
    this.holes = new THREE.InstancedMesh(box, mark, factory.machines.length + 20);
    this.holes.renderOrder = 10;
    const material = new THREE.ShaderMaterial({
      uniforms: { sky: { value: new THREE.Color() }, strength: { value: 0 } },
      vertexShader: "void main() { gl_Position = vec4(position.xy, 0.0, 1.0); }",
      fragmentShader: `uniform vec3 sky; uniform float strength;
        void main() { gl_FragColor = vec4(sky, strength);
        #include <colorspace_fragment>
        }`,
      ...{ transparent: true, depthTest: false, depthWrite: false },
      ...{ stencilWrite: true, stencilRef: 1, stencilFunc: THREE.NotEqualStencilFunc },
    });
    this.veil = new THREE.Mesh(new THREE.PlaneGeometry(2, 2), material);
    this.veil.renderOrder = 11;
    this.holes.frustumCulled = this.veil.frustumCulled = false;
    this.crowds.group.renderOrder = 12;
    this.group.add(this.crowds.group, this.holes, this.veil);
  }

  /** The veil comes and goes softly. */
  get isMoving(): boolean {
    return this.strength !== this.wanted;
  }

  draw(focus: Focus | undefined, moves: Moves, now: number, sky: string, seconds: number): void {
    const { factory, crowds, holes, veil } = this;
    this.wanted = focus && !focus.heat ? THICK : 0;
    const step = 3 * seconds;
    this.strength += Math.min(Math.max(this.wanted - this.strength, -step), step);
    veil.visible = this.strength > 0;
    veil.material.uniforms.strength.value = this.strength;
    veil.material.uniforms.sky.value.set(sky);

    crowds.empty();
    for (const [sign, share] of focus?.heat ?? []) {
      const [x, z] = middleOf(factory, sign);
      crowds.add("tile", placed([x, 0.002, z]), heatColour(share));
    }
    if (focus) {
      let hole = 0;
      const open = ([x, z]: [number, number], wide: number, high: number) => {
        if (hole === holes.instanceMatrix.count) return;
        const place = new THREE.Matrix4().makeScale(wide, high, wide).setPosition(x, 0, z);
        holes.setMatrixAt(hole++, place);
      };
      for (const sign of focus.signs) open(middleOf(factory, sign), 0.98, HOLE);
      const { bike } = focus;
      if (bike !== undefined) {
        const at = spotOf(factory, moves, bike, now);
        if (at) open(at, 0.55, BIKE_HOLE);
        for (const track of tracksOf(factory, moves, bike, now)) this.track(track);
      }
      holes.count = hole;
      holes.instanceMatrix.needsUpdate = true;
    }
    crowds.show();
  }

  private track(points: [number, number][]): void {
    points.slice(1).forEach(([x, z], n) => {
      const [fromX, fromZ] = points[n];
      const long = Math.hypot(x - fromX, z - fromZ);
      const place = placed([fromX, 0.02, fromZ], Math.atan2(fromZ - z, x - fromX));
      // A little longer, so that there is no gap in a corner.
      this.crowds.add("track", place.scale(new THREE.Vector3(long + 0.04, 1, 1)));
    });
  }
}
