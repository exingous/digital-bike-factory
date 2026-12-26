import { useRef } from "react";
import { clock } from "./day.ts";
import type { Factory, Method } from "./simulator.ts";

const IN_3D = [
  [
    "A bike",
    "first loose tubes, after Weld a frame. Paint gives it a colour, then come wheels, chain and saddle.",
  ],
  ["Yellow flag", "a rush order. An exclamation mark: the order is late."],
  [
    "Orange",
    "no room. A blocked machine has finished a bike that can't leave; a full area has a thick edge.",
  ],
  ["A fence", "the machine is broken. The mechanic, in a white coat, repairs one at a time."],
  ["The line in front of a machine", "how far the job is."],
  ["Outside", "the bikes that were finished today."],
];

/** What one sees, and how honest it is. */
export function Help(props: {
  factory: Factory;
  players: Method[];
  week: number;
  isFlat: boolean;
}) {
  const { factory, players, week, isFlat } = props;
  const { numbers, machines, ordersPerDay } = factory;
  const dialog = useRef<HTMLDialogElement>(null);
  return (
    <>
      <button
        type="button"
        className="icon more"
        aria-label="What am I looking at?"
        title="What am I looking at?"
        onClick={() => dialog.current?.showModal()}
      >
        ?
      </button>
      <dialog
        ref={dialog}
        className="panel"
        closedby="any" // also by a click beside it
      >
        <form method="dialog">
          <h2>What am I looking at?</h2>
          <button type="submit" className="icon" aria-label="Close">
            <svg viewBox="0 0 16 16" aria-hidden="true">
              <path d="M4 4l8 8M12 4l-8 8" />
            </svg>
          </button>
        </form>
        <p>
          A simulated bike factory: {machines.length} machines, {numbers.workers.length} workers in
          two shifts, {ordersPerDay} new orders a day. A worker can only do some of the ten steps,
          and only a few bikes can wait before each one. Whoever runs the factory decides which
          worker makes which bike next, which machine is repaired first, which orders to accept, and
          whether a machine becomes one for another step.
        </p>
        <p>
          The neural network and the genetic algorithm take all these choices themselves: no rule
          helps them.
        </p>
        {players.map(({ name, title, cant }) => cant && <p key={name}>{`${title}: ${cant}`}</p>)}
        {!isFlat && (
          <dl>
            {IN_3D.map(([sign, meaning]) => (
              <div key={sign}>
                <dt>{sign}</dt>
                <dd>{meaning}</dd>
              </div>
            ))}
          </dl>
        )}
        <p>
          Click on a machine, a waiting area or a bike in an aisle: it says what it waits for, where
          the jam begins, and which way a bike goes.
        </p>
        <h2>Is this real?</h2>
        <p>
          The factory is made up. This is made-up week {week}: your browser is playing it now, with
          the same simulator that taught the neural network. Nobody who runs the factory has met
          these weeks before. One week can end differently from another, so it proves little about
          who is better.
        </p>
        <p>
          The money counts from Monday morning. Wages and rent grow with every minute, and a late
          order costs more with each hour that begins. All other amounts count when they happen, and
          the materials of a bike when it is sold. At the end of the week a bike that is not
          finished brings nothing, and its materials are lost. All prices are made up.
        </p>
        <p>
          The other numbers count from {clock(factory, 0)}. Late are all orders that missed their
          deadline, also those of the days before that were still here this morning. In the
          simulator nobody needs time to walk: the picture shows them walking within the same
          minute. From midnight to {clock(factory, 0)} the factory is closed, and the page skips it.
        </p>
      </dialog>
    </>
  );
}
