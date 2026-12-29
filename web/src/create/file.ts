// What a visitor changes in a factory: each function takes a factory file and gives another one. Whether
// it can work is never decided here, only in Rust (rust/src/check.rs). No React here.

import {
  factoryMistakes,
  hallOfSize,
  type PastOrders,
  pageNumbers,
  plannedChanges,
} from "../../../rust/web/pkg/bikefactory_core.js";
import type { Factory, Square } from "../simulator.ts";

/** The entries of data/factory.json that the page changes. All others stay as they are. */
export type FactoryFile = {
  bikes_per_day: number;
  steps: string[];
  shifts: Record<string, unknown>;
  machines: { id: string; step: string }[];
  map: { signs: Record<string, string>; squares: string[]; metres_per_square: number };
  workers: Record<string, { shift: string; speed: Record<string, number> }>;
  mechanics: Record<string, { shift: string }>;
  money?: { currency: string };
  /** Material that has to be bought. The page only changes how much fits in the warehouse. */
  stock?: { warehouse_m3: number };
  money_to_invest?: number;
  machines_to_buy?: Offer[];
  /** What the boss does later: "day 6: buy Gear bench for row 4, column 8". */
  planned_changes?: string[];
};

/** A machine that can be bought, and what such a one is sold for. */
export type Offer = {
  id: string;
  step: string;
  price: number;
  sold_for: number;
  there_after_working_days: number;
  where_from: string;
};

/** A file without prices gets the examples, for the steps that it has. Without money there is nothing to buy. */
export function withPrices(file: FactoryFile, examples: FactoryFile): FactoryFile {
  if (file.machines_to_buy?.length || file.money === undefined) return file;
  const { machines_to_buy = [], money_to_invest } = examples;
  const offers = machines_to_buy.filter(({ step }) => file.steps.includes(step));
  return { money_to_invest, ...file, machines_to_buy: offers };
}

/** What the page draws and plays. With past orders, those say how many bikes a day are usual. */
export function factoryOf(file: FactoryFile, past?: PastOrders): Factory {
  if (past === undefined) return pageNumbers(file);
  const numbers = pageNumbers({ ...file, bikes_per_day: past.bikesPerDay() });
  return { ...numbers, firstMonday: past.firstMonday() };
}

/** The plan of the boss, as `for_page` in rust/src/changes.rs reads it. In cents. */
export type Plan = { days: number; moneyLeft: number; changes: Planned[] };
/** One sentence of it. Those that Rust can't understand have no `day`, and those that can't be done say `why`. */
export type Planned = {
  line: string;
  why: string | null;
  day: number | null;
  verb: "buy" | "move" | "sell" | null;
  name: string | null; // of the offer or the machine
  square: Square | null;
  machine: number | null; // its place in the list. Bought ones come after those of the file.
  step: string | null;
  sign: string | null;
  price: number | null;
  soldFor: number | null;
  arrives: number | null; // on this day, if it is bought
};
export const planOf = (file: FactoryFile, past?: PastOrders): Plan =>
  plannedChanges(file, past?.days());

/** With one sentence more in the plan. Or why that can't be done: then nothing changes. */
export function planMore(file: FactoryFile, line: string, past?: PastOrders): FactoryFile | string {
  const next = { ...file, planned_changes: [...(file.planned_changes ?? []), line] };
  const { changes } = planOf(next, past); // in the order in which it happens
  const why = changes.findLast((one) => one.line === line)?.why;
  return why ?? { ...next, planned_changes: changes.map((one) => one.line) };
}

/** Like "row 4, column 8" in it. */
export const inPlan = ([row, column]: Square) => `row ${row + 1}, column ${column + 1}`;

/** The factory for the weeks in which all of this happens. */
export function withPlan(factory: Factory, file: FactoryFile, { changes }: Plan): Factory {
  if (changes.length === 0) return factory;
  const bought = changes.flatMap(({ verb, step, sign }) => {
    if (verb !== "buy" || step === null || sign === null) return [];
    const name = `${step} ${sign.replace(/\D+/, "")}`; // like the others
    return [{ sign, name, step: file.steps.indexOf(step) }];
  });
  return { ...factory, file, machines: [...factory.machines, ...bought] };
}

