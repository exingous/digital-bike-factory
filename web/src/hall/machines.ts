// One shape of its own for the machines of each step. A machine stands in the middle of its square,
// at most 0.45 to each side. Its open side is the front (z), so one sees the bike in it. What stands
// high behind the bike comes after `back()`: it gets see-through for somebody who looks from behind.

import type * as THREE from "three";
import type { Role } from "./colours.ts";
import { Model, placed, type Shape, type Spot } from "./shapes.ts";

export type MachineModel = {
  shape: Shape;
  /** Parts that move while it works. `turned` counts the seconds of work, and `share` says how far the
   * job is, from 0 to 1. */
  movers: { shape: Shape; places: (turned: number, share: number) => THREE.Matrix4[] }[];
  bike: { at: Spot; held?: boolean }; // held: the bike needs no stand of its own
  /** Only a large machine has several, each on its own place. */
  bikes?: (place: number, share: number, turned: number) => BikeOn;
  sparks?: (turned: number, share: number) => Spot[]; // where they fly from
  dust?: (turned: number, share: number) => Spot[];
  spray?: Spot; // where paint comes from
  rolls?: boolean; // the wheels of the bike turn
  colour?: { wall: Shape; drum: Shape; at: Spot }; // show the colour that is in the machine
};

/** Where a bike is on a machine, and how far it is itself, from 0 to 1. */
export type BikeOn = { at: Spot; turn?: number; size?: number; done: number };

const usual = {
  bike: { at: [0.09, 0, 0.17] as Spot },
  movers: [],
};
const TURN = 2 * Math.PI;

/** By the name of the step in data/factory.json. */
export const MACHINES: Record<string, () => MachineModel> = {
  Cut: cut,
  Bend: bend,
  Weld: weld,
  Sand: sand,
  Paint: paintCabin,
  Decals: decals,
  Wheels: wheels,
  Drivetrain: drivetrain,
  Assemble: assemble,
  Test: test,
};

/** For a step that has no machine of its own here yet. */
export const plainBench = (): MachineModel => ({ ...usual, shape: bench(0.17).done() });

/** A solid work bench, `high` to its top. */
function bench(high: number, deep = 0.25, top: Role = "wood"): Model {
  return new Model()
    .box("dark", [0.8, 0.03, deep - 0.05], [0, 0, -0.29])
    .box("shell", [0.84, high - 0.05, deep - 0.02], [0, 0.025, -0.29])
    .box(top, [0.86, 0.028, deep], [0, high - 0.028, -0.29]);
}

/** Long tubes on rollers, and a big round saw blade that goes down and up. */
function cut(): MachineModel {
  const table = bench(0.17, 0.24, "steel");
  for (let roller = 0; roller < 8; roller++) {
    const x = -0.38 + roller * 0.108;
    table.rod("soft", [x, 0.175, -0.39], [x, 0.175, -0.19], 0.014);
  }
  for (const [z, end] of [
    [-0.35, 0.36],
    [-0.31, 0.42],
    [-0.27, 0.3],
    [-0.23, 0.39],
  ]) {
    table.rod("steel", [-0.46, 0.203, z], [end, 0.203, z], 0.0145);
  }
  table
    .box("accent", [0.13, 0.13, 0.09], [0.2, 0.24, -0.37], [0, -0.6, 0])
    .rod("dark", [0.2, 0.16, -0.41], [0.2, 0.33, -0.39], 0.026)
    .loop("accent", [0, 0.165, 0.03, 0.05], [0.13, 0.33, -0.27], [0, -0.6, 0]);
  const blade = new Model()
    .gear("steel", 0.15, 22, 0.01, [0, 0, 0], 0.13)
    .disc("dark", 0.045, 0.03, [0, 0, 0], "z", 16)
    .box("dark", [0.2, 0.012, 0.012], [0, -0.006, 0.002]);
  const down = (turned: number) => 0.33 - 0.0275 * (1 - Math.cos(turned * 1.6));
  const places = (turned: number) => [placed([0.13, down(turned), -0.27], -0.6, 1, 0, turned * 9)];
  return { ...usual, shape: table.done(), movers: [{ shape: blade.done(), places }] };
}

