// The factory in 3D. day.ts, moves.ts, carts.ts and walks.ts say where everything is at each moment;
// here it gets a shape. This file puts the parts together and draws one picture of them.

import * as THREE from "three";
import { cartsAt } from "../carts.ts";
import type { Floor } from "../day.ts";
import { MINUTES_PER_DAY, type Moves } from "../moves.ts";
import type { Factory } from "../simulator.ts";
import { type Walks, walksOf } from "../walks.ts";
import { Areas } from "./areas.ts";
import { Bikes } from "./bikes.ts";
import { Building, boundsOf, middleOf } from "./building.ts";
import { type Covered, Eye } from "./camera.ts";
import { Carts } from "./carts.ts";
import { Light } from "./light.ts";
import { Machinery } from "./machinery.ts";
import { MACHINES, plainBench } from "./machines.ts";
import { type Moment, Places } from "./moment.ts";
import { People } from "./people.ts";
import { Crowd, type Materials, Model, placed } from "./shapes.ts";

const HEAD = 0.5; // above a machine: there its sign stands

/** What the page shows now. */
export type Scene = {
  now: number;
  speed: number;
  moves: Moves;
  floorOf: (minute: number) => Floor;
  chosen?: string; // the sign of a machine or an area
};

export class View {
  readonly eye: Eye;
  readonly light: Light;
  private readonly renderer: THREE.WebGLRenderer;
  private readonly scene = new THREE.Scene();
  private readonly factory: Factory;
  private readonly building: Building;
  private readonly carts: Carts;
  private readonly parts: { group: THREE.Group; draw(moment: Moment): void }[];
  private readonly edge: Crowd; // around what is chosen
  private readonly materials: Materials;
  private walks: Walks = { workers: [], mechanics: [] };
  private worked = 3; // seconds that the machines have moved
  private last?: Scene;
  private isMoving = false; // a wall sinks or rises
  private size: [width: number, height: number] = [1, 1];
  private slow = 0; // pictures that came late

