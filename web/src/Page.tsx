import { useCallback, useEffect, useMemo, useRef, useState, useSyncExternalStore } from "react";
import { BRAINS } from "./brains.ts";
import { clock, type Floor, type Numbers, numbersAt, rememberFloors, type State } from "./day.ts";
import { Legend } from "./FlatPicture.tsx";
import { Help } from "./Help.tsx";
import type { View } from "./hall/view.ts";
import { MoneyPanel } from "./MoneyPanel.tsx";
import { inMoney } from "./money.ts";
import { MINUTES_PER_DAY, resultsOf } from "./moves.ts";
import { PANEL_WIDTH, SidePanel } from "./SidePanel.tsx";
import { isCalm, SMALL_SCREEN, Stage } from "./Stage.tsx";
import type { Factory, Method } from "./simulator.ts";
import { type Time, useTime } from "./time.ts";
import type { Choice, Game, Weeks } from "./weeks.ts";

// Wednesday, far enough from the empty factory of Monday morning. Soon the evening shift comes.
const START = 2 * MINUTES_PER_DAY + 7 * 60 + 45;
// Minutes of the factory in one second.
const SPEEDS = [
  { speed: 0.25, name: "1×" },
  { speed: 1, name: "4×" },
  { speed: 4, name: "16×" },
  { speed: 16, name: "64×" },
];

/** What is counted today, next to the money. */
const COUNTED: { name: string; value: (numbers: Numbers) => string }[] = [
  { name: "bikes done today", value: ({ finished }) => String(finished) },
  { name: "orders late today", value: ({ late }) => String(late) },
];

