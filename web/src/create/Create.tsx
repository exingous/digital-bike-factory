// "Create my factory" (D-056, step 1): the machines in the hall, who can do what, and the orders. What
// can't work is said beside it, by the same Rust code that would refuse the file.

import { useEffect, useMemo, useRef, useState } from "react";
import type { Watch } from "../App.tsx";
import { squareName } from "../focus.ts";
import type { View } from "../hall/view.ts";
import { CameraButtons } from "../Page.tsx";
import { PANEL_WIDTH } from "../SidePanel.tsx";
import type { Edges } from "../Stage.tsx";
import type { Factory, Square } from "../simulator.ts";
import type { Learner, Show } from "../train/file.ts";
import { Train } from "../train/Train.tsx";
import { type Coming, useHall } from "../useHall.tsx";
import {
  addMachine,
  type FactoryFile,
  factoryOf,
  inPlan,
  machineAt,
  mistakesOf,
  move,
  planMore,
  planOf,
  signAt,
  takeAway,
  unreachable,
  withPlan,
  withPrices,
} from "./file.ts";
import { keep, kept, keptOrders, readFile, readOrders, saveFile } from "./keep.ts";
import { Later, OnALaterDay } from "./Later.tsx";
import { Orders } from "./Orders.tsx";
import { type Mark, nameOf, Plan } from "./Plan.tsx";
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
  resume?: Learner;
  onWatch: Watch;
  onBack: () => void;
}) {
  const { today, resume, onWatch, onBack } = props;
  const [made, setMade] = useState<Made>(() => {
    return { file: withPrices(kept() ?? today, today), orders: keptOrders() };
  });
  const [before, setBefore] = useState<Made[]>([]);
  const { file, orders } = made;
  const [dragged, setDragged] = useState<FactoryFile>(); // while somebody holds a machine
  const [picked, setPicked] = useState<Square>();
  const [isMoving, setMoving] = useState(false); // the next click is where the picked one goes
  const [isLater, setLater] = useState(false); // what one does with the picked one is for a later day
  const [chosen, setChosen] = useState<{ day: number; offer?: string }>({ day: 2 });
  const [why, setWhy] = useState<string>(); // the last wish for a later day can't be done
  // Not for who comes back to a training: that was in this factory, also if nothing was changed in it.
  const [isStarting, setStarting] = useState(() => !resume && kept() === undefined);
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
  const plan = useMemo(() => planOf(file, usable), [file, usable]);
  const planned = mistakes.length > 0 ? [] : plan.changes; // first the hall has to work
  const impossible = planned.filter(({ why }) => why !== null).length;
  const canPlay = mistakes.length === 0 && !isRefused && impossible === 0;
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
    leave(pick);
    setRefused(undefined);
  };
  /** One is done with the picked square, and has maybe picked another one. */
  const leave = (pick?: Square) => {
    setPicked(pick);
    setMoving(false);
    setLater(false);
    setWhy(undefined);
  };
  const doLater = (what: string) => {
    const next = planMore(file, `day ${chosen.day}: ${what}`, usable);
    setMoving(false);
    if (typeof next === "string") setWhy(next);
    else change(next);
  };
  const undo = () => {
    const last = before.at(-1);
    if (last === undefined) return;
    setBefore(before.slice(0, -1));
    setMade(last);
    leave();
  };
  const begin = (next: FactoryFile) => {
    change(next);
    setStarting(false);
  };
  const open = async (chosen: File) => {
    const answer = await readFile(chosen);
    if (Array.isArray(answer)) setRefused(answer);
    else begin(withPrices(answer, today));
  };
  const isFree = (square: Square) => signAt(file, square) === ".";
  const pick = (square?: Square) => {
    if (isMoving && picked && square) {
      if (!isFree(square)) return;
      if (isLater) doLater(`move ${machineAt(file, picked)?.id} to ${inPlan(square)}`);
      else change(move(file, picked, square), square);
      return;
    }
    leave(square);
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
  /** Plays a week of the factory as it is here, with the expert rule or with a learner. */
  const play = (isWanted: () => boolean, learner?: Learner) => {
    // With past orders, those say how many bikes a day are usual.
    const whole = usable ? { ...file, bikes_per_day: factory.bikesPerDay } : file;
    return onWatch(withPlan(factory, file, plan), usable, isWanted, whole, learner);
  };
  const show: Show = (learner, isWanted) => play(isWanted, learner);
  const watch = async () => {
    setPlaying(isPlaying ? undefined : factory);
    setBroken(false);
    if (isPlaying) return;
    try {
      await play(() => wanted.current === factory);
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
        setLater(false);
        setWhy(undefined);
      }
    };
    document.addEventListener("keydown", press);
    return () => document.removeEventListener("keydown", press);
  }, []);

  const cutOff = mistakes.flatMap((mistake) => unreachable(mistake) ?? []);
  const sayIt = cutOff.length > FEW ? "!" : "No way to it";
  const marks: Mark[] = cutOff.map((sign) => ({ sign, text: sayIt }));
  for (const { square, day, arrives, why } of planned) {
    if (square === null || why !== null) continue;
    marks.push({ sign: squareName(square), text: `Day ${arrives ?? day}`, isLater: true });
  }
  const people = factory.numbers.workers.length;
  const { machines_to_buy: offers = [] } = file;
  const canPlan = offers.length > 0 && mistakes.length === 0;
  const own = picked && machineAt(file, picked);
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
          marks={marks}
          covered={PANEL_WIDTH + 90} // the whole hall has to be seen
          edges={EDGES}
          onPick={pick}
          onDrag={drag}
          onLost={lose}
        >
          {picked && isLater && !isMoving && (
            <OnALaterDay
              {...{ factory, chosen, why }}
              name={nameOf(factory, picked)}
              days={plan.days}
              offers={own ? undefined : offers}
              onChoose={(next) => {
                setChosen(next);
                setWhy(undefined);
              }}
              onBuy={(offer) => doLater(`buy ${offer} for ${inPlan(picked)}`)}
              onMove={() => setMoving(true)}
              onSell={() => doLater(`sell ${own?.id}`)}
            />
          )}
          {picked && (!isLater || isMoving) && (
            <Above
              name={isMoving ? "Click on a free square" : nameOf(factory, picked)}
              steps={isFree(picked) ? file.steps : []}
              onAdd={(step) => change(addMachine(file, step, picked), picked)}
              onMove={isMoving || isFree(picked) ? undefined : () => setMoving(true)}
              onTakeAway={isMoving || !own ? undefined : () => change(takeAway(file, picked))}
              onLater={
                isMoving || !canPlan || !(own || isFree(picked)) ? undefined : () => setLater(true)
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
        <Train
          {...{ file, resume }}
          past={usable}
          canPlay={mistakes.length === 0}
          onShow={canPlay ? show : undefined}
        />
        <Orders
          {...{ file, factory, past, mistakes }}
          onChange={(next) => change(next)}
          onOrders={(text) => remember({ file, orders: text })}
        />
        {offers.length > 0 && (
          <Later
            {...{ file, factory, plan, mistakes }}
            examples={today.machines_to_buy ?? []}
            onChange={(next) => change(next)}
          />
        )}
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
          {!isPlaying && !isBroken && inWords(mistakes.length + Number(isRefused) + impossible)}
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
  onLater?: () => void;
}) {
  const { name, steps, onAdd, onMove, onTakeAway, onLater } = props;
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
      {onLater && (
        <button type="button" onClick={onLater}>
          {steps.length > 0 ? "Or buy one later" : "Later"}
        </button>
      )}
    </div>
  );
}
