// A bike that grows with each step. Its front points to the right (x), its wheels stand on y = 0.

import * as THREE from "three";
import { latest, MINUTES_PER_DAY, type Moves, type Order } from "../moves.ts";
import type { Factory } from "../simulator.ts";
import { yard } from "./building.ts";
import { type Build, buildOf } from "./builds.ts";
import { BARE, COLOURS, LATE, paint, type Role } from "./colours.ts";
import type { Models } from "./models.ts";
import type { BikePose, Moment, Places } from "./moment.ts";
import { type Part, partShapes, partsOf, type When } from "./parts.ts";
import { Crowds, type Materials, placed, type Spot } from "./shapes.ts";

const YARD = { long: 5, wide: 4.4 }; // squares
const [ROW, COLUMN] = [0.18, 0.55]; // for a bike of the usual size
const MOST = 420; // bikes in one picture

/** A bike of one model: its build and its parts. */
type Kind = { build: Build; parts: Part[] };

type Look = {
  model: number;
  stage: number; // the number of steps that are done
  colour: string | null; // null: bare metal
  painted?: number; // from 0 to 1: how far the paint has covered it
  isHeld?: boolean; // something holds it already
  turned?: number; // its wheels
  isRush?: boolean;
};

/** A round badge with an exclamation mark. It always looks at the visitor. */
function lateBadge(): THREE.Material {
  const canvas = document.createElement("canvas");
  canvas.width = canvas.height = 128;
  const pen = canvas.getContext("2d") as CanvasRenderingContext2D;
  for (const [radius, ink] of [
    [62, "#ffffff"],
    [52, LATE],
  ] as const) {
    pen.fillStyle = ink;
    pen.beginPath();
    pen.arc(64, 64, radius, 0, 7);
    pen.fill();
  }
  pen.fillStyle = "#ffffff";
  pen.beginPath();
  pen.roundRect(56, 27, 16, 46, 8);
  pen.arc(64, 91, 9.5, 0, 7);
  pen.fill();
  const map = new THREE.CanvasTexture(canvas);
  map.colorSpace = THREE.SRGBColorSpace;
  return new THREE.MeshBasicMaterial({ map, transparent: true, toneMapped: false });
}

const local = new THREE.Matrix4();
const colour = new THREE.Color();
const other = new THREE.Color();
const sticker = new THREE.Color();
const inks = new Map<Role, THREE.Color>();
/** Each part is white, and gets the colour of what it is made of. */
function inkOf(role: Role): THREE.Color {
  let ink = inks.get(role);
  if (ink === undefined) {
    ink = new THREE.Color(COLOURS[role]);
    inks.set(role, ink);
  }
  return ink;
}

export class Bikes {
  readonly group = new THREE.Group();
  private readonly crowds: Crowds;
  private readonly factory: Factory;
  private readonly places: Places;
  private readonly models: Models;
  private readonly kinds: Kind[]; // of each model of this factory
  private readonly corner: Spot; // of the yard
  private minute = -1;
  private known: Moves | undefined;
  private onFloor: Order[] = [];
  private finished: Order[] = []; // today, in the order they were finished

  constructor(factory: Factory, places: Places, models: Models, materials: Materials) {
    this.factory = factory;
    this.places = places;
    this.models = models;
    this.crowds = new Crowds(materials);
    const { ground, corner } = yard(factory);
    this.corner = corner;
    this.group.add(this.crowds.group, ground);

    const surface = (roughness: number, metalness = 0) => ({
      ...materials,
      solid: new THREE.MeshStandardMaterial({ vertexColors: true, roughness, metalness }),
    });
    const [metal, lacquer] = [surface(0.34, 0.55), surface(0.32)];
    const isSimple = models.size < 1; // smaller ones are more, and seen from farther away
    const all = MOST / models.size ** 2;
    this.kinds = factory.models.map((name) => {
      const build = buildOf(name);
      return { build, parts: partsOf(build) };
    });
    // As many of a part as its crowd may need, if all bikes had as many of it as the richest one.
    const most = new Map<string, number>();
    for (const { parts } of this.kinds) {
      const own = new Map<string, number>();
      for (const { crowd } of parts) own.set(crowd, (own.get(crowd) ?? 0) + 1);
      for (const [crowd, number] of own) most.set(crowd, Math.max(most.get(crowd) ?? 0, number));
    }
    const shapes = partShapes(isSimple);
    for (const [crowd, number] of most) {
      const shape = shapes[crowd as Part["crowd"]];
      if (crowd !== "tube") this.crowds.make(crowd, shape, number * all);
      else {
        this.crowds.make("tube", shape, number * all);
        this.crowds.make("bare tube", shape, number * all, true, metal);
        this.crowds.make("painted tube", shape, number * all, true, lacquer);
      }
    }
    const badge = { ...materials, light: lateBadge() };
    this.crowds.make("late", { light: new THREE.PlaneGeometry(1, 1) }, all, false, badge);
  }

