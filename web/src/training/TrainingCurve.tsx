// The curve in the training room: it grows while a network learns.

import type { ReactNode } from "react";
import { Curve } from "../Curve.tsx";
import { isNetwork, type Running, type State, type Training } from "./room.ts";

type Props = {
  state: State;
  training: Training | undefined;
  running: Running | null;
  playing?: number; // the generation that runs the factory
  onChoose: (generation: number) => void;
  children?: ReactNode; // more buttons
};

export function TrainingCurve({ state, training, running, ...props }: Props) {
  const others = (training === undefined || training.same_factory ? state.others : null) ?? [];
  const lines = others.map(({ value }) => value);
  return (
    <Curve
      title={training ? `How ${training.name} learns` : "How it learns"}
      aim={state.aim}
      {...{ others, training }}
      end={
        training
          ? endOf(training.values.length - 1, running)
          : (running?.until ?? state.usual_generations)
      }
      empty={{
        value: lines.length > 0 ? usualStart(state, lines) : undefined,
        says: running ? "Playing its first weeks" : "Its curve will grow here",
      }}
      {...props}
    />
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
