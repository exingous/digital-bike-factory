// Draws one factory on a canvas, as it is at one minute (D-038). Plain TypeScript, no React.

import type { Bike, Floor } from "./day.ts";
import type { Factory } from "./simulator.ts";

const PAPER = "#0d4a86";
const DARK = "#0a3e70";
const BUSY = "#2a76bd";
const LINE = "#cfe6ff";
const INK = "#f4faff";
const TROUBLE = "#ff5a36"; // only for machines and areas without room
const BARE_METAL = "#a9bccd";
const PAINT: Record<string, string> = {
  red: "#ff6b81",
  blue: "#58b4ff",
  green: "#5fe0a0",
  black: "#10151b",
  white: "#ffffff",
};
const FONT = '"Avenir Next", "Segoe UI", system-ui, sans-serif';

type Pen = CanvasRenderingContext2D;

// The outer ring of the map is wall. Only a strip of it is shown, so that the squares are larger.
const CUT = 0.75;
export const shape = (factory: Factory) => ({
  columns: factory.squares[0].length - 2 * CUT,
  rows: factory.squares.length - 2 * CUT,
});

/** Makes the canvas as sharp as the screen, and gives a pen that counts in CSS pixels. */
export function penFor(canvas: HTMLCanvasElement, width: number, height: number): Pen | null {
  const sharp = Math.min(window.devicePixelRatio || 1, 3);
  canvas.width = Math.round(width * sharp);
  canvas.height = Math.round(height * sharp);
  const pen = canvas.getContext("2d");
  pen?.scale(sharp, sharp);
  return pen;
}

export function drawFloor(pen: Pen, factory: Factory, floor: Floor, width: number): void {
  const size = width / shape(factory).columns; // of a square, in pixels
  pen.translate(-CUT * size, -CUT * size);
  const at = new Map<string, [x: number, y: number]>();
  factory.squares.forEach((row, y) => {
    row.forEach((sign, x) => {
      at.set(sign, [x, y]);
    });
  });
  const corner = (sign: string): [number, number] => {
    const [x, y] = at.get(sign) ?? [0, 0];
    return [x * size, y * size];
  };
  // The height of what stands in the aisle, which runs above or below each machine and area.
  const aisle = (sign: string): number => {
    const [x, y] = at.get(sign) ?? [0, 0];
    return (y + (factory.squares[y + 1]?.[x] === "." ? 1.2 : -0.32)) * size;
  };

  drawBuilding(pen, factory, corner, size);
  factory.areas.forEach(({ sign }, step) => {
    const [x, y] = corner(sign);
    drawArea(pen, x, y, size, floor.areas[step]);
  });
  // The glow first, so that it never covers a neighbour.
  factory.machines.forEach(({ sign }, place) => {
    const { blockedFor, broken } = floor.machines[place];
    if (blockedFor !== undefined && !broken) glow(pen, ...corner(sign), size, blockedFor);
  });
  factory.machines.forEach(({ sign, name }, place) => {
    const [x, y] = corner(sign);
    const machine = floor.machines[place];
    drawMachine(pen, x, y, size, name, machine);
    if (machine.beside) {
      drawBike(pen, x + size * 0.76, aisle(sign), size * 0.34, machine.beside);
    }
  });
  // Several carts can stand at one place: side by side.
  const here = new Map<string, number>();
  for (const cart of floor.carts) {
    const { sign } = (cart.at === "machine" ? factory.machines : factory.areas)[cart.place];
    const others = here.get(sign) ?? 0;
    here.set(sign, others + 1);
    const [x] = corner(sign);
    const across = [0.27, 0.73, 0.5, 0.04][others % 4];
    drawCart(pen, x + size * across, aisle(sign), size * 0.4, cart.bike);
  }
}

