// The large machines of a mega factory (D-063), and what an ordinary one looks like in a hall that is
// this large. Only a visitor who opens such a factory loads this file.
// As in machines.ts a machine stands in the middle of its square, and its open side is the front (z).

import type { BikeOn, MachineModel } from "./machines.ts";
import { along, reach, robotFoot, robotParts } from "./robot.ts";
import { Model, placed, type Shape, type Spot } from "./shapes.ts";

const TURN = 2 * Math.PI;
/** Softly from 0 to 1, while `at` goes from `from` to `to`. */
const soft = (at: number, from: number, to: number): number => {
  const part = Math.min(Math.max((at - from) / (to - from), 0), 1);
  return part * part * (3 - 2 * part);
};
const times = <Thing>(number: number, make: (n: number) => Thing): Thing[] =>
  Array.from({ length: number }, (_, n) => make(n));

/** By the step that it does, or the first one of several. */
export const LARGE: Record<string, () => MachineModel> = {
  Cut: tubeMachine,
  Bend: tubeMachine,
  Weld: weldingRobots,
  Sand: sandingRobot,
  Paint: paintTunnel,
  Decals: decalsTable,
  Wheels: wheelMachine,
  Drivetrain: assemblyStation,
  Assemble: assemblyStation,
  Test: testStand,
};
/** Ordinary machines that fill a large square. The others stand in it as they are, only smaller. */
export const IN_LARGE_HALL: Record<string, () => MachineModel> = { Decals: decalsTable };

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

/** A robot grinds one frame after the other, and a large fan takes the dust away. */
function sandingRobot(): MachineModel {
  const foot: Spot = [0, 0, -0.17];
  const stands = [-0.27, 0.27];
  const cell = new Model()
    .box("dark", [0.88, 0.014, 0.6], [0, 0.01, -0.02])
    // It cleans the air: a cone below a drum.
    .rod("soft", [-0.33, 0.1, -0.35], [-0.33, 0.24, -0.35], 0.03, 22, 0.1)
    .disc("soft", 0.1, 0.15, [-0.33, 0.315, -0.35], "y", 26)
    .disc("accent", 0.104, 0.02, [-0.33, 0.39, -0.35], "y", 26)
    .box("wood", [0.13, 0.085, 0.13], [-0.33, 0.012, -0.35])
    .pipe(
      "shell",
      [
        [-0.24, 0.34, -0.35],
        [-0.12, 0.37, -0.36],
        [0.02, 0.38, -0.37],
        [0.13, 0.33, -0.37],
        [0.16, 0.22, -0.36],
      ],
      0.03,
      24,
    )
    .rod("shell", [0.16, 0.23, -0.36], [0.16, 0.13, -0.34], 0.034, 18, 0.085)
    .box("shell", [0.2, 0.26, 0.13], [0.34, 0, -0.38])
    .box("dark", [0.14, 0.07, 0.008], [0.34, 0.15, -0.312])
    .box("light", [0.045, 0.02, 0.01], [0.31, 0.175, -0.312])
    .box("accent", [0.204, 0.02, 0.134], [0.34, 0.26, -0.38]);
  lampTower(cell, 0.41, 0.28, -0.4);
  robotFoot(cell, foot);
  console(cell, 0.4, 0.29);
  for (const x of [-0.46, 0.46]) {
    cell
      .rod("shirt", [x, 0, 0.2], [x, 0.2, 0.2], 0.012)
      .rod("shirt", [x, 0, -0.2], [x, 0.2, -0.2], 0.012)
      .rod("shirt", [x, 0.195, -0.2], [x, 0.195, 0.2], 0.009)
      .box("glass", [0.007, 0.14, 0.38], [x, 0.04, 0]);
  }
  for (const x of stands) cell.disc("shell", 0.09, 0.05, [x, 0.035, 0.11], "y", 26);

  const holder = new Model()
    .disc("accent", 0.082, 0.014, [0, 0.067, 0], "y", 26)
    .rod("dark", [0, 0.07, 0], [0, 0.14, 0], 0.012)
    .box("shirt", [0.05, 0.02, 0.03], [0, 0.13, 0]);
  const disc = new Model()
    .disc("belt", 0.036, 0.012, [0, -0.079, 0], "y", 20)
    .disc("dark", 0.024, 0.03, [0, -0.058, 0], "y", 14)
    .box("dark", [0.066, 0.006, 0.01], [0, -0.0745, 0]);
  const isFirst = (share: number) => share < 0.5;
  const turnOf = (place: number, share: number) =>
    0.35 + Math.PI * 2 * soft(share, place * 0.5 + 0.04, place * 0.5 + 0.46);
  const tip = (turned: number, share: number): Spot => {
    const side = -1 + 2 * soft(share, 0.47, 0.53);
    const over = 0.05 * (1 - side * side); // above both, on its way from one to the other
    return [
      side * 0.27 + 0.06 * Math.sin(turned * 1.9),
      0.262 + over + 0.018 * Math.sin(turned * 2.7),
      0.1 + 0.03 * Math.cos(turned * 1.3),
    ];
  };
  const parts = robotParts((hand) => hand.rod("steel", [0, -0.03, 0], [0, -0.05, 0], 0.012));
  return {
    shape: cell.done(),
    bike: { at: [0, 0, 0], held: true },
    movers: [
      {
        shape: holder.done(),
        places: (_, share) => stands.map((x, n) => placed([x, 0, 0.11], turnOf(n, share))),
      },
      ...parts.map((shape, part) => ({
        shape,
        places: (turned: number, share: number) => [reach(foot, tip(turned, share))[part]],
      })),
      {
        shape: disc.done(),
        places: (turned, share) => {
          const [hand] = reach(foot, tip(turned, share)).slice(-1);
          return [hand.multiply(placed([0, 0, 0], turned * 23))];
        },
      },
    ],
    bikes: (place, share) => ({
      at: [stands[place % 2], 0.105, 0.11],
      turn: turnOf(place % 2, share),
      size: 0.82,
      done: Math.min(Math.max(place % 2 ? 2 * share - 1 : 2 * share, 0), 1),
    }),
    dust: (turned, share) => (isFirst(share) || share < 1 ? [tip(turned, share)] : []),
  };
}

