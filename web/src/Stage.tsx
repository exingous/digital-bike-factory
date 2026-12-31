// The factory on the page: in 3D (hall/), or flat for phones and computers without 3D (draw.ts). Both
// show the same moments. What lies on the picture is the same for both and is here.

import {
  type KeyboardEvent,
  type PointerEvent,
  type RefObject,
  useCallback,
  useEffect,
  useLayoutEffect,
  useRef,
  useState,
} from "react";
import type { Floor } from "./day.ts";
import { shape } from "./draw.ts";
import { FlatPicture } from "./FlatPicture.tsx";
import { type Focus, type Note, WAREHOUSE } from "./focus.ts";
import type { Covered } from "./hall/camera.ts";
import { paint } from "./hall/colours.ts";
import type { View } from "./hall/view.ts";
import { type Books, inMoney, newsOf } from "./money.ts";
import { type Moves, placeOf } from "./moves.ts";
import type { WarehouseAt } from "./shelves.ts";
import type { Factory, Square } from "./simulator.ts";
import { aboutWarehouse, emptyShelf } from "./stock.ts";
import type { Time } from "./time.ts";
import { bikeIn, personIn } from "./why.ts";
import { type Sign, sentence, signsOf } from "./words.ts";

/** What the page asks a picture: which machine, area or bike is at this point, and where one is. In
 * pixels from the upper left corner of the picture. */
export type Picture = {
  thingAt(x: number, y: number): string | undefined;
  materialAt?(x: number, y: number): number | undefined; // whose shelves are there
  squareAt(x: number, y: number): Square | undefined; // maybe outside the map
  onScreen(thing: string): [x: number, y: number] | undefined;
};

export type PictureProps = {
  factory: Factory;
  moves: Moves;
  floorOf: (minute: number) => Floor;
  warehouseAt?: WarehouseAt; // in a factory with stock
  time: Time;
  label: string; // the picture in words, for visitors who can't see it
  chosen?: string;
  focus?: Focus; // what stands out
  picture: RefObject<Picture | null>;
  onDrawn: () => void;
};

/** What covers the 3D picture above and below, in pixels. */
export type Edges = Pick<Covered, "top" | "bottom">;
const EDGES = { top: 190, bottom: 20 }; // the title with the words below it, and the time

type StageProps = Omit<PictureProps, "chosen" | "picture" | "onDrawn"> & {
  books: Books;
  covered: number; // pixels at the right, by a panel
  edges?: Edges;
  hall?: typeof View; // no 3D: undefined
  view: RefObject<View | null>; // for the buttons that move the camera
  onLost: () => void; // the browser takes the 3D away again and again
  asked?: string; // the machine, the area or the bike that a panel tells more about
  onAsk?: (thing: string) => void; // somebody clicked on one. Without it, a click does nothing.
};

