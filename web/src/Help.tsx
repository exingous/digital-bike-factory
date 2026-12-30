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
  isMine: boolean; // the visitor made this factory
  cartRule?: string; // today's (words.ts)
}) {
  const { factory, players, week, isFlat, isMine, cartRule } = props;
  const { numbers, machines, bikesPerDay, luck } = factory;
  const onAverage = luck.orders_vary
    ? " on average, in busy times more and in quiet ones fewer"
    : "";
  const isPast = factory.firstMonday !== undefined;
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
          two shifts, orders for {bikesPerDay} bikes a day{onAverage}.{" "}
          {!isPast &&
            "An order is up to a dozen equal bikes, due in one to three weeks. Most orders come on a Monday, and the factory has to take them all. "}
          A worker can only do some of the ten steps, and only a few bikes can wait before each one.{" "}
          {numbers.large_machines &&
            "A large machine takes several bikes at once, and some need several people. "}
          Whoever runs the factory decides which worker makes which bike next, which machine is
          repaired first, and whether a machine becomes one for another step.
          {numbers.stock &&
            " It also orders the material, early enough and not too much: what comes too late stops the work, and too much costs room and money."}
          {numbers.seasonal && " For a busy week it can ask for seasonal people."}
          {numbers.lessons && " It can let one person teach another one a step."}
          {cartRule && ` ${cartRule}`}
        </p>
        {players.map(
          ({ name, title, cant, waits }) =>
            cant !== undefined && (
              <p key={name}>
                {`${title}: ${cant || "It takes all these choices itself."} ${waits ?? ""}`}
              </p>
            ),
        )}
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
          {isPast
            ? `The factory and the orders are yours. How long each job takes and what breaks is made up: luck number ${week}. After the last order come the days to finish them. `
            : `${isMine ? "The factory is yours, its orders are made up." : "The factory is made up."} These are the made-up weeks number ${week}: three weeks of new orders, and then the days to finish them. `}
          Your browser is playing them now, with the same simulator that taught the neural network.
          Nobody who runs the factory has met them before. Other {isPast ? "luck" : "weeks"} can end
          differently, so this proves little about{" "}
          {isMine ? "how good a factory is" : "who is better"}.
        </p>
        <p>
          The money counts from the first Monday morning. Wages and rent grow with every minute that
          the factory is open, until the last bike is finished: who is done earlier pays less. A
          late bike costs more with each working day that begins. All other amounts count when they
          happen, and the materials of a bike when it is sold. At the very end a bike that is not
          finished brings nothing, and its materials are lost. All prices are made up.
        </p>
        <p>
          The other numbers count from {clock(factory, 0)}. Late are all bikes that missed their
          deadline, also those of the days before that were still here this morning. In the
          simulator nobody needs time to walk: the picture shows them walking within the same
          minute. From midnight to {clock(factory, 0)} the factory is closed, and the page skips it.
        </p>
      </dialog>
    </>
  );
}
