# digital-bike-factory

[![CI](https://github.com/exingous/digital-bike-factory/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/exingous/digital-bike-factory/actions/workflows/ci.yml)

**Watch a neural network learn to run a busy bike factory, then break the factory and see how it copes.**

30 machines, 40 workers in two shifts, 200 orders a day. More than a thousand times a day, one
central brain must decide which worker does which bike on which machine. There are far too
many plans to test them all: 200 jobs on one machine can be ordered in about 10³⁷⁵ ways. So
a neural network learns to choose, from nothing, only by running the factory again and again.

> **Status: the AI works, the show is being rebuilt.** The factory runs, and a neural network that learned
> from nothing beats a genetic algorithm and an expert rule on weeks nobody had seen (results below).
> Next: money. A late bike will cost, wasted paint will cost, and the brain will play for the most profit,
> in a factory that you see in 3D. Full plan: [plan/ROADMAP.md](plan/ROADMAP.md).

You need [uv](https://docs.astral.sh/uv/), [Rust](https://rustup.rs) (with rustup) and
[Node](https://nodejs.org) 22.18 or later. `make setup` says so if Rust or Node is missing.

```sh
make setup
uv run bikefactory show factory
uv run bikefactory show floor                                 # the map: where every machine stands
uv run bikefactory show money                                 # what everything brings and costs
uv run bikefactory show day data/days/sample-day.json --factory data/tiny-factory.json
uv run bikefactory run data/days/sample-day.json --factory data/tiny-factory.json
uv run bikefactory run data/days/sample-day.json --factory data/tiny-factory.json --order O1   # one order
uv run bikefactory run --week 3 --rule expert                 # a made-up week of 1000 orders, and its jams
uv run bikefactory run --week 3 --rule network                # a neural network that learned from nothing
uv run bikefactory money --week 3 --rule network              # what that week earned, and what it cost
uv run bikefactory compare --pool tuning --weeks 50           # six ways to choose, side by side
uv run bikefactory show genetic                               # what the genetic algorithm learned
uv run bikefactory show paint                                 # what the network's slider for saving paint does
make bench        # how long a day and a week take to make up and to play
```

The website is in `web/` and goes online from main by itself: the factory in 3D, a menu for who runs it, what
it has earned this week next to the expert rule, and another week with one click. A click on the money shows
what it is made of. A click on a machine says why it stands still and where the jam begins, and from there you can
follow one bike, or see where bikes wait the most in the whole week. A click on "It learned from nothing, only by
playing" shows how the network learned: choose a generation, and it runs the factory at the same minute of the
same week. Phones, and computers without 3D, get a flat picture. Your browser plays the week with the
same Rust simulator that Python uses. `make demo` opens it on your computer. After a change of the network, the
factory or the rules, `make website-files` writes the files it needs again.

![The factory at 15:50, run by the neural network](docs/website.jpg)

![A click on Weld 2: its bike can't leave, and the jam begins two steps farther on, at the broken Decals machines](docs/website-jam.jpg)

![The same Thursday, 16:40, run by the network before it learned anything: 168 orders are late](docs/website-untrained.jpg)

![And by the trained one: none is late](docs/website-trained.jpg)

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
   weeks, and the network moves towards the changes that did better. Points come first; then a
   short second step teaches it to save paint when asked.
4. **A web page** shows the factory running, why each choice was made, the network going
   from beginner to expert, and what happens when you break a machine.

## Results today

5 neural networks and 5 genetic algorithms learned from nothing, each with its own random numbers and as much
practice: 54,000 weeks. Then all of them played the same 300 test weeks of 1000 orders, once. How to judge was
written down before the training ([D-037](kb/04-decisions.md)).
The score is the share of the points that could be won: an on-time order wins all its points, a late one
half at most, and rush orders count 3 times.

| Who chooses the next job | **Score** | On time |
|---|---|---|
| Oldest order first | 22.9 | 10.9% |
| Closest deadline first | 25.1 | 9.8% |
| Quickest job first | 55.2 | 45.4% |
| Expert rule from the literature, adapted and tuned | 90.6 | 87.3% |
| Genetic algorithm, average of 5 | 92.3 | 89.4% |
| **Neural network, average of 5** | **93.0** | **91.1%** |

- The networks win by **0.70 ± 0.35** points against the genetic algorithms and by **2.40 ± 0.39** against the expert rule.
  The margins cover the luck of the weeks and of the trainings.
- In hard weeks the lead over the genetic algorithms grows to 1.17 ± 0.50. In calm weeks it is a **tie**: 0.16 ± 0.28.
- Before learning, the same 5 networks scored 33 to 50.
- The network on the website is the middle one of the 5 on other weeks, not the best one.

The factory and its weeks are invented. Every score is in [results/final-comparison.md](results/final-comparison.md).

**The three best know the floor.** They see which waiting areas are full and which machines are blocked, and they
count the usual time of the ways that a bike still has to go. Counting the ways is worth 0.2 points to the
expert rule and to the genetic algorithm. Also telling these two how far each single job leads gave nothing.
(Measured once with throwaway code, so no command repeats it. Not tried with the network.)

**A slider makes the network save paint**, `run --rule network --save-paint 0..1`. At 0 it plays for the points only, as in
the table above. On the same test weeks, average of the 5 networks:

| Slider | Colour changes a week | Changes saved | Points lost |
|---|---|---|---|
| 0 | 388 | | |
| 0.5 | 345 | 42.8 | 0.41 |
| 1 | 319 | **69.6** | 1.19 |

In `results/runs.tsv`, only the lines of the final comparison belong to this factory. The older ones were played
before carts carried the bikes, the first 60 even before the room between the steps was limited.

To train without the terminal, `make studio` builds a page and opens it, only on your own computer: start a network
from nothing or train a saved one further, for some generations or some hours, and watch the newest one run the
factory, badly at first, then better and better. Without training anything, it shows how the published network learned.
Afterwards `uv run bikefactory studio` is enough.

```sh
uv run bikefactory tune             # tunes the expert rule again, in 2 minutes
uv run bikefactory train all        # the 5 networks and 5 genetic algorithms, in about 3 hours; can be stopped
uv run bikefactory train network    # one network learns, from nothing, in about 20 minutes
uv run bikefactory train genetic    # evolves one genetic algorithm, in about 10 minutes
```

The same code and factory file give the same numbers. `bikefactory compare --pool tuning` compares six ways to choose
on development weeks; without `--pool tuning` it plays the test weeks and adds lines to `results/runs.tsv`.
`git restore results/runs.tsv` removes them.

## What the prototype showed

Before this code, a throwaway prototype asked whether a network can learn such a job at all. It can:
with training, its share of orders on time went from 56% and 68% (2 runs) to 94% and 95%. A genetic
algorithm did as well, 95%, without any network.

Don't compare these numbers with the table above: the prototype played single days, in a simpler
factory where any number of bikes could wait. Its expert rule had 88% of the orders on time; today's,
with little room, has 94% on single days (300 made-up ones that it was not tuned on). So the network now
has much harder opponents, and beats them. Details: [the prototype's notes](research_notes/prototype-large-factory/README.md).
Clickable sketch of the future page: download and open [docs/preview.html](docs/preview.html).

## Roadmap

| Stage | What exists at the end |
|---|---|
| **M1 The factory** | A fast, checked simulator, random days, a score, and strong opponents |
| **M2 The AI** | The genetic algorithm, and a network that visibly learns from nothing |
| **M3 The real factory and the show** | A map with limited room, money, machines that can be converted; one large factory in 3D, a training room, a brain judged by its profit, v1.0 |
| **M4 Live twin** | Optional, after v1.0: follow and steer an emulated real factory |
| **M5 The people** | After v1.0: workers with stats, shifts and breaks, assigned to a place and a time |
| **M7 The machine market** | Right after v1.0: the brain buys and places machines with a budget, and visitors try to beat it |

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
web/       the website, in TypeScript and React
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
