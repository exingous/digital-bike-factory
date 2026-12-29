// What the page says about a machine, a waiting area or a bike, at one minute of the week. Why it is
// so comes from why.ts. No drawing and no React here.

import {
  type Bike,
  bikeOf,
  clock,
  dateOf,
  dayName,
  type Floor,
  type Machine,
  weekOf,
} from "./day.ts";
import { inMoney } from "./money.ts";
import {
  type Call,
  latest,
  MINUTES_PER_DAY,
  type Moves,
  madeFor,
  type Order,
  type Stuck,
} from "./moves.ts";
import type { Factory } from "./simulator.ts";
import {
  bikeIn,
  bikesOf,
  chainFrom,
  findPerson,
  type Here,
  isEnd,
  type Link,
  largeOf,
  orderIn,
  ordersOnPaper,
  personIn,
  type Reason,
  reasonOf,
  ridesAt,
  signAt,
  stepsAtOnce,
  waitingAt,
} from "./why.ts";

export type Trouble = "blocked" | "broken";
/** The sign above a machine: only trouble, a conversion and a change of colour have one. `short` is for
 * a place where it would touch another sign. */
export type Sign = { of: string; text: string; short: string } & (
  | { kind: Trouble | "conversion" }
  | { kind: "new colour"; from: string; to: string }
);

const hours = (minutes: number) =>
  minutes < 60 ? `${Math.max(Math.ceil(minutes), 1)} min` : `${(minutes / 60).toFixed(1)} h`;

export function signsOf(factory: Factory, { machines, minute }: Floor): Sign[] {
  return machines.flatMap((machine, number): Sign[] => {
    const { step, state, job, stuck, conversion, express, call, partArrives = minute } = machine;
    const of = factory.machines[number].sign;
    const broken = (text: string, short = "Broken"): Sign => ({ of, kind: "broken", text, short });
    switch (state) {
      case "blocked": {
        // The machine is orange, so the minutes alone can be understood.
        const long = hours(minute - (stuck?.since ?? minute));
        return [{ of, kind: state, text: `Blocked ${long}`, short: long }];
      }
      case "waits for part":
        return [
          broken(`Broken, ${express ? "express part" : "part"} in ${hours(partArrives - minute)}`),
        ];
      case "waits for mechanic":
        if (call) return [broken(`Broken, mechanic in ${hours(call.arrives - minute)}`)];
        return [broken("Broken, waits")];
      case "in repair":
        return [broken("In repair", "In repair")];
      case "in conversion": {
        const left = hours((conversion?.planned ?? minute) - minute);
        const text = `Becomes ${factory.areas[step].step} in ${left}`;
        return [{ of, kind: "conversion", text, short: left }];
      }
      case "moving": {
        const left = hours((machine.ready ?? minute) - minute);
        return [{ of, kind: "conversion", text: `Moved, ready in ${left}`, short: left }];
      }
      case "changes colour":
        if (job?.newColour === undefined) return [];
        return [{ of, kind: "new colour", text: job.newColour.to, short: "", ...job.newColour }];
      default:
        return [];
    }
  });
}

/** "45 min", or "30h05" from an hour up: as `bikefactory run` writes it. */
export const duration = (minutes: number) =>
  minutes < 60
    ? `${minutes} min`
    : `${Math.floor(minutes / 60)}h${String(minutes % 60).padStart(2, "0")}`;

export const count = (number: number, what: string) =>
  `${number} ${what}${number === 1 ? "" : "s"}`;
export const bikeName = (number: number) => `bike ${number + 1}`;
export const orderName = (number: number) => `order ${number + 1}`;
export const capital = (text: string) => text[0].toUpperCase() + text.slice(1);

/** Of a material: "Red paint". */
export function nameOf({ materials = [] }: Factory, material: number): string {
  const { name, colour } = materials[material];
  return colour ? `${capital(colour)} ${name.toLowerCase()}` : name;
}
/** How much there is of it: enough for "1,020 bikes". */
export const inBikes = (bikes: number) =>
  count(Math.floor(bikes), "bike").replace(/\B(?=(\d{3})+ )/g, ",");
