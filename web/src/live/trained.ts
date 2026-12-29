// Who can run a factory of one's own. A network or a genetic algorithm only knows the factory that it learned
// in (D-056): none of those of the website runs this one. No React here.

import { bestGeneration } from "../../../rust/web/pkg/bikefactory_core.js";
import type { FactoryFile } from "../create/file.ts";
import type { Method } from "../simulator.ts";
import { kept, type Learner, type Who, whoLearns, whyNot } from "../train/file.ts";

export const nameOf = (who: Who) => (who === "neural network" ? "network" : "genetic");

/** As one of those who can run a factory, like in methods.json. */
const methodOf = (who: Who, rule: Learner["rule"]): Method => ({
  name: nameOf(who),
  title: who === "neural network" ? "Neural network" : "Genetic algorithm",
  rule,
  cant: "", // it takes all choices itself (D-052)
});

/** The first one runs it: the chosen round of a training, then what is kept on this device for exactly this
 * factory, the last one first, each as after its best round. The expert rule comes last. Each name once.
 * `all`: those of the website. */
export async function whoCanRun(
  file: FactoryFile,
  all: Method[],
  learner?: Learner,
): Promise<Method[]> {
  const chosen = learner ? [methodOf(learner.who, learner.rule)] : [];
  const trained = await trainedFor(file);
  return [
    ...chosen,
    ...trained.filter(({ name }) => name !== chosen[0]?.name),
    ...all.filter(({ name }) => name === "expert"),
  ];
}

async function trainedFor(file: FactoryFile): Promise<Method[]> {
  const fit = (await kept()).filter(({ learned }) => whyNot(file, learned) === undefined);
  return fit.flatMap(({ learned }) => {
    const who = whoLearns(learned);
    const best = bestGeneration(learned.generations.map(({ profit }) => profit));
    // A network begins with a generation that has learned nothing: alone it can't run a factory.
    if (best === undefined || learned.generations.length <= Number(who === "neural network")) {
      return [];
    }
    const { numbers = [], weights } = learned.generations[best];
    return methodOf(who, weights ?? { numbers });
  });
}
