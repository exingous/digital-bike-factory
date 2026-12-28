import { useEffect, useRef } from "react";
import { emptyHall, type FactoryFile, signAt } from "./file.ts";

/** The first question: with what does my factory begin? */
export function Start(props: {
  today: FactoryFile;
  refused?: string[]; // why the last file was not opened
  onBegin: (file: FactoryFile) => void;
  onOpen: (file: File) => void;
  onClose: () => void;
}) {
  const { today, refused, onBegin, onOpen, onClose } = props;
  const dialog = useRef<HTMLDialogElement>(null);
  const file = useRef<HTMLInputElement>(null);
  useEffect(() => dialog.current?.showModal(), []);
  const people = Object.keys(today.workers).length;
  const choices = [
    {
      ...{ name: "Today’s factory", file: today },
      about: `${today.machines.length} machines and ${people} people, ready to run`,
    },
    {
      ...{ name: "An empty hall", file: emptyHall(today) },
      about: "The same people. Every machine is yours to place",
    },
  ];
  return (
    <dialog ref={dialog} className="panel start" closedby="any" onClose={onClose}>
      <h2>What does your factory start with?</h2>
      <div className="starts">
        {choices.map(({ name, about, file }) => (
          <button key={name} type="button" onClick={() => onBegin(file)}>
            <SmallPlan {...{ file }} />
            <strong>{name}</strong>
            <span>{about}</span>
          </button>
        ))}
      </div>
      <p>
        <button type="button" className="ask" onClick={() => file.current?.click()}>
          Open a file that you saved
        </button>
        <input
          ref={file}
          type="file"
          accept=".json,application/json"
          hidden
          onChange={({ target }) => {
            const [chosen] = target.files ?? [];
            target.value = ""; // so that the same file can be chosen again
            if (chosen) onOpen(chosen);
          }}
        />
      </p>
      {refused && (
        <div role="alert">
          <strong>This file was not opened. Your factory is as it was.</strong>
          <ul>
            {refused.slice(0, 5).map((why) => (
              <li key={why}>{why}</li>
            ))}
          </ul>
          {refused.length > 5 && <p>And {refused.length - 5} more.</p>}
        </div>
      )}
    </dialog>
  );
}

/** The hall from above, a few pixels for each square. */
function SmallPlan({ file }: { file: FactoryFile }) {
  const rows = file.map.squares.map((row) => row.trim().split(/\s+/));
  return (
    <svg viewBox={`0 0 ${rows[0].length} ${rows.length}`} aria-hidden="true">
      {rows.flatMap((row, r) =>
        row.map((_, c) => {
          const sign = signAt(file, [r, c]) ?? "#";
          const kind = /^[A-Z]\d/.test(sign) ? "machine" : /^[a-z]$/.test(sign) ? "area" : sign;
          if (kind !== "machine" && kind !== "area" && kind !== "#") return null;
          const size = kind === "#" ? 1 : 0.8;
          return (
            <rect
              // biome-ignore lint/suspicious/noArrayIndexKey: a square is its place
              key={`${r} ${c}`}
              className={kind === "#" ? "wall" : kind}
              {...{ x: c + (1 - size) / 2, y: r + (1 - size) / 2, width: size, height: size }}
            />
          );
        }),
      )}
    </svg>
  );
}
