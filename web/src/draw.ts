// Draws one factory (the flat view, D-043), on two canvases that lie on each other. `drawFloor` draws all that only
// changes at a whole minute. `drawMotion` draws what moves in between, up to 60 times a second.
// Plain TypeScript, no React.

import { cartsAt, exitSpot, type Point } from "./carts.ts";
import { type Area, bikeOf, type Floor, type Machine, type Person, type State } from "./day.ts";
import { drawKinds, drawWarehouse } from "./drawWarehouse.ts";
import {
  BUSY,
  DARK,
  DEEP,
  drawBike,
  drawCart,
  drawCross,
  drawHourglass,
  drawMechanic,
  drawOrders,
  drawParcel,
  drawPerson,
  font,
  INK,
  LINE,
  type Look,
  PAPER,
  PERSON,
  type Pen,
  paint,
  TEXT,
  TROUBLE,
  WALL,
} from "./figures.ts";
import { type Focus, spotOf, tracksOf } from "./focus.ts";
import { MINUTES_PER_DAY, type Moves, madeFor, type Order } from "./moves.ts";
import type { Factory, Warehouse } from "./simulator.ts";
import { hasKinds } from "./stock.ts";

// The outer ring of the map is wall. Only a strip of it is shown, so that the squares are larger.
const CUT = 0.9;
const ROOM = 0.92; // the height of the break room, below the hall
const STOCK = 0.86; // the height of the warehouse, above it
const KINDS = 0.6; // and more for the kinds of parts, if there are some
const stockOf = (factory: Factory) =>
  factory.materials ? STOCK + (hasKinds(factory) ? KINDS : 0) : 0;
/** Where the picture begins on the map. */
const topOf = (factory: Factory) => CUT - stockOf(factory);
export const shape = (factory: Factory) => ({
  columns: factory.squares[0].length - 2 * CUT,
  rows: factory.squares.length - CUT - topOf(factory) + ROOM,
});

export const NAMED = 42; // pixels. In a smaller square nobody could read a name.

/** Makes the canvas as sharp as the screen, and gives a pen that counts in CSS pixels. */
export function penFor(
  canvas: HTMLCanvasElement | null,
  width: number,
  height: number,
): Pen | undefined {
  if (canvas === null) return undefined;
  const sharp = Math.min(window.devicePixelRatio || 1, 3);
  const [across, down] = [Math.round(width * sharp), Math.round(height * sharp)];
  if (canvas.width !== across || canvas.height !== down) {
    canvas.width = across;
    canvas.height = down;
  }
  const pen = canvas.getContext("2d") ?? undefined;
  pen?.setTransform(sharp, 0, 0, sharp, 0, 0);
  pen?.clearRect(0, 0, width, height);
  return pen;
}

/** Moves the pen, so that it counts from the corner of the map, and gives the size of a square. */
function onTheMap(pen: Pen, factory: Factory, width: number): number {
  const size = width / shape(factory).columns;
  pen.translate(-CUT * size, -topOf(factory) * size);
  return size;
}

/** From a point of a picture of this width to the squares of the map, */
export function toMap(factory: Factory, width: number, [x, y]: Point): Point {
  const size = width / shape(factory).columns;
  return [x / size + CUT, y / size + topOf(factory)];
}
/** and back. */
export function toPicture(factory: Factory, width: number, [x, y]: Point): Point {
  const size = width / shape(factory).columns;
  return [(x - CUT) * size, (y - topOf(factory)) * size];
}

/** The upper left corner of each thing on the map, in squares. */
function corners(factory: Factory): Map<string, [x: number, y: number]> {
  const at = new Map<string, [number, number]>();
  factory.squares.forEach((row, y) => {
    row.forEach((sign, x) => {
      at.set(sign, [x, y]);
    });
  });
  return at;
}

