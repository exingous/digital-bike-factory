// How a network got better, after each generation, with the others as lines. The point on it is the
// generation that runs the factory. An SVG, no library.
// A page that shows it imports curve.css after shared.css.

import { type PointerEvent, type ReactNode, useEffect, useId, useRef, useState } from "react";
import { type Aim, amount, type Learned, nearest, type Other } from "./learning.ts";

type Props = {
  title?: string;
  aim: Aim;
  others: Other[];
  training?: Learned; // none: only the others
  end: number; // the last generation there is room for
  unit?: string; // what the page calls a generation
  first?: number; // the number of the first one
  playing?: number; // the generation that runs the factory
  onChoose?: (generation: number) => void;
  slider?: string; // what the slider says to people who hear the page
  /** Another one that learned, to compare. `points`: where each value stands, in generations of this one. */
  beside?: { name: string; points: [generation: number, value: number][] };
  name?: string; // of the training, at the end of its line
  /** A point on each generation that can be chosen, where not all can. */
  marksKept?: boolean;
  /** While there is no training: a value to leave room for, and what to say. */
  empty?: { value?: number; says: string };
  children?: ReactNode; // more buttons
};

const TOP = 14;
const BOTTOM = 40; // room for the slider and the numbers of the generations
const LEFT = 58;
const THUMB = 9; // half of the point of the slider

export function Curve(props: Props) {
  const { title, aim, others, training, end, playing, onChoose, marksKept, empty, children } =
    props;
  const { unit = "generation", first = 0, beside, name = `last ${unit}` } = props;
  const place = useRef<HTMLDivElement>(null);
  const id = useId(); // two curves can be on a page at once
  const [{ width, height }, setSize] = useState({ width: 0, height: 0 });
  const [isClose, setClose] = useState(false);
  const [pointed, setPointed] = useState<number | null>(null);
  useEffect(() => {
    const observer = new ResizeObserver(([{ contentRect }]) => setSize(contentRect));
    if (place.current) observer.observe(place.current);
    return () => observer.disconnect();
  }, []);

  const values = training?.values ?? [];
  const lines = others.map(({ value }) => value);
  const last = values.length - 1;

  const isNarrow = width < 560;
  const key = beside && !isNarrow ? 18 : 0; // a piece of the line before each name, to tell two apart
  const right = width - (isNarrow ? 18 : 198 + key); // the names stand there
  const bottom = height - BOTTOM;
  // Close up: only around the others and the best, where a small difference can be seen.
  const canBeClose = values.length > 1 && lines.length > 0;
  const its = beside?.points.map(([, value]) => value) ?? [];
  const both = [...values, ...its];
  const shown = isClose && canBeClose ? [...lines, Math.max(...both)] : [...lines, ...both];
  if (!training && empty?.value !== undefined) shown.push(empty.value);
  const [low, high, step] = scale(shown, height / 44);
  const x = (generation: number) => LEFT + ((right - LEFT) * generation) / end;
  const y = (value: number) => bottom - ((bottom - TOP) * (value - low)) / (high - low);

  const ends = [
    ...(training ? [{ name, value: values[last], line: "network" }] : []),
    ...(beside && its.length
      ? [{ name: beside.name, value: its[its.length - 1], line: "beside" }]
      : []),
  ];
  const lined = others.map((one) => ({ ...one, line: `other ${lineOf(one.name)}` }));
  const names = apart([...lined, ...ends].map((one) => ({ ...one, at: y(one.value) })));
  const at = pointed === null || pointed > last ? null : pointed;
  const itsAt = at === null ? undefined : beside?.points.findLast(([place]) => place <= at)?.[1];
  const point = ({ clientX, currentTarget, type }: PointerEvent<SVGSVGElement>) => {
    const from = currentTarget.getBoundingClientRect().left;
    const wanted = Math.round(((clientX - from - LEFT) / (right - LEFT)) * end);
    if (training === undefined) return;
    const generation = nearest(training, wanted);
    setPointed(generation);
    if (type === "pointerdown") onChoose?.(generation);
  };

  return (
    <section className="curve" aria-label="How it learned">
      <div className="above">
        {title && <h2>{title}</h2>}
        {children}
        {canBeClose && (
          <span className="choice">
            {[false, true].map((close) => (
              <label key={String(close)}>
                <input
                  type="radio"
                  name={`${id}close`}
                  checked={isClose === close}
                  onChange={() => setClose(close)}
                />
                {close ? "Close up" : "All"}
              </label>
            ))}
          </span>
        )}
        {isNarrow && (
          <ul className="names">
            {[...lined, ...(beside ? ends : [])].map(({ name, value, line }) => (
              <li key={name}>
                <svg className="sample" viewBox="0 0 28 8" aria-hidden="true">
                  <line className={line} x1={0} x2={28} y1={4} y2={4} />
                </svg>{" "}
                {name} <b>{amount(value, aim)}</b>
              </li>
            ))}
          </ul>
        )}
      </div>
      <div className="place" ref={place}>
        {width > 0 && (
          <svg
            role="img"
            aria-label={
              training
                ? `The ${aim.name} after each of ${last} ${unit}s, from ${amount(values[0], aim)} to ${amount(values[last], aim)}`
                : `The ${aim.name} of the others`
            }
            onPointerMove={point}
            onPointerDown={point}
            onPointerLeave={() => setPointed(null)}
          >
            <clipPath id={`${id}inside`}>
              <rect x={LEFT} y={TOP - 4} width={right - LEFT + 6} height={bottom - TOP + 4} />
            </clipPath>
            {ticks(low, high, step).map((value) => (
              <g key={value}>
                <line className="grid" x1={LEFT} x2={right} y1={y(value)} y2={y(value)} />
                <text x={LEFT - 10} y={y(value) + 4} textAnchor="end">
                  {amount(value, aim, true)}
                </text>
              </g>
            ))}
            {ticks(0, end, Math.max(niceStep(end / (width / 110)), 1)).map((generation) => (
              <text key={generation} x={x(generation)} y={height - 3} textAnchor="middle">
                {generation === 0 && `${unit} `}
                {(generation + first).toLocaleString("en")}
              </text>
            ))}
            {others.map(({ name, value }) => (
              <line
                key={name}
                className={`other ${lineOf(name)}`}
                x1={LEFT}
                x2={right}
                y1={y(value)}
                y2={y(value)}
              />
            ))}
            {beside && (
              <g clipPath={`url(#${id}inside)`}>
                <polyline
                  className="beside"
                  points={beside.points
                    .map(([place, value]) => `${x(place).toFixed(1)},${y(value).toFixed(1)}`)
                    .join(" ")}
                />
              </g>
            )}
            {training && (
              <g clipPath={`url(#${id}inside)`}>
                <polyline
                  className="network"
                  points={values
                    .map((value, place) => `${x(place).toFixed(1)},${y(value).toFixed(1)}`)
                    .join(" ")}
                />
              </g>
            )}
            {marksKept &&
              training?.kept
                ?.filter((generation) => values[generation] >= low)
                .map((generation) => (
                  <circle
                    key={generation}
                    className="kept"
                    cx={x(generation)}
                    cy={y(values[generation])}
                    r={3}
                  />
                ))}
            {playing !== undefined && values[playing] !== undefined && (
              <g className="playing">
                <line
                  x1={x(playing)}
                  x2={x(playing)}
                  y1={y(Math.max(values[playing], low))}
                  y2={bottom}
                />
                {values[playing] >= low && (
                  <circle className="dot" cx={x(playing)} cy={y(values[playing])} r={5} />
                )}
              </g>
            )}
            {!isNarrow &&
              names.map(({ name, value, at, line }) => (
                <g key={name}>
                  {key > 0 && (
                    <line className={line} x1={right + 12} x2={right + 26} y1={at} y2={at} />
                  )}
                  <text className="label" x={right + 14 + key} y={at + 4}>
                    <tspan className="value">{amount(value, aim)}</tspan> {name}
                  </text>
                </g>
              ))}
            {at !== null && (
              <g className="pointed">
                <line x1={x(at)} x2={x(at)} y1={TOP} y2={bottom} />
                {values[at] >= low && (
                  <circle className="dot" cx={x(at)} cy={y(values[at])} r={5} />
                )}
              </g>
            )}
          </svg>
        )}
        {training && playing !== undefined && width > 0 && (
          <input
            type="range"
            aria-label={props.slider ?? "Generation that runs the factory"}
            aria-valuetext={`${unit} ${playing + first}, ${amount(values[playing] ?? 0, aim)}`}
            min={0}
            max={end}
            value={playing}
            style={{ left: LEFT - THUMB, width: right - LEFT + 2 * THUMB, top: bottom + 5 }}
            // With the keys, an earlier one that was not kept is jumped over.
            onChange={({ target }) => {
              const wanted = target.valueAsNumber;
              onChoose?.(nextKept(training, playing, wanted));
            }}
          />
        )}
        {at !== null && (
          <output className="pointed" style={{ left: Math.min(Math.max(x(at), 70), width - 70) }}>
            <b>{amount(values[at], aim)}</b> {unit} {(at + first).toLocaleString("en")}
            {itsAt !== undefined && ` · ${beside?.name} ${amount(itsAt, aim)}`}
          </output>
        )}
        {!training && empty && width > 0 && (
          <p className="empty">
            <span>{empty.says}</span>
          </p>
        )}
      </div>
    </section>
  );
}

