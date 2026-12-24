// Who can run the factory, in words. Their names are those of methods.json.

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

/** The result is always shown next to a strong one, never only next to a weak one (D-043). */
export const rivalOf = (name: string) => (name === "expert" ? "network" : "expert");