export function drawFloor(
  ...[pen, factory, floor, width, warehouse]: [Pen, Factory, Floor, number, Warehouse?]
): void {
  const size = onTheMap(pen, factory, width);
  const at = corners(factory);
  const corner = (sign: string): [number, number] => {
    const [x, y] = at.get(sign) ?? [0, 0];
    return [x * size, y * size];
  };
  drawBuilding(pen, factory, corner, size, floor.minute % MINUTES_PER_DAY);
  factory.areas.forEach(({ sign, step }, number) => {
    const places = factory.numbers.places[number];
    drawArea(pen, ...corner(sign), size, step, floor.areas[number], places);
  });
  // The glow first, so that it never covers a neighbour.
  factory.machines.forEach(({ sign }, number) => {
    const { state, stuck } = floor.machines[number];
    if (state !== "blocked" || stuck === undefined) return;
    glow(pen, ...corner(sign), size, floor.minute - stuck.since);
  });
  factory.machines.forEach(({ sign, name }, number) => {
    const machine = floor.machines[number];
    if (machine.state === "away") return;
    const worker = machine.job && floor.workers[machine.job.workers[0]];
    const { job } = machine;
    const learner = job?.lesson === undefined ? undefined : floor.workers[job.workers[1]];
    const isOther = machine.step !== madeFor(factory, number);
    const label = isOther ? `\u2192${factory.areas[machine.step].step}` : name; // it was converted
    drawMachine(pen, ...corner(sign), size, label, machine, floor.minute, worker, learner);
  });
  drawBreakRoom(pen, factory, floor, size);
  const wide = (factory.squares[0].length - 1.9) * size;
  if (!factory.materials) return;
  const [top, high] = [(topOf(factory) + 0.02) * size, (STOCK - 0.12) * size];
  drawWarehouse(pen, factory, warehouse, [0.95 * size, top, wide, high]);
  if (hasKinds(factory) && warehouse) {
    const below = [0.95 * size, top + high + 0.06 * size, wide, (KINDS - 0.08) * size] as const;
    drawKinds(pen, factory, warehouse, [...below]);
  }
}

function drawBuilding(
  pen: Pen,
  factory: Factory,
  corner: (sign: string) => [number, number],
  size: number,
  minuteOfDay: number,
): void {
  const columns = factory.squares[0].length;
  const rows = factory.squares.length;
  const wall = 0.95 * size;
  const [across, down] = [columns * size - 2 * wall, rows * size - 2 * wall];
  // It gets darker from the afternoon on.
  const night = Math.min(Math.max((minuteOfDay - 420) / 360, 0), 1);
  pen.fillStyle = `rgba(28,44,51,${0.16 + 0.22 * night})`;
  pen.fillRect(wall, wall, across, down);
  pen.strokeStyle = "rgba(255,255,255,.2)";
  pen.lineWidth = 1;
  pen.beginPath();
  for (let x = 2; x < columns - 1; x++) {
    pen.moveTo(x * size, wall);
    pen.lineTo(x * size, wall + down);
  }
  for (let y = 2; y < rows - 1; y++) {
    pen.moveTo(wall, y * size);
    pen.lineTo(wall + across, y * size);
  }
  pen.stroke();
  // The walls, with a gap for each door.
  pen.strokeStyle = WALL;
  pen.lineWidth = Math.max(size * 0.05, 1.5);
  pen.strokeRect(wall, wall, across, down);
  pen.font = font(Math.max(size * 0.24, 9));
  pen.textAlign = "left";
  pen.textBaseline = "alphabetic";
  for (const door of ["IN", "OUT"]) {
    const [, y] = corner(door);
    pen.fillStyle = PAPER;
    pen.fillRect(size * 0.8, y + size * 0.1, size * 0.18, size * 0.8);
    pen.fillStyle = TEXT;
    pen.fillText(door === "IN" ? "In" : "Out", size * 1.06, y + size * 0.32);
  }
}