/** One thing that can't work. `place`: where in the file, like "steps.Paint" or "map.squares.P1". */
export type Mistake = { place: string; sentence: string };
export const mistakesOf = (file: unknown): Mistake[] =>
  factoryMistakes(file).map(({ place, sentence }) => ({ place, sentence }));

/** The sign of what the carts can't get to, if the mistake is about that. */
export const unreachable = ({ place }: Mistake): string | undefined =>
  /^map\.squares\.([A-Z]\d+|[a-z])$/.exec(place)?.[1];

const isFree = (sign: string | undefined) => sign === ".";
const same = ([r1, c1]: Square, [r2, c2]: Square) => r1 === r2 && c1 === c2;
const signsOn = ({ map }: FactoryFile) => map.squares.map((row) => row.trim().split(/\s+/));
export const signAt = (file: FactoryFile, [row, column]: Square): string | undefined =>
  signsOn(file)[row]?.[column];

const letterOf = ({ map }: FactoryFile, step: string) =>
  Object.keys(map.signs).find((letter) => map.signs[letter] === step) ?? "";

/** On the map a machine is the letter of its step and its number: W3 is the third one for Weld. */
function signsOfMachines(file: FactoryFile): string[] {
  const soFar = new Map<string, number>();
  return file.machines.map(({ step }) => {
    const number = (soFar.get(step) ?? 0) + 1;
    soFar.set(step, number);
    return `${letterOf(file, step)}${number}`;
  });
}

/** The same factory with these signs on its map. */
function drawn(file: FactoryFile, squares: string[][]): FactoryFile {
  const lines = squares.map((row) =>
    row
      .map((sign) => sign.padEnd(3))
      .join(" ")
      .trimEnd(),
  );
  return { ...file, map: { ...file.map, squares: lines } };
}

/** Without the outer walls, in metres. */
export function hallOf(file: FactoryFile): { length: number; width: number } {
  const [rows, metres] = [signsOn(file), file.map.metres_per_square];
  return { length: (rows[0].length - 2) * metres, width: (rows.length - 2) * metres };
}

/** As near to it as what stands in the hall allows. `why`: what is in the way (rust/src/hall.rs). */
export function setHall(
  file: FactoryFile,
  { length, width }: { length: number; width: number },
): { file: FactoryFile; why?: string } {
  const squares = (metres: number) => Math.round(metres / file.map.metres_per_square) + 2;
  const hall = hallOfSize(file, squares(width), squares(length));
  const next = drawn(
    file,
    hall.squares.map((row) => row.split(" ")),
  );
  const isSame = signsOn(next).join() === signsOn(file).join();
  return { file: isSame ? file : next, why: hall.inTheWay };
}

type Standing = { machine: FactoryFile["machines"][number]; at: Square };

function standing(file: FactoryFile): Standing[] {
  const squares = new Map<string, Square>();
  signsOn(file).forEach((row, r) => {
    row.forEach((sign, c) => {
      squares.set(sign, [r, c]);
    });
  });
  const signs = signsOfMachines(file);
  return file.machines.flatMap((machine, n) => {
    const at = squares.get(signs[n]);
    return at ? [{ machine, at }] : [];
  });
}

/** The same factory with these machines. Their numbers follow from their order, so the map gets them again. */
function withMachines(file: FactoryFile, all: Standing[]): FactoryFile {
  const squares = signsOn(file);
  for (const { at } of standing(file)) squares[at[0]][at[1]] = ".";
  const machines = all.map(({ machine }) => machine);
  signsOfMachines({ ...file, machines }).forEach((sign, n) => {
    const [row, column] = all[n].at;
    squares[row][column] = sign;
  });
  return drawn({ ...file, machines }, squares);
}

export const machineAt = (file: FactoryFile, at: Square) =>
  standing(file).find((one) => same(one.at, at))?.machine;
