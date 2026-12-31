// The warehouse behind the hall (D-065): shelves that are as full as the real stock, and a truck that
// brings what was bought. shelves.ts says what lies where; here it gets a shape.

import * as THREE from "three";
import { WAREHOUSE, warehouseOf } from "../focus.ts";
import { columnsOf, LEVELS, onShelves, truckAt, type WarehouseAt } from "../shelves.ts";
import type { Factory } from "../simulator.ts";
import { awaited } from "../stock.ts";
import { painted, written } from "./building.ts";
import { FLOOR, paint } from "./colours.ts";
import type { Moment } from "./moment.ts";
import {
  Crowds,
  type Materials,
  Model,
  placed,
  type Shape,
  type Spot,
  solidThing,
} from "./shapes.ts";

const [WIDE, HIGH, DEEP] = [0.2, 0.2, 0.24]; // of one place
const POST = 0.03;
const BAY = 3 * WIDE + POST; // three places between two posts
const FOOT = 0.04; // the lowest place, above the floor
const TOP = FOOT + LEVELS * HIGH;
const CANS = 3; // next to each other, of one colour of paint
const CAN = 0.075; // from one to the next
const SMALL_BAY = CANS * CAN + POST;
const LETTER = 0.085; // the width of a letter on the wall
const FAR = 13; // squares that the truck drives until it is out of sight

/** What lies in a place, by the name of the material in the factory file. Others come in cartons. */
const LOOKS: Record<string, (pallet: Model) => Model> = {
  Tubes: tubes,
  Wheels: wheels,
  Drivetrain: crate,
  "Motor and battery": battery,
};

const colour = new THREE.Color();

export class Warehouse {
  readonly group = new THREE.Group();
  private readonly crowds: Crowds;
  private readonly factory: Factory;
  private readonly names = new THREE.Group();
  private readonly colours: number[]; // the materials that are a colour of paint
  private readonly bays: number;
  private readonly left: number; // of the shelves
  private readonly paint: number; // left of the small shelves
  private readonly face: number; // z of the front of the shelves
  private readonly middle: number;
  /** Where its words stand, from the left: above what bikes wait for, or else in the middle. */
  signAt: number;
  private known?: { warehouseAt: WarehouseAt; columns: [number, number][]; aCan: number[] };

  constructor(factory: Factory, materials: Materials) {
    this.factory = factory;
    const kinds = factory.materials ?? [];
    this.colours = kinds.flatMap((kind, number) => (kind.colour ? [number] : []));
    const { left, right, back, front } = warehouseOf(factory);
    const forPaint = this.colours.length * SMALL_BAY + 0.18;
    this.bays = Math.floor((right - left - 0.4 - forPaint) / BAY);
    this.left = right - 0.12 - this.bays * BAY;
    this.paint = this.left - forPaint;
    this.face = back + 0.08 + DEEP;
    this.middle = (left + right) / 2;
    this.signAt = this.middle;

    const [middle, wide, deep] = [(back + front) / 2, right - left, front - back];
    const building = new Model()
      .box("slab", [wide, 0.1, deep], [left + wide / 2, -0.1, middle])
      .box("accent", [0.05, 0.12, deep], [right - 0.025, 0, middle])
      .box("accent", [wide, 0.12, 0.05], [left + wide / 2, 0, back + 0.025]);
    door(building, left, middle);
    const wall = TOP + 0.14;
    building.box("light", [wide - 0.2, 0.014, 0.03], [left + wide / 2, wall + 0.12, back + 0.05]);
    building.back().box("wall", [wide, wall, 0.03], [left + wide / 2, 0.12, back + 0.025]);
    shelf(building, [this.left, 0, this.face], this.bays, BAY);
    shelf(building, [this.paint, 0, this.face], this.colours.length, SMALL_BAY);
    this.group.add(
      solidThing(building.done(), materials),
      painted(FLOOR.hall, 0.002, [[left + wide / 2, middle, wide - 0.06, deep]]),
      painted(FLOOR.hall, -0.096, [[left - 1.2, middle, 2.4, 0.8]]), // where the truck stands
      this.names,
    );

    this.crowds = new Crowds(materials);
    this.group.add(this.crowds.group);
    const most = 3 * this.bays * LEVELS;
    kinds.forEach(({ name, colour }, number) => {
      if (!colour) this.crowds.make(`${number}`, (LOOKS[name] ?? cartons)(pallet()).done(), most);
    });
    // A dark mark below a place that is kept for what is on its way, as in the waiting areas.
    const mark = new Model().box("accent", [0.12, 0.026, 0.006], [0, -0.024, DEEP / 2 + 0.002]);
    this.crowds.make("kept", mark.done(), most, false);
    this.crowds.make("can", can(), Math.max(this.colours.length * CANS * LEVELS, 1));
    this.crowds.make("edge", new Model().box("accent", [1, 0.02, 1], [0, 0, 0]).done(), 4, false);
    this.crowds.make("truck", truck(), 1);
  }

