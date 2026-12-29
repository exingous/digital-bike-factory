// What the 3D factory needs to draw one moment, and where a bike is then.

import type { Camera } from "three";
import { type Cart, cartsAt, exitSpot } from "../carts.ts";
import type { Floor, Machine } from "../day.ts";
import { middleOf } from "../focus.ts";
import { type Job, latest, type Moves, type Order } from "../moves.ts";
import type { WarehouseAt } from "../shelves.ts";
import type { Factory } from "../simulator.ts";
import type { Walks } from "../walks.ts";
import type { BikeOn } from "./machines.ts";
import type { Models } from "./models.ts";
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
  warehouseAt?: WarehouseAt;
  chosen?: string; // see view.ts
};

/** Where a thing is, and how it is turned. */
export type Pose = { at: Spot; turn: number; size: number };
/** `on`: the machine that it is on, and how far it is there, from 0 to 1. */
export type BikePose = Pose & { on?: { machine: number; done: number }; isOnCart?: boolean };

/** How far a job is, from 0 to 1, without the time for a new colour. */
export function shareOf({ from, minutes, newColour }: Job, now: number): number {
  const began = newColour?.until ?? from;
  return Math.min(Math.max((now - began) / (from + minutes - began), 0), 1);
}

/** How long the parts of this machine have moved, in seconds: from when all its people are there. Not all
 * machines move alike. */
export function turnedOf(machine: number, { state, job }: Machine, moment: Moment): number {
  const { now, worked, floor, walks } = moment;
  const isThere = (worker: number) =>
    now - floor.minute >= (walks.workers[worker]?.minutes ?? Number.POSITIVE_INFINITY);
  const works = state === "works" && job?.workers.every(isThere);
  return (works ? worked : 0) + machine * 1.7;
}

const GLIDE = 0.45; // seconds from one place to the next

/** A bike is drawn a little larger where there is room for it. */
const SIZE = { machine: 1.35, cart: 1.3, beside: 1.25, area: 1.1 };

/** From one shelf to the next, in squares. */
export const SHELF = 0.19;

/** Says where each bike is. */
export class Places {
  readonly machines: [number, number][];
  readonly areas: [number, number][];
  private readonly factory: Factory;
  private readonly models: Models;

  constructor(factory: Factory, models: Models) {
    this.factory = factory;
    this.models = models;
    this.machines = factory.machines.map(({ sign }) => middleOf(factory, sign));
    this.areas = factory.areas.map(({ sign }) => middleOf(factory, sign));
  }

  /** Of the bikes in this hall. */
  get size(): number {
    return this.models.size;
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
    const { now, moves, carts, headings, floor } = moment;
    const { size } = this.models;
    const cart = carts.findIndex(({ carries }) => carries.includes(order.number));
    if (cart >= 0) {
      const { at, carries } = carts[cart];
      const [x, z] = at;
      const turn = headings[cart];
      const [side, y] = this.onCart(carries.indexOf(order.number), carries.length);
      const spot: Spot = [x + Math.sin(turn) * side, y, z + Math.cos(turn) * side];
      return { at: spot, turn, size: SIZE.cart * size, isOnCart: true };
    }
    const move = latest(order.moves, now, ({ minute }) => minute);
    if (move === undefined) return undefined;
    if (move.what === "works" || move.what === "stuck") {
      const { machine, place } = move;
      const [x, z] = this.machines[machine];
      const kind = this.models.of(machine, floor.machines[machine]);
      const { bike, bikes } = kind.model;
      const job = latest(moves.jobs[machine], now, ({ from }) => from);
      const share = job && move.what === "works" ? shareOf(job, now) : 1;
      const turned = turnedOf(machine, floor.machines[machine], moment);
      const is: BikeOn = bikes?.(place, share, turned) ?? { ...bike, done: share };
      const [dx, y, dz] = is.at.map((far) => far * kind.size);
      return {
        at: [x + dx, y + 0.012, z + dz],
        turn: is.turn ?? 0,
        size: (is.size ?? SIZE.machine) * kind.size,
        on: { machine, done: is.done },
      };
    }
    if (move.what === "beside") {
      const { machine, place } = move;
      const [x, z] = exitSpot(this.factory, this.factory.machines[machine].sign, place);
      return { at: [x, 0.006, z], turn: 0, size: SIZE.beside * size };
    }
    const place = latest(order.places, now, ({ from }) => from);
    if (move.what !== "waits" || place === undefined) return undefined;
    const slots = this.slotsOf(place.area, floor);
    const at = this.slotAt(place.area, place.slot, slots);
    return { at, turn: 0, size: SIZE.area * size };
  }

  /** Side by side, and more than six on two levels: how far to the side and how high. */
  private onCart(place: number, bikes: number): [side: number, high: number] {
    const level = Math.floor(place / 6);
    const here = Math.min(bikes - 6 * level, 6);
    const side = ((place % 6) - (here - 1) / 2) * Math.min(0.3 / here, 0.1);
    return [side, 0.08 * this.models.size + level * SHELF];
  }

  /** More than there are places wait only after a breakdown. */
  slotsOf(area: number, floor: Floor): number {
    return Math.max(this.factory.numbers.places[area] ?? 0, floor.areas[area].slots.length);
  }

  /** Two bikes in each row. Smaller ones stand three in a row, and where there are many also in shelves
   * above each other. */
  slotAt(area: number, slot: number, slots: number): Spot {
    const [x, z] = this.areas[area];
    if (this.models.size === 1) {
      const row = Math.floor(slot / 2) + 0.5;
      const across = slot % 2 ? 0.225 : -0.235;
      return [x + across, 0.004, z - 0.43 + (row * 0.86) / Math.ceil(slots / 2)];
    }
    const rows = Math.ceil(slots / 3 / this.shelvesOf(area));
    const [shelf, row] = [Math.floor(slot / 3 / rows), Math.floor(slot / 3) % rows];
    const across = ((slot % 3) - 1) * 0.3;
    return [x + across, 0.004 + shelf * SHELF, z - 0.43 + ((row + 0.5) * 0.86) / rows];
  }

  /** How many shelves this area has, one above the other. */
  shelvesOf(area: number): number {
    if (this.models.size === 1) return 1;
    return Math.min(Math.ceil((this.factory.numbers.places[area] ?? 0) / 48), 3);
  }
}
