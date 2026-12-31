// What happens with the machines while the factory works: the money for them, what they cost, and the plan
// of the boss. Rust says what can't be done, and why (rust/src/changes.rs).

import { useState } from "react";
import { dayName } from "../day.ts";
import { inMoney } from "../money.ts";
import type { Factory } from "../simulator.ts";
import {
  type FactoryFile,
  type Mistake,
  type Offer,
  type Plan,
  type Planned,
  withMachines,
} from "./file.ts";
import { Count, Typed, Why } from "./Table.tsx";

const MOST_MONEY = 100_000_000; // as rust/src/format.rs
const MOST_DAYS = 1000;

export function Later(props: {
  file: FactoryFile;
  factory: Factory;
  plan: Plan;
  examples: Offer[];
  mistakes: Mistake[];
  onChange: (file: FactoryFile) => void;
}) {
  const { file, factory, plan, examples, mistakes, onChange } = props;
  const { machines_to_buy: offers = [], money_to_invest = 0 } = file;
  const [isOpen, setOpen] = useState(false);
  const isExample = offers.every((offer) =>
    examples.some((other) => JSON.stringify(other) === JSON.stringify(offer)),
  );
  const wrong = mistakes.flatMap(({ place, sentence }) => {
    const [what, id] = place.split(".");
    return what === "machines_to_buy" ? [{ place, sentence: `${id}: ${sentence}` }] : [];
  });
  const change = (offer: Offer, what: Partial<Offer>) => {
    const own = { ...offer, ...what, where_from: "typed in by the boss" };
    onChange({ ...file, machines_to_buy: offers.map((one) => (one === offer ? own : one)) });
  };
  const takeBack = (line: string) => {
    const left = plan.changes.filter((one) => one.line !== line);
    onChange(withMachines(file, left));
  };
  return (
    <>
      <div className="orders">
        <span>Money for machines, in {factory.currency}</span>
        <Count
          name="Money for machines"
          value={money_to_invest}
          most={MOST_MONEY}
          step={5000}
          onChange={(money) => onChange({ ...file, money_to_invest: money })}
        />
      </div>
      <p className="about">
        {isExample ? "The prices are examples." : "With your prices."}{" "}
        <button
          type="button"
          className="ask"
          aria-expanded={isOpen}
          onClick={() => setOpen(!isOpen)}
        >
          {isOpen ? "Close them" : "Use my prices"}
        </button>
      </p>
      {isOpen && (
        <table className="prices">
          <thead>
            <tr>
              <td />
              <th scope="col">New, {factory.currency}</th>
              <th scope="col">Sold, {factory.currency}</th>
              <th scope="col" title="Working days from the order to the delivery">
                Comes after days
              </th>
            </tr>
          </thead>
          <tbody>
            {offers.map((offer) => (
              <tr key={offer.id}>
                <th scope="row">{offer.id}</th>
                <td>
                  <Typed
                    name={`${offer.id}, price`}
                    value={offer.price}
                    least={1}
                    most={MOST_MONEY}
                    onChange={(price) => change(offer, { price })}
                  />
                </td>
                <td>
                  <Typed
                    name={`${offer.id}, sold for`}
                    value={offer.sold_for}
                    most={MOST_MONEY}
                    onChange={(sold_for) => change(offer, { sold_for })}
                  />
                </td>
                <td>
                  <Typed
                    name={`${offer.id}, days until the delivery`}
                    value={offer.there_after_working_days}
                    least={1}
                    most={MOST_DAYS}
                    onChange={(days) => change(offer, { there_after_working_days: days })}
                  />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      <Why mistakes={wrong} />
      {plan.changes.length > 0 && (
        <>
          <ul className="later" aria-label="The plan">
            {plan.changes.map((one) => {
              const { line, why, arrives } = one;
              const said = inWords(factory, one);
              return (
                <li key={line}>
                  <span>
                    {said}
                    {arrives !== null && (
                      <small>
                        {arrives > plan.days
                          ? "Comes after these weeks"
                          : `Comes on day ${arrives}`}
                      </small>
                    )}
                  </span>
                  <button
                    type="button"
                    className="icon"
                    aria-label={`Take back: ${said}`}
                    title="Take back"
                    onClick={() => takeBack(line)}
                  >
                    <svg viewBox="0 0 16 16" aria-hidden="true">
                      <path d="M4 4l8 8M12 4l-8 8" />
                    </svg>
                  </button>
                  {/* While the hall itself can't work, that comes first. */}
                  {why !== null && mistakes.length === 0 && (
                    <Why mistakes={[{ place: line, sentence: why }]} />
                  )}
                </li>
              );
            })}
          </ul>
          <p className="about">{inMoney(factory, plan.moneyLeft)} is left for machines.</p>
        </>
      )}
    </>
  );
}

/** "Day 6: buy Gear bench, $5,000" */
function inWords(factory: Factory, { line, day, verb, name, machine, price, soldFor }: Planned) {
  if (day === null) return line;
  const known = verb === "buy" || machine === null ? name : factory.machines[machine]?.name;
  const cents = verb === "buy" ? price : verb === "sell" ? soldFor : null;
  const money = cents === null ? "" : `, ${inMoney(factory, cents)}`;
  return `Day ${day}: ${verb} ${known ?? name}${money}`;
}

/** What one can do with the picked square on a later day. `offers`: it is free. */
export function OnALaterDay(props: {
  factory: Factory;
  name: string;
  days: number;
  offers?: Offer[];
  why?: string; // the last one can't be done
  chosen: { day: number; offer?: string };
  onChoose: (chosen: { day: number; offer?: string }) => void;
  onBuy: (offer: string) => void;
  onMove: () => void;
  onSell: () => void;
}) {
  const { factory, name, days, offers, why, chosen, onChoose, onBuy } = props;
  const comes = (offer: Offer) => chosen.day + offer.there_after_working_days <= days;
  const offer = offers?.find(({ id }) => id === chosen.offer) ?? offers?.find(comes) ?? offers?.[0];
  return (
    <div className="panel plan">
      <strong>{offers ? "Buy a machine" : name}</strong>
      {offers && (
        <select
          aria-label="Which machine"
          value={offer?.id}
          onChange={({ target }) => onChoose({ ...chosen, offer: target.value })}
        >
          {offers.map(({ id, price, there_after_working_days }) => (
            <option key={id} value={id}>
              {id}, {inMoney(factory, price * 100)}, in {there_after_working_days} days
            </option>
          ))}
        </select>
      )}
      <select
        aria-label="On which day"
        value={chosen.day}
        onChange={({ target }) => onChoose({ ...chosen, day: Number(target.value) })}
      >
        {Array.from({ length: days }, (_, day) => (
          <option key={dayName(factory, day)} value={day + 1}>
            Day {day + 1}, {dayName(factory, day)}
          </option>
        ))}
      </select>
      <div>
        {offer ? (
          <button type="button" className="main" onClick={() => onBuy(offer.id)}>
            Buy
          </button>
        ) : (
          <>
            <button type="button" onClick={props.onMove}>
              Move
            </button>
            <button type="button" onClick={props.onSell}>
              Sell
            </button>
          </>
        )}
      </div>
      {why && (
        <div role="alert">
          <Why mistakes={[{ place: "plan", sentence: why }]} />
        </div>
      )}
    </div>
  );
}