export const forBikes = (bikes: number) => (bikes < 1 ? "less than 1 bike" : inBikes(bikes));

const dayOf = ({ opens }: Factory, minute: number) =>
  Math.floor((opens + minute - 1) / MINUTES_PER_DAY);

/** "16:10", "tomorrow at 10:20" or "Thursday of week 3 at 10:20". Midnight is 24:00, still today. `at`: a
 * word before a time of today. */
export function when({ factory, floor }: Here, minute: number, at = ""): string {
  const [day, today] = [dayOf(factory, minute), dayOf(factory, floor.minute)];
  const time = clock(factory, minute - day * MINUTES_PER_DAY);
  if (day === today) return at + time;
  const isThisWeek = weekOf(factory, day) === weekOf(factory, today); // no weekend between them
  if (isThisWeek && day === today - 1) return `yesterday at ${time}`;
  if (isThisWeek && day === today + 1) return `tomorrow at ${time}`;
  return `${dayName(factory, day, !isThisWeek)} at ${time}`;
}

/** The day when an order is due, short enough for a list: "Wed, week 2", "today" or "late". */
export function dueDay({ factory, floor }: Here, deadline: number): string {
  if (deadline < floor.minute) return "late";
  const day = dayOf(factory, deadline);
  return day === dayOf(factory, floor.minute) ? "today" : shortDay(factory, deadline);
}
/** "Wed, week 2", or "Wed 11 March". */
export function shortDay(factory: Factory, minute: number): string {
  const day = dayOf(factory, minute);
  if (dateOf(factory, day) !== undefined) return dayName(factory, day);
  return `${dayName(factory, day, false).slice(0, 3)}, week ${weekOf(factory, day)}`;
}

/** "6 red City", or "1 red City" for a single bike. */
export const whatIsOrdered = (factory: Factory, bikes: Order[]) =>
  `${bikes.length} ${bikes[0].colour} ${factory.models[bikes[0].model]}`;

/** Of the bikes of one order: "1 on paper, 3 in work, 2 finished". */
export function howFar(bikes: Order[], minute: number): string {
  const finished = bikes.filter(({ gone }) => gone <= minute).length;
  const started = bikes.filter(({ moves }) => moves.length > 0 && moves[0].minute <= minute).length;
  const parts: [number, string][] = [
    [bikes.length - started, "on paper"],
    [started - finished, "in work"],
    [finished, "finished"],
  ];
  return parts.flatMap(([number, what]) => (number > 0 ? [`${number} ${what}`] : [])).join(", ");
}

/** Where a bike is, in a few words: for a list. */
export function whereNow(here: Here, bike: number): string {
  const { factory, moves, floor } = here;
  const { arrives, gone, deadline, moves: all } = moves.orders[bike];
  if (arrives > floor.minute) return "not ordered yet";
  if (gone <= floor.minute) {
    return `finished ${when(here, gone, "at ")}${gone > deadline ? ", too late" : ""}`;
  }
  const what = latest(all, floor.minute, ({ minute }) => minute)?.what;
  if (what === undefined) return "on paper";
  const sign = signAt(here, bike);
  if (sign === undefined) return "on a cart";
  const area = factory.areas.find((one) => one.sign === sign);
  if (area) return `waits before ${area.step}`;
  const machine = factory.machines.find((one) => one.sign === sign);
  return `${what === "beside" ? "beside" : "at"} ${machine?.name}`;
}

/** What this machine, area or bike does now, and why it stands still. */
export function sentence(here: Here, sign: string): string {
  const person = personIn(sign);
  if (person !== undefined) return aboutPerson(here, person);
  const bike = bikeIn(sign);
  if (bike !== undefined) return aboutBike(here, bike);
  const order = orderIn(sign);
  if (order !== undefined) return aboutOrder(here, order);
  const machine = here.factory.machines.findIndex((one) => one.sign === sign);
  if (machine >= 0) {
    const said = aboutMachine(here, machine) + aboutNoRoom(here, machine);
    return said + wasConverted(here, machine) + aboutLessons(here, machine);
  }
  const step = here.factory.areas.findIndex((one) => one.sign === sign);
  return aboutArea(here, step);
}

