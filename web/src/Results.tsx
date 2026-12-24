import { useMemo } from "react";
import { clock, type Numbers, numbersAt } from "./day.ts";
import { type Books, inMoney } from "./money.ts";
import { MINUTES_PER_DAY, type Moves, resultsOf } from "./moves.ts";
import type { Factory } from "./simulator.ts";

/** What is counted today, next to the money. */
type Counted = { name: string; value: (numbers: Numbers) => string };
const COUNTED: Counted[] = [
  { name: "bikes done today", value: ({ finished }) => String(finished) },
  { name: "orders late today", value: ({ late }) => String(late) },
];
const REFUSED = { name: "orders refused today", value: ({ refused }: Numbers) => String(refused) };
/** Who refuses many orders has few late ones, so then both are shown. */
const countedIn = ({ numbers }: Factory): Counted[] =>
  numbers.orders_can_be_refused ? [...COUNTED, REFUSED] : COUNTED;

/** How the one who runs the factory does until now, large, and a second one, small. With a `panel` the
 * money is a button that opens it. */
export function Results(props: {
  factory: Factory;
  now: number;
  weekday: string;
  rows: { title: string; moves: Moves; books: Books }[];
  panel?: { isOpen: boolean; press: () => void };
}) {
  const { factory, now, weekday, rows, panel } = props;
  return (
    <table>
      <caption className="hidden">
        Until {weekday}, {clock(factory, now % MINUTES_PER_DAY)}
      </caption>
      <thead>
        <tr>
          <td />
          <th scope="col">earned this week</th>
          {countedIn(factory).map(({ name }) => (
            <th key={name} scope="col">
              {name}
            </th>
          ))}
        </tr>
      </thead>
      <tbody>
        {rows.map(({ title, moves, books }, row) => (
          <tr key={title} className={row === 0 ? "runs" : "rival"}>
            <th scope="row">{title}</th>
            <td>
              {row === 0 && panel ? (
                <button
                  type="button"
                  className="money"
                  title="What came in, and what went out"
                  aria-expanded={panel.isOpen}
                  onClick={panel.press}
                >
                  {inMoney(factory, books.earned)}
                </button>
              ) : (
                inMoney(factory, books.earned)
              )}
            </td>
            <Today {...{ factory, moves, now }} />
          </tr>
        ))}
      </tbody>
    </table>
  );
}

function Today({ factory, moves, now }: { factory: Factory; moves: Moves; now: number }) {
  const morning = Math.floor(now / MINUTES_PER_DAY) * MINUTES_PER_DAY;
  const results = useMemo(() => resultsOf(factory, moves, morning), [factory, moves, morning]);
  return countedIn(factory).map(({ name, value }) => (
    <td key={name}>{value(numbersAt(results, now))}</td>
  ));
}
