// The training that goes on in this page, also while its panel is closed. What it plays and what it learns
// from that is decided in Rust (rust/src/training.rs), in the workers. No React here: a panel subscribes.

import expertFile from "../../../data/expert-rule.json";
import {
  beginTraining,
  bestGeneration,
  factoryFingerprint,
  judgingRuns,
  moreProfit,
  unseenRuns,
} from "../../../rust/web/pkg/bikefactory_core.js";
import type { FactoryFile } from "../create/file.ts";
import { CORES, Crew } from "./crew.ts";
import {
  type Kept,
  keep,
  kept,
  type Learned,
  readLearned,
  type Week,
  type Who,
  whoLearns,
} from "./file.ts";

/** As many as `bikefactory train` plays if nobody says otherwise: `GENERATIONS` in rust/src/training.rs. */
export const ROUNDS = 150;
const RUNS = [...judgingRuns()];
const UNSEEN = [...unseenRuns()];
const NUMBERS_PER_GAME = 5; // `Played` in rust/src/training.rs

/** What has been tried in a round: the profit of a week of each who has played, in the order in which they
 * were done. `of`: how many there are. */
export type Tries = { round: number; of: number; profits: number[] };

export type State = {
  training?: Kept;
  /** The last one of the other kind. */
  other?: Kept;
  tries?: Tries;
  doing: "nothing" | "learning" | "on a break" | "in a test";
  /** How much of this round, or of the test, is played, from 0 to 1. */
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
  private factory?: FactoryFile; // in which the crew plays
  private readonly listeners = new Set<() => void>();

  constructor() {
    kept().then(([training, other]) => {
      if (this.state.training === undefined) this.tell({ training, other });
    });
  }

  readonly subscribe = (listener: () => void) => {
    this.listeners.add(listener);
    return () => this.listeners.delete(listener);
  };
  readonly now = () => this.state;

  /** The last one of this kind, or of the other one. */
  private last(who: Who, isThis = true): Kept | undefined {
    const { training, other } = this.state;
    return [training, other].find((one) => one && (whoLearns(one.learned) === who) === isThis);
  }

  /** From nothing. The same training again would learn the same, so it gets the next number for its luck. */
  begin(who: Who, factory: FactoryFile): void {
    const seed = this.last(who)?.learned.about.seed;
    this.leave();
    const learned: Learned = beginTraining(who, factory, Number(seed ?? 0) + 1);
    this.tell({ training: { learned }, other: this.last(who, false), tries: undefined });
    this.goOn(factory);
  }

  open(text: string, factory: FactoryFile): void {
    try {
      const learned = readLearned(text, factory);
      this.leave();
      this.tell({ other: this.last(whoLearns(learned), false), tries: undefined });
      this.keep({ learned });
      this.test(factory);
    } catch (error) {
      this.tell({ why: (error as Error).message });
    }
  }

  pause(): void {
    this.crew?.pause();
    this.tell({ doing: "on a break" });
  }

  /** The round that is not over is played again if it goes on later. What it has learned is put to the test. */
  stop(): void {
    const { doing, training } = this.state;
    this.leave();
    if (doing === "in a test" || !this.factory || !training) return;
    const { learned, test } = training;
    const isTested = test?.factory === learned.about.factory_fingerprint;
    if (!isTested || bestOf(learned) !== test?.round) this.test(this.factory);
  }

  private leave(): void {
    this.crew?.leave();
    this.crew = undefined;
    this.tell({ doing: "nothing", part: 0, why: undefined });
  }

  resize(cores: number): void {
    this.crew?.resize(cores);
    this.tell({ cores });
  }

  goOn(factory: FactoryFile): void {
    if (this.state.doing === "on a break") {
      this.tell({ doing: "learning" });
      this.crew?.goOn();
    } else this.work("learning", factory, (crew) => this.learn(crew));
  }

  /** The best round against the expert rule, on weeks that nobody has used before. The factory can be another
   * one than where it learned: a change does not always need a new training (D-060). */
  test(factory: FactoryFile): void {
    this.work("in a test", factory, async (crew) => {
      let { training } = this.state;
      const round = training && bestOf(training.learned);
      if (training === undefined || round === undefined) return this.leave();
      const isItsOwn = factoryFingerprint(factory) === training.learned.about.factory_fingerprint;
      if (isItsOwn) training = await this.withExpert(crew, training); // a file doesn't say it
      const { numbers, weights } = training.learned.generations[round];
      const its = await this.weeks(crew, weights ?? { numbers }, UNSEEN, [0, 0.5]);
      const others = await this.weeks(crew, expertFile.settings, UNSEEN, [0.5, 1]);
      const profits = (weeks: Week[]) => weeks.map(({ profit }) => profit);
      const [more, margin] = moreProfit(profits(its), profits(others));
      const test = { round, factory: factoryFingerprint(factory), more, margin };
      this.keep({ ...training, test });
      this.leave();
    });
  }

  private work(
    doing: State["doing"],
    factory: FactoryFile,
    how: (crew: Crew) => Promise<void>,
  ): void {
    this.leave();
    const crew = new Crew(this.state.cores);
    [this.crew, this.factory] = [crew, factory];
    this.tell({ doing });
    const all = crew.all("enter", factory).then(() => how(crew));
    all.catch((error: Error) => {
      if (this.crew !== crew) return;
      console.error(error);
      this.leave();
      this.tell({ why: `It had to stop: ${error.message}` });
    });
  }

  /** How somebody's week goes in each of these runs. `from`, `to`: the part of the work that this is. */
  private weeks(crew: Crew, rule: unknown, runs: number[], [from, to] = [0, 0]): Promise<Week[]> {
    return crew.share(
      runs.length,
      (helper, n) => helper.ask("week", rule, runs[n]),
      (done) => this.say(from + ((to - from) * done) / runs.length),
    );
  }

  /** With how the expert rule does on the weeks that judge each round. */
  private async withExpert(crew: Crew, training: Kept): Promise<Kept> {
    if (training.expert !== undefined) return training;
    const weeks = await this.weeks(crew, expertFile.settings, RUNS);
    const average = (what: keyof Week) =>
      weeks.reduce((sum, week) => sum + week[what], 0) / weeks.length;
    const expert: Week = {
      profit: average("profit"),
      on_time: average("on_time"),
      hours_in_factory: average("hours_in_factory"),
      colour_changes: average("colour_changes"),
    };
    this.keep({ ...training, expert });
    return { ...training, expert };
  }

  private async learn(crew: Crew): Promise<void> {
    if (this.state.training === undefined) return;
    const { about, now, generations } = this.state.training.learned;
    let [{ games, players }] = await crew.all("goOn", { about, now }, generations.length);
    let { learned, expert, test } = await this.withExpert(crew, this.state.training);
    let began = crew.milliseconds();
    let played = 0; // of this round
    while (roundsOf(learned) < ROUNDS) {
      // A round is two parts: a lesson, then the weeks that judge it.
      const here = played;
      const all = here + games + (here === 0 && games > RUNS.length ? RUNS.length : 0);
      // In a lesson, what each one earned is shown as soon as all of its games are played.
      const [inRound, of, runs] = [roundsOf(learned) + 1, players, games / players];
      const [sums, left] = [new Array(of).fill(0), new Array(of).fill(runs)];
      const profits: number[] = [];
      const tries = () => (of > 1 ? { round: inRound, of, profits: [...profits] } : undefined);
      const answers = await crew.share(
        games,
        async (helper, game) => {
          const answer = await helper.ask("play", game);
          const one = Math.floor(game / runs); // who played it
          sums[one] += answer[0]; // the profit is the first of the numbers
          if (--left[one] === 0) profits.push(sums[one] / runs);
          return answer;
        },
        (done) => this.say((here + done) / all, tries()),
      );
      if (of > 1) this.tell({ tries: tries() });
      played += games;
      const numbers = new Float64Array(games * NUMBERS_PER_GAME);
      for (const [game, answer] of answers.entries()) numbers.set(answer, game * NUMBERS_PER_GAME);
      const [next] = await crew.all("learn", numbers);
      ({ games, players } = next);
      if (next.over === undefined) continue;
      const seconds = Math.round((crew.milliseconds() - began) / 100) / 10;
      const round = { ...next.over.round, seconds };
      learned = { about, now: next.over.now, generations: [...learned.generations, round] };
      this.keep({ learned, expert, test });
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
  private say(part: number, tries?: Tries): void {
    const now = performance.now();
    if (now - this.said < 200) return;
    this.said = now;
    this.tell(tries ? { part, tries } : { part });
  }

  private tell(news: Partial<State>): void {
    this.state = { ...this.state, ...news };
    for (const listener of this.listeners) listener();
  }
}

export const trainer = new Trainer();
