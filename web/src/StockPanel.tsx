import { useState } from "react";
import { inMoney } from "./money.ts";
import type { Warehouse } from "./simulator.ts";
import {
  boughtToday,
  daysOf,
  inDays,
  type Kind,
  type Line,
  linesOf,
  MOST_DAYS,
  roomOf,
  takenBy,
  trouble,
} from "./stock.ts";
import type { Here } from "./why.ts";
import { count, dueDay, forBikes, inBikes, joined, nameOf, shortDay } from "./words.ts";
import "./stock.css";

const EXPRESS = 5; // the last ones
const BOUGHT = 5; // of this morning, before one asks for all

/** How full the warehouse is, and for how long each material lasts. What is short comes first. */
export function StockPanel({ here, warehouse }: { here: Here; warehouse: Warehouse }) {
  const { factory } = here;
  const [opened, setOpened] = useState<string>();
  const { short, rest } = linesOf(factory, warehouse);
  const { there, coming, free } = roomOf(warehouse);
  const { holds, byExpress } = warehouse;
  const table = (lines: Line[]) =>
    lines.map((line) => (
      <Material
        key={line.name}
        {...{ here, line }}
        isOpen={line.name === opened}
        onPress={() => setOpened(line.name === opened ? undefined : line.name)}
      />
    ));
  const more = byExpress.reduce((sum, one) => sum + one.more, 0);
  const paid = byExpress.reduce((sum, one) => sum + one.paid, 0);
  return (
    <div className="stock">
      <Bar {...{ there, coming }} of={holds} />
      <ul className="key">
        <li>
          <i className="there" />
          {inM3(there)} there
        </li>
        <li>
          <i className="coming" />
          {inM3(coming)} on its way
        </li>
        <li>
          <i />
          {inM3(free)} free
        </li>
      </ul>
      <table>
        <colgroup>
          <col />
          <col width={92} />
          <col width={78} />
        </colgroup>
        <thead>
          <tr>
            <td />
            <th scope="col">enough for</th>
            <th scope="col">lasts</th>
          </tr>
        </thead>
        {short.length > 0 && <tbody className="short">{table(short)}</tbody>}
        <tbody>{table(rest)}</tbody>
      </table>
      <Bought {...{ here, warehouse }} />
      <h3>Bought by express</h3>
      {byExpress.length === 0 ? (
        <p>Nothing so far.</p>
      ) : (
        <>
          <p>
            {count(byExpress.length, "time")} so far, for {inMoney(factory, paid)}. Of that,{" "}
            {inMoney(factory, more)} only for the hurry.
          </p>
          <ul>
            {byExpress
              .slice(-EXPRESS)
              .reverse()
              .map(({ minute, material, bikes, more }) => (
                <li key={`${minute} ${material}`}>
                  <span>
                    {nameOf(factory, material)} for {forBikes(bikes)}
                  </span>
                  <span>
                    {shortDay(factory, minute)}, +{inMoney(factory, more)}
                  </span>
                </li>
              ))}
          </ul>
        </>
      )}
    </div>
  );
}

const inM3 = (m3: number) => `${Math.round(m3)} m³`;

/** What was bought this morning, next to the orders of then. Nothing if nothing was. */
function Bought({ here, warehouse }: { here: Here; warehouse: Warehouse }) {
  const [isAll, setAll] = useState(false);
  const bought = boughtToday(warehouse);
  if (bought.length === 0) return null;
  return (
    <>
      <h3>Bought this morning</h3>
      <table className="bought">
        <colgroup>
          <col />
          <col width={92} />
          <col width={78} />
        </colgroup>
        <thead>
          <tr>
            <td />
            <th scope="col">bought for</th>
            <th scope="col">ordered</th>
          </tr>
        </thead>
        <tbody>
          {(isAll ? bought : bought.slice(0, BOUGHT)).map(
            ({ material, bikes, express, ordered }) => (
              <tr key={`${material} ${express}`}>
                <th scope="row">
                  {nameOf(here.factory, material)}
                  {express && ", express"}
                </th>
                <td>{inBikes(bikes)}</td>
                <td>{inBikes(ordered)}</td>
              </tr>
            ),
          )}
        </tbody>
      </table>
      {bought.length > BOUGHT && (
        <button type="button" className="ask" aria-expanded={isAll} onClick={() => setAll(!isAll)}>
          {isAll ? "Show fewer" : `Show all ${bought.length}`}
        </button>
      )}
      <p>Ordered: bikes that customers waited for this morning, and that still needed it.</p>
    </>
  );
}

function Material(props: { here: Here; line: Line; isOpen: boolean; onPress: () => void }) {
  const { here, line, isOpen, onPress } = props;
  const { first, kinds } = line;
  const isShort = first.waiting > 0 || first.isShort;
  const lasts = daysOf(first);
  return (
    <>
      <tr>
        <th scope="row">
          <button type="button" aria-expanded={isOpen} onClick={onPress}>
            {line.name}
          </button>
        </th>
        <td>{inBikes(line.bikes)}</td>
        <td>{inDays(lasts)}</td>
      </tr>
      <tr className="bar">
        <td colSpan={3}>
          {isShort && (
            <p>
              {trouble(first)} <NeededBy {...{ here, material: first.number }} />
            </p>
          )}
          <Bar there={lasts} coming={comingDays(first)} of={MOST_DAYS} />
        </td>
      </tr>
      {isOpen &&
        kinds.map((kind) => (
          <OnItsWay key={kind.name} {...{ here, kind }} isOneOfMany={kinds.length > 1} />
        ))}
    </>
  );
}

function NeededBy({ here, material }: { here: Here; material: number }) {
  const models = takenBy(here.factory, material);
  return models.length > 0 && <span>Needed by {joined(models)} bikes.</span>;
}

const comingDays = ({ coming, bikesADay }: Kind) =>
  daysOf({ bikes: coming.reduce((sum, { bikes }) => sum + bikes, 0), bikesADay });

/** What is there and what is on its way, as parts of a whole. */
function Bar({ there, coming, of }: { there: number; coming: number; of: number }) {
  const wide = (part: number) => `${Math.min((100 * part) / of, 100)}%`;
  return (
    <div className="bar" aria-hidden="true">
      <i className="there" style={{ width: wide(there) }} />
      <i className="coming" style={{ width: wide(coming) }} />
    </div>
  );
}

function OnItsWay(props: { here: Here; kind: Kind; isOneOfMany: boolean }) {
  const { here, kind, isOneOfMany } = props;
  const { factory } = here;
  const coming = kind.coming.filter(({ bikes }) => bikes >= 1); // less than that is only topped up
  return (
    <>
      <tr className="about">
        <td colSpan={3}>
          {isOneOfMany && `${kind.name}: ${inBikes(kind.bikes)}, ${inDays(daysOf(kind))}. `}
          {coming.length === 0 ? "Nothing is on its way." : "On its way:"}
        </td>
      </tr>
      {coming.map(({ arrives, bikes, paid, express }) => (
        <tr key={`${arrives} ${express}`} className="part">
          <th scope="row">
            {dueDay(here, arrives)}
            {express && ", express"}
          </th>
          <td>{inBikes(bikes)}</td>
          <td>{inMoney(factory, paid)}</td>
        </tr>
      ))}
    </>
  );
}
