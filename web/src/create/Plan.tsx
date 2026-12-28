// The hall while somebody puts a factory together: the same picture as when it plays, standing still.
// A click picks a square, and a machine or a waiting area can be dragged to a free one.

import {
  type KeyboardEvent,
  type PointerEvent,
  type ReactNode,
  type RefObject,
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
} from "react";
import { rememberFloors } from "../day.ts";
import { NAMED, shape } from "../draw.ts";
import { FlatPicture } from "../FlatPicture.tsx";
import { squareName } from "../focus.ts";
import type { View } from "../hall/view.ts";
import { movesOf } from "../moves.ts";
import { type Edges, Hall, type Picture } from "../Stage.tsx";
import type { Factory, Square } from "../simulator.ts";
import type { Time } from "../time.ts";

const TEN = 120.95; // o'clock: minutes after the opening
const nothing = () => {};
const STILL: Time = {
  ...{ now: Math.floor(TEN), playing: false, isOver: false, speed: 1 },
  ...{ setSpeed: nothing, toggle: nothing, goTo: nothing, hold: nothing },
  listen: (listener) => {
    listener(TEN, 1);
    return nothing;
  },
};
const NOBODY_ORDERED = { week: 0, colours: [], orders: [], days: 1 };

const STILL_ENOUGH = 6; // pixels: a finger is never quite still during a click
const ARROWS: Record<string, Square> = {
  ArrowUp: [-1, 0],
  ArrowDown: [1, 0],
  ArrowLeft: [0, -1],
  ArrowRight: [0, 1],
};

/** A few words above the square of this machine, area or door, or above a square with this name. `isLater`: what
 * will stand there. Else it says what is wrong. */
export type Mark = { sign: string; text: string; isLater?: boolean };

type PlanProps = {
  factory: Factory;
  marks: Mark[];
  picked?: Square;
  onPick: (square?: Square) => void;
  /** Somebody drags what stands on the first square over the second one. `isLetGo`: there it stays. */
  onDrag: (from: Square, to: Square, isLetGo: boolean) => void;
  hall?: typeof View;
  view: RefObject<View | null>;
  covered: number;
  edges: Edges;
  onLost: () => void;
  children?: ReactNode; // about the square that is picked
};

