// How the page says numbers and results.

import { type Aim, amount } from "../learning.ts";
import type { State, Training } from "./room.ts";

export const count = (number: number, what: string) =>
  `${number.toLocaleString("en")} ${what}${number === 1 ? "" : "s"}`;

export function duration(seconds: number): string {
  if (seconds < 59.5) return `${Math.round(seconds)} s`;
  const minutes = Math.round(seconds / 60);
  if (minutes < 60) return `${minutes} min`;
  const rest = minutes % 60;
  return `${Math.floor(minutes / 60)} h${rest ? ` ${rest} min` : ""}`;
}

/** Against the others, on the same weeks. */
export function against(training: Training, { aim, others }: State): string {
  if (!training.same_factory)
    return "It learned in another factory, or the factory or the program has changed since, so there is nothing to compare it with.";
  if (!training.same_weeks)
    return "It played weeks that were made up in another way than today's, so there is nothing to compare it with.";
  if (!others) return "The others are still playing the same weeks.";
  const sayings = others.map(({ name, value }) => {
    const ahead = training.result - value;
    const gap = amount(Math.abs(ahead), aim);
    if (gap === amount(0, aim)) return `level with the ${name}`;
    return `${gap} ${ahead > 0 ? "ahead of" : "behind"} the ${name}`;
  });
  const text = sayings.join(", ");
  const strangers = others.some(({ suits }) => !suits)
    ? " They were not made for today's factory, so they may play badly here."
    : "";
  return `${text[0].toUpperCase()}${text.slice(1)}.${strangers}`;
}

// More profit a week in the last 20 generations. In the training of the published network, as long as
// they brought $2,000 it was $1,640 to $12,850 from its end. With $400 to $2,000 up to $1,530 were still
// to come, and with less at most $530.
const FAST = 2000;
const SLOWLY = 400;

/** What the last generations brought, and if it is worth going on. */
export function lately({ lately, learned, best }: Training, aim: Aim): string {
  if (!lately) return `${count(learned, "generation")} so far: too early to say where it will end.`;
  const { generations, seconds, gain } = lately;
  const last = `The last ${generations} generations took ${duration(seconds)}`;
  const brought =
    gain === 0
      ? `${last} and brought nothing: generation ${best} is still the best.`
      : `${last} and brought ${amount(gain, aim)} more a week.`;
  if (gain >= FAST) return `${brought} It still learns fast.`;
  if (gain >= SLOWLY) return `${brought} It still learns, but slowly.`;
  return `${brought} More of the same will hardly help.`;
}