function drawBuilding(
  pen: Pen,
  factory: Factory,
  corner: (sign: string) => [number, number],
  size: number,
): void {
  const columns = factory.squares[0].length;
  const rows = factory.squares.length;
  pen.strokeStyle = "rgba(207,230,255,.14)";
  pen.lineWidth = 1;
  pen.beginPath();
  for (let x = 1; x < columns; x++) {
    pen.moveTo(x * size, size);
    pen.lineTo(x * size, (rows - 1) * size);
  }
  for (let y = 1; y < rows; y++) {
    pen.moveTo(size, y * size);
    pen.lineTo((columns - 1) * size, y * size);
  }
  pen.stroke();
  // The walls, with a gap for each door.
  pen.strokeStyle = INK;
  pen.lineWidth = Math.max(size * 0.05, 1.5);
  pen.strokeRect(size * 0.88, size * 0.88, (columns - 1.76) * size, (rows - 1.76) * size);
  pen.font = `600 ${Math.max(size * 0.24, 9)}px ${FONT}`;
  pen.textAlign = "left";
  pen.textBaseline = "middle";
  for (const door of ["IN", "OUT"]) {
    const [, y] = corner(door);
    pen.fillStyle = PAPER;
    pen.fillRect(size * 0.75, y + size * 0.1, size * 0.3, size * 0.8);
    pen.fillStyle = INK;
    pen.fillText(door === "IN" ? "In" : "Out", size * 1.1, y + size * 0.5);
  }
}

function drawArea(
  pen: Pen,
  x: number,
  y: number,
  size: number,
  area: Floor["areas"][number],
): void {
  pen.strokeStyle = area.full ? TROUBLE : "rgba(207,230,255,.75)";
  pen.lineWidth = area.full ? Math.max(size * 0.06, 2) : 1.2;
  pen.setLineDash(area.full ? [] : [size * 0.08, size * 0.07]);
  pen.strokeRect(x + size * 0.07, y + size * 0.07, size * 0.86, size * 0.86);
  pen.setLineDash([]);
  const across = Math.max(Math.ceil(Math.sqrt(area.bikes.length)), 2);
  const room = (size * 0.82) / across;
  area.bikes.forEach((bike, place) => {
    const column = place % across;
    const row = Math.floor(place / across);
    drawBike(
      pen,
      x + size * 0.09 + (column + 0.5) * room,
      y + size * 0.11 + (row + 0.5) * room,
      room * 0.76,
      bike,
    );
  });
}

function glow(pen: Pen, x: number, y: number, size: number, minutes: number): void {
  const radius = size * (0.75 + 0.35 * Math.min(minutes / 60, 1)); // grows for an hour
  const [middleX, middleY] = [x + size / 2, y + size / 2];
  const light = pen.createRadialGradient(middleX, middleY, size * 0.3, middleX, middleY, radius);
  light.addColorStop(0, "rgba(255,90,54,.75)");
  light.addColorStop(1, "rgba(255,90,54,0)");
  pen.fillStyle = light;
  pen.fillRect(x - size, y - size, 3 * size, 3 * size);
}

function drawMachine(
  pen: Pen,
  x: number,
  y: number,
  size: number,
  name: string,
  machine: Floor["machines"][number],
): void {
  const { bike, blockedFor, broken } = machine;
  pen.fillStyle = broken ? DARK : blockedFor !== undefined ? TROUBLE : bike ? BUSY : DARK;
  pen.strokeStyle = LINE;
  pen.lineWidth = 1.2;
  pen.beginPath();
  pen.roundRect(x + size * 0.07, y + size * 0.07, size * 0.86, size * 0.86, size * 0.08);
  pen.fill();
  pen.stroke();
  const named = size >= 42; // smaller, and nobody could read it
  if (named) {
    pen.fillStyle = INK;
    pen.font = `600 ${size * 0.19}px ${FONT}`;
    pen.textAlign = "left";
    pen.textBaseline = "alphabetic";
    pen.fillText(name, x + size * 0.12, y + size * 0.27, size * 0.76);
  }
  const middle = y + size * (named ? 0.64 : 0.54);
  if (bike) drawBike(pen, x + size * 0.5, middle, size * (named ? 0.5 : 0.6), bike);
  if (broken) drawCross(pen, x + size * 0.5, middle, size * 0.24);
}

export function drawCross(pen: Pen, x: number, y: number, half: number): void {
  pen.strokeStyle = "#ffffff";
  pen.lineWidth = half * 0.32;
  pen.beginPath();
  pen.moveTo(x - half, y - half);
  pen.lineTo(x + half, y + half);
  pen.moveTo(x + half, y - half);
  pen.lineTo(x - half, y + half);
  pen.stroke();
}

