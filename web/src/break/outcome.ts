// What the changes did to the week: the same week played with and without them, by each who runs it.

import { inMoney } from "../money.ts";
import type { Factory } from "../simulator.ts";
import type { Game } from "../weeks.ts";

export type Outcome = {
  name: string; // "the expert rule"
  money: [without: number, with_: number]; // cents, whole dollars
  lateBikes: [without: number, with_: number];
};

const NAMES: Record<string, string> = {
  network: "the neural network",
  expert: "the expert rule",
  "genetic-algorithm": "the genetic algorithm",
};

/** None until the week is played with the changes and without them. */
export function outcomesOf({ who, rival, plain }: Game): Outcome[] {
  if (plain === undefined) return [];
  const dollars = (profit: number) => Math.round(profit) * 100;
  return [who, ...(rival ? [rival] : [])].map((played, n) => ({
    name: NAMES[played.method.name] ?? played.method.title,
    money: [dollars(plain[n].end.profit), dollars(played.end.profit)],
    lateBikes: [plain[n].end.lateBikes, played.end.lateBikes],
  }));
}

/** "Over all these weeks the neural network loses $1,240 by it, the expert rule $2,310." */
export function inOneSentence(factory: Factory, outcomes: Outcome[]): string {
  let before = "";
  const parts = outcomes.map(({ name, money: [without, with_] }) => {
    const more = with_ - without;
    const verb = more < 0 ? "loses" : "gains";
    const amount = more === 0 ? "nothing" : inMoney(factory, Math.abs(more));
    // The second time what was said already is left out.
    const first = before === "" ? " by it" : "";
    const part = verb === before ? `${name} ${amount}` : `${name} ${verb} ${amount}${first}`;
    before = verb;
    return part;
  });
  return `Over all these weeks ${parts.join(", ")}.`;
}
