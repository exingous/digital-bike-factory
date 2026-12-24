// The small pictures that the factory is drawn with: bikes, carts, people, signs (the flat view, D-043). Each one is
// drawn around the point x, y. Plain TypeScript, no React.

import type { Bike } from "./day.ts";

// The light colours of the 3D factory (hall/colours.ts), so that both look like the same place.
export const PAPER = "#e2e8e8";
export const WALL = "#2a6a6e";
export const TEXT = "#3e545b"; // on the floor
export const DARK = "#8496a0"; // a free machine
export const DEEP = "#1c2c33"; // a broken one, and the outline of all that moves
export const BUSY = "#2a777c";
export const LINE = "#dfe9e9";
export const INK = "#ffffff"; // on a machine
export const TROUBLE = "#ff5a36"; // only for machines and areas without room
export const PERSON = "#ffdf85";
const BARE_METAL = "#a9bccd";
const PAINT: Record<string, string> = {
  red: "#ff6b81",
  blue: "#58b4ff",
  green: "#5fe0a0",
  black: "#10151b",
  white: "#ffffff",
};
/** Unknown or no colour: bare metal. */
export const paint = (colour: string | null) => PAINT[colour ?? ""] ?? BARE_METAL;

/** `strong` goes from 100 to 900. */
export const font = (pixels: number, strong = 600) =>
  `${strong} ${pixels}px "Avenir Next", "Segoe UI", system-ui, sans-serif`;

export type Pen = CanvasRenderingContext2D;
export type Look = Omit<Bike, "number">;

const stamps = new Map<string, HTMLCanvasElement>();

/** A bike of this width. There are up to 100 on the screen, so each kind is drawn once and then
 * copied like a stamp, which is much quicker. */
export function drawBike(pen: Pen, x: number, y: number, size: number, bike: Look): void {
  const sharp = pen.getTransform().a; // pixels of the screen for one of the page
  const name = `${bike.colour} ${bike.rush} ${bike.late} ${size.toFixed(1)} ${sharp}`;
  const side = size * 1.8;
  let stamp = stamps.get(name);
  if (stamp === undefined) {
    if (stamps.size > 500) stamps.clear(); // somebody pulls at the window: a new size each time
    stamp = document.createElement("canvas");
    stamp.width = stamp.height = Math.ceil(side * sharp);
    const own = stamp.getContext("2d");
    own?.scale(sharp, sharp);
    if (own) drawNewBike(own, side / 2, side / 2, size, bike);
    stamps.set(name, stamp);
  }
  const width = stamp.width / sharp;
  pen.drawImage(stamp, x - side / 2, y - side / 2, width, width);
}

