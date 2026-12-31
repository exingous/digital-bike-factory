// The factory in 3D. day.ts, moves.ts, carts.ts and walks.ts say where everything is at each moment;
// here it gets a shape. This file puts the parts together and draws one picture of them.

import * as THREE from "three";
import { cartsAt, type Point } from "../carts.ts";
import type { Floor } from "../day.ts";
import { type Focus, middleOf, spotOf, thingAt, WAREHOUSE } from "../focus.ts";
import { MINUTES_PER_DAY, type Moves } from "../moves.ts";
import type { WarehouseAt } from "../shelves.ts";
import type { Factory, Square } from "../simulator.ts";
import { spotsOfPeople, type Walks, walksOf } from "../walks.ts";
import { bikeIn, personIn, thingOfPerson } from "../why.ts";
import { Areas } from "./areas.ts";
import { Bikes } from "./bikes.ts";
import { Building, boundsOf } from "./building.ts";
import { type Covered, Eye } from "./camera.ts";
import { Carts } from "./carts.ts";
import { Light } from "./light.ts";
import { Machinery } from "./machinery.ts";
import { type Kind, type LargeModels, Models } from "./models.ts";
import { type Moment, Places } from "./moment.ts";
import { People } from "./people.ts";
import { Crowd, type Materials, Model, placed } from "./shapes.ts";
import { Spotlight } from "./spotlight.ts";
import { Van } from "./van.ts";
import { Warehouse } from "./warehouse.ts";

const HEAD = 0.5; // above a machine: there its sign stands
const PERSON = 0.48; // how high a figure is, before it is made larger or smaller

/** What the page shows now. */
export type Scene = {
  factory: Factory; // the hall stays, what stands in it can change
  now: number;
  speed: number;
  moves: Moves;
  floorOf: (minute: number) => Floor;
  warehouseAt?: WarehouseAt; // in a factory with stock
  chosen?: string; // the sign of a machine or an area: it gets an edge
  focus?: Focus;
};

export class View {
  readonly eye: Eye;
  readonly light: Light;
  private readonly renderer: THREE.WebGLRenderer;
  private readonly scene = new THREE.Scene();
  private readonly materials: Materials;
  private readonly edge: Crowd; // around what is chosen
  private readonly kinds = new Map<string, Kind>(); // of machines that were here
  private large?: LargeModels | "comes"; // only for a factory that has some
  private factory!: Factory; // these six: see `furnish`
  private inside = new THREE.Group();
  private building!: Building;
  private carts!: Carts;
  private parts: { group: THREE.Group; draw(moment: Moment): void }[] = [];
  private warehouse?: Warehouse; // in a factory with stock
  private spotlight!: Spotlight;
  private walks: Walks = { workers: [], mechanics: [] };
  private figure = 1; // how large people are drawn
  private worked = 3; // seconds that the machines have moved
  private last?: Scene;
  private isMoving = false; // a wall sinks or rises
  private size: [width: number, height: number] = [1, 1];
  private slow = 0; // pictures that came late

  constructor(factory: Factory, canvas: HTMLCanvasElement) {
    this.renderer = new THREE.WebGLRenderer({
      ...{ canvas, antialias: true, alpha: true, stencil: true },
    });
    this.light = new Light(this.scene, this.renderer);
    this.eye = new Eye(canvas);

    const surface = (roughness: number, more = {}) =>
      new THREE.MeshStandardMaterial({ vertexColors: true, roughness, ...more });
    const materials: Materials = {
      solid: surface(0.62),
      back: surface(0.62, { transparent: true }),
      glass: surface(0.15, { transparent: true, opacity: 0.3, depthWrite: false }),
      light: new THREE.MeshBasicMaterial({ vertexColors: true }),
    };
    this.materials = materials;
    this.edge = new Crowd(edge(), materials, 1, false);
    this.scene.add(this.edge.group);
    this.furnish(factory);
  }

