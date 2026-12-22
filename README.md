# digital-bike-factory

[![CI](https://github.com/exingous/digital-bike-factory/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/exingous/digital-bike-factory/actions/workflows/ci.yml)

A digital twin of a tiny bike factory. A simulation reproduces the shop floor, a genetic
algorithm learns how to dispatch work so orders finish on time, and every claim is
checked against simple rules and the provable optimum on days the AI never saw.

> **Status: early.** The factory and a day of orders load from validated files and print
> from the command line. The simulation is next. Full plan: [plan/ROADMAP.md](plan/ROADMAP.md).

```sh
make setup
uv run bikefactory show factory
uv run bikefactory show day data/days/sample-day.json
```

## The factory

Small on purpose, so every result can be checked by hand.

| | |
|---|---|
| Process | Cut → Weld → Paint → Assemble, one machine per step |
| Workers | Ana, Ben, Chloé: 2 skills each, with different speeds; fewer workers than machines |
| Products | City and Kids bikes |
| Demand | 8 orders a day, 1 or 2 bikes each, each with a deadline |
| Decision | Whenever a machine and a worker are free, which order goes next? |

Data: [data/factory.json](data/factory.json), explained in [docs/data-format.md](docs/data-format.md).

## Roadmap

Each phase ends with something that runs and is tested.

| Phase | What exists at the end |
|---|---|
| **M1 Core twin** | Deterministic event simulation, KPIs, dispatch rules (FIFO, EDD, SPT, CR, ATC), a genetic algorithm, honest held-out evaluation with confidence intervals, what-if scenarios (breakdown, sick worker, rush order), a first demo, v0.1 |
| **M2 Pro app** | Typed HTTP API with live optimizer progress, and a professional web UI: interactive Gantt, KPI overview, scenario builder, compare view, light/dark, keyboard and a11y tested |
| **M3 ML lab** | CP-SAT optimal schedules and the optimality gap of every policy, an RL dispatcher (expected to tie, reported honestly), NSGA-II and genetic programming, "why this order?" explanations, a KPI surrogate, predictive maintenance |
| **M4 Live twin** | A shop-floor emulator streaming events, state sync, plan-vs-actual divergence, event-driven rescheduling sent back to the floor (closing the loop), animated 2D floor view |
| **M5 Showcase** | Bigger factories, performance budget in CI, one-command Docker, hosted demo, docs site, v1.0 |

Open decisions (such as the time model and the scoring rule) are listed
with their options in the roadmap. Each one waits for my choice.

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

- [How real digital factories work](reports/digital-twin-industry.md): BMW iFACTORY and
  its Virtual Factory, Siemens, standards (ISO 23247, OPC UA, ISA-95), and what separates a
  twin from a simulation.
- [ML and OR for scheduling](reports/ml-for-scheduling.md): dispatch rules, GA, GP, RL,
  CP-SAT, surrogates, predictive maintenance, and an honest evaluation protocol.
- [UI and showcase](reports/ui-and-showcase.md): screen-by-screen UI proposal, stack
  options, design system and repo checklist.

## Repository layout

```
src/       the bikefactory package
data/      the factory and sample days
tests/     what the product promises, as examples
kb/        objective, open questions, decisions, progress, quality rules
plan/      backlog.json (the work list), story.py, ROADMAP.md, dashboard.html, build.py
reports/   background research
research_notes/  raw notes behind reports/
.claude/   hooks, the /work skill, the worker and reviewer agents
```