function drawArea(
  pen: Pen,
  x: number,
  y: number,
  size: number,
  step: string,
  { onPaper, slots, full }: Area,
  places: number | null, // null: no limit
): void {
  pen.strokeStyle = full ? TROUBLE : "rgba(255,255,255,.9)";
  pen.lineWidth = full ? Math.max(size * 0.06, 2) : 1;
  pen.setLineDash(full ? [] : [size * 0.08, size * 0.07]);
  pen.strokeRect(x + size * 0.06, y + size * 0.06, size * 0.88, size * 0.88);
  pen.setLineDash([]);
  const isPaper = places === null;
  const named = size >= NAMED && step !== "";
  if (named) {
    pen.font = font(size * 0.23, 500);
    pen.textAlign = "left";
    pen.textBaseline = "alphabetic";
    pen.fillStyle = TEXT;
    pen.fillText(isPaper ? "Orders" : step, x + size * 0.12, y + size * 0.28, size * 0.76);
  }
  if (isPaper && onPaper > 0) {
    drawOrders(pen, x + size * 0.28, y + size * (named ? 0.62 : 0.5), size * 0.38);
    pen.font = font(size * (onPaper < 100 ? 0.36 : 0.26), 700);
    pen.textAlign = "center";
    pen.fillStyle = TEXT;
    const [middle, line] = [x + size * 0.72, y + size * (named ? 0.75 : 0.61)];
    pen.fillText(String(onPaper), middle, line, size * 0.42);
  }
  // A rack: the bikes stand close together, each in its slot. More than fit only after a breakdown.
  const count = Math.max(places ?? 0, slots.length);
  const rows = named ? 2 : count > 6 ? 3 : 2;
  const across = Math.ceil(count / rows);
  const [wide, high] = [(size * 0.84) / across, (size * (named ? 0.6 : 0.84)) / rows];
  const bikeSize = Math.min(wide * 1.45, high * 1.05, size * 0.4);
  for (let slot = 0; slot < count; slot++) {
    const middleX = x + size * 0.08 + ((slot % across) + 0.5) * wide;
    const middleY = y + size * 0.95 - (rows - Math.floor(slot / across) - 0.5) * high;
    const bike = slots[slot];
    if (typeof bike === "object") {
      drawBike(pen, middleX, middleY, bikeSize, bike);
      continue;
    }
    pen.beginPath();
    pen.arc(middleX, middleY, bike === "kept" ? size * 0.055 : size * 0.022, 0, 7);
    pen.fillStyle = "rgba(255,255,255,.8)";
    pen.strokeStyle = TEXT;
    pen.lineWidth = 1.2;
    if (bike === "kept") pen.stroke();
    else pen.fill();
  }
}

function glow(pen: Pen, x: number, y: number, size: number, minutes: number): void {
  const radius = size * (0.75 + 0.4 * Math.min(minutes / 60, 1)); // grows for an hour
  const [middleX, middleY] = [x + size / 2, y + size / 2];
  const light = pen.createRadialGradient(middleX, middleY, size * 0.3, middleX, middleY, radius);
  light.addColorStop(0, "rgba(255,90,54,.8)");
  light.addColorStop(1, "rgba(255,90,54,0)");
  pen.fillStyle = light;
  pen.fillRect(x - size, y - size, 3 * size, 3 * size);
}

const GROUND: Record<State, string> = {
  idle: DARK,
  works: BUSY,
  "changes colour": BUSY,
  blocked: TROUBLE,
  "waits for part": DEEP,
  "waits for mechanic": DEEP,
  "in repair": DEEP,
  "in conversion": DEEP,
  moving: DEEP,
  away: DARK, // never drawn
};

