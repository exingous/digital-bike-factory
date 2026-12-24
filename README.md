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
[Node](https://nodejs.org) 22.18 or later. `make setup` says so if Rust or Node is missing.

```sh
make setup
uv run bikefactory show factory
uv run bikefactory show floor                                 # the map: where every machine stands
uv run bikefactory show day data/days/sample-day.json --factory data/tiny-factory.json
uv run bikefactory run data/days/sample-day.json --factory data/tiny-factory.json
uv run bikefactory run data/days/sample-day.json --factory data/tiny-factory.json --order O1   # one order
uv run bikefactory run --week 3 --rule expert                 # a made-up week of 1000 orders, and its jams
uv run bikefactory run --week 3 --rule network                # a neural network that learned from nothing
uv run bikefactory compare --pool tuning --weeks 50           # six ways to choose, side by side
uv run bikefactory show genetic                               # what the genetic algorithm learned
uv run bikefactory show paint                                 # what the network's slider for saving paint does
make bench        # how long a day and a week take to make up and to play
```

The website is in `web/` and goes online from main by itself: two factories on the same day, a menu for who
runs each of them, and a slider for the time of day. Your browser plays the week with the same Rust simulator
that Python uses. `make demo` opens it on your computer. After a change of the network, the factory or the
rules, `make website-files` writes the files it needs again.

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

Six ways to choose played the same 300 made-up weeks of 1000 orders. The last three were tuned or trained for this
factory, carts included, on other weeks. These 300 are kept for development, so this is **not the final
result**: that one will come from test weeks, after several trainings.
The score is the share of the points that could be won: an on-time order wins all its points, a late one
half at most, and rush orders count 3 times.

| Who chooses the next job | **Score** | On time | Colour changes a week |
|---|---|---|---|
| Oldest order first | 22.9 | 10.9% | 778 |
| Closest deadline first | 25.2 | 9.8% | 777 |
| Quickest job first | 55.4 | 45.7% | 780 |
| Expert rule from the literature, adapted and tuned | 90.6 | 87.4% | 462 |
| Genetic algorithm | 91.8 | 88.7% | 392 |
| **Neural network, after one short training** | **93.3** | **91.5%** | 394 |

The network is 1.49 ± 0.26 points ahead of the genetic algorithm, with the better score in 83% of the weeks, and
2.69 ± 0.31 ahead of the expert rule. The factory and its weeks are invented.

**The neural network learns from nothing.** It starts from random numbers, and 5 such networks that learned nothing score
33 to 50 on these weeks. The short training, 150 generations, took 18 minutes on 4 cores.

`train network`, below, ends with the last three rows of the table. No command repeats the first three rows, nor the 33 to 50 of
the untrained networks: throwaway code played these on the same weeks.

**How sure is this?** The margins cover the luck of the weeks, not the luck of the training: there was one training
of the network and one of the genetic algorithm, both with random seed 1, chosen beforehand. Another seed may
end better or worse. The network also learned from more weeks: 54,000 played, against 21,600. In story E12-S07
several trainings of both will play the test weeks.

**The three best know the floor.** They see which waiting areas are full and which machines are blocked, and they
count the usual time of the ways that a bike still has to go. Counting the ways is worth 0.2 points to the
expert rule and to the genetic algorithm. Also telling these two how far each single job leads gave nothing.
(Measured once with throwaway code, so no command repeats it. Not tried with the network.)

**The results on test weeks, in `results/runs.tsv`, are older.** They belong to the factory before carts carried
the bikes. There the genetic algorithm scored 91.9 and the expert rule 90.3; the network did not take part.
The first 60 lines are older still, from before the room between the steps was limited. Don't compare any of them
with the table above.

**A slider makes the network save paint**, `run --rule network --save-paint 0..1`. At 0 it plays for the points only, as in
the table above. On 300 other development weeks:

| Slider | Colour changes a week | On time | Score | Changes saved | Points lost |
|---|---|---|---|---|---|
| 0 | 392 | 91.6% | 93.4 | | |
| 0.5 | 351 | 91.0% | 93.1 | 41.2 ± 1.8 | 0.38 ± 0.11 |
| 1 | 322 | 89.9% | 92.3 | **70.3 ± 1.9** | 1.13 ± 0.13 |

The margins cover the luck of the weeks. For the luck of this second step: two more, on the same network with random seeds 2
and 3, saved 65 and 72 changes at 1, for 0.9 and 1.2 points. Seed 1 was chosen beforehand.

This is the second design. In the first one the slider pushed every possible job alike, and it saved only
7.7 ± 1.5 changes where at least 40 were asked for beforehand. Now it changes how much a needed colour change counts.
No command repeats the 7.7: the first design is no longer in the code.

```sh
uv run bikefactory tune             # tunes the expert rule again, in 2 minutes
uv run bikefactory train genetic    # evolves the genetic algorithm again, in about 10 minutes
uv run bikefactory train network    # the network learns again, from nothing, in about 20 minutes,
                                    # and then meets the two others on the weeks of the table
uv run bikefactory show training    # a page that shows how the published network learned, without training
uv run bikefactory train paint      # when that has ended: its second step, saving paint, in about 10 minutes
```

The same code and factory file give the same numbers. `bikefactory compare --pool tuning` compares the first five
on other development weeks; without `--pool tuning` it plays the test weeks and adds lines to `results/runs.tsv`.
`git restore results/runs.tsv` removes them.

## What the prototype showed

Before this code, a throwaway prototype asked whether a network can learn such a job at all. It can:
with training, its share of orders on time went from 56% and 68% (2 runs) to 94% and 95%. A genetic
algorithm did as well, 95%, without any network.

Don't compare these numbers with the table above: the prototype played single days, in a simpler
factory where any number of bikes could wait. Its expert rule had 88% of the orders on time; today's,
with little room, has 94% on single days (300 made-up ones that it was not tuned on). So the network now
has much harder opponents. It is ahead of them on the development weeks of the table above, and the test weeks still have
to confirm it. Details: [the prototype's notes](research_notes/prototype-large-factory/README.md).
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
