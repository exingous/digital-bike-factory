import { useEffect, useEffectEvent, useState } from "react";
import { Curve } from "./Curve.tsx";
import learningFile from "./files/learning.json?url";
import { amount, type Learning } from "./learning.ts";
import { NotLoaded } from "./SidePanel.tsx";
import type { Time } from "./time.ts";
import { useTakeOver } from "./useTakeOver.ts";
import { type Choice, read } from "./weeks.ts";
import { duration } from "./words.ts";
import "./curve.css";
import "./learning.css";

type Props = { choice: Choice; choose: (choice: Choice) => void; time: Time };

/** How the network got better. Each generation that is chosen runs the factory at once: the same week,
 * at the same minute. */
export default function LearningPanel({ choice, choose, time }: Props) {
  const { moment } = choice;
  const [isLost, setLost] = useState(false);
  const begin = useEffectEvent((learning: Learning) => {
    choose({ ...choice, moment: { learning, generation: learning.published } });
  });
  const isLoaded = moment !== undefined;
  useEffect(() => {
    if (isLoaded) return;
    let isWanted = true;
    read<Learning>(learningFile).then(
      (learning) => isWanted && begin(learning),
      () => isWanted && setLost(true),
    );
    return () => {
      isWanted = false;
    };
  }, [isLoaded]);

  if (isLost) return <NotLoaded />;
  return (
    <div className="learning">
      {moment && (
        <Generations
          {...moment}
          time={time}
          week={choice.week}
          onChoose={(generation) => choose({ ...choice, moment: { ...moment, generation } })}
        />
      )}
    </div>
  );
}

const STAYS = 6; // seconds, each generation, when they take over one after the other

function Generations(props: {
  learning: Learning;
  generation: number; // that runs the factory
  week: number;
  time: Time;
  onChoose: (generation: number) => void;
}) {
  const { learning, generation, week, time, onChoose } = props;
  const { aim, values, others, changedSince, published, generations, networks } = learning;
  const [isShow, setShow] = useState(false);
  const kept = generations.map(({ generation }) => generation);
  const next = isShow ? kept.find((one) => one > generation) : undefined;
  const seconds = useTakeOver({
    now: `${generation} ${week} ${isShow}`,
    next,
    stays: STAYS,
    isRunning: time.playing || time.isOver,
    takeOver: onChoose,
  });
  const choose = (generation: number) => {
    setShow(false);
    onChoose(generation);
  };
  const showAll = () => {
    setShow(true);
    onChoose(0);
    if (!time.playing && !time.isOver) time.toggle();
  };

  return (
    <>
      <div className="show">
        <button type="button" className="main" onClick={next ? () => setShow(false) : showAll}>
          {next ? "Stop here" : "Watch it learn"}
        </button>
        <span>
          Generation {generation}: <b>{amount(values[generation], aim)}</b> a week
          {next !== undefined && (
            <small>
              {time.playing || time.isOver
                ? `Generation ${next} ${seconds > 0 ? `in ${seconds} s` : "now"}`
                : `Generation ${next} when the time runs again`}
            </small>
          )}
        </span>
      </div>
      <Curve
        {...{ aim, others }}
        training={{ values, learned: values.length - 1, kept }}
        end={values.length - 1}
        playing={generation}
        onChoose={choose}
        marksKept
      />
      <p className="lead">
        {networks > 1 &&
          `${networks} networks learned like this, each from nothing. The one here is the middle one, not the best. `}
        It learned for {duration(Math.round(learning.seconds / 60))}.
      </p>
      <p>
        In each generation it played {learning.weeksPerGeneration} made-up weeks with small changes
        of its numbers, and kept what helped. The generation that you choose plays these weeks now,
        in your browser.
      </p>
      <p>
        The curve is the average {aim.name} on {learning.weeks} other weeks. The best one there,
        generation {published}, became the trained network, so its point is a little too high.{" "}
        {changedSince &&
          (others.length > 0
            ? "Some numbers of the factory have changed since it learned. The trained network earns as much with today's. The generations before it may earn more or less than the curve says. "
            : "The factory or its orders have changed since it learned, so the curve can't be compared with what is earned here. ")}
        A single week is partly luck: a large breakdown can cost more than good choices earn.
      </p>
    </>
  );
}
