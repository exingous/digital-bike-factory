// What it tries in a round: a dot for each copy of the network or each candidate, at what it earned in a
// week. They come in while the round is played, and nothing else moves.

import { useEffect, useRef, useState } from "react";
import { scale, ticks } from "../Curve.tsx";
import { amount } from "../learning.ts";
import { AIM } from "./words.ts";

const DOT = 9; // pixels from the middle of a dot to the next one
const HIGH = 90; // of the dots
const SIDE = 26; // room for the first and the last amount

export function Tried({ round, profits }: { round: number; profits: number[] }) {
  const place = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState(0);
  useEffect(() => {
    const observer = new ResizeObserver(([{ contentRect }]) => setWidth(contentRect.width));
    if (place.current) observer.observe(place.current);
    return () => observer.disconnect();
  }, []);
  const [low, high, step] = scale(profits, 3);
  const x = (value: number) => SIDE + ((width - 2 * SIDE) * (value - low)) / (high - low);
  // Those that earned nearly the same stand on each other.
  const stacks = new Map<number, number>();
  const dots = profits.map((value) => {
    const column = Math.round(x(value) / DOT);
    const under = stacks.get(column) ?? 0;
    stacks.set(column, under + 1);
    return { value, column, under };
  });
  const apart = Math.min(DOT, HIGH / Math.max(...stacks.values(), 1));
  return (
    <div ref={place}>
      {width > 0 && (
        <svg
          className="tried"
          width={width}
          height={HIGH + 26}
          role="img"
          aria-label={`What was tried in round ${round}`}
        >
          <line className="grid" x1={0} x2={width} y1={HIGH + 6} y2={HIGH + 6} />
          {profits.length > 0 &&
            ticks(low, high, step).map((value) => (
              <text key={value} x={x(value)} y={HIGH + 22} textAnchor="middle">
                {amount(value, AIM, true)}
              </text>
            ))}
          {dots.map(({ value, column, under }, one) => (
            // biome-ignore lint/suspicious/noArrayIndexKey: they only come, one after the other
            <circle key={one} cx={column * DOT} cy={HIGH - under * apart} r={3.5}>
              <title>{amount(value, AIM)} a week</title>
            </circle>
          ))}
        </svg>
      )}
    </div>
  );
}
