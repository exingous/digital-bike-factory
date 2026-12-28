// "Create my factory" (D-056, step 1): the machines in the hall, who can do what, and the orders. What
// can't work is said beside it, by the same Rust code that would refuse the file.

import { useEffect, useMemo, useRef, useState } from "react";
import type { Watch } from "../App.tsx";
import type { View } from "../hall/view.ts";
import { CameraButtons } from "../Page.tsx";
import { PANEL_WIDTH } from "../SidePanel.tsx";
import type { Edges } from "../Stage.tsx";
import type { Factory, Square } from "../simulator.ts";
import { type Coming, useHall } from "../useHall.tsx";
import {
  addMachine,
  type FactoryFile,
  factoryOf,
  machineAt,
  mistakesOf,
  move,
  planOf,
  signAt,
  takeAway,
  unreachable,
  withPlan,
} from "./file.ts";
import { keep, kept, keptOrders, readFile, readOrders, saveFile } from "./keep.ts";
import { Orders } from "./Orders.tsx";
import { nameOf, Plan } from "./Plan.tsx";
import { Start } from "./Start.tsx";
import { Table } from "./Table.tsx";
import "./create.css";

const EDGES: Edges = { top: 96, bottom: 96 };

const FEW = 3; // more signs with words would lie on each other

/** `orders`: the text of a file with past orders. Without it they are made up. */
type Made = { file: FactoryFile; orders?: string };

