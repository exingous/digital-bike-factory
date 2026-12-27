// Puts a network in the menu of the website on this computer, and takes it out again.

import { useState } from "react";
import { menu, type State, type Training } from "./room.ts";

type Props = {
  state: State;
  training: Training;
  generation: number; // the one that runs the factory now
  onNews: (state: State) => void;
};

export function InMenu({ state, training, generation, onNews }: Props) {
  const [problem, setProblem] = useState<string>();
  const { name, same_factory } = training;
  const there = state.in_menu.find((one) => one.training === name);
  const change = async (name: string, generation?: number) => {
    try {
      onNews(await menu(name, generation));
      setProblem(undefined);
    } catch (error) {
      setProblem(error instanceof Error ? error.message : String(error));
    }
  };
  return (
    <>
      {same_factory && there?.generation !== generation && (
        <button type="button" className="wide" onClick={() => change(name, generation)}>
          Put generation {generation} on the website
        </button>
      )}
      {state.in_menu.length > 0 && (
        <ul className="in-menu" aria-label="On the website of this computer">
          {state.in_menu.map((one) => (
            <li key={one.training}>
              <span>
                Generation {one.generation} of <b>{one.training}</b> is in the website’s menu
                {one.suits ? "" : ", but was not made for today's factory"}.
              </span>
              <button type="button" onClick={() => change(one.training)}>
                Take it out
              </button>
            </li>
          ))}
          <li>
            <small>
              Only on this computer, from the next <code>make demo</code> on.
            </small>
          </li>
        </ul>
      )}
      {problem && <p role="alert">{problem}.</p>}
    </>
  );
}