  draw({ warehouseAt, now, chosen }: Moment): void {
    const { crowds } = this;
    crowds.empty();
    if (chosen === WAREHOUSE) this.edge();
    this.signAt = this.middle;
    const warehouse = warehouseAt?.(Math.floor(now));
    if (warehouseAt && warehouse) {
      const { left, back, front } = warehouseOf(this.factory);
      const truck = truckAt(warehouseAt, now);
      if (truck) {
        const x = left - 0.05 - FAR * truck.away ** 2;
        crowds.add("truck", placed([x, -0.1, (back + front) / 2]));
      }
      const { columns, aCan } = this.learn(warehouseAt);
      const missing = awaited(warehouse);
      if (missing !== undefined) this.signAt = this.partOf(missing, columns).x;
      onShelves(warehouse, columns, truck?.holds).forEach((place, number) => {
        if (place)
          crowds.add(place.isThere ? `${place.material}` : "kept", placed(this.spot(number)));
      });
      this.colours.forEach((material, bay) => {
        const { bikes, m3 } = warehouse.shelves[material];
        const there = bikes < 1 ? 0 : m3 - (truck?.holds[material] ?? 0); // the rest is no can
        const cans = Math.min(Math.ceil(there / aCan[bay] - 0.001), CANS * LEVELS);
        colour.set(paint(this.factory.materials?.[material].colour));
        for (let one = 0; one < cans; one++) {
          const x = this.paint + bay * SMALL_BAY + POST + ((one % CANS) + 0.5) * CAN;
          const y = FOOT + Math.floor(one / CANS) * HIGH;
          crowds.add("can", placed([x, y, this.face - 0.07]), colour);
        }
      });
    }
    crowds.show();
  }

  /** The middle of a place, on its floor. */
  private spot(number: number): Spot {
    const [column, level] = [Math.floor(number / LEVELS), number % LEVELS];
    const x = this.left + Math.floor(column / 3) * BAY + POST + ((column % 3) + 0.5) * WIDE;
    return [x, FOOT + level * HIGH, this.face - DEEP / 2];
  }

  /** On the first morning there is as much of everything as the factory wants to have. So then the
   * shelves are divided, and get their names. */
  private learn(warehouseAt: WarehouseAt) {
    if (this.known?.warehouseAt === warehouseAt) return this.known;
    const { materials = [] } = this.factory;
    const { shelves } = warehouseAt(0) ?? { shelves: [] };
    const columns = columnsOf(this.factory, { holds: 0, shelves, byExpress: [], boughtToday: [] }, 3 * this.bays);
    // Two thirds of the cans are there then: later it can be more.
    const aCan = this.colours.map((number) => shelves[number].m3 / ((2 / 3) * CANS * LEVELS));
    this.names.clear();
    columns.forEach(([from, until], number) => {
      if (from === until) return;
      const { x, wide } = this.partOf(number, columns);
      this.name(materials[number].name, x, wide);
    });
    const wide = this.colours.length * SMALL_BAY;
    if (wide > 0) this.name(materials[this.colours[0]].name, this.paint + wide / 2, wide);
    this.known = { warehouseAt, columns, aCan };
    return this.known;
  }

