import { inMoney } from "./money.ts";
import { inPoints, type Judged, judged, lostUntil, reputationAt } from "./reputation.ts";
import type { Reputation } from "./simulator.ts";
import { bikesOf, type Here, thingOfOrder } from "./why.ts";
import { capital, count, orderName, whatIsOrdered } from "./words.ts";

type Props = { here: Here; reputation: Reputation; onAsk: (thing: string) => void };

const ORDERS = 5; // of each week, the ones that cost the most

/** What the reputation is, and which late orders changed it, week by week. */
export function ReputationPanel({ here, reputation, onAsk }: Props) {
  const { factory, moves, floor } = here;
  const now = reputationAt(factory, reputation, floor.minute);
  const weeks = judged(factory, moves, reputation, floor.minute);
  const lost = lostUntil(factory, reputation, floor.minute);
  return (
    <>
      <p className="lead">
        {now < 100
          ? `With ${inPoints(now)}%, about ${Math.round(now)} of 100 customers order. The others go somewhere else.`
          : "With 100%, every customer orders."}
      </p>
      <p>
        It changes on Monday mornings. Each bike that was late in the week before takes off{" "}
        {inPoints(reputation.aLateBikeCosts)} points. After a week without a late one it rises
        again.
      </p>
      {lost.bikes > 0 && (
        <p>
          In the weeks that are over, {count(lost.bikes, "bike")} were not ordered because of it.
          They would have left {inMoney(factory, lost.cents)} after their material.
        </p>
      )}
      {weeks.map((week) => (
        <Week key={week.week} {...{ here, week, onAsk }} />
      ))}
    </>
  );
}

function Week({ here, week, onAsk }: Pick<Props, "here" | "onAsk"> & { week: Judged }) {
  const { factory, moves } = here;
  const { before, after, late, points, orders } = week;
  const others = orders.slice(ORDERS);
  const sum = others.reduce((all, one) => all + one.points, 0);
  return (
    <>
      <h3>{after === undefined ? `Week ${week.week}, so far` : `Week ${week.week}`}</h3>
      <p>
        {late === 0 ? "No bike was late" : `${count(late, "late bike")}`}
        {after === undefined
          ? late > 0 &&
            `. On Monday ${late === 1 ? "it takes" : "they take"} off ${inPoints(points)}`
          : after === before
            ? `, so it stayed at ${inPoints(after)}%`
            : `: it ${after < before ? "fell" : "rose"} from ${inPoints(before)}% to ${inPoints(after)}%`}
        .
      </p>
      {orders.length > 0 && (
        <ul className="orders">
          {orders.slice(0, ORDERS).map(({ order, bikes, points }) => (
            <li key={order}>
              <button type="button" className="ask" onClick={() => onAsk(thingOfOrder(order))}>
                {capital(orderName(order))}
              </button>
              <span>
                {bikes} of {whatIsOrdered(factory, bikesOf(moves, order))}
              </span>
              <span>−{inPoints(points)}</span>
            </li>
          ))}
          {others.length > 0 && (
            <li>
              <span>{count(others.length, "other order")}</span>
              <span>−{inPoints(sum)}</span>
            </li>
          )}
        </ul>
      )}
    </>
  );
}
