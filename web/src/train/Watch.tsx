// Everything about the training, large (E18-S06): what it has learned until a round, how it got better, and
// what it does in a week. One slider goes over all rounds that are over.

import { useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { Curve } from "../Curve.tsx";
import { amount } from "../learning.ts";
import { type Kept, type Round, type Week, whoLearns } from "./file.ts";
import { bestOf, ROUNDS, roundsOf, type State } from "./trainer.ts";
import { AIM, inShort, learnedUntil, outlook, percent, verdict } from "./words.ts";
import "./watch.css";

/** What a boss asks about a week, and how each is written. */
const ASKED: [name: string, key: keyof Week, written: (value: number) => string][] = [
  ["Earns in a week", "profit", (value) => amount(value, AIM)],
  ["Delivered on time", "on_time", percent],
  ["Open hours from order to done", "hours_in_factory", (value) => `${Math.round(value)} h`],
  ["Colour changes in a week", "colour_changes", (value) => Math.round(value).toLocaleString("en")],
];

/** `mark`: the fingerprint of the factory on the page. */
type Props = { training: Kept; state: State; mark?: string; onClose: () => void };

export function Watch({ training, state, mark, onClose }: Props) {
  const dialog = useRef<HTMLDialogElement>(null);
  useEffect(() => dialog.current?.showModal(), []);
  const [chosen, setChosen] = useState<number>(); // none: the last round, also when a new one comes
  const { learned, expert, test } = training;
  const { generations } = learned;
  const who = whoLearns(learned);
  const values = generations.map(({ profit }) => profit);
  const first = roundsOf(learned) + 1 - values.length; // the network was judged before its first round
  const latest = values.length - 1;
  const at = Math.min(chosen ?? latest, latest);
  const isOver = state.doing === "nothing" && roundsOf(learned) >= ROUNDS;
  const tested = state.doing === "nothing" && test && test.factory === mark ? test : undefined;
  // In the body: in the narrow panel it could not be large.
  return createPortal(
    <dialog ref={dialog} className="watching" closedby="any" onClose={onClose}>
      <form method="dialog">
        <h2>How the {who} learns</h2>
        <button type="submit">Close</button>
      </form>
      <p className="far">{inShort(state)}</p>
      {latest < 0 ? (
        <p className="said">The first round is on its way.</p>
      ) : (
        <>
          <p className="said">
            {learnedUntil(at + first, generations[at], at ? generations[0] : undefined, expert)}
          </p>
          <Curve
            aim={AIM}
            unit="round"
            slider="Round that is shown"
            first={first}
            others={expert ? [{ name: "expert rule", value: expert.profit }] : []}
            training={{ values, learned: latest, kept: null }}
            end={ROUNDS - first}
            playing={at}
            onChoose={(round) => setChosen(round === latest ? undefined : round)}
          />
          <div className="under">
            <Weeks round={at + first} now={generations[at]} expert={expert} />
            <div className="remarks">
              {!isOver && <p>{outlook(values)}</p>}
              {tested && (
                <p>
                  Its best round is round {(bestOf(learned) ?? 0) + first}.{" "}
                  {verdict(tested, who, false)}
                </p>
              )}
              <p className="small">
                {generations[at].on_time === undefined
                  ? "This training was saved when only the money of a round was kept."
                  : "Both played the same made-up weeks, which it doesn’t learn from."}
              </p>
            </div>
          </div>
        </>
      )}
    </dialog>,
    document.body,
  );
}

function Weeks({ round, now, expert }: { round: number; now: Round; expert?: Week }) {
  return (
    <table>
      <thead>
        <tr>
          <td />
          <th scope="col">{round ? `Round ${round}` : "At the start"}</th>
          <th scope="col">Expert rule</th>
        </tr>
      </thead>
      <tbody>
        {ASKED.map(([name, key, written]) => (
          <tr key={key}>
            <th scope="row">{name}</th>
            <td>{now[key] === undefined ? "–" : written(now[key])}</td>
            <td>{expert ? written(expert[key]) : "–"}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
