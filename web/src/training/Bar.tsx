// Below the trainings: what to train and for how long, or how far it is and the button to stop.

import { type FormEvent, useState } from "react";
import { isNetwork, type Running, type State, start, stop, type Training } from "./room.ts";
import { count, duration } from "./words.ts";

type Props = {
  state: State;
  training: Training | undefined; // undefined: a new one
  isLost: boolean;
  onNews: (state: State) => void;
  onChoose: (name: string | null) => void;
};

export function Bar({ state, training, isLost, onNews, onChoose }: Props) {
  const [problem, setProblem] = useState<string | null>(null);
  const [isAsking, setAsking] = useState(false);
  const { running, elsewhere, ended } = state;

  const send = async (order: Promise<State>) => {
    setAsking(true);
    setProblem(null);
    try {
      const news = await order;
      onNews(news);
      if (news.running) onChoose(news.running.name);
    } catch (error) {
      setProblem(error instanceof Error ? error.message : String(error));
    }
    setAsking(false);
  };

  if (isLost)
    return (
      <section className="train">
        <p role="alert">
          <b>The program behind this page has stopped, and so has any training.</b> What was
          finished is kept. To go on: <code>uv run bikefactory studio</code>
        </p>
      </section>
    );
  if (running)
    return (
      <section className="train">
        <Progress
          running={running}
          training={state.trainings.filter(isNetwork).find(({ name }) => name === running.name)}
        />
        <button
          type="button"
          className="main"
          disabled={isAsking}
          title="Its finished generations are kept"
          onClick={() => send(stop())}
        >
          Stop
        </button>
        {problem && <p role="alert">{problem}</p>}
      </section>
    );
  if (elsewhere.length > 0)
    return (
      <section className="train">
        <p>
          <b>{elsewhere.join(" and ")}</b> is in training from a terminal or another window. Only
          one at a time, so here you can only watch.
        </p>
      </section>
    );
  return (
    <section className="train">
      {ended && (
        <p role="status" className={ended.how}>
          {endOf(ended, state)}
        </p>
      )}
      {training?.refused ? (
        <p>
          <b>This one can’t go on.</b> {training.refused}.
        </p>
      ) : (
        <Order
          state={state}
          training={training}
          isAsking={isAsking}
          onOrder={(order) => send(start(order))}
        />
      )}
      {problem && <p role="alert">{problem}.</p>}
    </section>
  );
}

function endOf({ name, how, problem }: NonNullable<State["ended"]>, state: State): string {
  const file = state.trainings.filter(isNetwork).find((training) => training.name === name);
  if (!file) return `${name} ended before it had played its first weeks. ${problem ?? ""}`;
  const kept = count(file.learned, "generation");
  if (how === "finished") return `${name} is done, with ${kept}.`;
  if (how === "stopped") return `${name} was stopped, with ${kept}.`;
  return `${name} ended with ${kept}. ${problem}.`;
}

function Progress({ running, training }: { running: Running; training: Training | undefined }) {
  const learned = training?.learned ?? 0;
  const { until, seconds, seconds_passed, seconds_left, learned_before } = running;
  const done =
    until === null
      ? seconds_passed / (seconds ?? 1)
      : (learned - learned_before) / (until - learned_before);
  const left =
    seconds_left === null
      ? "The time left is known after the first generation"
      : seconds_left < 1
        ? "The last generation"
        : `${duration(seconds_left)} left`;
  return (
    <div className="progress">
      <p>
        <b>{running.name}</b> has{" "}
        {until === null
          ? count(learned, "generation")
          : `${learned.toLocaleString("en")} of ${count(until, "generation")}`}
      </p>
      <p>
        {left}, on {count(running.cores, "core")}
      </p>
      <progress value={Math.min(done, 1)} aria-label="How far it is" />
      <small>
        You can close this page: it goes on as long as the program in the terminal runs, and waits
        while the computer sleeps.
      </small>
    </div>
  );
}

type OrderProps = {
  state: State;
  training: Training | undefined;
  isAsking: boolean;
  onOrder: (order: Parameters<typeof start>[0]) => void;
};

function Order({ state, training, isAsking, onOrder }: OrderProps) {
  const [name, setName] = useState(() => newName(state, training));
  const [by, setBy] = useState<"generations" | "hours">("generations");
  const [generations, setGenerations] = useState(training ? "50" : `${state.usual_generations}`);
  const [hours, setHours] = useState("1");
  const [cores, setCores] = useState(state.cores.usual);
  const needsName = training === undefined || training.becomes_a_copy;

  const order = (event: FormEvent) => {
    event.preventDefault();
    const length = by === "hours" ? { hours: Number(hours) } : { generations: Number(generations) };
    onOrder({ go_on: training?.name ?? null, name, cores, ...length });
  };
  return (
    <form onSubmit={order}>
      {needsName && (
        <label className="name">
          {training ? "Go on in a copy called" : "Name"}
          <input
            className="field"
            value={name}
            onChange={(event) => setName(event.target.value)}
            required
            maxLength={40}
            spellCheck={false}
            autoComplete="off"
          />
        </label>
      )}
      <fieldset>
        <legend>{training ? "Train it further, for" : "Train for"}</legend>
        {by === "hours" ? (
          <input
            type="number"
            className="field number"
            aria-label="Hours"
            value={hours}
            onChange={(event) => setHours(event.target.value)}
            min={0.01}
            max={999}
            step="any"
            required
          />
        ) : (
          <input
            type="number"
            className="field number"
            aria-label="Generations"
            value={generations}
            onChange={(event) => setGenerations(event.target.value)}
            min={1}
            max={1_000_000}
            required
          />
        )}
        <span className="choice">
          {(["generations", "hours"] as const).map((unit) => (
            <label key={unit}>
              <input type="radio" name="by" checked={by === unit} onChange={() => setBy(unit)} />
              {unit}
            </label>
          ))}
        </span>
      </fieldset>
      <label>
        Cores
        <select value={cores} onChange={(event) => setCores(Number(event.target.value))}>
          {Array.from({ length: state.cores.most }, (_, place) => place + 1).map((number) => (
            <option key={number} value={number}>
              {number} of {state.cores.most}
            </option>
          ))}
        </select>
      </label>
      <button type="submit" className="main" disabled={isAsking}>
        {isAsking ? "Starting" : "Start"}
      </button>
      <small>{guess(state, training, by, Number(by === "hours" ? hours : generations))}</small>
    </form>
  );
}

function newName({ trainings }: State, training: Training | undefined): string {
  const names = new Set(trainings.map(({ name }) => name.toLowerCase()));
  const wish = training ? training.name.replaceAll(/[^\p{L}\p{N}_-]+/gu, "-") : "network";
  for (let number = training ? 2 : 1; ; number++)
    if (!names.has(`${wish}-${number}`.toLowerCase())) return `${wish}-${number}`;
}

/** How long it takes, or how far it gets, if it goes as the last time. */
function guess(state: State, training: Training | undefined, by: string, asked: number): string {
  const last = [training, ...state.trainings.filter(isNetwork)].find(
    (one) => one?.same_factory && one.took.length > 0,
  );
  if (last === undefined || !(asked > 0)) return "";
  const lately = last.took.slice(-10);
  const usual = lately.reduce((sum, seconds) => sum + seconds, 0) / lately.length;
  if (!(usual > 0)) return "";
  const pace = `${last.name} took ${usual.toFixed(1)} s a generation, so this`;
  return by === "hours"
    ? `${pace} is about ${count(Math.ceil((asked * 3600) / usual), "generation")}.`
    : `${pace} takes about ${duration(asked * usual)}.`;
}
