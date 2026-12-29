// Where a factory is kept: on this device, and as a file that can be sent to somebody.

import { PastOrders, pageNumbers } from "../../../rust/web/pkg/bikefactory_core.js";
import { type FactoryFile, mistakesOf } from "./file.ts";

const NAME = "my-factory";
const ORDERS = "my-orders";

/** `orders`: the text of the file with the past orders, if there is one. */
export function keep(file: FactoryFile, orders?: string): void {
  try {
    localStorage.setItem(NAME, JSON.stringify(file));
    if (orders === undefined) localStorage.removeItem(ORDERS);
    else localStorage.setItem(ORDERS, orders);
  } catch {
    // A browser may forbid it, or be full. The file on the disk still works.
  }
}

/** The last one on this device, also if it is not finished. */
export function kept(): FactoryFile | undefined {
  try {
    const file = JSON.parse(localStorage.getItem(NAME) ?? "");
    pageNumbers(file); // throws if this version of the page can't read it any more
    return file;
  } catch {
    return undefined;
  }
}

export function keptOrders(): string | undefined {
  try {
    return localStorage.getItem(ORDERS) ?? undefined;
  } catch {
    return undefined;
  }
}

/** What is in this table, or why it can't be played: a sentence for each line that makes no sense. */
export function readOrders(text: string, factory: FactoryFile): PastOrders | string[] {
  try {
    return new PastOrders(text, factory);
  } catch (error) {
    return (error as Error).message.split("\n");
  }
}

export function saveFile(name: string, text: string): void {
  const link = document.createElement("a");
  link.href = URL.createObjectURL(new Blob([text]));
  link.download = name;
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 60_000);
}

/** As a file says it: what it doesn't say itself is as in the files that `same_as` names. */
type Said = Record<string, unknown> & { same_as?: string | string[] };

/** All that this file means, put together as `read_factory_file` in src/bikefactory/factory.py does it:
 * each file counts once, after those that it builds on. */
async function whole(chosen: Said): Promise<FactoryFile> {
  // The factory files of data/, by name. Each comes when asked for. Only Vite knows `glob`, so it stands
  // here: the tests also load this module without Vite.
  const examples = import.meta.glob<Said>("../../../data/*factory*.json", { import: "default" });
  const counted = new Map<string, object>(); // in the order in which they count
  async function count(name: string, { same_as = [], ...own }: Said, above: string[]) {
    for (const other of [same_as].flat()) {
      if (above.includes(other)) throw new Error(`“${other}” builds on itself.`);
      if (counted.has(other)) continue;
      const load = examples[`../../../data/${other}`];
      if (!load) throw new Error(`It builds on “${other}”, which this page doesn't have.`);
      await count(other, await load(), [...above, other]);
    }
    counted.set(name, own);
  }
  await count("", chosen, []);
  return Object.assign({}, ...counted.values());
}

/** The factory in this file, or why it can't be one. The example files in data/ only say what is different:
 * they begin with "same_as". */
export async function readFile(chosen: File): Promise<FactoryFile | string[]> {
  let said: Said;
  try {
    said = JSON.parse(await chosen.text());
  } catch {
    return ["This is no factory: a file from “Save” ends with .json."];
  }
  let file: FactoryFile;
  try {
    file = said?.same_as ? await whole(said) : (said as unknown as FactoryFile);
  } catch (error) {
    return [(error as Error).message];
  }
  const mistakes = mistakesOf(file);
  if (mistakes.length > 0)
    return mistakes.map((it) => [it.place, it.sentence].filter(Boolean).join(": "));
  try {
    pageNumbers(file);
  } catch (error) {
    return [(error as Error).message];
  }
  return file;
}