/** A round table with a tube bent around its middle, and a long arm that swings. */
function bend(): MachineModel {
  const tube: Spot[] = [
    [-0.43, 0.262, -0.345],
    [-0.2, 0.262, -0.345],
    [0.02, 0.262, -0.342],
    [0.11, 0.262, -0.295],
    [0.125, 0.262, -0.2],
    [0.06, 0.262, -0.09],
    [-0.02, 0.262, 0],
  ];
  const table = new Model()
    .box("dark", [0.62, 0.03, 0.36], [0.02, 0, -0.24])
    .box("shell", [0.66, 0.16, 0.4], [0.02, 0.025, -0.24])
    .disc("accent", 0.215, 0.045, [0.02, 0.205, -0.24])
    .disc("steel", 0.085, 0.07, [0.02, 0.255, -0.24])
    .disc("dark", 0.03, 0.09, [0.02, 0.265, -0.24], "y", 14)
    .pipe("steel", tube, 0.0165, 30)
    .box("dark", [0.08, 0.06, 0.05], [-0.27, 0.185, -0.375]);
  const arm = new Model()
    .box("shirt", [0.36, 0.035, 0.06], [0.15, 0.31, 0])
    .disc("dark", 0.035, 0.05, [0, 0.325, 0], "y", 16)
    .disc("steel", 0.032, 0.09, [0.125, 0.285, 0], "y", 16)
    .rod("dark", [0.32, 0.34, 0], [0.32, 0.4, 0], 0.012)
    .ball("dark", 0.022, [0.32, 0.41, 0]);
  const places = (turned: number) => [
    placed([0.02, 0, -0.24], 0.5 - 0.75 * (1 - Math.cos(turned * 1.4))),
  ];
  return { ...usual, shape: table.done(), movers: [{ shape: arm.done(), places }] };
}

/** A table behind curtains one can look through, and two bottles of gas. */
function weld(): MachineModel {
  const cable: Spot[] = [
    [-0.06, 0.24, -0.2],
    [0.02, 0.215, -0.13],
    [0.14, 0.2, -0.16],
    [0.12, 0.23, -0.04],
  ];
  const place = new Model()
    .box("steel", [0.5, 0.03, 0.24], [0.02, 0.17, -0.24])
    .box("shell", [0.2, 0.17, 0.2], [-0.12, 0, -0.24])
    .box("dark", [0.05, 0.17, 0.2], [0.22, 0, -0.24])
    .box("accent", [0.17, 0.14, 0.13], [-0.13, 0.2, -0.27])
    .disc("light", 0.02, 0.01, [-0.1, 0.28, -0.202], "z", 14)
    .pipe("rubber", cable, 0.009);
  for (const [x, colour] of [
    [0.3, "shirt"],
    [-0.35, "soft"],
  ] as const) {
    place
      .rod(colour, [x, 0, -0.33], [x, 0.29, -0.33], 0.052, 16)
      .ball(colour, 0.052, [x, 0.29, -0.33], [1, 0.8, 1])
      .rod("dark", [x, 0.32, -0.33], [x, 0.36, -0.33], 0.017);
  }
  place
    .back()
    .rod("dark", [-0.42, 0, -0.42], [-0.42, 0.46, -0.42], 0.012)
    .rod("dark", [0.42, 0, -0.42], [0.42, 0.46, -0.42], 0.012)
    .rod("dark", [0.42, 0, 0.02], [0.42, 0.46, 0.02], 0.012)
    .rod("dark", [-0.42, 0.46, -0.42], [0.42, 0.46, -0.42], 0.012)
    .rod("dark", [0.42, 0.46, -0.42], [0.42, 0.46, 0.02], 0.012);
  for (let strip = 0; strip < 7; strip++) {
    const at: Spot = [-0.355 + strip * 0.118, 0.05, -0.42 + (strip % 2) * 0.012];
    place.box("glass", [0.112, 0.4, 0.008], at);
  }
  for (let strip = 0; strip < 3; strip++) {
    const at: Spot = [0.42 - (strip % 2) * 0.012, 0.05, -0.34 + strip * 0.138];
    place.box("glass", [0.008, 0.4, 0.13], at);
  }
  return { ...usual, shape: place.done(), sparks: () => [[0.02, 0.17, 0.19]] };
}