function drawMachine(
  pen: Pen,
  x: number,
  y: number,
  size: number,
  name: string, // "Weld 4", "→Weld" after a conversion, or nothing in the legend
  { state, bikes, job, partArrives }: Machine,
  minute: number,
  worker?: Person,
  learner?: Person, // who learns along with the job
): void {
  const named = size >= NAMED && name !== "";
  const [step, number = ""] = name.split(" ");
  pen.fillStyle = GROUND[state];
  pen.strokeStyle = LINE;
  pen.lineWidth = 1.2;
  pen.beginPath();
  pen.roundRect(x + size * 0.05, y + size * 0.05, size * 0.9, size * 0.9, size * 0.09);
  pen.fill();
  pen.stroke();
  pen.textBaseline = "alphabetic";
  if (named) {
    pen.textAlign = "right";
    pen.font = font(size * 0.56, 700);
    pen.fillStyle = "rgba(255,255,255,.2)";
    pen.fillText(number, x + size * 0.9, y + size * 0.87);
    pen.textAlign = "left";
    pen.font = font(size * 0.255);
    pen.fillStyle = INK;
    pen.fillText(step, x + size * 0.11, y + size * 0.28, size * 0.78);
  }
  const middle = y + size * (named ? 0.62 : 0.5);
  const wide = size * (named ? 0.5 : 0.54);
  if (state === "changes colour" && job?.newColour) {
    drawNewColour(pen, x, middle, size, job.newColour, named);
  } else if (bikes.length > 0) {
    const bikeX = x + size * (learner ? 0.33 : worker ? 0.39 : 0.49);
    drawBike(pen, bikeX, middle, wide, bikes[0]);
    if (bikes.length > 1) drawNumber(pen, bikeX, middle + size * 0.02, size, bikes.length);
  }
  if (worker && learner) {
    // Side by side, and the learner a little smaller.
    drawPerson(pen, x + size * 0.68, middle + size * 0.02, size * 0.31, !worker.onShift);
    drawPerson(pen, x + size * 0.88, middle + size * 0.05, size * 0.24, !learner.onShift);
  } else if (worker) {
    drawPerson(pen, x + size * 0.79, middle + size * 0.02, size * 0.38, !worker.onShift);
  }
  if (GROUND[state] !== DEEP) return;
  if (state === "moving") {
    drawHourglass(pen, x + size * 0.5, middle, size * 0.34);
    return;
  }
  if (state !== "in conversion") drawCross(pen, x + size * 0.35, middle, size * 0.19);
  const side = x + size * 0.76;
  if (state === "in repair" || state === "in conversion") {
    drawMechanic(pen, side - size * 0.07, middle + size * 0.02, size * 0.36);
  } else if (state === "waits for mechanic") {
    drawHourglass(pen, side, middle, size * 0.34);
  } else {
    drawParcel(pen, side, middle - size * 0.04, size * 0.26);
    if (!named || partArrives === undefined) return;
    pen.font = font(size * 0.21);
    pen.textAlign = "center";
    pen.fillStyle = INK;
    pen.fillText(`${Math.ceil((partArrives - minute) / 60)} h`, side, y + size * 0.88);
  }
}

/** How many bikes are here together: in a small circle, on the picture of the first one. */
function drawNumber(pen: Pen, x: number, y: number, size: number, bikes: number): void {
  pen.beginPath();
  pen.arc(x, y, size * 0.15, 0, 7);
  pen.fillStyle = INK;
  pen.fill();
  pen.font = font(size * 0.22, 700);
  pen.textAlign = "center";
  pen.textBaseline = "middle";
  pen.fillStyle = DEEP;
  pen.fillText(String(bikes), x, y + size * 0.01);
  pen.textBaseline = "alphabetic";
}

