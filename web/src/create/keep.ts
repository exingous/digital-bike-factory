// Where a factory is kept: on this device, and as a file that can be sent to somebody.

import { pageNumbers } from "../../../rust/web/pkg/bikefactory_core.js";
import { type FactoryFile, mistakesOf } from "./file.ts";

const NAME = "my-factory";

export function keep(file: FactoryFile): void {
  try {
    localStorage.setItem(NAME, JSON.stringify(file));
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

export function saveFile(file: FactoryFile): void {
  const link = document.createElement("a");
  link.href = URL.createObjectURL(new Blob([JSON.stringify(file, null, 2)]));
  link.download = "my-factory.json";
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 60_000);
}

/** The factory in this file, or why it can't be one. */
export async function readFile(chosen: File): Promise<FactoryFile | string[]> {
  let file: FactoryFile;
  try {
    file = JSON.parse(await chosen.text());
  } catch {
    return ["This is no factory: a file from “Save” ends with .json."];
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
