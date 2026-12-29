// "I have this order, what do I do with it?" One typed in, or several from a file: they come into the running
// week at the next minute.

import { useId, useRef, useState } from "react";
import { mostBikesInAnOrder, newOrdersIn } from "../../../rust/web/pkg/bikefactory_core.js";
import { type Change, isOrderDay, nextMinute } from "../break/changes.ts";
import { FileInput } from "../create/FileInput.tsx";
import type { FactoryFile } from "../create/file.ts";
import { saveFile } from "../create/keep.ts";
import { dayName } from "../day.ts";
import { MINUTES_PER_DAY } from "../moves.ts";
import type { Factory, Week } from "../simulator.ts";
import { asChange, lastBatch, type NewOrder } from "./order.ts";

const BIKES = 8;
// Working days until it is due, as long as nobody chooses another day.
const [USUAL_WAIT, RUSH_WAIT] = [10, 5];

type Props = {
  factory: Factory;
  week: Week;
  now: number;
  file: FactoryFile;
  changes: Change[];
  isPlaying: boolean;
  onAdd: (orders: Change[]) => void;
};

export function NewOrderForm(props: Props) {
  const { factory, week, now, file, changes, isPlaying, onAdd } = props;
  const id = useId();
  const input = useRef<HTMLInputElement>(null);
  const [model, setModel] = useState(factory.models[0]);
  const [colour, setColour] = useState(factory.colours[0]);
  const [bikes, setBikes] = useState(BIKES);
  const [chosen, setDue] = useState<number>(); // none: the usual wait
  const [rush, setRush] = useState(false);
  const [refused, setRefused] = useState<string[]>();
  const minute = nextMinute(factory, now, week.days);
  if (minute === undefined || !isOrderDay(week, minute)) {
    return <p>No new orders come any more in these weeks. Go back to an earlier day.</p>;
  }
  const today = Math.floor(minute / MINUTES_PER_DAY) + 1; // of the run, from 1
  const usual = today + (rush ? RUSH_WAIT : USUAL_WAIT);
  const due = Math.min(week.days, Math.max(today, chosen ?? usual));
  const batch = (lastBatch(changes) ?? 0) + 1;
  const add = (orders: NewOrder[]) =>
    onAdd(orders.map((order) => asChange(factory, order, minute, batch)));
  const open = async (table: File) => {
    const text = await table.text();
    try {
      const orders = newOrdersIn(text, file, today, week.days, factory.firstMonday);
      setRefused(undefined);
      add(orders);
    } catch (error) {
      setRefused((error as Error).message.split("\n"));
    }
  };
  const menu = (name: string, value: string, all: string[], choose: (one: string) => void) => (
    <>
      <label htmlFor={`${id}${name}`}>{name}</label>
      <select id={`${id}${name}`} value={value} onChange={({ target }) => choose(target.value)}>
        {all.map((one) => (
          <option key={one}>{one}</option>
        ))}
      </select>
    </>
  );
  return (
    <form
      className="new-order"
      onSubmit={(event) => {
        event.preventDefault();
        add([{ model, colour, bikes, due, rush }]);
      }}
    >
      <fieldset disabled={isPlaying}>
        <legend>A new order</legend>
        {menu("Model", model, factory.models, setModel)}
        {menu("Colour", colour, factory.colours, setColour)}
        <label htmlFor={`${id}bikes`}>Bikes</label>
        <input
          id={`${id}bikes`}
          type="number"
          min={1}
          max={mostBikesInAnOrder()}
          required
          value={Number.isNaN(bikes) ? "" : bikes}
          onChange={({ target }) => setBikes(target.valueAsNumber)}
        />
        <label htmlFor={`${id}due`}>Due</label>
        <select id={`${id}due`} value={due} onChange={({ target }) => setDue(Number(target.value))}>
          {Array.from({ length: week.days - today + 1 }, (_, later) => today + later).map((day) => (
            <option key={day} value={day}>
              {dayName(factory, day - 1)}
            </option>
          ))}
        </select>
        <label htmlFor={`${id}rush`}>Rush</label>
        <input
          id={`${id}rush`}
          type="checkbox"
          checked={rush}
          onChange={({ target }) => setRush(target.checked)}
        />
        <button type="submit" className="main">
          Add the order
        </button>
      </fieldset>
      <p>
        Several at once?{" "}
        <button
          type="button"
          className="ask"
          disabled={isPlaying}
          onClick={() => input.current?.click()}
        >
          Open a table (.csv)
        </button>{" "}
        <button
          type="button"
          className="ask"
          onClick={() => saveFile("new-orders.csv", example(factory))}
        >
          Get an example
        </button>
        <FileInput {...{ input }} accept=".csv,text/csv" onOpen={open} />
      </p>
      {refused && (
        <div role="alert">
          <strong>This table was not taken.</strong>
          <ul>
            {refused.slice(0, 5).map((why) => (
              <li key={why}>{why}</li>
            ))}
          </ul>
        </div>
      )}
    </form>
  );
}

/** A table as it must be. "Due" is the number of working days from today, or a date. */
function example({ models, colours }: Factory): string {
  const line = (model: number, colour: number, rest: string) =>
    `${models[model % models.length]},${colours[colour % colours.length]},${rest}`;
  const lines = [line(0, 0, "8,10,no"), line(1, 1, "3,5,yes"), line(2, 2, "4,12,no")];
  return `${["Model,Colour,Bikes,Due,Rush", ...lines].join("\n")}\n`;
}
