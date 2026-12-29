// All the cores of this device that work for a training: one Web Worker for each (worker.ts). No React here.

import type { Answers } from "./worker.ts";

/** How many cores this device has. */
export const CORES = navigator.hardwareConcurrency || 1;

/** One worker. It gets the next question only when it has answered the last one. */
class Helper {
  private readonly worker = new Worker(new URL("./worker.ts", import.meta.url), { type: "module" });

  ask<Question extends keyof Answers>(
    question: Question,
    ...about: Parameters<Answers[Question]>
  ): Promise<ReturnType<Answers[Question]>> {
    return new Promise((resolve, reject) => {
      this.worker.onmessage = ({ data: { answer, why } }) =>
        why === undefined ? resolve(answer) : reject(new Error(why));
      // It could not even begin, or has no memory left.
      this.worker.onerror = ({ message }) => reject(new Error(message || "it could not begin"));
      this.worker.postMessage([question, ...about]);
    });
  }

  leave(): void {
    this.worker.terminate();
  }
}

export class Crew {
  private readonly helpers = Array.from({ length: CORES }, () => new Helper());
  private size: number;
  private isOnBreak = false;
  private waiting: (() => void)[] = [];
  private worked = 0; // milliseconds, until the last break
  private since = performance.now();

  /** All are there from the start, so that `size` can change at any moment. Only so many play. */
  constructor(size: number) {
    this.size = size;
  }

  /** Every one of them does this. */
  all<Question extends keyof Answers>(
    question: Question,
    ...about: Parameters<Answers[Question]>
  ): Promise<ReturnType<Answers[Question]>[]> {
    return Promise.all(this.helpers.map((helper) => helper.ask(question, ...about)));
  }

  /** Whoever is free does the next task. The answers are in the order of the tasks. */
  async share<Answer>(
    tasks: number,
    doIt: (helper: Helper, task: number) => Promise<Answer>,
    onDone: (done: number) => void = () => {},
  ): Promise<Answer[]> {
    const answers: Answer[] = [];
    let [next, done] = [0, 0];
    const work = async (helper: Helper, place: number) => {
      while (next < tasks) {
        if (this.isOnBreak || place >= this.size) {
          await new Promise<void>((goOn) => this.waiting.push(goOn));
          continue;
        }
        const task = next++;
        if (next === tasks) this.wake(); // nobody has to wait for a task any more
        answers[task] = await doIt(helper, task);
        onDone(++done);
      }
    };
    await Promise.all(this.helpers.map(work));
    return answers;
  }

  /** Whoever plays now ends that game first. */
  pause(): void {
    this.worked = this.milliseconds();
    this.isOnBreak = true;
  }

  goOn(): void {
    this.since = performance.now();
    this.isOnBreak = false;
    this.wake();
  }

  resize(size: number): void {
    this.size = size;
    this.wake();
  }

  /** How long it has worked, without the breaks. */
  milliseconds(): number {
    return this.isOnBreak ? this.worked : this.worked + performance.now() - this.since;
  }

  /** At once, also in the middle of a game. Then no answer comes any more. */
  leave(): void {
    for (const helper of this.helpers) helper.leave();
  }

  private wake(): void {
    for (const goOn of this.waiting.splice(0)) goOn();
  }
}