/** Today's rule for the carts (D-075). Nothing in a factory without it. */
export function cartRuleAt({ cartRules }: Moves, minute: number): string | undefined {
  const rule = latest(cartRules, minute, ({ from }) => from);
  if (rule === undefined) return undefined;
  return rule.mayWaitBeside
    ? "Finished bikes may wait beside their machine today."
    : "Today finished bikes stay on their machine until there is room.";
}

/** Of the finished bikes that wait beside this machine for a place before their next step. */
function aboutNoRoom({ factory, floor }: Here, machine: number): string {
  const { beside } = floor.machines[machine];
  return factory.areas
    .map(({ step }, before) => {
      const { length } = beside.filter(({ noRoomBefore }) => noRoomBefore === before);
      if (length === 0) return "";
      const who = length === 1 ? "A finished bike waits" : `${length} finished bikes wait`;
      return ` ${who} beside it until there is room before ${step}.`;
    })
    .join("");
}

/** What one is shown at a step, after "how to" and "can". The others: their name. */
const HOW: Record<string, string> = {
  Decals: "put on decals",
  Wheels: "fit wheels",
  Drivetrain: "fit a drivetrain",
};

/** Who teaches whom here (D-069), who has had the last lesson here today, and who works here who is
 * still slow after it. */
function aboutLessons({ factory, moves, floor }: Here, machine: number): string {
  const { lessons } = factory.numbers;
  if (lessons === undefined) return "";
  const { minute } = floor;
  const name = (worker: number) => factory.workers[worker];
  const how = (step: number) =>
    HOW[factory.areas[step].step] ?? factory.areas[step].step.toLowerCase();
  const { job } = floor.machines[machine];
  const said: string[] = [];
  if (job?.lesson !== undefined) {
    const [teacher, learner] = job.workers;
    const number = `lesson ${job.lesson} of ${lessons.lessons_needed}`;
    said.push(`${name(teacher)} shows ${name(learner)} how to ${how(job.step)}, ${number}.`);
  }
  const today = Math.floor(minute / MINUTES_PER_DAY);
  for (const { worker, step, from, alone, ...last } of moves.learned) {
    if (from > minute) continue;
    const isSlow = alone.filter((end) => end <= minute).length < lessons.jobs_to_usual_speed;
    const worksHere =
      job?.lesson === undefined && job?.step === step && job.workers.includes(worker);
    if (worksHere && isSlow) {
      said.push(`${name(worker)} can ${how(step)} now, but still slowly.`);
    } else if (last.machine === machine && Math.floor(from / MINUTES_PER_DAY) === today) {
      said.push(
        `${name(worker)} can ${how(step)} now, after ${lessons.lessons_needed} lessons: first slowly.`,
      );
    }
  }
  return said.map((sentence) => ` ${sentence}`).join("");
}

/** What somebody does at this minute. Never how well (D-064). */
export function aboutPerson({ factory, floor }: Here, name: string): string {
  const { isMechanic, person } = findPerson(factory, floor, name);
  const { machine, onShift, waits } = person;
  if (machine !== undefined) {
    const learns = floor.machines[machine].job?.lesson !== undefined && person.place === 1;
    const does = !isMechanic
      ? learns
        ? "learns at"
        : "works on"
      : floor.machines[machine].state === "in repair"
        ? "repairs"
        : "is at";
    return `${name} ${does} ${factory.machines[machine].name}.`;
  }
  if (!onShift) return `${name} is not at work now.`;
  return waits ? `${name} is free, and waits on purpose.` : `${name} is free.`;
}

function aboutOrder(here: Here, number: number): string {
  const { factory, moves, floor } = here;
  const bikes = bikesOf(moves, number);
  const [{ rush, arrives, deadline }] = bikes;
  const what = `${whatIsOrdered(factory, bikes)} bike${bikes.length === 1 ? "" : "s"}`;
  const kind = rush ? "A rush order: " : "";
  const due = `due ${when(here, deadline, "at ")}`;
  if (arrives > floor.minute) return `${kind}${what}, ${due}. It has not come yet.`;
  return `${kind}${what}, ${due}. Now ${howFar(bikes, floor.minute)}.`;
}

