// Everything about the training, large (E18-S06): what it has learned until a round, how it got better, and
// what it does in a week. One slider goes over all rounds that are over.

import { useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { Curve } from "../Curve.tsx";
import { amount } from "../learning.ts";
import {
  type Kept,
  type Learned,
  type Learner,
  type Show,
  type Week,
  type Who,
  whoLearns,
} from "./file.ts";
import { Tried } from "./Tried.tsx";
import { bestOf, ROUNDS, roundsOf, type State } from "./trainer.ts";
import {
  AIM,
  inShort,
  learnedUntil,
  outlook,
  percent,
  sentence,
  verdict,
  weeksARound,
  whatIsTried,
} from "./words.ts";
import "./watch.css";

/** What a boss asks about a week, and how each is written. */
const ASKED: [name: string, key: keyof Week, written: (value: number) => string][] = [
  ["Earns in a week", "profit", (value) => amount(value, AIM)],
  ["Delivered on time", "on_time", percent],
  ["Open hours from order to done", "hours_in_factory", (value) => `${Math.round(value)} h`],
  ["Colour changes in a week", "colour_changes", (value) => Math.round(value).toLocaleString("en")],
];

/** The first round of which there is something: the network was judged before its first one. */
const firstOf = (learned: Learned) => roundsOf(learned) + 1 - learned.generations.length;

/** Whether two trainings play the same weeks, so that they can be compared. */
const isAlike = (one: Learned, other: Learned) =>
  ["factory_fingerprint", "runs_fingerprint"].every(
    (name) => one.about[name] === other.about[name],
  );

/** `mark`: the fingerprint of the factory on the page. `from`: the round to open with. */
type Props = {
  training: Kept;
  state: State;
  mark?: string;
  from?: number;
  onShow?: Show;
  onClose: () => void;
};

export function Watch({ training, state, mark, from, onShow, onClose }: Props) {
  const dialog = useRef<HTMLDialogElement>(null);
  useEffect(() => dialog.current?.showModal(), []);
  const [chosen, setChosen] = useState(from); // none: the last round, also when a new one comes
  const { learned, expert, test } = training;
  const { generations } = learned;
  const who = whoLearns(learned);
  const values = generations.map(({ profit }) => profit);
  const first = firstOf(learned);
  const latest = values.length - 1;
  const at = Math.min(chosen ?? latest, latest);
  const isOver = state.doing === "nothing" && roundsOf(learned) >= ROUNDS;
  const tested = state.doing === "nothing" && test && test.factory === mark ? test : undefined;
  // The other kind, with the same practice: so many weeks of orders, not so many rounds.
  const other =
    state.other && isAlike(learned, state.other.learned) ? state.other.learned : undefined;
  const practised = (at + first) * weeksARound(learned);
  const itsFirst = other ? firstOf(other) : 0;
  const itsPlace = other && Math.floor(practised / weeksARound(other)) - itsFirst;
  const beside = other && {
    name: whoLearns(other),
    // Where each of its rounds stands, by its weeks, on the axis of the rounds of this one.
    points: other.generations
      .map(({ profit }, index): [number, number] => [
        ((index + itsFirst) * weeksARound(other)) / weeksARound(learned) - first,
        profit,
      ])
      .filter(([place]) => place >= 0),
  };
  // The axis goes as far as anybody has come, so that the curves fill it.
  const furthest = Math.max(latest, ...(beside?.points.map(([place]) => place) ?? []));
  const end = Math.min(Math.max(10, Math.ceil(furthest / 10) * 10), ROUNDS - first);
  const columns = [
    {
      name: other ? sentence(who, "") : at + first ? `Round ${at + first}` : "At the start",
      week: generations[at],
    },
    ...(other
      ? [{ name: sentence(whoLearns(other), ""), week: other.generations[itsPlace ?? 0] }]
      : []),
    { name: "Expert rule", week: expert },
  ];
  // In the body: in the narrow panel it could not be large.
  return createPortal(
    <dialog ref={dialog} className="watching" closedby="any" onClose={onClose}>
      <form method="dialog">
        <h2>How the {who} learns</h2>
        <button type="submit">Close</button>
      </form>
      <p className="far">{inShort(state)}</p>
      {latest < 0 ? (
        <>
          <p className="said">The first round is on its way.</p>
          <Dots who={who} state={state} />
        </>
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
            end={end}
            playing={at}
            beside={beside}
            name={other && who}
            onChoose={(round) => setChosen(round === latest ? undefined : round)}
          />
          <WatchIt
            {...{ training, mark, at }}
            onShow={onShow && ((learner) => onShow(learner, () => dialog.current !== null))}
          />
          <div className="under">
            <div>
              {other && (
                <p className="practice">
                  After {practised.toLocaleString("en")} weeks of practice each
                </p>
              )}
              <Weeks columns={columns} />
              {other && !other.generations[itsPlace ?? -1] && practised > 0 && (
                <Practised who={whoLearns(other)} learned={other} />
              )}
              <p className="small">
                {generations[at].on_time === undefined
                  ? "This training was saved when only the money of a round was kept."
                  : "All played the same made-up weeks, which nobody learns from."}
              </p>
            </div>
            <div className="remarks">
              <Dots who={who} state={state} />
              {!isOver && <p>{outlook(values)}</p>}
              {tested && (
                <p>
                  Its best round is round {(bestOf(learned) ?? 0) + first}.{" "}
                  {verdict(tested, who, false)}
                </p>
              )}
              {!other && <p className="small">{hintFor(who)}</p>}
            </div>
          </div>
        </>
      )}
    </dialog>,
    document.body,
  );
}

/** One button: a week of the factory, run by it as it was after the round at this place. It only knows the
 * factory that it learned in. */
function WatchIt(props: {
  training: Kept;
  mark?: string;
  at: number;
  onShow?: (learner: Learner) => Promise<void>;
}) {
  const { training, mark, at, onShow } = props;
  const { learned } = training;
  const [isComing, setComing] = useState(false);
  const [isBroken, setBroken] = useState(false);
  if (mark !== undefined && mark !== learned.about.factory_fingerprint)
    return (
      <p className="small">
        You have changed the factory since, so you can’t watch it here: it only knows the one that
        it learned in.
      </p>
    );
  if (onShow === undefined) return null; // something in the factory can't work yet
  const after = at + firstOf(learned);
  const show = async () => {
    setComing(true);
    setBroken(false);
    const { numbers = [], weights } = learned.generations[at];
    try {
      await onShow({ who: whoLearns(learned), after, at, rule: weights ?? { numbers } });
    } catch (error) {
      console.error(error);
      setBroken(true);
    }
    setComing(false);
  };
  const as = after ? `as after round ${after}` : "before it has learned";
  return (
    <p className="watch-it">
      <button type="button" className="main" disabled={isComing} onClick={show}>
        {isComing ? "Your browser plays the week…" : `Watch it run your factory, ${as}`}
      </button>
      {isBroken && <span role="alert">This week could not be played. Please reload the page.</span>}
    </p>
  );
}

const hintFor = (who: Who) =>
  `Let ${who === "neural network" ? "a genetic algorithm" : "a neural network"} learn too, and both are shown side by side.`;

function Practised({ who, learned }: { who: Who; learned: Learned }) {
  const weeks = roundsOf(learned) * weeksARound(learned);
  return (
    <p className="small">
      The {who} has practised only {weeks.toLocaleString("en")} weeks so far.
    </p>
  );
}

function Dots({ who, state }: { who: Who; state: State }) {
  const { tries, doing } = state;
  if (tries === undefined) return null;
  const isNow = doing === "learning" || doing === "on a break";
  return (
    <section>
      <p>{whatIsTried(who, tries.of, tries.round, isNow)}</p>
      <Tried round={tries.round} profits={tries.profits} />
    </section>
  );
}

/** What each of them does in a week. */
function Weeks({ columns }: { columns: { name: string; week?: Partial<Week> }[] }) {
  return (
    <table>
      <thead>
        <tr>
          <td />
          {columns.map(({ name }) => (
            <th key={name} scope="col">
              {name}
            </th>
          ))}
        </tr>
      </thead>
      <tbody>
        {ASKED.map(([name, key, written]) => (
          <tr key={key}>
            <th scope="row">{name}</th>
            {columns.map((column) => {
              const value = column.week?.[key];
              return <td key={column.name}>{value === undefined ? "–" : written(value)}</td>;
            })}
          </tr>
        ))}
      </tbody>
    </table>
  );
}
