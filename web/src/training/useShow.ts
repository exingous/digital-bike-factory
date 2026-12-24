// Which generation runs the factory on the page, and when the next one takes over.

import { useEffect, useRef, useState } from "react";
import { START } from "../Page.tsx";
import type { Time } from "../time.ts";
import { type Choice, type Game, type Games, newWeek } from "./games.ts";
import { nearest, type Training } from "./room.ts";

const STAYS = 12; // seconds, at least: long enough to see how this generation works

/** Who takes over next: always the newest, or one after the other from the first to the newest. `none`:
 * the user has chosen a generation, and it stays. */
type Next = "newest" | "in a row" | "none";
/** `beside`: the generation to compare with. It stays the same while a training goes on, else each new
 * one would begin the comparison again. */
type Wish = Choice & { next: Next; beside: number };

export type Show = {
  game?: Game;
  wish: Wish;
  newest: number;
  coming?: { generation: number; seconds: number }; // the next one, and how soon
  problem?: string;
  keepsWeek: boolean;
  setKeepsWeek: (keeps: boolean) => void;
  /** On the same week, at the same minute. The newest one is followed again. */
  choose: (generation: number) => void;
  showAll: () => void;
  changeWeek: () => void;
};

/** `isOver`: the week has ended, so the next one begins with the next generation. */
export function useShow(
  games: Games | undefined,
  training: Training | undefined,
  time: Time,
  isOver: boolean,
): Show {
  const [wish, setWish] = useState<Wish>(() => ({
    ...{ training: null, generation: 0, week: newWeek() },
    ...{ next: "newest", beside: 0 },
  }));
  const [game, setGame] = useState<Game>();
  const [problem, setProblem] = useState<string>();
  const [keepsWeek, setKeepsWeek] = useState(false);
  const [seconds, setSeconds] = useState(STAYS);

  const name = training?.name ?? null;
  const newest = training ? nearest(training, training.learned) : 0;
  const next = training && name === wish.training ? after(wish, training, newest) : undefined;

  // Another training was chosen, or the first generation of a new one is ready.
  if (name !== wish.training)
    setWish({ ...wish, training: name, generation: newest, next: "newest", beside: 0 });

  const { training: of, generation, week } = wish;
  const other = generation === wish.beside ? 0 : wish.beside;
  const rival = of === null || generation === other ? undefined : other;
  useEffect(() => {
    let isWanted = true;
    games
      ?.play({ training: of, generation, week }, rival, () => isWanted)
      .then((played) => {
        if (played === undefined || !isWanted) return;
        setGame(played);
        setProblem(undefined);
      })
      .catch((error) => isWanted && setProblem(String(error.message ?? error)));
    return () => {
      isWanted = false;
    };
  }, [games, of, generation, week, rival]);

  // It waits while the time stands still, while nobody looks, and while the mouse holds something.
  const waited = useRef(0);
  // biome-ignore lint/correctness/useExhaustiveDependencies: each generation has its time from the start
  useEffect(() => {
    waited.current = 0;
    setSeconds(STAYS);
  }, [of, generation, week]);
  const isRunning = time.playing || isOver;
  const { goTo, playing, toggle } = time;
  useEffect(() => {
    if (!isRunning) return;
    const timer = setInterval(() => {
      if (document.hidden) return;
      waited.current += 0.5;
      setSeconds(Math.max(Math.ceil(STAYS - waited.current), 0));
      if (next === undefined || waited.current < STAYS) return;
      if (document.querySelector("main :active")) return;
      setWish((old) => ({ ...old, generation: next, week: keepsWeek ? old.week : newWeek() }));
      if (!isOver) return;
      goTo(START);
      if (!playing) toggle();
    }, 500);
    return () => clearInterval(timer);
  }, [isRunning, next, keepsWeek, isOver, goTo, playing, toggle]);

  return {
    ...{ game, wish, newest, problem, keepsWeek, setKeepsWeek },
    coming: next === undefined ? undefined : { generation: next, seconds },
    // Next to the newest stands how it began, and next to an earlier one what became of it.
    choose: (generation) =>
      setWish(
        generation === newest
          ? { ...wish, generation, next: "newest", beside: 0 }
          : { ...wish, generation, next: "none", beside: newest },
      ),
    showAll: () => {
      setWish({ ...wish, generation: 0, next: "in a row", beside: newest });
      if (!time.playing) time.toggle();
    },
    changeWeek: () => setWish({ ...wish, week: newWeek() }),
  };
}

/** Undefined: nobody, at least for now. */
function after(wish: Wish, { kept }: Training, newest: number): number | undefined {
  const { generation, next } = wish;
  if (generation === newest || next === "none") return undefined;
  if (next === "newest") return newest;
  if (kept) return kept.find((one) => one > generation);
  // Small steps at first, when it learns the most: 0, 1, 2, 3, 5, 8, 12...
  return Math.min(Math.max(generation + 1, Math.round(generation * 1.5)), newest);
}