function aboutBike(here: Here, number: number): string {
  const { factory, moves, floor } = here;
  const order = moves.orders[number];
  const { minute } = floor;
  const name = capital(named(bikeOf(order, minute)));
  const before = (step: number) => factory.areas[step].step;
  const move = latest(order.moves, minute, (move) => move.minute);
  const place = latest(order.places, minute, ({ from }) => from);
  const ride = ridesAt(moves, minute).find(({ orders }) => orders.includes(number));
  switch (move?.what) {
    case undefined:
      if (order.arrives > minute) return `${name} is not ordered yet.`;
      return `${name} is only on paper since ${when(here, order.arrives)}: nobody has started it.`;
    case "works":
      return `${name} is at ${factory.machines[move.machine].name}.`;
    case "stuck":
      return `${name} is done at ${factory.machines[move.machine].name}, but can't go on to ${before(move.nextStep)}.`;
    case "beside": {
      if (move.noRoom && minute < move.noRoom.until) {
        const room = `until there is room before ${before(move.noRoom.nextStep)}`;
        return `${name} waits beside ${factory.machines[move.machine].name} ${room}.`;
      }
      const cart = ride ? `one fetches it ${when(here, ride.fetches, "at ")}` : "all are busy";
      return `${name} stands beside ${factory.machines[move.machine].name} and waits for a cart: ${cart}.`;
    }
    case "rides":
      if (ride === undefined) return `${name} is on a cart.`;
      return `${name} rides to ${before(ride.nextStep)}, and is there ${when(here, ride.arrives, "at ")}.`;
    case "waits":
      return `${name} waits before ${before(place?.area ?? order.steps[0])} since ${when(here, move.minute)}.`;
    case "gone":
      return `${name} was finished ${when(here, move.minute, "at ")}, ${move.minute > order.deadline ? "too late" : "on time"}.`;
  }
}

function aboutArea({ factory, moves, floor }: Here, step: number): string {
  const { onPaper, slots, full } = floor.areas[step];
  const places = factory.numbers.places[step];
  if (places === null) {
    const orders = count(ordersOnPaper(moves, floor.minute).length, "order");
    return `${count(onPaper, "bike")} of ${orders} ${onPaper === 1 ? "waits" : "wait"} on paper: nobody has started ${onPaper === 1 ? "it" : "them"}.`;
  }
  const here = waitingAt(floor, step).length;
  const coming = slots.filter((slot) => slot === "kept").length;
  const kept = coming > 0 ? `, and ${coming} kept for bikes on their way` : "";
  const taken = `${here} of ${places} places before ${factory.areas[step].step} are taken${kept}`;
  return `${taken}${full ? ": it is full" : ""}.`;
}