export function Create(props: {
  hall?: Coming;
  today: FactoryFile;
  onWatch: Watch;
  onBack: () => void;
}) {
  const { today, onWatch, onBack } = props;
  const [made, setMade] = useState<Made>(() => ({ file: kept() ?? today, orders: keptOrders() }));
  const [before, setBefore] = useState<Made[]>([]);
  const { file, orders } = made;
  const [dragged, setDragged] = useState<FactoryFile>(); // while somebody holds a machine
  const [picked, setPicked] = useState<Square>();
  const [isMoving, setMoving] = useState(false); // the next click is where the picked one goes
  const [isStarting, setStarting] = useState(() => kept() === undefined);
  const [refused, setRefused] = useState<string[]>();
  const [playing, setPlaying] = useState<Factory>(); // it is played before one can watch it
  const [isBroken, setBroken] = useState(false); // that went wrong
  const { hall, lose, note } = useHall(props.hall);
  const view = useRef<View>(null);

  const shown = dragged ?? file;
  const past = useMemo(() => (orders ? readOrders(orders, file) : undefined), [orders, file]);
  const isRefused = Array.isArray(past); // the orders are of another factory
  const usable = Array.isArray(past) ? undefined : past;
  const factory = useMemo(() => factoryOf(shown, usable), [shown, usable]);
  const mistakes = useMemo(() => mistakesOf(shown), [shown]);
  const canPlay = mistakes.length === 0 && !isRefused;
  useEffect(() => {
    // Who only looked in has made nothing yet.
    if (file !== today || orders !== undefined || kept()) keep(file, orders);
  }, [file, orders, today]);

  const remember = (next: Made) => {
    if (next.file === file && next.orders === orders) return;
    setBefore([...before.slice(-99), made]);
    setMade(next);
  };
  const change = (next: FactoryFile, pick?: Square) => {
    remember({ file: next, orders });
    setPicked(pick);
    setMoving(false);
    setRefused(undefined);
  };
  const undo = () => {
    const last = before.at(-1);
    if (last === undefined) return;
    setBefore(before.slice(0, -1));
    setMade(last);
    setPicked(undefined);
    setMoving(false);
  };
  const begin = (next: FactoryFile) => {
    change(next);
    setStarting(false);
  };
  const open = async (chosen: File) => {
    const answer = await readFile(chosen);
    if (Array.isArray(answer)) setRefused(answer);
    else begin(answer);
  };
  const isFree = (square: Square) => signAt(file, square) === ".";
  const pick = (square?: Square) => {
    if (isMoving && picked && square) {
      if (isFree(square)) change(move(file, picked, square), square);
      return;
    }
    setMoving(false);
    setPicked(square);
  };
  const drag = (from: Square, to: Square, isLetGo: boolean) => {
    const next = isFree(to) ? move(file, from, to) : undefined;
    setPicked(undefined);
    setDragged(isLetGo ? undefined : (next ?? dragged));
    // Let go over something else: it stays on the last free square that it was over.
    if (isLetGo && (next ?? dragged)) change(next ?? dragged ?? file, next ? to : undefined);
  };
  // Whatever is changed meanwhile, or closed: then nobody wants to watch it any more.
  const isPlaying = playing === factory;
  const wanted = useRef<Factory>(undefined);
  useEffect(() => {
    wanted.current = isPlaying ? factory : undefined;
    return () => {
      wanted.current = undefined;
    };
  }, [isPlaying, factory]);
  const watch = async () => {
    setPlaying(isPlaying ? undefined : factory);
    setBroken(false);
    if (isPlaying) return;
    try {
      const planned = withPlan(factory, file, planOf(file, usable));
      await onWatch(planned, usable, () => wanted.current === factory);
    } catch (error) {
      console.error(error);
      setPlaying(undefined);
      setBroken(true);
    }
  };

  useEffect(() => {
    const press = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        setPicked(undefined);
        setMoving(false);
      }
    };
    document.addEventListener("keydown", press);
    return () => document.removeEventListener("keydown", press);
  }, []);

  const cutOff = mistakes.flatMap((mistake) => unreachable(mistake) ?? []);
  const sayIt = cutOff.length > FEW ? "!" : "No way to it";
  const people = factory.numbers.workers.length;
  return (
    <main className={`create ${hall === undefined ? "flat" : "in-3d"} has-panel`}>
      <header>
        <div>
          <h1>My bike factory</h1>
          <p>
            {count(factory.machines.length, "machine", "machines")},{" "}
            {count(people, "person", "people")}, {count(factory.bikesPerDay, "bike", "bikes")} a
            day.
          </p>
        </div>
      </header>
      {note}
      {hall === null ? (
        <div className="stage" />
      ) : (
        <Plan
          {...{ factory, picked, hall, view }}
          marks={cutOff.map((sign) => ({ sign, text: sayIt }))}
          covered={PANEL_WIDTH + 90} // the whole hall has to be seen
          edges={EDGES}
          onPick={pick}
          onDrag={drag}
          onLost={lose}
        >
          {picked && (
            <Above
              name={isMoving ? "Click on a free square" : nameOf(factory, picked)}
              steps={isFree(picked) ? file.steps : []}
              onAdd={(step) => change(addMachine(file, step, picked), picked)}
              onMove={isMoving || isFree(picked) ? undefined : () => setMoving(true)}
              onTakeAway={
                isMoving || !machineAt(file, picked)
                  ? undefined
                  : () => change(takeAway(file, picked))
              }
            />
          )}
        </Plan>
      )}
      <aside
        className="side panel"
        style={{ "--width": `${PANEL_WIDTH}px` } as React.CSSProperties}
        aria-label="Machines, people and orders"
      >
        <Orders
          {...{ file, factory, past, mistakes }}
          onChange={(next) => change(next)}
          onOrders={(text) => remember({ file, orders: text })}
        />
        <Table {...{ file, factory, mistakes }} onChange={(next) => change(next)} />
      </aside>
      <footer className="panel">
        <button type="button" className="main" disabled={!canPlay} onClick={watch}>
          <svg viewBox="0 0 18 18" aria-hidden="true">
            <path d={isPlaying ? "M4 4h10v10H4z" : "M5 2.5v13l10.5-6.5z"} />
          </svg>
          {isPlaying ? "Stop" : "Watch a week"}
        </button>
        <p className="status" role="status">
          {isPlaying && "Your browser plays the week. Many bikes take it longer."}
          {isBroken && "This week could not be played. Please try to reload the page."}
          {!isPlaying && !isBroken && inWords(mistakes.length + Number(isRefused))}
        </p>
        <button type="button" disabled={before.length === 0} onClick={undo}>
          Undo
        </button>
        <button
          type="button"
          disabled={mistakes.length > 0} // so whatever was saved can be opened
          title="As a file, to open it again or to send it"
          onClick={() => saveFile("my-factory.json", JSON.stringify(file, null, 2))}
        >
          Save
        </button>
        <button type="button" onClick={() => setStarting(true)}>
          New or open
        </button>
        <button type="button" onClick={onBack}>
          Close
        </button>
        {hall && <CameraButtons view={view} />}
      </footer>
      {isStarting && (
        <Start
          {...{ today, refused }}
          onBegin={begin}
          onOpen={open}
          onClose={() => {
            setStarting(false);
            setRefused(undefined);
          }}
        />
      )}
    </main>
  );
}

const count = (number: number, one: string, more: string) =>
  `${number.toLocaleString("en-US")} ${number === 1 ? one : more}`;

function inWords(length: number): string {
  if (length === 0) return "";
  return length === 1 ? "One thing can’t work yet." : `${length} things can’t work yet.`;
}

/** What one can do with the square that was picked. */
function Above(props: {
  name: string;
  steps: string[];
  onAdd: (step: string) => void;
  onMove?: () => void;
  onTakeAway?: () => void;
}) {
  const { name, steps, onAdd, onMove, onTakeAway } = props;
  return (
    <div className="panel">
      <strong>{steps.length > 0 ? "Put a machine here" : name}</strong>
      {steps.length > 0 && (
        <div className="steps">
          {steps.map((step) => (
            <button key={step} type="button" onClick={() => onAdd(step)}>
              {step}
            </button>
          ))}
        </div>
      )}
      {onMove && (
        <button type="button" onClick={onMove}>
          Move
        </button>
      )}
      {onTakeAway && (
        <button type="button" onClick={onTakeAway}>
          Take away
        </button>
      )}
    </div>
  );
}
