// In the panel of a machine: break it from this minute on.

import { useEffect, useState } from "react";
import type { FactoryFile } from "../create/file.ts";
import type { Floor } from "../day.ts";
import type { Factory } from "../simulator.ts";
import { breakdown, type Change, nextMinute, sizesOf } from "./changes.ts";
import "./break.css";

const BROKEN = ["waits for part", "waits for mechanic", "in repair"];

export function BreakIt(props: {
  factory: Factory;
  floor: Floor;
  machine: number; // its place in the list
  days: number;
  read: () => Promise<FactoryFile>; // the whole factory file, which has the names for Rust
  isPlaying: boolean; // the week is being played with the newest changes
  onBreak: (change: Change, file: FactoryFile) => void;
}) {
  const { factory, floor, machine, days, read, isPlaying, onBreak } = props;
  const { state } = floor.machines[machine];
  const [file, setFile] = useState<FactoryFile>();
  useEffect(() => {
    // Without it nothing can be broken, and the rest of the panel is there.
    read().then(setFile, (error) => console.error(error));
  }, [read]);
  // Bought ones come later, and the file of the factory has no name for them.
  const id = file?.machines[machine]?.id;
  if (file === undefined || id === undefined || state === "away") return null;
  const minute = nextMinute(factory, floor.minute, days);
  if (BROKEN.includes(state) || minute === undefined) return null;
  return (
    <fieldset className="break" disabled={isPlaying}>
      <legend>Break it now</legend>
      {sizesOf(file).map(({ name, takes }) => (
        <button
          key={name}
          type="button"
          onClick={() => onBreak(breakdown(factory, { machine, id }, name, minute), file)}
        >
          <strong>{name}</strong>
          <span>{takes}</span>
        </button>
      ))}
    </fieldset>
  );
}
