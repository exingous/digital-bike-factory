// The large machines of a mega factory (D-063), and what an ordinary one looks like in a hall that is
// this large. Only a visitor who opens such a factory loads this file.
// As in machines.ts a machine stands in the middle of its square, and its open side is the front (z).

import type { MachineModel } from "./machines.ts";
import { along, reach, robotFoot, robotParts } from "./robot.ts";
import { Model, placed, type Spot } from "./shapes.ts";

/** Softly from 0 to 1, while `at` goes from `from` to `to`. */
const soft = (at: number, from: number, to: number): number => {
  const part = Math.min(Math.max((at - from) / (to - from), 0), 1);
  return part * part * (3 - 2 * part);
};

/** By the step that it does, or the first one of several. */
export const LARGE: Record<string, () => MachineModel> = {
  Cut: tubeMachine,
  Bend: tubeMachine,
  Weld: weldingRobots,
};
/** Ordinary machines that fill a large square. The others stand in it as they are, only smaller. */
export const IN_LARGE_HALL: Record<string, () => MachineModel> = {};

/** Where one operates the machine: a screen on a stand. It looks at whoever stands behind it. */
function console(model: Model, x: number, z: number, turn = 0): Model {
  const [dx, dz] = [Math.sin(turn), Math.cos(turn)];
  return model
    .box("dark", [0.1, 0.014, 0.07], [x, 0, z], [0, turn, 0])
    .rod("dark", [x, 0, z], [x, 0.14, z], 0.011)
    .box("shell", [0.13, 0.085, 0.028], [x, 0.13, z], [-0.35, turn, 0])
    .box("light", [0.105, 0.058, 0.006], [x + 0.016 * dx, 0.147, z + 0.016 * dz], [-0.35, turn, 0]);
}

/** A thin tower with a lamp, as on every large machine. */
const lampTower = (model: Model, x: number, y: number, z: number): Model =>
  model
    .rod("dark", [x, y, z], [x, y + 0.05, z], 0.006)
    .disc("shirt", 0.015, 0.02, [x, y + 0.06, z], "y", 12)
    .disc("light", 0.015, 0.02, [x, y + 0.082, z], "y", 12)
    .disc("accent", 0.015, 0.02, [x, y + 0.104, z], "y", 12);

/** Tubes slide from their rack into a cabin, where a laser cuts them. Beside it an arm bends them. What
 * belongs to one bike lies in front, on a belt. */