export function Page(props: {
  factory: Factory;
  methods: Method[];
  weeks: Weeks;
  first: Game;
  hall?: Promise<typeof View>; // the 3D, if this screen can show it
}) {
  const { factory, methods, weeks, first } = props;
  const { game, wanted, choose, problem } = useGame(weeks, first);
  const { hall, lose } = useHall(props.hall);
  const view = useRef<View>(null);
  const time = useTime(START, SPEEDS[0].speed, first.week.days, factory.numbers.open_minutes);
  const { now } = time;
  const day = Math.floor(now / MINUTES_PER_DAY); // 0 is Monday
  const morning = day * MINUTES_PER_DAY;
  const [isMoneyOpen, setMoneyOpen] = useState(false);
  const { moves } = game.who;
  const floorOf = useMemo(() => rememberFloors(factory, moves), [factory, moves]);
  const both = [game.who, game.rival];
  const results = useMemo(
    () => [game.who, game.rival].map(({ moves }) => resultsOf(factory, moves, morning)),
    [factory, game, morning],
  );
  const [books, rivalBooks] = useMemo(
    () => [game.who, game.rival].map(({ booksAt }) => booksAt(now)),
    [game, now],
  );
  const label = inWords(floorOf(now), clock(factory, now - morning));

  return (
    <main
      className={`${hall === undefined ? "flat" : "in-3d"}${isMoneyOpen ? " has-panel" : ""}`}
      aria-busy={game.choice !== wanted}
    >
      <header>
        <div>
          <h1>
            This bike factory is run by{" "}
            <select
              aria-label="Who runs the factory"
              value={wanted.who}
              onChange={({ target }) => choose({ ...wanted, who: target.value })}
            >
              {methods.toReversed().map(({ name }) => (
                <option key={name} value={name}>
                  {BRAINS[name].inTitle}
                </option>
              ))}
            </select>
          </h1>
          <p>{problem ?? BRAINS[wanted.who].about}</p>
        </div>
        <table>
          <caption className="hidden">
            Until {game.week.weekdays[day]}, {clock(factory, now - morning)}
          </caption>
          <thead>
            <tr>
              <td />
              <th scope="col">earned this week</th>
              {COUNTED.map(({ name }) => (
                <th key={name} scope="col">
                  {name}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {both.map(({ method }, row) => (
              <tr key={method.name} className={row === 0 ? "runs" : "rival"}>
                <th scope="row">{method.title}</th>
                <td>
                  {row === 0 ? (
                    <button
                      type="button"
                      className="money"
                      title="What came in, and what went out"
                      aria-expanded={isMoneyOpen}
                      onClick={() => setMoneyOpen(!isMoneyOpen)}
                    >
                      {inMoney(factory, books.earned)}
                    </button>
                  ) : (
                    inMoney(factory, rivalBooks.earned)
                  )}
                </td>
                {COUNTED.map((counted) => (
                  <td key={counted.name}>{counted.value(numbersAt(results[row], now))}</td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </header>
      {isMoneyOpen && (
        <SidePanel title="The money of this week, so far" onClose={() => setMoneyOpen(false)}>
          <MoneyPanel
            {...{ factory }}
            week={game.week}
            who={{ title: game.who.method.title, books }}
            rival={{ title: game.rival.method.title, books: rivalBooks }}
          />
        </SidePanel>
      )}
      {hall === null ? (
        <div className="stage" />
      ) : (
        <Stage
          {...{ factory, moves, floorOf, books, time, label, hall, view }}
          covered={isMoneyOpen ? PANEL_WIDTH : 0}
          onLost={lose}
        />
      )}
      <footer className="panel">
        <TimeBar {...{ factory, time, day }} weekdays={game.week.weekdays} />
        <button
          type="button"
          className="more"
          title="Another made-up week, with other orders and breakdowns"
          onClick={() => choose({ ...wanted, week: weeks.after(wanted.week) })}
        >
          New week
        </button>
        {hall && <CameraButtons view={view} />}
        <Help factory={factory} week={game.week.week} isFlat={hall === undefined} />
      </footer>
      {hall === undefined && <Legend />}
    </main>
  );
}

/** The week that is shown. After a new choice the old one stays until the new one is played: about a
 * tenth of a second. */
function useGame(weeks: Weeks, first: Game) {
  const [game, setGame] = useState(first);
  const [wanted, setWanted] = useState(first.choice);
  const [problem, setProblem] = useState<string>();
  const newest = useRef(wanted);
  async function choose(next: Choice) {
    setWanted(next);
    setProblem(undefined);
    newest.current = next;
    const isWanted = () => newest.current === next;
    try {
      const played = await weeks.play(next, isWanted);
      if (played && isWanted()) setGame(played);
    } catch {
      if (!isWanted()) return;
      setWanted(game.choice);
      setProblem("This week could not be loaded. Is there a connection to the internet?");
    }
  }
  return { game, wanted, choose, problem };
}

/** The 3D comes after the rest of the page. Until then: null. If it can't come, or while the window is
 * too small for it: undefined. */
function useHall(coming?: Promise<typeof View>) {
  const [hall, setHall] = useState<typeof View | null | undefined>(coming && null);
  const lose = useCallback(() => setHall(undefined), []);
  useEffect(() => {
    // React calls a function that it is given, and a class is one: so a function that gives the class.
    coming?.then((View) => setHall(() => View), lose);
  }, [coming, lose]);
  const isSmall = useSyncExternalStore(whenItsSizeChanges, () => SMALL_SCREEN.matches);
  return { hall: isSmall ? undefined : hall, lose };
}

const whenItsSizeChanges = (tell: () => void) => {
  SMALL_SCREEN.addEventListener("change", tell);
  return () => SMALL_SCREEN.removeEventListener("change", tell);
};

function TimeBar(props: { factory: Factory; time: Time; weekdays: string[]; day: number }) {
  const { factory, time, weekdays, day } = props;
  const { open_minutes } = factory.numbers;
  const minute = time.now % MINUTES_PER_DAY;
  const now = clock(factory, minute);
  const letGo = () => time.hold(false);
  return (
    <>
      <button
        type="button"
        className="main icon"
        aria-label={time.playing ? "Pause" : "Play"}
        onClick={time.toggle}
      >
        <svg viewBox="0 0 18 18" aria-hidden="true">
          <path d={time.playing ? "M4 3h3v12H4zM11 3h3v12h-3z" : "M5 2.5v13l10.5-6.5z"} />
        </svg>
      </button>
      <div className="clock">
        <strong>{now}</strong>
        <select
          aria-label="Day"
          value={day}
          onChange={({ target }) => time.goTo(target.selectedIndex * MINUTES_PER_DAY + minute)}
        >
          {weekdays.map((name, number) => (
            <option key={name} value={number}>
              {name}
            </option>
          ))}
        </select>
      </div>
      <div className="day">
        <input
          type="range"
          min={0}
          max={open_minutes}
          value={minute}
          style={{ "--done": `${(100 * minute) / open_minutes}%` } as React.CSSProperties}
          aria-label="Time of day"
          // A screen reader reads each new text aloud, so while it plays there is one an hour.
          aria-valuetext={time.playing ? `playing, after ${now.slice(0, 2)}:00` : now}
          onChange={(event) => time.goTo(day * MINUTES_PER_DAY + event.target.valueAsNumber)}
          onPointerDown={() => time.hold(true)}
          onPointerUp={letGo}
          onPointerCancel={letGo}
          onBlur={letGo}
        />
        <div className="hours" aria-hidden="true">
          {[0, 1, 2, 3, 4].map((part) => (
            <span key={part}>{clock(factory, (part * open_minutes) / 4)}</span>
          ))}
        </div>
      </div>
      <fieldset className="choice">
        <legend className="hidden">Speed</legend>
        {SPEEDS.map(({ speed, name }) => (
          <label key={name} title={`${speed * 60} seconds of the factory in one second`}>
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
    </>
  );
}

function CameraButtons({ view }: { view: React.RefObject<View | null> }) {
  const buttons = [
    { name: "Come nearer", drawing: "M8 3v10M3 8h10", press: () => view.current?.eye.zoom(0.8) },
    { name: "Go farther", drawing: "M3 8h10", press: () => view.current?.eye.zoom(1.25) },
    {
      name: "Back to the first view",
      drawing: "M2.5 6V2.5H6M10 2.5h3.5V6M13.5 10v3.5H10M6 13.5H2.5V10",
      press: () => view.current?.eye.goHome(!isCalm()),
    },
  ];
  return (
    <div className="camera">
      {buttons.map(({ name, drawing, press }) => (
        <button
          key={name}
          type="button"
          className="icon"
          aria-label={name}
          title={name}
          onClick={press}
        >
          <svg viewBox="0 0 16 16" aria-hidden="true">
            <path d={drawing} />
          </svg>
        </button>
      ))}
    </div>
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