function drawNewBike(pen: Pen, x: number, y: number, size: number, bike: Look): void {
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
  const isBlack = bike.colour === "black";
  for (const [ink, thick] of [
    [isBlack ? LINE : DEEP, size * (isBlack ? 0.16 : 0.2)],
    [paint(bike.colour), Math.max(size * 0.095, 1)],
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
  pen.strokeStyle = DEEP;
  pen.lineWidth = size * 0.07;
  if (bike.rush) {
    pen.fillStyle = PERSON;
    pen.beginPath();
    pen.moveTo(-size * 0.2, -size * 0.26);
    pen.lineTo(-size * 0.2, -size * 0.62);
    pen.lineTo(size * 0.14, -size * 0.5);
    pen.lineTo(-size * 0.2, -size * 0.38);
    pen.stroke();
    pen.fill();
  }
  if (bike.late) {
    pen.fillStyle = INK;
    pen.font = font(size * 0.52, 800);
    pen.textAlign = "center";
    pen.textBaseline = "alphabetic";
    pen.lineWidth = size * 0.16;
    pen.strokeText("!", -size * 0.42, -size * 0.23);
    pen.fillText("!", -size * 0.42, -size * 0.23);
  }
  pen.restore();
}

export function drawCart(pen: Pen, x: number, y: number, size: number, bike?: Look): void {
  if (bike) drawBike(pen, x, y - size * 0.1, size * 0.9, bike);
  pen.fillStyle = INK;
  pen.strokeStyle = DEEP;
  pen.lineWidth = size * 0.06;
  pen.beginPath();
  pen.roundRect(x - size * 0.5, y + size * 0.24, size, size * 0.15, size * 0.05);
  for (const wheel of [-0.3, 0.3]) {
    pen.moveTo(x + size * (wheel + 0.1), y + size * 0.46);
    pen.arc(x + size * wheel, y + size * 0.46, size * 0.1, 0, 7);
  }
  pen.stroke();
  pen.fill();
}

/** Head and shoulders. Only the outline: the shift is over, and this job is the last. */
export function drawPerson(pen: Pen, x: number, y: number, height: number, outline = false): void {
  pen.beginPath();
  pen.arc(x, y - height * 0.25, height * 0.22, 0, 7);
  pen.closePath();
  const round = height * 0.3;
  pen.roundRect(x - height * 0.36, y + height * 0.03, height * 0.72, height * 0.45, [
    round,
    round,
    0,
    0,
  ]);
  pen.lineWidth = Math.max(height * 0.18, 2);
  pen.strokeStyle = DEEP;
  pen.stroke();
  pen.fillStyle = outline ? DARK : PERSON;
  pen.fill();
  if (outline) {
    pen.lineWidth = Math.max(height * 0.08, 1);
    pen.strokeStyle = PERSON;
    pen.stroke();
  }
}

/** A person with a wrench. */
export function drawMechanic(pen: Pen, x: number, y: number, height: number): void {
  drawPerson(pen, x, y, height);
  drawWrench(pen, x + height * 0.42, y - height * 0.08, height * 0.62);
}

function drawWrench(pen: Pen, x: number, y: number, size: number): void {
  pen.save();
  pen.translate(x, y);
  pen.rotate(0.6);
  pen.lineCap = "round";
  for (const [ink, more] of [
    [DEEP, size * 0.2],
    ["#ffffff", 0],
  ] as const) {
    pen.strokeStyle = ink;
    pen.lineWidth = size * 0.2 + more;
    pen.beginPath();
    pen.moveTo(0, size * 0.55);
    pen.lineTo(0, -size * 0.08);
    pen.moveTo(-size * 0.2, -size * 0.5);
    pen.arc(0, -size * 0.3, size * 0.24, Math.PI * 1.25, Math.PI * 1.75, true);
    pen.stroke();
  }
  pen.restore();
}

export function drawCross(pen: Pen, x: number, y: number, half: number): void {
  pen.lineCap = "butt";
  pen.strokeStyle = "#ffffff";
  pen.lineWidth = half * 0.34;
  pen.beginPath();
  pen.moveTo(x - half, y - half);
  pen.lineTo(x + half, y + half);
  pen.moveTo(x + half, y - half);
  pen.lineTo(x - half, y + half);
  pen.stroke();
}

/** A parcel: the machine waits for a part. */
export function drawParcel(pen: Pen, x: number, y: number, size: number): void {
  pen.strokeStyle = INK;
  pen.lineWidth = Math.max(size * 0.1, 1);
  pen.strokeRect(x - size / 2, y - size * 0.4, size, size * 0.8);
  pen.beginPath();
  pen.moveTo(x - size / 2, y - size * 0.1);
  pen.lineTo(x + size / 2, y - size * 0.1);
  pen.moveTo(x, y - size * 0.4);
  pen.lineTo(x, y - size * 0.1);
  pen.stroke();
}

/** An hourglass: the machine waits for the mechanic. */
export function drawHourglass(pen: Pen, x: number, y: number, size: number): void {
  const [wide, high] = [size * 0.36, size * 0.5];
  pen.strokeStyle = INK;
  pen.fillStyle = INK;
  pen.lineJoin = "round";
  pen.lineWidth = Math.max(size * 0.1, 1);
  pen.beginPath();
  pen.moveTo(x - wide, y - high);
  pen.lineTo(x + wide, y - high);
  pen.lineTo(x - wide, y + high);
  pen.lineTo(x + wide, y + high);
  pen.closePath();
  pen.stroke();
  pen.beginPath(); // the sand that has run down
  pen.moveTo(x, y + high * 0.2);
  pen.lineTo(x + wide * 0.8, y + high);
  pen.lineTo(x - wide * 0.8, y + high);
  pen.fill();
}

/** A pile of papers. */
export function drawOrders(pen: Pen, x: number, y: number, height: number): void {
  const width = height * 0.74;
  pen.strokeStyle = DEEP;
  pen.lineWidth = Math.max(height * 0.07, 1);
  for (const shift of [0.12, 0]) {
    pen.fillStyle = shift ? LINE : "#ffffff";
    pen.beginPath();
    pen.rect(x - width / 2 + shift * height, y - height / 2 - shift * height, width, height);
    pen.fill();
    pen.stroke();
  }
  pen.beginPath();
  for (const line of [-0.22, 0, 0.22]) {
    pen.moveTo(x - width * 0.3, y + line * height);
    pen.lineTo(x + width * 0.3, y + line * height);
  }
  pen.stroke();
}
