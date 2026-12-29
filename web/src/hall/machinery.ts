// The machines on their places: what each one does now, how far it is, and what is wrong with it.

import * as THREE from "three";
import type { Machine } from "../day.ts";
import { latest, type Moves } from "../moves.ts";
import type { Factory } from "../simulator.ts";
import { COLOURS, FLOOR, paint, TROUBLE } from "./colours.ts";
import type { Kind, Models } from "./models.ts";
import { type Moment, type Places, shareOf, turnedOf } from "./moment.ts";
import { Crowds, type Materials, Model, placed, type Spot } from "./shapes.ts";

const MOST_SPOTS = 80; // of light

const colour = new THREE.Color();
const BROKEN = new THREE.Color(0.42, 0.45, 0.48); // darker

export class Machinery {
  readonly group = new THREE.Group();
  private readonly crowds: Crowds;
  private readonly factory: Factory;
  private readonly places: Places;
  private readonly models: Models;
  private readonly made = new Set<Kind>(); // those that have stood here
  private readonly light = spotOfLight();
  private spots = 0; // of light, in this picture
  private known: Moves | undefined;
  private colours: { from: number; colour: string }[][] = []; // that each machine has painted

  constructor(factory: Factory, places: Places, models: Models, materials: Materials) {
    this.factory = factory;
    this.places = places;
    this.models = models;
    this.crowds = new Crowds(materials);
    this.group.add(this.crowds.group, this.light);

    const { crowds } = this;
    const most = factory.machines.length;
    const box = (size: Spot, at: Spot) => new Model().box("plain", size, at).done();
    crowds.make("pad", box([0.94, 0.012, 0.94], [0, 0, 0]), most);
    crowds.make("line", box([1, 0.01, 0.022], [0.5, 0, 0]), 2 * most, false);
    crowds.make("fence", fence(), most);
    crowds.make(
      "spark",
      new Model().box("light", [0.018, 0.007, 0.007], [0, 0, 0]).done(),
      16 * most,
      false,
    );
    const { solid: drop } = new Model().ball("plain", 0.05, [0, 0, 0], [1, 1, 1], 10).done();
    crowds.make("mist", { glass: drop }, 14 * most, false);
  }

  private make(kind: Kind): void {
    this.made.add(kind);
    const { crowds } = this;
    const { name, model } = kind;
    const most = this.factory.machines.length;
    crowds.make(name, model.shape, most);
    model.movers.forEach(({ shape, places }, n) => {
      crowds.make(`${name} ${n}`, shape, places(0, 0).length * most);
    });
    if (model.colour) {
      crowds.make(`${name} wall`, model.colour.wall, 2 * most);
      crowds.make(`${name} drum`, model.colour.drum, most);
    }
  }

  draw(moment: Moment): void {
    if (this.known !== moment.moves) this.learn(moment.moves);
    this.crowds.empty();
    this.spots = 0;
    moment.floor.machines.forEach((machine, number) => {
      if (machine.state !== "away") this.machine(machine, number, moment);
    });
    this.crowds.show();
    this.light.count = this.spots;
    this.light.instanceMatrix.needsUpdate = true;
    if (this.light.instanceColor) this.light.instanceColor.needsUpdate = true;
  }

  private learn(moves: Moves): void {
    this.known = moves;
    this.colours = this.factory.machines.map(() => []);
    for (const { colour, moves: steps } of moves.orders) {
      for (const move of steps) {
        if (move.what === "works") this.colours[move.machine].push({ from: move.minute, colour });
      }
    }
    for (const list of this.colours) list.sort((one, other) => one.from - other.from);
  }

