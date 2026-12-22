# digital-bike-factory

Digital twin of a tiny bike factory (4 machines, 3 workers, 8 orders/day). A genetic
algorithm learns 3 dispatch weights; we compare it honestly with simple rules and show
it in a demo. Portfolio project built in 10 steps. The spec is kb/01-objective-and-plan.md.

## How we work
- I make every architecture decision. For each step's decision, propose 2-3 options
  with pros/cons and your recommendation, then stop and wait for my choice.
- One step per session. The current step is the "Now" line in kb/05-progress.md.
  Don't start the next step or add features from later steps.
- Plan first. Write code only after I say "go".
- A proposal I haven't answered is still open, not declined.
- Keep each change small enough for me to read line by line.
- Don't edit kb/01 unless I ask.

## Keep the kb current (every session, no exceptions)
- When I choose something, write its entry in kb/04-decisions.md right away (format at
  the top of that file) and delete the answered question from kb/03-open-questions.md.
- Every decision has a Why. No Why, no entry: ask me for it.
- When a change lands (code, config, data, setup), update kb/05-progress.md: Now line,
  board, and the step's log entry. Factory numbers change only in data/factory.json.
- Accepted decisions are binding. Before changing an area, read its decisions:
  - Why still holds: follow it. If a task conflicts with it, stop and ask me.
  - Why no longer holds (facts changed, its "Revisit if" fired): stop and ask me.
  - Outdated (I replaced it with a newer decision, or what it governs is gone): delete
    the entry, remove its rule line here, change the code/kb that still follows it,
    and tell me what you deleted and changed.
- End your reply with one line: `kb: <files updated>` or `kb: nothing to record`.

## Where things are
- kb/01-objective-and-plan.md: objective, factory, the 10 steps and "done when".
  Read the current step's section before proposing anything.
- data/factory.json: factory numbers (machines, durations, worker speeds), the only source
  code loads (D-008). kb/02-factory-data.json: remaining plan data (GA settings, scenarios).
- kb/03-open-questions.md: undecided questions tagged by step. Check this step's.
- kb/04-decisions.md: accepted decisions with their Why.
- kb/05-progress.md: Now line, status board, step log. Read at session start.
- plan/backlog.json: full roadmap beyond kb/01 (epics M1-M5, stories, estimates). Edit
  it, then run `python3 plan/build.py` (validates, regenerates ROADMAP.md, backlog.js).
  How it relates to kb/01 is open (Q16). plan/dashboard.html picks stories and models.
- results/runs.tsv: experiment results, appended by code only (from Step 5).
- reports/: background research. Don't load unless I ask.

## Commands
<!-- Fill in after Step 0/1. Only list commands that actually work. Example:
- Setup: `uv sync`
- Tests: `uv run pytest -q`   one file: `uv run pytest tests/test_sim.py -q`
- Lint: `uv run ruff check .`
- Demo: `uv run streamlit run app.py`
-->
Run the tests before saying a step is done, and show me the result line.
Before a step with code is closed, run the `reviewer` agent and show me its findings.
Hooks already run: tests on stop (once tests/ exists), ruff format on edited .py files.

## Code rules
- Same input and same seed give the same result. No unseeded randomness.
- Factory numbers come from the data file, never hard-coded in logic.
<!-- One line per binding decision, with its D-number, e.g.
- Durations = base_minutes / worker_speed (D-00N). -->

## Gotchas
<!-- Add a line only when Claude makes the same mistake twice. -->

## Git
Don't commit unless I ask. One PR per story: `[DBF-N] <type>: <title>`, commits
`<type>: <summary> [DBF-N]`, type chore|feat|fix|style, merge commit (D-006).
At the end of a step: tag `step-N`.
No Claude trailer in commits: no `Co-Authored-By: Claude` or other attribution lines.