export const machinesFor = (file: FactoryFile, step: string) =>
  file.machines.filter((machine) => machine.step === step).length;

export function addMachine(file: FactoryFile, step: string, at: Square): FactoryFile {
  const ids = file.machines.map(({ id }) => id);
  let number = 1;
  while (ids.includes(`${step.toLowerCase()}-${number}`)) number++;
  const machine = { id: `${step.toLowerCase()}-${number}`, step };
  return withMachines(file, [...standing(file), { machine, at }]);
}

export const takeAway = (file: FactoryFile, at: Square): FactoryFile =>
  withMachines(
    file,
    standing(file).filter((one) => !same(one.at, at)),
  );

/** A machine or a waiting area, to a free square. */
export function move(file: FactoryFile, from: Square, to: Square): FactoryFile {
  const squares = signsOn(file);
  [squares[to[0]][to[1]], squares[from[0]][from[1]]] = [squares[from[0]][from[1]], "."];
  return drawn(file, squares);
}

/** Where a new machine would go: near its waiting area, in nobody's way. */
export function placeFor(file: FactoryFile, step: string): Square | undefined {
  const squares = signsOn(file);
  const all = squares.flatMap((row, r) => row.map((_, c): Square => [r, c]));
  const area = all.find((at) => signAt(file, at) === letterOf(file, step).toLowerCase()) ?? [0, 0];
  const around = ([r, c]: Square) =>
    [squares[r - 1]?.[c], squares[r + 1]?.[c], squares[r][c - 1], squares[r][c + 1]].filter(isFree);
  const inTheWay = (at: Square) => (around(at).length > 1 ? 2 : 0);
  const far = (at: Square) => Math.hypot(at[0] - area[0], at[1] - area[1]) + inTheWay(at);
  const free = all.filter(([r, c]) => isFree(squares[r][c]));
  const blocked = (one: FactoryFile) =>
    mistakesOf(one).flatMap(({ place }) => (place.startsWith("map") ? [place] : []));
  const before = blocked(file);
  return free
    .sort((one, other) => far(one) - far(other))
    .find((at) => blocked(addMachine(file, step, at)).every((place) => before.includes(place)));
}

/** The hall of this factory without a machine. Each step keeps its waiting area: they stand along both
 * walls in the order of the work, from the first door around to the second one. */
export function emptyHall(file: FactoryFile): FactoryFile {
  const squares = signsOn(file).map((row) =>
    row.map((sign) => (/^([a-z]|[A-Z]\d+)$/.test(sign) ? "." : sign)),
  );
  const free = squares.flatMap((row, r) => {
    const columns = row.flatMap((sign, c) => (isFree(sign) ? [c] : []));
    return columns.length > 0 ? [{ r, columns }] : [];
  });
  const [first, last] = [free[0], free[free.length - 1]];
  const half = Math.ceil(file.steps.length / 2);
  file.steps.forEach((step, n) => {
    const { r, columns } = n < half ? first : last;
    const place = n < half ? n : 2 * half - 1 - n;
    const column = columns[Math.floor(((place + 0.5) * columns.length) / half)];
    squares[r][column] = letterOf(file, step).toLowerCase();
  });
  return drawn({ ...file, machines: [] }, squares);
}

// People. The page says how many know a step, and never who.

const inShift = (file: FactoryFile, shift: string) =>
  Object.entries(file.workers).filter(([, person]) => person.shift === shift);
export const peopleIn = (file: FactoryFile, shift: string) => inShift(file, shift).length;
export const whoKnow = (file: FactoryFile, shift: string, step: string) =>
  inShift(file, shift).filter(([, { speed }]) => step in speed).length;
export const mechanicsIn = ({ mechanics }: FactoryFile, shift: string) =>
  Object.values(mechanics).filter((one) => one.shift === shift).length;

