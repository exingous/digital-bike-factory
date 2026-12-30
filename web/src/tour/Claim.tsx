// What the network brings against the expert rule: one sentence and one number. `make website-files`
// measures it (website_files.py), so no number is typed in here, and it reads well either way.

import { verdictOf } from "../../../rust/web/pkg/bikefactory_core.js";
import { inMoney } from "../money.ts";
import type { Factory, Method } from "../simulator.ts";
import "./tour.css";

export function Claim({ factory, gain }: { factory: Factory; gain: NonNullable<Method["gain"]> }) {
  const { more, margin, runs, weeks } = gain;
  const money = (dollars: number) => <strong>{inMoney(factory, 100 * Math.abs(dollars))}</strong>;
  const time = `${weeks} weeks of orders`;
  // A gap within the margin could be luck: a tie is a tie.
  const isTie = verdictOf(more, margin) === "tie";
  return (
    <span className="claim">
      {isTie ? (
        <>
          Over {time} it earns about as much as the expert rule, within {money(margin)}.
        </>
      ) : (
        <>
          Over {time} it earns {money(more)} {more > 0 ? "more" : "less"} than the expert rule.
        </>
      )}
      <small>
        {" "}
        Average of {runs} made-up order books it never saw
        {isTie ? "." : `, give or take ${inMoney(factory, 100 * margin)}.`}
      </small>
    </span>
  );
}
