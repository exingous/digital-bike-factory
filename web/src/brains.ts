// Who can run the factory, in words. Their names are those of methods.json.

import type { Method } from "./simulator.ts";
import type { Moment } from "./weeks.ts";

export const BRAINS: Record<string, { inTitle: string; about: string }> = {
  network: {
    inTitle: "a neural network",
    about: "It learned from nothing, only by playing.",
  },
  genetic: {
    inTitle: "a genetic algorithm",
    about: "It tried many ways to weigh a job, and kept the best.",
  },
  expert: {
    inTitle: "the expert rule",
    about: "A rule from research, tuned for this factory. It is hard to beat.",
  },
  "closest-deadline": {
    inTitle: "“closest deadline first”",
    about: "A simple rule, and an easy opponent: the bike that is due first goes first.",
  },
  "oldest-first": {
    inTitle: "“oldest first”",
    about: "A simple rule, and an easy opponent: the bike that came first goes first.",
  },
  "quickest-first": {
    inTitle: "“quickest first”",
    about:
      "A simple rule, and an easy opponent: the bike whose next step is the shortest goes first.",
  },
};

/** Who runs the factory, in a sentence, and honestly: some have never met orders like these. */
export function aboutNow({ name, otherOrders }: Method, moment?: Moment): string {
  const about = moment ? aboutThen(moment) : BRAINS[name].about;
  return otherOrders ? `${about} It learned with other orders than these.` : about;
}

/** Instead of `about`, for the network at a moment of its learning. */
function aboutThen({ learning, generation }: Moment): string {
  if (generation === learning.published) return BRAINS.network.about;
  if (generation === 0) return UNTRAINED;
  return `As it was after ${generation} of its ${learning.published} generations.`;
}
export const UNTRAINED = "It knows nothing yet: whatever it chooses is pure luck.";

/** The result is always shown next to a strong one, never only next to a weak one (D-043). Beside the expert
 * rule stands the network, or in one's own factory whoever else has learned it. `all`: who can run it. */
export function rivalOf(name: string, all: string[]): string {
  if (name !== "expert") return "expert";
  return all.includes("network") ? "network" : (all.find((one) => one !== "expert") ?? name);
}