function tubeMachine(): MachineModel {
  const [high, deep] = [0.21, -0.27]; // of the tube in work
  const machine = new Model()
    // The rack: four posts, and new tubes on it.
    .box("dark", [0.44, 0.02, 0.24], [-0.24, 0, deep - 0.03]);
  for (const x of [-0.42, -0.24, -0.08]) {
    machine
      .box("accent", [0.022, 0.13, 0.22], [x, 0.015, deep - 0.03])
      .box("accent", [0.022, 0.1, 0.02], [x, 0.14, deep - 0.13]);
  }
  for (let n = 0; n < 11; n++) {
    const [row, place] = n < 6 ? [0, n] : [1, n - 5.5];
    const [y, z] = [0.163 + row * 0.028, deep - 0.11 + place * 0.029];
    machine.rod("steel", [-0.46 + (n % 3) * 0.008, y, z], [-0.05, y, z], 0.0135);
  }
  // The cabin of the laser. One looks into it from the front.
  machine
    .box("shell", [0.3, 0.13, 0.3], [0.1, 0, deep])
    .box("dark", [0.3, 0.012, 0.3], [0.1, 0.13, deep])
    .box("shell", [0.3, 0.07, 0.3], [0.1, 0.34, deep])
    .box("accent", [0.304, 0.022, 0.304], [0.1, 0.4, deep])
    .box("shell", [0.3, 0.2, 0.02], [0.1, 0.14, deep - 0.14])
    .box("shell", [0.03, 0.2, 0.03], [-0.035, 0.14, deep + 0.135])
    .box("shell", [0.03, 0.2, 0.03], [0.235, 0.14, deep + 0.135])
    .box("glass", [0.25, 0.2, 0.008], [0.1, 0.14, deep + 0.14])
    .box("light", [0.2, 0.008, 0.02], [0.1, 0.332, deep + 0.05])
    .rod("steel", [-0.03, 0.315, deep], [0.23, 0.315, deep], 0.008);
  lampTower(machine, 0.21, 0.42, deep - 0.1);
  // The table of the arm that bends.
  machine
    .box("shell", [0.17, 0.15, 0.24], [0.365, 0, deep + 0.02])
    .disc("accent", 0.075, 0.03, [0.365, 0.165, deep + 0.02], "y", 26)
    .disc("steel", 0.036, 0.05, [0.365, 0.195, deep + 0.02], "y", 20)
    .pipe(
      "steel",
      [
        [0.24, high, deep],
        [0.33, high, deep - 0.012],
        [0.4, high, deep + 0.01],
        [0.41, high, deep + 0.09],
        [0.38, high, deep + 0.16],
      ],
      0.0125,
      18,
    );
  // The belt for what is done.
  machine
    .box("plain", [0.88, 0.024, 0.2], [-0.01, 0.085, 0.13])
    .box("accent", [0.88, 0.032, 0.014], [-0.01, 0.083, 0.232])
    .box("accent", [0.88, 0.032, 0.014], [-0.01, 0.083, 0.028]);
  for (const x of [-0.4, -0.13, 0.13, 0.38]) {
    machine.box("shell", [0.03, 0.085, 0.17], [x, 0, 0.13]);
  }
  for (let roller = 0; roller < 15; roller++) {
    const x = -0.42 + roller * 0.0586;
    machine.rod("shell", [x, 0.112, 0.045], [x, 0.112, 0.215], 0.009, 6);
  }
  console(machine, 0.36, 0.31);

  const head = new Model()
    .box("dark", [0.05, 0.035, 0.05], [0, 0.3, 0])
    .rod("shirt", [0, 0.3, 0], [0, 0.25, 0], 0.013, 10, 0.02)
    .rod("light", [0, 0.25, 0], [0, high, 0], 0.0035, 6);
  const cutsAt = (turned: number) => 0.1 + 0.085 * Math.sin(turned * 1.7);
  const tube = new Model()
    .rod("steel", [-0.4, 0, 0], [0.22, 0, 0], 0.0145)
    .box("dark", [0.03, 0.05, 0.05], [-0.38, -0.025, 0]);
  const arm = new Model()
    .box("shirt", [0.13, 0.022, 0.034], [0.055, 0.225, 0])
    .disc("dark", 0.02, 0.03, [0, 0.238, 0], "y", 14)
    .disc("steel", 0.017, 0.05, [0.07, 0.2, 0], "y", 12);
  return {
    shape: machine.done(),
    bike: { at: [0, 0, 0], held: true },
    movers: [
      { shape: head.done(), places: (turned) => [placed([cutsAt(turned), 0, deep])] },
      {
        shape: tube.done(),
        places: (turned) => [placed([-0.06 + ((turned * 0.03) % 0.06), high, deep], 0, 1, turned)],
      },
      {
        shape: arm.done(),
        places: (turned) => [
          placed([0.365, 0, deep + 0.02], 0.9 - 1.1 * (1 - Math.cos(turned * 1.4))),
        ],
      },
    ],
    bikes: (place, share) => ({
      at: [-0.33 + (place % 4) * 0.215, 0.077, 0.13],
      size: 0.68,
      done: share,
    }),
    sparks: (turned) => [[cutsAt(turned), high, deep]],
  };
}

/** Two robots weld the frame at the back. After half of the job the table turns, and the next frame
 * comes to them. */
