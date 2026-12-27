// The list of all trainings on this computer.

import { amount } from "../learning.ts";
import { isNetwork, type OtherFile, type State } from "./room.ts";
import { count, duration } from "./words.ts";

type Props = { state: State; chosen: string | null; onChoose: (name: string | null) => void };

export function Trainings({ state, chosen, onChoose }: Props) {
  const { aim, running, elsewhere } = state;
  const networks = state.trainings.filter(isNetwork);
  return (
    <nav aria-label="Trainings on this computer">
      <h2>
        Trainings on this computer <small>best {aim.name}</small>
      </h2>
      <button
        type="button"
        className="item"
        aria-pressed={chosen === null}
        onClick={() => onChoose(null)}
      >
        <b>+ New training</b>
      </button>
      {running && !networks.some(({ name }) => name === running.name) && (
        <button
          type="button"
          className="item"
          aria-pressed={running.name === chosen}
          onClick={() => onChoose(running.name)}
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
          onClick={() => onChoose(network.name)}
        >
          <b>{network.name}</b>
          <output>{amount(network.result, aim)}</output>
          <span>
            {(network.name === running?.name || elsewhere.includes(network.name)) && (
              <i className="live" />
            )}
            {length(network)}
            {!network.same_factory && " · not today's factory"}
          </span>
        </button>
      ))}
      <Others files={state.trainings.filter((file) => !isNetwork(file))} aim={aim} />
    </nav>
  );
}

const length = ({ learned, seconds }: { learned: number; seconds: number }) =>
  `${count(learned, "generation")} · ${duration(seconds)}`;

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