function aboutMachine(here: Here, machine: number): string {
  const { factory, moves, floor } = here;
  const { name } = factory.machines[machine];
  const { step: number, bikes, job, stuck, express, call } = floor.machines[machine];
  const van = express ? `${aboutExpress(here, machine)} ` : "";
  const reason = reasonOf(factory, moves, floor, machine);
  const at = (minute: number) => when(here, minute, "at ");
  if (reason.why === "away") return `${name} is not in the hall now.`;
  const { step } = factory.areas[number];
  const work = joined(stepsAtOnce(factory, machine, number).map((one) => factory.areas[one].step));
  const room = largeOf(factory, machine)?.bikes ?? 1;
  const isFull = bikes.length >= room;
  switch (reason.why) {
    case "moving":
      return `${name} was moved here. It is set up until ${when(here, reason.until)}.`;
    case "works":
      return `${name} works on ${all(bikes)}${expected(here, reason.until)}.${isFull ? "" : ` There is room for ${room}.`}`;
    case "changes colour":
      return `${name} is cleaned: ${job?.newColour?.from} goes out, ${job?.newColour?.to} comes in. Then it paints ${all(bikes)}${expected(here, reason.until)}.`;
    case "blocked": {
      const these = alike(bikes, reason);
      const it = these.length === 1 ? "it" : "them";
      const done = `${name} finished ${all(these)} ${hours(floor.minute - reason.since)} ago, but`;
      if (reason.waitsFor === "room") {
        return `${done} there is no place for ${it} before ${factory.areas[reason.nextStep].step}.`;
      }
      if (reason.waitsFor === "beside") {
        return `${done} there is no room beside the machine for ${it}.`;
      }
      const { length } = floor.machines[machine].beside;
      const before =
        length === 1 ? `the bike before ${it} still stands` : `${length} bikes still stand`;
      const cart = aboutCart(here, machine);
      return `${done} ${before} beside the machine.${cart && ` ${cart}`}`;
    }
    case "waits for part": {
      const comes =
        van || `The new part comes ${at(reason.until)}, and only then the mechanic can start. `;
      return `${name} is broken. ${comes.trimEnd()}${leftOn(factory, bikes, stuck)}`;
    }
    case "waits for mechanic": {
      if (call)
        return `${name} is broken. ${aboutCall(here, call)}${leftOn(factory, bikes, stuck)}`;
      const mechanic = reason.waits
        ? "A mechanic is free, and waits on purpose."
        : reason.busyAt !== undefined
          ? `The mechanic is still busy at ${factory.machines[reason.busyAt].name}.`
          : reason.lastAt !== undefined
            ? `The mechanic only stays to finish ${factory.machines[reason.lastAt].name}, and then goes home.`
            : "No mechanic is here now.";
      return `${name} is broken. ${van}${mechanic}${leftOn(factory, bikes, stuck)}`;
    }
    case "in repair": {
      const { minutesAfterShift: more, mayStay } = reason;
      const help = call ? `${aboutCall(here, call)} ` : van;
      const end = reason.isDone
        ? `The mechanic repairs it until ${when(here, reason.until)}${more ? aboutStaying(factory, more) : ""}.`
        : `The mechanic is at work, but goes home ${at(reason.until)}, before it is done${mayStay ? ", unless the mechanic is asked to stay" : ""}.`;
      return `${name} is broken. ${help}${end}${leftOn(factory, bikes, stuck)}`;
    }
    case "in conversion":
      return `A mechanic turns ${name} into a machine for ${step} until ${when(here, reason.until)}.`;
    case "no material": {
      const comes = reason.materials.map((material) => aboutDelivery(here, material));
      return [
        `${name} stands still: ${bikesWait(here, number)} for ${namesOf(here, reason.materials)}.`,
        ...comes,
      ].join(" ");
    }
    case "on purpose":
      return `${name} is free and ${bikesWait(here, number)}. Somebody who knows ${step} is free too, but waits on purpose.`;
    case "nobody": {
      const who =
        reason.know === 0
          ? `nobody on this shift knows ${work}`
          : reason.know === 1
            ? `the only worker here who knows ${work} is busy`
            : `${reason.know === 2 ? "both" : `all ${reason.know}`} workers here who know ${work} are busy`;
      return `${name} is free and ${bikesWait(here, number)}, but ${who}.`;
    }
    case "too few": {
      const { know, free, needs } = reason;
      const who = `only ${free} of the ${know} here who know ${work} ${free === 1 ? "is" : "are"} free`;
      return `${name} is free and ${bikesWait(here, number)}, but it needs ${needs} people, and ${who}.`;
    }
    case "no bike": {
      if (reason.comes !== undefined) {
        return `${name} is free: no bike is here. A cart brings the next one ${at(reason.comes)}.`;
      }
      const more = reason.onTheWay > 0 ? "the next one waits for a cart" : "none is on its way";
      return `${name} is free: no bike waits before ${step}, and ${more}.`;
    }
    case "closed":
      return `${name} stands still: the factory is closed.`;
  }
}

/** "3 bikes wait", before this step. */
function bikesWait({ floor }: Here, step: number): string {
  const bikes = floor.areas[step].onPaper + waitingAt(floor, step).length;
  return `${count(bikes, "bike")} ${bikes === 1 ? "waits" : "wait"}`;
}

/** "red paint and blue paint" */
const namesOf = ({ factory }: Here, materials: number[]) =>
  joined(materials.map((material) => nameOf(factory, material).toLowerCase()));

