// What a visitor changes in a factory: each function takes a factory file and gives another one. Who is
// hired, who learns what and where a new machine goes is decided in Rust (rust/src/edit.rs), and whether it
// can work too (rust/src/check.rs). No React here.

import {
  factoryMistakes,
  hallOfSize,
  addMachine as machineAdded,
  machineAt as machineOn,
  takeAway as machineTaken,
  type PastOrders,
  pageNumbers,
  plannedChanges,
  emptyHall as rustEmptyHall,
  setMachines as rustSetMachines,
  setMechanics as rustSetMechanics,
  setPeople as rustSetPeople,
  setWhoKnow as rustSetWhoKnow,
  withPrices as rustWithPrices,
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

/** The file itself where Rust changed nothing in it: the page tells by that whether one changed something. */
const unlessSame = (file: FactoryFile, next: FactoryFile): FactoryFile =>
  JSON.stringify(next) === JSON.stringify(file) ? file : next;

/** A file without prices gets the examples, for the steps that it has. Without money there is nothing to buy. */
export const withPrices = (file: FactoryFile, examples: FactoryFile): FactoryFile =>
  unlessSame(file, rustWithPrices(file, examples));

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
  return why ?? withMachines(next, changes);
}

/** The file with these sentences about machines. Those about people stay as they are: the page can't plan
 * who is hired or let go (rust/src/hiring.rs). */
export function withMachines(file: FactoryFile, changes: Planned[]): FactoryFile {
  const people = (file.planned_changes ?? []).filter((one) => /: (hire|\d+ fewer) /.test(one));
  return { ...file, planned_changes: [...changes.map((one) => one.line), ...people] };
}

/** Like "row 4, column 8" in it. */
export const inPlan = ([row, column]: Square) => `row ${row + 1}, column ${column + 1}`;

/** The factory for the weeks in which all of this happens. */
export function withPlan(factory: Factory, file: FactoryFile, { changes }: Plan): Factory {
  if (changes.length === 0 && !file.planned_changes?.length) return factory;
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

const signsOn = ({ map }: FactoryFile) => map.squares.map((row) => row.trim().split(/\s+/));
export const signAt = (file: FactoryFile, [row, column]: Square): string | undefined =>
  signsOn(file)[row]?.[column];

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

export const machineAt = (
  file: FactoryFile,
  [row, column]: Square,
): FactoryFile["machines"][number] | undefined => machineOn(file, row, column);
export const machinesFor = (file: FactoryFile, step: string) =>
  file.machines.filter((machine) => machine.step === step).length;

export const addMachine = (file: FactoryFile, step: string, [row, column]: Square): FactoryFile =>
  machineAdded(file, step, row, column);
export const takeAway = (file: FactoryFile, [row, column]: Square): FactoryFile =>
  machineTaken(file, row, column);

/** A machine or a waiting area, to a free square. */
export function move(file: FactoryFile, from: Square, to: Square): FactoryFile {
  const squares = signsOn(file);
  [squares[to[0]][to[1]], squares[from[0]][from[1]]] = [squares[from[0]][from[1]], "."];
  return drawn(file, squares);
}

/** The hall of this factory without a machine. */
export const emptyHall = (file: FactoryFile): FactoryFile => rustEmptyHall(file);

// People. The page says how many know a step, and never who.

const inShift = (file: FactoryFile, shift: string) =>
  Object.entries(file.workers).filter(([, person]) => person.shift === shift);
export const peopleIn = (file: FactoryFile, shift: string) => inShift(file, shift).length;
export const whoKnow = (file: FactoryFile, shift: string, step: string) =>
  inShift(file, shift).filter(([, { speed }]) => step in speed).length;
export const mechanicsIn = ({ mechanics }: FactoryFile, shift: string) =>
  Object.values(mechanics).filter((one) => one.shift === shift).length;

/** As near to so many as can be. */
export const setPeople = (file: FactoryFile, shift: string, wanted: number): FactoryFile =>
  unlessSame(file, rustSetPeople(file, shift, wanted));
export const setWhoKnow = (
  file: FactoryFile,
  shift: string,
  step: string,
  wanted: number,
): FactoryFile => unlessSame(file, rustSetWhoKnow(file, shift, step, wanted));
export const setMechanics = (file: FactoryFile, shift: string, wanted: number): FactoryFile =>
  unlessSame(file, rustSetMechanics(file, shift, wanted));
export const setMachines = (file: FactoryFile, step: string, wanted: number): FactoryFile =>
  unlessSame(file, rustSetMachines(file, step, wanted));