  draw(moment: Moment): void {
    const { floor, moves, now, worked, camera } = moment;
    if (this.minute !== floor.minute || this.known !== moves) this.sortOut(moves, floor.minute);
    const { paint_step } = this.factory.numbers;
    this.crowds.empty();
    for (const order of this.onFloor) {
      const pose = this.places.bikeAt(order, moment);
      if (pose === undefined) continue;
      const look: Look = {
        model: order.model,
        stage: 0,
        colour: order.painted <= now ? order.colour : null,
        isRush: order.rush,
      };
      if (pose.on === undefined) {
        // After a step a place before the next one is kept for it, and the steps between are skipped.
        look.stage = order.places.findLast(({ from }) => from <= now)?.area ?? 0;
      } else {
        const { machine, done } = pose.on;
        const { state } = floor.machines[machine];
        const { model } = this.models.of(machine, floor.machines[machine]);
        // Its last job here, also if it is over and the bike can't leave.
        const job = latest(moves.jobs[machine], now, ({ from }) => from);
        const [step, steps] = job ? [job.step, job.lastStep - job.step + 1] : [0, 1];
        look.stage = step + Math.min(Math.floor(done * steps + 0.45), steps);
        look.isHeld = model.bike.held;
        if (step <= paint_step && paint_step < step + steps) {
          look.colour = order.colour;
          look.painted = done;
        }
        if (model.rolls && state === "works") look.turned = worked * 11;
      }
      this.add(pose, look);
      if (order.deadline >= floor.minute) continue;
      // As large on the screen from near and from far.
      const [x, y, z] = pose.at;
      const badge = new THREE.Vector3(x, y + 0.42, z);
      const size = 0.0078 * badge.distanceTo(camera.position);
      this.crowds.add(
        "late",
        local
          .copy(camera.matrixWorld)
          .setPosition(badge)
          .scale(new THREE.Vector3(size, size, size)),
      );
    }
    this.crowds.show();
  }

  private sortOut(moves: Moves, minute: number): void {
    const before = this.finished;
    const isSameWeek = this.known === moves;
    this.minute = minute;
    this.known = moves;
    const morning = minute - (minute % MINUTES_PER_DAY);
    this.onFloor = moves.orders.filter(
      ({ moves: steps, gone }) => steps.length > 0 && steps[0].minute <= minute && minute < gone,
    );
    this.finished = moves.orders
      .filter(({ gone }) => morning <= gone && gone <= minute)
      .sort((one, other) => one.gone - other.gone || one.number - other.number);
    const isSame = before.length === this.finished.length && before[0] === this.finished[0];
    if (!isSameWeek || !isSame) this.fillYard();
  }

  /** The finished bikes don't move, and there are hundreds of them: they are put there once, and stay. */
  private fillYard(): void {
    this.crowds.clear();
    const { size } = this.models;
    const rows = Math.floor(YARD.long / (ROW * size));
    const room = rows * Math.floor(YARD.wide / (COLUMN * size));
    // When the yard is full, a new one takes the place of the one that has been there the longest: that one
    // was driven away.
    this.finished.slice(-room).forEach(({ model, colour }, last) => {
      const n = (last + Math.max(this.finished.length - room, 0)) % room;
      const [x, y, z] = this.corner;
      const [row, column] = [n % rows, Math.floor(n / rows)];
      const pose = {
        at: [x - column * COLUMN * size, y, z - row * ROW * size] as Spot,
        turn: Math.PI,
        size: 0.97 * size,
      };
      this.add(pose, { model, colour, stage: this.factory.areas.length });
    });
    this.crowds.keep();
  }

  private add({ at, turn, size }: BikePose, look: Look): void {
    const { stage, painted = 1, turned = 0 } = look;
    const { build, parts } = this.kinds[look.model];
    const place = placed(at, turn, size * (build.fit ?? 1));
    /** The parts of this step are on the bike. */
    const has = (step: string) =>
      stage > this.factory.areas.findIndex((area) => area.step === step);
    const isBare = look.colour === null || painted === 0;
    colour.set(BARE[build.tube]);
    if (look.colour !== null) colour.lerp(other.set(paint(look.colour)), painted);
    sticker.set(look.colour === "white" ? COLOURS.accent : "#fff");
    const shown: Record<When, boolean> = {
      stand: !has("Wheels") && !look.isHeld,
      loose: !has("Weld"),
      rush: look.isRush === true,
      Weld: has("Weld"),
      Decals: has("Decals") && !isBare,
      Wheels: has("Wheels"),
      Drivetrain: has("Drivetrain"),
      Assemble: has("Assemble"),
    };
    for (const part of parts) {
      if (!shown[part.when]) continue;
      const { role, spin } = part;
      if (spin) {
        local
          .makeRotationZ(-turned * spin.rate)
          .setPosition(spin.x, spin.y, 0)
          .multiply(part.at);
      } else local.copy(part.at);
      local.premultiply(place);
      let name: string = part.crowd;
      if (role === "frame") {
        if (name === "tube") name = isBare ? "bare tube" : "painted tube";
        this.crowds.add(name, local, colour);
      } else if (role === "sticker") this.crowds.add("painted tube", local, sticker);
      else this.crowds.add(name, local, inkOf(role));
    }
  }
}
