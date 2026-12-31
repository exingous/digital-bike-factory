import { lazy, Suspense, useMemo, useRef, useState } from "react";
import { aboutNow, BRAINS } from "./brains.ts";
import { BreakIt } from "./break/BreakIt.tsx";
import type { Change } from "./break/changes.ts";
import { Happens, SendHome } from "./break/Happens.tsx";
import { InShort, WhatChanged } from "./break/WhatChanged.tsx";
import type { FactoryFile } from "./create/file.ts";
import { clock, dayName, type Floor, rememberFloors, type State } from "./day.ts";
import { Legend } from "./FlatPicture.tsx";
import { about, SIZES, type Size, STARTS } from "./factories.ts";
import { focusOn, heatOf, WAREHOUSE } from "./focus.ts";
import { Help } from "./Help.tsx";
import type { View } from "./hall/view.ts";
import { waitsOf } from "./jams.ts";
import { OrdersPanel } from "./live/OrdersPanel.tsx";
import { PeoplePanel } from "./live/PeoplePanel.tsx";
import { MoneyPanel } from "./MoneyPanel.tsx";
import { factoryAt, MINUTES_PER_DAY } from "./moves.ts";
import { PersonPanel } from "./person/PersonPanel.tsx";
import { ReputationPanel } from "./ReputationPanel.tsx";
import { type About, Results } from "./Results.tsx";
import { reputationAt } from "./reputation.ts";
import { NotLoaded, PANEL_WIDTH, SidePanel } from "./SidePanel.tsx";
import { isCalm, Stage } from "./Stage.tsx";
import { StockPanel } from "./StockPanel.tsx";
import { type Factory, type Method, OtherVersion } from "./simulator.ts";
import { ThingPanel, titleOf } from "./ThingPanel.tsx";
import { type Time, useTime } from "./time.ts";
import { Claim } from "./tour/Claim.tsx";
import { Tour } from "./tour/Tour.tsx";
import { type Coming, useHall } from "./useHall.tsx";
import { WeekPanel } from "./WeekPanel.tsx";
import type { Choice, Game, Played, Weeks } from "./weeks.ts";
import { WhyThisOne } from "./why/WhyThisOne.tsx";
import { bikeIn, orderIn, personIn } from "./why.ts";
import { capital, cartRuleAt } from "./words.ts";

// Wednesday of the second week: the factory is full, and what was bought for the start is earned back. Soon the
// evening shift comes.
export const START = 7 * MINUTES_PER_DAY + 7 * 60 + 45;
// Minutes of the factory in one second.
const SPEEDS = [
  { speed: 0.25, name: "1×" },
  { speed: 1, name: "4×" },
  { speed: 4, name: "16×" },
  { speed: 16, name: "64×" },
];

/** What the panel at the side is about. `thing`: a machine, an area or a bike (why.ts). */
type Open =
  | { what: About | "waits" | "learning" | "final" | "changed" | "orders" | "people" }
  | { what: "thing"; thing: string };

// Only for those who open it.
const LearningPanel = lazy(() =>
  import("./LearningPanel.tsx").catch(() => ({ default: () => <NotLoaded /> })),
);
const FinalPanel = lazy(() =>
  import("./FinalPanel.tsx").catch(() => ({ default: () => <NotLoaded /> })),
);

