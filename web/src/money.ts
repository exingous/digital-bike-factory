// What a week has earned until one minute, and what that is made of. rust/src/money.rs works out every
// amount (D-045); here they are only put together. No drawing and no React here.

import { dayName, weekOf } from "./day.ts";
import { MINUTES_PER_DAY, type Moves, stepAt } from "./moves.ts";
import type { Entry, Factory, Reason } from "./simulator.ts";

/** Everything is in cents. What goes out is below 0. */
export type Books = {
  minute: number;
  earned: number;
  entries: Entry[]; // they add up to `earned`
  /** The materials of the bikes that are not finished. They count when the bike is sold: until then
   * they are not lost, they stand in the factory. */
  inWork: Entry[];
};

/** `all`: what has come in and gone out until this minute. */
export function booksOf(all: Entry[], minute: number): Books {
  const entries = all.filter(({ inWork }) => !inWork);
  return { minute, earned: sum(entries), entries, inWork: all.filter(({ inWork }) => inWork) };
}

export const sum = (entries: { cents: number }[]) =>
  entries.reduce((cents, entry) => cents + entry.cents, 0);

/** One line of the panel. Its parts add up to it. */
export type Line = { name: string; about: string; cents: number; parts: Part[] };
export type Part = { name: string; cents: number };

type Kind = {
  name: string;
  about: string;
  reasons: Reason[];
  partOf: (entry: Entry) => string;
  // To say how many, where that helps.
  counted?: "bike" | "change" | "breakdown" | "conversion" | "van" | "repair" | "call";
};

const PARTS = 5; // the largest ones have their own row

/** What came in and what went out, the largest first. */
export function linesOf(factory: Factory, moves: Moves, books: Books): { in: Line[]; out: Line[] } {
  const kinds = kindsOf(factory, moves, books);
  const [first, ...others] = kinds.map(({ reasons, partOf, counted, ...kind }) => {
    const entries = books.entries.filter(({ reason }) => reasons.includes(reason));
    const groups = new Map<string, Entry[]>();
    for (const entry of entries) {
      const name = partOf(entry);
      const group = groups.get(name);
      if (group) group.push(entry);
      else groups.set(name, [entry]);
    }
    const parts = [...groups]
      .map(([name, group]) => ({
        name: counted ? `${name}, ${count(group.length, counted)}` : name,
        cents: sum(group),
      }))
      .sort(largestFirst);
    const small = parts.splice(parts.length > PARTS + 1 ? PARTS : parts.length);
    if (small.length > 0) parts.push({ name: `${small.length} others`, cents: sum(small) });
    return { ...kind, cents: sum(entries), parts };
  });
  return { in: [first], out: others.sort(largestFirst) };
}

