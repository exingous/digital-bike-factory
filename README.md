# A bike factory run by a neural network

[![CI](https://github.com/exingous/digital-bike-factory/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/exingous/digital-bike-factory/actions/workflows/ci.yml)

**[Open the factory](https://exingous.github.io/digital-bike-factory/)**: it runs in your browser, there is nothing to install.

[![The factory in 3D on a Wednesday afternoon. A neural network runs it, and its profit stands next to that of the expert rule](docs/website.jpg)](https://exingous.github.io/digital-bike-factory/)

30 machines, 40 workers in two shifts, about 1,000 bikes a week, with busy and quiet seasons. More than a thousand times a day somebody has to decide which
worker makes which bike on which machine, what to repair first and what to buy. Here a neural network decides. Nobody
showed it how: it started with random numbers and learned only by running the factory again and again.

## Does it work?

Yes. It earns **$4,333 a week more than the expert rule, about 13%.**

| Who runs the factory | Profit a week | Against the expert rule |
|---|---|---|
| **Neural networks**, average of 10 | **$37,021** | **+$4,333 ± 735** |
| Genetic algorithms, average of 10 | $36,006 | +$3,318 ± 992 |
| Expert rule from the literature, tuned for this factory | $32,688 | |
| Closest deadline first | $2,988 | |
| Oldest order first | -$1,618 | |

- **All 10 networks beat the expert rule.** Before they learned, they lost $146,260 a week.
- **The network and the genetic algorithm tie** in normal weeks: $1,015 ± 1,128 apart.
- **In hard weeks** the network ties with the expert rule and beats the genetic algorithm by $12,202 ± 10,378.
- **Where the money comes from:** nearly everything is on time, whichever of the three decides. The published network asks for
  fewer seasonal people and throws away half as much paint, because it changes colours less often.

The test was made to be hard to fool. How to judge was [written down before the training](kb/04-decisions.md). All played
the same 300 runs of three weeks, which nobody had seen, once. The published network is the middle one of the ten, not the best. The
margins are 95% and cover the luck of the weeks and of the trainings. [The whole report](results/final-comparison-factory-with-everything.md).

The factory, its orders and its prices are made up. The numbers compare ways to decide; they don't promise a profit to a real one.

## Try it

- **Let somebody else run it.** Choose the expert rule or the genetic algorithm in the title, and compare what they earn.
- **Watch it learn.** Go back to any generation, and it runs the same week at the same minute.
- **Ask why.** Click a machine at work: what made the network choose this job, and what the expert rule would have picked.
- **Break something.** Stop a machine, send somebody home or add rush orders, and see what it costs.
- **Create your own factory.** Place machines, say who can do what, load your past orders. Then let a network learn to run it,
  in your browser. Nothing leaves your device.
- **Open the mega factory:** robots, large machines and 1,250 bikes a day. No network has learned there yet, so the expert rule runs it.

| How it learned | Your own factory |
|---|---|
| ![The profit rises from a loss of $137,000 a week to $33,000 over 128 generations](docs/how-it-learned.jpg) | ![An empty hall with the first machines. The table says what is still missing](docs/create-my-factory.jpg) |

## How it works

1. **A simulator in Rust** plays three weeks in about a second: ten steps, little room between them, carts, paint colours,
   breakdowns, stock that takes days to arrive, people who only know some steps, seasons, and customers who stay away after
   late orders. The same code runs in the terminal and in the browser, with the same result to the cent.
2. **A neural network learns by reinforcement.** In each generation 120 slightly changed copies run the same weeks, and the network
   moves towards the changes that earned more. It gets no rules and no examples, only the profit.
3. **A genetic algorithm** learns how much each fact should count, with as much practice. It is the opponent to beat.
4. **An expert rule** from scheduling research (ATCS), adapted and tuned for the same profit, says what good looks like without learning.
5. **The website**, in TypeScript, React and Three.js, plays every week live. Nothing is a recording.

## Run it yourself

You need [uv](https://docs.astral.sh/uv/), [Rust](https://rustup.rs) (with rustup) and [Node](https://nodejs.org) 22.18 or later.

```sh
make setup
make demo           # the website, on your computer
uv run bikefactory run --week 3 --rule network --factory data/factory-with-everything.json      # three weeks, in the terminal
uv run bikefactory compare --weeks 50 --factory data/factory-with-everything.json               # six ways to decide, side by side
```

The same code, factory file and seed give the same numbers. More: [all commands](docs/commands.md), [the
files](docs/data-format.md), [the big training](docs/big-training.md).

## How it is built

This is also an experiment in building software with an AI pair, Claude Code, without losing control of the design.

- **Decisions are mine and written down**, each with its options and its *why*: [kb/04-decisions.md](kb/04-decisions.md).
- **One conversation leads.** It settles open choices with me, starts a worker agent for each story, and critiques every pull
  request before it is merged: [plan/README.md](plan/README.md).
- **Checks, not trust.** Every pull request says how to see the feature work and which test protects each promise, and breaks the
  code on purpose to prove it: [kb/06-quality.md](kb/06-quality.md).

```
rust/      every rule of the factory, the simulator and the methods that learn
src/       the bikefactory command, in Python: files, reports and trainings
web/       the website, in TypeScript and React
data/      the factories and the trained networks
results/   every comparison made on test weeks, with its commit; written by code only
tests/     what the product promises, as examples
kb/, plan/ decisions, progress and the work list
```

What comes next is in the [roadmap](plan/ROADMAP.md). How it got here: [earlier results](docs/earlier-results.md). Background
reading from the start of the project: [how real digital factories work](reports/digital-twin-industry.md), [learning and
scheduling](reports/ml-for-scheduling.md), [showing it on a page](reports/ui-and-showcase.md).
