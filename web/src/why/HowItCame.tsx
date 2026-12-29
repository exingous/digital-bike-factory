// The network drawn with the real signals of one choice (E06-S05): a quiet link, and the dialog that it
// opens. What is drawn is measured in Rust (rust/src/why/drawn.rs), place.ts says where.

import { useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import type { Factory } from "../simulator.ts";
import { bikeName } from "../words.ts";
import type { Drawing, Possible } from "./ask.ts";
import { FACTS } from "./names.ts";
import { onTheWay, place, type Wire } from "./place.ts";
import { jobInWords } from "./words.ts";
import "./network.css";

type Props = { factory: Factory; best: Possible[]; drawings: Drawing[]; options: number };

export function HowItCame(props: Props) {
  const [isOpen, setOpen] = useState(false);
  return (
    <p>
      <button type="button" className="how" onClick={() => setOpen(true)}>
        See how the network came to it
      </button>
      {isOpen && createPortal(<Dialog {...props} onClose={() => setOpen(false)} />, document.body)}
    </p>
  );
}

// Less wide than this, the lines could not be followed: then there is a list with bars instead.
const WIDE_ENOUGH = 560;

function Dialog({ factory, best, drawings, options, onClose }: Props & { onClose: () => void }) {
  const dialog = useRef<HTMLDialogElement>(null);
  const box = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState(0);
  useEffect(() => {
    dialog.current?.showModal();
    const watch = new ResizeObserver(([{ contentRect }]) => setWidth(contentRect.width));
    if (box.current) watch.observe(box.current);
    return () => watch.disconnect();
  }, []);
  const [shown, setShown] = useState(0); // the job that is drawn
  const [job, drawing] = [best[shown], drawings[shown]];
  const allJobs = `all ${options} possible jobs, on average`;
  const isWide = width >= WIDE_ENOUGH;
  return (
    <dialog ref={dialog} className="network" closedby="any" onClose={onClose}>
      <form method="dialog">
        <h2>How the network came to it</h2>
        <button type="submit">Close</button>
      </form>
      {isWide ? (
        <>
          <p>
            Read from left to right: a solid line speaks for the job, a dashed line against it, and
            the thicker a line is, the more it counts.
          </p>
          <p className="keys" aria-hidden="true">
            <Key adds={1}>for the job</Key>
            <Key adds={-1}>against it</Key>
          </p>
        </>
      ) : (
        <p>What the network looked at for this job. The longer a bar, the more it counts.</p>
      )}
      <fieldset>
        <legend>Pick a job to see how the network weighed it</legend>
        {best.map(({ bike, worker, machine, points }, at) => (
          <label key={`${bike} ${worker} ${machine}`}>
            <input type="radio" name="drawn" checked={at === shown} onChange={() => setShown(at)} />
            <span>{bikeName(bike)}</span>
            <b>{Math.round(points)}</b>
            <small>
              {factory.workers[worker]}, {factory.machines[machine].name}
            </small>
          </label>
        ))}
      </fieldset>
      <p className="job">
        {jobInWords(factory, job)}
        {shown === 0 ? ": the job that the network chose." : ": another job that was possible."}
      </p>
      <div ref={box}>
        {isWide && <Picture {...{ drawing, allJobs, width }} points={Math.round(job.points)} />}
        {!isWide && <Listed {...{ drawing, allJobs }} />}
      </div>
      <p className="note">
        {isWide
          ? "The circles in the middle are the network’s units, small sums of what they are given. They have no names: in training the network found by itself what each one weighs. Only the strongest lines are drawn. A line says"
          : "Only the strongest are shown. A bar says"}{" "}
        what adds to this job’s points: something that is the same for every job can add a lot and
        still not be why this one won.
      </p>
      {isWide && (
        <details>
          <summary>The same in words</summary>
          <Listed {...{ drawing, allJobs }} />
        </details>
      )}
    </dialog>
  );
}

function Key({ adds, children }: { adds: number; children: string }) {
  return (
    <span>
      <svg width="28" height="8" aria-hidden="true">
        <path className={adds > 0 ? "for" : "against"} d="M0 4H28" strokeWidth="2.5" />
      </svg>
      {children}
    </span>
  );
}

type Drawn = { drawing: Drawing; allJobs: string; width: number; points: number };

function Picture({ drawing, allJobs, width, points }: Drawn) {
  const [pointed, setPointed] = useState<string>();
  const at = place(drawing, width, allJobs);
  const wires = at.wires.flat();
  const way = pointed === undefined ? undefined : onTheWay(wires, pointed);
  const most = Math.max(...wires.map(({ adds }) => Math.abs(adds)));
  const isOff = ({ from, to }: Wire) => way !== undefined && !(way.has(from) && way.has(to));
  const pointAt = (part: string) => ({
    onPointerEnter: () => setPointed(part),
    onPointerLeave: () => setPointed(undefined),
  });
  return (
    <div className="picture" aria-hidden="true">
      <div className="columns">
        <span className="left" style={{ width: at.labelWidth }}>
          What it looked at
        </span>
        <span style={{ left: at.columns[0] }}>Inside the network</span>
        <span style={{ left: at.columns[1] }}>This job</span>
      </div>
      <div style={{ position: "relative", height: at.height }}>
        <svg width={at.width} height={at.height} aria-hidden="true">
          {at.wires.map((layer, depth) => (
            // biome-ignore lint/suspicious/noArrayIndexKey: there are always three
            <g key={depth} className="layer">
              {layer.map((wire) => (
                <path
                  key={`${wire.from} ${wire.to}`}
                  className={`${wire.adds > 0 ? "for" : "against"}${isOff(wire) ? " off" : ""}`}
                  strokeWidth={1.2 + (5.8 * Math.abs(wire.adds)) / most}
                  d={wire.path}
                />
              ))}
            </g>
          ))}
          {[...at.inputs, ...at.units].map(({ key, x, y }) => (
            <circle
              key={key}
              cx={x}
              cy={y}
              r={key.startsWith("u") || key.startsWith("v") ? 8 : 3.5}
              className={way && !way.has(key) ? "off" : ""}
              {...pointAt(key)}
            />
          ))}
        </svg>
        {at.headings.map(({ y, words }) => (
          <span key={words} className="group" style={{ top: y, width: at.labelWidth }}>
            {words}
          </span>
        ))}
        {at.inputs.map(({ key, words, y }) => (
          <span
            key={key}
            className={`seen${way && !way.has(key) ? " off" : ""}`}
            style={{ top: y - at.row / 2, width: at.labelWidth, height: at.row }}
            {...pointAt(key)}
          >
            {words}
          </span>
        ))}
        <span className="total" style={{ left: at.score.x, top: at.score.y }}>
          <b>{points}</b> points
        </span>
      </div>
    </div>
  );
}

/** The same without the network: what it looked at, and how much each thing added in all. For whoever
 * can't see the drawing, and for a narrow screen. */
function Listed({ drawing, allJobs }: { drawing: Drawing; allJobs: string }) {
  const all = drawing.facts.map(({ name, adds }) => ({ words: FACTS[name] ?? name, adds }));
  if (drawing.toSecond.some(({ from }) => from === null)) {
    all.push({ words: allJobs, adds: drawing.average });
  }
  all.sort((one, other) => Math.abs(other.adds) - Math.abs(one.adds));
  const most = Math.abs(all[0]?.adds ?? 0);
  return [true, false].map((isFor) => {
    const these = all.filter(({ adds }) => adds > 0 === isFor);
    return (
      these.length > 0 && (
        <div key={String(isFor)} className="listed">
          <h3>{isFor ? "For this job" : "Against this job"}, the strongest first</h3>
          <ol>
            {these.map(({ words, adds }) => (
              <li key={words}>
                {words}
                <i
                  className={isFor ? "for" : "against"}
                  style={{ width: `${(100 * Math.abs(adds)) / most}%` }}
                />
              </li>
            ))}
          </ol>
        </div>
      )
    );
  });
}