  /** The middle of the shelves of one material, and how wide they are. */
  private partOf(number: number, columns: [number, number][]): { x: number; wide: number } {
    const bay = this.colours.indexOf(number);
    if (bay >= 0) return { x: this.paint + (bay + 0.5) * SMALL_BAY, wide: SMALL_BAY };
    const [from, until] = columns[number];
    if (from === until) return { x: this.middle, wide: 0 }; // too little of it for a place of its own
    const [[one], [other]] = [this.spot(from * LEVELS), this.spot((until - 1) * LEVELS)];
    return { x: (one + other) / 2, wide: other - one + WIDE };
  }

  /** On the wall above the shelves, in two lines where one would be too small. */
  private name(text: string, x: number, room: number): void {
    const middle = text.indexOf(" ", text.length / 3);
    const isLong = middle > 0 && text.length * LETTER > room;
    const lines = isLong ? [text.slice(0, middle), text.slice(middle + 1)] : [text];
    const signs = lines.map(written);
    const size = Math.min(0.42, ...signs.map(({ wide }) => room / wide));
    signs.forEach(({ mesh }, number) => {
      mesh.scale.setScalar(size);
      mesh.rotation.x = Math.PI / 2;
      const y = TOP + 0.13 + (isLong ? 0.055 - number * 0.11 : 0);
      mesh.position.set(x, y, warehouseOf(this.factory).back + 0.045);
      this.names.add(mesh);
    });
  }

  private edge(): void {
    const { left, right, back, front } = warehouseOf(this.factory);
    const [x, z] = [(left + right) / 2, (back + front) / 2];
    for (const [at, wide, deep] of [
      [[x, 0.01, back], right - left, 0.035],
      [[x, 0.01, front], right - left, 0.035],
      [[left, 0.01, z], 0.035, front - back],
      [[right, 0.01, z], 0.035, front - back],
    ] as [Spot, number, number][]) {
      this.crowds.add("edge", placed(at).scale(new THREE.Vector3(wide, 1, deep)));
    }
  }
}

/** Shelves of `bays` next to each other. `corner`: the lower left one of their front. */
function shelf(model: Model, [x, y, face]: Spot, bays: number, bay: number): void {
  if (bays === 0) return;
  const long = bays * bay + POST;
  for (let post = 0; post <= bays; post++) {
    for (const z of [face - 0.012, face - DEEP + 0.012]) {
      model.box("accent", [POST * 0.8, TOP + 0.02, 0.024], [x + post * bay + POST / 2, y, z]);
    }
  }
  for (let level = 0; level < LEVELS; level++) {
    const high = y + FOOT + level * HIGH;
    model
      .box("steel", [long, 0.022, 0.016], [x + long / 2, high - 0.022, face - 0.008])
      .box("soft", [long, 0.006, DEEP - 0.04], [x + long / 2, high - 0.006, face - DEEP / 2]);
  }
}

/** Where the truck is unloaded. */
function door(model: Model, x: number, z: number): void {
  for (const side of [-1, 1]) {
    model
      .box("accent", [0.07, 0.66, 0.07], [x + 0.035, 0, z + side * 0.29])
      .box("rubber", [0.03, 0.12, 0.07], [x - 0.012, -0.05, z + side * 0.17]);
  }
  model
    .box("accent", [0.07, 0.08, 0.65], [x + 0.035, 0.64, z])
    .box("shell", [0.34, 0.025, 0.72], [x - 0.08, 0.72, z])
    .box("steel", [0.2, 0.012, 0.36], [x + 0.08, 0.002, z]);
}

