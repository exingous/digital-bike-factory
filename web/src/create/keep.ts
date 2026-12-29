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

/** The factory in this file, or why it can't be one. The example files in data/ only say what is different
 * from `today`: they begin with "same_as". */
export async function readFile(chosen: File, today: FactoryFile): Promise<FactoryFile | string[]> {
  let file: FactoryFile & { same_as?: string };
  try {
    file = JSON.parse(await chosen.text());
  } catch {
    return ["This is no factory: a file from “Save” ends with .json."];
  }
  if (file?.same_as === "factory.json") {
    const { same_as, ...others } = file;
    file = { ...today, ...others };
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