function kindsOf(factory: Factory, moves: Moves, books: Books): Kind[] {
  const { machines, areas, models, numbers } = factory;
  const { money, conversions, express_parts, mechanic_stays, mechanic_called_in } = numbers;
  const { stock, reputation } = numbers;
  const { each_day, at_most } = money.late_order_costs_percent;
  const dollars = (cents: number) => inMoney(factory, cents, cents % 100 ? 2 : 0);
  const orderOf = ({ order = 0 }: Entry) => moves.orders[order];
  const modelOf = (entry: Entry) => models[orderOf(entry).model];
  const machineOf = ({ machine = 0 }: Entry) => machines[machine].name;
  const dayOf = (minute: number) => Math.floor(minute / MINUTES_PER_DAY);
  const converted: Kind = {
    name: "Converted machines",
    about: `To turn a machine into one for another step costs ${dollars(money.conversion_of_a_machine)}.`,
    reasons: ["conversion"],
    partOf: machineOf,
    counted: "conversion",
  };
  const express: Kind = {
    name: "Express parts",
    about: `A van brings the part of a broken machine sooner, for ${dollars(express_parts?.price ?? 0)} more.`,
    reasons: ["express part"],
    partOf: machineOf,
    counted: "van",
  };
  const stays: Kind = {
    name: "Mechanics who stay",
    about: `To end a repair after the shift costs ${dollars(mechanic_stays?.price_of_an_hour ?? 0)} an hour.`,
    reasons: ["mechanic who stays"],
    partOf: machineOf,
    counted: "repair",
  };
  const hoursPaid = (mechanic_called_in?.paid_at_least_minutes ?? 0) / 60;
  const calledIn: Kind = {
    name: "Mechanics called in",
    about: `A mechanic who comes from home for a repair costs ${dollars(mechanic_called_in?.price_of_an_hour ?? 0)} an hour, for ${count(hoursPaid, "hour")} at least.`,
    reasons: ["mechanic called in"],
    partOf: machineOf,
    counted: "call",
  };
  const lost: Kind = {
    name: "Customers lost",
    about:
      "After late bikes fewer customers order. This is what they would have left after the last week with orders, until the reputation is back at 100%.",
    reasons: ["lost customers"],
    partOf: () => "After the last week with orders",
  };
  const machinesBought: Kind = {
    name: "Machines bought",
    about: "What was paid for it on the day of the order, less what it is still worth.",
    reasons: ["machine bought", "worth of a bought machine"],
    partOf: machineOf,
  };
  const machinesSold: Kind = {
    name: "Machines sold",
    about: "What came in for it when it left, less what it was still worth.",
    reasons: ["machine sold", "worth of a sold machine"],
    partOf: machineOf,
  };
  const hiring: Kind = {
    name: "Hiring",
    about: "What it cost to find new people, when they were asked for.",
    reasons: ["hiring"],
    partOf: ({ minute }) => `Week ${weekOf(factory, dayOf(minute))}`,
  };
  const leaving: Kind = {
    name: "Leaving",
    about: "What those were paid who were let go.",
    reasons: ["leaving"],
    partOf: ({ minute }) => `Week ${weekOf(factory, dayOf(minute))}`,
  };
  const materials: Kind = {
    name: "Materials",
    about: "Frames, wheels and all the other parts of the bikes that were sold.",
    reasons: ["materials"],
    partOf: modelOf,
    counted: "bike",
  };
  const bought: Kind = {
    name: "Materials",
    about: `Paid when they are bought. Express costs ${stock?.express_percent_more}% more. What is left counts with the normal price.`,
    reasons: ["materials", "express material", "material left"],
    partOf: ({ reason }) => reason[0].toUpperCase() + reason.slice(1),
  };
  return [
    {
      name: "Bikes sold",
      about: `A bike is sold when it is finished. A rush order pays ${money.rush_order_pays_percent_more}% more.`,
      reasons: ["sale"],
      partOf: modelOf,
      counted: "bike",
    },
    stock ? bought : materials,
    {
      name: "Wages",
      about:
        "They grow with every minute that the factory is open, until the last bike is finished.",
      reasons: ["wages", "seasonal people", "work after the shift"],
      partOf: ({ reason, minute }) =>
        reason === "work after the shift"
          ? "Work after a shift"
          : reason === "seasonal people" // paid when they are asked for, a week ahead
            ? "Seasonal people"
            : `Week ${weekOf(factory, dayOf(minute))}`,
    },
    {
      name: "Rent, wear and office",
      about:
        "They grow with every minute that the factory is open, until the last bike is finished.",
      reasons: ["rent", "wear of the machines", "insurance and office"],
      partOf: ({ reason }) => reason[0].toUpperCase() + reason.slice(1),
    },
    {
      name: "Late orders",
      about: `A bike loses ${each_day}% of its price for each working day late, ${at_most}% at most. A day that has begun counts whole. A bike that is never finished costs ${at_most}%.`,
      reasons: ["late"],
      partOf: (entry) => {
        const { of, deadline } = orderOf(entry);
        return `Order ${of + 1}, due ${dayName(factory, dayOf(deadline))}`;
      },
      counted: "bike",
    },
    {
      name: "Paint thrown away",
      about: `Each change of colour costs ${dollars(money.paint_for_a_colour_change)}.`,
      reasons: ["paint"],
      partOf: machineOf,
      counted: "change",
    },
    {
      name: "Repair parts",
      about: "The larger the breakdown, the dearer the parts.",
      reasons: ["repair parts"],
      partOf: machineOf,
      counted: "breakdown",
    },
    {
      name: "Energy",
      about: `A machine at work costs ${dollars(money.energy_for_a_machine_hour)} an hour, counted at the end of each job.`,
      reasons: ["energy"],
      // Of the job that ends at this minute. The next conversion can begin in the same one.
      partOf: ({ machine = 0, minute }) => areas[stepAt(factory, moves, machine, minute - 1)].step,
    },
    ...(conversions ? [converted] : []),
    ...(express_parts ? [express] : []),
    ...(mechanic_stays ? [stays] : []),
    ...(mechanic_called_in ? [calledIn] : []),
    ...(reputation ? [lost] : []),
    ...(factory.file ? [machinesBought, machinesSold] : []),
    ...(books.entries.some(({ reason }) => reason === "hiring") ? [hiring] : []),
    ...(books.entries.some(({ reason }) => reason === "leaving") ? [leaving] : []),
  ];
}

const largestFirst = (one: { cents: number }, other: { cents: number }) =>
  Math.abs(other.cents) - Math.abs(one.cents);

const count = (number: number, what: string) => `${number} ${what}${number === 1 ? "" : "s"}`;

/** "$1,234" or "−$1,234", rounded like in `bikefactory money`. */
export function inMoney({ currency }: Factory, cents: number, decimals = 0): string {
  const number = new Intl.NumberFormat("en-US", {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
    roundingMode: "halfEven",
  } as Intl.NumberFormatOptions).format(Math.abs(cents) / 100);
  return `${cents < 0 && /[1-9]/.test(number) ? "−" : ""}${currency}${number}`;
}

/** An amount that rises from its place in the factory. */
export type News = { key: string; of: string; cents: number };

/** What was earned or lost in the last minutes, at the machine where it happened. The money of the page
 * goes up or down by this much at that moment. */
export function newsOf(factory: Factory, moves: Moves, books: Books, minutes: number): News[] {
  return books.entries.flatMap(({ reason, minute, cents, order, machine }): News[] => {
    if (minute <= books.minute - minutes) return [];
    if (reason === "sale" && order !== undefined) {
      const materials = books.entries.filter(
        (entry) => entry.order === order && entry.reason === "materials",
      );
      const last = moves.orders[order].moves.findLast(({ what }) => what === "works");
      if (last?.what !== "works") return [];
      const of = factory.machines[last.machine].sign;
      return [{ key: `sale ${order}`, of, cents: cents + sum(materials) }];
    }
    const isShown = ["paint", "repair parts", "mechanic who stays"].includes(reason);
    if (!isShown || machine === undefined) return [];
    // An express part is ordered in the same minute, and a mechanic is called in then: one amount, or
    // they would cover each other.
    const help = books.entries.filter(
      (entry) =>
        reason === "repair parts" &&
        (entry.reason === "express part" || entry.reason === "mechanic called in") &&
        entry.machine === machine &&
        entry.minute === minute,
    );
    const of = factory.machines[machine].sign;
    return [{ key: `${reason} ${machine} ${minute}`, of, cents: cents + sum(help) }];
  });
}