export function Page(props: {
  factory: Factory;
  methods: Method[];
  weeks: Weeks;
  first: Game;
  file: () => Promise<FactoryFile>; // the whole factory file
  hall?: Coming; // the 3D, if this screen can show it
  /** Opens the page where somebody puts a factory together, with this button. `isShown`: it is that one
   * that plays here, from the first Monday morning on. */
  /** `runBy`: who has learned to run it, and how far, if it is not the expert rule. */
  mine?: { isShown: boolean; button: string; runBy?: string; open: () => void };
  /** Which of the two factories of the website it is, or will be as soon as its weeks are played. */
  site: {
    size: Size;
    isComing: boolean;
    problem?: string;
    goTo: (size: Size, week: number) => void;
  };
}) {
  const { methods, weeks, first, mine, site } = props;
  const { game, wanted, choose, problem } = useGame(weeks, first);
  const { hall, lose, note } = useHall(props.hall);
  const view = useRef<View>(null);
  // One sees the own factory fill up, from the first day with an order.
  const [firstOrder] = first.week.orders;
  const firstDay = Math.floor((firstOrder?.release ?? 0) / MINUTES_PER_DAY) * MINUTES_PER_DAY;
  const start = mine?.isShown ? firstDay : START;
  const isPast = props.factory.firstMonday !== undefined;
  const { open_minutes } = props.factory.numbers;
  const time = useTime(start, SPEEDS[0].speed, first.week.days, open_minutes);
  const { now } = time;
  const day = Math.floor(now / MINUTES_PER_DAY); // 0 is the first Monday
  const morning = day * MINUTES_PER_DAY;
  const [open, setOpened] = useState<Open>();
  const setOpen = (next?: Open) => {
    // Another generation stays, also to click on its machines. The trained network is the usual one.
    const { moment } = wanted;
    if (open?.what === "learning" && moment?.generation === moment?.learning.published)
      choose({ ...wanted, moment: undefined });
    setOpened(next);
  };
  const close = () => setOpen(undefined);
  const ask = (thing: string) =>
    setOpen(thing === WAREHOUSE ? { what: "stock" } : { what: "thing", thing });
  const { moves } = game.who;
  const factory = factoryAt(moves, now);
  const floorOf = useMemo(() => rememberFloors(factory, moves), [factory, moves]);
  const players = useMemo(() => {
    const player = ({ method, moves, booksAt, warehouseAt, reputation }: Played) => ({
      title: method.title,
      moves,
      books: booksAt(now),
      warehouse: warehouseAt(now),
      reputation: reputation && reputationAt(props.factory, reputation, now),
    });
    return game.rival ? [player(game.who), player(game.rival)] : [player(game.who)];
  }, [game, now, props.factory]);
  const [{ books, warehouse }] = players;
  const waits = useMemo(() => waitsOf(factory, moves), [factory, moves]);
  const here = { factory, moves, floor: floorOf(now), warehouse };
  const focus = useMemo(() => {
    if (open?.what === "waits") return heatOf(factory, waits);
    if (open?.what !== "thing") return undefined;
    return focusOn({ factory, moves, floor: floorOf(now) }, open.thing);
  }, [open, factory, moves, waits, floorOf, now]);
  const person = open?.what === "thing" ? personIn(open.thing) : undefined;
  // "Why this one?" for a machine or a bike.
  const why = (thing: string) => (
    <WhyThisOne
      key={`${thing} ${game.choice.week} ${game.who.method.name}`}
      {...{ here, thing }}
      start={game.start}
      who={game.who.method}
      expert={methods.find(({ name }) => name === "expert")}
    />
  );
  const playerCalled = (who: string) => methods.find(({ name }) => name === who) ?? game.who.method;
  const changes = wanted.changes ?? [];
  const whoRunsIt = (
    <select
      aria-label="Who runs the factory"
      data-tour="who"
      value={wanted.who}
      onChange={({ target }) => {
        if (open?.what === "learning") close();
        choose({ ...wanted, who: target.value, moment: undefined });
      }}
    >
      {methods.toReversed().map(({ name }) => (
        <option key={name} value={name}>
          {BRAINS[name].inTitle}
        </option>
      ))}
    </select>
  );
  const isPlayingChanges = game.choice.changes !== wanted.changes;
  const change = (next: Change[], file = wanted.file, at?: number) => {
    choose({ ...wanted, changes: next, file });
    // One sees it happen at once, also while the factory stands still.
    if (at !== undefined) time.goTo(at);
  };
  const happen = (one: Change, file: FactoryFile) => change([...changes, one], file, one.minute);
  const happening = {
    ...{ factory, now, changes, read: props.file },
    ...{ isPlaying: isPlayingChanges, onHappen: happen },
  };
  const askedMachine =
    open?.what === "thing" ? factory.machines.findIndex(({ sign }) => sign === open.thing) : -1;
  // What it brings is about the trained network, not about how it was on the way there.
  const { moment } = game.choice;
  const gain =
    moment && moment.generation !== moment.learning.published
      ? undefined
      : playerCalled("network").gain;
  const label = inWords(floorOf(now), clock(factory, now - morning));
  const cartRule = cartRuleAt(moves, now);

  return (
    <main
      className={`${hall === undefined ? "flat" : "in-3d"}${open ? " has-panel" : ""}`}
      aria-busy={game.choice !== wanted || site.isComing}
    >
      <header>
        <div>
          {mine?.isShown ? (
            <h1>
              My bike factory
              {mine.runBy
                ? ` is run by ${mine.runBy}`
                : methods.length > 1 && <> is run by {whoRunsIt}</>}
            </h1>
          ) : (
            <h1>
              This{" "}
              <select
                aria-label="Which factory"
                value={site.size}
                onChange={({ target }) => site.goTo(target.value as Size, wanted.week)}
              >
                {SIZES.map(({ size, inTitle }) => (
                  <option key={size} value={size}>
                    {inTitle}
                  </option>
                ))}
              </select>{" "}
              is run by{" "}
              {site.isComing || methods.length === 1 ? (
                <strong>{BRAINS[about(site.size).first].inTitle}</strong>
              ) : (
                whoRunsIt
              )}
            </h1>
          )}
          <p>
            {problem ??
              site.problem ??
              (mine?.isShown ? (
                aboutMine(game, isPast, mine.runBy !== undefined)
              ) : site.isComing ? (
                STARTS
              ) : site.size === "mega" ? (
                `It has orders for ${props.factory.bikesPerDay.toLocaleString("en-US")} bikes a day. No neural network has learned here yet.`
              ) : wanted.who === "network" ? (
                <>
                  {aboutNow(playerCalled("network"), moment)}{" "}
                  {gain && <Claim {...{ factory, gain }} />}{" "}
                  <button
                    type="button"
                    className="ask"
                    title="See how it learned"
                    data-tour="learned"
                    aria-expanded={open?.what === "learning"}
                    onClick={() =>
                      setOpen(open?.what === "learning" ? undefined : { what: "learning" })
                    }
                  >
                    See how it learned
                  </button>{" "}
                  <button
                    type="button"
                    className="ask"
                    aria-expanded={open?.what === "final"}
                    onClick={() => setOpen(open?.what === "final" ? undefined : { what: "final" })}
                  >
                    See the final test
                  </button>
                </>
              ) : (
                aboutNow(playerCalled(wanted.who))
              ))}
          </p>
          <div className="actions">
            {mine && (
              <button type="button" className="main mine" data-tour="mine" onClick={mine.open}>
                {mine.button}
              </button>
            )}
            {!mine?.isShown && site.size === "small" && !site.isComing && <Tour />}
          </div>
        </div>
        <Results
          {...{ factory, now }}
          rows={players}
          panel={{
            open: open?.what,
            press: (what) => setOpen(open?.what === what ? undefined : { what }),
          }}
        />
      </header>
      {open?.what === "money" && (
        <SidePanel title="The money so far" onClose={close}>
          <MoneyPanel {...{ factory }} who={players[0]} rival={players[1]} />
        </SidePanel>
      )}
      {open?.what === "reputation" && game.who.reputation && (
        <SidePanel title="The reputation" onClose={close}>
          <ReputationPanel {...{ here }} reputation={game.who.reputation} onAsk={ask} />
        </SidePanel>
      )}
      {open?.what === "stock" && warehouse && (
        <SidePanel title="The warehouse" onClose={close}>
          <StockPanel {...{ here, warehouse }} />
        </SidePanel>
      )}
      {open?.what === "thing" && (
        <SidePanel title={titleOf(factory, open.thing)} onClose={close}>
          {person === undefined ? (
            <>
              <ThingPanel {...{ here }} thing={open.thing} onAsk={ask} run={game.who.run}>
                {askedMachine >= 0 && (
                  <BreakIt
                    {...{ factory }}
                    floor={here.floor}
                    machine={askedMachine}
                    days={game.week.days}
                    read={props.file}
                    isPlaying={isPlayingChanges}
                    onBreak={happen}
                  />
                )}
                {changes.length > 0 && askedMachine >= 0 && (
                  <>
                    <InShort {...{ factory, game }} isPlaying={isPlayingChanges} />
                    <button
                      type="button"
                      className="ask"
                      onClick={() => setOpen({ what: "changed" })}
                    >
                      What you changed, and the numbers
                    </button>
                  </>
                )}
                {why(open.thing)}
              </ThingPanel>
              <button type="button" className="ask" onClick={() => setOpen({ what: "waits" })}>
                Where do bikes wait the most?
              </button>
            </>
          ) : (
            <PersonPanel
              key={`${person} ${game.who.method.name}`}
              {...{ here, why }}
              name={person}
              action={
                // A plan can't name somebody who was hired: rust/src/surprises.rs reads the file.
                factory.workers.indexOf(person) < factory.numbers.workers.length && (
                  <SendHome {...happening} days={game.week.days} name={person} />
                )
              }
              file={props.file}
              who={game.who.method}
            />
          )}
        </SidePanel>
      )}
      {open?.what === "orders" && (
        <SidePanel title="Orders" onClose={close}>
          <OrdersPanel
            {...{ factory, here, game, now, changes }}
            isPlaying={isPlayingChanges}
            read={props.file}
            onAdd={(orders, file) => change([...changes, ...orders], file, orders[0].minute)}
            onAsk={ask}
          />
        </SidePanel>
      )}
      {open?.what === "people" && (
        <SidePanel title="People" onClose={close}>
          <PeoplePanel {...{ here, changes }} days={game.week.days} read={props.file} onAsk={ask} />
        </SidePanel>
      )}
      {open?.what === "changed" && (
        <SidePanel title="What if something happens?" onClose={close}>
          <WhatChanged
            {...{ factory, game, changes }}
            isPlaying={isPlayingChanges}
            onChange={(next) => change(next)}
          >
            <Happens {...happening} week={game.week} />
          </WhatChanged>
        </SidePanel>
      )}
      {open?.what === "waits" && (
        <SidePanel title="Where bikes wait the most" onClose={close}>
          <WeekPanel {...{ factory, waits }} />
        </SidePanel>
      )}
      {open?.what === "learning" && (
        <SidePanel title="How it learned" onClose={close}>
          <Suspense fallback={<div className="learning" />}>
            <LearningPanel {...{ time, choose }} choice={wanted} />
          </Suspense>
        </SidePanel>
      )}
      {open?.what === "final" && (
        <SidePanel title="The final test" onClose={close}>
          <Suspense fallback={<div className="final" />}>
            <FinalPanel />
          </Suspense>
        </SidePanel>
      )}
      {note}
      {hall === null ? (
        <div className="stage" />
      ) : (
        <Stage
          {...{ factory, moves, floorOf, books, time, label, focus, hall, view }}
          covered={open ? PANEL_WIDTH : 0}
          warehouseAt={game.who.warehouseAt}
          asked={
            open?.what === "thing" ? open.thing : open?.what === "stock" ? WAREHOUSE : undefined
          }
          onAsk={ask}
          onLost={lose}
        />
      )}
      <footer className="panel">
        <TimeBar {...{ factory, time, day }} days={game.week.days} />
        <button
          type="button"
          className="more"
          title={
            isPast
              ? "The same orders, but other machines break"
              : "Other made-up weeks, with other orders and breakdowns"
          }
          onClick={() => {
            // Other weeks have other orders.
            const thing = open?.what === "thing" ? open.thing : undefined;
            if (bikeIn(thing) !== undefined || orderIn(thing) !== undefined) close();
            // What was broken was broken in this week only.
            choose({ ...wanted, week: weeks.after(wanted.week), changes: undefined });
          }}
        >
          {isPast ? "New luck" : "New weeks"}
        </button>
        <button
          type="button"
          className="more"
          aria-expanded={open?.what === "orders"}
          onClick={() => setOpen(open?.what === "orders" ? undefined : { what: "orders" })}
        >
          Orders
        </button>
        <button
          type="button"
          className="more"
          aria-expanded={open?.what === "people"}
          onClick={() => setOpen(open?.what === "people" ? undefined : { what: "people" })}
        >
          People
        </button>
        <button
          type="button"
          className="more"
          data-tour="break"
          aria-expanded={open?.what === "changed"}
          onClick={() => setOpen(open?.what === "changed" ? undefined : { what: "changed" })}
        >
          {changes.length > 0 ? `Changes (${changes.length})` : "What if…"}
        </button>
        {hall && <CameraButtons view={view} />}
        <Help
          factory={factory}
          players={[game.who, game.rival].flatMap((one) => one?.method ?? [])}
          week={game.week.week}
          isMine={mine?.isShown ?? false}
          isFlat={hall === undefined}
          cartRule={cartRule}
        />
      </footer>
      {hall === undefined && <Legend />}
    </main>
  );
}