/** A wide belt around two rollers, and a thick hose that takes the dust away. */
function sand(): MachineModel {
  const middle: Spot = [-0.02, 0.29, -0.26];
  const [long, radius, lean] = [0.36, 0.088, 0.3];
  const hose: Spot[] = [
    [0.36, 0.25, -0.3],
    [0.36, 0.42, -0.3],
    [0.26, 0.47, -0.32],
    [0.14, 0.42, -0.34],
  ];
  const machine = new Model()
    .box("dark", [0.44, 0.03, 0.26], [-0.02, 0, -0.27])
    .box("shell", [0.36, 0.17, 0.2], [-0.03, 0.02, -0.27])
    .box("accent", [0.3, 0.09, 0.12], [-0.02, 0.18, -0.27], [0, 0, lean])
    .loop("belt", [long, radius, 0.014, 0.2], middle, [0, 0, lean])
    .rod("accent", [0.36, 0.02, -0.3], [0.36, 0.24, -0.3], 0.078, 20)
    .disc("dark", 0.084, 0.03, [0.36, 0.25, -0.3], "y", 22)
    .pipe("soft", hose, 0.034, 24);
  for (const at of [
    [0.152, 0.343, -0.26],
    [-0.192, 0.237, -0.26],
  ] as Spot[]) {
    machine.disc("steel", 0.07, 0.19, at, "z").disc("dark", 0.022, 0.215, at, "z", 12);
  }
  const seam = new Model().box("dark", [0.02, 0.006, 0.202], [0, 0, 0]);

  /** A mark on the belt after this share of the way around it. */
  const onBelt = (share: number): THREE.Matrix4 => {
    const bow = Math.PI * radius; // the way around one roller
    let way = (share % 1) * 2 * (long + bow);
    const isBelow = way >= long + bow;
    if (isBelow) way -= long + bow; // the lower half is the upper one, turned by half a turn
    const angle = Math.max((way - long) / radius, 0);
    const x = Math.min(way, long) - long / 2 + Math.sin(angle) * radius;
    const [y, side] = [Math.cos(angle) * radius, isBelow ? -1 : 1];
    const [cos, sin] = [Math.cos(lean) * side, Math.sin(lean) * side];
    const at: Spot = [middle[0] + x * cos - y * sin, middle[1] + x * sin + y * cos, middle[2]];
    return placed(at, 0, 1, 0, lean - angle);
  };
  const places = (turned: number) =>
    [0, 0.2, 0.4, 0.6, 0.8].map((start) => onBelt(start + turned * 0.45));
  return { ...usual, shape: machine.done(), movers: [{ shape: seam.done(), places }] };
}

