// How the page says numbers and results.

import type { Aim, State, Training } from "./room.ts";

export const amount = (value: number, aim: Aim) =>
  value.toLocaleString("en", {
    minimumFractionDigits: aim.decimals,
    maximumFractionDigits: aim.decimals,
  });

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
    return "It learned in another factory, or before the program changed, so there is nothing to compare it with.";
  if (!others) return "The others are still playing the same weeks.";
  const sayings = others.map(({ name, value }, place) => {
    const ahead = training.result - value;
    const gap = amount(Math.abs(ahead), aim);
    if (gap === amount(0, aim)) return `level with the ${name}`;
    return `${gap}${place ? "" : ` ${aim.unit}`} ${ahead > 0 ? "ahead of" : "behind"} the ${name}`;
  });
  const text = sayings.join(", ");
  const strangers = others.some(({ suits }) => !suits)
    ? " They were made for another factory, so they may play badly here."
    : "";
  return `${text[0].toUpperCase()}${text.slice(1)}.${strangers}`;
}

/** What the last generations brought, and if it is worth going on. `share`: of all it ever learned.
 * In the 5 big trainings of 150 generations, as long as this said "fast" 0.4 to 9 points were still to
 * come, with "slowly" up to 1.2, and with "hardly" at most 0.5. */
export function lately({ lately, learned, best, from_nothing }: Training, aim: Aim): string {
  if (!lately) return `${count(learned, "generation")} so far: too early to say where it will end.`;
  const { generations, seconds, gain, share } = lately;
  const last = `The last ${generations} generations took ${duration(seconds)}`;
  const brought =
    gain === 0
      ? `${last} and brought nothing: generation ${best} is still the best.`
      : Number(gain.toFixed(aim.decimals)) === 0
        ? `${last} and brought almost nothing.`
        : `${last} and brought ${amount(gain, aim)} ${aim.unit}.`;
  if (!from_nothing) return brought; // it could already play, so there is no share to judge by
  if (share >= 0.02) return `${brought} It still learns fast.`;
  if (share >= 0.005) return `${brought} It still learns, but slowly.`;
  return `${brought} More of the same will hardly help.`;
}