/** A name that nobody has. */
function newName({ workers, mechanics }: FactoryFile, job: string): string {
  let number = 1;
  while (`${job} ${number}` in workers || `${job} ${number}` in mechanics) number++;
  return `${job} ${number}`;
}
const without = <Entry>(all: Record<string, Entry>, name: string): Record<string, Entry> =>
  Object.fromEntries(Object.entries(all).filter(([other]) => other !== name));

/** One more in this shift: they know the step that the fewest know, at the usual speed. */
function hire(file: FactoryFile, shift: string): FactoryFile {
  const known = (step: string) => whoKnow(file, shift, step);
  const [step] = file.steps.toSorted((one, other) => known(one) - known(other));
  const person = { shift, speed: { [step]: 1 } };
  return { ...file, workers: { ...file.workers, [newName(file, "Worker")]: person } };
}

/** One more knows it: of those who don't, the one who knows the least. */
function teach(file: FactoryFile, shift: string, step: string): FactoryFile {
  const others = inShift(file, shift).filter(([, { speed }]) => !(step in speed));
  const [first] = others.toSorted(([, one], [, other]) => skills(one) - skills(other));
  if (first === undefined) return file; // everybody knows it
  const [name, { speed }] = first;
  return {
    ...file,
    workers: { ...file.workers, [name]: { shift, speed: { ...speed, [step]: 1 } } },
  };
}
const skills = ({ speed }: { speed: Record<string, number> }) => Object.keys(speed).length;

/** One fewer: of those who know it, the one who knows the most. Who knew only this is gone. */
function forget(file: FactoryFile, shift: string, step: string): FactoryFile {
  const those = inShift(file, shift).filter(([, { speed }]) => step in speed);
  const [first] = those.toSorted(([, one], [, other]) => skills(other) - skills(one));
  if (first === undefined) return file;
  const [name, { speed }] = first;
  if (skills({ speed }) === 1) return { ...file, workers: without(file.workers, name) };
  return { ...file, workers: { ...file.workers, [name]: { shift, speed: without(speed, step) } } };
}

/** Does it again and again, until there are so many. */
function until(
  file: FactoryFile,
  wanted: number,
  count: (file: FactoryFile) => number,
  more: (file: FactoryFile) => FactoryFile,
  fewer: (file: FactoryFile) => FactoryFile,
): FactoryFile {
  let now = file;
  while (count(now) !== wanted) {
    const next = count(now) < wanted ? more(now) : fewer(now);
    if (next === now) break;
    now = next;
  }
  return now;
}

export const setPeople = (file: FactoryFile, shift: string, wanted: number) =>
  until(
    file,
    wanted,
    (now) => peopleIn(now, shift),
    (now) => hire(now, shift),
    (now) => ({ ...now, workers: without(now.workers, inShift(now, shift).at(-1)?.[0] ?? "") }),
  );

export const setWhoKnow = (file: FactoryFile, shift: string, step: string, wanted: number) =>
  until(
    file,
    wanted,
    (now) => whoKnow(now, shift, step),
    (now) => teach(now, shift, step),
    (now) => forget(now, shift, step),
  );

export const setMechanics = (file: FactoryFile, shift: string, wanted: number) =>
  until(
    file,
    wanted,
    (now) => mechanicsIn(now, shift),
    (now) => ({
      ...now,
      mechanics: { ...now.mechanics, [newName(now, "Mechanic")]: { shift } },
    }),
    (now) => {
      const those = Object.keys(now.mechanics).filter(
        (name) => now.mechanics[name].shift === shift,
      );
      return { ...now, mechanics: without(now.mechanics, those.at(-1) ?? "") };
    },
  );

/** The last machines of the step go first, and new ones get a place by themselves. */
export const setMachines = (file: FactoryFile, step: string, wanted: number) =>
  until(
    file,
    wanted,
    (now) => machinesFor(now, step),
    (now) => {
      const at = placeFor(now, step);
      return at ? addMachine(now, step, at) : now;
    },
    (now) => {
      const last = standing(now).findLast(({ machine }) => machine.step === step);
      return last ? takeAway(now, last.at) : now;
    },
  );