/** From which colour to which, in words where there is room for them. */
function drawNewColour(
  pen: Pen,
  x: number,
  middle: number,
  size: number,
  { from, to }: { from: string; to: string },
  named: boolean,
): void {
  if (named) {
    pen.textAlign = "left";
    pen.font = font(size * 0.23, 700);
    pen.lineJoin = "round";
    pen.lineWidth = size * 0.05;
    [from, `\u2192 ${to}`].forEach((word, line) => {
      const y = middle + size * (0.23 * line - 0.03);
      const colour = [from, to][line];
      pen.strokeStyle = colour === "black" ? LINE : DEEP;
      pen.strokeText(word, x + size * 0.11, y, size * 0.5);
      pen.fillStyle = paint(colour);
      pen.fillText(word, x + size * 0.11, y, size * 0.5);
    });
    return;
  }
  pen.lineWidth = 1;
  pen.strokeStyle = LINE;
  [from, to].forEach((colour, place) => {
    pen.fillStyle = paint(colour);
    pen.beginPath();
    pen.arc(x + size * (0.2 + 0.36 * place), middle, size * 0.1, 0, 7);
    pen.fill();
    pen.stroke();
  });
  pen.beginPath();
  pen.moveTo(x + size * 0.33, middle - size * 0.09);
  pen.lineTo(x + size * 0.42, middle);
  pen.lineTo(x + size * 0.33, middle + size * 0.09);
  pen.stroke();
}

/** Below the hall: everybody on shift has a spot here. It is empty while they are at a machine. */
const ROOM_FOR_WORDS = 3.35; // squares, at the left of the room below the hall

/** Where below the hall everybody on shift has a place, in squares of the map: a figure, or only a dot
 * while at work. */
function belowTheHall({ squares }: Factory, { workers, mechanics }: Floor) {
  const [left, wide] = [0.95, squares[0].length - 1.9];
  const y = squares.length - 0.95 + 0.12 + 0.37;
  const on = (people: Person[]) => people.flatMap((one, number) => (one.onShift ? [number] : []));
  const pitch = (wide - ROOM_FOR_WORDS - 1.7) / Math.max(on(workers).length, 1);
  return {
    ...{ left, wide, y },
    workers: on(workers).map((number, place) => ({
      number,
      x: left + ROOM_FOR_WORDS + (place + 0.5) * pitch,
    })),
    mechanics: on(mechanics).map((number) => ({ number, x: left + wide - 0.7 })),
  };
}

/** Everybody who is in the picture, in squares of the map: at a machine, and below the hall. */
export function peopleInPicture(factory: Factory, floor: Floor, width: number) {
  const named = width / shape(factory).columns >= NAMED;
  const at = corners(factory);
  // As drawMachine puts them: a teacher and a learner side by side.
  const on = (machine: number, name: string, right: number) => {
    const [x, y] = at.get(factory.machines[machine].sign) ?? [0, 0];
    return { name, at: [x + right, y + (named ? 0.64 : 0.52)] as Point };
  };
  const atMachines = floor.machines.flatMap(({ job }, machine) => {
    if (job === undefined) return [];
    const [first, second] = job.workers.map((one) => factory.workers[one]);
    if (job.lesson === undefined) return [on(machine, first, 0.79)];
    return [on(machine, first, 0.68), on(machine, second, 0.88)];
  });
  const repairing = floor.mechanics.flatMap(({ machine }, one) =>
    machine === undefined ? [] : [on(machine, factory.mechanics[one], 0.69)],
  );
  const room = belowTheHall(factory, floor);
  const below = (names: string[], places: { number: number; x: number }[]) =>
    places.map(({ number, x }) => ({ name: names[number], at: [x, room.y] as Point }));
  return [
    ...atMachines,
    ...repairing,
    ...below(factory.workers, room.workers),
    ...below(factory.mechanics, room.mechanics),
  ];
}

