import { useEffect, useRef, useState } from "react";
import { penFor } from "./draw.ts";

/** A canvas as wide as its place on the page, drawn again when that width or the drawing changes.
 * `label` says the same in words, for visitors who can't see it. */
export function Picture(props: {
  label: string;
  heightPerWidth: number;
  draw: (pen: CanvasRenderingContext2D, width: number) => void;
}) {
  const { label, heightPerWidth, draw } = props;
  const canvas = useRef<HTMLCanvasElement>(null);
  const [width, setWidth] = useState(0);

  useEffect(() => {
    if (canvas.current === null) return;
    const watcher = new ResizeObserver(([entry]) => setWidth(entry.contentRect.width));
    watcher.observe(canvas.current);
    return () => watcher.disconnect();
  }, []);

  useEffect(() => {
    if (canvas.current === null || width === 0) return;
    const pen = penFor(canvas.current, width, width * heightPerWidth);
    if (pen !== null) draw(pen, width);
  }, [width, heightPerWidth, draw]);

  return (
    <canvas
      ref={canvas}
      role="img"
      aria-label={label}
      style={{ aspectRatio: `1 / ${heightPerWidth}` }}
    />
  );
}
