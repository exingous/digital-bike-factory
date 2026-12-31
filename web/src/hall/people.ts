// Workers and mechanics: simple figures that look towards the front (z). They walk to their next
// machine, and work there.

import * as THREE from "three";
import type { Person } from "../day.ts";
import type { Factory } from "../simulator.ts";
import { standAt } from "../stands.ts";
import { type Walk, walkerAt } from "../walks.ts";
import type { Role } from "./colours.ts";
import type { Models } from "./models.ts";
import type { Moment } from "./moment.ts";
import { Crowds, type Materials, Model, placed, type Shape, type Spot } from "./shapes.ts";

const SKIN = ["#f3cfb0", "#e0ac84", "#c68a5e", "#94613f", "#6b4430"];
const HAIR = ["#2b2522", "#5a3b28", "#8d5f35", "#c9a262", "#4a4a4d", "#1d1a1a"];
const [SHOULDER, HIP] = [0.318, 0.19]; // height

function body(clothes: Role, shirt: Role): Shape {
  return new Model()
    .ball(clothes, 0.066, [0, 0.2, 0], [1.02, 0.75, 0.8])
    .rod(shirt, [0, 0.19, 0], [0, 0.33, 0], 0.066, 14, 0.06)
    .ball(shirt, 0.06, [0, 0.33, 0], [1.08, 0.45, 0.9])
    .box(clothes, [0.085, 0.095, 0.02], [0, 0.2, 0.052])
    .rod(clothes, [-0.034, 0.29, 0.056], [-0.036, 0.352, 0.02], 0.007, 5)
    .rod(clothes, [0.034, 0.29, 0.056], [0.036, 0.352, 0.02], 0.007, 5)
    .ball("rubber", 0.0065, [-0.021, 0.417, 0.0555], [1, 1.25, 0.6], 6)
    .ball("rubber", 0.0065, [0.021, 0.417, 0.0555], [1, 1.25, 0.6], 6)
    .done();
}

/** From the shoulder down. */
const arm = (sleeve: Role) =>
  new Model()
    .ball(sleeve, 0.026, [0, 0, 0], [1, 1, 1], 8)
    .rod(sleeve, [0, 0, 0], [0, -0.105, 0], 0.0235, 8, 0.02)
    .ball("steel", 0.025, [0, -0.122, 0], [1, 1.1, 1], 8)
    .done();

/** From the hip down. */
const leg = (trousers: Role) =>
  new Model()
    .rod(trousers, [0, -0.168, 0], [0, 0, 0], 0.03, 10, 0.034)
    .box("rubber", [0.05, 0.03, 0.082], [0, -0.19, 0.012])
    .done();

const head = () =>
  new Model()
    .rod("plain", [0, 0.33, 0], [0, 0.38, 0], 0.024)
    .ball("plain", 0.06, [0, 0.412, 0], [0.95, 1, 0.97], 18)
    .done();
const hair = () => new Model().ball("plain", 0.0635, [0, 0.422, -0.0085], [1, 0.95, 1], 16).done();
const cap = () =>
  new Model()
    .ball("overalls", 0.066, [0, 0.43, -0.002], [1, 0.75, 1], 16)
    .box("overalls", [0.085, 0.01, 0.06], [0, 0.435, 0.055])
    .done();
const weldingMask = () =>
  new Model()
    .box("dark", [0.105, 0.115, 0.05], [0, 0.352, 0.045])
    .ball("dark", 0.068, [0, 0.42, 0], [1, 0.95, 0.95], 14)
    .box("glass", [0.07, 0.03, 0.008], [0, 0.41, 0.069])
    .done();
/** Open, in both hands: by this one tells who learns. */
function notebook(): Shape {
  const tilt: Spot = [-0.55, 0, 0];
  const book = new Model().box("accent", [0.15, 0.008, 0.1], [0, 0.26, 0.115], tilt);
  for (const side of [-0.036, 0.036])
    book.box("coat", [0.066, 0.008, 0.088], [side, 0.266, 0.115], tilt);
  return book.done();
}
const toolbox = () =>
  new Model()
    .box("accent", [0.14, 0.07, 0.075], [0.17, 0, 0.02])
    .box("dark", [0.146, 0.014, 0.08], [0.17, 0.06, 0.02])
    .ring("dark", 0.028, 0.006, [0.17, 0.076, 0.02], 0.5)
    .done();

const local = new THREE.Matrix4();
const colour = new THREE.Color();

export class People {
  readonly group: THREE.Group;
  private readonly crowds: Crowds;
  private readonly factory: Factory;
  private readonly models: Models;
  private readonly turns = new Map<string, number>();

