// What the 3D factory needs to draw one moment, and where a bike is then.

import type { Camera } from "three";
import { type Cart, cartsAt, exitSpot } from "../carts.ts";
import { type Floor, looksLike } from "../day.ts";
import { middleOf } from "../focus.ts";
import { latest, type Moves, type Order } from "../moves.ts";
import type { Factory } from "../simulator.ts";
import type { Walks } from "../walks.ts";
import type { MachineModel } from "./machines.ts";
import type { Spot } from "./shapes.ts";

export type Moment = {
  now: number; // in minutes, from the first morning of the week
  speed: number; // minutes of the factory in one second
  seconds: number; // since the last picture
  worked: number; // seconds that the machines have moved: they stand still in a pause
  lamps: number; // from 0, day, to 1, evening
  floor: Floor; // at this whole minute
  moves: Moves;
  carts: Cart[];
  headings: number[]; // which way each cart looks
  walks: Walks;
  camera: Camera;
  heat?: Map<string, number>; // of the week, by sign: then nothing else is orange
};

/** Where a thing is, and how it is turned. */
export type Pose = { at: Spot; turn: number; size: number };
export type BikePose = Pose & { machine?: number; isOnCart?: boolean };

const GLIDE = 0.45; // seconds from one place to the next

/** A bike is drawn a little larger where there is room for it. */
const SIZE = { machine: 1.35, cart: 1.3, beside: 1.25, area: 1.1 };

/** Says where each bike is. */
export class Places {
  readonly machines: [number, number][];
  readonly areas: [number, number][];
  private readonly factory: Factory;
  private readonly models: MachineModel[]; // of each step

  constructor(factory: Factory, models: MachineModel[]) {
    this.factory = factory;
    this.models = models;
    this.machines = factory.machines.map(({ sign }) => middleOf(factory, sign));
    this.areas = factory.areas.map(({ sign }) => middleOf(factory, sign));
  }

  /** The simulator counts whole minutes, so a bike changes its place at once. The picture shows how it
   * gets there, in a part of a second. Nothing for an order that is only on paper, or finished. */
  bikeAt(order: Order, moment: Moment): BikePose | undefined {
    const { now, speed, moves } = moment;
    const pose = this.standsAt(order, moment);
    const move = latest(order.moves, now, ({ minute }) => minute);
    if (pose === undefined || move === undefined || pose.isOnCart) return pose;
    const share = (now - move.minute) / Math.min(GLIDE * speed, 0.6);
    if (share >= 1) return pose;
    const before = move.minute - 0.001;
    const carts = cartsAt(this.factory, moves.rides, before);
    const from = this.standsAt(order, { ...moment, now: before, carts });
    if (from === undefined) return pose;
    const soft = share * share * (3 - 2 * share);
    const mix = (one: number, other: number) => one + (other - one) * soft;
    const [x, y, z] = pose.at.map((to, axis) => mix(from.at[axis], to));
    const at: Spot = [x, y + 0.16 * Math.sin(soft * Math.PI), z];
    return { ...pose, at, turn: mix(from.turn, pose.turn), size: mix(from.size, pose.size) };
  }

  private standsAt(order: Order, moment: Moment): BikePose | undefined {
    const { now, carts, headings, floor } = moment;
    const cart = carts.findIndex(({ carries }) => carries.includes(order.number));
    if (cart >= 0) {
      const [x, z] = carts[cart].at;
      return { at: [x, 0.08, z], turn: headings[cart], size: SIZE.cart, isOnCart: true };
    }
    const move = latest(order.moves, now, ({ minute }) => minute);
    if (move === undefined) return undefined;
    if (move.what === "works" || move.what === "stuck") {
      const { machine } = move;
      const [x, z] = this.machines[machine];
      const [dx, y, dz] = this.models[looksLike(floor.machines[machine])].bike.at;
      return { at: [x + dx, y + 0.012, z + dz], turn: 0, size: SIZE.machine, machine };
    }
    if (move.what === "beside") {
      const [x, z] = exitSpot(this.factory, this.factory.machines[move.machine].sign);
      return { at: [x, 0.006, z], turn: 0, size: SIZE.beside };
    }
    const place = latest(order.places, now, ({ from }) => from);
    if (move.what !== "waits" || place === undefined) return undefined;
    const slots = this.slotsOf(place.area, floor);
    const at = this.slotAt(place.area, place.slot, slots);
    return { at, turn: 0, size: SIZE.area };
  }

  /** More than there are places wait only after a breakdown. */
  slotsOf(area: number, floor: Floor): number {
    return Math.max(this.factory.numbers.places[area] ?? 0, floor.areas[area].slots.length);
  }

  /** Two bikes in each row. */
  slotAt(area: number, slot: number, slots: number): Spot {
    const [x, z] = this.areas[area];
    const row = Math.floor(slot / 2) + 0.5;
    return [x + (slot % 2 ? 0.225 : -0.235), 0.004, z - 0.43 + (row * 0.86) / Math.ceil(slots / 2)];
  }
}
