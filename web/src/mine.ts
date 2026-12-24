// Networks from the training room, for the menu of this computer: src/bikefactory/my_networks.py puts
// their files there. Git ignores the folder, so the public website has none.

import { BRAINS } from "./brains.ts";
import type { Method } from "./simulator.ts";

const MINE = import.meta.glob<Method & { generation: number }>("./my-networks/**/*.json", {
  import: "default",
  eager: true,
});

export function addMine(methods: Method[]): void {
  for (const mine of Object.values(MINE)) {
    methods.push(mine);
    BRAINS[mine.name] = {
      inTitle: `your network “${mine.title}”`,
      about: `Generation ${mine.generation} of a training on this computer.`,
    };
  }
}
