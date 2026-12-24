// How a network got better, after each generation, with the others as lines. The point on it is the
// generation that runs the factory. An SVG, no library.

import { type PointerEvent, type ReactNode, useEffect, useRef, useState } from "react";
import { isNetwork, nearest, type Running, type State, type Training } from "./room.ts";
import { amount } from "./words.ts";

type Props = {
  state: State;
  training: Training | undefined;
  running: Running | null;
  playing?: number; // the generation that runs the factory
  onChoose: (generation: number) => void;
  children?: ReactNode; // more buttons
};

const TOP = 14;
const BOTTOM = 40; // room for the slider and the numbers of the generations
const LEFT = 40;
const THUMB = 9; // half of the point of the slider

export function Curve({ state, training, running, playing, onChoose, children }: Props) {
  const place = useRef<HTMLDivElement>(null);
  const [{ width, height }, setSize] = useState({ width: 0, height: 0 });
  const [isClose, setClose] = useState(false);
  const [pointed, setPointed] = useState<number | null>(null);
  useEffect(() => {
    const observer = new ResizeObserver(([{ contentRect }]) => setSize(contentRect));
    if (place.current) observer.observe(place.current);
    return () => observer.disconnect();
  }, []);

  const { aim } = state;
  const values = training?.values ?? [];
  const others = (training === undefined || training.same_factory ? state.others : null) ?? [];
  const lines = others.map(({ value }) => value);
  const last = values.length - 1;

  const isNarrow = width < 560;
  const right = width - (isNarrow ? 18 : 178); // the names stand there
  const bottom = height - BOTTOM;
  const end = training ? endOf(last, running) : (running?.until ?? state.usual_generations);
  // Close up: only around the others and the best, where a small difference can be seen.
  const canBeClose = values.length > 1 && lines.length > 0;
  const shown = isClose && canBeClose ? [...lines, Math.max(...values)] : [...lines, ...values];
  if (!training && lines.length > 0) shown.push(usualStart(state, lines));
  const [low, high, step] = scale(shown, height / 44);
  const x = (generation: number) => LEFT + ((right - LEFT) * generation) / end;
  const y = (value: number) => bottom - ((bottom - TOP) * (value - low)) / (high - low);

  const names = apart([
    ...others.map(({ name, value }) => ({ name, value, at: y(value) })),
    ...(training ? [{ name: "last generation", value: values[last], at: y(values[last]) }] : []),
  ]);
  const at = pointed === null || pointed > last ? null : pointed;
  const point = ({ clientX, currentTarget, type }: PointerEvent<SVGSVGElement>) => {
    const from = currentTarget.getBoundingClientRect().left;
    const wanted = Math.round(((clientX - from - LEFT) / (right - LEFT)) * end);
    if (training === undefined) return;
    const generation = nearest(training, wanted);
    setPointed(generation);
    if (type === "pointerdown") onChoose(generation);
  };

  return (
    <section className="curve" aria-label="How it learned">
      <div className="above">
        <h2>{training ? `How ${training.name} learns` : "How it learns"}</h2>
        {children}
        {canBeClose && (
          <span className="choice">
            {[false, true].map((close) => (
              <label key={String(close)}>
                <input
                  type="radio"
                  name="close"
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
            {others.map(({ name, value }) => (
              <li key={name}>
                <Sample kind={name} /> {name} <b>{amount(value, aim)}</b>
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
                ? `The ${aim.name} after each of ${last} generations, from ${amount(values[0], aim)} to ${amount(values[last], aim)} ${aim.unit}`
                : `The ${aim.name} of the others`
            }
            onPointerMove={point}
            onPointerDown={point}
            onPointerLeave={() => setPointed(null)}
          >
            <clipPath id="inside">
              <rect x={LEFT} y={TOP - 4} width={right - LEFT + 6} height={bottom - TOP + 4} />
            </clipPath>
            {ticks(low, high, step).map((value) => (
              <g key={value}>
                <line className="grid" x1={LEFT} x2={right} y1={y(value)} y2={y(value)} />
                <text x={LEFT - 10} y={y(value) + 4} textAnchor="end">
                  {value.toLocaleString("en", { maximumFractionDigits: 2 })}
                </text>
              </g>
            ))}
            {ticks(0, end, Math.max(niceStep(end / (width / 110)), 1)).map((generation) => (
              <text key={generation} x={x(generation)} y={height - 3} textAnchor="middle">
                {generation === 0 && "generation "}
                {generation.toLocaleString("en")}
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
            {training && (
              <g clipPath="url(#inside)">
                <polyline
                  className="network"
                  points={values
                    .map((value, place) => `${x(place).toFixed(1)},${y(value).toFixed(1)}`)
                    .join(" ")}
                />
              </g>
            )}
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
              names.map(({ name, value, at }) => (
                <text key={name} className="label" x={right + 14} y={at + 4}>
                  <tspan className="value">{amount(value, aim)}</tspan> {name}
                </text>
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
            aria-label="Generation that runs the factory"
            aria-valuetext={`generation ${playing}, ${amount(values[playing] ?? 0, aim)} ${aim.unit}`}
            min={0}
            max={end}
            value={playing}
            style={{ left: LEFT - THUMB, width: right - LEFT + 2 * THUMB, top: bottom + 5 }}
            // With the keys, an earlier one that was not kept is jumped over.
            onChange={({ target }) => {
              const wanted = target.valueAsNumber;
              onChoose(nextKept(training, playing, wanted));
            }}
          />
        )}
        {at !== null && (
          <output className="pointed" style={{ left: Math.min(Math.max(x(at), 70), width - 70) }}>
            <b>{amount(values[at], aim)}</b> generation {at.toLocaleString("en")}
          </output>
        )}
        {!training && width > 0 && (
          <p className="empty">
            <span>{running ? "Playing its first weeks" : "Its curve will grow here"}</span>
          </p>
        )}
      </div>
    </section>
  );
}

/** The nearest one that was kept. One step with a key always gets somewhere. */
function nextKept(training: Training, from: number, wanted: number): number {
  const found = nearest(training, wanted);
  if (found !== from || wanted === from) return found;
  const further = training.kept?.filter((one) => (wanted > from ? one > from : one < from)) ?? [];
  return (wanted > from ? further[0] : further.at(-1)) ?? found;
}

/** Told apart by the kind of line, not by a colour. */
const lineOf = (name: string) => (name === "expert rule" ? "dotted" : "dashed");

function Sample({ kind }: { kind: string }) {
  return (
    <svg className="sample" viewBox="0 0 28 8" aria-hidden="true">
      <line className={`other ${lineOf(kind)}`} x1={0} x2={28} y1={4} y2={4} />
    </svg>
  );
}

/** Where a network begins that knows nothing, to leave room for its curve. */
function usualStart({ trainings }: State, lines: number[]): number {
  const before = trainings.filter(isNetwork).find((one) => one.same_factory && one.from_nothing);
  return before?.values[0] ?? Math.min(...lines) - Math.abs(Math.max(...lines)) / 2;
}

/** The last generation on the page. With hours nobody knows it, so there is always some room. */
function endOf(last: number, running: Running | null): number {
  if (running?.until) return running.until;
  if (running) return Math.ceil((last + 10) / 50) * 50;
  return Math.max(last, 1);
}

function niceStep(atLeast: number): number {
  const size = 10 ** Math.floor(Math.log10(atLeast));
  return size * ([1, 2, 5].find((times) => times * size >= atLeast) ?? 10);
}

/** From below the lowest value to above the highest, in round steps. */
function scale(values: number[], lines: number): [low: number, high: number, step: number] {
  const [lowest, highest] = values.length ? [Math.min(...values), Math.max(...values)] : [0, 1];
  const step = niceStep((highest - lowest || Math.abs(highest) || 1) / Math.max(lines, 2));
  const low = Math.floor(lowest / step) * step;
  return [low === lowest ? low - step : low, Math.ceil(highest / step + 0.1) * step, step];
}

function ticks(from: number, to: number, step: number): number[] {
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