  private machine(machine: Machine, number: number, moment: Moment): void {
    const { now, worked, lamps, heat } = moment;
    const { state, job, conversion, repaired, stuck } = machine;
    const { crowds } = this;
    const kind = this.models.of(number, machine); // another one after a conversion
    if (!this.made.has(kind)) this.make(kind);
    const { name, model, size } = kind;
    const [x, z] = this.places.machines[number];
    const place = placed([x, 0, z], 0, size);
    const isBroken = ["waits for part", "waits for mechanic", "in repair"].includes(state);
    const isOut = isBroken || conversion !== undefined || state === "moving";
    const tint = isOut ? BROKEN : undefined;
    const turned = turnedOf(number, machine, moment);
    const works = turned !== number * 1.7;
    const share = job ? shareOf(job, now) : stuck ? 1 : 0;

    crowds.add(name, place, tint);
    model.movers.forEach(({ places }, n) => {
      for (const own of places(turned, share)) {
        crowds.add(`${name} ${n}`, own.premultiply(place), tint);
      }
    });
    const square = placed([x, 0, z]);
    crowds.add("pad", square, colour.set(state === "blocked" && !heat ? TROUBLE : FLOOR.pad));
    if (isOut) crowds.add("fence", square);
    if (model.colour) this.colour(machine, number, kind, place, now);

    // How far it is: a line on the floor in front of it.
    const since = conversion && (now - conversion.from) / (conversion.planned - conversion.from);
    const done = job ? (now - job.from) / job.minutes : (since ?? repaired);
    if (done !== undefined) {
      const line = placed([x - 0.42, 0.01, z + 0.435]);
      const long = (part: number) => line.clone().scale(new THREE.Vector3(0.84 * part, 1, 1));
      crowds.add("line", long(1), colour.set(FLOOR.line));
      line.elements[13] += 0.003; // above the other one
      crowds.add("line", long(Math.max(Math.min(done, 1), 0.001)), colour.set(COLOURS.accent));
    }

    if (!works) return;
    if (lamps > 0) this.shine([x, 0.02, z + 0.12], 1.65, "#ffdf9f", 0.36 * lamps);
    for (const [n, spot] of (model.sparks?.(turned, share) ?? []).entries()) {
      this.weld(place, spot, worked + number * 3.3 + n * 5.1, lamps);
    }
    for (const spot of model.dust?.(turned, share) ?? []) this.dust(place, spot, worked + number);
    if (model.spray) this.spray(place, model.spray, worked + number, this.colourOf(number, now));
  }

  /** The colour that is in the machine. While it changes, the new one rises from below. */
  private colour(
    { state, job }: Machine,
    number: number,
    { name, model }: Kind,
    place: THREE.Matrix4,
    now: number,
  ): void {
    if (model.colour === undefined) return;
    const wall = place.clone().multiply(placed(model.colour.at));
    const change = state === "changes colour" ? job?.newColour : undefined;
    const old = change?.from ?? this.colourOf(number, now);
    colour.set(old ? paint(old) : COLOURS.soft);
    this.crowds.add(`${name} wall`, wall, colour);
    this.crowds.add(`${name} drum`, place, colour);
    if (change === undefined || job === undefined) return;
    const done = Math.max((now - job.from) / (change.until - job.from), 0.02);
    wall.scale(new THREE.Vector3(1, done, 1)).elements[14] += 0.004; // in front of the old one
    this.crowds.add(`${name} wall`, wall, colour.set(paint(change.to)));
  }

  private colourOf(number: number, now: number): string | undefined {
    return latest(this.colours[number], now, ({ from }) => from)?.colour;
  }

  private shine(at: Spot, size: number, light: string, strength: number): void {
    if (this.spots === MOST_SPOTS) return;
    this.light.setMatrixAt(this.spots, placed(at, 0, size));
    this.light.setColorAt(this.spots++, colour.set(light).multiplyScalar(strength));
  }

  /** `time` in seconds. Not by chance, but so that nobody sees the order in it. */
  private weld(place: THREE.Matrix4, at: Spot, time: number, lamps: number): void {
    if (Math.sin(time * 0.9) > 0.75) return; // now and then the torch is lifted
    const flicker = 0.8 + 0.2 * Math.sin(time * 47) * Math.sin(time * 31);
    const [x, y, z] = new THREE.Vector3(...at).applyMatrix4(place).toArray();
    this.shine([x, 0.022, z], 1.1, "#bfe0ff", (0.2 + 0.4 * lamps) * flicker);
    this.shine([x, y + 0.03, z + 0.03], 0.24, "#ffffff", 1.5 * flicker);
    for (let spark = 0; spark < 16; spark++) {
      const age = time * 1.9 + spark * 0.381;
      const [round, life] = [Math.floor(age), age % 1];
      const angle = Math.PI * Math.sin(spark * 91.7 + round * 13.1);
      const far = life * (0.1 + 0.16 * Math.abs(Math.sin(spark * 37.7 + round * 7.3)));
      const high = y + 0.24 * life - 0.42 * life * life;
      if (high < 0.012) continue;
      const spot: Spot = [x + Math.cos(angle) * far, high, z + Math.sin(angle) * far];
      this.crowds.add("spark", placed(spot, -angle, 1.3 - life, 0, 0.8 - 2 * life));
    }
  }