// The rail of the paint tunnel: two straight parts and two bows, seen from above.
const RAIL = { straight: 0.42, bow: 0.195, z: -0.015, high: 0.43 };
const AROUND = 2 * RAIL.straight + TURN * RAIL.bow;
const HOOKS = 12;
/** After this share of the way around, from the middle of its front: first to the left, then through the
 * tunnel at the back. `turn` is that of a frame that rides with its front ahead. */
function onRail(share: number): { x: number; z: number; turn: number } {
  const { straight, bow, z } = RAIL;
  const half = AROUND / 2;
  let way = (((share % 1) + 1) % 1) * AROUND;
  const isBack = way >= half; // the same way once more, turned by half a turn
  if (isBack) way -= half;
  let [x, dz, turn] = [0, bow, Math.PI]; // on the front part, to the left
  const angle = Math.min(Math.max((way - straight / 2) / bow, 0), Math.PI);
  if (angle === 0) x = -way;
  else if (angle < Math.PI) {
    [x, dz] = [-straight / 2 - Math.sin(angle) * bow, Math.cos(angle) * bow];
    turn = Math.PI - angle;
  } else {
    x = -straight / 2 + (way - straight / 2 - Math.PI * bow);
    [dz, turn] = [-bow, 0];
  }
  const side = isBack ? -1 : 1;
  return { x: side * x, z: z + side * dz, turn: turn + (isBack ? Math.PI : 0) };
}
const SPRAYED = 0.42; // this share of the way around: in the left half of the tunnel

/** Frames hang on hooks and ride once around: bare metal goes in on the left, gets its colour behind the
 * glass and dries in the oven. */
