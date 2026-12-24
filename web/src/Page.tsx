import { useId, useMemo, useRef, useState } from "react";
import { clock, type Floor, floorAt, numbersAt, type State } from "./day.ts";
import { SIGNS } from "./draw.ts";
import { MINUTES_PER_DAY, type Moves, resultsOf } from "./moves.ts";
import { FloorPicture, Sign } from "./Picture.tsx";
import { canSavePaint, type Factory, type Method, type Week } from "./simulator.ts";
import { type Time, useTime } from "./time.ts";

const FIRST_MINUTE = 7 * 60 + 45; // of the day, from the opening: soon the evening shift comes
// Minutes of the factory in one second.
const SPEEDS = [
  { speed: 0.25, name: "Slow" },
  { speed: 1, name: "Normal" },
  { speed: 4, name: "Fast" },
  { speed: 16, name: "Fastest" },
];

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
  network: "A small AI that learned only by playing.",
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
  const { factory, week, methods, play, first, second, expert } = props;
  const { open_minutes } = factory.numbers;
  const time = useTime(week.morning + FIRST_MINUTE, 1, week.days, open_minutes);
  const day = Math.floor(time.now / MINUTES_PER_DAY); // 0 is Monday
  const morning = day * MINUTES_PER_DAY;
  const results = useMemo(() => resultsOf(factory, expert, morning), [factory, expert, morning]);
  const { late, blockedHours, finished } = numbersAt(results, time.now);
  const shared = { factory, methods, play, morning, time };
  return (
    <>
      <main>
        <h1>The same day in two factories: you choose who runs them</h1>
        <p>
          A simulated bike factory: {factory.machines.length} machines,{" "}
          {factory.numbers.workers.length} workers, {factory.ordersPerDay} new orders a day. Both
          sides get the same orders, workers and breakdowns: only who decides can differ.
        </p>
        <p>
          The simple rules are easy opponents. A strong one is the <strong>expert rule</strong>,
          known from research and tuned for this factory.
          <span className="expert">
            By {clock(factory, time.now - morning)} it has <strong>{late}</strong> late{" "}
            {late === 1 ? "order" : "orders"}, <strong>{blockedHours.toFixed(1)}</strong> machine
            hours blocked and <strong>{finished}</strong> {finished === 1 ? "bike" : "bikes"}{" "}
            finished.
          </span>
        </p>
        <div className="factories">
          <FactoryRunBy name="Factory 1" opening={first} {...shared} />
          <FactoryRunBy name="Factory 2" opening={second} {...shared} />
        </div>
        <ul className="signs">
          {SIGNS.map(({ text, drawing }) => (
            <li key={text}>
              <Sign draw={drawing} />
              {text}
            </li>
          ))}
        </ul>
        <p className="small">
          Between two whole minutes, only the drawing moves: the simulator counts whole minutes.
          Carts take the shortest way along the aisles, at{" "}
          {factory.numbers.carts?.metres_per_minute} metres a minute, and a square is{" "}
          {factory.numbers.carts?.map.metres_per_square} metres wide. Workers and the mechanic need
          no time to walk in this simulation, so they appear at their next machine at once. Normal
          speed shows one minute of the factory in a second, slow a quarter of a minute, fast 4 and
          fastest 16. The factory is closed from midnight to {clock(factory, 0)}, and the page skips
          these hours: only jobs and rides that have already begun are finished then.
        </p>
        <p className="small">
          This is one example: made-up week {week.week}, played by the simulator in your browser. No
          method learned from this week or was tuned on it. Another week can end differently, so
          this is no general result. Bikes finished and hours blocked count from {clock(factory, 0)}
          . Late are all orders that missed their deadline, also those from the days before that
          were still in the factory this morning. Points: an order on time wins all its points, a
          late one half of them at most, and rush orders count 3 times. In the whole week the expert
          rule wins {expert.score.toFixed(1)} of 100 points, with {expert.colourChanges} changes of
          paint colour.
        </p>
      </main>
      <TimeBar {...{ factory, time, day }} weekdays={week.weekdays} />
    </>
  );
}

