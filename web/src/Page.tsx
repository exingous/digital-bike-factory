import { useCallback, useState } from "react";
import { clock, type Day, floorAt, numbersAt, type Side } from "./day.ts";
import { drawFloor, SIGNS, shape } from "./draw.ts";
import { Picture } from "./Picture.tsx";

const FIRST_MINUTE = 9 * 60; // of the day, counted from the opening: the evening shift is at work

export function Page({ day }: { day: Day }) {
  const [minute, setMinute] = useState(FIRST_MINUTE);
  const time = clock(day, minute);
  const expert = numbersAt(day.expert, minute);
  return (
    <>
      <main>
        <h1>The same Wednesday, run by two different brains</h1>
        <p>
          A simulated bike factory: {day.machines.length} machines, {day.workers} workers and{" "}
          {day.ordersPerDay} new orders a day. Both sides get the same orders, the same workers and
          the same breakdowns. Only who decides what to do next is different.
        </p>
        <p>
          Closest deadline first is an easy opponent. A strong one is the expert rule, known from
          research and tuned for this factory. On this day, by {time}, it has{" "}
          <strong>
            {expert.late} late {expert.late === 1 ? "order" : "orders"}
          </strong>
          , <strong>{expert.blockedHours.toFixed(1)} machine hours blocked</strong> and{" "}
          <strong>
            {expert.finished} {expert.finished === 1 ? "bike" : "bikes"} finished
          </strong>
          .
        </p>
        <div className="factories">
          {day.sides.map((side) => (
            <Factory key={side.name} day={day} side={side} minute={minute} />
          ))}
        </div>
        <ul className="signs">
          {SIGNS.map(({ text, drawing }) => (
            <li key={text}>
              <Picture label="" heightPerWidth={28 / 34} draw={drawing} />
              {text}
            </li>
          ))}
        </ul>
        <p className="small">
          This is one example: Wednesday of made-up week {day.week}, recorded from the simulator.
          The network did not learn from this week. Another week can end differently, so this is no
          general result. Bikes finished and hours blocked count from {clock(day, 0)}. Late are all
          orders that missed their deadline, also those from the days before that were still in the
          factory this morning.
        </p>
      </main>
      <div className="time">
        <output htmlFor="time">{time}</output>
        <input
          id="time"
          type="range"
          min={0}
          max={day.minutes}
          value={minute}
          aria-label="Time of day"
          aria-valuetext={time}
          onChange={(event) => setMinute(event.target.valueAsNumber)}
        />
      </div>
    </>
  );
}

function Factory({ day, side, minute }: { day: Day; side: Side; minute: number }) {
  const floor = floorAt(day, side, minute);
  const { late, blockedHours, finished } = numbersAt(side.results, minute);
  const { columns, rows } = shape(day);
  const draw = useCallback(
    (pen: CanvasRenderingContext2D, width: number) =>
      drawFloor(pen, day, floorAt(day, side, minute), width),
    [day, side, minute],
  );
  const busy = floor.machines.filter((machine) => machine.bike && machine.blockedFor === undefined);
  const blocked = floor.machines.filter((machine) => machine.blockedFor !== undefined);
  const broken = floor.machines.filter((machine) => machine.broken);
  return (
    <section>
      <h2>{side.name}</h2>
      <Picture
        label={`The factory floor at ${clock(day, minute)}: ${busy.length} machines at work, ${blocked.length} blocked, ${broken.length} broken.`}
        heightPerWidth={rows / columns}
        draw={draw}
      />
      <dl>
        <div>
          <dt>late orders</dt>
          <dd>{late}</dd>
        </div>
        <div>
          <dt>machine hours blocked</dt>
          <dd>{blockedHours.toFixed(1)}</dd>
        </div>
        <div>
          <dt>bikes finished</dt>
          <dd>{finished}</dd>
        </div>
      </dl>
    </section>
  );
}
