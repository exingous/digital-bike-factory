// The page: one training in the large place, the bar to train under it, and the list of all of them.

import { useState } from "react";
import { Bar } from "./Bar.tsx";
import { Curve } from "./Curve.tsx";
import { isNetwork, type OtherFile, type State } from "./room.ts";
import { against, amount, count, duration, lately } from "./words.ts";

type Props = { state: State; isLost: boolean; onNews: (state: State) => void };

export function TrainingRoom({ state, isLost, onNews }: Props) {
  const { aim, running, elsewhere } = state;
  const networks = state.trainings.filter(isNetwork);
  // Its name, or null for a new one. It may not have a file yet, in its first seconds.
  const [chosen, choose] = useState<string | null>(
    () => running?.name ?? networks.find((network) => network.same_factory)?.name ?? null,
  );
  const training = networks.find(({ name }) => name === chosen);
  const isRunning = running !== null && running.name === chosen;
  const isNew = training === undefined;

  return (
    <main>
      <header>
        <h1>
          Training room
          <strong>{training?.name ?? (isRunning ? running.name : "A new network")}</strong>
        </h1>
        {training && (
          <dl>
            <Fact name={`best ${aim.name}, in ${aim.unit}`}>{amount(training.result, aim)}</Fact>
            <Fact name="generations">{training.learned.toLocaleString("en")}</Fact>
            <Fact name="of training">{duration(training.seconds)}</Fact>
          </dl>
        )}
      </header>
      <p className="said">
        {training ? (
          <>
            {against(training, state)} <span>{lately(training, aim)}</span>
          </>
        ) : isRunning ? (
          "First it plays 100 weeks without knowing anything."
        ) : (
          "It starts from random numbers, and gets better only by trying."
        )}
      </p>
      <Curve state={state} training={training} running={isRunning ? running : null} />
      <Bar
        key={chosen}
        state={state}
        training={training}
        isLost={isLost}
        onNews={onNews}
        onChoose={choose}
      />
      <nav className="panel" aria-label="Trainings on this computer">
        <h2>
          Trainings on this computer <small>best {aim.name}</small>
        </h2>
        <button
          type="button"
          className="item"
          aria-pressed={isNew && !isRunning}
          onClick={() => choose(null)}
        >
          <b>+ New training</b>
        </button>
        {running && !networks.some(({ name }) => name === running.name) && (
          <button
            type="button"
            className="item"
            aria-pressed={isRunning}
            onClick={() => choose(running.name)}
          >
            <b>{running.name}</b>
            <span>
              <i className="live" /> beginning
            </span>
          </button>
        )}
        {networks.map((network) => (
          <button
            type="button"
            className="item"
            key={network.name}
            aria-pressed={network.name === chosen}
            onClick={() => choose(network.name)}
          >
            <b>{network.name}</b>
            <output>{amount(network.result, aim)}</output>
            <span>
              {(network.name === running?.name || elsewhere.includes(network.name)) && (
                <i className="live" />
              )}
              {length(network)}
              {!network.same_factory && " · another factory"}
            </span>
          </button>
        ))}
        <Others files={state.trainings.filter((file) => !isNetwork(file))} aim={aim} />
      </nav>
    </main>
  );
}

const length = ({ learned, seconds }: { learned: number; seconds: number }) =>
  `${count(learned, "generation")} · ${duration(seconds)}`;

function Fact({ name, children }: { name: string; children: string }) {
  return (
    <div>
      <dt>{name}</dt>
      <dd>{children}</dd>
    </div>
  );
}

function Others({ files, aim }: { files: OtherFile[]; aim: State["aim"] }) {
  if (files.length === 0) return null;
  return (
    <details>
      <summary>Other trainings ({files.length})</summary>
      <ul>
        {files.map((file) => (
          <li className="item" key={file.name}>
            <b>{file.name}</b>
            {file.kind === "unknown" ? (
              <span>Can’t be read as a training. {file.refused}</span>
            ) : (
              <>
                <output>{amount(file.result, aim)}</output>
                <span>
                  {file.kind} · {length(file)}
                </span>
              </>
            )}
          </li>
        ))}
      </ul>
    </details>
  );
}