function weldingRobots(): MachineModel {
  const middle: Spot = [0, 0, 0.09];
  const feet: Spot[] = [
    [-0.33, 0, -0.27],
    [0.33, 0, -0.27],
  ];
  const cell = new Model()
    .disc("dark", 0.33, 0.02, [middle[0], 0.012, middle[2]], "y", 44)
    .disc("shell", 0.13, 0.07, [middle[0], 0.05, middle[2]], "y", 30);
  for (const foot of feet) {
    robotFoot(cell, foot);
    // The wire comes from a drum behind the robot.
    cell
      .disc("accent", 0.05, 0.075, [foot[0] * 0.42, 0.038, -0.41], "y", 20)
      .disc("dark", 0.018, 0.085, [foot[0] * 0.42, 0.042, -0.41], "y", 12);
  }
  cell
    .box("shell", [0.12, 0.2, 0.09], [0, 0, -0.41])
    .box("light", [0.06, 0.03, 0.006], [0, 0.14, -0.363]);
  console(cell, -0.36, 0.3);
  for (const x of [-0.46, 0.46]) {
    cell
      .rod("shirt", [x, 0, 0.16], [x, 0.27, 0.16], 0.012)
      .box("glass", [0.007, 0.21, 0.6], [x, 0.04, -0.15])
      .rod("shirt", [x, 0, -0.46], [x, 0.27, -0.46], 0.012)
      .rod("shirt", [x, 0.265, -0.46], [x, 0.265, 0.16], 0.009);
  }
  cell
    .back()
    .rod("shirt", [-0.46, 0.265, -0.46], [0.46, 0.265, -0.46], 0.009)
    .box("glass", [0.9, 0.21, 0.007], [0, 0.04, -0.46]);

  // The table, with a wall in the middle that keeps the light of the welding away from people.
  const table = new Model()
    .disc("steel", 0.295, 0.022, [0, 0.095, 0], "y", 44)
    .disc("accent", 0.302, 0.012, [0, 0.086, 0], "y", 44)
    .box("accent", [0.54, 0.2, 0.012], [0, 0.105, 0])
    .box("dark", [0.56, 0.014, 0.02], [0, 0.3, 0]);
  for (const side of [-1, 1]) {
    for (const x of [-0.105, 0.105]) {
      table
        .rod("dark", [x, 0.1, side * 0.15], [x, 0.155, side * 0.15], 0.009)
        .box("shirt", [0.026, 0.022, 0.03], [x, 0.148, side * 0.15]);
    }
  }
  const angle = (share: number) => Math.PI * soft(share, 0.46, 0.54);
  // Along the seams of the frame at the back, one half of it for each robot.
  const back = middle[2] - 0.15;
  const seams: Spot[][] = [-1, 1].map((side) =>
    [0.02, 0.11, 0.06, 0.02, 0.09, 0.05, 0.11].map(
      (x, n): Spot => [side * x, 0.195 + 0.075 * ((n * 0.62) % 1), back],
    ),
  );
  const tips = (share: number): Spot[] => {
    const welds = Math.abs(share - 0.5) > 0.045;
    const own = share < 0.5 ? share / 0.46 : (share - 0.54) / 0.46;
    return seams.map((spots) => {
      const [x, y, z] = along([...spots, ...spots.toReversed()], own);
      return welds ? [x, y, z] : [x * 1.5, 0.34, z - 0.06]; // out of the way of the table
    });
  };
  const torch = robotParts((hand) =>
    hand.rod("steel", [0, -0.035, 0], [0, -0.085, 0], 0.01, 8, 0.004),
  );
  return {
    shape: cell.done(),
    bike: { at: [0, 0, 0], held: true },
    movers: [
      { shape: table.done(), places: (_, share) => [placed(middle, angle(share))] },
      ...torch.map((shape, part) => ({
        shape,
        places: (_: number, share: number) =>
          feet.map((foot, n) => reach(foot, tips(share)[n])[part]),
      })),
    ],
    bikes: (place, share) => {
      const turn = angle(share) + place * Math.PI;
      const [x, z] = [-0.15 * Math.sin(turn), -0.15 * Math.cos(turn)];
      return {
        at: [middle[0] + x, 0.105, middle[2] + z],
        turn,
        size: 0.8,
        done: Math.min(Math.max(place % 2 ? 2 * share - 1.05 : 2 * share + 0.05, 0), 1),
      };
    },
    sparks: (_, share) => (Math.abs(share - 0.5) > 0.045 ? tips(share) : []),
  };
}
