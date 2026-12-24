# digital-bike-factory

[![CI](https://github.com/exingous/digital-bike-factory/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/exingous/digital-bike-factory/actions/workflows/ci.yml)

**Watch a neural network learn to run a busy bike factory, then break the factory and see how it copes.**

30 machines, 40 workers in two shifts, 200 orders a day. More than a thousand times a day, one
central brain must decide which worker does which bike on which machine. There are far too
many plans to test them all: 200 jobs on one machine can be ordered in about 10³⁷⁵ ways. So
a neural network learns to choose, from nothing, only by running the factory again and again.

> **Status: early.** A prototype showed that the idea works; the real thing is being built.
> The code here loads, checks and prints the factory, makes up weeks of orders, plays them,
> with machines that break, mechanics to send, little room between the steps and a few carts that carry
> the bikes from one to the next, and reports what happened and where it jammed. Four rules can run it, from naive to expert, and so can a genetic
> algorithm that found out by itself how to choose, and a neural network that learned it from nothing
> in one short training. One command compares the first five on the same weeks.
> Full plan: [plan/ROADMAP.md](plan/ROADMAP.md).

You need [uv](https://docs.astral.sh/uv/), [Rust](https://rustup.rs) (with rustup) and
[Node](https://nodejs.org). `make setup` says so if Rust or Node is missing.

```sh
make setup
uv run bikefactory show factory
uv run bikefactory show floor                                 # the map: where every machine stands
uv run bikefactory show day data/days/sample-day.json --factory data/tiny-factory.json
uv run bikefactory run data/days/sample-day.json --factory data/tiny-factory.json
uv run bikefactory run data/days/sample-day.json --factory data/tiny-factory.json --order O1   # one order
uv run bikefactory run --week 3 --rule expert                 # a made-up week of 1000 orders, and its jams
uv run bikefactory run --week 3 --rule network                # a neural network that learned from nothing
uv run bikefactory compare --pool tuning --weeks 50           # five ways to choose, side by side
uv run bikefactory show genetic                               # what the genetic algorithm learned
make bench        # how long a day and a week take to make up and to play
```

To see the first piece of Rust run in your browser; it goes on until you press Ctrl+C:

```sh
make rust-page
```

## The idea

1. **A simulated factory** plays a whole day in milliseconds, with paint colour changes,
   breakdowns that need a mechanic, rush orders and workers who each know only some steps. Only a few
   bikes can wait before each step: when there is no place, a finished bike blocks its machine. Four
   carts carry the bikes along the aisles of a map.
2. **A genetic algorithm** learns how much each fact matters when choosing a job. It is the opponent to beat.
3. **A neural network learns from nothing, by reinforcement.** Many slightly changed copies run the same
   weeks, and the network moves towards the changes that did better. It has several goals to balance.
4. **A web page** shows the factory running, why each choice was made, the network going
   from beginner to expert, and what happens when you break a machine.

## Results today

**These results, and `results/runs.tsv`, belong to the factory before carts carried the bikes**, when a bike
was at its next step at once: the commands below now give other numbers, with a warning, until every method is
made again for the factory with carts (story E12-S06).

These are the five methods that the neural network will be compared with. Each one played the
same 300 normal test weeks of 1000 orders, then 300 calm and 300 hard ones, with looser and tighter
deadlines. Nothing was tuned or trained on them. The score is the share of the points that could be won:
an on-time order wins all its points, a late one half at most, and rush orders count 3 times.

| Who chooses the next job | **Score, normal** | On time | Score, calm | On time | Score, hard | On time |
|---|---|---|---|---|---|---|
| Oldest order first | 20.4 | 9.2% | 29.6 | 20.0% | 16.8 | 5.2% |
| Closest deadline first | 22.7 | 8.5% | 34.8 | 20.7% | 18.5 | 5.2% |
| Quickest job first | 54.6 | 44.6% | 63.1 | 60.4% | 49.4 | 34.8% |
| Expert rule from the literature, adapted and tuned | 90.3 | 86.3% | 94.2 | 93.3% | 85.3 | 77.4% |
| **Genetic algorithm** | **91.9** | **88.5%** | **95.3** | **94.6%** | **87.5** | **80.5%** |

On normal weeks the genetic algorithm is 1.57 ± 0.28 points ahead of the expert rule, and had the
better score in 86% of them. It is also ahead on calm weeks (+1.03 ± 0.24) and hard ones (+2.20 ± 0.29).
The factory and its weeks are invented.

**This is one training of the genetic algorithm**, with random seed 1, chosen beforehand. The margins
cover the luck of the weeks, not the luck of the training. On 300 weeks kept for development, trainings
with seeds 1, 2 and 3 scored 92.1, 92.3 and 91.9, against 90.2 for the expert rule. When the neural network
is judged (story E12-S07, on the final factory), several trainings will play the test weeks.

Both see which waiting areas are full and which machines are blocked. On the same development weeks that
is worth 0.7 to 0.9 points to the expert rule and 0.4 to 0.7 to the genetic algorithm, over 3 seeds each
(measured once with throwaway code, so no command repeats it).

The expert rule could still be a little better: it sends the mechanic to the shortest repair and does not look at
blocked machines there. Doing so gave it 0.2 to 0.3 points on development weeks. It will, before the final comparison.

**The neural network learns from nothing.** It has had one short training (23 minutes on 4 cores),
with random seed 1, chosen beforehand. On the 100 weeks that follow its progress, its score
is 58.0 with the random numbers it starts from, 92.7 at its best, in generation 138, and 92.5 after the last
one, 150. The best is the one kept in `data/network.json`. This training started luckily: of 20 random networks,
played on 20 of these weeks, the best scores 57 (this one), the middle one 28 and the worst 16.

The kept network on 300 other development weeks, which no training used:

| Who chooses the next job | Score | On time |
|---|---|---|
| Neural network | 93.2 | 91.2% |
| Genetic algorithm | 92.1 | 88.8% |
| Expert rule | 90.2 | 86.2% |

That is 3.01 ± 0.26 points ahead of the expert rule and 1.14 ± 0.23 ahead of the genetic algorithm, which
learned from fewer weeks (21,600 played, against 54,000). It is not a final result: another seed may end better or
worse. The network joins the table above when it is trained for real.

What did not work yet: the network is also told when quick orders or little paint matter more, and so far
that does nothing useful. Saving paint will get a learning step of its own, on the final factory.

```sh
uv run bikefactory compare          # plays them all again, and adds its lines to results/runs.tsv
uv run bikefactory train genetic    # evolves the genetic algorithm again, in a few minutes
uv run bikefactory train network    # the network learns again, from nothing, in about half an hour
uv run bikefactory show training    # in another terminal: a page that shows it learning, live or afterwards
```

The same code and factory file give the same numbers. `git restore results/runs.tsv` removes the lines
you added. The first 60 results in that file are older: they come from the factory before the room between
its steps was limited, where the expert rule scored 95.1. Don't compare them with the table above.

## What the prototype showed

Before this code, a throwaway prototype asked whether a network can learn such a job at all. It can:
with training, its share of orders on time went from 56% and 68% (2 runs) to 94% and 95%. A genetic
algorithm did as well, 95%, without any network.

Don't compare these numbers with the table above: the prototype played single days, in a simpler
factory where any number of bikes could wait. Its expert rule had 88% of the orders on time; today's,
with little room, has 94% on single days (300 made-up ones that it was not tuned on). So the network now
has much harder opponents, and whether it can win is an open question. Details: [the prototype's notes](research_notes/prototype-large-factory/README.md).
Clickable sketch of the future page: download and open [docs/preview.html](docs/preview.html).

## Roadmap

| Stage | What exists at the end |
|---|---|
| **M1 The factory** | A fast, checked simulator, random days, a score, and strong opponents |
| **M2 The AI** | The genetic algorithm, and a network that visibly learns from nothing |
| **M3 The floor and the show** | A map with limited room, where bikes travel and get stuck; one big training, judged over several seeds; then the public page, the explanation, v1.0 |
| **M4 Live twin** | Optional, after v1.0: follow and steer an emulated real factory |
| **M5 The people** | After v1.0: workers with stats, shifts and breaks, assigned to a place and a time |
| **M6 The money** | After v1.0: everything the factory earns and spends, and whether it is profitable |
| **M7 The machine market** | After v1.0: the brain buys and places machines with a budget, and visitors try to beat it |

## How it is built

This project is also an experiment in building software with an AI pair, Claude Code,
without losing control of the design.

- **One conversation leads.** I ask what could be worked on and we settle open choices. The
  lead session then starts a worker agent with the model and effort the story needs, and
  critiques its pull request before merging. [plan/README.md](plan/README.md) explains it.
- **Decisions are mine and written down.** Every choice has an entry with its options
  and its *why* in [kb/04-decisions.md](kb/04-decisions.md). Open questions live in
  [kb/03-open-questions.md](kb/03-open-questions.md).
- **Checks, not trust.** Every pull request says how to see the feature work and which test
  protects each promise. An independent reviewer agent tries to break risky changes and
  every finished epic. The rules are in [kb/06-quality.md](kb/06-quality.md).

## Research

Written for the first, smaller version of the project; still useful background.

- [How real digital factories work](reports/digital-twin-industry.md): BMW iFACTORY and
  its Virtual Factory, Siemens, standards (ISO 23247, OPC UA, ISA-95), and what separates a
  twin from a simulation.
- [ML and OR for scheduling](reports/ml-for-scheduling.md): dispatch rules, GA, GP, RL,
  CP-SAT, surrogates, predictive maintenance, and an honest evaluation protocol.
- [UI and showcase](reports/ui-and-showcase.md): screen-by-screen UI proposal, stack
  options, design system and repo checklist.

## Repository layout

```
src/       the bikefactory package, in Python
rust/      the part that runs in Python and in the browser, in Rust
data/      the large factory, a tiny one to check by hand, and a sample day
schemas/   what a factory file and a day file may contain; written by code only
results/   every comparison made on test weeks, with its commit; written by code only
tests/     what the product promises, as examples
kb/        objective, open questions, decisions, progress, quality rules
plan/      backlog.json (the work list), story.py, ROADMAP.md, dashboard.html, build.py
reports/   background research
docs/      data format, and a preview of the website
research_notes/  raw notes and the prototype
.claude/   hooks, the /work skill, the worker and reviewer agents
```