  /** Puts everything in its place again, for another factory. The visitor goes on looking from where they
   * were, or from farther away if the whole hall was seen and is larger now. */
  private furnish(factory: Factory): void {
    const { materials } = this;
    const [rows, columns] = [factory.squares.length, factory.squares[0].length];
    const before = this.factory?.squares;
    this.factory = factory;
    if (before?.length !== rows || before[0].length !== columns) this.look(factory);
    if (factory.numbers.large_machines && this.large === undefined) this.getLarge();
    const large = this.large === "comes" ? undefined : this.large;
    const models = new Models(factory, this.kinds, large);
    const places = new Places(factory, models);
    this.figure = 1.17 * models.size; // as in people.ts
    this.building = new Building(factory, materials);
    this.carts = new Carts(factory, materials);
    this.warehouse = factory.materials && new Warehouse(factory, materials);
    this.parts = [
      new Areas(factory, places, materials),
      new Machinery(factory, places, models, materials),
      new Bikes(factory, places, models, materials),
      new People(factory, models, materials),
      new Van(factory, materials),
      ...(this.warehouse ? [this.warehouse] : []),
    ];
    this.spotlight = new Spotlight(factory, materials);
    this.scene.remove(this.inside);
    this.free(this.inside);
    this.inside = new THREE.Group();
    this.inside.add(this.building.group, this.carts.group, this.spotlight.group);
    this.inside.add(...this.parts.map(({ group }) => group));
    this.scene.add(this.inside);
    this.last = undefined;
  }

  /** Until these models are here nothing is drawn. */
  private async getLarge(): Promise<void> {
    this.large = "comes";
    try {
      this.large = await import("./large.ts");
    } catch (error) {
      console.error(error);
      this.large = { LARGE: {}, IN_LARGE_HALL: {} }; // then they look like small ones
    }
    this.furnish(this.factory);
  }

  private look(factory: Factory): void {
    const { squares } = factory;
    const { left, right, back, front } = boundsOf(factory);
    const middle = new THREE.Vector3((left + right) / 2, 0, (back + front) / 2);
    this.light.shineOn(squares[0].length, squares.length, middle);
    // At first all machines have to be seen, but not the whole building: so they are larger.
    // A small hall stays as far away as a usual one.
    const [wide, deep] = [
      Math.max(squares[0].length / 2 - 2.2, 5.3),
      Math.max(squares.length / 2 - 0.8, 3.2),
    ];
    const [x, z] = [squares[0].length / 2, squares.length / 2 + 0.1];
    const start = factory.materials ? Math.min(z - deep, -0.7) : z - deep; // with its warehouse
    const corners = [x - wide, x + wide].flatMap((x) =>
      [start, z + deep].map((z) => new THREE.Vector3(x, 0, z)),
    );
    this.eye.lookAt(corners, middle);
  }

  /** The browser doesn't clean up the memory of the graphics chip by itself. */
  private free(group: THREE.Group): void {
    const shared = Object.values(this.materials);
    group.traverse((thing) => {
      if (!(thing instanceof THREE.Mesh)) return;
      thing.geometry.dispose();
      if (thing instanceof THREE.InstancedMesh) thing.dispose();
      const { material } = thing;
      if (shared.includes(material)) return;
      material.map?.dispose();
      material.dispose();
    });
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
    if (scene.factory !== this.factory) this.furnish(scene.factory);
    if (this.large === "comes") return;
    const { last } = this;
    const hasMoved = this.eye.move(seconds);
    const isSame =
      last?.now === scene.now &&
      last.moves === scene.moves &&
      last.chosen === scene.chosen &&
      last.focus === scene.focus;
    if (isSame && !hasMoved && !this.isMoving && !this.spotlight.isMoving) return;
    this.last = scene;

    const { now, moves, floorOf, chosen, focus } = scene;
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
      heat: focus?.heat,
      ...{ chosen, warehouseAt: scene.warehouseAt },
    };
    for (const part of this.parts) part.draw(moment);
    this.edge.empty();
    const isPlace = chosen !== WAREHOUSE && bikeIn(chosen) === undefined;
    if (chosen && isPlace && personIn(chosen) === undefined) {
      const [x, z] = middleOf(this.factory, chosen);
      this.edge.add(placed([x, 0, z]));
    }
    this.edge.show();
    this.spotlight.draw(focus, moves, now, this.light.sky, seconds);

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

