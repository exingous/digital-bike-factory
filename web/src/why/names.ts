// The facts that the network reads about a job, in fewer words than in rust/src/facts.rs: they have to
// fit beside a drawing. A fact that is not here keeps its own name.

export const FACTS: Record<string, string> = {
  "time to spare after work and ways": "time to spare",
  "time to spare, compared with the work left": "time to spare for its work",
  "too late already": "already too late",
  "time past the deadline": "how late it is",
  "work left": "work left on the bike",
  "length of this job": "how long this job takes",
  "half done, its machine broke": "half done: machine broke",
  "points won per minute, more if pressing": "what it earns a minute",
  "speed at this step": "the worker’s speed here",
  "slower than the best free worker": "slower than the best one free",
  "number of steps the worker knows": "steps the worker knows",
  "work waiting at the worker's other steps": "other work waiting for them",
  "colour change needed": "paint has to be changed",
  "bikes waiting for the new colour": "bikes waiting for its colour",
  "bikes waiting for the colour that is lost": "bikes waiting for the old colour",
  "machines already in the new colour": "machines with its colour",
  "share of its colour among the other bikes on their way to Paint":
    "same colour on the way to paint",
  "pressing work at this step": "urgent work at this step",
  "free workers at this step": "free workers for this step",
  "free machines at this step": "free machines for this step",
  "share of broken machines at the next step, less if nearly repaired": "broken machines next",
  "work waiting at the next step": "work waiting at the next step",
  "share of free places before the next step": "room before the next step",
  "no free place before the next step": "no room before the next step",
  "blocked machines that wait for the place of this bike": "machines it would unblock",
  "share of places taken before this step": "how full this step is",
  "all the work in the factory": "all work here, same for every job",
  "late bikes in the factory": "late bikes, same for every job",
  "bikes that can be on the machine together": "bikes done together",
  "share of the machine that they fill": "how full the machine gets",
  "people that the job needs": "people it needs",
  "steps of the bike that the job does": "steps done in one go",
  "how long the paint of its colour lasts": "how long its paint lasts",
  "how long that lasts after the bikes on their way to Paint": "paint left for later bikes",
  "how long the scarcest material that it still needs lasts, after the bikes on the floor":
    "how long rare material lasts",
  "too little of something is left for this bike": "material is missing",
  "days until enough of it is there": "days until material comes",
};

/** The groups of the facts, in the order of the drawing. */
export const GROUPS: [group: string, words: string][] = [
  ["bike", "The bike"],
  ["worker", "The worker"],
  ["colour", "The paint"],
  ["floor", "The factory"],
  ["material", "The material"],
  ["large machine", "The large machine"],
];
