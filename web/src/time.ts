// The time of the page. It counts minutes from the first morning of the week. After midnight comes
// 08:00: the closed hours are skipped.

import { useCallback, useEffect, useRef, useState } from "react";
import { MINUTES_PER_DAY } from "./moves.ts";

// The time stands still at the end of a minute, not at its beginning: then nobody is halfway to a
// machine (walks.ts).
const END = 0.95;
const REST = 3; // seconds at midnight, so that the result of the day can be read

/** Is told the time in each frame while it plays, up to 60 times a second. A drawing listens here, so
 * React has nothing to do between two whole minutes. */
type Listener = (now: number, speed: number) => void;

export type Time = {
  now: number; // whole minutes
  playing: boolean;
  isOver: boolean; // the week, so it stands still
  speed: number; // minutes of the factory in one second
  setSpeed: (speed: number) => void;
  toggle: () => void;
  goTo: (minute: number) => void;
  /** While a visitor holds the slider, the time waits for them. */
  hold: (held: boolean) => void;
  /** Calls the listener at once, and then in each frame. Gives a function that ends it. */
  listen: (listener: Listener) => () => void;
};

/** `days` in the week, each open for `openMinutes`. */
export function useTime(
  start: number,
  startSpeed: number,
  days: number,
  openMinutes: number,
): Time {
  const exact = useRef(start + END); // with the part of a minute that React does not know about
  const held = useRef(false);
  const rested = useRef(0); // seconds, at the end of this day
  const listeners = useRef(new Set<Listener>());
  const [now, setNow] = useState(start);
  const [speed, setSpeed] = useState(startSpeed);
  // Visitors can ask their system for less movement. Then the page waits for them to press Play.
  const [playing, setPlaying] = useState(
    () => !window.matchMedia("(prefers-reduced-motion: reduce)").matches,
  );
  const newest = useRef(speed);
  newest.current = speed;

  const jump = useCallback((moment: number) => {
    exact.current = moment;
    rested.current = 0;
    setNow(Math.floor(moment)); // the same minute as before: React does nothing
    for (const listener of listeners.current) listener(moment, newest.current);
  }, []);
  const goTo = useCallback((minute: number) => jump(minute + END), [jump]);

  /** When this day closes, and when the next one opens: none after the last day. */
  const midnight = useCallback(() => {
    const day = Math.floor(exact.current / MINUTES_PER_DAY);
    return {
      closes: day * MINUTES_PER_DAY + openMinutes + END,
      nextMorning: day + 1 < days ? (day + 1) * MINUTES_PER_DAY : undefined,
    };
  }, [days, openMinutes]);

  const toggle = useCallback(() => {
    const { closes, nextMorning } = midnight();
    // Play, after a pause at midnight: the next day. After the last one, the first day again.
    if (!playing && exact.current >= closes) jump(nextMorning ?? 0);
    setPlaying(!playing);
  }, [playing, midnight, jump]);

  useEffect(() => {
    if (!playing) return;
    let before: number | undefined;
    let frame = requestAnimationFrame(function next(time) {
      // After a pause, like in a hidden tab, it goes on where it was.
      const seconds = Math.min(time - (before ?? time), 100) / 1000;
      before = time;
      const { closes, nextMorning } = midnight();
      if (held.current) {
        // The visitor moves it.
      } else if (exact.current < closes) {
        jump(Math.min(exact.current + seconds * newest.current, closes));
      } else if (nextMorning === undefined) {
        setPlaying(false);
        return;
      } else {
        rested.current += seconds;
        if (rested.current >= REST) jump(nextMorning);
      }
      frame = requestAnimationFrame(next);
    });
    return () => cancelAnimationFrame(frame);
  }, [playing, midnight, jump]);

  // The space bar, as in a video, also after a click on a slider or a speed. Only a button or a menu
  // that has the focus needs it for itself.
  useEffect(() => {
    const press = (event: KeyboardEvent) => {
      if (event.key !== " " || (event.target as Element).closest("button, select")) return;
      event.preventDefault(); // it would scroll the page
      if (!event.repeat) toggle();
    };
    document.addEventListener("keydown", press);
    return () => document.removeEventListener("keydown", press);
  }, [toggle]);

  const hold = useCallback((isHeld: boolean) => {
    held.current = isHeld;
  }, []);
  const listen = useCallback((listener: Listener) => {
    listeners.current.add(listener);
    listener(exact.current, newest.current);
    return () => {
      listeners.current.delete(listener);
    };
  }, []);
  const isOver = !playing && now === (days - 1) * MINUTES_PER_DAY + openMinutes;
  return { now, playing, isOver, speed, setSpeed, toggle, goTo, hold, listen };
}