/** A cabin of glass. Its back wall and the drum on it show the colour that is in the machine. */
function paintCabin(): MachineModel {
  const cabin = new Model()
    .box("soft", [0.88, 0.025, 0.62], [0, 0, -0.12])
    .box("accent", [0.88, 0.03, 0.025], [0, 0.41, 0.19])
    .rod("accent", [-0.425, 0.02, 0.19], [-0.425, 0.42, 0.19], 0.014)
    .rod("accent", [0.425, 0.02, 0.19], [0.425, 0.42, 0.19], 0.014)
    .box("accent", [0.025, 0.03, 0.6], [-0.425, 0.41, -0.11])
    .box("accent", [0.025, 0.03, 0.6], [0.425, 0.41, -0.11])
    .box("glass", [0.012, 0.37, 0.57], [0.425, 0.025, -0.12])
    .box("glass", [0.012, 0.37, 0.57], [-0.425, 0.025, -0.12])
    .rod("dark", [-0.4, 0.39, 0], [0.4, 0.39, 0], 0.009)
    .rod("dark", [0.02, 0.39, 0], [0.02, 0.27, 0], 0.005)
    .rod("dark", [0.2, 0.39, 0], [0.2, 0.27, 0], 0.005)
    .back()
    .box("shell", [0.88, 0.41, 0.03], [0, 0.02, -0.42])
    .box("shell", [0.88, 0.04, 0.09], [0, 0.4, -0.39])
    .rod("soft", [0.24, 0.41, -0.34], [0.24, 0.51, -0.34], 0.062, 20)
    .disc("dark", 0.071, 0.02, [0.24, 0.51, -0.34], "y", 22);
  for (const x of [-0.2, 0]) cabin.box("light", [0.15, 0.012, 0.05], [x, 0.39, -0.38]);
  return {
    ...usual,
    shape: cabin.done(),
    bike: { at: [0.09, 0.05, 0.02], held: true },
    spray: [-0.16, 0.2, 0.16],
    colour: {
      wall: new Model().back().box("plain", [0.82, 0.34, 0.012], [0, 0, 0]).done(),
      drum: new Model()
        .back()
        .rod("plain", [-0.3, 0.43, -0.36], [-0.3, 0.51, -0.36], 0.05, 18)
        .done(),
      at: [0, 0.05, -0.4],
    },
  };
}

/** A reel of stickers that runs over a table to a second one. */
function decals(): MachineModel {
  const table = bench(0.16, 0.28)
    .rod("dark", [-0.27, 0.16, -0.34], [-0.27, 0.34, -0.34], 0.018)
    .rod("dark", [0.27, 0.16, -0.34], [0.27, 0.27, -0.34], 0.018)
    .box("plain", [0.44, 0.006, 0.09], [0, 0.166, -0.23])
    .box("accent", [0.05, 0.004, 0.045], [-0.17, 0.172, -0.23])
    .box("shirt", [0.05, 0.004, 0.045], [-0.07, 0.172, -0.23])
    .box("accent", [0.05, 0.004, 0.045], [0.13, 0.172, -0.23])
    .box("accent", [0.09, 0.11, 0.17], [0.03, 0.18, -0.26])
    .box("dark", [0.1, 0.02, 0.175], [0.03, 0.27, -0.26]);
  const reel = (radius: number, at: Spot, speed: number) => {
    const roll = new Model()
      .back()
      .loop("plain", [0, radius, radius * 0.35, 0.075], [0, 0, 0])
      .loop("accent", [0, radius * 0.66, radius * 0.3, 0.085], [0, 0, 0]);
    for (let bar = 0; bar < 3; bar++) {
      roll.box("shirt", [radius * 0.7, 0.014, 0.09], [0, -0.007, 0], [0, 0, (bar * TURN) / 6]);
    }
    const places = (turned: number) => [placed(at, 0, 1, 0, -turned * speed)];
    return { shape: roll.done(), places };
  };
  const movers = [reel(0.135, [-0.27, 0.35, -0.29], 1.3), reel(0.085, [0.27, 0.28, -0.29], 2)];
  return { ...usual, shape: table.done(), movers };
}

