// Who can run the factory, in words. Their names are those of methods.json.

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

/** Instead of `about`, for the network at a moment of its learning. */
export function aboutThen({ learning, generation }: Moment): string {
  if (generation === learning.published) return BRAINS.network.about;
  if (generation === 0) return "It has learned nothing yet: pure luck.";
  return `As it was after ${generation} of its ${learning.published} generations.`;
}

/** The result is always shown next to a strong one, never only next to a weak one (D-043). */
export const rivalOf = (name: string) => (name === "expert" ? "network" : "expert");
