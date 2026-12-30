// The two factories of the website (D-062): a small one, and a mega factory. The file and the models of the
// second one only come for those who open it.

import baseData from "../../data/factory.json?url";
import megaData from "../../data/mega-factory.json?url";
import type { FactoryFile } from "./create/file.ts";
import smallFile from "./files/factory.json?url";
import smallData from "./files/factory-file.json?url";
import megaFile from "./files/mega-factory.json?url";
import type { Factory, Method } from "./simulator.ts";
import { type Game, read, Weeks } from "./weeks.ts";

export type Size = "small" | "mega";
// `file`: what the page draws and plays. `data`: the whole factory file, for who asks what it means
// without a person. Like `same_as` in the mega file: a later file says only what differs. `first`: who
// runs it at first. No network has learned in the mega factory yet.
export const SIZES: { size: Size; inTitle: string; file: string; data: string[]; first: string }[] =
  [
    {
      size: "small",
      inTitle: "small bike factory",
      file: smallFile,
      data: [smallData],
      first: "network",
    },
    {
      size: "mega",
      inTitle: "mega bike factory",
      file: megaFile,
      data: [baseData, megaData],
      first: "expert",
    },
  ];
export const about = (size: Size) => SIZES.find((one) => one.size === size) ?? SIZES[0];

/** While its weeks are played: that takes a few seconds in the mega factory. */
export const STARTS = "It is starting: your browser plays its weeks before you see them.";

export type Shown = {
  size: Size;
  factory: Factory;
  methods: Method[];
  weeks: Weeks;
  first: Game;
  file: () => Promise<FactoryFile>; // the whole factory file
};

export const readFactory = (size: Size) => read<Factory>(about(size).file);

async function readWhole(size: Size): Promise<FactoryFile> {
  const files = await Promise.all(about(size).data.map((one) => read<FactoryFile>(one)));
  return Object.assign({}, ...files);
}

/** Plays this week there. No answer if it is no longer wanted. `all`: who can run the small one. */
export async function open(
  size: Size,
  factory: Factory,
  all: Method[],
  choice: { week: number; who?: string | null },
  isWanted = () => true,
): Promise<Shown | undefined> {
  // A network or a genetic algorithm only knows the factory that it learned in (D-060). And the expert rule was
  // tuned for the small one: any other gets it as published.
  const methods =
    size === "small"
      ? all.map(({ inSmall, ...method }) => ({ ...method, ...inSmall }))
      : all.filter(({ name }) => name === "expert");
  const weeks = new Weeks(factory, methods);
  const who = methods.find(({ name }) => name === choice.who)?.name ?? about(size).first;
  const first = await weeks.play({ week: weeks.first(choice.week), who }, isWanted);
  return first && { size, factory, methods, weeks, first, file: () => readWhole(size) };
}
