import { type RefObject, useEffect, useRef, useState } from "react";
import type { Floor } from "./day.ts";
import { drawFloor, drawMotion, penFor, shape } from "./draw.ts";
import type { Pen } from "./figures.ts";
import type { Moves } from "./moves.ts";
import type { Factory } from "./simulator.ts";
import type { Time } from "./time.ts";

/** One factory, moving. `label` says the same in words, for visitors who can't see it. */
export function FloorPicture(props: {
  factory: Factory;
  moves: Moves;
  floorOf: (minute: number) => Floor;
  morning: number;
  time: Time;
  label: string;
}) {
  const { factory, moves, floorOf, morning, time, label } = props;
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
    let drawn: Floor | undefined;
    return listen((minute, speed) => {
      const now = morning + minute;
      const floor = floorOf(Math.floor(now));
      if (floor !== drawn) {
        const pen = penFor(still.current, width, height);
        if (pen) drawFloor(pen, factory, floor, width);
        drawn = floor;
      }
      const pen = penFor(moving.current, width, height);
      if (pen) drawMotion(pen, factory, moves, floor, now, speed, width);
    });
  }, [listen, factory, moves, floorOf, morning, width, rows, columns]);

  return (
    <div className="floor" role="img" aria-label={label} style={{ aspectRatio: columns / rows }}>
      <canvas ref={still} />
      <canvas ref={moving} />
    </div>
  );
}

/** A small picture that stands still, for the legend. The text beside it says what it is. */
export function Sign({ draw }: { draw: (pen: Pen) => void }) {
  const canvas = useRef<HTMLCanvasElement>(null);
  useEffect(() => {
    const pen = penFor(canvas.current, 36, 28);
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