export function Stage(props: StageProps) {
  const { hall, view, onLost, books, covered, edges = EDGES, asked, onAsk, ...shown } = props;
  const { factory, moves, floorOf, warehouseAt, time, focus } = shown;
  const picture = useRef<Picture>(null);
  const signs = useRef<HTMLDivElement>(null);
  const [chosen, setChosen] = useState<string>();
  const [pointed, setPointed] = useState<number>(); // the material on whose shelves the mouse is
  const pressed = useRef<[x: number, y: number]>([0, 0]);
  const losses = useRef<number[]>([]);
  const [canvas, setCanvas] = useState(0); // which one
  const floor = floorOf(time.now);
  const warehouse = warehouseAt?.(time.now);
  const missing = warehouse && emptyShelf(factory, warehouse);
  const { columns, rows } = shape(factory);
  const who = personIn(asked);

  /** On a new canvas the 3D goes on at the same moment. */
  const comeBack = useCallback(() => {
    const now = performance.now();
    losses.current = [...losses.current, now].filter((moment) => now - moment < A_WHILE);
    if (losses.current.length < TOO_OFTEN) setCanvas((number) => number + 1);
    else onLost();
  }, [onLost]);

  /** The signs are not in the picture but above it, and go with it. */
  const placeSigns = useCallback(() => {
    const placed: { sign: HTMLElement; x: number; y: number; width: number }[] = [];
    for (const sign of signs.current?.children ?? []) {
      if (!(sign instanceof HTMLElement) || picture.current === null) continue;
      const at = picture.current.onScreen(sign.dataset.of ?? "");
      sign.hidden = at === undefined;
      if (at === undefined) continue;
      const [x, y] = at;
      sign.style.transform = `translate(${x.toFixed(1)}px, ${y.toFixed(1)}px)`;
      const { width } = sign.dataset;
      if (width !== undefined) placed.push({ sign, x, y, width: Number(width) });
    }
    // Those that would touch another one get short.
    for (const one of placed) {
      const touches = placed.some(
        (other) =>
          other !== one &&
          Math.abs(other.x - one.x) < (other.width + one.width) / 2 &&
          Math.abs(other.y - one.y) < SIGN_HEIGHT,
      );
      one.sign.toggleAttribute("data-short", touches);
    }
  }, []);
  useLayoutEffect(placeSigns);

  const spotIn = ({ clientX, clientY, currentTarget }: PointerEvent): [number, number] => {
    const { left, top } = currentTarget.getBoundingClientRect();
    return [clientX - left + currentTarget.scrollLeft, clientY - top];
  };
  const thingAt = (event: PointerEvent) => picture.current?.thingAt(...spotIn(event));
  const point = (event: PointerEvent) => {
    if (event.type === "pointermove" && event.buttons > 0) return; // somebody turns the factory
    setChosen(thingAt(event));
    setPointed(picture.current?.materialAt?.(...spotIn(event)));
  };
  const press = (event: PointerEvent) => {
    pressed.current = [event.clientX, event.clientY];
    point(event);
  };
  const letGo = (event: PointerEvent) => {
    const [x, y] = pressed.current;
    if (Math.hypot(event.clientX - x, event.clientY - y) > STILL) return; // it was no click
    const thing = thingAt(event);
    if (thing && event.button === 0) onAsk?.(thing);
  };
  const isBack = (thing: string) =>
    focus !== undefined && (focus.bike !== undefined || !focus.signs.includes(thing));
  const drawn = { ...shown, chosen: chosen ?? asked, picture, onDrawn: placeSigns };
  return (
    <div
      className={`stage${chosen && onAsk ? " can-ask" : ""}`}
      style={{ "--shape": columns / rows, "--columns": columns } as React.CSSProperties}
      onPointerMove={point}
      onPointerDown={press}
      onPointerUp={letGo}
      onPointerLeave={({ pointerType }) => pointerType === "mouse" && setChosen(undefined)}
    >
      {hall ? (
        <Hall key={canvas} {...{ hall, view, covered, edges }} onLost={comeBack} {...drawn} />
      ) : (
        <FlatPicture {...drawn} />
      )}
      <div className="signs" ref={signs}>
        {hall &&
          !focus?.heat &&
          signsOf(factory, floor).map((sign) => (
            <SignAbove key={sign.of} {...sign} isBack={isBack(sign.of)} />
          ))}
        {hall && missing && !focus?.heat && (
          <SignAbove
            {...{ of: WAREHOUSE, kind: "broken", text: missing, short: missing }}
            isBack={isBack(WAREHOUSE)}
          />
        )}
        {(hall || !focus?.heat) &&
          focus?.notes.map((note) => <NoteAbove key={note.of} {...note} />)}
        {/* The name goes with whoever the panel is about. */}
        {asked !== undefined && who !== undefined && (
          <NoteAbove of={asked} text={who} short={who} />
        )}
        {!isCalm() &&
          time.speed <= FAST &&
          focus === undefined &&
          newsOf(factory, moves, books, Math.max(NEWS * time.speed, 1)).map(
            ({ key, of, cents }) => (
              <div
                key={key}
                className={`sign news${cents < 0 ? " cost" : ""}`}
                data-of={of}
                aria-hidden="true"
              >
                <span>{`${cents < 0 ? "" : "+"}${inMoney(factory, cents)}`}</span>
              </div>
            ),
          )}
        <Chooser {...{ factory, chosen, setChosen, onAsk }}>
          {chosen === undefined || chosen === asked
            ? undefined
            : chosen === WAREHOUSE
              ? warehouse && aboutWarehouse(factory, warehouse, pointed)
              : sentence({ factory, moves, floor, warehouse }, chosen)}
        </Chooser>
      </div>
    </div>
  );
}

