import type { Waits } from "./jams.ts";
import type { Factory } from "./simulator.ts";
import { duration } from "./words.ts";

const MACHINES = 5; // the first ones are enough

/** Where bikes waited the most in the whole week: the numbers of `bikefactory run`, which are also on
 * the map now. */
export function WeekPanel({ factory, waits }: { factory: Factory; waits: Waits }) {
  const list = (names: { name: string }[], minutes: number[]) =>
    names
      .map(({ name }, place) => ({ name, minutes: minutes[place] }))
      .filter(({ minutes }) => minutes > 0)
      .sort((one, other) => other.minutes - one.minutes);
  const steps = factory.areas.map(({ step }) => ({ name: `before ${step}` }));
  const areas = list([...steps, { name: "for a cart" }], [...waits.before, waits.cart]);
  const machines = list(factory.machines, waits.machines);
  const all = waits.machines.reduce((sum, minutes) => sum + minutes, 0);
  if (all === 0) return <p className="lead">In these weeks no bike ever blocked a machine.</p>;
  return (
    <>
      <p className="lead">
        In all these weeks, machines stood still for {duration(all)} because the bike on them was
        done but could not leave.
      </p>
      <Bars title="Where there was no place" rows={areas} most={areas[0].minutes} />
      <Bars
        title="Which machines stood still the longest"
        rows={machines.slice(0, MACHINES)}
        most={areas[0].minutes}
      />
      <p>
        The hours of all blocked machines added up, from the first Monday to the last day, also what
        is still to come. The same hours are on the map: at the area that was full, and at the
        machine that had to wait for it.
      </p>
    </>
  );
}

function Bars(props: { title: string; rows: { name: string; minutes: number }[]; most: number }) {
  return (
    <>
      <h3>{props.title}</h3>
      <ul className="bars">
        {props.rows.map(({ name, minutes }) => (
          <li key={name}>
            <span>{name}</span>
            <div>
              <i style={{ width: `${(100 * minutes) / props.most}%` }} />
            </div>
            <span>{duration(minutes)}</span>
          </li>
        ))}
      </ul>
    </>
  );
}