function drawBreakRoom(pen: Pen, factory: Factory, floor: Floor, size: number): void {
  const room = belowTheHall(factory, floor);
  const left = room.left * size;
  const top = (factory.squares.length - 0.95 + 0.12) * size;
  const wide = room.wide * size;
  const high = 0.74 * size;
  pen.fillStyle = "rgba(255,255,255,.5)";
  pen.beginPath();
  pen.roundRect(left, top, wide, high, size * 0.1);
  pen.fill();
  const middle = top + high / 2;
  const spot = (x: number, person: Person, draw: typeof drawPerson | typeof drawMechanic) => {
    if (person.machine === undefined) {
      draw(pen, x, middle, size * 0.46);
      return;
    }
    pen.fillStyle = PERSON;
    pen.globalAlpha = 0.45;
    pen.beginPath();
    pen.arc(x, middle + size * 0.12, size * 0.04, 0, 7);
    pen.fill();
    pen.globalAlpha = 1;
  };
  const workers = floor.workers.filter((worker) => worker.onShift);
  const free = workers.filter((worker) => worker.machine === undefined);
  const long = size >= NAMED;
  pen.font = font(long ? size * 0.26 : 11);
  pen.textAlign = "left";
  pen.textBaseline = "middle";
  pen.fillStyle = TEXT;
  const words = `${free.length} free${long ? ` worker${free.length === 1 ? "" : "s"}` : ""}`;
  const forWords = ROOM_FOR_WORDS * size;
  pen.fillText(workers.length > 0 ? words : "closed", left + size * 0.2, middle, forWords);
  for (const { number, x } of room.workers) spot(x * size, floor.workers[number], drawPerson);
  for (const { number, x } of room.mechanics) spot(x * size, floor.mechanics[number], drawMechanic);
}

/** What moves between two minutes: the carts, and how far each job is. `speed` is in minutes of the
 * factory a second: the faster, the longer the line that a cart leaves behind. */
export function drawMotion(
  pen: Pen,
  factory: Factory,
  moves: Moves,
  floor: Floor,
  now: number,
  speed: number,
  width: number,
  focus?: Focus,
): void {
  const size = onTheMap(pen, factory, width);
  const at = corners(factory);
  factory.machines.forEach(({ sign }, number) => {
    const { job, repaired } = floor.machines[number];
    const [x, y] = at.get(sign) ?? [0, 0];
    if (job) {
      drawBar(pen, (x + 0.12) * size, (y + 0.86) * size, size, (now - job.from) / job.minutes);
      const age = (now - job.from) / Math.max(speed * 0.5, 0.2);
      if (age < 1 && speed <= 2) {
        // It has just started: the machine lights up.
        pen.fillStyle = `rgba(255,255,255,${0.3 * (1 - age) ** 2})`;
        pen.beginPath();
        pen.roundRect((x + 0.05) * size, (y + 0.05) * size, size * 0.9, size * 0.9, size * 0.09);
        pen.fill();
      }
    }
    if (repaired !== undefined) {
      drawBar(pen, (x + 0.12) * size, (y + 0.86) * size, size, repaired);
    }
  });

  const carts = cartsAt(factory, moves.rides, now);
  const riding = new Set(carts.flatMap(({ carries }) => carries));
  factory.machines.forEach(({ sign }, number) => {
    const beside = floor.machines[number].beside.filter((bike) => !riding.has(bike.number));
    if (beside.length === 0) return;
    const [x, y] = exitSpot(factory, sign);
    drawBike(pen, x * size, y * size, size * 0.4, beside[0]);
    if (beside.length > 1) drawNumber(pen, x * size, y * size, size, beside.length);
  });
  drawTrails(pen, factory, moves, now, speed, size);
  for (const { at, carries } of carts) {
    const [bike] = carries.map((order) => bikeOf(moves.orders[order], floor.minute));
    const [x, y] = [at[0] * size, at[1] * size];
    drawCart(pen, x, y, size * 0.44, bike);
    if (carries.length > 1) drawNumber(pen, x, y, size, carries.length);
  }
  if (focus?.heat) drawHeat(pen, factory, focus, size);
  else if (focus) drawFocus(pen, factory, moves, focus, now, size);
}

