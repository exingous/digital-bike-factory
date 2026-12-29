import { useEffect, useState } from "react";
import type { FactoryFile } from "../create/file.ts";

/** The whole factory file, which has the names that Rust reads in a sentence. None until it is here, or
 * if it can't be loaded: then nothing can be changed, and the rest of the panel is there. */
export function useFile(read: () => Promise<FactoryFile>): FactoryFile | undefined {
  const [file, setFile] = useState<FactoryFile>();
  useEffect(() => {
    read().then(setFile, (error) => console.error(error));
  }, [read]);
  return file;
}
