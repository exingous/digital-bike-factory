// What the page says about a training: in its panel (Train.tsx) and in the large view (Watch.tsx). Every
// sentence is made of measured numbers only, never of a guessed reason.

import { stillLearns, verdictOf } from "../../../rust/web/pkg/bikefactory_core.js";
import { amount } from "../learning.ts";
import { duration } from "../words.ts";
import type { Learned, Round, Test, Week, Who } from "./file.ts";
import { ROUNDS, roundsOf, type State } from "./trainer.ts";

export const AIM = { name: "profit", currency: "$" };
const FEW = 5; // the last rounds say how long the next ones take
const SAME = 0.01; // nearer than 1% is "about as much"

export const percent = (share: number): string => `${Math.round(100 * share)}%`;

/** What it has learned until this round. `start`: its first one, if `round` is a later one. */
export function learnedUntil(round: number, now: Round, start?: Round, expert?: Week): string {
  const when =
    round === 0
      ? "Before it has learned anything"
      : `After ${round} ${round === 1 ? "round" : "rounds"}`;
  const does = [];
  if (now.on_time !== undefined) does.push(`delivers ${percent(now.on_time)} on time`);
  if (now.colour_changes !== undefined && start?.colour_changes) {
    const more = now.colour_changes / start.colour_changes - 1;
    const than = start.numbers ? "at the start" : "after its first round";
    does.push(
      Math.abs(more) < 0.05
        ? `repaints about as often as ${than}`
        : `repaints ${percent(Math.abs(more))} ${more < 0 ? "less" : "more"} often than ${than}`,
    );
  }
  const gain = expert && now.profit - expert.profit;
  if (expert === undefined || gain === undefined) {
    const known = does.length ? `it ${does.join(" and ")}` : "";
    return `${when} ${known || `it earns ${amount(now.profit, AIM)} a week`}.`;
  }
  const isSame = Math.abs(gain) < SAME * Math.abs(expert.profit);
  const earns = isSame
    ? "earns about as much as the expert rule"
    : `earns ${gain < 0 ? "less" : "more"} than the expert rule`;
  if (does.length === 0) return `${when} it ${earns}.`;
  return `${when} it ${does.join(" and ")}, ${gain < 0 && !isSame ? "but" : "and"} it ${earns}.`;
}

/** How many weeks of orders it practises on in a round: for the network, two copies of itself play each
 * pair's weeks. */
export const weeksARound = ({ about }: Learned): number =>
  "candidates" in about
    ? Number(about.candidates) * Number(about.weeks_a_candidate)
    : 2 * Number(about.pairs) * Number(about.weeks_a_pair);

/** What the dots are. `now`: it is being played. */
export function whatIsTried(who: Who, of: number, round: number, now: boolean): string {
  const tries = now ? "tries" : "tried";
  const it =
    who === "neural network"
      ? `it ${tries} ${of} copies of itself, each changed a little`
      : `${of} rivals ${now ? "play" : "played"}`;
  const when = now ? "Now" : `In round ${round}`;
  return `${when} ${it}. Each dot is one of them, and what it earned in a week.`;
}

/** Whether it is worth going on. */
export function outlook(profits: number[]): string {
  const learns = stillLearns(profits);
  if (learns === undefined) return "It is too early to say how good it gets.";
  if (learns) return "It still gets better, so it is worth going on.";
  return "The last 30 rounds have brought less than 1% more. You can stop here.";
}

/** What came out on weeks that nobody has used before. */
export function verdict({ more, margin }: Test, who: Who, isElsewhere: boolean): string {
  const where = isElsewhere
    ? "In your changed factory"
    : "In a test on 300 weeks that it had never seen";
  const gap = `${amount(Math.abs(more), AIM)} (± ${amount(margin, AIM)})`;
  const said = verdictOf(more, margin); // "better", "worse" or "tie"
  if (said === "better") {
    const saying = `${where}, the ${who} earns ${gap} a week more than the expert rule.`;
    return isElsewhere ? `${saying} It needs no new training.` : saying;
  }
  const saying =
    said === "worse"
      ? `${where}, the ${who} earns ${gap} a week less than the expert rule.`
      : `${where}, the ${who} and the expert rule earn the same: the difference of ${gap} a week can be luck.`;
  return isElsewhere ? `${saying} A new training is worth it.` : saying;
}

/** How far the training is, in a few words. */
export function inShort({ training, doing, part }: State): string {
  if (training === undefined) return "";
  const { learned } = training;
  const rounds = roundsOf(learned);
  if (doing === "in a test") return `In a test, after ${rounds} of ${ROUNDS} rounds`;
  if (doing === "nothing")
    return rounds < ROUNDS
      ? `Stopped after ${rounds} of ${ROUNDS} rounds`
      : `All ${ROUNDS} rounds are over`;
  const now = `Round ${rounds + 1} of ${ROUNDS}`;
  if (doing === "on a break") return `${now}, on a break`;
  const last = learned.generations.slice(-FEW);
  if (last.length === 0) return now;
  const each = last.reduce((sum, { seconds }) => sum + seconds, 0) / last.length;
  const left = Math.ceil((each * (ROUNDS - rounds - part)) / 60);
  return `${now}, about ${duration(left)} left`;
}

export const sentence = (text: string, end = ".") =>
  `${text[0].toUpperCase()}${text.slice(1)}${end}`;
