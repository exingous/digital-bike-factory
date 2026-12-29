// Says in words why the network started a job, from what Rust has measured (ask.ts). No React here.

import type { Order } from "../moves.ts";
import type { Factory } from "../simulator.ts";
import type { Here } from "../why.ts";
import { bikeName, count, when } from "../words.ts";
import type { Mattered, Possible, Why } from "./ask.ts";

const DOES: Record<string, string> = {
  Cut: "cuts the tubes of",
  Bend: "bends the tubes of",
  Weld: "welds",
  Sand: "sands",
  Paint: "paints",
  Decals: "puts the decals on",
  Wheels: "puts the wheels on",
  Drivetrain: "puts the drivetrain on",
  Assemble: "assembles",
  Test: "tests",
};

/** "Lena paints bike 214 at Paint 2" */
export function jobInWords(factory: Factory, { worker, bike, machine, step }: Possible): string {
  const name = factory.areas[step].step;
  const does = DOES[name] ?? `does ${name} for`; // somebody who makes a factory can have other steps
  return `${factory.workers[worker]} ${does} ${bikeName(bike)} at ${factory.machines[machine].name}`;
}

/** One sentence. It only says "because" of what decided the choice. */
export function becauseOf(here: Here, { best: [job], rivals, mattered, twoDecided }: Why): string {
  if (rivals === 0) return `There was nothing else to do for ${here.factory.workers[job.worker]}.`;
  const [first, second] = mattered;
  if (first === undefined) return "Nothing spoke more for this job than for the others.";
  const [one, two] = [first, second].map((each) => each && reason(here, job, each));
  if (first.decided) return `Because ${one}.`;
  // The most important thing is not always the one that decides: a small one can be enough if it is close.
  if (twoDecided) return `Because ${one}, and ${two}.`;
  return `No single thing decided it. What spoke for it the most: ${one}.`;
}

const DAY = 16 * 60; // that the factory is open
function long(minutes: number): string {
  if (minutes < 60) return count(Math.max(Math.round(minutes), 1), "minute");
  if (minutes < 2 * DAY) return count(Math.round(minutes / 60), "hour");
  return count(Math.round(minutes / DAY), "working day");
}

/** What is true of the chosen job, next to the usual one of those that lost because of it. */
function reason(here: Here, job: Possible, { thing, here: own, others }: Mattered): string {
  const { factory, moves } = here;
  const order = moves.orders[job.bike];
  const [bike, worker] = [bikeName(job.bike), factory.workers[job.worker]];
  const machine = factory.machines[job.machine].name;
  const step = factory.areas[job.step].step;
  const next = nextOf(factory, order, job.step);
  const isMore = own > others;
  switch (thing) {
    case "time to spare": {
      const due = `due ${when(here, order.deadline, "today at ")}`;
      if (isMore && others < 0) return `${bike} can still be on time, and others are too late`;
      if (isMore) return `${bike} still has ${long(own)} to spare, more than others`;
      if (own < 0) return `${bike} is ${due}, and that is hardly possible any more`;
      return `${bike} is ${due}, and has only ${long(own)} to spare`;
    }
    case "rush":
      return own ? `${bike} is a rush order` : `${bike} is no rush order`;
    case "work left":
      return isMore
        ? `${bike} still needs ${count(own, "step")}, more than others`
        : `${bike} only needs ${count(own, "more step")}`;
    case "length":
      return `it is a ${isMore ? "longer" : "shorter"} job than others`;
    case "half done":
      return own ? `${bike} was half done when its machine broke` : `${bike} was not half done`;
    case "speed":
      return isMore ? `${worker} is quick at ${step}` : `${worker} is not the quickest at ${step}`;
    case "other skills":
      return `${worker} knows ${isMore ? "more" : "fewer"} steps than others`;
    case "needed elsewhere":
      return `${isMore ? "a lot of" : "little"} other work waits for ${worker}`;
    case "time left in the shift":
      return `${worker} goes home ${isMore ? "later" : "sooner"} than others`;
    case "colour change":
      if (own > 0) return `it brings ${order.colour} paint into ${machine}`;
      return isPaint(factory, job)
        ? `${order.colour} paint was already in ${machine}`
        : "no paint has to be changed for it";
    case "colour waits":
      if (!isPaint(factory, job)) return "it is not a job with paint";
      return `${isMore ? "many" : "few"} bikes wait for ${order.colour} paint`;
    case "colour comes":
      if (job.step > factory.numbers.paint_step) return `${bike} is painted already`;
      return `${isMore ? "many" : "few"} bikes on their way to the paint are ${order.colour} too`;
    case "work here":
      return `${isMore ? "more" : "less"} work waits before ${step} than at other steps`;
    case "free here":
      return `${isMore ? "several machines" : "few machines"} for ${step} were free`;
    case "unblocks":
      return own
        ? `it makes room for a bike that a machine can’t get rid of`
        : `no machine waits for the place of ${bike}`;
    case "room at the next step":
      if (next === undefined) return `${bike} is finished after this step`;
      return isMore
        ? `the places before ${next}, its next step, fill up`
        : `there is room before ${next}, its next step`;
    case "work at the next step":
      if (next === undefined) return `${bike} is finished after this step`;
      return `${next}, its next step, has ${isMore ? "enough" : "little"} work`;
    case "large machine":
      return own > 1 ? `${own} bikes fit into ${machine} together` : `it is for a single bike`;
    case "price":
      return `${bike} is a ${isMore ? "dearer" : "cheaper"} bike than others`;
    case "material":
      return `the material for ${bike} lasts ${isMore ? "longer" : "less long"} than for others`;
    default:
      return thing;
  }
}

const isPaint = ({ numbers }: Factory, { step }: Possible) => step === numbers.paint_step;

function nextOf({ areas }: Factory, { steps }: Order, step: number): string | undefined {
  const next = steps.find((one) => one > step);
  return next === undefined ? undefined : areas[next].step;
}
