// A bike that grows with each step. Its front points to the right (x), its wheels stand on y = 0.

import * as THREE from "three";
import { latest, MINUTES_PER_DAY, type Moves, type Order } from "../moves.ts";
import type { Factory } from "../simulator.ts";
import { yard } from "./building.ts";
import { COLOURS, LATE, paint } from "./colours.ts";
import type { Models } from "./models.ts";
import type { BikePose, Moment, Places } from "./moment.ts";
import { Crowds, type Materials, Model, placed, type Shape, type Spot } from "./shapes.ts";

const WHEEL = 0.094;
const TUBE = 0.0155;
const REAR: Spot = [-0.138, WHEEL, 0];
const FRONT: Spot = [0.142, WHEEL, 0];
const PEDALS: Spot = [-0.024, 0.078, 0];
const SEAT: Spot = [-0.064, 0.2, 0]; // top of the seat tube
const NECK: Spot = [0.088, 0.21, 0]; // top of the head tube
const CHIN: Spot = [0.1, 0.168, 0]; // its lower end
const TUBES = [
  [PEDALS, SEAT],
  [SEAT, NECK],
  [PEDALS, CHIN],
  [REAR, PEDALS],
  [REAR, SEAT],
  [CHIN, FRONT],
];

const YARD = { long: 5, wide: 4.4 }; // squares
const [ROW, COLUMN] = [0.18, 0.55]; // for a bike of the usual size
const MOST = 420; // bikes in one picture

const beside = ([x, y]: Spot, z: number): Spot => [x, y, z];
/** A tube without both its ends. */
function shorter([from, to]: Spot[], gap: number): [Spot, Spot] {
  const at = (share: number) => from.map((one, axis) => one + (to[axis] - one) * share) as Spot;
  return [at(gap), at(1 - gap)];
}

/** Before Weld: tubes that don't touch yet. */
function looseTubes(isSimple: boolean): Shape {
  const tubes = new Model(isSimple);
  for (const tube of TUBES) tubes.rod("plain", ...shorter(tube, 0.11), TUBE);
  return tubes.done();
}

function frame(isSimple: boolean): Shape {
  const model = new Model(isSimple)
    .rod("plain", PEDALS, SEAT, TUBE)
    .rod("plain", SEAT, NECK, TUBE)
    .rod("plain", PEDALS, CHIN, TUBE * 1.2)
    .rod("plain", [0.103, 0.156, 0], [0.085, 0.22, 0], 0.016)
    .ball("plain", 0.018, PEDALS);
  for (const z of [-0.016, 0.016]) {
    model
      .rod("plain", beside(REAR, z * 1.3), beside(PEDALS, z), 0.0095, 6)
      .rod("plain", beside(REAR, z * 1.3), [-0.06, 0.186, z * 0.6], 0.0095, 6)
      .rod("plain", [0.1, 0.162, z * 0.8], beside(FRONT, z * 1.2), 0.0105, 6);
  }
  return model.done();
}

function wheel(isSimple: boolean): Shape {
  const model = new Model(isSimple)
    .ring("rubber", WHEEL - 0.0125, 0.0125, [0, 0, 0])
    .ring("steel", WHEEL - 0.028, 0.006, [0, 0, 0])
    .rod("steel", [0, 0, -0.02], [0, 0, 0.02], 0.011);
  for (let spoke = 0; spoke < 4; spoke++) {
    const [x, y] = [Math.cos((spoke * Math.PI) / 4) * 0.07, Math.sin((spoke * Math.PI) / 4) * 0.07];
    model.rod("steel", [-x, -y, 0], [x, y, 0], 0.0022, 4);
  }
  return model.done();
}

const pedals = (isSimple: boolean) =>
  new Model(isSimple)
    .gear("steel", 0.034, isSimple ? 6 : 14, 0.006, [0, 0, 0.022], 0.14)
    .rod("dark", [0, 0, 0.03], [0.03, -0.04, 0.03], 0.006, 5)
    .rod("dark", [0, 0, -0.03], [-0.03, 0.04, -0.03], 0.006, 5)
    .box("rubber", [0.034, 0.01, 0.026], [0.03, -0.046, 0.045])
    .box("rubber", [0.034, 0.01, 0.026], [-0.03, 0.035, -0.045])
    .done();

function chain(isSimple: boolean): Shape {
  const [long, high] = [PEDALS[0] - REAR[0], PEDALS[1] - REAR[1]];
  const middle: Spot = [REAR[0] + long / 2, REAR[1] + high / 2, 0.024];
  return new Model(isSimple)
    .loop("dark", [long, 0.022, 0.007, 0.007], middle, [0, 0, Math.atan2(high, long)])
    .disc("steel", 0.02, 0.01, beside(REAR, 0.024), "z", 12)
    .done();
}