/** The next one of this material, of those that were bought until now. */
function aboutDelivery(here: Here, material: number): string {
  const { coming = [] } = here.warehouse?.shelves[material] ?? {};
  const what = namesOf(here, [material]);
  if (coming.length === 0) return `No ${what} is on its way yet.`;
  const next = Math.min(...coming.map(({ arrives }) => arrives));
  const bikes = coming.reduce((sum, one) => sum + (one.arrives === next ? one.bikes : 0), 0);
  return `A delivery of ${what} for ${forBikes(bikes)} comes ${when(here, next, "at ")}.`;
}

/** How long the mechanic stays after the shift, and what that costs. */
function aboutStaying(factory: Factory, minutes: number): string {
  const an_hour = factory.numbers.mechanic_stays?.price_of_an_hour ?? 0;
  const cents = Math.round((minutes * an_hour) / 60);
  const price = inMoney(factory, cents, cents % 100 ? 2 : 0);
  return `, and stays after the shift for that: ${duration(minutes)} for ${price}`;
}

/** Who paid for a van, how much, and what it wins. */
function aboutExpress(here: Here, machine: number): string {
  const { factory, floor } = here;
  const { express, partArrives = floor.minute } = floor.machines[machine];
  if (express === undefined) return "";
  const price = inMoney(factory, factory.numbers.express_parts?.price ?? 0);
  const arrives = when(here, partArrives, "at ");
  const usual = when(here, express.insteadOf, "at ");
  const van =
    partArrives <= floor.minute
      ? `A van brought it ${arrives}. The usual part would have come ${usual}.`
      : `A van brings it ${arrives}, and only then the mechanic can start. The usual part comes ${usual}.`;
  return `An express part was ordered for ${price} more. ${van}`;
}

/** Who was called in, for how much, and what it wins. */
function aboutCall(here: Here, call: Call): string {
  const { factory, floor } = here;
  const { mechanics, mechanic_called_in } = factory.numbers;
  const { paid_at_least_minutes = 0, price_of_an_hour = 0 } = mechanic_called_in ?? {};
  const paid = Math.max(call.repairMinutes, paid_at_least_minutes);
  const cents = Math.round((paid * price_of_an_hour) / 60);
  const price = inMoney(factory, cents, cents % 100 ? 2 : 0);
  const who = `the mechanic whose shift begins at ${clock(factory, mechanics[call.mechanic].start)}`;
  const called = `${capital(who)} was called in from home`;
  const arrives = when(here, call.arrives, "at ");
  const comes = call.arrives <= floor.minute ? `came ${arrives}` : `comes ${arrives}`;
  const { minute } = floor;
  const wait = call.arrives <= minute ? "it would have waited" : "it would wait";
  return `${called} for ${price}, and ${comes}. Without that ${wait} until about ${when(here, call.insteadOf)}.`;
}

/** Its name still says what it was. */
function wasConverted({ factory, floor }: Here, machine: number): string {
  const { step, conversion } = floor.machines[machine];
  if (conversion || step === madeFor(factory, machine) || step < 0) return "";
  return ` It was converted: now it is a machine for ${factory.areas[step].step}.`;
}

/** The end of a job, as it was planned. */
function expected(here: Here, until: number): string {
  return until > here.floor.minute
    ? `, until about ${when(here, until)}`
    : ". It takes longer than planned";
}

function aboutCart({ factory, moves, floor }: Here, machine: number): string {
  // No cart comes for one that has no place yet: `aboutNoRoom` says that.
  const beside = floor.machines[machine].beside.filter((bike) => bike.noRoomBefore === undefined);
  if (beside.length === 0) return "";
  const rides = ridesAt(moves, floor.minute);
  const coming = rides.find(({ orders }) => orders.includes(beside[0]?.number));
  const here = { factory, moves, floor };
  const it = beside.length === 1 ? "it" : "them";
  if (coming) return `A cart comes for ${it} ${when(here, coming.fetches, "at ")}.`;
  const first = Math.min(...rides.map(({ arrives }) => arrives));
  return `All ${rides.length} carts are busy, the first until ${when(here, first)}.`;
}

