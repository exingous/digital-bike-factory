import { useEffect, useRef, useState } from "react";
import type { Simulation } from "../../../rust/web/pkg/bikefactory_core.js";
import type { Factory, Method } from "../simulator.ts";
import { bikeIn, type Here } from "../why.ts";
import { when } from "../words.ts";
import { askWhy, isNetwork, type Possible, type Why } from "./ask.ts";
import { HowItCame } from "./HowItCame.tsx";
import { becauseOf, jobInWords } from "./words.ts";
import "./why.css";

type Job = { minute: number; machine: number };
type Answer = Job & { why?: Why; failed?: true };

/** The button "Why this one?" for the job that goes on at a machine or on a bike, and the answer. It stays
 * when the job is over, so that one can read it while the factory goes on. */
export function WhyThisOne(props: {
  here: Here;
  thing: string;
  start: Simulation; // the week before its first choice
  who: Method;
  expert: Method | undefined;
}) {
  const { here, thing, start, who, expert } = props;
  const [answer, setAnswer] = useState<Answer>();
  const wanted = useRef<Job>(undefined);
  useEffect(() => {
    return () => {
      wanted.current = undefined; // nobody reads the answer any more
    };
  }, []);
  if (!isNetwork(who) || expert === undefined) return null;

  const job = jobAt(here, thing);
  const isAnswered = answer?.minute === job?.minute && answer?.machine === job?.machine;
  async function ask(job: Job, expert: Method) {
    wanted.current = job;
    const isWanted = () => wanted.current === job;
    setAnswer(job);
    try {
      const why = await askWhy(start, [who, expert], job, isWanted);
      if (isWanted()) setAnswer({ ...job, ...(why ? { why } : { failed: true }) });
    } catch (error) {
      console.error(error);
      if (isWanted()) setAnswer({ ...job, failed: true });
    }
  }
  return (
    <section className="why" aria-live="polite">
      {answer?.why && <Reasons {...{ here, answer }} why={answer.why} />}
      {answer && !answer.why && !answer.failed && <p>It plays the weeks again up to this job…</p>}
      {answer?.failed && <p>This could not be worked out. Please try it again.</p>}
      {job && (!isAnswered || answer?.failed) && (
        <button type="button" onClick={() => ask(job, expert)}>
          Why this {answer?.why ? "new " : ""}one?
        </button>
      )}
    </section>
  );
}

function jobAt({ factory, floor }: Here, thing: string): Job | undefined {
  const bike = bikeIn(thing);
  const machine =
    bike === undefined
      ? factory.machines.findIndex(({ sign }) => sign === thing)
      : floor.machines.findIndex(({ bikes }) => bikes.some(({ number }) => number === bike));
  const { state, job } = floor.machines[machine] ?? {};
  const isAtWork = state === "works" || state === "changes colour";
  return isAtWork && job ? { minute: job.from, machine } : undefined;
}

function Reasons({ here, answer, why }: { here: Here; answer: Job; why: Why }) {
  const { factory } = here;
  const { best, drawings, expert, options, rivals, putOff } = why;
  const [chosen] = best;
  return (
    <>
      <p className="when">
        {when(here, answer.minute)}: {jobInWords(factory, chosen)}. Why?
      </p>
      <p className="because">{becauseOf(here, why)}</p>
      {rivals > 0 && (
        <>
          <h3>This job, and what else was possible</h3>
          <Bars {...{ factory, best }} />
          <p>
            The network gave 100 points to the job that it liked best, and 0 to the worst of the{" "}
            {options} that could start. {rivals === 1 ? "One other" : `${rivals} others`} needed the
            same person, bike or machine
            {rivals >= best.length && `: these are the best ${best.length - 1}`}.
          </p>
        </>
      )}
      {options > 1 && <HowItCame {...{ factory, best, drawings, options }} />}
      {putOff > 0 && <p>It liked {putOff} of the others even better, but not yet: it waits.</p>}
      {rivals > 0 && (
        <p className="expert">
          {expert === null
            ? "The expert rule would have let everybody wait."
            : isSame(expert, chosen)
              ? "The expert rule would have picked the same."
              : `The expert rule would have picked something else: ${jobInWords(factory, expert)}. The network gave that ${Math.round(expert.points)} points.`}
        </p>
      )}
    </>
  );
}

const isSame = (one: Possible, other: Possible) =>
  one.bike === other.bike && one.worker === other.worker && one.machine === other.machine;

function Bars({ factory, best }: { factory: Factory; best: Possible[] }) {
  return (
    <ol className="jobs">
      {best.map((job, place) => (
        <li key={`${job.bike} ${job.worker} ${job.machine}`} className={place ? "" : "chosen"}>
          <span>{jobInWords(factory, job)}</span>
          <span>{Math.round(job.points)}</span>
          <i style={{ "--points": `${job.points}%` } as React.CSSProperties} />
        </li>
      ))}
    </ol>
  );
}
