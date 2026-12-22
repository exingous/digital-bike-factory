# Contributing

Thanks for looking. The project is built one story at a time; the backlog is in
[plan/ROADMAP.md](plan/ROADMAP.md) (source: `plan/backlog.json`).

## Setup

Requires Python 3.12+, [uv](https://docs.astral.sh/uv/), Rust through
[rustup](https://rustup.rs) and [Node](https://nodejs.org), which runs the browser version
of the Rust code in the tests.

```bash
make setup               # install the Rust tools and the dependencies
make test                # run the tests
make check               # lint, type check and tests; run before opening a PR
make rust-page           # open a test page that runs the Rust code in the browser
```

After an edit to a `.rs` file, `uv run ...` and `make test` rebuild the Rust code by themselves.
For the page, run `make rust-page` again.

## Workflow

- One story per pull request. Branch as `dbf-<N>-<slug>`.
- PR title: `[DBF-N] <type>: <title>`. Commits: `<type>: <summary> [DBF-N]`.
- Types: `chore`, `feat`, `fix`, `style`.
- Architecture choices are recorded in [kb/04-decisions.md](kb/04-decisions.md), each with a Why.
- Tests check what the product promises, and there are few of them: [kb/06-quality.md](kb/06-quality.md).
- Before a PR is ready: `make check` passes and the PR says how to see the change work.
- Factory numbers live in the data file, never hard-coded in logic.
- Same input and same seed must give the same result: no unseeded randomness.
