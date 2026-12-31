// What lies in one place of the shelves. A kind of a part looks like what the bikes that take it have, with
// the shapes and sizes of parts.ts and builds.ts: nothing here reads the name of a kind.

import type { Factory } from "../simulator.ts";
import { partOf } from "../stock.ts";
import { type Build, buildOf } from "./builds.ts";
import type { Role } from "./colours.ts";
import { COG, RING, SADDLES, TYRE } from "./parts.ts";
import { Model, type Shape } from "./shapes.ts";

/** By the name of the part in the factory file, for a part that comes in kinds. */
const KINDS: Record<string, (build: Build) => Model> = {
  Tubes: bareTubes,
  Wheels: wheelsOf,
  Groupset: groupset,
  "Saddle and brakes": saddles,
};

/** By the name of a material without kinds. Others come in cartons. */
const LOOKS: Record<string, () => Model> = {
  Tubes: tubes,
  Wheels: wheels,
  Drivetrain: crate,
  "Motor and battery": battery,
};

export function stored(factory: Factory, material: number): Shape {
  const about: { name: string; kindOf?: string } = factory.materials?.[material] ?? { name: "" };
  const part = partOf(about);
  // Saddles look like saddles also where there is one kind of them.
  const byBuild = about.kindOf !== undefined || part === "Saddle and brakes" ? KINDS[part] : null;
  if (!byBuild) return (LOOKS[about.name] ?? cartons)().done();
  const needs = factory.numbers.stock?.materials[material].needs ?? [];
  // The first model that takes it says what it is like.
  return byBuild(buildOf(factory.models.find((_, model) => needs[model] > 0) ?? "")).done();
}

const pallet = (isSimple = false) =>
  new Model(isSimple)
    .box("wood", [0.18, 0.012, 0.2], [0, 0.012, 0])
    .box("wood", [0.03, 0.012, 0.2], [-0.07, 0, 0])
    .box("wood", [0.03, 0.012, 0.2], [0.07, 0, 0]);

const TOP = 0.024; // of the pallet

/** Three layers, as thick as in the frame and in the colour of the bare metal. */
function bareTubes({ tube, thick }: Build): Model {
  const model = pallet();
  const role = ({ steel: "bareSteel", aluminium: "bareAluminium", light: "bareLight" } as const)[
    tube
  ];
  const radius = thick * 1.45;
  const across = Math.floor(0.18 / (2 * radius + 0.004));
  for (let row = 0; row < 3; row++) {
    for (let n = 0; n < across; n++) {
      const [y, z] = [
        TOP + radius * (1 + 1.8 * row),
        (n - (across - 1) / 2) * (2 * radius + 0.004),
      ];
      model.rod(role, [-0.09, y, z], [0.09, y, z], radius, 8);
    }
  }
  for (const x of [-0.05, 0.05]) model.box("dark", [0.012, 5.6 * radius, 0.19], [x, TOP, 0]);
  return model;
}

/** Three wheels behind each other, as large as on the bike: a little smaller, so that the largest fits. */
function wheelsOf({ rear }: Build): Model {
  const model = pallet(true);
  const [radius, tyre] = [0.85 * rear.radius, 0.85 * TYRE[rear.tyre]];
  const [y, rim] = [TOP + radius, radius - 2 * tyre - 0.003];
  for (const z of [0.075, 0.005, -0.065]) {
    model
      .ring("rubber", radius - tyre, tyre, [0, y, z])
      .ring("steel", rim, 0.004, [0, y, z])
      .disc("dark", 0.012, 0.024, [0, y, z], "z", 8)
      .rod("steel", [-rim, y, z], [rim, y, z], 0.002, 4)
      .rod("steel", [0, y - rim, z], [0, y + rim, z], 0.002, 4);
  }
  return model;
}

