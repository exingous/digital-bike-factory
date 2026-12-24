// The generations of a network, as both pages show them.

/** What the networks learn for. Only the program knows, so that it can change in one place. */
export type Aim = { name: string; unit: string; decimals: number };
/** Somebody else, on the same weeks. */
export type Other = { name: string; value: number };

export type Learned = {
  learned: number; // generations that are over
  values: number[]; // of the aim, after each generation; the first has learned nothing yet
  kept: number[] | null; // the generations that can still play; null: all of them
};

/** The generation that can still play and is nearest to this one. */
export function nearest({ kept, learned }: Learned, generation: number): number {
  const wanted = Math.min(Math.max(generation, 0), learned);
  const far = (one: number) => Math.abs(one - wanted);
  return kept?.reduce((near, one) => (far(one) < far(near) ? one : near)) ?? wanted;
}

export const amount = (value: number, aim: Aim) =>
  value.toLocaleString("en", {
    minimumFractionDigits: aim.decimals,
    maximumFractionDigits: aim.decimals,
  });