function drawCart(pen: Pen, x: number, y: number, size: number, bike: Bike | undefined): void {
  if (bike) drawBike(pen, x, y - size * 0.12, size * 0.85, bike);
  pen.fillStyle = INK;
  pen.beginPath();
  pen.roundRect(x - size * 0.5, y + size * 0.24, size, size * 0.14, size * 0.05);
  pen.fill();
  for (const wheel of [-0.3, 0.3]) {
    pen.beginPath();
    pen.arc(x + size * wheel, y + size * 0.45, size * 0.09, 0, 7);
    pen.fill();
  }
}

/** A bike of this width, around this point. */
export function drawBike(
  pen: Pen,
  x: number,
  y: number,
  size: number,
  bike: Omit<Bike, "number">,
): void {
  const colour = bike.colour === null ? BARE_METAL : (PAINT[bike.colour] ?? BARE_METAL);
  const wheel = size * 0.24;
  const back = -size * 0.34;
  const front = size * 0.34;
  const ground = size * 0.14;
  const top = -size * 0.2;
  pen.save();
  pen.translate(x, y);
  pen.lineCap = "round";
  pen.lineJoin = "round";
  // Twice: a wide dark line, then the colour on it, so that it can be seen on any ground.
  const outline = bike.colour === "black" ? LINE : "#062a4d";
  for (const [ink, thick] of [
    [outline, size * (bike.colour === "black" ? 0.16 : 0.2)],
    [colour, Math.max(size * 0.095, 1)],
  ] as const) {
    pen.strokeStyle = ink;
    pen.lineWidth = thick;
    pen.beginPath();
    for (const middle of [back, front]) {
      pen.moveTo(middle + wheel, ground);
      pen.arc(middle, ground, wheel, 0, 7);
    }
    pen.moveTo(back, ground);
    pen.lineTo(-size * 0.12, top);
    pen.lineTo(size * 0.22, top);
    pen.lineTo(0, ground);
    pen.lineTo(back, ground);
    pen.moveTo(0, ground);
    pen.lineTo(-size * 0.12, top);
    pen.moveTo(front, ground);
    pen.lineTo(size * 0.2, -size * 0.32);
    pen.stroke();
  }
  pen.fillStyle = "#ffffff";
  if (bike.rush) {
    pen.beginPath();
    pen.moveTo(-size * 0.2, -size * 0.26);
    pen.lineTo(-size * 0.2, -size * 0.7);
    pen.lineTo(size * 0.14, -size * 0.58);
    pen.lineTo(-size * 0.2, -size * 0.44);
    pen.fill();
  }
  if (bike.late) {
    pen.font = `800 ${size * 0.55}px ${FONT}`;
    pen.textAlign = "center";
    pen.textBaseline = "alphabetic";
    pen.fillText("!", size * 0.46, -size * 0.18);
  }
  pen.restore();
}

const plain = { colour: null, rush: false, late: false };
const numbered = { ...plain, number: 0 };

/** One small picture for the legend: `drawing` gets a pen and works on 34 by 28 pixels. */
export const SIGNS: { text: string; drawing: (pen: Pen) => void }[] = [
  {
    text: "bare metal, then painted",
    drawing: (pen) => {
      drawBike(pen, 9, 15, 15, plain);
      drawBike(pen, 25, 15, 15, { ...plain, colour: "red" });
    },
  },
  { text: "rush order", drawing: (pen) => drawBike(pen, 17, 18, 22, { ...plain, rush: true }) },
  { text: "late", drawing: (pen) => drawBike(pen, 14, 17, 22, { ...plain, late: true }) },
  {
    text: "blocked: done, but no room to leave",
    drawing: (pen) =>
      drawMachine(pen, 3, 0, 28, "", { bike: numbered, blockedFor: 0, broken: false }),
  },
  {
    text: "broken",
    drawing: (pen) => drawMachine(pen, 3, 0, 28, "", { broken: true }),
  },
  {
    text: "waiting area",
    drawing: (pen) => drawArea(pen, 3, 0, 28, { bikes: [numbered], full: false }),
  },
  {
    text: "full, with the bikes on their way",
    drawing: (pen) => drawArea(pen, 3, 0, 28, { bikes: [], full: true }),
  },
  { text: "cart", drawing: (pen) => drawCart(pen, 17, 14, 30, { ...numbered, colour: "blue" }) },
];
