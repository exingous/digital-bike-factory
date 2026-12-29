// The orders of now in one list: the newest first, a part of them by state, or one by its number. A click
// follows an order through the factory.

import { useMemo, useState } from "react";
import { type Here, thingOfOrder } from "../why.ts";
import { capital, dueDay, howFar, orderName, whatIsOrdered, when } from "../words.ts";
import { found, type Line, linesOf, type State, stateAt } from "./orders.ts";

const MORE = 8; // hundreds come in a week: not all at once
const STATES: { state?: State; name: string }[] = [
  { name: "All" },
  { state: "late", name: "Late" },
  { state: "in work", name: "In work" },
  { state: "not started", name: "Not started" },
  { state: "done", name: "Done" },
];

export function OrderList({ here, onAsk }: { here: Here; onAsk: (thing: string) => void }) {
  const { minute } = here.floor;
  const lines = useMemo(() => linesOf(here.moves), [here.moves]);
  const [wanted, setWanted] = useState<State>();
  const [digits, setDigits] = useState("");
  const [shown, setShown] = useState(MORE);
  const counts = new Map<State | undefined, number>();
  const chosen: Line[] = [];
  for (const line of lines) {
    const state = stateAt(line, minute);
    if (state === undefined) continue;
    counts.set(state, (counts.get(state) ?? 0) + 1);
    counts.set(undefined, (counts.get(undefined) ?? 0) + 1);
    if (wanted === undefined || state === wanted) chosen.push(line);
  }
  const list = digits ? found(lines, digits, minute) : chosen;
  return (
    <section className="now-orders" aria-label="Orders of now">
      <h3>Orders of now</h3>
      <input
        type="search"
        inputMode="numeric"
        aria-label="Find an order by its number"
        placeholder="Find by number"
        value={digits}
        onChange={({ target }) => {
          setDigits(target.value.replace(/\D/g, ""));
          setShown(MORE);
        }}
      />
      {!digits && (
        <fieldset className="choice">
          <legend className="hidden">Which orders</legend>
          {STATES.map(({ state, name }) => (
            <label key={name}>
              <input
                type="radio"
                name="orders-state"
                checked={wanted === state}
                onChange={() => {
                  setWanted(state);
                  setShown(MORE);
                }}
              />
              {name} <span>{counts.get(state) ?? 0}</span>
            </label>
          ))}
        </fieldset>
      )}
      {list.length === 0 ? (
        <p>{digits ? "No order with this number has come yet." : "No such order now."}</p>
      ) : (
        <ul>
          {list.slice(0, shown).map((line) => (
            <li key={line.order}>
              <button type="button" onClick={() => onAsk(thingOfOrder(line.order))}>
                <strong>{capital(orderName(line.order))}</strong>
                <span>
                  {whatIsOrdered(here.factory, line.bikes)}
                  {line.bikes[0].rush && ", rush"}
                </span>
                <small>{howItStands(here, line)}</small>
              </button>
            </li>
          ))}
        </ul>
      )}
      {list.length > shown && (
        <button type="button" className="ask" onClick={() => setShown(shown + 3 * MORE)}>
          Show more ({list.length - shown} left)
        </button>
      )}
    </section>
  );
}

function howItStands(here: Here, line: Line): string {
  const { bikes, done, deadline } = line;
  const { minute } = here.floor;
  const state = stateAt(line, minute);
  if (state === "done") {
    return `Finished ${when(here, done, "at ")}${done > deadline ? ", too late" : ""}`;
  }
  const due =
    state === "late"
      ? `Late, was due ${when(here, deadline, "at ")}`
      : `Due ${dueDay(here, deadline)}`;
  return `${due} · ${howFar(bikes, minute)}`;
}
