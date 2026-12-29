// Step 2 of "My factory" (D-056): somebody learns to run it, in this browser, while the page goes on.

import { useMemo, useRef, useState, useSyncExternalStore } from "react";
import { factoryFingerprint, type PastOrders } from "../../../rust/web/pkg/bikefactory_core.js";
import { Curve } from "../Curve.tsx";
import { FileInput } from "../create/FileInput.tsx";
import type { FactoryFile } from "../create/file.ts";
import { saveFile } from "../create/keep.ts";
import { Count } from "../create/Table.tsx";
import { amount } from "../learning.ts";
import { CORES } from "./crew.ts";
import { type Learned, type Learner, type Show, type Who, whoLearns, whyNot } from "./file.ts";
import { bestOf, ROUNDS, roundsOf, type State, trainer } from "./trainer.ts";
import { Watch } from "./Watch.tsx";
import { AIM, inShort, outlook, sentence, verdict } from "./words.ts";
import "../curve.css";
import "./train.css";

const LEARNERS: { who: Who; about: string }[] = [
  {
    who: "neural network",
    about:
      "It tries 120 small changes of itself in each round, and moves towards those that earned more.",
  },
  {
    who: "genetic algorithm",
    about: "60 rivals play in each round. The best ones are mixed with each other, the others go.",
  },
];

/** `canPlay`: the factory works. `past`: the orders of the company, which say how many bikes a day.
 * `onShow`: a week of this factory can be watched. `resume`: one has just done that, and comes back. */
export function Train(props: {
  file: FactoryFile;
  past?: PastOrders;
  canPlay: boolean;
  onShow?: Show;
  resume?: Learner;
}) {
  const { file, past, canPlay, onShow, resume } = props;
  const state = useSyncExternalStore(trainer.subscribe, trainer.now);
  const factory = useMemo(
    () => (past ? { ...file, bikes_per_day: past.bikesPerDay() } : file),
    [file, past],
  );
  const { training, doing, why } = state;
  // Closed, there is nothing in it, and nothing to work out.
  const [isOpen, setOpen] = useState(resume !== undefined);
  return (
    <details
      className="train"
      open={isOpen}
      onToggle={({ currentTarget }) => setOpen(currentTarget.open)}
    >
      <summary>
        <strong>Let a computer learn to run it</strong>
        <small>{training ? inShort(state) : "It begins with nothing, and gets better"}</small>
      </summary>
      {isOpen &&
        (training ? (
          <Course {...{ state, factory, canPlay, onShow, resume }} learned={training.learned} />
        ) : (
          <Begin {...{ factory, canPlay }} />
        ))}
      {isOpen && why && (
        <p className="mistake" role="alert">
          {sentence(why)}
        </p>
      )}
      {isOpen && doing !== "nothing" && !state.isKept && (
        <p className="about">
          This browser can’t keep it for you. Save it as a file before you close the page.
        </p>
      )}
    </details>
  );
}

/** Nobody has learned yet, or somebody new shall. */
function Begin(props: { factory: FactoryFile; canPlay: boolean; onBack?: () => void }) {
  const { factory, canPlay, onBack } = props;
  const [who, setWho] = useState<Who>("neural network");
  const { training, other } = useSyncExternalStore(trainer.subscribe, trainer.now);
  const isForgotten = [training, other].some((one) => one && whoLearns(one.learned) === who);
  return (
    <>
      {onBack ? (
        <p>
          {isForgotten
            ? `This forgets what the last ${who} has learned, unless you save it first.`
            : "What has been learned so far is kept, to compare both."}
        </p>
      ) : (
        <p>
          It plays made-up weeks in your factory, again and again, and keeps what earned more. The
          first rounds are bad. All of it happens on this device, while you do other things.
        </p>
      )}
      <fieldset>
        <legend>Who learns?</legend>
        {LEARNERS.map((one) => (
          <label key={one.who}>
            <input
              type="radio"
              name="who"
              checked={one.who === who}
              onChange={() => setWho(one.who)}
            />
            <span>
              {sentence(one.who, "")}
              <small>{one.about}</small>
            </span>
          </label>
        ))}
      </fieldset>
      <Cores />
      {!canPlay && <p>First the factory has to work: see below what is missing.</p>}
      <p className="buttons">
        <button
          type="button"
          className="main"
          disabled={!canPlay}
          onClick={() => {
            trainer.begin(who, factory);
            onBack?.();
          }}
        >
          Start
        </button>
        {onBack ? (
          <button type="button" onClick={onBack}>
            Back
          </button>
        ) : (
          <Open {...{ factory, canPlay }} />
        )}
      </p>
    </>
  );
}

