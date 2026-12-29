// What the panel of a person says. The numbers, and the words about what it costs without them, are
// those of `bikefactory without` (src/bikefactory/absence.py). They are about steps that few people
// know, never about how good somebody is (D-064). No React here.

import { BRAINS } from "../brains.ts";
import { inMoney } from "../money.ts";
import type { Factory, Method } from "../simulator.ts";
import { capital, count, joined } from "../words.ts";
import type { Answer, Cost, News, Skills } from "./absence.ts";

const MANY = 6; // others who can take over: more names say no more than how many

/** Who else of the shift can do it. */
export function others(names: string[]): string {
  if (names.length === 0) return "nobody else";
  if (names.length > MANY) return `${names.length} others can too`;
  return `${names.length === 1 ? "only " : ""}${joined(names)} can too`;
}

export function fewKnow({ shift, few_know }: Skills): string {
  const of = `the ${shift.toLowerCase()} shift`;
  if (few_know.length === 0) return `At least three people of ${of} know each step.`;
  const steps = few_know.map(({ step, people }) => `${step} (${joined(people) || "nobody"})`);
  return `Steps that only one or two people of ${of} know: ${steps.join(", ")}.`;
}

const money = (factory: Factory, dollars: number) => inMoney(factory, 100 * dollars);
const withMargin = (factory: Factory, { average, margin }: Cost) =>
  `${money(factory, average ?? 0)} ± ${margin.toLocaleString("en-US")}`;
const inTenths = (number: number | null) => (number ?? 0).toFixed(1);

export function costsOf(factory: Factory, name: string, { days, costs }: Answer): string {
  const { money: dollars, late_orders: late, work_days: longer } = costs;
  const what =
    dollars.average === null
      ? `nothing that one can measure: ${money(factory, dollars.at_most)} at most`
      : withMargin(factory, dollars);
  const first =
    days === null
      ? `Each week without ${name} costs ${what}.`
      : `If ${name} is ill for a week, that costs ${what}.`;
  let tooLate = "no more orders are late";
  if (late.average !== null) {
    tooLate = `${inTenths(late.average)} ± ${inTenths(late.margin)} more orders are late`;
  } else if (late.at_most > 0) {
    tooLate = `at most ${inTenths(late.at_most)} more orders are late`;
  }
  if (longer.average === null) return `${first} ${capital(tooLate)}.`;
  const orders = days === null ? "The orders of a week" : "The same orders";
  const much = `${inTenths(longer.average)} ± ${inTenths(longer.margin)}`;
  return `${first} ${orders} take ${much} working days longer, and ${tooLate}.`;
}

export function lessonOf(factory: Factory, skills: Skills, answer: Answer): string {
  const { name, is_mechanic } = skills;
  const { days, lessons_needed, lessons_tried, best_lesson } = answer;
  if (is_mechanic) return "No lesson helps: nobody learns to repair machines here.";
  if (lessons_tried === 0) {
    return `No lesson is needed for this: others know what ${name} does, or nobody could learn it.`;
  }
  if (best_lesson === undefined) {
    return `None of the ${count(lessons_tried, "lesson")} that were tried would help.`;
  }
  const { learner, step, saves } = best_lesson;
  const what = `What helps most: teach ${learner} the step ${step} first, in about ${lessons_needed} jobs together.`;
  if (saves.money.average === null) {
    return `${what} What that saves isn’t clear: ${money(factory, saves.money.at_most)} at most.`;
  }
  const aWeek = days === null ? " each week" : "";
  return `${what} That saves ${withMargin(factory, saves.money)} of it${aWeek}.`;
}

/** What is played now, and how far that is. */
export function playingNow(name: string, { answer, round, played, games }: News): string {
  const what =
    round === 1
      ? `It plays the same weeks with ${name} and without`
      : round === 2
        ? `It tries ${count(answer?.lessons_tried ?? 0, "lesson")}, to find the one that helps most`
        : "It checks on other weeks how much that lesson helps";
  return `${what}: ${played} of ${games} runs played.`;
}

export function howSure({ name }: Method, person: string, { runs, lessons_tried }: Answer): string {
  const sure =
    `The same ${runs} made-up runs of three weeks of orders were played with ${person} and without, ` +
    `run by ${BRAINS[name].inTitle}. The wage counts as paid in both, because whoever comes instead ` +
    "is paid too. Over endlessly many runs it would be within the number after ±, 95 times out of 100.";
  if (lessons_tried === 0) return sure;
  return `${sure} Whoever has just learned a step does it slowly: that is how it was played. Somebody else of the shift could learn it nearly as well.`;
}
