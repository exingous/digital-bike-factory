// The list of what a visitor changed, and what it did to the week.

import type { ReactNode } from "react";
import { inMoney } from "../money.ts";
import type { Factory } from "../simulator.ts";
import type { Game } from "../weeks.ts";
import { atWords, type Change } from "./changes.ts";
import { inOneSentence, outcomesOf } from "./outcome.ts";
import "./break.css";

export function WhatChanged(props: {
  factory: Factory;
  game: Game;
  changes: Change[];
  isPlaying: boolean;
  onChange: (changes: Change[]) => void;
  children: ReactNode; // what else can happen (Happens.tsx)
}) {
  const { factory, game, changes, isPlaying, onChange, children } = props;
  // `children` stay at the same place, so that they are not loaded again after the first change.
  return (
    <>
      {changes.length === 0 ? (
        <p className="lead">
          Click a machine to break it. The week then goes on from this minute, and you see what it
          costs.
        </p>
      ) : (
        <>
          <h3>What you changed</h3>
          <ul className="changed">
            {changes.map((change, place) => (
              // Two orders can be the same.
              // biome-ignore lint/suspicious/noArrayIndexKey: the sentence alone is not enough
              <li key={`${place} ${change.sentence}`}>
                <span>
                  <small>{atWords(factory, change.minute)}</small>
                  {change.words}
                </span>
                <button
                  type="button"
                  className="icon"
                  aria-label={`Take away: ${change.words}`}
                  title="Take it away"
                  onClick={() => onChange(changes.filter((other) => other !== change))}
                >
                  <svg viewBox="0 0 16 16" aria-hidden="true">
                    <path d="M4 4l8 8M12 4l-8 8" />
                  </svg>
                </button>
              </li>
            ))}
          </ul>
          <button type="button" className="ask" onClick={() => onChange([])}>
            Take all away
          </button>
          <BeforeAndAfter {...{ factory, game, isPlaying }} />
        </>
      )}
      {children}
    </>
  );
}

const LUCK = "This is one run of these weeks, so luck plays a part";

/** In one sentence, for the panel of a machine. */
export function InShort(props: { factory: Factory; game: Game; isPlaying: boolean }) {
  const { factory, game, isPlaying } = props;
  const outcomes = outcomesOf(game);
  return (
    <div className="outcome" role="status">
      {isPlaying || outcomes.length === 0 ? (
        <p>Playing the rest of the week…</p>
      ) : (
        <>
          <p className="lead">{inOneSentence(factory, outcomes)}</p>
          <p className="luck">{LUCK}.</p>
        </>
      )}
    </div>
  );
}

/** Before and after, for each who runs the factory. */
function BeforeAndAfter(props: { factory: Factory; game: Game; isPlaying: boolean }) {
  const { factory, game, isPlaying } = props;
  const outcomes = outcomesOf(game);
  if (isPlaying || outcomes.length === 0) return <InShort {...props} />;
  return (
    <div className="outcome" role="status">
      <p className="lead">{inOneSentence(factory, outcomes)}</p>
      <table>
        <caption className="hidden">At the end of all these weeks</caption>
        <thead>
          <tr>
            <th scope="col">At the end</th>
            <th scope="col">Without</th>
            <th scope="col">With</th>
          </tr>
        </thead>
        {outcomes.map(({ name, money, lateBikes }) => (
          <tbody key={name}>
            <tr className="group">
              <th colSpan={3} scope="rowgroup">
                {name[0].toUpperCase() + name.slice(1)}
              </th>
            </tr>
            <tr>
              <th scope="row">Money earned</th>
              {money.map((cents, n) => (
                // biome-ignore lint/suspicious/noArrayIndexKey: always without, then with
                <td key={n}>{inMoney(factory, cents)}</td>
              ))}
            </tr>
            <tr>
              <th scope="row">Late bikes</th>
              {lateBikes.map((bikes, n) => (
                // biome-ignore lint/suspicious/noArrayIndexKey: always without, then with
                <td key={n}>{bikes.toLocaleString("en-US")}</td>
              ))}
            </tr>
          </tbody>
        ))}
      </table>
      <p className="luck">{LUCK}: with other luck it can come out differently.</p>
    </div>
  );
}
