// What each person does at one minute, and what comes next: only what is decided by then. Which job comes
// next is decided when somebody is free (rust/src/simulator.rs), so the page never reads it from the log of
// the finished run. No React here.

import type { Change } from "../break/changes.ts";
import { clock, type Person, weekOf } from "../day.ts";
import { MINUTES_PER_DAY } from "../moves.ts";
import { type Here, reasonOf } from "../why.ts";
import { bikeName, when } from "../words.ts";

/** One of the factory file, a worker or a mechanic. `number`: the place among those. */
export type Who = { name: string; isMechanic: boolean; number: number };
export type Doing = { atWork: boolean; now: string; next: string };

/** The shift of a worker or a mechanic, in minutes after the opening. */
export function hoursOf({ factory, moves }: Here, { isMechanic, number }: Who) {
  const { mechanics, workers } = factory.numbers;
  if (isMechanic) return mechanics[number];
  // Who was hired comes after those of the file.
  return (workers[number] ?? moves.newcomers[number - workers.length]).shift;
}

/** `days`: of the run. `changes`: what the visitor has planned, for example that somebody goes home. */
export function doingOf(here: Here, who: Who, days: number, changes: Change[]): Doing {
  const { floor } = here;
  const { isMechanic, number } = who;
  const person = (isMechanic ? floor.mechanics : floor.workers)[number];
  const { end } = hoursOf(here, who);
  const today = Math.floor(floor.minute / MINUTES_PER_DAY);
  const home = today * MINUTES_PER_DAY + end;
  const goes = changes.find(
    (one) =>
      one.person === who.name &&
      one.minute > floor.minute &&
      Math.floor(one.minute / MINUTES_PER_DAY) === today,
  );
  const planned = goes && `goes home at ${when(here, goes.minute)}, as you set`;
  if (person.machine !== undefined) {
    const { now, ends } = atMachine(here, who, person);
    // Nobody starts anything new after the shift, nor who has been sent home: they finish what they do.
    const isLast = ends >= home || isSentHome(here, who);
    const next = planned ?? (isLast ? "home after this" : "decided when free");
    return { atWork: true, now, next };
  }
  if (person.onShift) {
    const now = person.waits ? "Free, waits on purpose" : "Free";
    return { atWork: true, now, next: planned ?? "not decided yet" };
  }
  return { atWork: false, ...away(here, who, days) };
}

/** Until the next morning. */
function isSentHome({ moves, floor }: Here, { isMechanic, number }: Who): boolean {
  const today = Math.floor(floor.minute / MINUTES_PER_DAY);
  return moves.gone.some(
    (one) =>
      one.isWorker !== isMechanic &&
      one.person === number &&
      one.minute <= floor.minute &&
      Math.floor(one.minute / MINUTES_PER_DAY) === today,
  );
}

/** `ends`: when it is planned to be over. */
function atMachine(here: Here, who: Who, person: Person): { now: string; ends: number } {
  const { factory, moves, floor } = here;
  const number = person.machine ?? 0;
  const machine = floor.machines[number];
  const { name } = factory.machines[number];
  if (who.isMechanic) {
    const { conversion } = machine;
    if (conversion) {
      const step = factory.areas[conversion.newStep].step;
      const now = `Turns ${name} into a machine for ${step} until ${when(here, conversion.planned)}`;
      return { now, ends: conversion.planned };
    }
    const reason = reasonOf(factory, moves, floor, number);
    if (reason.why !== "in repair") return { now: `At ${name}`, ends: floor.minute };
    const last = reason.isDone ? "" : ", not done by then";
    return { now: `Repairs ${name} until ${when(here, reason.until)}${last}`, ends: reason.until };
  }
  const { job } = machine;
  const ends = (job?.from ?? 0) + (job?.planned ?? 0);
  const { bikes } = machine;
  const what = bikes.length === 1 ? bikeName(bikes[0].number) : `${bikes.length} bikes`;
  const time =
    ends > floor.minute
      ? `until ${when(here, ends)}`
      : `planned until ${when(here, ends)}, takes longer`;
  if (job?.lesson !== undefined && person.place === 1) {
    const teacher = factory.workers[job.workers[0]];
    return { now: `Learns at ${name} from ${teacher}, ${what}, ${time}`, ends };
  }
  return { now: `Works on ${what} at ${name}, ${time}`, ends };
}

/** Somebody who is not in the factory: why, and when they are due to come. */
function away(here: Here, who: Who, days: number): { now: string; next: string } {
  const { factory, moves, floor } = here;
  const { isMechanic, number, name } = who;
  const { start } = hoursOf(here, who);
  const today = Math.floor(floor.minute / MINUTES_PER_DAY);
  if (!isMechanic && floor.minute >= (moves.left.get(number) ?? Infinity)) {
    return { now: "Has left the factory", next: "does not come back" };
  }
  const isSeasonal = !isMechanic && moves.seasonal.has(number);
  const isAsked = !isSeasonal || moves.seasonal.get(number)?.includes(weekOf(factory, today) - 1);
  const isIll = !isMechanic && moves.ill[number].includes(today);
  const isSent = isSentHome(here, who);
  const isEarly = floor.minute % MINUTES_PER_DAY < start;
  const now = !isAsked
    ? "Not asked for this week"
    : isIll
      ? `${name} is ill today`
      : isSent
        ? "Sent home for today"
        : isEarly
          ? "Not at work yet"
          : "Gone home";
  const call = floor.machines.findIndex(
    (machine) => machine.call?.mechanic === number && machine.call.arrives > floor.minute,
  );
  if (isMechanic && call >= 0) {
    const arrives = floor.machines[call].call?.arrives ?? floor.minute;
    const repair = `comes at ${when(here, arrives)} to repair ${factory.machines[call].name}`;
    return { now, next: repair };
  }
  if (isAsked && !isIll && !isSent && isEarly) {
    return { now, next: `at work from ${clock(factory, start)}` };
  }
  const tomorrow = today + 1;
  if (tomorrow >= days) return { now, next: "nothing more in these weeks" };
  // Who comes of the seasonal people is only known for this week.
  if (!isAsked || (isSeasonal && weekOf(factory, tomorrow) !== weekOf(factory, today))) {
    return { now, next: "next week is not decided yet" };
  }
  return { now, next: `at work ${when(here, tomorrow * MINUTES_PER_DAY + start, "from ")}` };
}

/** The machines that nobody has gone to yet, and nobody has been called for. */
export const waitForMechanic = ({ factory, floor }: Here): string[] =>
  floor.machines.flatMap(({ state, call }, number) =>
    state === "waits for mechanic" && !call ? [factory.machines[number].name] : [],
  );
