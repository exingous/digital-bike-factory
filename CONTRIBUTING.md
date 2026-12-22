# Contributing

Thanks for looking. The project is built one story at a time; the backlog is in
[plan/ROADMAP.md](plan/ROADMAP.md) (source: `plan/backlog.json`).

## Setup

Requires Python 3.12+ and [uv](https://docs.astral.sh/uv/).

```bash
make setup               # install dependencies (uv sync)
make test                # run the tests
make check               # lint, type check and tests; run before opening a PR
```

## Workflow

- One story per pull request. Branch as `dbf-<N>-<slug>`.
- PR title: `[DBF-N] <type>: <title>`. Commits: `<type>: <summary> [DBF-N]`.
- Types: `chore`, `feat`, `fix`, `style`.
- Architecture choices are recorded in [kb/04-decisions.md](kb/04-decisions.md), each with a Why.
- Tests check what the product promises, and there are few of them: [kb/06-quality.md](kb/06-quality.md).
- Before a PR is ready: `make check` passes and the PR says how to see the change work.
- Factory numbers live in the data file, never hard-coded in logic.
- Same input and same seed must give the same result: no unseeded randomness.
