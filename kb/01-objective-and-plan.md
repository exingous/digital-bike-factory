# Digital bike factory: objective and plan
Rewritten on 22 December 2026 at Leo's request. The first version (a tiny factory and an AI
made of 3 numbers) is in git history.

## In one sentence
**Watch a neural network learn to run a busy bike factory, then break the factory and see how it copes.**

## The problem
30 machines, 40 workers in two shifts, 12 bike models and 200 orders a day. Only 20 workers
are present at a time, so machines wait for people. One central brain runs the floor: it
decides which worker does which bike on which machine, and where to send the mechanic. That
happens more than a thousand times a day, and each choice changes all the later ones.

Nobody can test every plan: 200 jobs on a single machine can be ordered in about 10³⁷⁵ ways.
Factories use simple rules instead, such as "closest deadline first". On our busy days that
rule delivers fewer than half of the orders on time.

## The factory
Ten steps. Each bike model has its own route and skips some of them.

| Step | Cut | Bend | Weld | Sand | Paint | Decals | Wheels | Drivetrain | Assemble | Test |
|---|---|---|---|---|---|---|---|---|---|---|
| Machines | 3 | 2 | 5 | 3 | 3 | 2 | 3 | 3 | 4 | 2 |

What makes it hard: each worker knows only some steps, at their own speed; changing paint
colour costs time; machines break in the middle of a job and need a mechanic, for 30 minutes or
for days; steps take a little more or less time than planned; and orders arrive during the day,
some of them rush orders.

**The floor (built in M3, before the website).** The factory stands on a map, and room is limited. Bikes
travel from machine to machine, each model by its own route, past the steps it skips. When a waiting
area is full, the finished bike stays on its machine and blocks it, so one choice can cause a jam three
machines further.

The tiny factory (4 machines, 3 workers) stays as a test case that can be checked by hand.

## How the AI learns
1. **The rival.** A genetic algorithm: 60 candidates run the factory, the best are kept,
   mixed and slightly changed. It learns how much each fact matters (time left, work left,
   paint change, queue at the next step…). It is simple and very strong.
2. **The network starts from nothing.** Its first choices are random and it runs the factory badly.
   Nobody shows it a good choice, not even the expert rule.
3. **It learns by reinforcement: only from the results of its own play.** Each generation, many slightly
   changed copies of the network run the same weeks. The network moves towards the changes that did
   better, away from those that did worse, and starts again on new weeks.
4. **It has several goals,** not only bikes on time; for example bikes that leave the factory quickly, or
   less paint wasted. Goals pull against each other, so what counts most has to be chosen (open: E05-S09).

It can always continue learning from its last version, for example on a new factory floor.

When running the factory, the trained network chooses at once, without simulating the future.

## What a visitor sees
One web page, nothing to install:
- **The factory:** a map with every machine, worker and bike, moving through the day; jams are seen growing.
- **The brain:** click any choice and see the network score the possible trios
  (worker, bike, machine), and why.
- **The learning:** slide from the untrained network to the trained one, on the same day.
- **What if:** break a machine for an hour or for days, send workers home, add rush orders; compare before and after.

## Proving it, honestly
- Every method plays the same days, and no AI has seen the test days.
- Opponents: simple rules, an expert rule tuned on other days, and the genetic algorithm.
- At least 5 training runs; we show the middle result and the spread, not the best one.
- If the network only ties with the genetic algorithm, we say so. In the prototype, it ties.
- The data is simulated. We say that too.

## Success
1. The AI clearly beats the tuned expert rule on days it never saw.
2. A stranger understands the page in 30 seconds and wants to click.
3. Anyone can reproduce the results table with one command.

Beating the genetic algorithm with the network is a goal, not a promise.

## The stages
| Stage | At the end |
|---|---|
| M1 The factory | A day of the large factory runs, is checked and scored; rules compete fairly |
| M2 The AI | The genetic algorithm and the network are trained and judged |
| M3 The floor and the show | The factory gets a map with limited room and the AI learns it; then the public page, the README, v1.0 |
| M4 Live twin | Optional, after v1.0: follow and steer an emulated real factory |
| M5 The people | After v1.0: workers with stats, shifts and breaks, assigned to a place and a time |
| M6 The money | After v1.0: everything the factory earns and spends, and whether it is profitable |
| M7 The machine market | After v1.0: with a budget, the brain buys, moves and sells machines to build a better factory; visitors get the same budget and try to beat it |

Until M4 this is a simulation-based twin: no real factory feeds it.

## Kept small on purpose
Not in the plan: accounts, a server, a database, 3D, demand forecasting, predictive
maintenance, several factories. A new idea must make the one page better or the proof
stronger; otherwise it waits.