function paintTunnel(): MachineModel {
  const { straight, bow, z, high } = RAIL;
  const [front, back] = [-0.09, -0.45]; // of the tunnel
  const deep = front - back;
  const middle = (front + back) / 2;
  const tunnel = new Model()
    .box("soft", [0.94, 0.03, deep], [0, 0, middle])
    .loop("dark", [straight, bow + 0.009, 0.018, 0.022], [0, high, z], [Math.PI / 2, 0, 0])
    // The oven, with a warm light in its windows.
    .box("shell", [0.3, 0.1, 0.018], [0.15, 0.03, front])
    .box("shell", [0.3, 0.13, 0.018], [0.15, 0.27, front])
    .box("light", [0.27, 0.022, 0.012], [0.15, 0.248, front - 0.004])
    .box("shell", [0.018, 0.37, 0.03], [0.3, 0.03, front])
    .box("shell", [0.024, 0.37, 0.03], [0.0, 0.03, front])
    .box("shell", [0.024, 0.37, 0.03], [-0.3, 0.03, front])
    .box("glass", [0.27, 0.12, 0.006], [0.15, 0.13, front])
    .box("glass", [0.28, 0.37, 0.006], [-0.15, 0.03, front])
    .box("accent", [0.94, 0.03, 0.026], [0, 0.4, front])
    .box("glass", [0.3, 0.008, deep - 0.04], [-0.15, 0.405, middle])
    .box("glass", [0.007, 0.37, deep], [-0.465, 0.03, middle])
    .box("glass", [0.007, 0.37, deep], [0.465, 0.03, middle]);
  // The rail hangs on two frames in front.
  for (const x of [-0.27, 0.27]) {
    tunnel
      .rod("accent", [x, 0, 0.25], [x, high + 0.03, 0.25], 0.012)
      .rod("accent", [x, high + 0.03, 0.25], [x, high + 0.03, front], 0.01);
  }
  // Two that spray, and pumps in front of the glass.
  tunnel
    .rod("dark", [-0.24, 0.38, -0.36], [-0.24, 0.26, -0.33], 0.009)
    .rod("dark", [-0.06, 0.38, -0.36], [-0.06, 0.26, -0.33], 0.009)
    .box("shell", [0.1, 0.13, 0.07], [0.16, 0.0, front + 0.055])
    .box("light", [0.05, 0.026, 0.006], [0.16, 0.085, front + 0.092])
    .back()
    .box("shell", [0.94, 0.4, 0.02], [0, 0.03, back])
    .box("shell", [0.47, 0.03, deep], [0.235, 0.4, middle])
    .box("shell", [0.47, 0.03, 0.05], [-0.235, 0.4, back + 0.03])
    // On its roof: a fan, and two chimneys.
    .box("accent", [0.15, 0.06, 0.13], [0.12, 0.43, middle - 0.03])
    .disc("dark", 0.05, 0.012, [0.12, 0.495, middle - 0.03], "y", 22)
    .rod("soft", [0.3, 0.42, middle - 0.06], [0.3, 0.6, middle - 0.06], 0.042, 20)
    .disc("dark", 0.05, 0.014, [0.3, 0.605, middle - 0.06], "y", 20)
    .rod("soft", [0.41, 0.42, middle - 0.06], [0.41, 0.54, middle - 0.06], 0.03, 18)
    .disc("dark", 0.037, 0.012, [0.41, 0.545, middle - 0.06], "y", 18);
  const hook = new Model()
    .box("shirt", [0.03, 0.022, 0.026], [0, high - 0.014, 0])
    .rod("dark", [0, high - 0.01, 0], [0, high - 0.115, 0], 0.0045, 6)
    .rod("dark", [-0.045, high - 0.115, 0], [0.04, high - 0.115, 0], 0.0045, 6);
  const wall = new Model().back().box("plain", [0.275, 0.35, 0.012], [0, 0, 0]);
  const drum = new Model();
  for (const [x, size] of [
    [-0.4, 1],
    [-0.31, 0.8],
  ]) {
    drum
      .disc("plain", 0.042 * size, 0.1 * size, [x, 0.05 * size, 0.0], "y", 20)
      .disc("dark", 0.044 * size, 0.01, [x, 0.1 * size, 0.0], "y", 20);
  }
  return {
    shape: tunnel.done(),
    bike: { at: [0, 0, 0], held: true },
    movers: [
      {
        shape: hook.done(),
        places: (_, share) =>
          times(HOOKS, (n) => {
            const { x, z, turn } = onRail(n / HOOKS + share);
            return placed([x, 0, z], turn);
          }),
      },
    ],
    bikes: (place, share) => {
      const start = (place % HOOKS) / HOOKS;
      const { x, z, turn } = onRail(start + share);
      // It comes past the paint once: soon, or only after it was at the front once more.
      const until = SPRAYED + (start < SPRAYED ? 0 : 1) - start;
      const done = Math.min(Math.max((share - until) / 0.05 + 0.5, 0), 1);
      return { at: [x, high - 0.265, z], turn, size: 0.66, done };
    },
    spray: [-0.17, 0.25, -0.34],
    colour: { wall: wall.done(), drum: drum.done(), at: [-0.15, 0.04, back + 0.02] },
  };
}

