# digital-bike-factory

[![CI](https://github.com/exingous/digital-bike-factory/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/exingous/digital-bike-factory/actions/workflows/ci.yml)

**Watch a neural network learn to run a busy bike factory, then break the factory and see how it copes.**

30 machines, 40 workers in two shifts, 200 orders a day. More than a thousand times a day, one
central brain must decide which worker does which bike on which machine. There are far too
many plans to test them all: 200 jobs on one machine can be ordered in about 10³⁷⁵ ways. So
a neural network learns to choose, first from a teacher, then by practice.

> **Status: early.** A prototype showed that the idea works; the real thing is being built.
> The code here loads, checks and prints the factory, makes up weeks of orders, plays them,
> with machines that break and mechanics to send, and reports what happened. Four rules can run it,
> from naive to expert, and one command compares them on the same weeks.
> Full plan: [plan/ROADMAP.md](plan/ROADMAP.md).

You need [uv](https://docs.astral.sh/uv/), [Rust](https://rustup.rs) (with rustup) and
[Node](https://nodejs.org). `make setup` says so if Rust or Node is missing.

```sh
make setup
uv run bikefactory show factory
uv run bikefactory show day data/days/sample-day.json --factory data/tiny-factory.json
uv run bikefactory run data/days/sample-day.json --factory data/tiny-factory.json
uv run bikefactory run data/days/sample-day.json --order O1   # one order, step by step
uv run bikefactory run --week 3 --rule expert                 # a made-up week of 1000 orders
uv run bikefactory compare --pool tuning --weeks 50           # four ways to choose, side by side
make rust-page    # the first piece of Rust, running in your browser
make bench        # how long a day and a week take to make up and to play
```

## The idea

1. **A simulated factory** plays a whole day in milliseconds, with paint colour changes,
   breakdowns that need a mechanic, rush orders and workers who each know only some steps.
2. **A genetic algorithm** learns how much each fact matters when choosing a job. It is the opponent to beat.
3. **A neural network learns from a teacher, then practises.** It tries different choices at the same
   moment, plays each one to the end of the day, and moves towards what worked.
4. **A web page** shows the factory running, why each choice was made, the network going
   from beginner to expert, and what happens when you break a machine.

## What the prototype showed

Share of orders on time, on 300 simulated days that no method trained on:

| Who chooses the next bike | On time |
|---|---|
| Closest deadline first | 39% |
| Expert rule from the literature, tuned | 88% |
| Neural network before training (2 runs) | 56%, 68% |
| **Neural network after training (2 runs)** | **94%, 95%** |
| Genetic algorithm (3 runs) | 95% |

The network beats the expert rule on 97% of the days. It is level with the genetic algorithm,
not clearly better; whether it can pass it is an open question. The factory and
its days are invented, and in this prototype each worker's next bike was chosen on its own; the
real version decides worker, bike and machine together. Details: [the prototype's notes](research_notes/prototype-large-factory/README.md).
Clickable sketch of the future page: download and open [docs/preview.html](docs/preview.html).

## Roadmap

| Stage | What exists at the end |
|---|---|
| **M1 The factory** | A fast, checked simulator, random days, a score, and strong opponents |
| **M2 The AI** | The teacher and the network, trained and judged over several seeds |
| **M3 The show** | The public page, the explanation, v1.0 |
| **M4 Live twin** | Optional, after v1.0: follow and steer an emulated real factory |
| **M5 The people** | After v1.0: workers with stats, shifts and breaks, assigned to a place and a time |
| **M6 The money** | After v1.0: everything the factory earns and spends, and whether it is profitable |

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
results/   every comparison made, with its commit; written by code only
tests/     what the product promises, as examples
kb/        objective, open questions, decisions, progress, quality rules
plan/      backlog.json (the work list), story.py, ROADMAP.md, dashboard.html, build.py
reports/   background research
docs/      data format, and a preview of the website
research_notes/  raw notes and the prototype
.claude/   hooks, the /work skill, the worker and reviewer agents
```