/** Under the title of one's own factory: who runs it, and who plays the same week beside them. `isNamed`: the
 * title says already which round of a training runs it. */
function aboutMine({ who, rival }: Game, isPast: boolean, isNamed: boolean): string {
  const orders = isPast ? ", with your orders" : "";
  if (rival === undefined) return `The expert rule runs it${orders}.`;
  if (isNamed) return `The expert rule plays the same week beside it${orders}.`;
  const runs =
    who.method.name === "expert"
      ? `The expert rule runs it${orders}.`
      : `It learned in this factory${orders}.`;
  return `${runs} ${capital(BRAINS[rival.method.name].inTitle)} plays the same week beside it.`;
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
    } catch (error) {
      if (!isWanted()) return;
      setWanted(game.choice);
      setProblem(
        error instanceof OtherVersion
          ? `“${error.message}” is from an older version of this program and can’t play any more. Train it again.`
          : "This week could not be played. Please try to reload the page.",
      );
    }
  }
  return { game, wanted, choose, problem };
}

export function TimeBar(props: { factory: Factory; time: Time; days: number; day: number }) {
  const { factory, time, days, day } = props;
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
          {Array.from({ length: days }, (_, number) => dayName(factory, number)).map(
            (name, number) => (
              <option key={name} value={number}>
                {name}
              </option>
            ),
          )}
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

export function CameraButtons({ view }: { view: React.RefObject<View | null> }) {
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
export function inWords({ machines, workers }: Floor, now: string): string {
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
