import { useEffect, useEffectEvent, useRef, useState } from "react";

/** One network after the other runs the factory: says in how many seconds the `next` one takes over
 * from `now`, and then tells `takeOver`. It waits while the time stands still, while nobody looks, and
 * while the mouse holds something. */
export function useTakeOver<One>(props: {
  now: string; // who runs it, and what: each has its time from the start
  next: One | undefined; // nobody, at least for now
  stays: number; // seconds, at least
  isRunning: boolean;
  takeOver: (next: One) => void;
}): number {
  const { now, next, stays, isRunning } = props;
  const waited = useRef(0);
  const [seconds, setSeconds] = useState(stays);
  // biome-ignore lint/correctness/useExhaustiveDependencies: each one has its time from the start
  useEffect(() => {
    waited.current = 0;
    setSeconds(stays);
  }, [now, stays]);
  const wait = useEffectEvent(() => {
    if (document.hidden) return;
    waited.current += 0.5;
    setSeconds(Math.max(Math.ceil(stays - waited.current), 0));
    if (next === undefined || waited.current < stays) return;
    if (document.querySelector("main :active")) return;
    props.takeOver(next);
  });
  useEffect(() => {
    if (!isRunning) return;
    const timer = setInterval(wait, 500);
    return () => clearInterval(timer);
  }, [isRunning]);
  return seconds;
}