/** Rims roll over the machine and get their spokes behind the round window. A robot puts the wheels on
 * two bikes. */
function wheelMachine(): MachineModel {
  const wheel = (radius: number): Shape => {
    const model = new Model()
      .ring("rubber", radius - 0.012, 0.012, [0, 0, 0])
      .ring("steel", radius - 0.027, 0.005, [0, 0, 0])
      .rod("steel", [0, 0, -0.018], [0, 0, 0.018], 0.012);
    for (let spoke = 0; spoke < 4; spoke++) {
      const [x, y] = [spoke, spoke].map((n, axis) =>
        axis ? Math.sin((n * TURN) / 8) : Math.cos((n * TURN) / 8),
      );
      const long = radius - 0.02;
      model.rod("steel", [-x * long, -y * long, 0], [x * long, y * long, 0], 0.0026, 4);
    }
    return model.done();
  };
  const deep = -0.33;
  const foot: Spot = [0.06, 0, -0.1];
  const machine = new Model()
    .box("dark", [0.9, 0.02, 0.24], [0, 0, deep])
    .box("shell", [0.5, 0.31, 0.2], [-0.19, 0.015, deep])
    .box("accent", [0.504, 0.03, 0.204], [-0.19, 0.3, deep])
    .ring("accent", 0.112, 0.014, [-0.19, 0.165, deep + 0.102])
    .disc("dark", 0.108, 0.008, [-0.19, 0.165, deep + 0.1], "z", 34)
    .box("light", [0.05, 0.03, 0.006], [-0.38, 0.235, deep + 0.102])
    .box("dark", [0.06, 0.1, 0.006], [-0.38, 0.1, deep + 0.102])
    // The rail on it, from the store of rims on the left to the finished wheels on the right.
    .box("dark", [0.86, 0.012, 0.05], [0, 0.345, deep])
    .rod("accent", [0.4, 0, deep - 0.05], [0.4, 0.36, deep - 0.05], 0.014)
    .rod("accent", [0.4, 0, deep + 0.05], [0.4, 0.36, deep + 0.05], 0.014)
    // Boxes with spokes and tyres.
    .box("wood", [0.13, 0.09, 0.13], [0.19, 0.015, deep])
    .box("steel", [0.1, 0.02, 0.1], [0.19, 0.095, deep])
    .box("accent", [0.13, 0.075, 0.13], [0.32, 0.015, deep + 0.01]);
  for (const [n, y] of [0, 0.024, 0.048].entries()) {
    machine.disc("rubber", 0.05, 0.02, [0.32 + 0.004 * n, 0.1 + y, deep + 0.01], "y", 22);
  }
  for (const z of [-0.02, 0.02]) {
    machine.rod("accent", [-0.43, 0.375, deep + z], [0.43, 0.375, deep + z], 0.006, 6);
  }
  robotFoot(machine, foot);
  const bikesAt = [-0.24, 0.24];
  for (const x of bikesAt) {
    machine
      .box("dark", [0.2, 0.012, 0.12], [x - 0.02, 0.01, 0.17])
      .rod("steel", [x - 0.018, 0.012, 0.12], [x - 0.018, 0.2, 0.12], 0.011)
      .box("shirt", [0.036, 0.03, 0.05], [x - 0.018, 0.17, 0.14]);
  }
  const wheelInHand = (hand: Model) => {
    hand.ring("rubber", 0.05, 0.01, [0, -0.085, 0]).ring("steel", 0.038, 0.004, [0, -0.085, 0]);
    return hand.box("dark", [0.04, 0.014, 0.05], [0, -0.05, 0]);
  };
  // To the rear and to the front wheel of one bike, then of the other one.
  const fetch: Spot = [0.2, 0.26, -0.25];
  const way: Spot[] = bikesAt.flatMap((x): Spot[] => [
    fetch,
    [x - 0.115, 0.15, 0.13],
    [x - 0.115, 0.15, 0.13],
    fetch,
    [x + 0.115, 0.15, 0.13],
    [x + 0.115, 0.15, 0.13],
  ]);
  const parts = robotParts(wheelInHand);
  const rolls = (turned: number, n: number) => ((turned * 0.05 + n / 7) % 1) * 0.84 - 0.42;
  return {
    shape: machine.done(),
    bike: { at: [0, 0, 0], held: true },
    movers: [
      {
        shape: wheel(0.062),
        places: (turned) =>
          times(7, (n) => {
            const x = rolls(turned, n);
            return placed([x, 0.42, deep], 0, 1, 0, -x / 0.062);
          }),
      },
      {
        shape: wheel(0.1),
        places: (turned) => [placed([-0.19, 0.165, deep + 0.112], 0, 0.98, 0, -turned * 4)],
      },
      ...parts.map((shape, part) => ({
        shape,
        places: (_: number, share: number) => [reach(foot, along(way, share))[part]],
      })),
    ],
    bikes: (place, share) => ({
      at: [bikesAt[place % 2], 0.065, 0.17],
      size: 0.82,
      done: Math.min(Math.max(place % 2 ? 2 * share - 1 : 2 * share, 0), 1),
    }),
  };
}

