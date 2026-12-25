// The page: the factory, run by one generation of a network, and beside it the trainings.

import { useMemo, useRef, useState } from "react";
import { aboutUntrained } from "../brains.ts";
import { clock, rememberFloors } from "../day.ts";
import type { View } from "../hall/view.ts";
import { amount } from "../learning.ts";
import { MINUTES_PER_DAY } from "../moves.ts";
import { CameraButtons, inWords, START, TimeBar, useHall } from "../Page.tsx";
import { Results } from "../Results.tsx";
import { Stage } from "../Stage.tsx";
import type { Factory } from "../simulator.ts";
import { type Time, useTime } from "../time.ts";
import { Bar } from "./Bar.tsx";
import { type Game, Games } from "./games.ts";
import { InMenu } from "./InMenu.tsx";
import { isNetwork, type State, type Training } from "./room.ts";
import { TrainingCurve } from "./TrainingCurve.tsx";
import { Trainings } from "./Trainings.tsx";
import { type Show, useShow } from "./useShow.ts";
import { against, lately } from "./words.ts";

type Props = {
  state: State;
  factory: Factory | null;
  hall?: Promise<typeof View>;
  isLost: boolean;
  onNews: (state: State) => void;
};

const DAYS = 6; // in each week, with the one that only finishes what is left
// The panel with the trainings needs its width, and the 3D needs room beside it (room.css).
const TOO_SMALL = window.matchMedia("(max-width: 1000px), (max-height: 480px)");
const PANEL_WIDTH = 344;
const EDGES = { top: 150, bottom: 268 };

export function TrainingRoom({ state, factory, isLost, onNews, ...props }: Props) {
  const { aim, running, elsewhere } = state;
  const networks = state.trainings.filter(isNetwork);
  // Its name, or null for a new one. It may not have a file yet, in its first seconds.
  const [chosen, setChosen] = useState<string | null>(
    () => running?.name ?? networks.find((network) => network.same_factory)?.name ?? null,
  );
  const training = networks.find(({ name }) => name === chosen);
  const isRunning = running !== null && running.name === chosen;
  const isLearning = isRunning || elsewhere.includes(chosen ?? "");

  const openMinutes = factory?.numbers.open_minutes ?? 0;
  const time = useTime(START, 1, DAYS, openMinutes);
  const games = useMemo(() => (factory ? new Games(factory) : undefined), [factory]);
  const show = useShow(games, training, time);
  const { game, wish } = show;
  const network = game?.who.network;
  const isAtWork = network !== undefined && network.hours > 0; // not if it refuses every order
  const { hall, lose } = useHall(props.hall, TOO_SMALL);
  const view = useRef<View>(null);

  return (
    <main
      className={hall === undefined ? "flat" : "in-3d"}
      aria-busy={game !== undefined && !isSame(game, show)}
    >
      <header>
        <div>
          <h1>
            {training && game?.choice.training === chosen ? (
              <>
                <strong key={game.choice.generation}>Generation {game.choice.generation}</strong>{" "}
                runs the factory
              </>
            ) : factory ? (
              "Nobody runs the factory yet"
            ) : (
              "This factory has no map or no money, so there is no picture"
            )}
          </h1>
          {network && (
            <ul className="reached" title={`The average week, of ${SAME_WEEKS}`}>
              <li>
                <b>{amount(network.value, aim)}</b> {aim.name}
              </li>
              {isAtWork && (
                <li>
                  <b>{Math.round(100 * network.on_time)}%</b> on time
                </li>
              )}
              {network.refused > 0 && (
                <li>
                  <b>{Math.round(network.refused)}</b> orders refused
                </li>
              )}
              {isAtWork && (
                <>
                  <li>
                    <b>{network.hours.toFixed(1)}</b> hours a bike
                  </li>
                  <li>
                    <b>{Math.round(network.colour_changes)}</b> colour changes
                  </li>
                </>
              )}
            </ul>
          )}
          {factory && (
            <p>
              <Says {...{ show, game, training, isLearning, isRunning, time }} />
            </p>
          )}
        </div>
        {factory && game?.who.network && <Until {...{ factory, game, now: time.now }} />}
      </header>
      {factory && game && hall !== null ? (
        <Factory3DOrFlat {...{ factory, game, time, hall, view }} onLost={lose} />
      ) : (
        <div className="stage" />
      )}
      <footer className="panel">
        <TrainingCurve
          state={state}
          training={training}
          running={isRunning ? running : null}
          playing={training && wish.generation}
          onChoose={show.choose}
        >
          {training && training.learned > 0 && (
            <>
              <button
                type="button"
                title="One generation after the other, from the first to the newest"
                onClick={show.showAll}
              >
                Watch it learn
              </button>
              {training.best !== show.newest && (
                <button type="button" onClick={() => show.choose(training.best)}>
                  Best
                </button>
              )}
              <button type="button" onClick={() => show.choose(show.newest)}>
                Newest
              </button>
            </>
          )}
        </TrainingCurve>
        {factory && game && (
          <div className="time">
            <TimeBar
              {...{ factory, time, day: Math.floor(time.now / MINUTES_PER_DAY) }}
              weekdays={game.week.weekdays}
            />
            {show.coming || (isLearning && wish.next === "newest") ? (
              <label className="keep" title="Else each generation gets a new made-up week">
                <input
                  type="checkbox"
                  checked={show.keepsWeek}
                  onChange={({ target }) => show.setKeepsWeek(target.checked)}
                />
                Keep this week
              </label>
            ) : (
              <button
                type="button"
                className="more"
                title="Another made-up week, with other orders and breakdowns"
                onClick={show.changeWeek}
              >
                New week
              </button>
            )}
            {hall && <CameraButtons view={view} />}
          </div>
        )}
      </footer>
      <aside className="panel">
        <Trainings state={state} chosen={chosen} onChoose={setChosen} />
        {training && (
          <div className="said">
            <p>
              {against(training, state)} <span>{lately(training, aim)}</span>
            </p>
            {training.same_factory && (
              <small>
                All play the same 100 weeks. These also choose the best generation, which flatters
                it a little.
              </small>
            )}
            {factory && <InMenu {...{ state, training, onNews }} generation={wish.generation} />}
          </div>
        )}
        <Bar
          key={chosen}
          state={state}
          training={training}
          isLost={isLost}
          onNews={onNews}
          onChoose={setChosen}
        />
      </aside>
    </main>
  );
}

