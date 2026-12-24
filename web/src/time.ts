// The time of the page: one for both factories, so they always show the same moment.

import { useCallback, useEffect, useRef, useState } from "react";

/** Is told the time in each frame while it plays, up to 60 times a second. A drawing listens here, so
 * React has nothing to do between two whole minutes. */
type Listener = (minuteOfDay: number, speed: number) => void;

export type Time = {
  minute: number; // of the day, whole
  playing: boolean;
  speed: number; // minutes of the factory in one second
  setSpeed: (speed: number) => void;
  toggle: () => void;
  goTo: (minute: number) => void;
  /** While a visitor holds the slider, the time waits for them. */
  hold: (held: boolean) => void;
  /** Calls the listener at once, and then in each frame. Gives a function that ends it. */
  listen: (listener: Listener) => () => void;
};

export function useTime(start: number, end: number, startSpeed: number): Time {
  const exact = useRef(start); // with the part of a minute that React does not know about
  const held = useRef(false);
  const listeners = useRef(new Set<Listener>());
  const [minute, setMinute] = useState(start);
  const [speed, setSpeed] = useState(startSpeed);
  // Visitors can ask their system for less movement. Then the page waits for them to press Play.
  const [playing, setPlaying] = useState(
    () => !window.matchMedia("(prefers-reduced-motion: reduce)").matches,
  );
  const newest = useRef(speed);
  newest.current = speed;

  const goTo = useCallback((moment: number) => {
    exact.current = moment;
    setMinute(Math.floor(moment)); // the same minute as before: React does nothing
    for (const listener of listeners.current) listener(moment, newest.current);
  }, []);

  const toggle = useCallback(() => {
    if (exact.current >= end) goTo(0); // the day is over: play it again
    setPlaying((now) => !now);
  }, [end, goTo]);

  useEffect(() => {
    if (!playing) return;
    let before: number | undefined;
    let frame = requestAnimationFrame(function next(time) {
      // After a pause, like in a hidden tab, it goes on where it was.
      const seconds = Math.min(time - (before ?? time), 100) / 1000;
      before = time;
      if (!held.current) goTo(Math.min(exact.current + seconds * newest.current, end));
      if (exact.current >= end) setPlaying(false);
      else frame = requestAnimationFrame(next);
    });
    return () => cancelAnimationFrame(frame);
  }, [playing, end, goTo]);

  // The space bar, as in a video. A button or a menu that has the focus needs it for itself.
  useEffect(() => {
    const press = (event: KeyboardEvent) => {
      if (event.key !== " " || event.target !== document.body) return;
      event.preventDefault(); // it would scroll the page
      if (!event.repeat) toggle();
    };
    document.addEventListener("keydown", press);
    return () => document.removeEventListener("keydown", press);
  }, [toggle]);

  const hold = useCallback((now: boolean) => {
    held.current = now;
  }, []);
  const listen = useCallback((listener: Listener) => {
    listeners.current.add(listener);
    listener(exact.current, newest.current);
    return () => {
      listeners.current.delete(listener);
    };
  }, []);
  return { minute, playing, speed, setSpeed, toggle, goTo, hold, listen };
}
