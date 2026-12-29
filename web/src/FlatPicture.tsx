import { type RefObject, useEffect, useRef, useState } from "react";
import type { Floor } from "./day.ts";
import {
  drawFloor,
  drawMotion,
  penFor,
  peopleInPicture,
  SIGNS,
  shape,
  toMap,
  toPicture,
} from "./draw.ts";
import type { Pen } from "./figures.ts";
import { middleOf, spotOf, thingAt } from "./focus.ts";
import type { PictureProps } from "./Stage.tsx";
import { bikeIn, personIn, thingOfPerson } from "./why.ts";

const REACH = 0.25; // squares around the middle of a figure
const NAME_HIGH = 30; // pixels that a name above somebody needs

/** The factory from above, moving. */
export function FlatPicture(props: PictureProps) {
  const { factory, moves, floorOf, warehouseAt, time, label, focus, picture, onDrawn } = props;
  const { columns, rows } = shape(factory);
  const still = useRef<HTMLCanvasElement>(null);
  const moving = useRef<HTMLCanvasElement>(null);
  const width = useWidth(still);
  const { listen } = time;

  // React is not asked in each frame: the drawing listens to the time by itself. Most of the picture
  // only changes at a whole minute. It lies below and is drawn once a minute. The canvas above it
  // has what moves in between.
  useEffect(() => {
    if (width === 0) return;
    const height = (width * rows) / columns;
    let moment = 0;
    const people = () => peopleInPicture(factory, floorOf(Math.floor(moment)), width);
    picture.current = {
      thingAt: (x, y) => {
        const point = toMap(factory, width, [x, y]);
        const far = ({ at }: { at: [number, number] }) =>
          Math.hypot(at[0] - point[0], at[1] - point[1]);
        const [nearest] = people().sort((one, other) => far(one) - far(other));
        if (nearest && far(nearest) < REACH) return thingOfPerson(nearest.name);
        return thingAt(factory, moves, floorOf(Math.floor(moment)), moment, point);
      },
      squareAt: (x, y) => {
        const [column, row] = toMap(factory, width, [x, y]);
        return [Math.floor(row), Math.floor(column)];
      },
      onScreen: (thing) => {
        const [bike, person] = [bikeIn(thing), personIn(thing)];
        const at =
          person !== undefined
            ? people().find(({ name }) => name === person)?.at
            : bike === undefined
              ? middleOf(factory, thing)
              : spotOf(factory, moves, bike, moment);
        if (at === undefined) return undefined;
        const [x, y] = toPicture(factory, width, [at[0], at[1] - (person ? 0.2 : 0.4)]);
        return [x, person ? Math.max(y, NAME_HIGH) : y]; // a name in the top row is not cut off
      },
    };
    let drawn: Floor | undefined;
    return listen((now, speed) => {
      moment = now;
      const floor = floorOf(Math.floor(now));
      if (floor !== drawn) {
        const pen = penFor(still.current, width, height);
        if (pen) drawFloor(pen, factory, floor, width, warehouseAt?.(floor.minute));
        drawn = floor;
      }
      const pen = penFor(moving.current, width, height);
      if (pen) drawMotion(pen, factory, moves, floor, now, speed, width, focus);
      onDrawn(); // what lies above the picture can go with a bike
    });
  }, [listen, factory, moves, floorOf, warehouseAt, width, rows, columns, focus, picture, onDrawn]);

  return (
    <div role="img" aria-label={label}>
      <canvas ref={still} />
      <canvas ref={moving} />
    </div>
  );
}

/** What the signs in the flat picture mean. In 3D one sees the things themselves. */
export function Legend() {
  return (
    <ul className="legend">
      {SIGNS.map(({ text, drawing }) => (
        <li key={text}>
          <SmallPicture draw={drawing} />
          {text}
        </li>
      ))}
    </ul>
  );
}

function SmallPicture({ draw }: { draw: (pen: Pen) => void }) {
  const canvas = useRef<HTMLCanvasElement>(null);
  useEffect(() => {
    const pen = penFor(canvas.current, 36, 34);
    pen?.translate(0, 3);
    if (pen) draw(pen);
  }, [draw]);
  return <canvas ref={canvas} />;
}

function useWidth(canvas: RefObject<HTMLCanvasElement | null>): number {
  const [width, setWidth] = useState(0);
  useEffect(() => {
    if (canvas.current === null) return;
    const watcher = new ResizeObserver(([entry]) => setWidth(entry.contentRect.width));
    watcher.observe(canvas.current);
    return () => watcher.disconnect();
  }, [canvas]);
  return width;
}
