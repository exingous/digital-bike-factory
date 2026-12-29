// The panel about one person: which steps they know, who can take over, and what it would mean if they
// were ill or gone, and whom to teach before. It never says how good somebody is (D-064).

import { type ReactNode, useEffect, useMemo, useRef, useState } from "react";
import { skillsOf } from "../../../rust/web/pkg/bikefactory_core.js";
import type { FactoryFile } from "../create/file.ts";
import { NotLoaded } from "../SidePanel.tsx";
import type { Method } from "../simulator.ts";
import { findPerson, type Here } from "../why.ts";
import { aboutPerson } from "../words.ts";
import { type News, playWithout, type Skills } from "./absence.ts";
import { costsOf, fewKnow, howSure, lessonOf, others, playingNow } from "./words.ts";
import "./person.css";

/** Working days: a week. */
const ILL = 5;

type Props = {
  here: Here;
  name: string;
  file: () => Promise<FactoryFile>; // the whole factory file
  who: Method;
  why: (machine: string) => ReactNode; // "Why this one?" for the job on this machine
  action?: ReactNode; // what one can do to this person now (break/)
};

export function PersonPanel(props: Props) {
  const { here, name, who, why } = props;
  const { factory, floor } = here;
  const file = useFile(props.file);
  const skills: Skills | undefined = useMemo(
    () => (file ? skillsOf(file, name) : undefined),
    [file, name],
  );
  // The machine where this person works, or worked last: so one can go on reading.
  const [machine, setMachine] = useState<number>();
  const now = findPerson(factory, floor, name).person.machine;
  if (now !== undefined && now !== machine) setMachine(now);
  return (
    <div className="person">
      <p className="lead">{aboutPerson(here, name)}</p>
      {props.action}
      {machine !== undefined && why(factory.machines[machine].sign)}
      {file === null && <NotLoaded />}
      {file && skills && <Known {...{ here, file, who, skills }} />}
    </div>
  );
}

/** `undefined`: it comes. `null`: it can't be loaded. */
function useFile(read: Props["file"]) {
  const [file, setFile] = useState<FactoryFile | null>();
  useEffect(() => {
    let isWanted = true;
    read().then(
      (content) => isWanted && setFile(content),
      (error) => {
        console.error(error);
        if (isWanted) setFile(null);
      },
    );
    return () => {
      isWanted = false;
    };
  }, [read]);
  return file;
}

/** What one can say without playing, and the two questions for which it plays. */
function Known(props: { here: Here; file: FactoryFile; who: Method; skills: Skills }) {
  const { here, file, who, skills } = props;
  const { name, shift, is_mechanic, steps, other_mechanics } = skills;
  const [asked, setAsked] = useState<{ days?: number }>();
  const [news, setNews] = useState<News>({});
  const stop = useRef(() => {});
  useEffect(() => () => stop.current(), []); // nobody reads it any more

  const ask = (days?: number) => {
    if (asked && asked.days === days && !news.why) return;
    stop.current();
    setAsked({ days });
    setNews({ round: 1, played: 0 });
    stop.current = playWithout(file, who.rule, name, days, setNews);
  };
  const questions = [
    { days: ILL, question: `What if ${name} is ill for a week?` },
    { days: undefined, question: `What if ${name} leaves?` },
  ];
  return (
    <>
      <h3>
        {is_mechanic ? "Repairs the machines" : `What ${name} can do`}, {shift.toLowerCase()} shift
      </h3>
      {is_mechanic ? (
        <p>Who can do the repairs then, in this shift: {other_mechanics.join(", ") || "nobody"}.</p>
      ) : (
        <ul aria-label="Who can take over">
          {steps.map(({ step, can_take_over }) => (
            <li key={step}>
              <span>{step}</span>
              <span>{others(can_take_over)}</span>
            </li>
          ))}
        </ul>
      )}
      <p className="few">{fewKnow(skills)}</p>
      <div className="questions">
        {questions.map(({ days, question }) => (
          <button
            key={question}
            type="button"
            aria-pressed={asked !== undefined && asked.days === days}
            onClick={() => ask(days)}
          >
            {question}
          </button>
        ))}
      </div>
      {asked && <Answer {...{ here, skills, who, news }} />}
    </>
  );
}

function Answer(props: { here: Here; skills: Skills; who: Method; news: News }) {
  const { here, skills, who, news } = props;
  const { name } = skills;
  const { answer, round, played = 0, games, why } = news;
  const isOver = round === undefined;
  // A network takes long to choose, and a mega factory to play.
  const isLong = who.name === "network" || here.factory.bikesPerDay > 1000;
  const answerArea = useRef<HTMLDivElement>(null);
  // On a phone and on a low screen it would be out of sight: first how far it is, then the numbers.
  const has = answer !== undefined;
  // biome-ignore lint/correctness/useExhaustiveDependencies: again when the first numbers are there
  useEffect(() => {
    answerArea.current?.scrollIntoView({ block: "nearest" });
  }, [has]);
  return (
    <div className="consequences" ref={answerArea}>
      <div role="status">
        {answer && <p className="lead">{costsOf(here.factory, name, answer)}</p>}
        {answer && isOver && <p>{lessonOf(here.factory, skills, answer)}</p>}
      </div>
      {!isOver && !why && (
        <div className="playing">
          <p>
            {games ? playingNow(name, news) : "It is getting ready."} The factory goes on meanwhile,
            and closing this panel stops it.
            {isLong && " Here it can take a minute or more."}
          </p>
          <progress max={games || 1} value={played} aria-label="How much is played" />
        </div>
      )}
      {why && <p role="alert">This could not be played. Please try it again.</p>}
      {answer && isOver && (
        <details>
          <summary>How sure is that?</summary>
          <p>{howSure(who, name, answer)}</p>
        </details>
      )}
    </div>
  );
}
