// For each person what they do now and what comes next, by shift and in the order of the factory file.
// Nobody is ranked, and nobody's bikes are counted (D-064). A click opens the person.

import type { Change } from "../break/changes.ts";
import { useFile } from "../break/useFile.ts";
import type { FactoryFile } from "../create/file.ts";
import { clock } from "../day.ts";
import { type Here, thingOfPerson } from "../why.ts";
import { joined } from "../words.ts";
import { type Doing, doingOf, hoursOf, type Who, waitForMechanic } from "./people.ts";
import "./live.css";

type Props = {
  here: Here;
  days: number;
  changes: Change[];
  read: () => Promise<FactoryFile>; // the whole file, which names the shifts
  onAsk: (thing: string) => void;
};

export function PeoplePanel({ here, days, changes, read, onAsk }: Props) {
  const file = useFile(read);
  if (!file) return null;
  const { workers, mechanics, numbers } = here.factory;
  // The shift of somebody who was hired: the file has no line for that person, only the hours.
  const shiftAt = (number: number) => {
    const { start, end } = hoursOf(here, { name: "", number, isMechanic: false });
    const [from, to] = [clock(here.factory, start), clock(here.factory, end)];
    const shifts = Object.entries(file.shifts as Record<string, { start: string; end: string }>);
    return shifts.find(([, hours]) => hours.start === from && hours.end === to)?.[0] ?? "";
  };
  // Who is still to be hired is not shown.
  const hasCome = (number: number) => {
    const hired = here.moves.newcomers[number - numbers.workers.length];
    return number < numbers.workers.length || (hired && here.floor.minute >= hired.from);
  };
  const all: (Who & { shift: string })[] = [
    ...workers.flatMap((name, number) => {
      if (!hasCome(number)) return [];
      const shift = file.workers[name]?.shift ?? shiftAt(number);
      return [{ name, number, isMechanic: false, shift }];
    }),
    ...mechanics.map((name, number) => {
      return { name, number, isMechanic: true, shift: file.mechanics[name].shift };
    }),
  ];
  const shifts = [...new Set(all.map(({ shift }) => shift))];
  const waiting = waitForMechanic(here);
  return (
    <div className="people">
      {waiting.length > 0 && (
        <p>
          {joined(waiting)} {waiting.length === 1 ? "waits" : "wait"} for a mechanic. Who goes there
          is not decided yet.
        </p>
      )}
      {shifts.map((shift) => {
        const people = all.filter((one) => one.shift === shift);
        const { start, end } = hoursOf(here, people[0]);
        const doing = people.map((one) => ({ ...one, ...doingOf(here, one, days, changes) }));
        const atWork = doing.some((one) => one.atWork);
        return (
          <details key={shift} open={atWork}>
            <summary>
              <strong>{shift} shift</strong>
              <small>
                {clock(here.factory, start)} to {clock(here.factory, end)}
                {atWork ? ", then home" : ", not here now"}
              </small>
            </summary>
            <ul>
              {doing.map((one) => (
                <Line key={one.name} {...one} onAsk={onAsk} />
              ))}
            </ul>
          </details>
        );
      })}
    </div>
  );
}

function Line(props: Doing & Who & { onAsk: (thing: string) => void }) {
  const { name, isMechanic, now, next, onAsk } = props;
  return (
    <li>
      <button type="button" onClick={() => onAsk(thingOfPerson(name))}>
        <strong>{name}</strong>
        <span>{isMechanic && "mechanic"}</span>
        <small>{now}</small>
        <small className="next">Next: {next}</small>
      </button>
    </li>
  );
}