/** Four people, each at a bike on a lift. Between them stand the parts. */
function assemblyStation(): MachineModel {
  const spots: [x: number, z: number][] = [
    [-0.215, 0.2],
    [0.245, 0.2],
    [-0.215, -0.29],
    [0.245, -0.29],
  ];
  const station = new Model()
    // The shelf in the middle, with boxes of parts.
    .box("shell", [0.86, 0.09, 0.075], [0, 0.012, -0.03])
    .box("wood", [0.88, 0.014, 0.09], [0, 0.1, -0.03])
    .box("dark", [0.88, 0.012, 0.09], [0, 0.0, -0.03]);
  for (let n = 0; n < 9; n++) {
    const role = (["accent", "shirt", "soft"] as const)[(n * 2) % 3];
    station.box(role, [0.066, 0.035, 0.055], [-0.37 + n * 0.0925, 0.113, -0.03]);
  }
  for (const [x, z] of spots) {
    station
      .box("dark", [0.17, 0.014, 0.11], [x, 0.01, z - 0.02])
      .box("shell", [0.036, 0.3, 0.036], [x - 0.02, 0.015, z - 0.075])
      .box("accent", [0.044, 0.014, 0.044], [x - 0.02, 0.31, z - 0.075]);
  }
  // Light from above, on two posts. Tools hang on it.
  for (const x of [-0.45, 0.45]) {
    station
      .rod("accent", [x, 0, -0.03], [x, 0.46, -0.03], 0.012)
      .box("dark", [0.05, 0.012, 0.05], [x, 0.008, -0.03]);
  }
  station
    .box("accent", [0.92, 0.022, 0.03], [0, 0.455, -0.03])
    .box("light", [0.36, 0.008, 0.02], [-0.21, 0.446, -0.03])
    .box("light", [0.36, 0.008, 0.02], [0.21, 0.446, -0.03]);
  for (const x of [-0.3, -0.06, 0.12, 0.33]) {
    station
      .rod("dark", [x, 0.45, -0.03], [x, 0.27, -0.03], 0.003, 5)
      .box("shirt", [0.022, 0.045, 0.022], [x, 0.23, -0.03])
      .rod("dark", [x, 0.235, -0.03], [x, 0.21, -0.03], 0.006, 6);
  }
  const arm = new Model()
    .box("dark", [0.05, 0.05, 0.046], [-0.02, 0.118, -0.075])
    .box("shirt", [0.028, 0.024, 0.075], [-0.02, 0.132, -0.035]);
  // Each lift goes up and down by itself: for the pedals, for the saddle.
  const up = (place: number, turned: number) =>
    0.052 + 0.03 * Math.sin(turned * 0.5 + place * 1.9) * Math.sin(turned * 0.23 + place);
  return {
    shape: station.done(),
    bike: { at: [0, 0, 0], held: true },
    movers: [
      {
        shape: arm.done(),
        places: (turned) => spots.map(([x, z], n) => placed([x, up(n, turned), z])),
      },
    ],
    bikes: (place, share, turned) => {
      const [x, z] = spots[place % 4];
      // They are not all as far.
      return { at: [x, up(place % 4, turned), z], size: 0.84, done: share + 0.05 * (place % 4) };
    },
  };
}