  /** Where the words above this machine, area or bike are on the screen, in pixels. */
  onScreen(thing: string): [x: number, y: number] | undefined {
    const { factory, last } = this;
    const [bike, person] = [bikeIn(thing), personIn(thing)];
    const at =
      person !== undefined
        ? this.spotOfPerson(person)
        : bike === undefined
          ? middleOf(factory, thing)
          : last && spotOf(factory, last.moves, bike, last.now);
    if (at === undefined) return undefined;
    const isMachine = factory.machines.some(({ sign }) => sign === thing);
    const shelves = thing === WAREHOUSE ? this.warehouse : undefined;
    let high = shelves ? 1.02 : isMachine || bike !== undefined ? HEAD : 0.3;
    if (person !== undefined) high = PERSON * this.figure;
    return this.pointOnScreen(shelves?.signAt ?? at[0], high, at[1] - 0.1);
  }

  private pointOnScreen(x: number, y: number, z: number): [x: number, y: number] {
    const point = new THREE.Vector3(x, y, z).project(this.eye.camera);
    const [width, height] = this.size;
    return [((point.x + 1) / 2) * width, ((1 - point.y) / 2) * height];
  }

  /** Everybody who can be seen in the last picture. */
  private people() {
    const { last, walks } = this;
    return last ? spotsOfPeople(this.factory, walks, last.now - Math.floor(last.now)) : [];
  }

  private spotOfPerson(name: string): Point | undefined {
    return this.people().find((one) => one.name === name)?.at;
  }

  /** Whose figure is at this point of the screen, from the feet to the head. */
  private personAt(x: number, y: number): string | undefined {
    let [nearest, distance] = [undefined as string | undefined, Number.POSITIVE_INFINITY];
    for (const { name, at } of this.people()) {
      const [fx, fy] = this.pointOnScreen(at[0], 0, at[1]);
      const [hx, hy] = this.pointOnScreen(at[0], PERSON * this.figure, at[1]);
      const [dx, dy] = [hx - fx, hy - fy];
      const along = Math.min(Math.max(((x - fx) * dx + (y - fy) * dy) / (dx * dx + dy * dy), 0), 1);
      const far = Math.hypot(x - fx - along * dx, y - fy - along * dy);
      // As wide as the figure, and never too small for a finger.
      if (far < Math.max(0.3 * Math.hypot(dx, dy), 7) && far < distance) {
        [nearest, distance] = [name, far];
      }
    }
    return nearest === undefined ? undefined : thingOfPerson(nearest);
  }

  /** The person, the machine, the area or the bike at this point of the screen. */
  thingAt(x: number, y: number): string | undefined {
    const person = this.personAt(x, y);
    if (person !== undefined) return person;
    const at = this.floorAt(x, y);
    if (at === undefined || this.last === undefined) return undefined;
    const { moves, floorOf, now } = this.last;
    return thingAt(this.factory, moves, floorOf(Math.floor(now)), now, at);
  }

  /** The material on whose shelves this point of the screen is, in a factory with stock. */
  materialAt(x: number, y: number): number | undefined {
    return this.warehouse?.materialAt(this.lookAt(x, y).ray);
  }

  squareAt(x: number, y: number): Square | undefined {
    const at = this.floorAt(x, y);
    return at && [Math.floor(at[1]), Math.floor(at[0])];
  }

  /** From the eye through this point of the screen. */
  private lookAt(x: number, y: number): THREE.Raycaster {
    const [width, height] = this.size;
    const ray = new THREE.Raycaster();
    const point = new THREE.Vector2((x / width) * 2 - 1, 1 - (y / height) * 2);
    ray.setFromCamera(point, this.eye.camera);
    return ray;
  }

  /** Where on the map this point of the screen is. */
  private floorAt(x: number, y: number): Point | undefined {
    const ray = this.lookAt(x, y);
    // Where the ray is at half the height of a machine.
    const table = new THREE.Plane(new THREE.Vector3(0, 1, 0), -0.16);
    const hit = ray.ray.intersectPlane(table, new THREE.Vector3());
    return hit === null ? undefined : [hit.x, hit.z];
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