function leftOn(factory: Factory, bikes: Machine["bikes"], stuck?: Stuck): string {
  if (stuck === undefined) return "";
  const these = alike(bikes, stuck);
  const next = factory.areas[stuck.nextStep].step;
  return these.length === 1
    ? ` ${capital(named(these[0]))} is done, but could not leave: it goes to ${next}.`
    : ` ${capital(all(these))} are done, but could not leave: they go to ${next}.`;
}

/** Those on a machine that wait for the same as this one. */
const alike = (bikes: Machine["bikes"], { waitsFor, nextStep }: Omit<Stuck, "since">) =>
  bikes.filter(({ stuck }) => stuck?.waitsFor === waitsFor && stuck.nextStep === nextStep);

function named(bike: Bike): string {
  const what = [bike.rush ? "a rush order" : "", bike.late ? "late" : ""].filter(Boolean);
  return bikeName(bike.number) + (what.length > 0 ? ` (${what.join(", ")})` : "");
}

/** "bike 12 (late)", or "12 bikes (1 late)" on a large machine. */
function all(bikes: Bike[]): string {
  if (bikes.length === 1) return named(bikes[0]);
  const [rush, late] = [bikes.filter(({ rush }) => rush), bikes.filter(({ late }) => late)];
  const what = [
    rush.length > 0 ? count(rush.length, "rush order") : "",
    late.length > 0 ? `${late.length} late` : "",
  ].filter(Boolean);
  return count(bikes.length, "bike") + (what.length > 0 ? ` (${what.join(", ")})` : "");
}