/** Four bikes run on rollers at the same time, each in front of its own dial. */
function testStand(): MachineModel {
  const spots = times(4, (n): Spot => [-0.335 + n * 0.213, 0, 0.06]);
  const lean = 0.95; // they stand side by side, a little turned
  const angleOf = (share: number) => (1.2 - 1.4 * share) * Math.PI;
  const [high, deep] = [0.34, -0.34];
  const stand = new Model()
    .box("shell", [0.94, 0.02, 0.5], [0, 0.0, 0.06])
    .box("accent", [0.94, 0.024, 0.02], [0, 0.0, 0.31]);
  for (const [x, , z] of spots) {
    stand.box("dark", [0.35, 0.03, 0.105], [x, 0.016, z], [0, lean, 0]);
    for (const along of [-0.137, -0.077, 0.077, 0.137]) {
      const [cx, cz] = [x + Math.cos(lean) * along, z - Math.sin(lean) * along];
      const [dx, dz] = [Math.sin(lean) * 0.045, Math.cos(lean) * 0.045];
      stand.rod("steel", [cx - dx, 0.045, cz - dz], [cx + dx, 0.045, cz + dz], 0.015, 10);
    }
  }
  console(stand, 0.41, 0.25, 0.3);
  stand.back();
  for (const x of [-0.45, 0.45]) stand.rod("accent", [x, 0, deep], [x, 0.47, deep], 0.016);
  stand
    .box("shell", [0.94, 0.24, 0.05], [0, high - 0.12, deep])
    .box("accent", [0.96, 0.024, 0.06], [0, high + 0.12, deep]);
  const dials = times(4, (n): Spot => [-0.345 + n * 0.23, high, deep + 0.03]);
  for (const [x, y, z] of dials) {
    stand
      .disc("accent", 0.094, 0.012, [x, y, z], "z", 32)
      .disc("plain", 0.081, 0.016, [x, y, z], "z", 32);
    for (let tick = 0; tick < 7; tick++) {
      const angle = angleOf(tick / 6);
      const at: Spot = [x + Math.cos(angle) * 0.065, y + Math.sin(angle) * 0.065 - 0.003, z + 0.01];
      stand.box(tick > 4 ? "accent" : "dark", [0.018, 0.006, 0.004], at, [0, 0, angle]);
    }
  }
  const needle = new Model()
    .back()
    .box("dark", [0.066, 0.009, 0.005], [0.024, -0.0045, 0])
    .disc("dark", 0.011, 0.009, [0, 0, 0], "z", 12);
  const speed = (turned: number, n: number) =>
    0.62 + 0.13 * Math.sin(turned * (1.1 + n * 0.23) + n);
  return {
    shape: stand.done(),
    bike: { at: [0, 0, 0], held: true },
    rolls: true,
    movers: [
      {
        shape: needle.done(),
        places: (turned) =>
          dials.map(([x, y, z], n) =>
            placed([x, y, z + 0.015], 0, 1, 0, angleOf(speed(turned, n))),
          ),
      },
    ],
    bikes: (place, share) => ({
      at: [spots[place % 4][0], 0.052, spots[place % 4][2]],
      turn: lean,
      size: 0.84,
      done: share,
    }),
  };
}