export function Plan(props: PlanProps) {
  const { factory, marks, picked, onPick, onDrag, hall, view, covered, edges, onLost } = props;
  const { squares } = factory;
  const { columns, rows } = shape(factory);
  const picture = useRef<Picture>(null);
  const stage = useRef<HTMLDivElement>(null);
  const signs = useRef<HTMLDivElement>(null);
  const pressed = useRef<{ x: number; y: number; from: Square; isDrag?: boolean }>(undefined);
  const [over, setOver] = useState<Square>();
  const moves = useMemo(
    () => movesOf(factory, NOBODY_ORDERED, { events: [], neverOrdered: [] }, () => []),
    [factory],
  );
  const floorOf = useMemo(() => rememberFloors(factory, moves), [factory, moves]);

  const canPick = (square: Square | undefined): square is Square => {
    const sign = square && squares[square[0]]?.[square[1]];
    return sign !== undefined && !["#", "IN", "OUT"].includes(sign);
  };
  const isTaken = ([row, column]: Square) => squares[row][column] !== ".";

  /** The words go with the picture. What is above the picked square never leaves it. */
  const place = useCallback(() => {
    const wide = stage.current?.clientWidth ?? 0;
    const square = (signs.current?.clientWidth ?? 0) / columns;
    signs.current?.toggleAttribute("data-small", square < NAMED);
    for (const sign of signs.current?.children ?? []) {
      if (!(sign instanceof HTMLElement)) continue;
      const at = picture.current?.onScreen(sign.dataset.of ?? "");
      sign.hidden = at === undefined;
      if (at === undefined) continue;
      const half = sign.dataset.keep === undefined ? 0 : sign.offsetWidth / 2 + 8;
      const x = half === 0 ? at[0] : Math.min(Math.max(at[0], half), wide - half - covered);
      sign.style.transform = `translate(${x.toFixed(1)}px, ${at[1].toFixed(1)}px)`;
    }
  }, [covered, columns]);
  // After the flat picture has the new factory. The 3D gets it in its next frame, and says it then.
  useEffect(() => {
    if (!hall) place();
  });

  const squareAt = ({ clientX, clientY, currentTarget }: PointerEvent) => {
    const { left, top } = currentTarget.getBoundingClientRect();
    const square = picture.current?.squareAt(
      clientX - left + currentTarget.scrollLeft,
      clientY - top,
    );
    return canPick(square) ? square : undefined;
  };
  const isOnPicture = ({ target }: PointerEvent) => !(target as Element).closest(".above");
  // Before the camera hears of it: it must not turn while somebody drags a machine. On a phone a finger
  // that moves scrolls the page, and the button "Move" is there instead.
  const press = (event: PointerEvent) => {
    if (event.button !== 0 || !isOnPicture(event)) return;
    const from = squareAt(event);
    pressed.current = { x: event.clientX, y: event.clientY, from: from ?? [0, 0] };
    const canDrag = from !== undefined && isTaken(from) && (hall || event.pointerType === "mouse");
    pressed.current.isDrag = canDrag ? false : undefined;
    if (canDrag) view.current?.eye.rest(true);
  };
  const point = (event: PointerEvent) => {
    const square = isOnPicture(event) ? squareAt(event) : undefined;
    const { current } = pressed;
    if (current === undefined) return setOver(square);
    const far = Math.hypot(event.clientX - current.x, event.clientY - current.y);
    if (current.isDrag === undefined || (!current.isDrag && far <= STILL_ENOUGH)) return;
    if (!current.isDrag) event.currentTarget.setPointerCapture(event.pointerId);
    current.isDrag = true;
    setOver(square);
    if (square) onDrag(current.from, square, false);
  };
  const letGo = (event: PointerEvent) => {
    view.current?.eye.rest(false);
    const { current } = pressed;
    pressed.current = undefined;
    if (current === undefined) return;
    const square = squareAt(event);
    if (current.isDrag) onDrag(current.from, square ?? current.from, true);
    else if (Math.hypot(event.clientX - current.x, event.clientY - current.y) <= STILL_ENOUGH)
      onPick(square);
  };

  const step = (event: KeyboardEvent) => {
    const way = ARROWS[event.key];
    if (way === undefined) return;
    event.preventDefault();
    event.stopPropagation(); // the camera has the same keys
    let next = over ?? picked ?? [1, 1];
    do next = [next[0] + way[0], next[1] + way[1]];
    while (!canPick(next) && squares[next[0]]?.[next[1]] !== undefined);
    if (canPick(next)) setOver(next);
  };

  const shown = picked ?? over;
  const picturing = {
    ...{ factory, moves, floorOf, time: STILL, picture, onDrawn: place },
    label: `The hall with ${factory.machines.length} machines.`,
    chosen: shown && squareName(shown),
  };
  return (
    <>
      <div
        ref={stage}
        className={`stage${over ? " can-ask" : ""}`}
        style={{ "--shape": columns / rows, "--columns": columns } as React.CSSProperties}
        onPointerDownCapture={press}
        onPointerMove={point}
        onPointerUp={letGo}
        onPointerCancel={() => {
          view.current?.eye.rest(false);
          if (pressed.current?.isDrag) onDrag(pressed.current.from, pressed.current.from, true);
          pressed.current = undefined;
        }}
        onPointerLeave={() => pressed.current === undefined && setOver(undefined)}
      >
        {hall ? <Hall {...{ hall, view, covered, edges, onLost }} {...picturing} /> : null}
        {hall ? null : <FlatPicture {...picturing} />}
        <div className="signs" ref={signs}>
          {marks.map(({ sign, text, isLater }) => (
            <div key={sign} className={`sign ${isLater ? "" : "broken"}`} data-of={sign}>
              <span>{text}</span>
            </div>
          ))}
          {!hall && shown && <i className="square" data-of={squareName(shown)} />}
          {!hall &&
            factory.areas.flatMap(({ sign, step }, number) => [
              <small key={sign} data-of={sign}>
                {number + 1}
              </small>,
              ...factory.machines
                .filter(({ name }) => name.startsWith(`${step} `))
                .map((machine) => (
                  <small key={machine.sign} className="machine" data-of={machine.sign}>
                    {number + 1}
                  </small>
                )),
            ])}
          <button
            type="button"
            className="sign about"
            data-of={squareName(over ?? picked ?? [1, 1])}
            aria-label={`The hall. ${over ? nameOf(factory, over) : ""}`}
            aria-description="The arrow keys go from square to square, Enter picks one"
            onKeyDown={step}
            onClick={() => over && onPick(over)}
          />
          {hall && picked && (
            <div className="above" data-of={squareName(picked)} data-keep="">
              {props.children}
            </div>
          )}
        </div>
      </div>
      {!hall && picked && <div className="below">{props.children}</div>}
    </>
  );
}

/** What stands on this square, in words. */
export function nameOf({ squares, machines, areas }: Factory, [row, column]: Square): string {
  const sign = squares[row]?.[column];
  const machine = machines.find((one) => one.sign === sign);
  const area = areas.find((one) => one.sign === sign);
  return machine?.name ?? (area ? `Waiting area of ${area.step}` : "Free square");
}