/** A veil over everything, with a hole for each thing that stands out. */
function drawFocus(
  pen: Pen,
  factory: Factory,
  moves: Moves,
  { signs, bike }: Focus,
  now: number,
  size: number,
): void {
  const at = corners(factory);
  const spot = bike === undefined ? undefined : spotOf(factory, moves, bike, now);
  pen.beginPath();
  pen.rect(0, 0, factory.squares[0].length * size, (factory.squares.length + 1) * size);
  for (const sign of new Set(signs)) {
    const [x, y] = at.get(sign) ?? [0, 0];
    pen.roundRect(x * size, y * size, size, size, size * 0.1);
  }
  pen.globalAlpha = 0.68;
  pen.fillStyle = PAPER;
  pen.fill("evenodd");
  pen.globalAlpha = 1;
  pen.strokeStyle = DEEP;
  if (bike === undefined) {
    const [x, y] = at.get(signs[0]) ?? [0, 0]; // the one that was clicked
    pen.lineWidth = Math.max(size * 0.05, 2);
    pen.beginPath();
    pen.roundRect(x * size, y * size, size, size, size * 0.1);
    pen.stroke();
    return;
  }
  pen.lineWidth = Math.max(size * 0.07, 2);
  pen.lineJoin = pen.lineCap = "round";
  for (const track of tracksOf(factory, moves, bike, now)) {
    pen.beginPath();
    for (const [x, y] of track) pen.lineTo(x * size, y * size);
    pen.stroke();
  }
  if (spot === undefined) return;
  drawBike(pen, spot[0] * size, spot[1] * size, size * 0.5, bikeOf(moves.orders[bike], now));
  pen.beginPath();
  pen.arc(spot[0] * size, spot[1] * size, size * 0.42, 0, 7);
  pen.stroke();
}

/** Orange squares, the darker the longer, with the time in them. */
function drawHeat(pen: Pen, factory: Factory, { heat, notes }: Focus, size: number): void {
  pen.globalAlpha = 0.94;
  pen.fillStyle = PAPER;
  pen.fillRect(0, 0, factory.squares[0].length * size, (factory.squares.length + 1) * size);
  const at = corners(factory);
  const names = new Map(
    [...factory.machines, ...factory.areas.map(({ sign, step }) => ({ sign, name: step }))].map(
      ({ sign, name }) => [sign, name],
    ),
  );
  pen.textAlign = "center";
  pen.textBaseline = "middle";
  for (const [sign, share] of heat ?? []) {
    const [x, y] = at.get(sign) ?? [0, 0];
    pen.globalAlpha = 0.06 + 0.8 * share;
    pen.fillStyle = TROUBLE;
    pen.beginPath();
    pen.roundRect((x + 0.04) * size, (y + 0.04) * size, size * 0.92, size * 0.92, size * 0.09);
    pen.fill();
    pen.globalAlpha = 1;
    const [middle, isNamed] = [(x + 0.5) * size, size >= NAMED];
    pen.fillStyle = TEXT;
    pen.font = font(size * 0.2, 500);
    if (isNamed) pen.fillText(names.get(sign) ?? "", middle, (y + 0.28) * size, size * 0.84);
    const note = notes.find(({ of }) => of === sign);
    if (note === undefined) continue;
    pen.font = font(isNamed ? size * 0.28 : 10, 700);
    pen.fillText(isNamed ? note.text : note.short, middle, (y + (isNamed ? 0.62 : 0.5)) * size);
  }
}

function drawBar(pen: Pen, x: number, y: number, size: number, share: number): void {
  pen.fillStyle = "rgba(28,44,51,.6)";
  pen.fillRect(x, y, size * 0.76, size * 0.05);
  pen.fillStyle = INK;
  pen.fillRect(x, y, size * 0.76 * Math.min(share, 1), size * 0.05);
}

// Of a trail, in minutes: a cart drives over less than one square in it, so the line has its corners.
const PIECE = 0.09;

