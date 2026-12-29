import type { ReactNode } from "react";
import { jamAt, lateIn } from "./jams.ts";
import { inMoney } from "./money.ts";
import { routeOf, type Stop } from "./route.ts";
import type { Factory } from "./simulator.ts";
import type { Played } from "./weeks.ts";
import {
  bikeIn,
  bikesOf,
  chainBehind,
  type Here,
  orderIn,
  ordersOnPaper,
  peopleAt,
  personIn,
  reasonOf,
  thingOf,
  thingOfOrder,
  thingOfPerson,
  waitingAt,
} from "./why.ts";
import {
  bikeName,
  capital,
  count,
  dueDay,
  joined,
  orderName,
  sentence,
  shortly,
  whatIsOrdered,
  when,
  whereItBegins,
  whereNow,
} from "./words.ts";

type PanelProps = {
  here: Here;
  thing: string;
  onAsk: (thing: string) => void;
  run: Played["run"];
  children?: ReactNode; // below its first sentence
};

export function titleOf({ machines, areas }: Factory, thing: string): string {
  const person = personIn(thing);
  if (person !== undefined) return person;
  const bike = bikeIn(thing);
  if (bike !== undefined) return capital(bikeName(bike));
  const order = orderIn(thing);
  if (order !== undefined) return capital(orderName(order));
  const machine = machines.find(({ sign }) => sign === thing);
  if (machine) return machine.name;
  const step = areas.findIndex(({ sign }) => sign === thing);
  return step === 0 ? "New orders" : `Waiting area before ${areas[step].step}`;
}

/** What a machine, an area, a bike or an order does at this minute, and why. */
export function ThingPanel(props: PanelProps) {
  const { here, thing } = props;
  const [bike, order] = [bikeIn(thing), orderIn(thing)];
  return (
    <>
      <p className="lead">{sentence(here, thing)}</p>
      {props.children}
      {bike !== undefined ? (
        <Route {...props} bike={bike} />
      ) : order !== undefined ? (
        <BikesOf {...props} order={order} />
      ) : (
        <Why {...props} />
      )}
    </>
  );
}

function BikesOf({ here, order, onAsk }: PanelProps & { order: number }) {
  return (
    <ul>
      {bikesOf(here.moves, order).map(({ number }) => (
        <li key={number}>
          <Ask thing={thingOf(number)} onAsk={onAsk}>
            {capital(bikeName(number))}
          </Ask>
          <span>{whereNow(here, number)}</span>
        </li>
      ))}
    </ul>
  );
}

const MOST_ORDERS = 12; // of the 250 that come on a Monday: the others are due later

/** A line for each order with a bike that nobody has started, the one that is due first first. */
function Orders({ here, onAsk }: PanelProps) {
  const { factory, moves, floor } = here;
  const orders = ordersOnPaper(moves, floor.minute);
  if (orders.length === 0) return null;
  return (
    <>
      <h3>Due first</h3>
      <ul className="orders">
        {orders.slice(0, MOST_ORDERS).map((order) => {
          const bikes = bikesOf(moves, order);
          return (
            <li key={order}>
              <Ask thing={thingOfOrder(order)} onAsk={onAsk}>
                {capital(orderName(order))}
              </Ask>
              <span>
                {whatIsOrdered(factory, bikes)}
                {bikes[0].rush && ", rush"}
              </span>
              <span>{dueDay(here, bikes[0].deadline)}</span>
            </li>
          );
        })}
      </ul>
      {orders.length > MOST_ORDERS && (
        <p>And {count(orders.length - MOST_ORDERS, "order")} that are due later.</p>
      )}
    </>
  );
}

