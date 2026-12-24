import { useCallback, useId, useRef, useState } from "react";
import { clock, floorAt, numbersAt } from "./day.ts";
import { drawFloor, SIGNS, shape } from "./draw.ts";
import type { Moves } from "./moves.ts";
import { Picture } from "./Picture.tsx";
import { canSavePaint, type Factory, type Method, type Week } from "./simulator.ts";

const FIRST_MINUTE = 9 * 60; // of the day, counted from the opening: the evening shift is at work

/** The whole week, as one method played it. */
export type Played = Moves & { score: number; colourChanges: number };
/** No answer if the week is no longer wanted before its end. */
export type Play = (
  method: Method,
  savePaint: number,
  isWanted?: () => boolean,
) => Promise<Played | undefined>;
/** Who decides in a factory when the page opens. */
export type Opening = { method: Method; played: Played };

const ABOUT: Record<string, string> = {
  "oldest-first": "A simple rule: the bike that arrived first goes first.",
  "closest-deadline": "A simple rule: the bike that is due first goes first.",
  "quickest-first": "A simple rule: the bike whose next step is the shortest goes first.",
  expert:
    "A rule from research, tuned for this factory. It weighs points, urgency, speed, colour and room.",
  genetic:
    "It weighs all it can see of a job. The weights come from trying many and keeping the best.",
  network:
    "A small AI that learned from nothing, by playing many weeks. The slider asks it to save paint too.",
};

export function Page(props: {
  factory: Factory;
  week: Week;
  methods: Method[];
  play: Play;
  first: Opening;
  second: Opening;
  expert: Played;
}) {
  const { factory, week, methods, play, first, second } = props;
  const [minute, setMinute] = useState(FIRST_MINUTE);
  const time = clock(factory, minute);
  const expert = numbersAt(props.expert.results, minute);
  const shared = { factory, methods, play, minute };
  return (
    <>
      <main>
        <h1>The same {week.weekday} in two factories: you choose who runs them</h1>
        <p>
          A simulated bike factory: {factory.machines.length} machines,{" "}
          {factory.numbers.workers.length} workers and {factory.ordersPerDay} new orders a day. Both
          factories get the same orders, the same workers and the same breakdowns. Only who decides
          what to do next can differ.
        </p>
        <p>
          The simple rules are easy opponents. A strong one is the expert rule, known from research
          and tuned for this factory. On this day, by {time}, the expert rule has{" "}
          <strong>
            {expert.late} late {expert.late === 1 ? "order" : "orders"}
          </strong>
          , <strong>{expert.blockedHours.toFixed(1)} machine hours blocked</strong> and{" "}
          <strong>
            {expert.finished} {expert.finished === 1 ? "bike" : "bikes"} finished
          </strong>
          . In the whole week it wins <strong>{props.expert.score.toFixed(1)} of 100 points</strong>{" "}
          with {props.expert.colourChanges} changes of paint colour.
        </p>
        <div className="factories">
          <FactoryRunBy name="Factory 1" opening={first} {...shared} />
          <FactoryRunBy name="Factory 2" opening={second} {...shared} />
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
          This is one example: {week.weekday} of made-up week {week.week}, played by the simulator
          in your browser. No method learned from this week or was tuned on it. Another week can end
          differently, so this is no general result. Bikes finished and hours blocked count from{" "}
          {clock(factory, 0)}. Late are all orders that missed their deadline, also those from the
          days before that were still in the factory this morning. Points: an order on time wins all
          its points, a late one half of them at most, and rush orders count 3 times.
        </p>
      </main>
      <div className="time">
        <output htmlFor="time">{time}</output>
        <input
          id="time"
          type="range"
          min={0}
          max={factory.numbers.open_minutes}
          value={minute}
          aria-label="Time of day"
          aria-valuetext={time}
          onChange={(event) => setMinute(event.target.valueAsNumber)}
        />
      </div>
    </>
  );
}

function FactoryRunBy(props: {
  name: string;
  opening: Opening;
  factory: Factory;
  methods: Method[];
  play: Play;
  minute: number;
}) {
  const { name, opening, factory, methods, play, minute } = props;
  const id = useId();
  const [choice, setChoice] = useState({ method: opening.method, savePaint: 0 });
  // Until the week of a new choice is played, the page shows the one before, and dims it.
  const [{ played, by }, setShown] = useState({ played: opening.played, by: choice });
  const newest = useRef(choice);
  async function choose(next: typeof choice) {
    setChoice(next);
    newest.current = next;
    const isWanted = () => newest.current === next;
    const week = await play(next.method, next.savePaint, isWanted);
    if (week !== undefined && isWanted()) setShown({ played: week, by: next });
  }
  const floor = floorAt(factory, played, minute);
  const { late, blockedHours, finished } = numbersAt(played.results, minute);
  const { columns, rows } = shape(factory);
  const draw = useCallback(
    (pen: CanvasRenderingContext2D, width: number) =>
      drawFloor(pen, factory, floorAt(factory, played, minute), width),
    [factory, played, minute],
  );
  const busy = floor.machines.filter((machine) => machine.bike && machine.blockedFor === undefined);
  const blocked = floor.machines.filter((machine) => machine.blockedFor !== undefined);
  const broken = floor.machines.filter((machine) => machine.broken);
  return (
    <section aria-label={name} aria-busy={by !== choice}>
      <div className="brain">
        <h2>
          <label htmlFor={`${id}who`}>{name} is run by</label>
        </h2>
        <select
          id={`${id}who`}
          value={choice.method.name}
          onChange={({ target }) => choose({ ...choice, method: methods[target.selectedIndex] })}
        >
          {methods.map((method) => (
            <option key={method.name} value={method.name}>
              {method.title}
            </option>
          ))}
        </select>
        {canSavePaint(choice.method) && (
          <div className="paint">
            <label htmlFor={`${id}paint`}>Save paint</label>
            <input
              id={`${id}paint`}
              type="range"
              min={0}
              max={1}
              step={0.1}
              value={choice.savePaint}
              onChange={({ target }) => choose({ ...choice, savePaint: target.valueAsNumber })}
            />
            <output htmlFor={`${id}paint`}>{choice.savePaint}</output>
          </div>
        )}
      </div>
      <p>{ABOUT[choice.method.name]}</p>
      <Picture
        label={`The factory floor at ${clock(factory, minute)}: ${busy.length} machines at work, ${blocked.length} blocked, ${broken.length} broken.`}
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
      <p>
        The whole week: <strong>{played.score.toFixed(1)} of 100 points</strong>,{" "}
        <strong>{played.colourChanges}</strong> changes of paint colour.
      </p>
    </section>
  );
}