const TOO_OFTEN = 3; // times that the browser takes the 3D away
const A_WHILE = 10 * 60_000; // milliseconds

const NEWS = 2; // seconds that an amount rises: as in page.css
const FAST = 1; // minutes in a second. Faster, too many amounts would rise at once.

const SIGN_HEIGHT = 24; // pixels
const STILL = 6; // pixels: a finger is never quite still during a click

/** About as wide as its long text, in pixels. To measure it in each picture would be slow. */
const widthOf = (text: string) => 20 + 7 * text.length;

function NoteAbove({ of, text, short }: Note) {
  return (
    <div className="sign note" data-of={of} data-width={widthOf(text)}>
      <span>
        <b className="long">{text}</b>
        <b className="short">{short}</b>
      </span>
    </div>
  );
}

function SignAbove(sign: Sign & { isBack: boolean }) {
  const { of, kind, text, short, isBack } = sign;
  const isColour = kind === "new colour";
  const width = widthOf(text) + (isColour ? 48 : 0);
  return (
    <div className={`sign ${kind}${isBack ? " back" : ""}`} data-of={of} data-width={width}>
      <span>
        {isColour && (
          <>
            <i style={{ background: paint(sign.from) }} /> →{" "}
            <i style={{ background: paint(sign.to) }} />{" "}
          </>
        )}
        <b className="long">{text}</b>
        <b className="short">{short}</b>
      </span>
    </div>
  );
}

const STEPS: Record<string, [down: number, right: number]> = {
  ArrowUp: [-1, 0],
  ArrowDown: [1, 0],
  ArrowLeft: [0, -1],
  ArrowRight: [0, 1],
};

/** The sentence about what is under the mouse. For the keyboard it is a button above the machine: the
 * arrow keys go to the next one, and Enter tells more. */
function Chooser(props: {
  factory: Factory;
  chosen?: string;
  setChosen: (thing?: string) => void;
  onAsk?: (thing: string) => void;
  children?: string;
}) {
  const { factory, chosen, setChosen, onAsk, children } = props;
  const { squares, machines } = factory;
  const last = useRef(machines[0].sign);
  // The arrow keys start from a place: a bike and a person move.
  if (chosen && bikeIn(chosen) === undefined && personIn(chosen) === undefined)
    last.current = chosen;
  const press = (event: KeyboardEvent) => {
    const step = STEPS[event.key];
    if (step === undefined) return;
    event.preventDefault();
    event.stopPropagation(); // the camera has the same keys
    // The warehouse is behind the first row.
    let [row, column] = last.current === WAREHOUSE ? [0, 2] : placeOf(factory, last.current);
    do {
      row += step[0];
      column += step[1];
    } while (squares[row]?.[column] === ".");
    const next = squares[row]?.[column];
    if (row === 0 && factory.materials) setChosen(WAREHOUSE);
    else if (next !== undefined && !["#", "IN", "OUT"].includes(next)) setChosen(next);
  };
  return (
    <button
      type="button"
      className="sign about"
      data-of={chosen ?? last.current}
      aria-label={children ?? "Machines"}
      aria-description={`The arrow keys go from machine to machine${onAsk ? ", Enter tells more" : ""}`}
      onClick={(event) => {
        event.stopPropagation(); // it is not a click on the picture
        onAsk?.(last.current);
      }}
      onFocus={() => setChosen(last.current)}
      onBlur={() => setChosen(undefined)}
      onKeyDown={press}
    >
      {children && (
        <span>
          {children}
          {onAsk && <small>Click for more</small>}
        </span>
      )}
    </button>
  );
}