function TimeBar(props: { factory: Factory; time: Time; weekdays: string[]; day: number }) {
  const { factory, time, weekdays, day } = props;
  const minute = time.now % MINUTES_PER_DAY;
  const now = clock(factory, minute);
  const letGo = () => time.hold(false);
  return (
    <div className="time">
      <button type="button" onClick={time.toggle}>
        {time.playing ? "Pause" : "Play"}
      </button>
      <span className="clock">{now}</span>
      <input
        type="range"
        min={0}
        max={factory.numbers.open_minutes}
        value={minute}
        aria-label="Time of day"
        // A screen reader reads each new text aloud, so while it plays there is one an hour.
        aria-valuetext={time.playing ? `playing, after ${now.slice(0, 2)}:00` : now}
        onChange={(event) => time.goTo(day * MINUTES_PER_DAY + event.target.valueAsNumber)}
        onPointerDown={() => time.hold(true)}
        onPointerUp={letGo}
        onPointerCancel={letGo}
        onBlur={letGo}
      />
      <select
        aria-label="Day"
        value={weekdays[day]}
        onChange={(event) => time.goTo(event.target.selectedIndex * MINUTES_PER_DAY + minute)}
      >
        {weekdays.map((name) => (
          <option key={name}>{name}</option>
        ))}
      </select>
      <fieldset className="speeds">
        <legend>Speed</legend>
        {SPEEDS.map(({ speed, name }) => (
          <label key={name}>
            <input
              type="radio"
              name="speed"
              checked={time.speed === speed}
              onChange={() => time.setSpeed(speed)}
            />
            {name}
          </label>
        ))}
      </fieldset>
    </div>
  );
}

function FactoryRunBy(props: {
  name: string;
  opening: Opening;
  factory: Factory;
  methods: Method[];
  play: Play;
  morning: number;
  time: Time;
}) {
  const { name, opening, factory, methods, play, morning, time } = props;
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
  const floorOf = useMemo(
    () => rememberLast((minute) => floorAt(factory, played, minute)),
    [factory, played],
  );
  const floor = floorOf(time.now);
  const results = useMemo(() => resultsOf(factory, played, morning), [factory, played, morning]);
  const { late, blockedHours, finished } = numbersAt(results, time.now);
  const label = inWords(floor, clock(factory, time.now - morning));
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
      </div>
      <FloorPicture {...{ factory, floorOf, time, label }} moves={played} />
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
      <div className="about">
        <p>
          {ABOUT[choice.method.name]} Whole week:{" "}
          <strong>{played.score.toFixed(1)} of 100 points</strong>,{" "}
          <strong>{played.colourChanges}</strong> colour changes.
        </p>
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
    </section>
  );
}

/** The picture for somebody who can't see it. */
function inWords({ machines, workers }: Floor, now: string): string {
  const count = (...states: State[]) =>
    machines.filter(({ state }) => states.includes(state)).length;
  const onShift = workers.filter((worker) => worker.onShift);
  const free = onShift.filter((worker) => worker.machine === undefined);
  return (
    `The factory floor at ${now}: ${count("works", "changes colour")} machines at work, ` +
    `${count("blocked")} blocked, ` +
    `${count("waits for part", "waits for mechanic", "in repair")} broken, ` +
    `${free.length} of ${onShift.length} workers free.`
  );
}

/** Asked for the same minute again, it gives the same answer without working it out. */
function rememberLast<Answer>(ask: (minute: number) => Answer): (minute: number) => Answer {
  let last: { minute: number; answer: Answer } | undefined;
  return (minute) => {
    if (last?.minute !== minute) last = { minute, answer: ask(minute) };
    return last.answer;
  };
}
