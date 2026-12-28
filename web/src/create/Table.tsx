// What the factory has, in numbers: the orders, the hall, and the machines and people for each step.

import { Fragment, useState } from "react";
import type { Factory } from "../simulator.ts";
import {
  type FactoryFile,
  hallOf,
  type Mistake,
  machinesFor,
  mechanicsIn,
  peopleIn,
  setHall,
  setMachines,
  setMechanics,
  setPeople,
  setWhoKnow,
  unreachable,
  whoKnow,
} from "./file.ts";

// So that a slip of the keyboard doesn't stop the page. A machine needs a free square anyway.
const MOST = { bikes: 5000, people: 300, machines: 200 };
/** In metres. In a larger hall one sees no machine any more, and in a smaller one there is no room to walk. */
const HALL = { length: [36, 180], width: [18, 90] } as const;

const NO_ROOM = "no square is left where another one stands out of the way of the carts";

export function Table(props: {
  file: FactoryFile;
  factory: Factory; // the same one, with the names of its machines
  mistakes: Mistake[];
  onChange: (file: FactoryFile) => void;
}) {
  const { file, factory, mistakes, onChange } = props;
  /** Why the last change went only so far: the file is as near to the wanted number as it gets. */
  const [limit, setLimit] = useState<{ of: string; why?: string; file: FactoryFile }>();
  const atLimit = (of: string) =>
    limit?.of === of &&
    limit.file === file &&
    limit.why && (
      <div role="status">
        <Why mistakes={[{ place: of, sentence: limit.why }]} />
      </div>
    );
  const shifts = Object.keys(file.shifts);
  const hall = hallOf(file);
  /** The step that a mistake is about, or its first word. */
  const about = ({ place }: Mistake) => {
    const [first, second] = place.split(".");
    return first === "steps" ? second : first;
  };
  const known = [...file.steps, "bikes_per_day", "mechanics"];
  const why = (what: string, more: Mistake[] = []) => (
    <Why mistakes={[...mistakes.filter((one) => about(one) === what), ...more]} />
  );
  const others = mistakes.filter((one) => !known.includes(about(one)) && !unreachable(one));
  /** Rust says it for each machine, with the row in the file. Here one sees where it is. */
  const cutOff = (step: string): Mistake[] => {
    const signs = mistakes.map(unreachable);
    const machines = factory.machines.filter(({ sign }) => signs.includes(sign));
    const names = machines.map(({ name }) => name).filter((name) => name.startsWith(`${step} `));
    const area = factory.areas.find((area) => area.step === step)?.sign;
    if (area !== undefined && signs.includes(area)) names.push("its waiting area");
    if (names.length === 0) return [];
    const all = new Intl.ListFormat("en").format(names);
    return [{ place: step, sentence: `the carts have no way to ${all}` }];
  };
  const columns = 2 + shifts.length;
  const row = (what: string, more?: Mistake[]) => (
    <tr className="why">
      <td colSpan={columns}>{why(what, more)}</td>
    </tr>
  );
  return (
    <>
      <div className="orders">
        <span>Bikes ordered a day</span>
        <Count
          name="Bikes ordered a day"
          value={file.bikes_per_day}
          least={1}
          most={MOST.bikes}
          step={10}
          onChange={(bikes) => onChange({ ...file, bikes_per_day: bikes })}
        />
      </div>
      {why("bikes_per_day")}
      <div className="orders">
        <span>Hall, in metres</span>
        <span className="size">
          {(["length", "width"] as const).map((side) => (
            <Count
              key={side}
              name={`${side === "length" ? "Length" : "Width"} of the hall in metres`}
              value={hall[side]}
              least={HALL[side][0]}
              most={HALL[side][1]}
              step={file.map.metres_per_square}
              onChange={(metres) => {
                const next = setHall(file, { ...hall, [side]: metres });
                setLimit({ of: "hall", ...next });
                onChange(next.file);
              }}
            />
          ))}
        </span>
      </div>
      {atLimit("hall")}
      <Why mistakes={others} />
      <table>
        <thead>
          <tr>
            <td colSpan={2} />
            <th scope="colgroup" colSpan={shifts.length}>
              People who can do it
            </th>
          </tr>
          <tr>
            <td />
            <th scope="col">Machines</th>
            {shifts.map((shift) => (
              <th key={shift} scope="col">
                {shift}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {file.steps.map((step, number) => (
            <Fragment key={step}>
              <tr>
                <th scope="row">
                  <small>{number + 1}</small> {step}
                </th>
                <td>
                  <Count
                    name={`Machines for ${step}`}
                    value={machinesFor(file, step)}
                    most={MOST.machines}
                    onChange={(wanted) => {
                      const next = setMachines(file, step, wanted);
                      const fits = machinesFor(next, step) === wanted;
                      setLimit({ of: step, why: fits ? undefined : NO_ROOM, file: next });
                      onChange(next);
                    }}
                  />
                </td>
                {shifts.map((shift) => (
                  <td key={shift}>
                    <Count
                      name={`${shift}, people who can do ${step}`}
                      value={whoKnow(file, shift, step)}
                      most={peopleIn(file, shift)}
                      onChange={(wanted) => onChange(setWhoKnow(file, shift, step, wanted))}
                    />
                  </td>
                ))}
              </tr>
              {atLimit(step) && (
                <tr className="why">
                  <td colSpan={columns}>{atLimit(step)}</td>
                </tr>
              )}
              {row(step, cutOff(step))}
            </Fragment>
          ))}
        </tbody>
        <tfoot>
          <tr>
            <th scope="row" colSpan={2}>
              People in all
            </th>
            {shifts.map((shift) => (
              <td key={shift}>
                <Count
                  name={`${shift}, people`}
                  value={peopleIn(file, shift)}
                  most={MOST.people}
                  onChange={(wanted) => onChange(setPeople(file, shift, wanted))}
                />
              </td>
            ))}
          </tr>
          <tr>
            <th scope="row" colSpan={2}>
              Mechanics
            </th>
            {shifts.map((shift) => (
              <td key={shift}>
                <Count
                  name={`${shift}, mechanics`}
                  value={mechanicsIn(file, shift)}
                  most={MOST.people}
                  onChange={(wanted) => onChange(setMechanics(file, shift, wanted))}
                />
              </td>
            ))}
          </tr>
          {row("mechanics")}
        </tfoot>
      </table>
    </>
  );
}

function Why({ mistakes }: { mistakes: Mistake[] }) {
  return mistakes.map(({ place, sentence }) => (
    <p key={place + sentence} className="mistake">
      {sentence[0].toUpperCase() + sentence.slice(1)}.
    </p>
  ));
}

/** A number with − and +, that can also be typed. It counts when the visitor is done with it. */
function Count(props: {
  name: string;
  value: number;
  least?: number;
  most: number;
  step?: number;
  onChange: (value: number) => void;
}) {
  const { name, value, least = 0, most, step = 1, onChange } = props;
  const set = (wanted: number) => {
    const next = Math.min(Math.max(Math.round(wanted), least), most);
    if (next !== value) onChange(next);
  };
  return (
    <span className="count">
      <button
        type="button"
        aria-label={`${name}: fewer`}
        disabled={value <= least}
        onClick={() => set(value - step)}
      >
        −
      </button>
      <input
        key={value} // what was typed goes when the number changes
        inputMode="numeric"
        aria-label={name}
        defaultValue={value}
        onFocus={({ target }) => target.select()}
        onKeyDown={(event) => event.key === "Enter" && event.currentTarget.blur()}
        onBlur={({ target }) => {
          const typed = Number(target.value);
          if (target.value.trim() !== "" && Number.isFinite(typed)) set(typed);
          target.value = String(value);
        }}
      />
      <button
        type="button"
        aria-label={`${name}: more`}
        disabled={value >= most}
        onClick={() => set(value + step)}
      >
        +
      </button>
    </span>
  );
}
