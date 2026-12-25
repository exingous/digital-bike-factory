// What the page says about a machine, a waiting area or a bike, at one minute of the week. Why it is
// so comes from why.ts. No drawing and no React here.

import { type Bike, bikeOf, clock, type Floor } from "./day.ts";
import { inMoney } from "./money.ts";
import { type Call, latest, MINUTES_PER_DAY } from "./moves.ts";
import type { Factory } from "./simulator.ts";
import {
  bikeIn,
  chainFrom,
  type Here,
  isEnd,
  type Link,
  type Reason,
  reasonOf,
  ridesAt,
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
export const capital = (text: string) => text[0].toUpperCase() + text.slice(1);

/** "16:10", or "tomorrow at 10:20". Midnight is 24:00, still today. `at`: a word before a time of today. */
export function when({ factory, floor }: Here, minute: number, at = ""): string {
  const dayOf = (minute: number) => Math.floor((factory.opens + minute - 1) / MINUTES_PER_DAY);
  const days = dayOf(minute) - dayOf(floor.minute);
  const time = clock(factory, minute - days * MINUTES_PER_DAY - morningOf(floor.minute));
  if (days === 0) return at + time;
  if (days < 0) return `${days === -1 ? "yesterday" : `${-days} days ago`} at ${time}`;
  return `${days === 1 ? "tomorrow" : `in ${days} days`} at ${time}`;
}
const morningOf = (minute: number) => minute - (minute % MINUTES_PER_DAY);

/** What this machine, area or bike does now, and why it stands still. */
export function sentence(here: Here, sign: string): string {
  const bike = bikeIn(sign);
  if (bike !== undefined) return aboutBike(here, bike);
  const machine = here.factory.machines.findIndex((one) => one.sign === sign);
  if (machine >= 0) return aboutMachine(here, machine) + wasConverted(here, machine);
  const step = here.factory.areas.findIndex((one) => one.sign === sign);
  return aboutArea(here, step);
}

function aboutBike(here: Here, number: number): string {
  const { factory, moves, floor } = here;
  const order = moves.orders[number];
  const { minute } = floor;
  const name = capital(named(bikeOf(order, minute)));
  const before = (step: number) => factory.areas[step].step;
  const move = latest(order.moves, minute, (move) => move.minute);
  const place = latest(order.places, minute, ({ from }) => from);
  const ride = ridesAt(moves, minute).find((ride) => ride.order === number);
  switch (move?.what) {
    case undefined:
      if (order.arrives > minute) return `${name} is not ordered yet.`;
      if (order.refused) {
        return `${name} is not built: the order was refused ${when(here, order.arrives, "at ")}.`;
      }
      return `${name} is only on paper since ${when(here, order.arrives)}: nobody has started it.`;
    case "works":
      return `${name} is at ${factory.machines[move.machine].name}.`;
    case "stuck":
      return `${name} is done at ${factory.machines[move.machine].name}, but can't go on to ${before(move.nextStep)}.`;
    case "beside": {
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

function aboutArea({ factory, floor }: Here, step: number): string {
  const { onPaper, slots, full } = floor.areas[step];
  const places = factory.numbers.places[step];
  if (places === null) {
    return `${count(onPaper, "new order")} ${onPaper === 1 ? "waits" : "wait"} on paper: nobody has started ${onPaper === 1 ? "it" : "them"}.`;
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
  const { step: number, bike, job, stuck, express, call } = floor.machines[machine];
  const van = express ? `${aboutExpress(here, machine)} ` : "";
  const reason = reasonOf(factory, moves, floor, machine);
  const at = (minute: number) => when(here, minute, "at ");
  const { step } = factory.areas[number];
  switch (reason.why) {
    case "works":
      return `${name} works on ${named(bike)}${expected(here, reason.until)}.`;
    case "changes colour":
      return `${name} is cleaned: ${job?.newColour?.from} goes out, ${job?.newColour?.to} comes in. Then it paints ${named(bike)}${expected(here, reason.until)}.`;
    case "blocked": {
      const done = `${name} finished ${named(bike)} ${hours(floor.minute - reason.since)} ago, but`;
      if (reason.waitsFor === "room") {
        return `${done} there is no place for it before ${factory.areas[reason.nextStep].step}.`;
      }
      return `${done} the bike before it still stands beside the machine. ${aboutCart(here, machine)}`;
    }
    case "waits for part": {
      const comes =
        van || `The new part comes ${at(reason.until)}, and only then the mechanic can start. `;
      return `${name} is broken. ${comes.trimEnd()}${leftOn(factory, bike, stuck)}`;
    }
    case "waits for mechanic": {
      if (call) return `${name} is broken. ${aboutCall(here, call)}${leftOn(factory, bike, stuck)}`;
      const mechanic =
        reason.busyAt !== undefined
          ? `The mechanic is still busy at ${factory.machines[reason.busyAt].name}.`
          : reason.lastAt !== undefined
            ? `The mechanic only stays to finish ${factory.machines[reason.lastAt].name}, and then goes home.`
            : "No mechanic is here now.";
      return `${name} is broken. ${van}${mechanic}${leftOn(factory, bike, stuck)}`;
    }
    case "in repair": {
      const { minutesAfterShift: more, mayStay } = reason;
      const help = call ? `${aboutCall(here, call)} ` : van;
      const end = reason.isDone
        ? `The mechanic repairs it until ${when(here, reason.until)}${more ? aboutStaying(factory, more) : ""}.`
        : `The mechanic is at work, but goes home ${at(reason.until)}, before it is done${mayStay ? ", unless another repair waits then" : ""}.`;
      return `${name} is broken. ${help}${end}${leftOn(factory, bike, stuck)}`;
    }
    case "in conversion":
      return `A mechanic turns ${name} into a machine for ${step} until ${when(here, reason.until)}, because ${step} is short of machines.`;
    case "nobody": {
      const who =
        reason.know === 0
          ? `nobody on this shift knows ${step}`
          : reason.know === 1
            ? `the only worker here who knows ${step} is busy`
            : `${reason.know === 2 ? "both" : `all ${reason.know}`} workers here who know ${step} are busy`;
      const { onPaper } = floor.areas[number];
      const bikes = onPaper + waitingAt(floor, number).length;
      const wait = `${count(bikes, "bike")} ${bikes === 1 ? "waits" : "wait"}`;
      return `${name} is free and ${wait}, but ${who}.`;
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
  const ordered = express.byHand
    ? "The expert rule ordered an express part"
    : "An express part was ordered";
  const arrives = when(here, partArrives, "at ");
  const usual = when(here, express.insteadOf, "at ");
  const van =
    partArrives <= floor.minute
      ? `A van brought it ${arrives}. The usual part would have come ${usual}.`
      : `A van brings it ${arrives}, and only then the mechanic can start. The usual part comes ${usual}.`;
  return `${ordered} for ${price} more. ${van}`;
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
  const called = call.byHand
    ? `The expert rule called in ${who}`
    : `${capital(who)} was called in from home`;
  const arrives = when(here, call.arrives, "at ");
  const comes = call.arrives <= floor.minute ? `came ${arrives}` : `comes ${arrives}`;
  const { minute } = floor;
  const wait = call.arrives <= minute ? "it would have waited" : "it would wait";
  return `${called} for ${price}, and ${comes}. Without that ${wait} until about ${when(here, call.insteadOf)}.`;
}

/** Its name still says what it was. */
function wasConverted({ factory, floor }: Here, machine: number): string {
  const { step, conversion } = floor.machines[machine];
  if (conversion || step === factory.numbers.machine_steps[machine]) return "";
  return ` It was converted: now it is a machine for ${factory.areas[step].step}.`;
}

/** The end of a job, as it was planned. */
function expected(here: Here, until: number): string {
  return until > here.floor.minute
    ? `, until about ${when(here, until)}`
    : ". It takes longer than planned";
}

function aboutCart({ factory, moves, floor }: Here, machine: number): string {
  const { beside } = floor.machines[machine];
  const rides = ridesAt(moves, floor.minute);
  const coming = rides.find(({ order }) => order === beside?.number);
  const here = { factory, moves, floor };
  if (coming) return `A cart comes for it ${when(here, coming.fetches, "at ")}.`;
  const first = Math.min(...rides.map(({ arrives }) => arrives));
  return `All ${rides.length} carts are busy, the first until ${when(here, first)}.`;
}

function leftOn(factory: Factory, bike: Bike | undefined, stuck?: { nextStep: number }): string {
  if (stuck === undefined) return "";
  return ` ${capital(named(bike))} is done, but could not leave: it goes to ${factory.areas[stuck.nextStep].step}.`;
}

function named(bike: Bike | undefined): string {
  if (bike === undefined) return "a bike";
  const what = [bike.rush ? "a rush order" : "", bike.late ? "late" : ""].filter(Boolean);
  return bikeName(bike.number) + (what.length > 0 ? ` (${what.join(", ")})` : "");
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
  ...(["broken", "in conversion", "blocked", "no cart", "nobody", "no bike", "closed"] as const),
  ...(["colour", "busy"] as const),
];
type Kind = (typeof ORDER)[number];

function kindOf(reason: Reason): Kind {
  switch (reason.why) {
    case "works":
      return "busy";
    case "changes colour":
      return "colour";
    case "blocked":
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
    case "blocked":
      return `${are} blocked too`;
    case "no cart":
      return `can't get rid of ${isOne ? "its bike" : "their bikes"}, because no cart has come yet`;
    case "nobody":
      return `${isOne ? "has" : "have"} no free worker who knows ${step}`;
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
      return reason.waitsFor === "room"
        ? `blocked, no place before ${here.factory.areas[reason.nextStep].step}`
        : "blocked, waits for a cart";
    case "waits for part":
      return `broken, part comes ${when(here, reason.until, "at ")}`;
    case "waits for mechanic":
      if (reason.comesAt === undefined) return "broken, waits for the mechanic";
      return `broken, a mechanic comes ${when(here, reason.comesAt, "at ")}`;
    case "in repair":
      return `in repair ${reason.isDone ? "until" : "after"} ${when(here, reason.until)}`;
    case "in conversion":
      return `being converted until ${when(here, reason.until)}`;
    case "nobody":
      return "free, but no worker for it is";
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
