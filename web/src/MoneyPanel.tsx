import { useState } from "react";
import { type Books, inMoney, type Line, linesOf, sum } from "./money.ts";
import type { Moves } from "./moves.ts";
import type { Factory, Week } from "./simulator.ts";

type Player = { title: string; moves: Moves; books: Books };

/** What came in and what went out so far, next to the same of the rival. A line opens to what it is
 * made of. */
export function MoneyPanel(props: { factory: Factory; week: Week; who: Player; rival: Player }) {
  const { factory, week, who, rival } = props;
  const [opened, setOpened] = useState<string>();
  const lines = linesOf(factory, week, who.moves, who.books);
  const theirs = Object.values(linesOf(factory, week, rival.moves, rival.books)).flat();
  const inWork = who.books.inWork;
  const group = (title: string, lines: Line[]) => (
    <tbody>
      <tr className="group">
        <th scope="colgroup" colSpan={3}>
          {title}
        </th>
      </tr>
      {lines.map((line) => (
        <Row
          key={line.name}
          {...{ factory, line }}
          rival={theirs.find(({ name }) => name === line.name)?.cents ?? 0}
          isOpen={line.name === opened}
          onPress={() => setOpened(line.name === opened ? undefined : line.name)}
        />
      ))}
    </tbody>
  );
  return (
    <>
      <table>
        <colgroup>
          <col />
          <col width={98} />
          <col width={84} />
        </colgroup>
        <thead>
          <tr>
            <td />
            <th scope="col">{who.title}</th>
            <th scope="col">{rival.title}</th>
          </tr>
        </thead>
        {group("Came in", lines.in)}
        {group("Went out", lines.out)}
        <tfoot>
          <tr>
            <th scope="row">Earned</th>
            <td>{inMoney(factory, who.books.earned)}</td>
            <td>{inMoney(factory, rival.books.earned)}</td>
          </tr>
        </tfoot>
      </table>
      {inWork.length > 0 && (
        <p>
          Not counted yet: {inMoney(factory, -sum(inWork))} of materials in {inWork.length} bikes
          that are being made. They count when the bike is sold.
        </p>
      )}
    </>
  );
}

function Row(props: {
  factory: Factory;
  line: Line;
  rival: number;
  isOpen: boolean;
  onPress: () => void;
}) {
  const { factory, line, rival, isOpen, onPress } = props;
  return (
    <>
      <tr>
        <th scope="row">
          <button type="button" aria-expanded={isOpen} onClick={onPress}>
            {line.name}
          </button>
        </th>
        <td>{inMoney(factory, line.cents)}</td>
        <td>{inMoney(factory, rival)}</td>
      </tr>
      {isOpen && (
        <>
          <tr className="about">
            <td colSpan={3}>{line.about}</td>
          </tr>
          {line.parts.map(({ name, cents }) => (
            <tr key={name} className="part">
              <th scope="row">{name}</th>
              <td>{inMoney(factory, cents)}</td>
              <td />
            </tr>
          ))}
        </>
      )}
    </>
  );
}