/** How it goes, or went. */
function Course(props: {
  state: State;
  learned: Learned;
  factory: FactoryFile;
  canPlay: boolean;
  onShow?: Show;
  resume?: Learner;
}) {
  const { state, learned, factory, canPlay, onShow, resume } = props;
  const { doing, training, part } = state;
  const { about, generations } = learned;
  const [isNew, setNew] = useState(false);
  const [isWatched, setWatched] = useState(resume !== undefined);
  const [from, setFrom] = useState(resume?.at); // the round that the large view opens with
  // It never changes while it learns. To ask Rust takes a moment.
  // biome-ignore lint/correctness/useExhaustiveDependencies: the rest of the training plays no role
  const why = useMemo(
    () => (canPlay ? whyNot(factory, learned) : undefined),
    [factory, about, canPlay],
  );
  const mark = useMemo(
    () => (canPlay ? factoryFingerprint(factory) : undefined),
    [factory, canPlay],
  );
  if (isNew) return <Begin {...{ factory, canPlay }} onBack={() => setNew(false)} />;

  const rounds = roundsOf(learned);
  const best = bestOf(learned);
  const values = generations.map(({ profit }) => profit);
  const first = rounds + 1 - values.length; // the network was judged once before the first round
  const expert = training?.expert?.profit;
  const isOver = doing === "nothing" && rounds >= ROUNDS;
  return (
    <>
      <progress max={ROUNDS} value={rounds + part} aria-label="Rounds" />
      <p>
        {best === undefined ? (
          "The first round is on its way."
        ) : (
          <>
            With the {whoLearns(learned)} your factory earns <b>{amount(values[best], AIM)}</b> a
            week
            {expert === undefined ? (
              ", in weeks that it doesn’t learn from."
            ) : (
              <>
                , with the expert rule <b>{amount(expert, AIM)}</b>. Both on the same weeks, and it
                doesn’t learn from those.
              </>
            )}
          </>
        )}
      </p>
      {best !== undefined && (
        <Curve
          aim={AIM}
          unit="round"
          first={first}
          others={expert === undefined ? [] : [{ name: "expert rule", value: expert }]}
          training={{ values, learned: values.length - 1, kept: null }}
          end={ROUNDS - first}
        />
      )}
      <button type="button" className="see" onClick={() => setWatched(true)}>
        See how it learns
      </button>
      {isWatched && training && (
        <Watch
          {...{ training, mark, state, onShow, from }}
          onClose={() => {
            setWatched(false);
            setFrom(undefined);
          }}
        />
      )}
      {best !== undefined && !isOver && <p>{outlook(values)}</p>}
      {doing === "in a test" && (
        <p>
          It is put to the test: 300 weeks that it has never seen, and the expert rule plays them
          too.
        </p>
      )}
      {doing === "nothing" && training?.test && training.test.factory === mark && (
        <p>{verdict(training.test, whoLearns(learned), why !== undefined)}</p>
      )}
      {why !== undefined && doing === "nothing" && <p className="mistake">{sentence(why)}</p>}
      {why !== undefined && doing !== "nothing" && (
        <p className="mistake">
          You have changed the factory since. It goes on in the one that it began with.
        </p>
      )}
      {!isOver && <Cores />}
      <p className="buttons">
        {doing === "learning" ? (
          <button type="button" className="main" onClick={() => trainer.pause()}>
            Pause
          </button>
        ) : (
          !isOver && (
            <button
              type="button"
              className="main"
              disabled={doing === "nothing" && (!canPlay || why !== undefined)}
              onClick={() => trainer.goOn(factory)}
            >
              Go on
            </button>
          )
        )}
        {doing !== "nothing" && (
          <button type="button" onClick={() => trainer.stop()}>
            {doing === "in a test" ? "Skip the test" : "Stop"}
          </button>
        )}
        {doing === "nothing" && best !== undefined && mark && training?.test?.factory !== mark && (
          <button type="button" onClick={() => trainer.test(factory)}>
            {why === undefined ? "Test it" : "Test it in this one"}
          </button>
        )}
        <button
          type="button"
          onClick={() => saveFile("my-training.json", `${JSON.stringify(learned)}\n`)}
        >
          Save this training
        </button>
        {doing === "nothing" && (
          <>
            <Open {...{ factory, canPlay }} />
            <button type="button" onClick={() => setNew(true)}>
              Start again
            </button>
          </>
        )}
      </p>
    </>
  );
}

/** How much of this device it may use. */
function Cores() {
  const { cores } = useSyncExternalStore(trainer.subscribe, trainer.now);
  if (CORES === 1) return null;
  return (
    <p className="cores">
      <span>
        Cores that work for it, of {CORES}
        <small>More are faster, and leave less for other programs</small>
      </span>
      <Count
        name="Cores"
        value={cores}
        least={1}
        most={CORES}
        onChange={(next) => trainer.resize(next)}
      />
    </p>
  );
}

function Open({ factory, canPlay }: { factory: FactoryFile; canPlay: boolean }) {
  const input = useRef<HTMLInputElement>(null);
  return (
    <>
      <button type="button" disabled={!canPlay} onClick={() => input.current?.click()}>
        Open a saved one
      </button>
      <FileInput
        {...{ input }}
        accept=".json,application/json"
        onOpen={async (file) => trainer.open(await file.text(), factory)}
      />
    </>
  );
}
