// What the order that was added last gets: when it is ready, what it does to the others, and what it
// brings. All of it is the difference of two runs of the same week, which Rust plays and compares.

import { clock, dayName } from "../day.ts";
import { inMoney } from "../money.ts";
import { MINUTES_PER_DAY } from "../moves.ts";
import type { Factory } from "../simulator.ts";
import type { Game } from "../weeks.ts";
import { thingOfOrder } from "../why.ts";
import { count, orderName, whatIsOrdered } from "../words.ts";
import type { Answer } from "./order.ts";

const SHOWN = 6; // of the orders of a file: one can scroll through the others in the factory

type Props = { factory: Factory; game: Game; onAsk: (thing: string) => void };

export function AnswerCard({ factory, game, onAsk }: Props) {
  const { answer } = game;
  if (answer === undefined) return null;
  const { moves } = game.who;
  let place = 0;
  const orders = answer.orders.map((order) => {
    const bikes = moves.orders.filter(({ of }) => of === order);
    const done = answer.done.slice(place, place + bikes.length);
    place += bikes.length;
    const ready = done.includes(-1) ? undefined : Math.max(...done);
    return { order, bikes, ready, deadline: bikes[0].deadline };
  });
  const isLate = ({ ready, deadline }: (typeof orders)[number]) =>
    ready === undefined || ready > deadline;
  const late = orders.filter(isLate).length;
  return (
    <div className="answer" role="status">
      {orders.length > 1 && (
        <p className="lead">
          {late === 0
            ? `All ${orders.length} orders are ready in time.`
            : `${late} of ${orders.length} orders ${late === 1 ? "is" : "are"} too late.`}
        </p>
      )}
      <ul>
        {orders.slice(0, SHOWN).map((one) => (
          <li key={one.order}>
            <p className={orders.length === 1 ? "lead" : undefined}>
              {whenReady(factory, one.ready, one.deadline)}
            </p>
            <p>
              <button type="button" className="ask" onClick={() => onAsk(thingOfOrder(one.order))}>
                Follow {orderName(one.order)}
              </button>
              : {whatIsOrdered(factory, one.bikes)}
              {one.bikes[0].rush && ", rush"}
            </p>
          </li>
        ))}
      </ul>
      {orders.length > SHOWN && <p>And {count(orders.length - SHOWN, "order")} more.</p>}
      <p className="others">{forTheOthers(answer)}</p>
      <p>{inMoneyWords(factory, answer)}</p>
      {answer.eachDay !== 0 && <p>{forTheDays(factory, answer)}</p>}
      <p className="luck">
        {answer.later + answer.sooner > 0 && `${movedAround(answer)} `}
        Found by playing these weeks twice, with and without it, run by the{" "}
        {game.who.method.title.toLowerCase()}. It is one run each, so part of a difference is
        chance.
      </p>
    </div>
  );
}

/** "Ready Thursday, week 2 at 14:20, 2 working days before it is due." */
function whenReady(factory: Factory, ready: number | undefined, deadline: number): string {
  if (ready === undefined) return "Not ready before the last day of these weeks.";
  const day = (minute: number) => Math.floor(minute / MINUTES_PER_DAY);
  const at = `Ready ${dayName(factory, day(ready))} at ${clock(factory, ready % MINUTES_PER_DAY)}`;
  const early = day(deadline) - day(ready);
  if (ready > deadline) return `${at}: ${count(-early, "working day")} too late.`;
  if (early === 0) return `${at}, on the day it is due.`;
  return `${at}, ${count(early, "working day")} before it is due.`;
}

/** Who gets too late because of it is what matters. That the work is done in another order comes after. */
function forTheOthers({ nowLate, nowOnTime }: Answer): string {
  const bikes = (number: number) => `${count(number, "other bike")} ${number === 1 ? "is" : "are"}`;
  if (nowLate === 0 && nowOnTime === 0) return "No other bike gets too late because of it.";
  const late = nowLate === 0 ? "No other bike gets too late" : `${bikes(nowLate)} now too late`;
  const inTime = nowOnTime === 0 ? "" : `, and ${nowOnTime} that were late are now in time`;
  return `${late}${inTime}.`;
}

function movedAround({ later, sooner }: Answer): string {
  const [after, before] = [later, sooner].map((bikes) => bikes.toLocaleString("en-US"));
  const come = later === 1 ? "other bike comes" : "other bikes come";
  return `The work is done in another order now: ${after} ${come} a day or more later, ${before} sooner.`;
}

function inMoneyWords(factory: Factory, { paid, money, orders }: Answer): string {
  const whole = (cents: number) => inMoney(factory, Math.round(cents / 100) * 100);
  const [it, customer] = orders.length === 1 ? ["it", "customer pays"] : ["them", "customers pay"];
  const pays =
    paid > 0
      ? `The ${customer} ${whole(paid)}.`
      : "Nothing of it is paid before these weeks are over.";
  const more = money >= 0 ? "more" : "less";
  return `${pays} After materials, paint, energy and late bikes, the factory earns ${whole(Math.abs(money))} ${more} with ${it}.`;
}

function forTheDays(factory: Factory, { eachDay }: Answer): string {
  const amount = inMoney(factory, Math.round(Math.abs(eachDay) / 100) * 100);
  const [end, more] = eachDay > 0 ? ["later", "more"] : ["sooner", "less"];
  return `The last of all bikes now leaves ${end}: ${amount} ${more} for wages and rent, which a factory that goes on pays anyway.`;
}
