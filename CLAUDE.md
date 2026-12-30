# digital-bike-factory

Watch a neural network learn to run a simulated bike factory (30 machines, 40 workers in 2
shifts, 220 orders/day), then break the factory and see how it copes. It starts from nothing
and learns by reinforcement, to make the most profit (D-046); a genetic algorithm is the opponent to beat.
Portfolio project for recruiters: one great page, easy to understand, honest numbers. Small
beats big (D-019). What v1.0 must be, in Leo's words: D-042.

## How we work
- Work goes through `/work`: it says what could be worked on, we talk if needed, a worker
  agent builds the story, the lead critiques the PR and merges it (D-013).
- I make every architecture decision. Propose 2-3 options with a concrete consequence of
  each and your recommendation, then wait for my choice. A proposal I haven't answered is
  still open, not declined.
- One story per PR, small enough for me to read line by line. No features from later stories.
- Say what works, what you checked and what you doubt. A claim needs a run behind it.
- Don't edit kb/01 unless I ask.
- Plain words everywhere a visitor or I will read: say "expert rule", then ATCS if needed.

## Keep the kb current
- When I choose something, write its entry in kb/04-decisions.md right away (format at
  the top of that file) and delete the answered question from kb/03-open-questions.md.
- Every decision has a Why. No Why, no entry: ask me for it.
- When a story lands: `python3 plan/story.py done …` and the Now line of kb/05.
  Factory numbers change only in data/factory.json.
- Accepted decisions are binding. Before changing an area, read its decisions:
  - Why still holds: follow it. If a task conflicts with it, stop and ask me.
  - Why no longer holds (facts changed, its "Revisit if" fired): stop and ask me.
  - Outdated (I replaced it with a newer decision, or what it governs is gone): delete
    the entry, remove its rule line here, change the code/kb that still follows it,
    and tell me what you deleted and changed.
- End your reply with one line: `kb: <files updated>` or `kb: nothing to record`.

## Where things are
- kb/01-objective-and-plan.md: the objective and the factory, in plain words.
- plan/backlog.json: the work list (don't read it whole). Use
  `python3 plan/story.py ready` and `show <id>`; after editing, `python3 plan/build.py`.
- kb/03-open-questions.md: undecided questions. kb/04-decisions.md: decisions and Why.
- kb/05-progress.md: where we are now and what we learned. Read at session start.
- kb/06-quality.md: how we test and review. Read before writing tests or judging a PR.
- data/factory.json: factory numbers, the only source code loads (D-008): the large
  factory. data/tiny-factory.json is the small one for checks by hand.
- docs/preview.html: clickable sketch of the website, from prototype data.
- research_notes/prototype-large-factory/: throwaway code and results behind D-017/D-018.
  Take ideas and numbers from it, not code.
- results/runs.tsv: experiment results, appended by code only (from E03-S06).
- Languages: Rust for every rule of the business, the simulator and the methods (D-068); Python for
  files, commands and reports; TypeScript for what one sees. Write no rules there. Only the search for
  the expert rule's settings (tuning.py) is still in Python.
  Leo is new to Rust: keep it plain and explain it in the PR.
- reports/: background research for the first plan; its E## numbers are the old epics.
  Don't load unless I ask.

## Commands
- Setup: `make setup` (installs the Rust tools, then `uv sync`; needs uv, rustup and Node)
- Test: `make test` (the rules of the factory, in Rust and Python). `make test-all` also plays the long
  tests: training, and the website against Python. CI plays those only for a tag `v*` (D-016).
- See the Rust code in a browser: `make rust-page`
- Check (lint, typecheck, test; non-zero exit on any failure): `make check`
Run `make check` before saying something is done, and show me the result line.
Hooks already run: tests on stop (after a Python or Rust change), ruff format on edited .py files.

## Code rules
- Same input and same seed give the same result. No unseeded randomness.
- Training never touches the test days, and settings are never tuned on them.
- An AI result is reported over several seeds, with its margin of error. A tie is a tie.
- Factory numbers come from the data file, never hard-coded in logic.
- Tests check what the product promises, not how it is written. Few and clear (D-014).

## Git
Commit and open PRs only for work I asked for. One PR per story: `[DBF-N] <type>: <title>`, commits
`<type>: <summary> [DBF-N]`, type chore|feat|fix|style, merge commit (D-013).
N = epic × 100 + story: E02-S05 is DBF-205.
When a stage (M1, M2, M3) is complete: tag `v0.1`, `v0.2`, `v1.0`.
No Claude trailer in commits: no `Co-Authored-By: Claude` or other attribution lines.