/** The factory in 3D. It is drawn up to 60 times a second, and React has nothing to do with that. */
export function Hall(
  props: PictureProps &
    Required<Pick<StageProps, "hall" | "view" | "onLost" | "covered" | "edges">>,
) {
  const { factory, moves, floorOf, warehouseAt, time, label, chosen, focus } = props;
  const { hall, view, onLost, covered, edges, picture, onDrawn } = props;
  const { listen } = time;
  const canvas = useRef<HTMLCanvasElement>(null);
  const shown = useRef({ factory, moves, floorOf, warehouseAt, chosen, focus });
  shown.current = { factory, moves, floorOf, warehouseAt, chosen, focus };
  const right = useRef(covered);

  useEffect(() => {
    const { current } = canvas;
    if (current === null) return;
    let scene: View;
    try {
      scene = new hall(shown.current.factory, current);
    } catch (error) {
      console.error(error);
      onLost();
      return;
    }
    view.current = scene;
    picture.current = scene;
    const page = document.documentElement;
    const fit = () =>
      scene.resize(window.innerWidth, window.innerHeight, {
        ...edges,
        left: 0,
        right: right.current,
      });
    fit();
    window.addEventListener("resize", fit);
    current.addEventListener("webglcontextlost", onLost);
    let [now, speed] = [0, 1];
    const stopListening = listen((moment, itsSpeed) => {
      [now, speed] = [moment, itsSpeed];
    });
    let before = performance.now();
    let frame = requestAnimationFrame(function next(moment) {
      const seconds = Math.min((moment - before) / 1000, 0.1);
      before = moment;
      scene.draw({ ...shown.current, now, speed }, seconds);
      page.style.setProperty("--sky", scene.light.sky);
      page.dataset.ui = scene.light.isDark ? "dark" : "light";
      page.dataset.near = String(!scene.eye.isHome);
      onDrawn();
      frame = requestAnimationFrame(next);
    });
    return () => {
      cancelAnimationFrame(frame);
      stopListening();
      window.removeEventListener("resize", fit);
      current.removeEventListener("webglcontextlost", onLost);
      scene.end();
      view.current = null;
      picture.current = null;
      page.style.removeProperty("--sky");
      delete page.dataset.ui;
      delete page.dataset.near;
    };
  }, [hall, listen, view, picture, onDrawn, onLost, edges]);

  // The factory moves out of the way of a panel.
  useEffect(() => {
    if (right.current === covered) return;
    right.current = covered;
    view.current?.eye.cover({ ...edges, left: 0, right: covered }, !isCalm());
  }, [view, covered, edges]);

  useEffect(() => {
    const press = (event: globalThis.KeyboardEvent) => {
      const isBusy = (event.target as Element).closest("input, select, dialog, aside");
      const eye = view.current?.eye;
      if (eye === undefined || isBusy || event.metaKey || event.ctrlKey) return;
      if (event.key === "0" || event.key === "Home") eye.goHome(!isCalm());
      else if (!eye.press(event.key)) return;
      event.preventDefault();
    };
    document.addEventListener("keydown", press);
    return () => document.removeEventListener("keydown", press);
  }, [view]);

  return (
    <canvas
      ref={canvas}
      tabIndex={0}
      role="img"
      aria-label={`${label} The arrow keys turn it, plus and minus come nearer, 0 goes back.`}
      onContextMenu={(event) => event.preventDefault()} // the right button moves the factory
    />
  );
}

/** Visitors can ask their system for less movement. */
export const isCalm = () => window.matchMedia("(prefers-reduced-motion: reduce)").matches;