  /** From where it is ground, down and to all sides. */
  private dust(place: THREE.Matrix4, from: Spot, time: number): void {
    const [x, y, z] = new THREE.Vector3(...from).applyMatrix4(place).toArray();
    for (let puff = 0; puff < 9; puff++) {
      const life = (time * 1.1 + puff / 9) % 1;
      const angle = puff * 2.4 + Math.floor(time * 1.1 + puff / 9);
      const far = 0.02 + 0.09 * life;
      const at: Spot = [x + Math.cos(angle) * far, y - 0.1 * life ** 2, z + Math.sin(angle) * far];
      this.crowds.add("mist", placed(at, puff, 0.1 + 0.4 * life), colour.set(COLOURS.wood));
    }
  }

  private spray(place: THREE.Matrix4, from: Spot, time: number, of: string | undefined): void {
    const [x, y, z] = new THREE.Vector3(...from).applyMatrix4(place).toArray();
    for (let drop = 0; drop < 14; drop++) {
      const life = (time * 1.6 + drop / 14) % 1;
      const wide = 0.075 * life * Math.sin(drop * 47.3);
      const at: Spot = [x + 0.2 * life, y - 0.02 + wide, z - 0.13 * life];
      this.crowds.add("mist", placed(at, drop, 0.14 + 0.55 * life), colour.set(paint(of)));
    }
  }
}

/** Around a machine that is broken, in conversion or being moved. */
function fence() {
  const model = new Model();
  for (const [x, z] of [
    [-0.46, 0.46],
    [0, 0.46],
    [0.46, 0.46],
    [0.46, -0.1],
  ]) {
    model
      .disc("dark", 0.045, 0.02, [x, 0.012, z], "y", 14)
      .rod("dark", [x, 0, z], [x, 0.2, z], 0.011);
  }
  for (let piece = 0; piece < 12; piece++) {
    const role = piece % 2 ? "dark" : "shell";
    model.box(role, [0.0767, 0.035, 0.006], [-0.422 + piece * 0.0767, 0.15, 0.46]);
    if (piece < 7) model.box(role, [0.006, 0.035, 0.08], [0.46, 0.15, 0.42 - piece * 0.08]);
  }
  return model.done();
}

/** Round and soft: around a machine at work in the evening, and where somebody welds. */
function spotOfLight(): THREE.InstancedMesh {
  const canvas = document.createElement("canvas");
  canvas.width = canvas.height = 128;
  const pen = canvas.getContext("2d") as CanvasRenderingContext2D;
  const light = pen.createRadialGradient(64, 64, 0, 64, 64, 64);
  light.addColorStop(0, "rgba(255,255,255,1)");
  light.addColorStop(0.35, "rgba(255,255,255,.5)");
  light.addColorStop(0.7, "rgba(255,255,255,.12)");
  light.addColorStop(1, "rgba(255,255,255,0)");
  pen.fillStyle = light;
  pen.fillRect(0, 0, 128, 128);
  const mesh = new THREE.InstancedMesh(
    new THREE.PlaneGeometry(1, 1).rotateX(-Math.PI / 2),
    new THREE.MeshBasicMaterial({
      map: new THREE.CanvasTexture(canvas),
      transparent: true,
      blending: THREE.AdditiveBlending, // light only adds
      depthWrite: false,
      toneMapped: false,
    }),
    MOST_SPOTS,
  );
  mesh.setColorAt(0, colour);
  mesh.frustumCulled = false;
  mesh.renderOrder = 2;
  return mesh;
}