function saddleAndBars(isSimple: boolean): Shape {
  const bars: Spot = [0.104, 0.254, 0];
  const model = new Model(isSimple)
    .rod("steel", SEAT, [-0.074, 0.236, 0], 0.0085)
    .box("rubber", [0.078, 0.017, 0.036], [-0.08, 0.234, 0], [0, 0, 0.04])
    .rod("dark", NECK, [0.084, 0.24, 0], 0.01)
    .rod("dark", [0.084, 0.24, 0], bars, 0.009)
    .rod("dark", beside(bars, -0.05), beside(bars, 0.05), 0.0075);
  for (const z of [-1, 1]) {
    model.rod("rubber", beside(bars, 0.045 * z), [0.064, 0.26, 0.085 * z], 0.0105);
  }
  return model.done();
}

type Look = {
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

export class Bikes {
  readonly group = new THREE.Group();
  private readonly crowds: Crowds;
  private readonly factory: Factory;
  private readonly places: Places;
  private readonly models: Models;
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
    const make = (name: string, shape: Shape, most = all, of = materials) =>
      this.crowds.make(name, shape, most, true, of);
    make("loose tubes", looseTubes(isSimple), all, metal);
    make("bare frame", frame(isSimple), all, metal);
    make("frame", frame(isSimple), all, lacquer);
    const sticker = shorter([PEDALS, CHIN], 0.36);
    make("sticker", new Model().rod("plain", ...sticker, TUBE * 1.42).done(), all, lacquer);
    make("wheel", wheel(isSimple), 2 * all);
    make("pedals", pedals(isSimple));
    make("chain", chain(isSimple));
    make("saddle and bars", saddleAndBars(isSimple));
    make(
      "stand",
      new Model()
        .disc("dark", 0.058, 0.014, [-0.024, 0.007, 0], "y", 18)
        .rod("dark", [-0.024, 0, 0], [-0.024, 0.066, 0], 0.009)
        .done(),
    );
    make(
      "flag",
      new Model()
        .rod("dark", [-0.15, 0.09, -0.02], [-0.18, 0.42, -0.02], 0.005, 5)
        .box("shirt", [0.13, 0.075, 0.008], [-0.243, 0.34, -0.02], [0, 0, 0.1])
        .done(),
    );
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
    const { size } = this.models;
    const rows = Math.floor(YARD.long / (ROW * size));
    const room = rows * Math.floor(YARD.wide / (COLUMN * size));
    // When the yard is full, a new one takes the place of the one that has been there the longest: that one
    // was driven away.
    this.finished.slice(-room).forEach(({ colour }, last) => {
      const n = (last + Math.max(this.finished.length - room, 0)) % room;
      const [x, y, z] = this.corner;
      const [row, column] = [n % rows, Math.floor(n / rows)];
      const pose = {
        at: [x - column * COLUMN * size, y, z - row * ROW * size] as Spot,
        turn: Math.PI,
        size: 0.97 * size,
      };
      this.add(pose, { colour, stage: this.factory.areas.length });
    });
    this.crowds.show();
  }

  private sortOut(moves: Moves, minute: number): void {
    this.minute = minute;
    this.known = moves;
    const morning = minute - (minute % MINUTES_PER_DAY);
    this.onFloor = moves.orders.filter(
      ({ moves: steps, gone }) => steps.length > 0 && steps[0].minute <= minute && minute < gone,
    );
    this.finished = moves.orders
      .filter(({ gone }) => morning <= gone && gone <= minute)
      .sort((one, other) => one.gone - other.gone || one.number - other.number);
  }

  private add({ at, turn, size }: BikePose, look: Look): void {
    const { stage, painted = 1, turned = 0 } = look;
    const place = placed(at, turn, size);
    const { crowds } = this;
    /** The parts of this step are on the bike. */
    const has = (step: string) =>
      stage > this.factory.areas.findIndex((area) => area.step === step);

    colour.set(paint(null));
    if (look.colour !== null) colour.lerp(other.set(paint(look.colour)), painted);
    const isBare = look.colour === null || painted === 0;
    crowds.add(!has("Weld") ? "loose tubes" : isBare ? "bare frame" : "frame", place, colour);
    if (has("Decals") && !isBare) {
      crowds.add("sticker", place, colour.set(look.colour === "white" ? COLOURS.accent : "#fff"));
    }
    if (has("Wheels")) {
      for (const hub of [REAR, FRONT]) {
        crowds.add("wheel", local.copy(placed(hub, 0, 1, 0, -turned)).premultiply(place));
      }
    } else if (!look.isHeld) crowds.add("stand", place);
    if (has("Drivetrain")) {
      crowds.add("chain", place);
      crowds.add("pedals", local.copy(placed(PEDALS, 0, 1, 0, -turned / 2.5)).premultiply(place));
    }
    if (has("Assemble")) crowds.add("saddle and bars", place);
    if (look.isRush) crowds.add("flag", place);
  }
}
