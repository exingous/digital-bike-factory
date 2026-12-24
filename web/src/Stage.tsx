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
import type { Covered } from "./hall/camera.ts";
import { paint } from "./hall/colours.ts";
import type { View } from "./hall/view.ts";
import { type Books, inMoney, newsOf } from "./money.ts";
import type { Moves } from "./moves.ts";
import type { Factory } from "./simulator.ts";
import type { Time } from "./time.ts";
import { type Sign, sentence, signsOf } from "./words.ts";

/** What the page asks a picture: which machine or area is at this point, and where one is. In pixels
 * from the upper left corner of the picture. */
export type Picture = {
  signAt(x: number, y: number): string | undefined;
  onScreen(sign: string): [x: number, y: number];
};

export type PictureProps = {
  factory: Factory;
  moves: Moves;
  floorOf: (minute: number) => Floor;
  time: Time;
  label: string; // the picture in words, for visitors who can't see it
  chosen?: string;
  picture: RefObject<Picture | null>;
  onDrawn: () => void;
};

/** What covers the 3D picture above and below, in pixels. */
export type Edges = Pick<Covered, "top" | "bottom">;
const EDGES = { top: 120, bottom: 20 }; // the title, and the time

type StageProps = Omit<PictureProps, "chosen" | "picture" | "onDrawn"> & {
  books: Books;
  covered: number; // pixels at the right, by a panel
  edges?: Edges;
  hall?: typeof View; // no 3D: undefined
  view: RefObject<View | null>; // for the buttons that move the camera
  onLost: () => void; // the browser took the 3D away
};

export function Stage(props: StageProps) {
  const { hall, view, onLost, books, covered, edges = EDGES, ...shown } = props;
  const { factory, moves, floorOf, time } = shown;
  const picture = useRef<Picture>(null);
  const signs = useRef<HTMLDivElement>(null);
  const [chosen, setChosen] = useState<string>();
  const floor = floorOf(time.now);
  const { columns, rows } = shape(factory);

  /** The signs are not in the picture but above it, and go with it. */
  const placeSigns = useCallback(() => {
    const placed: { sign: HTMLElement; x: number; y: number; width: number }[] = [];
    for (const sign of signs.current?.children ?? []) {
      if (!(sign instanceof HTMLElement) || picture.current === null) continue;
      const [x, y] = picture.current.onScreen(sign.dataset.of ?? "");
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

  const point = ({ buttons, clientX, clientY, currentTarget, type }: PointerEvent) => {
    if (type === "pointermove" && buttons > 0) return; // somebody turns the factory
    const { left, top } = currentTarget.getBoundingClientRect();
    setChosen(picture.current?.signAt(clientX - left, clientY - top));
  };
  const drawn = { ...shown, chosen, picture, onDrawn: placeSigns };
  return (
    <div
      className="stage"
      style={{ "--shape": columns / rows } as React.CSSProperties}
      onPointerMove={point}
      onPointerDown={point}
      onPointerLeave={({ pointerType }) => pointerType === "mouse" && setChosen(undefined)}
    >
      {hall ? (
        <Hall {...{ hall, view, onLost, covered, edges }} {...drawn} />
      ) : (
        <FlatPicture {...drawn} />
      )}
      <div className="signs" ref={signs}>
        {hall && signsOf(factory, floor).map((sign) => <SignAbove key={sign.of} {...sign} />)}
        {!isCalm() &&
          time.speed <= FAST &&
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
        <Chooser {...{ factory, chosen, setChosen }}>
          {chosen && sentence(factory, moves, floor, chosen)}
        </Chooser>
      </div>
    </div>
  );
}

const NEWS = 2; // seconds that an amount rises: as in page.css
const FAST = 1; // minutes in a second. Faster, too many amounts would rise at once.

const SIGN_HEIGHT = 24; // pixels

function SignAbove(sign: Sign) {
  const { of, kind, text, short } = sign;
  const isColour = kind === "new colour";
  // About as wide as its long text, in pixels. To measure it in each picture would be slow.
  const width = 20 + 7 * text.length + (isColour ? 48 : 0);
  return (
    <div className={`sign ${kind}`} data-of={of} data-width={width}>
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

/** The sentence about what is under the mouse. For the keyboard it is a button above the machine, and
 * the arrow keys go to the next one. */
function Chooser(props: {
  factory: Factory;
  chosen?: string;
  setChosen: (sign?: string) => void;
  children?: string;
}) {
  const { factory, chosen, setChosen, children } = props;
  const { squares, machines } = factory;
  const last = useRef(machines[0].sign);
  if (chosen) last.current = chosen;
  const press = (event: KeyboardEvent) => {
    const step = STEPS[event.key];
    if (step === undefined) return;
    event.preventDefault();
    event.stopPropagation(); // the camera has the same keys
    let row = squares.findIndex((signs) => signs.includes(last.current));
    let column = squares[row].indexOf(last.current);
    do {
      row += step[0];
      column += step[1];
    } while (squares[row]?.[column] === ".");
    const next = squares[row]?.[column];
    if (next !== undefined && !["#", "IN", "OUT"].includes(next)) setChosen(next);
  };
  return (
    <button
      type="button"
      className="sign about"
      data-of={last.current}
      aria-label={children ?? "Machines"}
      aria-description="The arrow keys go from machine to machine"
      onFocus={() => setChosen(last.current)}
      onBlur={() => setChosen(undefined)}
      onKeyDown={press}
    >
      {children && <span>{children}</span>}
    </button>
  );
}

/** The factory in 3D. It is drawn up to 60 times a second, and React has nothing to do with that. */
function Hall(
  props: PictureProps &
    Required<Pick<StageProps, "hall" | "view" | "onLost" | "covered" | "edges">>,
) {
  const { factory, moves, floorOf, time, label, chosen, picture, onDrawn } = props;
  const { hall, view, onLost, covered, edges } = props;
  const { listen } = time;
  const canvas = useRef<HTMLCanvasElement>(null);
  const shown = useRef({ moves, floorOf, chosen });
  shown.current = { moves, floorOf, chosen };
  const right = useRef(covered);

  useEffect(() => {
    const { current } = canvas;
    if (current === null) return;
    const scene = new hall(factory, current);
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
  }, [hall, factory, listen, view, picture, onDrawn, onLost, edges]);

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

/** A phone: there the flat factory is easier to read, and loads faster. */
export const SMALL_SCREEN = window.matchMedia("(max-width: 760px), (max-height: 480px)");

/** The 3D is the largest part of the page, so it comes by itself. Not on a phone, and not on a computer
 * without a graphics chip: that is too slow, but ?view=3d in the address asks for it. */
export function loadHall(): Promise<typeof View> | undefined {
  const view = new URLSearchParams(window.location.search).get("view");
  if (view === "flat" || SMALL_SCREEN.matches) return undefined;
  const options = { failIfMajorPerformanceCaveat: view !== "3d" };
  const canvas = document.createElement("canvas");
  const test = canvas.getContext("webgl2", options) as WebGL2RenderingContext | null;
  test?.getExtension("WEBGL_lose_context")?.loseContext(); // a browser has only a few
  return test ? import("./hall/view.ts").then((file) => file.View) : undefined;
}

/** Visitors can ask their system for less movement. */
export const isCalm = () => window.matchMedia("(prefers-reduced-motion: reduce)").matches;
