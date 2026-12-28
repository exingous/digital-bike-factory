// Which model each machine has. Those of large machines are in large.ts, which only comes for a factory
// that has some.

import { looksLike, type Machine } from "../day.ts";
import type { Factory } from "../simulator.ts";
import { sizeIn } from "../stands.ts";
import { largeOf } from "../why.ts";
import type * as Large from "./large.ts";
import { MACHINES, type MachineModel, plainBench } from "./machines.ts";

export type LargeModels = Pick<typeof Large, "LARGE" | "IN_LARGE_HALL">;

/** `size`: of the whole model. An ordinary machine doesn't fill a large square. */
export type Kind = { name: string; model: MachineModel; size: number };

export class Models {
  /** Of people, bikes and ordinary machines in this hall. */
  readonly size: number;
  private readonly factory: Factory;
  private readonly known: Map<string, Kind>;
  private readonly large?: LargeModels;

  /** `known`: those that were made for the hall before this one. */
  constructor(factory: Factory, known: Map<string, Kind>, large?: LargeModels) {
    this.factory = factory;
    this.known = known;
    this.large = large;
    this.size = sizeIn(factory);
  }

  /** What the machine with this number looks like now: it can be converted. */
  of(number: number, machine: Machine): Kind {
    const isLarge = largeOf(this.factory, number) !== undefined;
    const { step } = this.factory.areas[looksLike(machine)];
    const name = `${isLarge ? "large " : ""}${step} ${this.size}`;
    let kind = this.known.get(name);
    if (kind === undefined) {
      const own = isLarge ? this.large?.LARGE[step] : undefined;
      const filling = this.size < 1 ? (own ?? this.large?.IN_LARGE_HALL[step]) : own;
      const model = (filling ?? MACHINES[step] ?? plainBench)();
      kind = { name, model, size: filling ? 1 : this.size };
      this.known.set(name, kind);
    }
    return kind;
  }
}