/** By hand, as in the small factory, but for many more bikes: a long table with a roll of stickers over it,
 * and shelves full of rolls. */
function decalsTable(): MachineModel {
  const table = new Model()
    .box("dark", [0.56, 0.02, 0.2], [-0.15, 0, -0.27])
    .box("shell", [0.58, 0.1, 0.2], [-0.15, 0.015, -0.27])
    .box("wood", [0.6, 0.02, 0.22], [-0.15, 0.112, -0.27])
    .box("plain", [0.34, 0.005, 0.06], [-0.15, 0.131, -0.22])
    .box("accent", [0.07, 0.08, 0.12], [-0.14, 0.132, -0.25])
    .box("dark", [0.078, 0.014, 0.125], [-0.14, 0.2, -0.25]);
  for (const [n, x] of [-0.28, -0.23, -0.06, -0.01].entries()) {
    table.box(n % 2 ? "shirt" : "accent", [0.032, 0.004, 0.03], [x, 0.135, -0.22]);
  }
  // Shelves with rolls, one above the other.
  for (const x of [0.2, 0.44]) {
    for (const z of [-0.4, -0.2]) table.rod("accent", [x, 0, z], [x, 0.36, z], 0.01);
  }
  for (const [row, y] of [0.05, 0.16, 0.27].entries()) {
    table.box("shell", [0.26, 0.012, 0.22], [0.32, y, -0.3]);
    for (let n = 0; n < 3; n++) {
      const at: Spot = [0.246 + n * 0.074, y + 0.047, -0.3];
      table
        .disc((["shell", "wood", "soft"] as const)[(n + row) % 3], 0.034, 0.14, at, "z", 18)
        .disc((["accent", "shirt", "dark"] as const)[(n + 2 * row) % 3], 0.016, 0.144, at, "z", 12);
    }
  }
  table
    .disc("dark", 0.075, 0.016, [0.05, 0.018, 0.13], "y", 24)
    .rod("steel", [0.032, 0.02, 0.09], [0.032, 0.2, 0.09], 0.012)
    .box("shirt", [0.036, 0.03, 0.05], [0.032, 0.17, 0.112])
    // A warm lamp that dries them.
    .rod("dark", [0.33, 0, 0.12], [0.33, 0.33, 0.12], 0.01)
    .rod("dark", [0.33, 0.33, 0.12], [0.2, 0.37, 0.12], 0.008)
    .box("accent", [0.17, 0.02, 0.07], [0.14, 0.355, 0.12])
    .box("light", [0.15, 0.006, 0.05], [0.14, 0.35, 0.12]);
  const reel = (radius: number, at: Spot, speed: number) => {
    const roll = new Model()
      .back()
      .loop("plain", [0, radius, radius * 0.35, 0.055], [0, 0, 0])
      .loop("accent", [0, radius * 0.66, radius * 0.3, 0.06], [0, 0, 0]);
    for (let bar = 0; bar < 3; bar++) {
      roll.box("shirt", [radius * 0.7, 0.011, 0.064], [0, -0.005, 0], [0, 0, (bar * TURN) / 6]);
    }
    table.rod("dark", [at[0], 0.12, at[2] - 0.04], [at[0], at[1], at[2] - 0.04], 0.012);
    const places = (turned: number) => [placed(at, 0, 1, 0, -turned * speed)];
    return { shape: roll.done(), places };
  };
  const movers = [reel(0.1, [-0.36, 0.26, -0.28], 1.3), reel(0.066, [0.06, 0.21, -0.28], 2)];
  return {
    shape: table.done(),
    bike: { at: [0, 0, 0], held: true },
    movers,
    bikes: (_, share): BikeOn => ({ at: [0.05, 0.06, 0.13], size: 0.86, done: share }),
  };
}
