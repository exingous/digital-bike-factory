// The van that brings an express part. It stops outside the door "In", and leaves after a while.

import type * as THREE from "three";
import type { Moves } from "../moves.ts";
import type { Factory } from "../simulator.ts";
import { boundsOf, middleOf } from "./building.ts";
import type { Moment } from "./moment.ts";
import { Crowd, type Materials, Model, placed, type Shape } from "./shapes.ts";

const STAYS = 15; // minutes
const DRIVES = 4; // minutes, until it is out of sight
const FAR = 13; // squares

export class Van {
  readonly group: THREE.Group;
  private readonly crowd: Crowd;
  private readonly stop: [x: number, z: number];
  private moves?: Moves;
  private arrivals: number[] = [];

  constructor(factory: Factory, materials: Materials) {
    this.crowd = new Crowd(van(), materials, 1);
    this.group = this.crowd.group;
    // Between the door and the tubes: whoever comes to work walks past it.
    this.stop = [boundsOf(factory).left - 0.88, middleOf(factory, "IN")[1] - 0.42];
  }

  draw({ moves, now }: Moment): void {
    if (moves !== this.moves) {
      this.moves = moves;
      this.arrivals = moves.repairs
        .flat()
        .flatMap(({ express, partArrives }) => (express ? [partArrives] : []));
    }
    // Two that would meet at the door are one van, which waits longer.
    const away = Math.min(...this.arrivals.map((minute) => minutesAway(minute, now)));
    this.crowd.empty();
    if (away < DRIVES) {
      const [x, z] = this.stop;
      this.crowd.add(placed([x - FAR * (away / DRIVES) ** 2, -0.1, z]));
    }
    this.crowd.show();
  }
}

/** 0 while it stands at the door. */
const minutesAway = (arrives: number, now: number) =>
  Math.max(arrives - now, now - arrives - STAYS, 0);

function van(): Shape {
  const model = new Model()
    .box("shell", [0.66, 0.33, 0.36], [-0.16, 0.07, 0]) // for the parts
    .box("shell", [0.34, 0.15, 0.36], [0.31, 0.07, 0]) // the engine
    .box("shell", [0.2, 0.17, 0.33], [0.24, 0.2, 0]) // the driver
    .box("glass", [0.012, 0.17, 0.29], [0.37, 0.2, 0], [0, 0, 0.42])
    .box("accent", [0.6, 0.07, 0.37], [-0.16, 0.2, 0])
    .box("dark", [0.96, 0.03, 0.34], [0, 0.05, 0]);
  for (const side of [-1, 1]) {
    model
      .box("dark", [0.11, 0.09, 0.006], [0.25, 0.25, side * 0.166])
      .box("light", [0.008, 0.035, 0.06], [0.481, 0.14, side * 0.13]);
    for (const x of [-0.3, 0.29]) {
      model
        .disc("rubber", 0.07, 0.05, [x, 0.07, side * 0.165], "z")
        .disc("steel", 0.035, 0.054, [x, 0.07, side * 0.165], "z");
    }
  }
  return model.done();
}
