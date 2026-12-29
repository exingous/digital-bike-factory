// The training that goes on in this page, also while its panel is closed. What it plays and what it learns
// from that is decided in Rust (rust/src/training.rs), in the workers. No React here: a panel subscribes.

import expertFile from "../../../data/expert-rule.json";
import {
  beginTraining,
  bestGeneration,
  judgingRuns,
} from "../../../rust/web/pkg/bikefactory_core.js";
import type { FactoryFile } from "../create/file.ts";
import { CORES, Crew } from "./crew.ts";
import { type Kept, keep, kept, type Learned, readLearned, type Who, whoLearns } from "./file.ts";

/** As many as `bikefactory train` plays if nobody says otherwise: `GENERATIONS` in rust/src/training.rs. */
export const ROUNDS = 150;
const RUNS = [...judgingRuns()];
const NUMBERS_PER_GAME = 5; // `Played` in rust/src/training.rs

export type State = {
  training?: Kept;
  doing: "nothing" | "learning" | "on a break";
  /** The factory in which it learns. */
  factory?: FactoryFile;
  /** How much of this round is played, from 0 to 1. */
  part: number;
  cores: number;
  /** It could not go on, or the file was not opened. */
  why?: string;
  /** This browser keeps it for the next visit. */
  isKept: boolean;
};

/** How often it has learned: the network is judged once before it begins, see `lesson` in learning.rs. */
export const roundsOf = (learned: Learned): number =>
  Math.max(learned.generations.length - Number(whoLearns(learned) === "neural network"), 0);

/** The place of the best round, which is the one that counts. */
export const bestOf = ({ generations }: Learned): number | undefined =>
  bestGeneration(generations.map(({ profit }) => profit));

class Trainer {
  private state: State = {
    doing: "nothing",
    part: 0,
    cores: Math.max(Math.floor(CORES / 2), 1), // the others are for whatever else one does
    isKept: true,
  };
  private crew?: Crew;
  private readonly listeners = new Set<() => void>();

  constructor() {
    kept().then((training) => {
      if (this.state.training === undefined) this.tell({ training });
    });
  }

  readonly subscribe = (listener: () => void) => {
    this.listeners.add(listener);
    return () => this.listeners.delete(listener);
  };
  readonly now = () => this.state;

  /** From nothing. The same training again would learn the same, so it gets the next number for its luck. */
  begin(who: Who, factory: FactoryFile): void {
    const last = this.state.training?.learned.about.seed;
    this.stop();
    const learned: Learned = beginTraining(who, factory, Number(last ?? 0) + 1);
    this.tell({ training: { learned } });
    this.goOn(factory);
  }

  open(text: string, factory: FactoryFile): void {
    try {
      const learned = readLearned(text, factory);
      this.stop();
      this.keep({ learned });
    } catch (error) {
      this.tell({ why: (error as Error).message });
    }
  }

  pause(): void {
    this.crew?.pause();
    this.tell({ doing: "on a break" });
  }

  /** The round that is not over is played again if it goes on later. */
  stop(): void {
    this.crew?.leave();
    this.crew = undefined;
    this.tell({ doing: "nothing", part: 0, why: undefined });
  }

  resize(cores: number): void {
    this.crew?.resize(cores);
    this.tell({ cores });
  }

  goOn(factory: FactoryFile): void {
    this.tell({ doing: "learning", why: undefined });
    if (this.crew) {
      this.crew.goOn();
      return;
    }
    const crew = new Crew(this.state.cores);
    this.crew = crew;
    this.tell({ factory });
    this.learn(crew, factory).catch((error: Error) => {
      if (this.crew !== crew) return;
      console.error(error);
      this.stop();
      this.tell({ why: `It had to stop: ${error.message}` });
    });
  }

  private async learn(crew: Crew, factory: FactoryFile): Promise<void> {
    if (this.state.training === undefined) return;
    let { learned, expert } = this.state.training;
    await crew.all("enter", factory);
    const { about, now, generations } = learned;
    let [games] = await crew.all("goOn", { about, now }, generations.length);
    if (expert === undefined) {
      const earned = await crew.share(RUNS.length, (helper, n) =>
        helper.ask("earns", expertFile.settings, RUNS[n]),
      );
      expert = earned.reduce((sum, one) => sum + one, 0) / RUNS.length;
      this.keep({ learned, expert });
    }
    let began = crew.milliseconds();
    let played = 0; // of this round
    while (roundsOf(learned) < ROUNDS) {
      // A round is two parts: a lesson, then the weeks that judge it.
      const here = played;
      const all = here + games + (here === 0 && games > RUNS.length ? RUNS.length : 0);
      const answers = await crew.share(
        games,
        (helper, game) => helper.ask("play", game),
        (done) => this.say((here + done) / all),
      );
      played += games;
      const numbers = new Float64Array(games * NUMBERS_PER_GAME);
      for (const [game, answer] of answers.entries()) numbers.set(answer, game * NUMBERS_PER_GAME);
      const [next] = await crew.all("learn", numbers);
      games = next.games;
      if (next.over === undefined) continue;
      const seconds = Math.round((crew.milliseconds() - began) / 100) / 10;
      const round = { ...next.over.round, seconds };
      learned = { about, now: next.over.now, generations: [...learned.generations, round] };
      this.keep({ learned, expert });
      this.tell({ part: 0 });
      [began, played] = [crew.milliseconds(), 0];
    }
    this.stop();
  }

  private keep(training: Kept): void {
    this.tell({ training });
    keep(training).then(
      () => this.tell({ isKept: true }),
      () => this.tell({ isKept: false }),
    );
  }

  /** Not after each game: some take a millisecond. */
  private said = 0;
  private say(part: number): void {
    const now = performance.now();
    if (now - this.said < 200) return;
    this.said = now;
    this.tell({ part });
  }

  private tell(news: Partial<State>): void {
    this.state = { ...this.state, ...news };
    for (const listener of this.listeners) listener();
  }
}

export const trainer = new Trainer();