  constructor(factory: Factory, models: Models, materials: Materials) {
    this.factory = factory;
    this.models = models;
    this.crowds = new Crowds(materials);
    this.group = this.crowds.group;
    // The names: they count those too whom the file plans to hire.
    const most = factory.workers.length + factory.mechanics.length;
    this.crowds.make("worker", body("overalls", "shirt"), most);
    this.crowds.make("worker arm", arm("shirt"), 2 * most);
    this.crowds.make("worker leg", leg("overalls"), 2 * most);
    this.crowds.make("mechanic", body("coat", "overalls"), most);
    this.crowds.make("mechanic arm", arm("overalls"), 2 * most);
    this.crowds.make("mechanic leg", leg("coat"), 2 * most);
    this.crowds.make("head", head(), most);
    this.crowds.make("hair", hair(), most);
    this.crowds.make("cap", cap(), most);
    this.crowds.make("welding mask", weldingMask(), most);
    this.crowds.make("toolbox", toolbox(), most);
    this.crowds.make("notebook", notebook(), most);
  }

  draw(moment: Moment): void {
    const { floor, walks } = moment;
    this.crowds.empty();
    floor.workers.forEach((worker, n) => {
      this.somebody(worker, walks.workers[n], n, false, moment);
    });
    floor.mechanics.forEach((mechanic, n) => {
      this.somebody(mechanic, walks.mechanics[n], n, true, moment);
    });
    this.crowds.show();
  }

  private somebody(
    { machine, place: spot = 0 }: Person,
    walk: Walk | undefined,
    number: number,
    isMechanic: boolean,
    { now, floor, seconds, worked }: Moment,
  ): void {
    const job = isMechanic ? "mechanic" : "worker";
    if (walk === undefined) {
      this.turns.delete(`${job} ${number}`);
      return;
    }
    const { at, ahead } = walkerAt(walk, now - floor.minute);
    const [x, z] = at;
    const works = ahead === undefined && machine !== undefined;
    const learns =
      !isMechanic && spot > 0 && machine !== undefined && floor.machines[machine].job?.lesson;
    // Who is free looks into the hall.
    let wanted = Math.PI + 1.1 * Math.sin(number * 9.1);
    if (works) wanted = standAt(this.factory, machine, isMechanic ? undefined : spot).turn;
    if (ahead) wanted = Math.atan2(ahead[0] - x, ahead[1] - z);
    const turn = this.turnTo(`${job} ${number}`, wanted, seconds);
    const tall = 1.12 + 0.025 * ((number * 7) % 5); // not all are equally tall
    const size = tall * this.models.size;
    const place = placed([x, machine === undefined || ahead ? 0.006 : 0.012, z], turn, size);

    const { crowds } = this;
    crowds.add(job, place);
    crowds.add("head", place, colour.set(SKIN[(number * 3) % SKIN.length]));
    const welds = works && this.models.of(machine, floor.machines[machine]).model.sparks;
    if (welds && !isMechanic) crowds.add("welding mask", place);
    else if (isMechanic || number % 3 === 0) crowds.add("cap", place);
    else crowds.add("hair", place, colour.set(HAIR[(number * 5) % HAIR.length]));
    if (isMechanic) crowds.add("toolbox", place);
    if (learns) crowds.add("notebook", place);
    // While they walk, one arm swings with the other leg. At work both hands are at the bike.
    const swing = ahead ? 0.55 * Math.sin(worked * 13 + number) : 0;
    for (const side of [-1, 1]) {
      const hands = -1.05 - 0.22 * Math.sin(worked * 5 + number + side);
      const shoulder: Spot = [side * 0.078, SHOULDER, 0];
      const lift = learns ? -1.1 : works ? hands : side * swing - 0.06; // the notebook is held still
      const armAt = placed(shoulder, 0, 1, lift, side * (works || learns ? -0.12 : 0.13));
      crowds.add(`${job} arm`, local.copy(armAt).premultiply(place));
      const legAt = placed([side * 0.034, HIP, 0], 0, 1, -side * swing);
      crowds.add(`${job} leg`, local.copy(legAt).premultiply(place));
    }
  }

  /** Nobody turns around at once. */
  private turnTo(name: string, wanted: number, seconds: number): number {
    const old = this.turns.get(name) ?? wanted;
    const way = Math.atan2(Math.sin(wanted - old), Math.cos(wanted - old)); // the short way round
    const turn = old + way * Math.min(seconds * 12, 1);
    this.turns.set(name, turn);
    return turn;
  }
}