const pallet = () =>
  new Model()
    .box("wood", [0.18, 0.012, 0.2], [0, 0.012, 0])
    .box("wood", [0.03, 0.012, 0.2], [-0.07, 0, 0])
    .box("wood", [0.03, 0.012, 0.2], [0.07, 0, 0]);

function tubes(model: Model): Model {
  for (let row = 0; row < 3; row++) {
    for (let n = 0; n < 4; n++) {
      const [y, z] = [0.045 + row * 0.04, 0.066 - n * 0.044];
      model.rod("steel", [-0.09, y, z], [0.09, y, z], 0.02, 8);
    }
  }
  for (const x of [-0.05, 0.05]) model.box("dark", [0.012, 0.125, 0.186], [x, 0.024, 0]);
  return model;
}

function wheels(model: Model): Model {
  for (const z of [0.075, 0.02, -0.035]) {
    model
      .ring("rubber", 0.068, 0.009, [0, 0.1, z])
      .disc("soft", 0.062, 0.004, [0, 0.1, z], "z", 14)
      .disc("dark", 0.013, 0.02, [0, 0.1, z], "z", 8);
  }
  return model;
}

function crate(model: Model): Model {
  return model
    .box("wood", [0.165, 0.12, 0.18], [0, 0.024, 0])
    .disc("dark", 0.048, 0.006, [0, 0.084, 0.091], "z", 14)
    .gear("steel", 0.045, 10, 0.008, [0, 0.084, 0.096], 0.2);
}

function battery(model: Model): Model {
  return model
    .box("dark", [0.16, 0.125, 0.18], [0, 0.024, 0])
    .box("shirt", [0.162, 0.022, 0.182], [0, 0.105, 0])
    .box("light", [0.05, 0.03, 0.004], [0, 0.055, 0.091]);
}

function cartons(model: Model): Model {
  return model
    .box("belt", [0.165, 0.07, 0.18], [0, 0.024, 0])
    .box("belt", [0.15, 0.055, 0.17], [-0.004, 0.094, 0], [0, 0.08, 0])
    .box("soft", [0.03, 0.071, 0.182], [0, 0.024, 0]);
}

const can = (): Shape =>
  new Model()
    .disc("plain", 0.031, 0.1, [0, 0.05, 0], "y", 14)
    .disc("soft", 0.033, 0.01, [0, 0.1, 0], "y", 14)
    .disc("plain", 0.031, 0.1, [0, 0.05, -0.08], "y", 10)
    .done();

/** It stands with its back to the door, so its front looks to the left. */
function truck(): Shape {
  const model = new Model()
    .box("shell", [1.2, 0.46, 0.42], [-0.6, 0.13, 0])
    .box("accent", [1.202, 0.07, 0.422], [-0.6, 0.18, 0])
    .box("dark", [1.52, 0.06, 0.3], [-0.78, 0.07, 0])
    .box("accent", [0.27, 0.32, 0.39], [-1.39, 0.09, 0])
    .box("accent", [0.2, 0.1, 0.36], [-1.36, 0.4, 0], [0, 0, 0.16])
    .box("dark", [0.01, 0.13, 0.33], [-1.526, 0.25, 0])
    .box("dark", [0.012, 0.44, 0.38], [0, 0.14, 0]);
  for (const side of [-1, 1]) {
    model
      .box("dark", [0.13, 0.12, 0.006], [-1.4, 0.26, side * 0.196])
      .box("light", [0.008, 0.035, 0.07], [-1.528, 0.13, side * 0.13]);
    for (const x of [-0.2, -0.38, -1.3]) {
      model
        .disc("rubber", 0.075, 0.06, [x, 0.075, side * 0.18], "z", 18)
        .disc("steel", 0.036, 0.064, [x, 0.075, side * 0.18], "z", 12);
    }
  }
  return model.done();
}
