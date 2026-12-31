// The final test: many networks and genetic algorithms, each taught from nothing, against the expert rule
// on weeks that nobody had played. Its numbers come from results/runs.tsv (website_files.py).

import { useEffect, useId, useState } from "react";
import finalFile from "./files/final.json?url";
import { amount } from "./learning.ts";
import { NotLoaded } from "./SidePanel.tsx";
import { read } from "./weeks.ts";
import "./final.css";

const MONEY = { name: "profit", currency: "$" };
type Gap = { more: number; margin: number; verdict: "better" | "worse" | "tie" };
type Kind = "normal" | "calm" | "hard";
type Tested = {
  networks: number[]; // the profit a week of each
  genetics: number[];
  expert: number;
  networkAgainstExpert: Gap;
  geneticAgainstExpert: Gap;
  networkAgainstGenetic: Gap;
};
type Final = { runs: number; weeks: number; published: number; kinds: Record<Kind, Tested> };
const KINDS: Record<Kind, string> = { normal: "Normal", calm: "Calm", hard: "Hard" };

export default function FinalPanel() {
  const [final, setFinal] = useState<Final>();
  const [isLost, setLost] = useState(false);
  const [kind, setKind] = useState<Kind>("normal");
  const id = useId();
  useEffect(() => {
    read<Final>(finalFile).then(setFinal, () => setLost(true));
  }, []);
  if (isLost) return <NotLoaded />;
  if (final === undefined) return <div className="final" />;
  const { runs, weeks, published, kinds } = final;
  const tested = kinds[kind];
  const { networks, genetics, expert } = tested;
  return (
    <div className="final">
      <p>
        {networks.length} neural networks and {genetics.length} genetic algorithms learned here,
        each from nothing. Then all played the same {runs} order books of {weeks} weeks, once.
        Nobody had seen them before.
      </p>
      <span className="choice">
        {(Object.keys(KINDS) as Kind[]).map((one) => (
          <label key={one}>
            <input type="radio" name={id} checked={one === kind} onChange={() => setKind(one)} />
            {KINDS[one]}
          </label>
        ))}
      </span>
      <Dots
        rows={[
          { name: "Neural networks", values: networks, mark: published - 1 },
          { name: "Genetic algorithms", values: genetics },
          { name: "Expert rule", values: [expert] },
        ]}
      />
      <ul>
        <li>{said("The networks", "the expert rule", tested.networkAgainstExpert)}</li>
        <li>{said("The genetic algorithms", "the expert rule", tested.geneticAgainstExpert)}</li>
        <li>{said("The networks", "the genetic algorithms", tested.networkAgainstGenetic)}</li>
      </ul>
      <p>
        Each dot is one of them: what it earned a week, on average. The ring is the network that
        runs this factory: the middle one, chosen before the test. How to judge was written down
        before anybody learned.
      </p>
    </div>
  );
}

function said(who: string, whom: string, { more, margin, verdict }: Gap) {
  const gap = `${amount(Math.abs(more), MONEY)} ± ${amount(margin, MONEY)}`;
  if (verdict === "tie")
    return (
      <>
        {who} and {whom}: <b>a tie</b>. The gap of {gap} a week can be luck.
      </>
    );
  return (
    <>
      {who} earn <b>{amount(Math.abs(more), MONEY)}</b> a week{" "}
      {verdict === "better" ? "more" : "less"} than {whom} (± {amount(margin, MONEY)}).
    </>
  );
}

type Row = { name: string; values: number[]; mark?: number };
const [WIDTH, ROW, EDGE] = [340, 46, 8];

/** A line for each kind of player, with a dot for each one of them. */
function Dots({ rows }: { rows: Row[] }) {
  const all = rows.flatMap(({ values }) => values);
  const [low, high] = [Math.min(...all), Math.max(...all)];
  const x = (value: number) => EDGE + ((WIDTH - 2 * EDGE) * (value - low)) / (high - low);
  return (
    <svg className="dots" viewBox={`0 0 ${WIDTH} ${ROW * rows.length}`}>
      <title>Profit a week, for each one that was tested</title>
      {rows.map(({ name, values, mark }, row) => {
        const y = ROW * row + 30;
        const average = values.reduce((sum, one) => sum + one, 0) / values.length;
        return (
          <g key={name}>
            <text x={0} y={y - 14}>
              {name}
            </text>
            <text className="value" x={WIDTH} y={y - 14} textAnchor="end">
              {amount(average, MONEY)}
            </text>
            <line x1={0} x2={WIDTH} y1={y} y2={y} />
            {values.map((value, place) => (
              <circle
                // biome-ignore lint/suspicious/noArrayIndexKey: the places are their numbers
                key={place}
                className={row === 0 ? "ours" : undefined}
                cx={x(value)}
                cy={y}
                r={5}
              >
                <title>
                  {values.length > 1 ? `Number ${place + 1}: ` : ""}
                  {amount(value, MONEY)} a week
                </title>
              </circle>
            ))}
            {mark !== undefined && <circle className="ring" cx={x(values[mark])} cy={y} r={9} />}
          </g>
        );
      })}
    </svg>
  );
}
