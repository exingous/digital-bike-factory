// What else can happen in the running week: somebody goes home, or rush orders come in.

import { useState } from "react";
import type { FactoryFile } from "../create/file.ts";
import { MINUTES_PER_DAY } from "../moves.ts";
import type { Factory, Week } from "../simulator.ts";
import { type Change, goesHome, isGone, nextMinute, rushOrders, rushWait } from "./changes.ts";
import { useFile } from "./useFile.ts";
import "./break.css";

const HOW_MANY = [5, 10, 25]; // rush orders, to choose from
const USUAL = 10;

type Props = {
  factory: Factory;
  week: Week;
  now: number;
  read: () => Promise<FactoryFile>;
  changes: Change[];
  isPlaying: boolean;
  onHappen: (change: Change, file: FactoryFile) => void;
};

export function Happens(props: Props) {
  const { factory, week, now, read, changes, isPlaying, onHappen } = props;
  const file = useFile(read);
  const [orders, setOrders] = useState(USUAL);
  const [chosen, setChosen] = useState<string>();
  if (file === undefined) return null;
  const minute = nextMinute(factory, now, week.days);
  if (minute === undefined) return <p>The last day is over, so nothing happens any more.</p>;
  // Orders come until the day of the last one. Then only the last bikes are finished.
  const last = week.orders.reduce((latest, { release }) => Math.max(latest, release), 0);
  const isOrderDay = Math.floor(minute / MINUTES_PER_DAY) <= Math.floor(last / MINUTES_PER_DAY);
  const here = (names: string[]) => names.filter((name) => !isGone(changes, name, minute));
  const [mechanics, workers] = [file.mechanics, file.workers].map((all) => here(Object.keys(all)));
  const name = [...mechanics, ...workers].find((one) => one === chosen) ?? mechanics[0];
  const person = name ?? workers[0];
  return (
    <fieldset className="happens" disabled={isPlaying}>
      <legend>Or let something else happen</legend>
      <label htmlFor="rush">Rush orders</label>
      <select id="rush" value={orders} onChange={({ target }) => setOrders(Number(target.value))}>
        {HOW_MANY.map((number) => (
          <option key={number} value={number}>
            {number} more
          </option>
        ))}
      </select>
      <button
        type="button"
        className="framed"
        disabled={!isOrderDay}
        onClick={() => onHappen(rushOrders(factory, orders, minute), file)}
      >
        Add them
      </button>
      <small>
        {isOrderDay ? `Due in ${rushWait(file)} working days.` : "No new orders come any more."}
      </small>
      <label htmlFor="home">Send home</label>
      <select id="home" value={person} onChange={({ target }) => setChosen(target.value)}>
        {[
          { label: "Mechanics", names: mechanics },
          { label: "Workers", names: workers },
        ].map(({ label, names }) => (
          <optgroup key={label} label={label}>
            {names.map((one) => (
              <option key={one}>{one}</option>
            ))}
          </optgroup>
        ))}
      </select>
      <button
        type="button"
        className="framed"
        disabled={person === undefined}
        onClick={() => onHappen(goesHome(factory, person, minute), file)}
      >
        For today
      </button>
      <small>A bike in hand is still finished, and the day is paid.</small>
    </fieldset>
  );
}

/** In the panel of one person. */
export function SendHome(props: Omit<Props, "week"> & { days: number; name: string }) {
  const { factory, days, now, read, changes, isPlaying, onHappen, name } = props;
  const file = useFile(read);
  const minute = nextMinute(factory, now, days);
  if (file === undefined || minute === undefined) return null;
  if (isGone(changes, name, minute)) return <p className="sent">{name} is sent home for today.</p>;
  return (
    <button
      type="button"
      className="framed"
      disabled={isPlaying}
      onClick={() => onHappen(goesHome(factory, name, minute), file)}
    >
      Send {name} home for today
    </button>
  );
}
