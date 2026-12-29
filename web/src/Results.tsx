import { useMemo } from "react";
import { clock, dayName, type Numbers, numbersAt } from "./day.ts";
import { type Books, inMoney } from "./money.ts";
import { MINUTES_PER_DAY, type Moves, resultsOf } from "./moves.ts";
import { inPoints } from "./reputation.ts";
import type { Factory, Warehouse } from "./simulator.ts";
import { fullOf } from "./stock.ts";

/** What is counted today, next to the money. */
type Counted = { name: string; value: (numbers: Numbers) => string };
const COUNTED: Counted[] = [
  { name: "bikes done today", value: ({ finished }) => finished.toLocaleString("en-US") },
  { name: "bikes late today", value: ({ late }) => late.toLocaleString("en-US") },
];

/** The numbers that a panel tells more about. */
export type About = "money" | "reputation" | "stock";
type Row = {
  title: string;
  moves: Moves;
  books: Books;
  reputation?: number; // these two only if the factory has them
  warehouse?: Warehouse;
};
type Cell = { about: About; name: string; title: string; value: (row: Row) => string };

/** How the one who runs the factory does until now, large, and a second one, small. With a `panel` the
 * money, the reputation and the warehouse are buttons that open it. */
export function Results(props: {
  factory: Factory;
  now: number;
  rows: Row[];
  panel?: { open?: string; press: (about: About) => void };
}) {
  const { factory, now, rows, panel } = props;
  const cells: Cell[] = [
    {
      ...{ about: "money", name: "earned so far", title: "What came in, and what went out" },
      value: ({ books }) => inMoney(factory, books.earned),
    },
  ];
  if (rows[0].reputation !== undefined)
    cells.push({
      ...{ about: "reputation", name: "reputation", title: "What late orders did to it" },
      value: ({ reputation = 100 }) => `${inPoints(reputation)}%`,
    });
  if (rows[0].warehouse)
    cells.push({
      ...{ about: "stock", name: "warehouse full", title: "What is there, and what is on its way" },
      value: ({ warehouse }) => (warehouse ? fullOf(warehouse) : ""),
    });
  return (
    <table>
      <caption className="hidden">
        Until {dayName(factory, Math.floor(now / MINUTES_PER_DAY))},{" "}
        {clock(factory, now % MINUTES_PER_DAY)}
      </caption>
      <thead>
        <tr>
          <td />
          {cells.map(({ name }) => (
            <th key={name} scope="col">
              {name}
            </th>
          ))}
          {COUNTED.map(({ name }) => (
            <th key={name} scope="col">
              {name}
            </th>
          ))}
        </tr>
      </thead>
      <tbody>
        {rows.map((row, place) => (
          <tr key={row.title} className={place === 0 ? "runs" : "rival"}>
            <th scope="row">{row.title}</th>
            {cells.map(({ about, name, title, value }) => (
              <td key={name}>
                {place === 0 && panel ? (
                  <button
                    type="button"
                    className="money"
                    title={title}
                    aria-expanded={panel.open === about}
                    onClick={() => panel.press(about)}
                  >
                    {value(row)}
                  </button>
                ) : (
                  value(row)
                )}
              </td>
            ))}
            <Today moves={row.moves} {...{ factory, now }} />
          </tr>
        ))}
      </tbody>
    </table>
  );
}

function Today({ factory, moves, now }: { factory: Factory; moves: Moves; now: number }) {
  const morning = Math.floor(now / MINUTES_PER_DAY) * MINUTES_PER_DAY;
  const results = useMemo(() => resultsOf(factory, moves, morning), [factory, moves, morning]);
  return COUNTED.map(({ name, value }) => <td key={name}>{value(numbersAt(results, now))}</td>);
}