const SAME_WEEKS = "100 weeks that all generations play";

const isSame = ({ choice }: Game, { wish }: Show) =>
  choice.training === wish.training &&
  choice.generation === wish.generation &&
  choice.week === wish.week;

/** Who plays now, and what comes next. */
function Says(props: {
  show: Show;
  game?: Game;
  training?: Training;
  isLearning: boolean;
  isRunning: boolean;
  time: Time;
}): string {
  const { show, game, training, isLearning, isRunning, time } = props;
  const { wish, newest, coming, problem } = show;
  const playsUntrained = game?.who.network && game.choice.generation === 0;
  const untrained = playsUntrained ? `${aboutUntrained(game.who.moves)} ` : "";
  if (problem) return `${problem}.`;
  if (training === undefined)
    return isRunning
      ? "The new network plays its first weeks without knowing anything. Then it takes over here."
      : "The orders come in, and nobody says what to do. A network can learn it, from nothing.";
  if (coming) {
    const { generation, seconds } = coming;
    const when = seconds > 0 ? `in ${seconds} s` : "now";
    return `${untrained}Generation ${generation} takes over ${time.playing ? when : "when the time runs again"}.`;
  }
  if (wish.generation !== newest)
    return untrained || `An earlier one. Next to it generation ${wish.beside}, in the same week.`;
  if (isLearning)
    return `${untrained || "The newest. "}It is learning generation ${training.learned + 1} right now.`;
  return untrained || "The newest. Drag the point on the curve to see an earlier one.";
}

/** What this generation has reached until now, and another one in the same week. */
function Until({ factory, game, now }: { factory: Factory; game: Game; now: number }) {
  const { week, who, rival } = game;
  const rows = useMemo(
    () =>
      (rival ? [who, rival] : [who]).map(({ generation, moves, booksAt }) => ({
        title: `Generation ${generation}`,
        moves,
        books: booksAt(now),
      })),
    [who, rival, now],
  );
  return (
    <Results
      {...{ factory, now, rows }}
      weekday={week.weekdays[Math.floor(now / MINUTES_PER_DAY)]}
    />
  );
}

type FactoryProps = {
  factory: Factory;
  game: Game;
  time: Time;
  hall?: typeof View;
  view: React.RefObject<View | null>;
  onLost: () => void;
};

function Factory3DOrFlat({ factory, game, time, ...how }: FactoryProps) {
  const { moves, booksAt } = game.who;
  const floorOf = useMemo(() => rememberFloors(factory, moves), [factory, moves]);
  const books = useMemo(() => booksAt(time.now), [booksAt, time.now]);
  const label = inWords(floorOf(time.now), clock(factory, time.now % MINUTES_PER_DAY));
  return (
    <Stage
      {...{ factory, floorOf, time, label }}
      {...{ moves, books }}
      covered={PANEL_WIDTH}
      edges={EDGES}
      {...how}
    />
  );
}