/** A rail with finished wheels, and one that turns between two arms. */
function wheels(): MachineModel {
  const wheel = (shape: Model, [x, y, z]: Spot, radius: number): Model => {
    shape
      .ring("rubber", radius, 0.0155, [x, y, z])
      .ring("steel", radius - 0.02, 0.006, [x, y, z])
      .disc("steel", 0.016, 0.05, [x, y, z], "z", 12);
    for (let spoke = 0; spoke < 4; spoke++) {
      const angle = (spoke * TURN) / 8;
      const [dx, dy] = [Math.cos(angle) * radius * 0.86, Math.sin(angle) * radius * 0.86];
      shape.rod("steel", [x - dx, y - dy, z], [x + dx, y + dy, z], 0.003, 4);
    }
    return shape;
  };
  const rack = new Model()
    .box("dark", [0.86, 0.025, 0.12], [0, 0, -0.36])
    .box("dark", [0.14, 0.02, 0.1], [0.34, 0, -0.13])
    .rod("steel", [0.34, 0, -0.165], [0.34, 0.16, -0.165], 0.01)
    .rod("steel", [0.34, 0, -0.095], [0.34, 0.16, -0.095], 0.01)
    .rod("accent", [-0.41, 0, -0.36], [-0.41, 0.47, -0.36], 0.018)
    .rod("accent", [0.41, 0, -0.36], [0.41, 0.47, -0.36], 0.018)
    .back()
    .rod("accent", [-0.41, 0.465, -0.36], [0.41, 0.465, -0.36], 0.018)
    .rod("dark", [-0.41, 0.2, -0.36], [0.41, 0.2, -0.36], 0.011);
  [-0.29, -0.095, 0.1, 0.295].forEach((x, n) => {
    wheel(rack, [x, 0.33, -0.335 + (n % 2) * 0.05], 0.108);
  });
  const turning = {
    shape: wheel(new Model(), [0, 0, 0], 0.108).done(),
    places: (turned: number) => [placed([0.34, 0.16, -0.13], 0, 1, 0, turned * 5)],
  };
  return { ...usual, shape: rack.done(), bike: { at: [0.06, 0, 0.2] }, movers: [turning] };
}

/** A large and a small gear with a chain around them. */
function drivetrain(): MachineModel {
  const [big, small]: Spot[] = [
    [-0.15, 0.33, -0.33],
    [0.23, 0.33, -0.33],
  ];
  const [bigRadius, smallRadius] = [0.128, 0.062];
  const board = bench(0.15)
    .back()
    .box("accent", [0.76, 0.34, 0.025], [0, 0.16, -0.38])
    .box("dark", [0.8, 0.022, 0.04], [0, 0.49, -0.38]);
  // The chain touches both gears, above and below.
  const tilt = Math.asin((bigRadius - smallRadius) / (small[0] - big[0]));
  for (const up of [-1, 1]) {
    const touch = ([x, y, z]: Spot, radius: number): Spot => [
      x + Math.sin(tilt) * radius,
      y + up * Math.cos(tilt) * radius,
      z,
    ];
    board.rod("dark", touch(big, bigRadius), touch(small, smallRadius), 0.011, 6);
  }
  const chainring = new Model()
    .back()
    .gear("steel", 0.138, 20, 0.016, [0, 0, 0], 0.12)
    .disc("dark", 0.036, 0.04, [0, 0, 0], "z", 16);
  for (let hole = 0; hole < 5; hole++) {
    const angle = (hole / 5) * TURN;
    const at: Spot = [Math.cos(angle) * 0.077, Math.sin(angle) * 0.077, 0];
    chainring.disc("accent", 0.026, 0.02, at, "z", 14);
  }
  const cog = new Model()
    .back()
    .gear("steel", 0.07, 11, 0.016, [0, 0, 0], 0.2)
    .disc("dark", 0.024, 0.04, [0, 0, 0], "z", 14)
    .box("dark", [0.08, 0.012, 0.018], [0, -0.006, 0]);
  const quicker = bigRadius / smallRadius;
  const movers = [
    {
      shape: chainring.done(),
      places: (turned: number) => [placed(big, 0, 1, 0, -turned * 1.5)],
    },
    {
      shape: cog.done(),
      places: (turned: number) => [placed(small, 0, 1, 0, -turned * 1.5 * quicker)],
    },
  ];
  return { ...usual, shape: board.done(), movers };
}