/** The nearest one that was kept. One step with a key always gets somewhere. */
function nextKept(training: Learned, from: number, wanted: number): number {
  const found = nearest(training, wanted);
  if (found !== from || wanted === from) return found;
  const further = training.kept?.filter((one) => (wanted > from ? one > from : one < from)) ?? [];
  return (wanted > from ? further[0] : further.at(-1)) ?? found;
}

/** Told apart by the kind of line, not by a colour. */
const lineOf = (name: string) => (name === "expert rule" ? "dotted" : "dashed");

export function niceStep(atLeast: number): number {
  const size = 10 ** Math.floor(Math.log10(atLeast));
  return size * ([1, 2, 5].find((times) => times * size >= atLeast) ?? 10);
}

/** From below the lowest value to above the highest, in round steps. */
export function scale(values: number[], lines: number): [low: number, high: number, step: number] {
  const [lowest, highest] = values.length ? [Math.min(...values), Math.max(...values)] : [0, 1];
  const step = niceStep((highest - lowest || Math.abs(highest) || 1) / Math.max(lines, 2));
  const low = Math.floor(lowest / step) * step;
  return [low === lowest ? low - step : low, Math.ceil(highest / step + 0.1) * step, step];
}

export function ticks(from: number, to: number, step: number): number[] {
  const count = Math.floor((to - from) / step + 0.001) + 1;
  return Array.from({ length: count }, (_, place) => from + place * step);
}

/** Moves names that would cover each other. */
function apart<Name extends { at: number }>(names: Name[]): Name[] {
  const sorted = [...names].sort((a, b) => a.at - b.at);
  const moved: Name[] = [];
  for (const name of sorted) {
    const above = moved.at(-1);
    moved.push(above ? { ...name, at: Math.max(name.at, above.at + 21) } : name);
  }
  return moved;
}
