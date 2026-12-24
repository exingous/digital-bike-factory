// One shape of its own for each of the ten steps. A machine stands in the middle of its square,
// at most 0.44 to each side. Its open side is the front (z), so one sees the bike in it.

import type * as THREE from "three";
import type { Look } from "./looks.ts";
import { Model, placed, type Shape, type Spot } from "./shapes.ts";

/** A part that moves while the machine works. `turned` counts the seconds of work. */
type Mover = { shape: Shape; places: (turned: number) => THREE.Matrix4[] };

export type MachineModel = {
  shape: Shape;
  movers: Mover[];
  bike: { at: Spot; turn?: number; held?: boolean };
  worker: { at: Spot; turn: number };
  sparks?: Spot; // where welding sparks fly from
  spray?: Spot; // where paint comes from
  rolls?: boolean; // the wheels of the bike turn
  colour?: { wall: Shape; drum: Shape; at: Spot }; // show the colour that is in the machine
};

const WORKER = { at: [-0.33, 0, 0.27] as Spot, turn: 1.95 };
const BIKE: Spot = [0.09, 0, 0.17];

export function machineModels(look: Look): Record<string, MachineModel> {
  const model = () => new Model(look);

  /** A solid work bench, `high` to its top. */
  const bench = (high: number, wide = 0.84, deep = 0.25, top: "wood" | "steel" = "wood") =>
    model()
      .box("dark", [wide - 0.06, 0.03, deep - 0.05], [0, 0, -0.29])
      .box("shell", [wide - 0.02, high - 0.05, deep - 0.02], [0, 0.025, -0.29])
      .box(top, [wide, 0.028, deep], [0, high - 0.028, -0.29]);

  // Cut: long tubes on rollers, and a big round saw blade.
  const cut = bench(0.17, 0.86, 0.24, "steel");
  for (let roller = 0; roller < 8; roller++) {
    const x = -0.38 + roller * 0.108;
    cut.rod("soft", [x, 0.175, -0.39], [x, 0.175, -0.19], 0.014);
  }
  for (const [z, end] of [
    [-0.35, 0.36],
    [-0.31, 0.42],
    [-0.27, 0.3],
    [-0.23, 0.39],
  ]) {
    cut.rod("steel", [-0.46, 0.203, z], [end, 0.203, z], 0.0145);
  }
  cut
    .box("accent", [0.13, 0.13, 0.09], [0.2, 0.24, -0.37], [0, -0.6, 0])
    .rod("dark", [0.2, 0.16, -0.41], [0.2, 0.33, -0.39], 0.026)
    .loop("accent", 0.001, 0.165, 0.03, 0.05, [0.13, 0.33, -0.27], [0, -0.6, 0]);
  const blade = model()
    .gear("steel", 0.15, 22, 0.01, [0, 0, 0], 0.13)
    .disc("dark", 0.045, 0.03, [0, 0, 0], "z", 16)
    .box("dark", [0.02, 0.012, 0.012], [0.09, -0.006, 0.002])
    .box("dark", [0.02, 0.012, 0.012], [-0.09, -0.006, 0.002]);

  // Bend: a round table with a bent tube around a die, and a long arm that swings.
  const bend = model()
    .box("dark", [0.62, 0.03, 0.36], [0.02, 0, -0.24])
    .box("shell", [0.66, 0.16, 0.4], [0.02, 0.025, -0.24])
    .disc("accent", 0.215, 0.045, [0.02, 0.205, -0.24])
    .disc("steel", 0.085, 0.07, [0.02, 0.255, -0.24])
    .disc("dark", 0.03, 0.09, [0.02, 0.265, -0.24], "y", 14)
    .pipe(
      "steel",
      [
        [-0.43, 0.262, -0.345],
        [-0.2, 0.262, -0.345],
        [0.02, 0.262, -0.342],
        [0.11, 0.262, -0.295],
        [0.125, 0.262, -0.2],
        [0.06, 0.262, -0.09],
        [-0.02, 0.262, 0.0],
      ],
      0.0165,
      30,
    )
    .box("dark", [0.08, 0.06, 0.05], [-0.27, 0.185, -0.375]);
  const arm = model()
    .box("shirt", [0.36, 0.035, 0.06], [0.15, 0.31, 0])
    .disc("dark", 0.035, 0.05, [0, 0.325, 0], "y", 16)
    .disc("steel", 0.032, 0.09, [0.125, 0.285, 0], "y", 16)
    .rod("dark", [0.32, 0.34, 0], [0.32, 0.4, 0], 0.012)
    .ball("dark", 0.022, [0.32, 0.41, 0]);

  // Weld: a table behind curtains one can look through, gas bottles, and light.
  const weld = model()
    .rod("dark", [-0.42, 0, -0.42], [-0.42, 0.46, -0.42], 0.012)
    .rod("dark", [0.42, 0, -0.42], [0.42, 0.46, -0.42], 0.012)
    .rod("dark", [0.42, 0, 0.02], [0.42, 0.46, 0.02], 0.012)
    .rod("dark", [-0.42, 0.46, -0.42], [0.42, 0.46, -0.42], 0.012)
    .rod("dark", [0.42, 0.46, -0.42], [0.42, 0.46, 0.02], 0.012);
  for (let strip = 0; strip < 7; strip++) {
    weld.box(
      "glass",
      [0.112, 0.4, 0.008],
      [-0.355 + strip * 0.118, 0.05, -0.42 + (strip % 2) * 0.012],
    );
  }
  for (let strip = 0; strip < 3; strip++) {
    weld.box(
      "glass",
      [0.008, 0.4, 0.13],
      [0.42 - (strip % 2) * 0.012, 0.05, -0.34 + strip * 0.138],
    );
  }
  weld
    .box("steel", [0.5, 0.03, 0.24], [0.02, 0.17, -0.24])
    .box("shell", [0.2, 0.17, 0.2], [-0.12, 0, -0.24])
    .box("dark", [0.05, 0.17, 0.2], [0.22, 0, -0.24])
    .box("accent", [0.17, 0.14, 0.13], [-0.13, 0.2, -0.27])
    .disc("light", 0.02, 0.01, [-0.1, 0.28, -0.202], "z", 14)
    .pipe(
      "rubber",
      [
        [-0.06, 0.24, -0.2],
        [0.02, 0.215, -0.13],
        [0.14, 0.2, -0.16],
        [0.12, 0.23, -0.04],
      ],
      0.009,
    );
  for (const [x, colour] of [
    [0.3, "shirt"],
    [-0.35, "soft"],
  ] as const) {
    weld
      .rod(colour, [x, 0, -0.33], [x, 0.29, -0.33], 0.052, 16)
      .ball(colour, 0.052, [x, 0.29, -0.33], [1, 0.8, 1])
      .rod("dark", [x, 0.32, -0.33], [x, 0.36, -0.33], 0.017);
  }

  // Sand: a wide belt around two rollers, and a thick hose that takes the dust away.
  const lean = 0.3;
  const sand = model()
    .box("dark", [0.44, 0.03, 0.26], [-0.02, 0, -0.27])
    .box("shell", [0.36, 0.17, 0.2], [-0.03, 0.02, -0.27])
    .box("accent", [0.3, 0.09, 0.12], [-0.02, 0.18, -0.27], [0, 0, lean])
    .loop("belt", 0.36, 0.088, 0.014, 0.2, [-0.02, 0.29, -0.26], [0, 0, lean])
    .disc("steel", 0.07, 0.19, [0.152, 0.343, -0.26], "z")
    .disc("steel", 0.07, 0.19, [-0.192, 0.237, -0.26], "z")
    .disc("dark", 0.022, 0.215, [0.152, 0.343, -0.26], "z", 12)
    .disc("dark", 0.022, 0.215, [-0.192, 0.237, -0.26], "z", 12)
    .rod("accent", [0.36, 0.02, -0.3], [0.36, 0.24, -0.3], 0.078, 20)
    .disc("dark", 0.084, 0.03, [0.36, 0.25, -0.3], "y", 22)
    .pipe(
      "soft",
      [
        [0.36, 0.25, -0.3],
        [0.36, 0.42, -0.3],
        [0.26, 0.47, -0.32],
        [0.14, 0.42, -0.34],
      ],
      0.034,
      24,
    );
  const seam = model().box("dark", [0.02, 0.006, 0.202], [0, 0, 0]);
  /** Where a mark on the belt is, after this way around it. */
  const onBelt = (way: number): THREE.Matrix4 => {
    const [long, r] = [0.36, 0.088];
    const around = Math.PI * r;
    let left = ((way % 1) + 1) % 1;
    left *= 2 * (long + around);
    const middle: Spot = [-0.02, 0.29, -0.26];
    const mark = (x: number, y: number, angle: number) => {
      const [c, s] = [Math.cos(lean), Math.sin(lean)];
      return placed(
        [middle[0] + x * c - y * s, middle[1] + x * s + y * c, middle[2]],
        0,
        1,
        0,
        angle + lean,
      );
    };
    if (left < long) return mark(-long / 2 + left, r, 0);
    left -= long;
    if (left < around) {
      const angle = left / r;
      return mark(long / 2 + Math.sin(angle) * r, Math.cos(angle) * r, -angle);
    }
    left -= around;
    if (left < long) return mark(long / 2 - left, -r, Math.PI);
    const angle = (left - long) / r;
    return mark(-long / 2 - Math.sin(angle) * r, -Math.cos(angle) * r, Math.PI - angle);
  };

  // Paint: a cabin of glass. Its back wall shows the colour that is in the machine.
  const paint = model()
    .box("dark", [0.88, 0.025, 0.62], [0.0, 0, -0.12])
    .box("shell", [0.88, 0.46, 0.03], [0.0, 0.02, -0.42])
    .box("shell", [0.88, 0.04, 0.09], [0.0, 0.45, -0.39])
    .box("accent", [0.88, 0.045, 0.03], [0.0, 0.445, 0.19])
    .rod("accent", [-0.425, 0.02, 0.19], [-0.425, 0.46, 0.19], 0.016)
    .rod("accent", [0.425, 0.02, 0.19], [0.425, 0.46, 0.19], 0.016)
    .box("accent", [0.03, 0.045, 0.6], [-0.425, 0.445, -0.11])
    .box("accent", [0.03, 0.045, 0.6], [0.425, 0.445, -0.11])
    .box("glass", [0.012, 0.42, 0.57], [0.425, 0.025, -0.12])
    .box("glass", [0.012, 0.42, 0.57], [-0.425, 0.025, -0.12])
    .rod("soft", [0.24, 0.46, -0.34], [0.24, 0.6, -0.34], 0.062, 20)
    .disc("dark", 0.071, 0.02, [0.24, 0.6, -0.34], "y", 22)
    .rod("dark", [-0.4, 0.43, 0.0], [0.4, 0.43, 0.0], 0.009)
    .rod("dark", [0.02, 0.43, 0.0], [0.02, 0.3, 0.0], 0.005)
    .rod("dark", [0.2, 0.43, 0.0], [0.2, 0.3, 0.0], 0.005);
  for (const x of [-0.2, 0.0]) paint.box("light", [0.15, 0.012, 0.05], [x, 0.44, -0.38]);
  const inside = model().box("plain", [0.82, 0.39, 0.012], [0, 0, 0]);
  const drum = model().rod("plain", [-0.3, 0.48, -0.36], [-0.3, 0.6, -0.36], 0.05, 18);

  // Decals: a reel of stickers that runs over a table to a second one.
  const decals = bench(0.16, 0.86, 0.28)
    .rod("dark", [-0.27, 0.16, -0.34], [-0.27, 0.34, -0.34], 0.018)
    .rod("dark", [0.27, 0.16, -0.34], [0.27, 0.27, -0.34], 0.018)
    .box("plain", [0.44, 0.006, 0.09], [0, 0.166, -0.23])
    .box("accent", [0.09, 0.11, 0.17], [0.03, 0.18, -0.26])
    .box("dark", [0.1, 0.02, 0.175], [0.03, 0.27, -0.26]);
  ["accent", "shirt", "dark", "accent"].forEach((role, n) => {
    if (n === 2) return;
    decals.box(role as "accent", [0.05, 0.004, 0.045], [-0.17 + n * 0.1, 0.172, -0.23]);
  });
  const reel = (radius: number) => {
    const roll = model()
      .loop("plain", 0.001, radius, radius * 0.35, 0.075, [0, 0, 0])
      .loop("accent", 0.001, radius * 0.66, radius * 0.3, 0.085, [0, 0, 0]);
    for (let bar = 0; bar < 3; bar++) {
      roll.box("shirt", [radius * 0.7, 0.014, 0.09], [0, -0.007, 0], [0, 0, (bar * Math.PI) / 3]);
    }
    return roll.done();
  };

  // Wheels: a rail with finished wheels, and one that turns between two arms.
  const rack = model()
    .box("dark", [0.86, 0.025, 0.12], [0, 0, -0.36])
    .rod("accent", [-0.41, 0, -0.36], [-0.41, 0.47, -0.36], 0.018)
    .rod("accent", [0.41, 0, -0.36], [0.41, 0.47, -0.36], 0.018)
    .rod("accent", [-0.41, 0.465, -0.36], [0.41, 0.465, -0.36], 0.018)
    .rod("dark", [-0.41, 0.2, -0.36], [0.41, 0.2, -0.36], 0.011);
  const wheelAt = (shape: Model, at: Spot, r: number) => {
    shape.ring("rubber", r, 0.0155, at).ring("steel", r - 0.02, 0.006, at);
    shape.disc("steel", 0.016, 0.05, at, "z", 12);
    for (let spoke = 0; spoke < 4; spoke++) {
      const [x, y] = [Math.cos(spoke * 0.785) * r * 0.86, Math.sin(spoke * 0.785) * r * 0.86];
      shape.rod("steel", [at[0] - x, at[1] - y, at[2]], [at[0] + x, at[1] + y, at[2]], 0.003, 4);
    }
    return shape;
  };
  for (const [n, x] of [-0.29, -0.095, 0.1, 0.295].entries()) {
    wheelAt(rack, [x, 0.33, -0.335 + (n % 2) * 0.05], 0.108);
  }
  const spinning = wheelAt(model(), [0, 0, 0], 0.108);
  rack
    .box("dark", [0.14, 0.02, 0.1], [0.34, 0, -0.13])
    .rod("steel", [0.34, 0, -0.165], [0.34, 0.16, -0.165], 0.01)
    .rod("steel", [0.34, 0, -0.095], [0.34, 0.16, -0.095], 0.01);

  // Drivetrain: a large and a small gear with a chain around them.
  const drive = bench(0.15)
    .box("accent", [0.76, 0.34, 0.025], [0, 0.16, -0.38])
    .box("dark", [0.8, 0.022, 0.04], [0, 0.49, -0.38]);
  const [bigGear, smallGear]: Spot[] = [
    [-0.15, 0.33, -0.33],
    [0.23, 0.33, -0.33],
  ];
  const [r1, r2] = [0.128, 0.062];
  const tilt = Math.asin((r1 - r2) / (smallGear[0] - bigGear[0]));
  for (const up of [-1, 1]) {
    const touch = (at: Spot, r: number): Spot => [
      at[0] + Math.sin(tilt) * r,
      at[1] + up * Math.cos(tilt) * r,
      at[2],
    ];
    drive.rod("dark", touch(bigGear, r1), touch(smallGear, r2), 0.011, 6);
  }
  const chainring = model()
    .gear("steel", 0.138, 20, 0.016, [0, 0, 0], 0.12)
    .disc("dark", 0.036, 0.04, [0, 0, 0], "z", 16);
  for (let hole = 0; hole < 5; hole++) {
    const angle = (hole / 5) * Math.PI * 2;
    chainring.disc(
      "accent",
      0.026,
      0.02,
      [Math.cos(angle) * 0.077, Math.sin(angle) * 0.077, 0],
      "z",
      14,
    );
  }
  const cog = model()
    .gear("steel", 0.07, 11, 0.016, [0, 0, 0], 0.2)
    .disc("dark", 0.024, 0.04, [0, 0, 0], "z", 14)
    .box("dark", [0.08, 0.012, 0.018], [0, -0.006, 0]);

  // Assemble: a wall of tools, and a stand that holds the bike up.
  const assemble = bench(0.17, 0.86, 0.22)
    .box("accent", [0.86, 0.32, 0.025], [0, 0.19, -0.4])
    .box("dark", [0.17, 0.08, 0.1], [0.28, 0.17, -0.29])
    .box("shirt", [0.17, 0.03, 0.1], [0.28, 0.25, -0.29]);
  const wall = -0.375;
  assemble // a spanner, a hammer, two screwdrivers, a pump
    .box("shell", [0.024, 0.15, 0.016], [-0.34, 0.27, wall])
    .ring("shell", 0.026, 0.01, [-0.34, 0.435, wall])
    .ring("shell", 0.018, 0.009, [-0.34, 0.26, wall])
    .box("wood", [0.02, 0.17, 0.016], [-0.22, 0.25, wall])
    .box("steel", [0.09, 0.04, 0.026], [-0.22, 0.415, wall])
    .box("shirt", [0.028, 0.07, 0.022], [-0.1, 0.38, wall])
    .rod("steel", [-0.1, 0.38, wall], [-0.1, 0.27, wall], 0.006)
    .box("shirt", [0.028, 0.07, 0.022], [-0.02, 0.38, wall])
    .rod("steel", [-0.02, 0.38, wall], [-0.02, 0.29, wall], 0.006)
    .rod("shell", [0.09, 0.27, wall], [0.09, 0.42, wall], 0.018)
    .box("dark", [0.075, 0.018, 0.022], [0.09, 0.425, wall])
    .ring("shell", 0.045, 0.009, [0.24, 0.4, wall])
    .box("dark", [0.2, 0.02, 0.16], [0.02, 0, 0.08])
    .rod("steel", [0.02, 0, 0.09], [0.02, 0.4, 0.09], 0.014)
    .box("accent", [0.05, 0.05, 0.06], [0.02, 0.36, 0.115]);

  // Test: the bike runs on rollers, in front of a big dial.
  const test = model()
    .box("dark", [0.62, 0.055, 0.2], [0.09, 0, 0.15])
    .box("shell", [0.56, 0.02, 0.24], [0.09, 0, 0.15])
    .box("dark", [0.3, 0.03, 0.18], [0.05, 0, -0.33])
    .rod("accent", [0.05, 0, -0.33], [0.05, 0.28, -0.34], 0.03, 14)
    .disc("accent", 0.182, 0.05, [0.05, 0.385, -0.345], "z", 36)
    .disc("shell", 0.16, 0.052, [0.05, 0.385, -0.341], "z", 36)
    .box("shell", [0.17, 0.27, 0.13], [-0.31, 0, -0.33])
    .box("light", [0.13, 0.08, 0.01], [-0.31, 0.165, -0.263])
    .box("dark", [0.15, 0.02, 0.14], [-0.31, 0.265, -0.33]);
  for (let tick = 0; tick < 9; tick++) {
    const angle = Math.PI * (1.2 - (tick / 8) * 1.4);
    test.box(
      tick > 6 ? "accent" : "dark",
      [0.03, 0.01, 0.006],
      [0.05 + Math.cos(angle) * 0.128, 0.38 + Math.sin(angle) * 0.128, -0.313],
      [0, 0, angle],
    );
  }
  for (const x of [-0.07, 0.0, 0.2, 0.28]) {
    test.rod("steel", [x, 0.055, 0.07], [x, 0.055, 0.23], 0.022, 12);
  }
  const needle = model()
    .box("dark", [0.125, 0.014, 0.008], [0.05, -0.007, 0])
    .disc("dark", 0.018, 0.014, [0, 0, 0], "z", 14);

  const plain = { bike: { at: BIKE }, worker: WORKER, movers: [] as Mover[] };
  return {
    Cut: {
      ...plain,
      shape: cut.done(),
      movers: [
        {
          shape: blade.done(),
          places: (turned) => [
            placed(
              [0.13, 0.33 - 0.055 * (0.5 - 0.5 * Math.cos(turned * 1.6)), -0.27],
              -0.6,
              1,
              0,
              turned * 9,
            ),
          ],
        },
      ],
    },
    Bend: {
      ...plain,
      shape: bend.done(),
      movers: [
        {
          shape: arm.done(),
          places: (turned) => [
            placed([0.02, 0, -0.24], 0.5 - 1.5 * (0.5 - 0.5 * Math.cos(turned * 1.4))),
          ],
        },
      ],
    },
    Weld: { ...plain, shape: weld.done(), sparks: [0.02, 0.17, 0.19] },
    Sand: {
      ...plain,
      shape: sand.done(),
      movers: [
        {
          shape: seam.done(),
          places: (turned) => [0, 0.2, 0.4, 0.6, 0.8].map((start) => onBelt(start + turned * 0.45)),
        },
      ],
    },
    Paint: {
      ...plain,
      shape: paint.done(),
      colour: { wall: inside.done(), drum: drum.done(), at: [0, 0.05, -0.4] },
      bike: { at: [0.09, 0.075, 0.0], held: true },
      worker: { at: [-0.3, 0, 0.35], turn: 2.35 },
      spray: [-0.16, 0.24, 0.16],
    },
    Decals: {
      ...plain,
      shape: decals.done(),
      movers: [
        {
          shape: reel(0.135),
          places: (turned) => [placed([-0.27, 0.35, -0.29], 0, 1, 0, -turned * 1.3)],
        },
        {
          shape: reel(0.085),
          places: (turned) => [placed([0.27, 0.28, -0.29], 0, 1, 0, -turned * 2)],
        },
      ],
    },
    Wheels: {
      ...plain,
      shape: rack.done(),
      bike: { at: [0.06, 0, 0.2] },
      movers: [
        {
          shape: spinning.done(),
          places: (turned) => [placed([0.34, 0.16, -0.13], 0, 1, 0, turned * 5)],
        },
      ],
    },
    Drivetrain: {
      ...plain,
      shape: drive.done(),
      movers: [
        {
          shape: chainring.done(),
          places: (turned) => [placed(bigGear, 0, 1, 0, -turned * 1.5)],
        },
        {
          shape: cog.done(),
          places: (turned) => [placed(smallGear, 0, 1, 0, (-turned * 1.5 * r1) / r2)],
        },
      ],
    },
    Assemble: { ...plain, shape: assemble.done(), bike: { at: [0.085, 0.13, 0.13], held: true } },
    Test: {
      ...plain,
      shape: test.done(),
      bike: { at: [0.09, 0.066, 0.15] },
      rolls: true,
      movers: [
        {
          shape: needle.done(),
          places: (turned) => [
            placed(
              [0.05, 0.38, -0.308],
              0,
              1,
              0,
              Math.PI * (1.2 - 1.4 * Math.min(turned / 3, 0.72 + 0.05 * Math.sin(turned * 3))),
            ),
          ],
        },
      ],
    },
  };
}