/** A wall of tools, and a stand that holds the bike up. */
function assemble(): MachineModel {
  const wall = -0.375;
  const place = bench(0.17, 0.22)
    .box("dark", [0.17, 0.08, 0.1], [0.28, 0.17, -0.29])
    .box("shirt", [0.17, 0.03, 0.1], [0.28, 0.25, -0.29])
    .box("dark", [0.2, 0.02, 0.16], [0.02, 0, 0.08])
    .rod("steel", [0.02, 0, 0.09], [0.02, 0.4, 0.09], 0.014)
    .box("accent", [0.05, 0.05, 0.06], [0.02, 0.36, 0.115])
    .back()
    .box("accent", [0.86, 0.32, 0.025], [0, 0.19, -0.4])
    // A spanner,
    .box("shell", [0.024, 0.15, 0.016], [-0.34, 0.27, wall])
    .ring("shell", 0.026, 0.01, [-0.34, 0.435, wall])
    .ring("shell", 0.018, 0.009, [-0.34, 0.26, wall])
    // a hammer,
    .box("wood", [0.02, 0.17, 0.016], [-0.22, 0.25, wall])
    .box("steel", [0.09, 0.04, 0.026], [-0.22, 0.415, wall])
    // two screwdrivers,
    .box("shirt", [0.028, 0.07, 0.022], [-0.1, 0.38, wall])
    .rod("steel", [-0.1, 0.38, wall], [-0.1, 0.27, wall], 0.006)
    .box("shirt", [0.028, 0.07, 0.022], [-0.02, 0.38, wall])
    .rod("steel", [-0.02, 0.38, wall], [-0.02, 0.29, wall], 0.006)
    // a pump and a roll of tape.
    .rod("shell", [0.09, 0.27, wall], [0.09, 0.42, wall], 0.018)
    .box("dark", [0.075, 0.018, 0.022], [0.09, 0.425, wall])
    .ring("shell", 0.045, 0.009, [0.24, 0.4, wall]);
  return { ...usual, shape: place.done(), bike: { at: [0.085, 0.13, 0.13], held: true } };
}

/** The bike runs on rollers, in front of a big dial. */
function test(): MachineModel {
  const middle: Spot = [0.05, 0.38, -0.308]; // of the dial
  const angleOf = (share: number) => (1.2 - 1.4 * share) * Math.PI;
  const place = new Model()
    .box("dark", [0.62, 0.055, 0.2], [0.09, 0, 0.15])
    .box("shell", [0.56, 0.02, 0.24], [0.09, 0, 0.15])
    .box("dark", [0.3, 0.03, 0.18], [0.05, 0, -0.33])
    .box("shell", [0.17, 0.27, 0.13], [-0.31, 0, -0.33])
    .box("light", [0.13, 0.08, 0.01], [-0.31, 0.165, -0.263])
    .box("dark", [0.15, 0.02, 0.14], [-0.31, 0.265, -0.33]);
  for (const x of [-0.07, 0, 0.2, 0.28]) {
    place.rod("steel", [x, 0.055, 0.07], [x, 0.055, 0.23], 0.022, 12);
  }
  place
    .back()
    .rod("accent", [0.05, 0, -0.33], [0.05, 0.28, -0.34], 0.03, 14)
    .disc("accent", 0.182, 0.05, [0.05, 0.385, -0.345], "z", 36)
    .disc("shell", 0.16, 0.052, [0.05, 0.385, -0.341], "z", 36);
  for (let tick = 0; tick < 9; tick++) {
    const angle = angleOf(tick / 8);
    const at: Spot = [0.05 + Math.cos(angle) * 0.128, 0.38 + Math.sin(angle) * 0.128, -0.313];
    place.box(tick > 6 ? "accent" : "dark", [0.03, 0.01, 0.006], at, [0, 0, angle]);
  }
  const needle = new Model()
    .back()
    .box("dark", [0.125, 0.014, 0.008], [0.05, -0.007, 0])
    .disc("dark", 0.018, 0.014, [0, 0, 0], "z", 14);
  const speed = (turned: number) => Math.min(turned / 3, 0.72 + 0.05 * Math.sin(turned * 3));
  const places = (turned: number) => [placed(middle, 0, 1, 0, angleOf(speed(turned)))];
  return {
    ...usual,
    shape: place.done(),
    bike: { at: [0.09, 0.066, 0.15] },
    rolls: true,
    movers: [{ shape: needle.done(), places }],
  };
}