/** Of a machine or an area: where the jam begins, what it costs, and the bikes that are here. */
function Why(props: PanelProps) {
  const { here, thing, onAsk } = props;
  const { factory, moves, floor } = here;
  const { areas, machines } = factory;
  const links = chainBehind(here, thing);
  const machine = machines.findIndex(({ sign }) => sign === thing);
  const area = areas.findIndex(({ sign }) => sign === thing);
  const reason = machine < 0 ? undefined : reasonOf(factory, moves, floor, machine);
  // The one that this machine waits for, or that this area makes.
  const step = reason?.why === "blocked" ? reason.nextStep : area;
  const jam = links.length > 0 ? jamAt(moves, step, floor.minute) : undefined;
  const steps = links.map((link) => link.step);
  const late = lateIn(floor, steps, props.run);
  const onMachine = machine < 0 ? undefined : floor.machines[machine];
  const bikes = onMachine ? [...onMachine.bikes, ...onMachine.beside] : waitingAt(floor, area);
  const names = (some: number[]) => joined(some.map((one) => machines[one].name));
  const people = machine < 0 ? [] : peopleAt(factory, floor, machine);
  return (
    <>
      {people.length > 0 && (
        <p className="bikes">
          Here now{" "}
          {people.map((name) => (
            <Ask key={name} thing={thingOfPerson(name)} onAsk={onAsk}>
              {name}
            </Ask>
          ))}
        </p>
      )}
      {area >= 0 && factory.numbers.places[area] === null && <Orders {...props} />}
      {links.length > 0 && <p className="lead">{whereItBegins(here, step)}</p>}
      {jam && (
        <p>
          Since {when(here, jam.from)} there was always a bike without a place before{" "}
          {areas[step].step}. It began with {names(jam.first)}; now{" "}
          {jam.machines.length === 1 ? "only " : `${jam.machines.length} machines wait: `}
          {names(jam.machines)}
          {jam.machines.length === 1 && " waits"}.
        </p>
      )}
      {jam && late.aDay > 0 && (
        <p>
          {capital(count(late.bikes, "late bike"))} {late.bikes === 1 ? "stands" : "stand"} in this
          jam. Each working day that {late.bikes === 1 ? "it waits" : "they wait"} costs{" "}
          {inMoney(factory, late.aDay)} more.
        </p>
      )}
      {links.map(({ step, machines: own }) => (
        <ul key={step} className="chain" aria-label={`Before ${areas[step].step}`}>
          <li>
            <Ask thing={areas[step].sign} onAsk={onAsk}>
              Before {areas[step].step}
            </Ask>
            <span>{fullness(here, step)}</span>
          </li>
          {own.map(({ machine, reason }) => (
            <li key={machine}>
              <Ask thing={machines[machine].sign} onAsk={onAsk}>
                {machines[machine].name}
              </Ask>
              <span>{shortly(here, reason)}</span>
            </li>
          ))}
        </ul>
      ))}
      {bikes.length > 0 && (
        <p className="bikes">
          Follow{" "}
          {bikes.map(({ number }) => (
            <Ask key={number} thing={thingOf(number)} onAsk={onAsk}>
              {bikeName(number)}
            </Ask>
          ))}
        </p>
      )}
    </>
  );
}

function fullness({ factory, floor }: Here, step: number): string {
  const { onPaper, slots, full } = floor.areas[step];
  const places = factory.numbers.places[step];
  if (places === null) return `${count(onPaper, "bike")} on paper`;
  const taken = slots.filter((slot) => slot !== undefined).length;
  return full ? `full, ${taken} of ${places}` : `${taken} of ${places} places taken`;
}

function Ask(props: { thing: string; onAsk: (thing: string) => void; children: ReactNode }) {
  return (
    <button type="button" className="ask" onClick={() => props.onAsk(props.thing)}>
      {props.children}
    </button>
  );
}

const MARKS: Record<Stop["is"], string> = {
  done: "M3.5 8.5l3 3 6-7",
  "in work": "M8 5v6M5 8h6",
  waits: "M8 5v6M5 8h6",
  "on its way": "M8 5v6M5 8h6",
  "to come": "",
  skipped: "M5 8h6",
};

/** The way of a bike: all steps of the factory, also those that it skips. */
function Route({ here, bike, onAsk }: PanelProps & { bike: number }) {
  const { factory, moves, floor } = here;
  const { areas, machines, models } = factory;
  const order = moves.orders[bike];
  const others = bikesOf(moves, order.of).length;
  const stops = routeOf(factory, moves, bike, floor.minute);
  const needed = stops.filter(({ is }) => is !== "skipped").length;
  const about = (stop: Stop): string => {
    switch (stop.is) {
      case "done":
        return `${machines[stop.machine].name}, ${when(here, stop.from)} to ${when(here, stop.until)}`;
      case "in work":
        return `on ${machines[stop.machine].name} since ${when(here, stop.since)}`;
      case "waits":
        return `waits since ${when(here, stop.since)}`;
      case "on its way":
        return "comes next";
      case "to come":
        return "";
      case "skipped":
        return "skips it";
    }
  };
  return (
    <>
      <p>
        {models[order.model]}, {order.colour}, due {when(here, order.deadline, "at ")}. It needs{" "}
        {needed} of the {stops.length} steps. It is{" "}
        {others === 1 ? "the only bike" : `one of the ${others} bikes`} of{" "}
        <Ask thing={thingOfOrder(order.of)} onAsk={onAsk}>
          {orderName(order.of)}
        </Ask>
        .
      </p>
      <ol className="route">
        {stops.map((stop) => (
          <li key={stop.step} className={stop.is.replaceAll(" ", "-")}>
            <svg viewBox="0 0 16 16" aria-hidden="true">
              <circle cx="8" cy="8" r="7" />
              <path d={MARKS[stop.is]} />
            </svg>
            <span>{areas[stop.step].step}</span>
            <span>{about(stop)}</span>
          </li>
        ))}
      </ol>
    </>
  );
}