  constructor(factory: Factory, canvas: HTMLCanvasElement) {
    this.factory = factory;
    this.renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true });
    const { left, right, back, front } = boundsOf(factory);
    const middle = new THREE.Vector3((left + right) / 2, 0, (back + front) / 2);
    this.light = new Light(this.scene, this.renderer, middle, [9.8, 7.5]);

    const surface = (roughness: number, more = {}) =>
      new THREE.MeshStandardMaterial({ vertexColors: true, roughness, ...more });
    const materials: Materials = {
      solid: surface(0.62),
      back: surface(0.62, { transparent: true }),
      glass: surface(0.15, { transparent: true, opacity: 0.3, depthWrite: false }),
      light: new THREE.MeshBasicMaterial({ vertexColors: true }),
    };
    this.materials = materials;
    const models = factory.areas.map(({ step }) => (MACHINES[step] ?? plainBench)());
    const places = new Places(factory, models);
    this.building = new Building(factory, materials);
    this.carts = new Carts(factory, materials);
    this.parts = [
      new Areas(factory, places, materials),
      new Machinery(factory, places, models, materials),
      new Bikes(factory, places, models, materials),
      new People(factory, models, materials),
    ];
    this.edge = new Crowd(edge(), materials, 1, false);
    this.scene.add(this.building.group, this.carts.group, this.edge.group);
    this.scene.add(...this.parts.map(({ group }) => group));

    // At first all machines have to be seen, but not the whole building: so they are larger.
    const last = factory.squares[0].length - 2.2;
    const corners = [2.2, last].flatMap((x) => [0.9, 7.3].map((z) => new THREE.Vector3(x, 0, z)));
    this.eye = new Eye(canvas, corners, middle);
  }

  resize(width: number, height: number, covered: Covered): void {
    this.size = [width, height];
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    this.renderer.setSize(width, height, false);
    this.eye.resize(width, height, covered);
    this.last = undefined;
  }

  /** Draws one picture, `seconds` after the one before. If nothing has changed, there is no need to. */
  draw(scene: Scene, seconds: number): void {
    const { last } = this;
    const hasMoved = this.eye.move(seconds);
    const isSame =
      last?.now === scene.now && last.moves === scene.moves && last.chosen === scene.chosen;
    if (isSame && !hasMoved && !this.isMoving) return;
    this.last = scene;

    const { now, moves, floorOf } = scene;
    // After a jump, nobody has seen how it was before: whatever turns or sinks has already done so.
    const isJump = last?.moves !== moves || Math.abs(last.now - now) > 1;
    const passed = isJump ? 1 : seconds;
    const floor = floorOf(Math.floor(now));
    this.walks = walksOf(this.factory, floorOf(Math.floor(now) - 1), floor);
    if (last?.now !== now) this.worked += seconds;
    const minuteOfDay = this.factory.opens + (now % MINUTES_PER_DAY);
    this.light.at(minuteOfDay);
    this.building.tell(minuteOfDay);
    const carts = cartsAt(this.factory, moves.rides, now);
    const headings = this.carts.turn(moves.rides, now, passed);
    this.carts.draw(carts, headings);
    const { worked, walks } = this;
    const { camera, target } = this.eye;
    camera.updateMatrixWorld();
    const { lamps } = this.light;
    const moment = {
      ...{ now, moves, floor, walks, carts, headings, worked, lamps, camera },
      speed: scene.speed,
      seconds: passed,
    };
    for (const part of this.parts) part.draw(moment);
    this.edge.empty();
    if (scene.chosen) {
      const [x, z] = middleOf(this.factory, scene.chosen);
      this.edge.add(placed([x, 0, z]));
    }
    this.edge.show();

    const way = camera.position.clone().sub(target);
    this.isMoving = this.building.look(way, passed);
    this.lookThrough(way);
    this.renderer.render(this.scene, camera);
    this.save(seconds);
  }

  /** From behind, the tool walls would hide the bikes. */
  private lookThrough({ x, z }: THREE.Vector3): void {
    const { back } = this.materials;
    const front = z / Math.hypot(x, z); // 1: right in front, -1: right behind
    back.opacity = Math.min(Math.max(0.6 + 2.2 * front, 0.2), 1);
    back.depthWrite = back.opacity === 1;
  }

  /** A slow computer gets fewer pixels. */
  private save(seconds: number): void {
    this.slow = Math.max(this.slow + (seconds > 0.03 ? 1 : -1), 0);
    const pixels = this.renderer.getPixelRatio();
    if (this.slow < 40 || pixels <= 1) return;
    this.slow = 0;
    this.renderer.setPixelRatio(Math.max(pixels - 0.5, 1));
    this.renderer.setSize(...this.size, false);
  }

  /** Where the sign above this machine or area is on the screen, in pixels. */
  onScreen(sign: string): [x: number, y: number] {
    const [x, z] = middleOf(this.factory, sign);
    const isMachine = this.factory.machines.some((machine) => machine.sign === sign);
    const point = new THREE.Vector3(x, isMachine ? HEAD : 0.3, z - 0.1).project(this.eye.camera);
    const [width, height] = this.size;
    return [((point.x + 1) / 2) * width, ((1 - point.y) / 2) * height];
  }

  /** The machine or the area at this point of the screen. */
  signAt(x: number, y: number): string | undefined {
    const [width, height] = this.size;
    const ray = new THREE.Raycaster();
    const point = new THREE.Vector2((x / width) * 2 - 1, 1 - (y / height) * 2);
    ray.setFromCamera(point, this.eye.camera);
    // Where the ray is at half the height of a machine.
    const table = new THREE.Plane(new THREE.Vector3(0, 1, 0), -0.16);
    const hit = ray.ray.intersectPlane(table, new THREE.Vector3());
    if (hit === null) return undefined;
    const sign = this.factory.squares[Math.floor(hit.z)]?.[Math.floor(hit.x)];
    return ["#", ".", "IN", "OUT"].includes(sign) ? undefined : sign;
  }

  end(): void {
    this.eye.end();
    this.renderer.dispose();
  }
}

function edge() {
  const model = new Model();
  for (const side of [-0.485, 0.485]) {
    model
      .box("accent", [1, 0.02, 0.035], [0, 0.01, side])
      .box("accent", [0.035, 0.02, 1], [side, 0.01, 0]);
  }
  return model.done();
}
