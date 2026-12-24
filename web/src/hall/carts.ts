// The carts that drive along the aisles. They need nobody to push them.

import type * as THREE from "three";
import { type Cart, cartsAt } from "../carts.ts";
import { latest, type Ride } from "../moves.ts";
import type { Factory } from "../simulator.ts";
import { Crowd, type Materials, Model, placed } from "./shapes.ts";

export class Carts {
  readonly group: THREE.Group;
  private readonly crowd: Crowd;
  private readonly factory: Factory;
  private readonly headings: number[] = [];

  constructor(factory: Factory, materials: Materials) {
    this.factory = factory;
    const shape = new Model()
      .box("accent", [0.5, 0.05, 0.21], [0, 0.022, 0])
      .box("shell", [0.46, 0.014, 0.17], [0, 0.07, 0])
      .box("light", [0.008, 0.02, 0.13], [0.251, 0.036, 0])
      .rod("rubber", [0.15, 0.028, -0.095], [0.15, 0.028, 0.095], 0.028, 14)
      .rod("rubber", [-0.15, 0.028, -0.095], [-0.15, 0.028, 0.095], 0.028, 14);
    this.crowd = new Crowd(shape.done(), materials, factory.numbers.carts?.number ?? 0);
    this.group = this.crowd.group;
  }

  /** Which way each cart looks. It turns within a moment. Waiting carts stand side by side, across
   * the aisle: there is not enough room between them to stand along it. */
  turn(rides: Ride[][], now: number, seconds: number): number[] {
    const soon = now + 0.02;
    const places = cartsAt(this.factory, rides, now);
    const next = cartsAt(this.factory, rides, soon);
    rides.forEach((own, cart) => {
      const old = this.headings[cart] ?? 0;
      const ride = latest(own, now, ({ sent }) => sent);
      const [dx, dz] = [0, 1].map((axis) => next[cart].at[axis] - places[cart].at[axis]);
      let wanted = Math.sin(old) < 0 ? -Math.PI / 2 : Math.PI / 2;
      if (ride && soon < ride.arrives) wanted = dx || dz ? Math.atan2(-dz, dx) : old;
      const way = Math.atan2(Math.sin(wanted - old), Math.cos(wanted - old)); // the short way round
      this.headings[cart] = old + way * Math.min(seconds * 12, 1);
    });
    return this.headings;
  }

  draw(carts: Cart[], headings: number[]): void {
    this.crowd.empty();
    carts.forEach(({ at: [x, z] }, cart) => {
      this.crowd.add(placed([x, 0, z], headings[cart]));
    });
    this.crowd.show();
  }
}
