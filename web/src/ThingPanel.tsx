import type { ReactNode } from "react";
import { jamAt, lateIn } from "./jams.ts";
import { inMoney } from "./money.ts";
import { routeOf, type Stop } from "./route.ts";
import type { Factory, Week } from "./simulator.ts";
import { bikeIn, chainBehind, type Here, reasonOf, thingOf, waitingAt } from "./why.ts";
import {
  bikeName,
  capital,
  count,
  joined,
  sentence,
  shortly,
  when,
  whereItBegins,
} from "./words.ts";

type PanelProps = {
  here: Here;
  week: Week;
  thing: string;
  onAsk: (thing: string) => void;
};

export function titleOf({ machines, areas }: Factory, thing: string): string {
  const bike = bikeIn(thing);
  if (bike !== undefined) return capital(bikeName(bike));
  const machine = machines.find(({ sign }) => sign === thing);
  if (machine) return machine.name;
  const step = areas.findIndex(({ sign }) => sign === thing);
  return step === 0 ? "New orders" : `Waiting area before ${areas[step].step}`;
}

/** What a machine, an area or a bike does at this minute, and why. */
export function ThingPanel(props: PanelProps) {
  const { here, thing } = props;
  const bike = bikeIn(thing);
  return (
    <>
      <p className="lead">{sentence(here, thing)}</p>
      {bike === undefined ? <Why {...props} /> : <Route {...props} bike={bike} />}
    </>
  );
}

/** Of a machine or an area: where the jam begins, what it costs, and the bikes that are here. The
 * network's own reasons for its choices (E06-S05) can follow it. */
function Why({ here, week, thing, onAsk }: PanelProps) {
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
  const late = lateIn(factory, week, floor, steps);
  const onMachine = machine < 0 ? undefined : floor.machines[machine];
  const bikes =
    machine < 0
      ? waitingAt(floor, area)
      : [onMachine?.bike, onMachine?.beside].filter((bike) => bike !== undefined);
  const names = (some: number[]) => joined(some.map((one) => machines[one].name));
  return (
    <>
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
      {jam && late.anHour > 0 && (
        <p>
          {capital(count(late.orders, "late order"))} {late.orders === 1 ? "stands" : "stand"} in
          this jam. Each hour that {late.orders === 1 ? "it waits" : "they wait"} costs{" "}
          {inMoney(factory, late.anHour)} more.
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
  if (places === null) return count(onPaper, "new order");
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
function Route({ here, week, bike }: PanelProps & { bike: number }) {
  const { factory, moves, floor } = here;
  const { areas, machines, models } = factory;
  const order = week.orders[bike];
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
        {models[order.model]}
        {order.quantity > 1 && ` (${order.quantity} together)`}, {week.colours[order.colour]}, due{" "}
        {when(here, order.deadline, "at ")}. It needs {needed} of the {stops.length} steps.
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
