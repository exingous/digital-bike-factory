# Digital bike factory: objective and plan
Rewritten on 22 December 2026 at Leo's request, and turned towards money and 3D on 24 December 2026 (D-042),
and towards your own factory on 26 December 2026 (D-056). The first version (a tiny factory and an AI
made of 3 numbers) is in git history.

## In one sentence
**Describe your bike factory, let a neural network learn to run it for the most profit, get advice on which machine to buy, and
watch it run live in 3D, also when something breaks.**

## The problem
30 machines, 40 workers in two shifts, 12 bike models and 250 bikes a day. Only 20 workers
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

This is the small factory. A switch shows the **mega factory** (D-062): 5 times the bikes, with robots and large machines that work on
several bikes at once or do two steps in one go (D-063). Each factory has its own network and genetic algorithm (D-060).

What makes it hard: each worker knows only some steps, at their own speed, which the factory finds out from finished jobs; changing paint
colour costs time; machines break in the middle of a job and need a mechanic, for 30 minutes or
for days; steps take a little more or less time than planned; and material has to be bought in time.

**The orders (D-061).** Most of a week's orders arrive on Monday: 1 to 12 bikes of one model and colour, due in 14 to 21 days, some express in
7 to 14. None is refused. The brain decides when to build what, for example all the blue ones together.

**The stock (D-065).** Tubes, paint, wheel parts, drivetrains and small parts are bought in advance, take days to arrive, and need room in a
warehouse with a limit. Express is faster and costs more.

**The reputation (D-066).** A late order costs money now, and customers later: with less reputation, fewer orders come.

**The floor (built in M3, before the website).** The factory stands on a map, and room is limited. Bikes
travel from machine to machine, each model by its own route, past the steps it skips. When a waiting
area is full, the finished bike stays on its machine and blocks it, so one choice can cause a jam three
machines further.

**The money.** A finished bike brings its price. Materials, wasted paint, energy, repairs, wages and rent cost money, and
a late bike costs a penalty that grows with every hour. The brain has one goal: the most profit. How it gets there is its
own business: fewer late bikes, less paint thrown away, or less money lying in the warehouse.

**A factory that changes.** Some machines can be set up for another step. When the bending table breaks, a cutting table can
become a bending table; that takes time and money, and the brain decides if it is worth it.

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
4. **It plays for profit.** Late bikes, wasted paint and material bought in a hurry are all in that one number (D-046).

**The training runs on the website**, in the visitor's browser, as fast as on the Mac (D-055). It can be paused, saved as a file and
continued. Each factory learns from nothing, because a network from one factory would not work in a very different one.

When running the factory, the trained network chooses at once, without simulating the future.

## What a visitor sees
One website, nothing to install, in four steps (D-056):
- **Factory:** your machines and their places. A typical factory is filled in, and each change is played through at once.
- **Train:** the network learns to run it, and every number of the training can be seen.
- **Advice:** which machine to buy, move or sell, what it brings a week, and after how many weeks it is paid back.
- **Run:** the orders come in one by one, against the other methods in the same week. Break something and see the answer.

On all of them:
- **The factory:** one large factory in 3D, with every machine, worker and bike at work. Turn it, zoom in, see jams grow.
- **The money:** what came in, what went out, and why, at every minute.
- **The brain:** click any choice and see the network score the possible trios
  (worker, bike, machine), and why.
- **What if:** break a machine for an hour or for days, let somebody be ill or leave, add express orders; compare before and after. The page shows who can
  take over and whom to teach. It never ranks people (D-064).

## Proving it, honestly
- Every method plays the same days, and no AI has seen the test days.
- Opponents: simple rules, an expert rule tuned on other days, and the genetic algorithm.
- At least 5 training runs; we show the middle result and the spread, not the best one.
- If the network only ties with the genetic algorithm, we say so. In calm weeks, it ties.
- The data is simulated. We say that too.

## Success
1. The AI clearly earns more than the tuned expert rule on days it never saw.
2. A stranger finds the page beautiful, understands it in 30 seconds and wants to click.
3. Anyone can reproduce the results table with one command.

Beating the genetic algorithm with the network is a goal, not a promise.

## The stages
| Stage | At the end |
|---|---|
| M1 The factory | A day of the large factory runs, is checked and scored; rules compete fairly |
| M2 The AI | The genetic algorithm and the network are trained and judged |
| M3 The real factory and the show | A map with limited room, money, machines that can be converted, bought and sold; stock and reputation; a mega factory; a 3D website where anybody creates a factory, trains for it and gets advice; the final judgement, v1.0 |
| M4 Live twin | Optional, after v1.0: follow and steer an emulated real factory |
| M5 The people | After v1.0: workers with stats, shifts and breaks, assigned to a place and a time |
| M7 The contest | After v1.0: visitors get the same money as the brain and try to build a better factory |

Until M4 this is a simulation-based twin: no real factory feeds it.

## Kept small on purpose
Not in the plan: accounts, a server, a database, demand forecasting, predictive
maintenance, more than the two factories. A new idea must make the one page better or the proof
stronger; otherwise it waits.
