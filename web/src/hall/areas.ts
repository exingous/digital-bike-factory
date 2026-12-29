// The waiting areas: a place for each bike, an orange edge if all are taken, and a desk with the
// orders that nobody has started.

import * as THREE from "three";
import type { Area } from "../day.ts";
import type { Factory } from "../simulator.ts";
import { COLOURS, FLOOR, TROUBLE } from "./colours.ts";
import { type Moment, type Places, SHELF } from "./moment.ts";
import {
  Crowds,
  type Materials,
  Model,
  placed,
  type Shape,
  type Spot,
  solidThing,
} from "./shapes.ts";

const MOST_SHEETS = 40;
const colour = new THREE.Color();

export class Areas {
  readonly group: THREE.Group;
  private readonly crowds: Crowds;
  private readonly factory: Factory;
  private readonly places: Places;

  constructor(factory: Factory, places: Places, materials: Materials) {
    this.factory = factory;
    this.places = places;
    this.crowds = new Crowds(materials);
    this.group = this.crowds.group;
    const sides = 4 * factory.areas.length;
    const box = (size: Spot, high = 0) => new Model().box("plain", size, [0, high, 0]).done();
    this.crowds.make("edge", box([0.96, 0.004, 0.022], 0.005), sides, false);
    this.crowds.make("thick edge", box([1, 0.035, 0.05]), sides);
    // More than there are places wait only after a breakdown, and then only a few.
    const slots = factory.numbers.places.reduce((sum: number, own) => sum + (own ?? 0), 0);
    const size = places.size;
    const line = box([0.3 * size, 0.003, 0.02 * size], 0.006);
    this.crowds.make("place", line, slots + 20 * factory.areas.length, false);
    this.group.add(solidThing(shelves(places), materials));
    this.crowds.make("sheet", box([0.15, 0.016, 0.2]), MOST_SHEETS);
    const desk = new Model()
      .box("wood", [0.84, 0.026, 0.4], [0, 0.17, 0])
      .box("shell", [0.2, 0.17, 0.34], [-0.28, 0, 0])
      .box("shell", [0.2, 0.17, 0.34], [0.28, 0, 0]);
    this.crowds.make("desk", desk.done(), 1);
  }

  draw({ floor, heat }: Moment): void {
    this.crowds.empty();
    floor.areas.forEach((area, number) => {
      this.edge(area.full && !heat, number);
      if (this.factory.numbers.places[number] === null) {
        this.desk(area, number);
        return;
      }
      const slots = this.places.slotsOf(number, floor);
      for (let slot = 0; slot < slots; slot++) {
        // Dark: kept for a bike that is on its way.
        colour.set(area.slots[slot] === "kept" ? COLOURS.accent : FLOOR.line);
        this.crowds.add("place", placed(this.places.slotAt(number, slot, slots)), colour);
      }
    });
    this.crowds.show();
  }

  private edge(full: boolean, number: number): void {
    const [x, z] = this.places.areas[number];
    for (const [dx, dz, turn] of [
      [0, 0.47, 0],
      [0, -0.47, 0],
      [0.47, 0, Math.PI / 2],
      [-0.47, 0, Math.PI / 2],
    ]) {
      const place = placed([x + dx, 0, z + dz], turn);
      this.crowds.add(full ? "thick edge" : "edge", place, colour.set(full ? TROUBLE : FLOOR.line));
    }
  }

  /** Four piles of paper, a sheet for two orders. */
  private desk({ onPaper }: Area, number: number): void {
    const [x, z] = this.places.areas[number];
    this.crowds.add("desk", placed([x, 0, z]));
    const sheets = Math.min(Math.ceil(onPaper / 2), MOST_SHEETS);
    for (let sheet = 0; sheet < sheets; sheet++) {
      const at: Spot = [x - 0.29 + (sheet % 4) * 0.19, 0.198 + Math.floor(sheet / 4) * 0.017, z];
      this.crowds.add("sheet", placed(at, 0.12 * Math.sin(sheet * 7.7)));
    }
  }
}

/** For the bikes that stand above others. */
function shelves(places: Places): Shape {
  const model = new Model();
  places.areas.forEach(([x, z], area) => {
    const above = places.shelvesOf(area) - 1;
    if (above < 1) return;
    const high = above * SHELF;
    for (const side of [-0.455, -0.155, 0.155, 0.455]) {
      for (const end of [-0.44, 0, 0.44]) {
        model.rod("accent", [x + side, 0, z + end], [x + side, high + 0.12, z + end], 0.009, 6);
      }
      for (let shelf = 1; shelf <= above; shelf++) {
        model.box("steel", [0.014, 0.012, 0.9], [x + side, shelf * SHELF - 0.012, z]);
      }
    }
  });
  return model.done();
}
