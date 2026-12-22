# Progress

Now: coordinator run (D-006): finish E00 + E01 (Steps 0-1) with parallel story agents; Q16 still open

| Step | Title | Status | Decisions | Tag |
|---|---|---|---|---|
| 0 | Set up the project | in progress | D-001 … D-007, D-011 | |
| 1 | Describe the factory as data | in progress | D-008, D-009, D-010, D-012 | |
| 2 | Simulate one day with a simple rule | todo | | |
| 3 | Score and tests | todo | | |
| 4 | Pluggable decision rule | todo | | |
| 5 | Genetic algorithm | todo | | |
| 6 | Prove it, honestly | todo | | |
| 7 | What-if scenarios | todo | | |
| 8 | Visual demo | todo | | |
| 9 | README and publish | todo | | |

Status: todo | in progress | done. A step is done only when its "done when" in kb/01
is met and the check output is pasted in its log entry.

## Log (newest first)

<!-- Entry format
### Step N · YYYY-MM-DD
Done: <what now exists, 1-3 lines>
Check: `<command>` → <real result line, e.g. "5 passed">
Decisions: D-00N (Q#)
Open / next: <what the next session starts with>
Learned: <one thing that surprised me>
-->

### Step 0-1 · 2026-12-21 (coordinator run)
Done: D-006 (tickets DBF-N, one PR per story, conventional commits), D-007 MIT
(E00-S05). Merged PRs: DBF-5 (#1), DBF-2 (#2), DBF-101/102/103 (#3), DBF-6 (#4), DBF-3 (#6), DBF-104 (#5), DBF-106 (#7), DBF-4 (#8), DBF-105 (#9), DBF-107 (#11), DBF-108 (#12), DBF-104 (#14)
Check: `python3 plan/build.py` → built: 23 epics, 194 stories, 938 subtasks, 18,550,000 tokens
Decisions: D-006 … D-012 (Q1, Q4)
Open / next: the E00/E01 stories not listed above; Leo reviews D-007 … D-012.
Learned: (end of run)

### Step 0 · 2026-12-21 (language)
Done: D-005: Python 3.12+ with uv, ruff, mypy, pytest; Rust kept as an option for
E19-S05 (web check: big DES speed-ups and a WASM browser demo are real, but there is no
evidence they pay off at ~100 events/day). Q15 gone; new Q17 (keep the engine pure so a
Rust port stays cheap) linked to E02-S01. E00-S01 done; E19-S05 option C updated.
CLAUDE.md: no Claude trailer in commits; first commit rewritten without it (force push).
Check: `python3 plan/build.py` → built: 23 epics, 194 stories, 938 subtasks, 18,550,000 tokens
Decisions: D-005 (Q15)
Open / next: Q16 (roadmap vs kb/01, E22-S02), then E00-S02 scaffold (pyproject, smoke test).
Learned: PyO3 call overhead is tens of ns; what costs is crossing the boundary often,
so a future Rust core must take a whole day per call.

### Step 0 · 2026-12-21 (cont.)
Done: research swarm → reports/digital-twin-industry.md, ml-for-scheduling.md,
ui-and-showcase.md. Full roadmap plan/backlog.json (23 epics, 194 stories, 938 subtasks,
45 decision stories covering Q1-Q15), plan/build.py (validator + ROADMAP.md),
plan/dashboard.html (pick stories, model, token budget, session prompts). Renamed to
digital-bike-factory and published public on GitHub (stories E00-S07, E22-S01 done).
Check: `python3 plan/build.py` → built: 23 epics, 194 stories, 938 subtasks, 18,550,000 tokens
Decisions: D-003, D-004
Open / next: still Q15 (language, story E00-S01); then Q16 (roadmap vs kb/01, E22-S02).
The "GitHub Actions on first push" trigger fired: it is story E00-S08, after Q15.
Learned: at 8 orders/day a good rule (EDD/ATC) is likely near-optimal; the plan treats
CP-SAT's optimality gap as the honest yardstick and RL as a study, not a promised win.

### Step 0 · 2026-12-20
Done: knowledge system set up: CLAUDE.md, kb/04-decisions.md, kb/05-progress.md,
.claude/ hooks (tests + kb check on stop, ruff format on edit), /end-step skill,
reviewer agent (wired into /end-step and CLAUDE.md: runs before any step with code
closes), README title, .gitignore.
Check: stop_check.py run on a scratch repo → reminder fires once per session, failing
test blocks, passing test and kb-updated cases stay silent.
Decisions: D-001, D-002
Open / next: choose the language and tooling (Q15), then fill the Commands section of CLAUDE.md.
Learned: context files mainly cut cost; they only change results when they hold facts
the model can't infer, like our decisions.

## Add when the trigger appears
- .claude/rules/demo.md with `paths:`: the Streamlit app gets its own conventions (Step 8).
- kb/references/<lib>-llms.txt: Claude keeps getting a library API wrong.
- kb/steps.json with a `passes` flag: Claude marks steps done too early.
- docs/how-it-works.md + optimizer card (purpose, assumptions, limits): Step 9.
- results/runs.tsv (one row per run, written by code): Step 5. Columns:
  date commit run_id policy seed train_days test_days population elite generations
  mutation scenario train_score test_score_mean test_score_std on_time_rate wall_s status note