/** Gears inside a thick hub, or a large ring in front and several small wheels with teeth behind. */
function groupset({ drive }: Build): Model {
  const model = pallet();
  if (drive === "hub") {
    for (const y of [0.066, 0.146]) {
      model.rod("steel", [-0.055, y, 0.04], [0.055, y, 0.04], 0.032, 14);
      for (const x of [-0.062, 0.062]) model.disc("dark", 0.04, 0.012, [x, y, 0.04], "x", 14);
      model.rod("dark", [-0.09, y, 0.04], [0.09, y, 0.04], 0.008);
    }
    return model;
  }
  const [ring, cog] = [1.8 * RING[drive], 1.8 * COG[drive]];
  const [left, right] = [ring - 0.092, 0.092 - cog];
  const y = TOP + Math.max(ring, cog);
  model
    .box("wood", [0.18, 0.15, 0.012], [0, TOP, -0.02])
    .gear("dark", ring, 18, 0.01, [left, y, 0.06], 0.14)
    .disc("steel", ring * 0.62, 0.014, [left, y, 0.06], "z", 14)
    .rod("dark", [left, y, 0.072], [left + 0.02, y + 0.085, 0.072], 0.009);
  for (const [n, share] of [1, 0.74, 0.5].entries()) {
    model.gear(n === 1 ? "dark" : "steel", cog * share, 12, 0.012, [right, y, 0.03 + 0.012 * n]);
  }
  return model;
}

const SADDLE: Record<Build["saddle"]["kind"], Role> = {
  comfort: "belt",
  sport: "rubber",
  small: "accent",
};

/** Seen from above: wide at the back and narrow in front. */
function saddles({ saddle: { kind } }: Build): Model {
  const model = pallet();
  const [long, , wide] = SADDLES[kind].map((size) => 1.8 * size);
  for (const [y, z] of [
    [0.06, 0.05],
    [0.06, -0.05],
    [0.15, 0],
  ]) {
    model
      .box("steel", [0.014, y - TOP, 0.014], [0, TOP, z])
      .ball(SADDLE[kind], wide / 2, [-long / 5, y, z], [1.1, 0.45, 1], 12)
      .rod(SADDLE[kind], [-long / 5, y, z], [long / 2, y, z], wide / 5, 8, wide / 10);
  }
  return model;
}

function tubes(): Model {
  const model = pallet();
  for (let row = 0; row < 3; row++) {
    for (let n = 0; n < 4; n++) {
      const [y, z] = [0.045 + row * 0.04, 0.066 - n * 0.044];
      model.rod("steel", [-0.09, y, z], [0.09, y, z], 0.02, 8);
    }
  }
  for (const x of [-0.05, 0.05]) model.box("dark", [0.012, 0.125, 0.186], [x, 0.024, 0]);
  return model;
}

function wheels(): Model {
  const model = pallet();
  for (const z of [0.075, 0.02, -0.035]) {
    model
      .ring("rubber", 0.068, 0.009, [0, 0.1, z])
      .disc("soft", 0.062, 0.004, [0, 0.1, z], "z", 14)
      .disc("dark", 0.013, 0.02, [0, 0.1, z], "z", 8);
  }
  return model;
}

function crate(): Model {
  return pallet()
    .box("wood", [0.165, 0.12, 0.18], [0, 0.024, 0])
    .disc("dark", 0.048, 0.006, [0, 0.084, 0.091], "z", 14)
    .gear("steel", 0.045, 10, 0.008, [0, 0.084, 0.096], 0.2);
}

function battery(): Model {
  return pallet()
    .box("dark", [0.16, 0.125, 0.18], [0, 0.024, 0])
    .box("shirt", [0.162, 0.022, 0.182], [0, 0.105, 0])
    .box("light", [0.05, 0.03, 0.004], [0, 0.055, 0.091]);
}

function cartons(): Model {
  return pallet()
    .box("belt", [0.165, 0.07, 0.18], [0, 0.024, 0])
    .box("belt", [0.15, 0.055, 0.17], [-0.004, 0.094, 0], [0, 0.08, 0])
    .box("soft", [0.03, 0.071, 0.182], [0, 0.024, 0]);
}