/** Where each cart was a moment ago, as a fading line. */
function drawTrails(
  pen: Pen,
  factory: Factory,
  moves: Moves,
  now: number,
  speed: number,
  size: number,
): void {
  const pieces = Math.ceil(Math.min(speed * 0.45, 2.2) / PIECE);
  const moments = Array.from({ length: pieces + 1 }, (_, n) => now - n * PIECE);
  const places = moments.map((moment) => cartsAt(factory, moves.rides, moment));
  pen.lineCap = "butt";
  moves.rides.forEach((_, cart) => {
    for (let piece = pieces; piece > 0; piece--) {
      const [from, to] = [places[piece][cart], places[piece - 1][cart]];
      if (from.at[0] === to.at[0] && from.at[1] === to.at[1]) continue;
      const order: Order | undefined = moves.orders[to.carries[0]];
      const colour = order ? bikeOf(order, now).colour : null;
      pen.strokeStyle = colour === null || colour === "black" ? LINE : paint(colour);
      pen.globalAlpha = (order ? 0.6 : 0.25) * (1 - piece / (pieces + 1));
      pen.lineWidth = size * (order ? 0.16 : 0.08);
      pen.beginPath();
      pen.moveTo(from.at[0] * size, (from.at[1] + 0.15) * size);
      pen.lineTo(to.at[0] * size, (to.at[1] + 0.15) * size);
      pen.stroke();
    }
  });
  pen.globalAlpha = 1;
}

const plain: Look = { colour: null, rush: false, late: false };
const bare = { ...plain, number: 0 };
const machine = (pen: Pen, state: State, more?: Partial<Machine>) =>
  drawMachine(pen, 1, -3, 34, "", { step: 0, state, bikes: [], beside: [], ...more }, 0);
const area = (pen: Pen, slots: Area["slots"], full: boolean) =>
  drawArea(pen, 1, -3, 34, "", { onPaper: 0, lacking: [], slots, full }, 4);
/** One small picture for the legend: `drawing` gets a pen and works on 36 by 34 pixels, from -3 down to 31. */
export const SIGNS: { text: string; drawing: (pen: Pen) => void }[] = [
  {
    text: "bike: bare metal, then painted",
    drawing: (pen) => {
      drawBike(pen, 9, 15, 16, plain);
      drawBike(pen, 26, 15, 16, { ...plain, colour: "red" });
    },
  },
  { text: "rush order", drawing: (pen) => drawBike(pen, 17, 18, 22, { ...plain, rush: true }) },
  { text: "late order", drawing: (pen) => drawBike(pen, 14, 17, 22, { ...plain, late: true }) },
  { text: "orders that nobody has started", drawing: (pen) => drawOrders(pen, 16, 15, 20) },
  { text: "cart", drawing: (pen) => drawCart(pen, 18, 13, 28, { ...plain, colour: "blue" }) },
  { text: "worker, below the hall when free", drawing: (pen) => drawPerson(pen, 18, 14, 24) },
  {
    text: "worker finishing a job after the shift",
    drawing: (pen) => drawPerson(pen, 18, 14, 24, true),
  },
  { text: "mechanic, below the hall when free", drawing: (pen) => drawMechanic(pen, 15, 14, 24) },
  {
    text: "changing the paint colour",
    drawing: (pen) => {
      const newColour = { from: "red", to: "green", until: 8 };
      const takes = { from: 0, until: 8, minutes: 8, planned: 8 };
      const job = { ...takes, workers: [0], bikes: 1, step: 0, lastStep: 0, newColour };
      machine(pen, "changes colour", { job });
    },
  },
  {
    text: "blocked: done, but no room to leave",
    drawing: (pen) => machine(pen, "blocked", { bikes: [bare] }),
  },
  { text: "broken, waits for a part", drawing: (pen) => machine(pen, "waits for part") },
  {
    text: "broken, waits for the mechanic",
    drawing: (pen) => machine(pen, "waits for mechanic"),
  },
  { text: "being repaired", drawing: (pen) => machine(pen, "in repair") },
  {
    text: "waiting area; a ring is a place kept for a bike on its way",
    drawing: (pen) => area(pen, [bare, "kept"], false),
  },
  { text: "full waiting area", drawing: (pen) => area(pen, [bare, bare, bare, "kept"], true) },
];