const NUMBERS = ["no", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine"];
const inLetters = (number: number) => NUMBERS[number] ?? String(number);

/** Where the bikes before this step are held up: one or two sentences, down to where it begins. */
export function whereItBegins(here: Here, first: number): string {
  const { factory, moves, floor } = here;
  const links = chainFrom(factory, moves, floor, first);
  const ends = links.filter(isEnd);
  if (ends.length === links.length) return aboutLink(here, links[0]);
  const names = ends.map(({ step }) => `before ${factory.areas[step].step}`);
  const said = [`The jam begins farther on, ${joined(names)}.`];
  said.push(...ends.map((link) => aboutLink(here, link)));
  // What else is wrong on the way there.
  const broken = links
    .filter((link) => !isEnd(link))
    .flatMap(({ machines }) => machines.filter(({ reason }) => kindOf(reason) === "broken"))
    .map(({ machine }) => factory.machines[machine].name);
  if (broken.length > 0) {
    said.push(`On the way there, ${joined(broken)} ${broken.length === 1 ? "is" : "are"} broken.`);
  }
  return said.join(" ");
}

const ORDER = [
  ...(["broken", "in conversion", "blocked", "no cart", "no room beside"] as const),
  ...(["no material", "nobody"] as const),
  ...(["too few", "on purpose"] as const),
  ...(["moving", "no bike", "closed", "colour", "busy", "away"] as const),
];
type Kind = (typeof ORDER)[number];

function kindOf(reason: Reason): Kind {
  switch (reason.why) {
    case "works":
      return "busy";
    case "changes colour":
      return "colour";
    case "blocked":
      if (reason.waitsFor === "beside") return "no room beside";
      return reason.waitsFor === "room" ? "blocked" : "no cart";
    case "waits for part":
    case "waits for mechanic":
    case "in repair":
      return "broken";
    default:
      return reason.why;
  }
}

/** "Two of the three Sand machines are broken, and the other is busy until about 16:10." */
function aboutLink(here: Here, { step, machines }: Link): string {
  const { factory } = here;
  const name = factory.areas[step].step;
  const groups = ORDER.map((kind) => ({
    kind,
    until: machines.flatMap(({ reason }) =>
      kindOf(reason) === kind ? ["until" in reason ? reason.until : 0] : [],
    ),
  })).filter(({ until }) => until.length > 0);
  if (groups.length === 0) return `No machine does ${name} now.`;
  const said = groups.map(({ kind, until }, place) => {
    const number = until.length;
    const does = doing(here, name, kind, until);
    if (number === machines.length) {
      if (number === 1) return `The only ${name} machine ${does}`;
      return `${number === 2 ? "Both" : `All ${inLetters(number)}`} ${name} machines ${does}`;
    }
    if (place === 0) {
      return `${capital(inLetters(number))} of the ${inLetters(machines.length)} ${name} machines ${does}`;
    }
    if (place < groups.length - 1) return `${inLetters(number)} ${does}`;
    return `the other${number === 1 ? "" : ` ${inLetters(number)}`} ${does}`;
  });
  return `${joined(said, ", ")}.`;
}

function doing(here: Here, step: string, kind: Kind, until: number[]): string {
  const isOne = until.length === 1;
  const are = isOne ? "is" : "are";
  const first = Math.min(...until);
  const end = isOne ? "until about" : "the first until about";
  const busy =
    first > here.floor.minute
      ? `busy${isOne ? "" : ","} ${end} ${when(here, first)}`
      : `busy, ${isOne ? "" : "one of them "}longer than planned`;
  switch (kind) {
    case "busy":
      return `${are} ${busy}`;
    case "colour":
      return `${are} changing colour and ${busy}`;
    case "broken":
      return `${are} broken`;
    case "in conversion":
      return `${are} being converted until ${when(here, first)}`;
    case "moving":
      return `${are} being moved until ${when(here, first)}`;
    case "away":
      return "not here";
    case "blocked":
      return `${are} blocked too`;
    case "no cart":
      return `can't get rid of ${isOne ? "its bike" : "their bikes"}, because no cart has come yet`;
    case "no room beside":
      return `can't get rid of ${isOne ? "its bike" : "their bikes"}: there is no room beside ${isOne ? "it" : "them"}`;
    case "no material":
      return `${isOne ? "waits" : "wait"} for material that is used up`;
    case "nobody":
      return `${isOne ? "has" : "have"} no free worker who knows ${step}`;
    case "too few":
      return `${isOne ? "has" : "have"} too few free workers who know ${step}`;
    case "on purpose":
      return `${isOne ? "stands" : "stand"} still, because whoever is free waits on purpose`;
    case "no bike":
      return `${isOne ? "waits" : "wait"} for bikes that are still on their way`;
    case "closed":
      return `${isOne ? "stands" : "stand"} still, because the factory is closed`;
  }
}

/** The same for one machine, in a few words: for a list. */
export function shortly(here: Here, reason: Reason): string {
  switch (reason.why) {
    case "works":
    case "changes colour": {
      const isLater = reason.until > here.floor.minute;
      const colour = reason.why === "works" ? "" : "new colour, ";
      return (
        colour +
        (isLater ? `busy until about ${when(here, reason.until)}` : "busy, any minute done")
      );
    }
    case "blocked":
      if (reason.waitsFor === "beside") return "blocked, no room beside it";
      return reason.waitsFor === "room"
        ? `blocked, no place before ${here.factory.areas[reason.nextStep].step}`
        : "blocked, waits for a cart";
    case "waits for part":
      return `broken, part comes ${when(here, reason.until, "at ")}`;
    case "waits for mechanic":
      if (reason.waits) return "broken, the mechanic waits on purpose";
      if (reason.comesAt === undefined) return "broken, waits for the mechanic";
      return `broken, a mechanic comes ${when(here, reason.comesAt, "at ")}`;
    case "in repair":
      return `in repair ${reason.isDone ? "until" : "after"} ${when(here, reason.until)}`;
    case "in conversion":
      return `being converted until ${when(here, reason.until)}`;
    case "moving":
      return `moved, ready ${when(here, reason.until, "at ")}`;
    case "away":
      return "not here";
    case "no material":
      return `waits for ${namesOf(here, reason.materials)}`;
    case "nobody":
      return "free, but no worker for it is";
    case "too few":
      return `free, but only ${reason.free} of the ${reason.needs} people it needs ${reason.free === 1 ? "is" : "are"}`;
    case "on purpose":
      return "free, a worker waits on purpose";
    case "no bike":
      return reason.onTheWay > 0 ? "free, its bike is on the way" : "free, no bike here";
    case "closed":
      return "closed";
  }
}

/** "a, b and c" */
export function joined(words: string[], comma = ""): string {
  if (words.length < 2) return words.join("");
  return `${words.slice(0, -1).join(", ")}${comma ? "," : ""} and ${words.at(-1)}`;
}
