// What the page says about a machine or a waiting area. No drawing and no React here.

import type { Bike, Floor, Machine } from "./day.ts";
import { latest, type Moves } from "./moves.ts";
import type { Factory } from "./simulator.ts";

export type Trouble = "blocked" | "broken";
/** The sign above a machine: only trouble and a change of colour have one. `short` is for a place where
 * it would touch another sign. */
export type Sign = { of: string; text: string; short: string } & (
  | { kind: Trouble }
  | { kind: "new colour"; from: string; to: string }
);

const hours = (minutes: number) =>
  minutes < 60 ? `${Math.max(Math.ceil(minutes), 1)} min` : `${(minutes / 60).toFixed(1)} h`;

export function signsOf(factory: Factory, { machines, minute }: Floor): Sign[] {
  return machines.flatMap(({ state, job, stuckFor = 0, partArrives = minute }, number): Sign[] => {
    const of = factory.machines[number].sign;
    const broken = (text: string, short = "Broken"): Sign => ({ of, kind: "broken", text, short });
    switch (state) {
      case "blocked":
        // The machine is orange, so the minutes alone can be understood.
        return [{ of, kind: state, text: `Blocked ${hours(stuckFor)}`, short: hours(stuckFor) }];
      case "waits for part":
        return [broken(`Broken, part in ${hours(partArrives - minute)}`)];
      case "waits for mechanic":
        return [broken("Broken, waits")];
      case "in repair":
        return [broken("In repair", "In repair")];
      case "changes colour":
        if (job?.newColour === undefined) return [];
        return [{ of, kind: "new colour", text: job.newColour.to, short: "", ...job.newColour }];
      default:
        return [];
    }
  });
}

/** One sentence about the machine or the area with this sign on the map. */
export function sentence(factory: Factory, moves: Moves, floor: Floor, sign: string): string {
  const number = factory.machines.findIndex((machine) => machine.sign === sign);
  if (number >= 0) {
    return `${factory.machines[number].name} ${does(factory, moves, floor, floor.machines[number])}`;
  }
  const area = factory.areas.findIndex((one) => one.sign === sign);
  const { onPaper, slots, full } = floor.areas[area];
  const places = factory.numbers.places[area];
  if (places === null) return `${onPaper} new orders wait on paper: nobody has started them.`;
  const taken = slots.filter((slot) => slot !== undefined).length;
  const isFull = full ? ": it is full" : "";
  return `Before ${factory.areas[area].step}, ${taken} of ${places} places are taken${isFull}.`;
}

function does(factory: Factory, moves: Moves, { minute }: Floor, machine: Machine): string {
  const { state, job, bike, stuckFor = 0, partArrives = minute } = machine;
  switch (state) {
    case "idle":
      return "is free.";
    case "works":
      return `works on ${named(bike)}: ${hours((job?.from ?? 0) + (job?.minutes ?? 0) - minute)} left.`;
    case "changes colour":
      return `is cleaned: ${job?.newColour?.from} goes out, ${job?.newColour?.to} comes in.`;
    case "blocked":
      return `has finished ${named(bike)}, but can't get rid of it for ${hours(stuckFor)}: ${why(factory, moves, minute, bike)}.`;
    case "waits for part":
      return `is broken: the new part comes in ${hours(partArrives - minute)}.`;
    case "waits for mechanic":
      return "is broken, and the mechanic is busy with another machine.";
    case "in repair":
      return "is broken: the mechanic is at work.";
  }
}

function named(bike: Bike | undefined): string {
  if (bike === undefined) return "a bike";
  const what = [bike.rush ? "a rush order" : "", bike.late ? "late" : ""].filter(Boolean);
  return `bike ${bike.number + 1}${what.length > 0 ? `, ${what.join(", ")}` : ""}`;
}

function why(factory: Factory, moves: Moves, minute: number, bike: Bike | undefined): string {
  if (bike === undefined) return "there is no room";
  const { steps, places } = moves.orders[bike.number];
  const place = latest(places, minute, ({ from }) => from);
  if (place && minute < place.until) return "another bike still waits for a cart beside it";
  const next = steps.find((step) => step > (place?.area ?? steps[0]));
  return next === undefined
    ? "there is no room"
    : `the area before ${factory.areas[next].step} is full`;
}
