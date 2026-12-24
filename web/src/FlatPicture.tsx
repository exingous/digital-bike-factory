import { type RefObject, useEffect, useRef, useState } from "react";
import type { Floor } from "./day.ts";
import { drawFloor, drawMotion, middleOf, penFor, SIGNS, shape, signAt } from "./draw.ts";
import type { Pen } from "./figures.ts";
import type { PictureProps } from "./Stage.tsx";

/** The factory from above, moving. */
export function FlatPicture(props: PictureProps) {
  const { factory, moves, floorOf, time, label, picture, onDrawn } = props;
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
    picture.current = {
      signAt: (x, y) => signAt(factory, width, x, y),
      onScreen: (sign) => middleOf(factory, width, sign),
    };
    onDrawn();
    let drawn: Floor | undefined;
    return listen((now, speed) => {
      const floor = floorOf(Math.floor(now));
      if (floor !== drawn) {
        const pen = penFor(still.current, width, height);
        if (pen) drawFloor(pen, factory, floor, width);
        drawn = floor;
      }
      const pen = penFor(moving.current, width, height);
      if (pen) drawMotion(pen, factory, moves, floor, now, speed, width);
    });
  }, [listen, factory, moves, floorOf, width, rows, columns, picture, onDrawn]);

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
