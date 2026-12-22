window.BACKLOG = {
 "meta": {
  "project": "digital-bike-factory",
  "tagline": "A digital twin of a tiny bike factory where a genetic algorithm learns to dispatch work.",
  "models": [
   {
    "key": "haiku",
    "id": "claude-haiku-5-5",
    "label": "Haiku 5.5"
   },
   {
    "key": "sonnet",
    "id": "claude-sonnet-5-5",
    "label": "Sonnet 5.5"
   },
   {
    "key": "opus",
    "id": "claude-opus-5-6",
    "label": "Opus 5.6"
   },
   {
    "key": "fable",
    "id": "claude-fable-5-2",
    "label": "Fable 5.2"
   }
  ],
  "phases": [
   {
    "id": "M1",
    "title": "Core twin",
    "description": "kb/01 Steps 0-9: CLI-first twin, GA, honest evaluation, minimal demo, README v1."
   },
   {
    "id": "M2",
    "title": "Pro app",
    "description": "API service and a professional web UI: Gantt, KPIs, scenario builder, comparisons."
   },
   {
    "id": "M3",
    "title": "ML lab",
    "description": "Stronger optimizers and learning: OR baseline, RL, GP, surrogates, predictive maintenance."
   },
   {
    "id": "M4",
    "title": "Live twin",
    "description": "Streaming shop-floor emulator, state sync, event-driven rescheduling, floor view."
   },
   {
    "id": "M5",
    "title": "Showcase",
    "description": "Scale-up, performance, deploy, docs site, polish and the v1.0 release."
   }
  ],
  "version": "2026-12-21",
  "source": "Written by a swarm of Claude Code agents from reports/ (industry, ML, UI research); Leo decides every decision story."
 },
 "epics": [
  {
   "id": "E00",
   "phase": "M1",
   "title": "Project foundations",
   "goal": "A public, renamed digital-bike-factory repo with a chosen toolchain, a package skeleton, lint/type/test gates, a task runner, repo hygiene files and green CI on every push.",
   "showcase_value": "A reviewer sees in the first minute that the project is engineered like production code: one-command setup, enforced quality gates and green CI badges.",
   "kb_refs": [
    "kb/01 Step 0",
    "kb/03 Q15",
    "kb/05 Step 0"
   ],
   "stories": [
    {
     "id": "E00-S01",
     "title": "Decide the language and toolchain",
     "type": "decision",
     "user_story": "As Leo, I want the language, package manager, type checker and test stack chosen once, so that every later session builds on the same tools.",
     "description": "Decided in D-005 (option A, 2026-12-21). The existing hooks already assume uv, pytest and ruff if pyproject.toml exists (.claude/hooks/stop_check.py, format_py.py), so option A fits them with no hook change. The web UI stack is decided later in E11 and does not have to be settled here.",
     "acceptance_criteria": [
      "2-3 options are presented with pros, cons and a recommendation, and the session stops for Leo's choice",
      "Leo's choice is written in kb/04-decisions.md with Context, Options, Decision, Why and Revisit if",
      "Q15 is deleted from kb/03-open-questions.md and the D-entry says 'Resolves: Q15'",
      "The decision names the Python version floor, package manager, linter/formatter, type checker and test runner explicitly"
     ],
     "subtasks": [
      {
       "id": "E00-S01-T01",
       "title": "Re-read the Step 0 context",
       "detail": "Read kb/01 Step 0, Q15 in kb/03 and the two hooks to list what they already expect from the toolchain."
      },
      {
       "id": "E00-S01-T02",
       "title": "Compare the stacks on this project's needs",
       "detail": "Score each option on GA/ML libraries (numpy, OR-Tools, Gymnasium), demo speed (Step 8), web sharing (M2) and hook compatibility."
      },
      {
       "id": "E00-S01-T03",
       "title": "Stop and wait for Leo",
       "detail": "Present the options in chat and write nothing else until Leo picks one and gives a Why."
      },
      {
       "id": "E00-S01-T04",
       "title": "Record the decision",
       "detail": "Write the D-entry in kb/04 (format at the top of that file) and update kb/03 and kb/05."
      }
     ],
     "decision": {
      "question": "Which language and toolchain does the twin use?",
      "options": [
       {
        "label": "A) Python 3.12+ with uv, ruff, mypy, pytest (Streamlit or a web UI later)",
        "pros": "Best ecosystem for GA, OR-Tools, Gymnasium and LightGBM; hooks already support uv + ruff + pytest; fastest path to the Step 8 demo.",
        "cons": "Browser sharing needs a backend or Pyodide later; the M2 web UI will be a second language."
       },
       {
        "label": "B) TypeScript end to end (Node, vitest, a React demo)",
        "pros": "One language from engine to UI; a static demo runs fully in the browser on GitHub Pages.",
        "cons": "Weak ML/OR ecosystem (no OR-Tools CP-SAT, no SB3); hooks must be rewritten; contradicts the AI-first emphasis of kb/01."
       },
       {
        "label": "C) Python 3.12+ core now, TypeScript only for the M2 web UI (decided in E11)",
        "pros": "Same as A for M1 while keeping the pro-UI path explicit; the API boundary (E10) separates the two cleanly.",
        "cons": "Two toolchains in CI from M2 on; risk of duplicating types unless an OpenAPI client is generated."
       }
      ],
      "recommendation": "A for M1 (equivalently C over the whole roadmap), because the ML/OR libraries the later epics need only exist in Python and the hooks already expect it; the UI language stays open for E11.",
      "blocks": [
       "E00-S02",
       "E00-S03"
      ]
     },
     "resolves": [
      "Q15"
     ],
     "depends_on": [],
     "priority": "must",
     "size": "S",
     "estimate": {
      "tokens": 40000,
      "model": "opus",
      "why": "architecture decision that shapes every later story",
      "effort": "high"
     },
     "tags": [
      "infra"
     ],
     "check": "kb/04 has the toolchain D-entry with a Why and Q15 is gone from kb/03",
     "status": "done"
    },
    {
     "id": "E00-S02",
     "title": "Scaffold the package and a smoke test",
     "type": "chore",
     "user_story": "As a developer, I want an installable package with one passing test, so that every later story adds code into a known layout.",
     "description": "Create pyproject.toml, a src layout (e.g. src/bikefactory/ with __init__.py and a __version__), tests/test_smoke.py and a lockfile with the tools chosen in E00-S01. Once tests/ exists the Stop hook starts running pytest automatically, so the smoke test must pass. No factory logic yet.",
     "acceptance_criteria": [
      "`uv sync` (or the chosen equivalent) creates the environment from the lockfile on a clean clone",
      "`pytest -q` prints `1 passed` and the Stop hook stays silent on a clean stop",
      "`python -c 'import bikefactory; print(bikefactory.__version__)'` prints 0.0.1 or similar",
      "No file outside pyproject.toml, src/, tests/ and the lockfile is added"
     ],
     "subtasks": [
      {
       "id": "E00-S02-T01",
       "title": "Write pyproject.toml",
       "detail": "Declare the project name digital-bike-factory, Python floor and dev dependency group from the E00-S01 decision."
      },
      {
       "id": "E00-S02-T02",
       "title": "Create the src layout",
       "detail": "Add src/bikefactory/__init__.py with __version__ and an empty py.typed marker."
      },
      {
       "id": "E00-S02-T03",
       "title": "Add the smoke test",
       "detail": "tests/test_smoke.py imports the package and asserts the version string is non-empty."
      },
      {
       "id": "E00-S02-T04",
       "title": "Lock dependencies",
       "detail": "Generate the lockfile and confirm a fresh `uv sync` works from it."
      },
      {
       "id": "E00-S02-T05",
       "title": "Check the hooks",
       "detail": "Edit a .py file to confirm format_py.py formats it and stop_check.py runs pytest."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E00-S01"
     ],
     "priority": "must",
     "size": "S",
     "estimate": {
      "tokens": 40000,
      "model": "haiku",
      "why": "mechanical boilerplate once the toolchain is chosen",
      "effort": "low"
     },
     "tags": [
      "infra"
     ],
     "check": "`uv run pytest -q` prints `1 passed` on a clean clone",
     "status": "done",
     "result": {
      "prs": [
       2
      ],
      "model": "haiku",
      "tokens": 46889
     }
    },
    {
     "id": "E00-S03",
     "title": "Add lint, format, type-check and pre-commit gates",
     "type": "chore",
     "user_story": "As a developer, I want style and type errors caught before commit, so that review time goes to logic, not formatting.",
     "description": "Configure ruff (lint + format rule set) and the type checker from E00-S01 in pyproject.toml, with strict settings on src/ and looser on tests/. Add .pre-commit-config.yaml running ruff, the type checker, end-of-file and large-file checks, and a JSON validity check for kb/ and data files.",
     "acceptance_criteria": [
      "`ruff check .` and `ruff format --check .` pass on the repo",
      "The type checker passes on src/ in strict mode",
      "`pre-commit run --all-files` passes, and a deliberately unformatted file makes it fail",
      "A malformed JSON file in kb/ makes the pre-commit check fail"
     ],
     "subtasks": [
      {
       "id": "E00-S03-T01",
       "title": "Configure ruff",
       "detail": "Pick a rule set (E, F, I, B, UP, SIM at minimum) and line length in pyproject.toml."
      },
      {
       "id": "E00-S03-T02",
       "title": "Configure the type checker",
       "detail": "Strict on src/bikefactory, relaxed on tests/, no implicit Any in public functions."
      },
      {
       "id": "E00-S03-T03",
       "title": "Write .pre-commit-config.yaml",
       "detail": "Hooks: ruff, ruff-format, type checker, check-json, end-of-file-fixer, check-added-large-files."
      },
      {
       "id": "E00-S03-T04",
       "title": "Prove each gate fails",
       "detail": "Introduce one bad file per gate, show the failure output, then revert."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E00-S02"
     ],
     "priority": "must",
     "size": "S",
     "estimate": {
      "tokens": 40000,
      "model": "haiku",
      "why": "configuration with well-known tools",
      "effort": "low"
     },
     "tags": [
      "infra"
     ],
     "check": "`pre-commit run --all-files` prints all hooks Passed",
     "status": "done",
     "result": {
      "prs": [
       6
      ],
      "model": "haiku",
      "tokens": 55022
     }
    },
    {
     "id": "E00-S04",
     "title": "Add a task runner and fill the CLAUDE.md Commands section",
     "type": "chore",
     "user_story": "As Leo, I want one short command per routine task, so that I and every Claude session run tests, lint and the demo the same way.",
     "description": "Add a Makefile or justfile (ask Leo which; a one-line choice recorded in kb/04) with setup, test, lint, typecheck, check (all gates), and placeholders that fail loudly for demo, bench and docs until their epics exist. Fill the empty Commands section of CLAUDE.md with the exact commands, since /end-step and the reviewer read the test command from there.",
     "acceptance_criteria": [
      "`make check` (or `just check`) runs lint, type check and tests and exits non-zero if any fails",
      "CLAUDE.md Commands section lists setup, test and check with the exact command lines",
      "CLAUDE.md stays under ~60 lines",
      "Running a not-yet-implemented target prints which epic adds it and exits 1"
     ],
     "subtasks": [
      {
       "id": "E00-S04-T01",
       "title": "Ask Make vs just",
       "detail": "Give a two-line pros/cons, wait for Leo, record a one-line D-entry with a Why."
      },
      {
       "id": "E00-S04-T02",
       "title": "Write the task file",
       "detail": "Targets: setup, test, lint, format, typecheck, check, plus stub demo/bench/docs."
      },
      {
       "id": "E00-S04-T03",
       "title": "Update CLAUDE.md Commands",
       "detail": "Replace the empty section with the real commands; keep the existing sentences about tests and reviewer."
      },
      {
       "id": "E00-S04-T04",
       "title": "Point the Stop hook at it if useful",
       "detail": "Only if Leo agrees: let stop_check.py call the test target instead of raw pytest."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E00-S03"
     ],
     "priority": "must",
     "size": "S",
     "estimate": {
      "tokens": 40000,
      "model": "haiku",
      "why": "small config plus a doc edit",
      "effort": "low"
     },
     "tags": [
      "infra",
      "docs"
     ],
     "check": "`make check` passes and CLAUDE.md shows the commands",
     "status": "done",
     "result": {
      "prs": [
       8
      ],
      "model": "haiku",
      "tokens": 58478
     }
    },
    {
     "id": "E00-S05",
     "title": "Decide the license",
     "type": "decision",
     "user_story": "As Leo, I want a license chosen deliberately, so that visitors know how they may reuse the code and my portfolio is legally clear.",
     "description": "A public repo without a LICENSE is 'all rights reserved' by default. The choice also matters for later dependencies (e.g. a GPL Gantt library in E11) and for anyone forking the demo.",
     "acceptance_criteria": [
      "2-3 options are presented with pros, cons and a recommendation, and the session stops for Leo's choice",
      "Leo's choice is written in kb/04-decisions.md with Context, Options, Decision, Why and Revisit if",
      "kb/05-progress.md lists the new D-number on the current step's board row",
      "The chosen LICENSE file text and year/owner line are ready to add in E00-S06"
     ],
     "subtasks": [
      {
       "id": "E00-S05-T01",
       "title": "Check dependency constraints",
       "detail": "List planned dependencies with copyleft licenses (Gantt libraries in reports/ui-and-showcase.md) and how each option interacts."
      },
      {
       "id": "E00-S05-T02",
       "title": "Stop and wait for Leo",
       "detail": "Present the options in chat and write nothing else until Leo picks one and gives a Why."
      },
      {
       "id": "E00-S05-T03",
       "title": "Record the decision",
       "detail": "Write the D-entry in kb/04 (format at the top of that file) and update kb/03 and kb/05."
      }
     ],
     "decision": {
      "question": "Which license does the public repo use?",
      "options": [
       {
        "label": "A) MIT",
        "pros": "Shortest, most familiar to recruiters, compatible with almost every dependency.",
        "cons": "No patent grant; anyone can close-source a fork."
       },
       {
        "label": "B) Apache-2.0",
        "pros": "Explicit patent grant and contribution terms; common in ML/OR projects (OR-Tools uses it).",
        "cons": "Longer; requires NOTICE handling; incompatible with GPLv2-only code."
       },
       {
        "label": "C) GPL-3.0",
        "pros": "Forks must stay open; allows using GPL Gantt libraries freely.",
        "cons": "Deters reuse by companies; less common for portfolio pieces."
       }
      ],
      "recommendation": "A, because a portfolio repo benefits from maximum reuse and the shortest terms; choose B if patent wording matters to Leo.",
      "blocks": [
       "E00-S06"
      ]
     },
     "resolves": [],
     "depends_on": [],
     "priority": "must",
     "size": "S",
     "estimate": {
      "tokens": 40000,
      "model": "opus",
      "why": "decision story with legal trade-offs",
      "effort": "high"
     },
     "tags": [
      "infra",
      "docs"
     ],
     "check": "kb/04 has the license D-entry with a Why",
     "status": "done",
     "result": {
      "prs": [
       1
      ]
     }
    },
    {
     "id": "E00-S06",
     "title": "Add repo hygiene files and templates",
     "type": "docs",
     "user_story": "As a visitor or contributor, I want the standard community files, so that I know how to report a bug, propose a change and disclose a security issue.",
     "description": "Add LICENSE (per E00-S05), CONTRIBUTING.md (setup, the one-story-per-session workflow, commit format `Step N: ...`), CODE_OF_CONDUCT.md, SECURITY.md, .github/ISSUE_TEMPLATE forms (bug, feature, question), a PR template with a checklist (tests, kb updated, decisions recorded) and .editorconfig. CODEOWNERS is optional; ask Leo.",
     "acceptance_criteria": [
      "LICENSE matches the E00-S05 decision and GitHub's license detector recognises it",
      "Issue forms are valid YAML and render as forms on GitHub",
      "The PR template checklist includes 'kb/04 and kb/05 updated' and 'tests pass'",
      "CONTRIBUTING.md explains how to set up and run `make check` in under 10 lines"
     ],
     "subtasks": [
      {
       "id": "E00-S06-T01",
       "title": "Add LICENSE",
       "detail": "Use the canonical text of the chosen license with year 2026 and Leo's name."
      },
      {
       "id": "E00-S06-T02",
       "title": "Write CONTRIBUTING.md",
       "detail": "Setup, check command, branch/commit conventions, and a link to plan/ for the backlog."
      },
      {
       "id": "E00-S06-T03",
       "title": "Add SECURITY.md and CODE_OF_CONDUCT.md",
       "detail": "Short policy: report privately via GitHub security advisories; Contributor Covenant 2.1."
      },
      {
       "id": "E00-S06-T04",
       "title": "Add issue forms and PR template",
       "detail": ".github/ISSUE_TEMPLATE/{bug,feature,question}.yml and .github/pull_request_template.md."
      },
      {
       "id": "E00-S06-T05",
       "title": "Add .editorconfig",
       "detail": "UTF-8, LF, 4-space Python, 2-space YAML/JSON, final newline."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E00-S05"
     ],
     "priority": "should",
     "size": "S",
     "estimate": {
      "tokens": 40000,
      "model": "haiku",
      "why": "standard documents and templates",
      "effort": "low"
     },
     "tags": [
      "docs",
      "infra"
     ],
     "check": "files exist, YAML parses (`python -c 'import yaml,glob;[yaml.safe_load(open(f)) for f in glob.glob(\".github/**/*.yml\",recursive=True)]'`)",
     "status": "done",
     "result": {
      "prs": [
       4
      ],
      "model": "haiku",
      "tokens": 50479
     }
    },
    {
     "id": "E00-S07",
     "title": "Rename to digital-bike-factory and publish the public repo",
     "type": "chore",
     "user_story": "As Leo, I want the project under its final name on a public GitHub repo, so that the showcase link is stable from day one.",
     "description": "Replace twin-bike-factory with digital-bike-factory in CLAUDE.md, README, kb and plan files (not in reports/), then create the public repo with gh, push main with the existing tags, and set description and topics (digital-twin, scheduling, genetic-algorithm, simulation, python). Commits only happen when Leo asks, so the session prepares the commands and runs them on his go.",
     "acceptance_criteria": [
      "`grep -r twin-bike-factory` finds no hit outside reports/, research_notes/ and git history",
      "`gh repo view` shows the repo as public with description and at least 5 topics",
      "The pushed main contains CLAUDE.md, kb/, plan/ and .claude/ but no .claude/settings.local.json or secrets",
      "README title and one-line pitch use the new name"
     ],
     "subtasks": [
      {
       "id": "E00-S07-T01",
       "title": "Rename references",
       "detail": "Search and replace the old name in tracked files, listing each change for Leo to read."
      },
      {
       "id": "E00-S07-T02",
       "title": "Audit what will be public",
       "detail": "List files that would be pushed and flag anything personal or secret before the first push."
      },
      {
       "id": "E00-S07-T03",
       "title": "Create the GitHub repo",
       "detail": "Prepare `gh repo create digital-bike-factory --public --source . --push` and run it only after Leo says go."
      },
      {
       "id": "E00-S07-T04",
       "title": "Set metadata",
       "detail": "Description, topics and homepage placeholder via `gh repo edit`."
      },
      {
       "id": "E00-S07-T05",
       "title": "Update kb/05",
       "detail": "Log the rename and repo URL in the Step 0 entry."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E00-S02"
     ],
     "priority": "must",
     "size": "S",
     "estimate": {
      "tokens": 40000,
      "model": "sonnet",
      "why": "careful search-replace and a public-facing action",
      "effort": "medium"
     },
     "tags": [
      "infra",
      "ops"
     ],
     "check": "`gh repo view --json visibility,repositoryTopics` shows PUBLIC and the topics",
     "status": "done"
    },
    {
     "id": "E00-S08",
     "title": "Run the quality gates in GitHub Actions",
     "type": "chore",
     "user_story": "As a reviewer, I want every push and PR checked by CI, so that a green badge proves the code builds and the tests pass.",
     "description": "Add .github/workflows/ci.yml: uv-cached setup, ruff, type check, pytest with coverage on a matrix (Python 3.12/3.13, Linux only, D-016), plus a job that runs `python3 plan/build.py --check`. Add Dependabot for pip and GitHub Actions and the CI badge in README. This fires the 'GitHub Actions running the tests' trigger in kb/05.",
     "acceptance_criteria": [
      "A push to main runs the workflow and all jobs pass",
      "A PR with a failing test shows a red check",
      "README shows a CI status badge that links to the workflow",
      "The backlog validation job fails if plan/backlog.json is invalid",
      "kb/05 'Add when the trigger appears' line for GitHub Actions is moved into the step log"
     ],
     "subtasks": [
      {
       "id": "E00-S08-T01",
       "title": "Write ci.yml",
       "detail": "Jobs: lint, typecheck, test (matrix) with uv cache keyed on the lockfile."
      },
      {
       "id": "E00-S08-T02",
       "title": "Add coverage reporting",
       "detail": "pytest-cov with a term summary and an uploaded coverage.xml artifact; no paid service required."
      },
      {
       "id": "E00-S08-T03",
       "title": "Validate the backlog in CI",
       "detail": "Run `python3 plan/build.py --check` in a separate job."
      },
      {
       "id": "E00-S08-T04",
       "title": "Add Dependabot",
       "detail": ".github/dependabot.yml for pip (uv) and github-actions, weekly."
      },
      {
       "id": "E00-S08-T05",
       "title": "Add the badge and prove red",
       "detail": "Badge in README; push a throwaway failing test on a branch to show CI fails, then delete it."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E00-S04",
      "E00-S07"
     ],
     "priority": "must",
     "size": "M",
     "estimate": {
      "tokens": 100000,
      "model": "sonnet",
      "why": "workflow YAML needs a few debug iterations",
      "effort": "medium"
     },
     "tags": [
      "infra",
      "test"
     ],
     "check": "`gh run list --limit 1` shows the latest CI run as success",
     "status": "done",
     "result": {
      "prs": [
       15
      ],
      "model": "sonnet",
      "tokens": 66378
     }
    }
   ]
  },
  {
   "id": "E01",
   "phase": "M1",
   "title": "Factory as data",
   "goal": "Machines Cut/Weld/Paint/Assemble, workers Ana/Ben/Chloé, the City and Kids models and a day's 8 orders load from validated data files into typed objects, and the CLI prints them.",
   "showcase_value": "Shows data-driven design: every factory number lives in one validated file, so the factory can grow (E19) or be edited in the UI (E11) without touching logic.",
   "kb_refs": [
    "kb/01 Step 1",
    "kb/02-factory-data.json",
    "kb/03 Q1",
    "kb/03 Q4"
   ],
   "stories": [
    {
     "id": "E01-S01",
     "title": "Decide how the factory is represented and where its file lives",
     "type": "decision",
     "user_story": "As Leo, I want one representation for factory data, so that every module reads machines, workers and orders the same way.",
     "description": "kb/01 Step 1 asks to choose between classes, dicts and a JSON config. A second question rides along: kb/02-factory-data.json is a kb note; decide whether code loads it directly or a canonical data/factory.json (with kb/02 pointing to it), since CLAUDE.md says factory numbers come from the data file.",
     "acceptance_criteria": [
      "2-3 options are presented with pros, cons and a recommendation, and the session stops for Leo's choice",
      "Leo's choice is written in kb/04-decisions.md with Context, Options, Decision, Why and Revisit if",
      "kb/05-progress.md lists the new D-number on the current step's board row",
      "The decision states the canonical path of the factory file and what happens to kb/02"
     ],
     "subtasks": [
      {
       "id": "E01-S01-T01",
       "title": "Read Step 1 and kb/02",
       "detail": "List every field in kb/02 and which later epics read it (engine, GA, scenarios, UI editor)."
      },
      {
       "id": "E01-S01-T02",
       "title": "Sketch each option on the Weld step",
       "detail": "Show how 'City Weld 30 min, Ben 1.2' looks in each representation, 5 lines each."
      },
      {
       "id": "E01-S01-T03",
       "title": "Stop and wait for Leo",
       "detail": "Present the options in chat and write nothing else until Leo picks one and gives a Why."
      },
      {
       "id": "E01-S01-T04",
       "title": "Record the decision",
       "detail": "Write the D-entry in kb/04 (format at the top of that file) and update kb/03 and kb/05."
      }
     ],
     "decision": {
      "question": "How is the factory represented in code, and which file is canonical?",
      "options": [
       {
        "label": "A) JSON file + frozen dataclasses with a hand-written validator",
        "pros": "No dependency; immutable objects are hashable and safe to share across GA workers; full control of error messages.",
        "cons": "Validation code is written by hand; JSON Schema for the UI (E01-S08) must be written separately."
       },
       {
        "label": "B) JSON file + pydantic v2 models",
        "pros": "Validation and clear errors for free; JSON Schema export for the E11 factory editor and E10 API comes built in.",
        "cons": "Adds a dependency; model objects are slower to construct in hot loops unless converted to plain tuples for the engine."
       },
       {
        "label": "C) TOML/YAML file + plain dicts",
        "pros": "Most readable for humans; zero modelling code.",
        "cons": "No types, typos surface deep in the engine; every module re-validates; hurts type checking."
       }
      ],
      "recommendation": "B, because the API (E10) and factory editor (E11) need a schema anyway, and the engine can copy validated data into a compact internal form; keep data/factory.json canonical and make kb/02 point to it.",
      "blocks": [
       "E01-S04"
      ]
     },
     "resolves": [],
     "depends_on": [],
     "priority": "must",
     "size": "S",
     "estimate": {
      "tokens": 40000,
      "model": "opus",
      "why": "architecture decision used by every module",
      "effort": "high"
     },
     "tags": [
      "data"
     ],
     "check": "kb/04 has the representation D-entry with a Why",
     "status": "done",
     "result": {
      "prs": [
       3
      ]
     }
    },
    {
     "id": "E01-S02",
     "title": "Decide worker speed semantics",
     "type": "decision",
     "user_story": "As Leo, I want the meaning of a worker's speed fixed, so that every duration in the engine, tests and UI is computed one way.",
     "description": "kb/01 says 1.2 means 20% faster. Under duration = base / speed, Ana's Assemble 0.8 turns 35 min into 43.75 min (25% slower). The rounding rule also matters: integer minutes keep golden tests exact and work with either time model (Q14).",
     "acceptance_criteria": [
      "2-3 options are presented with pros, cons and a recommendation, and the session stops for Leo's choice",
      "Leo's choice is written in kb/04-decisions.md with Context, Options, Decision, Why and Revisit if",
      "Q1 is deleted from kb/03-open-questions.md and the D-entry says 'Resolves: Q1'",
      "The decision includes a worked table of effective durations for City and Kids for every worker-step pair in kb/02",
      "The expected value for the Step 3 'one bike alone' test is stated (speed-adjusted)"
     ],
     "subtasks": [
      {
       "id": "E01-S02-T01",
       "title": "Build the worked table",
       "detail": "Compute effective durations for all 6 worker-step pairs × 2 models under each option."
      },
      {
       "id": "E01-S02-T02",
       "title": "Check the 'one bike alone' test",
       "detail": "Show what a single City bike's end time would be under each option given the eligible workers."
      },
      {
       "id": "E01-S02-T03",
       "title": "Stop and wait for Leo",
       "detail": "Present the options in chat and write nothing else until Leo picks one and gives a Why."
      },
      {
       "id": "E01-S02-T04",
       "title": "Record the decision",
       "detail": "Write the D-entry in kb/04 (format at the top of that file) and update kb/03 and kb/05."
      }
     ],
     "decision": {
      "question": "How does a worker's speed change a step's duration, and are durations rounded?",
      "options": [
       {
        "label": "A) duration = base / speed, kept as a float",
        "pros": "Matches '1.2 = 20% faster' as throughput; exact; standard in scheduling literature.",
        "cons": "0.8 means 25% slower; fractional minutes (43.75) in logs and Gantt; float equality in tests needs care."
       },
       {
        "label": "B) duration = ceil(base / speed) in whole minutes",
        "pros": "Same meaning as A; integer times make event logs, golden runs and a minute-tick model all exact.",
        "cons": "Rounding bias (Ana Cut 20/1.2 = 16.67 → 17); rounding rule must be documented."
       },
       {
        "label": "C) duration = base × (2 − speed)",
        "pros": "0.8 is exactly 20% slower and 1.2 exactly 20% faster.",
        "cons": "Breaks for speed ≥ 2; non-standard; surprising to readers."
       }
      ],
      "recommendation": "B, because integer minutes keep every later test exact under either time model, while keeping the standard base/speed meaning.",
      "blocks": [
       "E01-S06",
       "E03-S04"
      ]
     },
     "resolves": [
      "Q1"
     ],
     "depends_on": [],
     "priority": "must",
     "size": "S",
     "estimate": {
      "tokens": 40000,
      "model": "opus",
      "why": "decision story that every duration depends on",
      "effort": "high"
     },
     "tags": [
      "sim",
      "data"
     ],
     "check": "kb/04 has the speed D-entry and Q1 is gone from kb/03",
     "status": "done",
     "result": {
      "prs": [
       3,
       13
      ]
     }
    },
    {
     "id": "E01-S03",
     "title": "Decide what quantity 2 means",
     "type": "decision",
     "user_story": "As Leo, I want to fix whether a 2-bike order moves as a batch or as two bikes, so that completion times and policy features are well defined.",
     "description": "With pipelining, bike 1 of 'City × 2' can be welded while bike 2 is still cut, which changes completion times a lot. The choice also decides what the engine schedules (Q3, E02-S02): batch keeps one job per order per step; units double the jobs.",
     "acceptance_criteria": [
      "2-3 options are presented with pros, cons and a recommendation, and the session stops for Leo's choice",
      "Leo's choice is written in kb/04-decisions.md with Context, Options, Decision, Why and Revisit if",
      "Q4 is deleted from kb/03-open-questions.md and the D-entry says 'Resolves: Q4'",
      "The decision shows the end time of a lone 'City × 2' order under each option"
     ],
     "subtasks": [
      {
       "id": "E01-S03-T01",
       "title": "Simulate by hand",
       "detail": "Draw a text Gantt of one City × 2 order through Cut→Weld→Paint→Assemble under each option."
      },
      {
       "id": "E01-S03-T02",
       "title": "Note the impact on Q3 and E19",
       "detail": "Say how each option changes the job count per day and the later bigger-factory epic."
      },
      {
       "id": "E01-S03-T03",
       "title": "Stop and wait for Leo",
       "detail": "Present the options in chat and write nothing else until Leo picks one and gives a Why."
      },
      {
       "id": "E01-S03-T04",
       "title": "Record the decision",
       "detail": "Write the D-entry in kb/04 (format at the top of that file) and update kb/03 and kb/05."
      }
     ],
     "decision": {
      "question": "Does a quantity-2 order move as one batch or as two bikes?",
      "options": [
       {
        "label": "A) Batch: the pair moves together; step time = quantity × effective duration",
        "pros": "Simplest engine; one job per order per step; features stay per order.",
        "cons": "Pessimistic completion times; no overlap between steps of the same order."
       },
       {
        "label": "B) Units: each bike is its own job; the order is done when its last bike is assembled",
        "pros": "Realistic pipelining; better flow; richer schedules to show in the Gantt.",
        "cons": "Twice the jobs; policies must handle sibling units; 'order' KPIs need aggregation."
       },
       {
        "label": "C) Batch on a machine, transfer after each bike (lot streaming)",
        "pros": "Keeps one dispatch per order per step while letting bike 1 move on early.",
        "cons": "Most complex rules; hard to explain in the demo; unusual."
       }
      ],
      "recommendation": "A, because it keeps the M1 engine and GA features small and explainable; revisit with B when E19 grows the factory.",
      "blocks": [
       "E01-S05",
       "E02-S02"
      ]
     },
     "resolves": [
      "Q4"
     ],
     "depends_on": [],
     "priority": "must",
     "size": "S",
     "estimate": {
      "tokens": 40000,
      "model": "opus",
      "why": "decision with knock-on effects on the engine",
      "effort": "high"
     },
     "tags": [
      "sim",
      "data"
     ],
     "check": "kb/04 has the quantity D-entry and Q4 is gone from kb/03",
     "status": "done",
     "result": {
      "prs": [
       3,
       13
      ]
     }
    },
    {
     "id": "E01-S04",
     "title": "Load and validate the factory file",
     "type": "feature",
     "user_story": "As a developer, I want the factory file loaded into typed, validated objects, so that a typo fails at load time with a clear message instead of deep inside the engine.",
     "description": "Implement the loader chosen in E01-S01 (e.g. src/bikefactory/factory.py): steps in order Cut→Weld→Paint→Assemble, machines with their step, models with a duration per step, workers with speeds per skill, and the scoring and day parameters present in kb/02. Validation rules: each machine's step exists, each step has ≥1 machine and ≥1 capable worker, each model covers every step, speeds and durations > 0, ids unique.",
     "acceptance_criteria": [
      "Loading data/factory.json (or kb/02 per E01-S01) returns a Factory object with 4 machines, 3 workers, 2 models",
      "Each validation rule has a test with a broken file and an error message naming the bad field (e.g. `workers.Ana.Cutt: unknown step`)",
      "Loaded objects are immutable; mutating one raises",
      "No factory number appears in src/ outside the loader's tests (grep check for 35, 1.2, 480)"
     ],
     "subtasks": [
      {
       "id": "E01-S04-T01",
       "title": "Define the types",
       "detail": "Factory, Step, Machine, Model, Worker with frozen fields per the E01-S01 decision."
      },
      {
       "id": "E01-S04-T02",
       "title": "Write the loader",
       "detail": "`load_factory(path) -> Factory` reading JSON with UTF-8 so 'Chloé' survives."
      },
      {
       "id": "E01-S04-T03",
       "title": "Write the validators",
       "detail": "One function per rule, collecting all errors before raising one exception."
      },
      {
       "id": "E01-S04-T04",
       "title": "Add negative tests",
       "detail": "A fixture factory per broken rule under tests/data/, asserting the message."
      },
      {
       "id": "E01-S04-T05",
       "title": "Move or point the data",
       "detail": "Create the canonical file and update kb/02's _note per the decision."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E01-S01",
      "E00-S02"
     ],
     "priority": "must",
     "size": "M",
     "estimate": {
      "tokens": 100000,
      "model": "sonnet",
      "why": "normal implementation with many small tests",
      "effort": "medium"
     },
     "tags": [
      "data",
      "test"
     ],
     "check": "`pytest tests/test_factory.py` passes with ≥ 8 tests",
     "status": "done",
     "result": {
      "prs": [
       5,
       14,
       17
      ],
      "model": "sonnet",
      "tokens": 63571
     }
    },
    {
     "id": "E01-S05",
     "title": "Model orders and day files",
     "type": "feature",
     "user_story": "As a developer, I want a day of orders loaded from a file, so that the engine, tests and demo all run on the same named days.",
     "description": "Add an Order type (id, model, quantity 1|2, deadline in minutes from day start, accepting 'HH:MM' in files) and a Day type (id, seed or source, orders). Ship data/days/sample-day.json with 8 orders such as 'City × 2 due 14:00'. Add an optional release field that defaults to day start (the current kb/01 behaviour) so E05 can change it once Q5 is decided, without a schema break.",
     "acceptance_criteria": [
      "data/days/sample-day.json loads into a Day with 8 orders",
      "'14:00' and 360 parse to the same deadline given day start 08:00",
      "An order with an unknown model, quantity 3 or a deadline before release fails validation with a clear message",
      "Order ids are unique within a day and orders keep file order"
     ],
     "subtasks": [
      {
       "id": "E01-S05-T01",
       "title": "Define Order and Day",
       "detail": "Frozen types with the fields above; quantity semantics documented per E01-S03."
      },
      {
       "id": "E01-S05-T02",
       "title": "Parse times",
       "detail": "One helper converting 'HH:MM' and minutes both ways, using day.start from the factory file."
      },
      {
       "id": "E01-S05-T03",
       "title": "Write the sample day",
       "detail": "8 orders mixing City and Kids, quantities 1 and 2, deadlines from 10:00 to 16:00."
      },
      {
       "id": "E01-S05-T04",
       "title": "Test parsing and validation",
       "detail": "Round-trip times, reject bad models, quantities and deadlines."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E01-S04",
      "E01-S03"
     ],
     "priority": "must",
     "size": "S",
     "estimate": {
      "tokens": 40000,
      "model": "sonnet",
      "why": "small typed model with tests",
      "effort": "medium"
     },
     "tags": [
      "data"
     ],
     "check": "`pytest tests/test_orders.py` passes",
     "status": "done",
     "result": {
      "prs": [
       9
      ],
      "model": "sonnet",
      "tokens": 56402
     }
    },
    {
     "id": "E01-S06",
     "title": "Compute effective durations and capabilities in one place",
     "type": "feature",
     "user_story": "As a developer, I want one function that answers 'how long does worker W take for step S of model M', so that the speed rule from Q1 is never re-implemented.",
     "description": "Add helpers (e.g. src/bikefactory/durations.py): effective_duration(model, step, worker, quantity), eligible_workers(step), and a day's raw load (worker-minutes needed vs available) that E05 will use for feasibility (Q8). All follow the E01-S02 decision.",
     "acceptance_criteria": [
      "effective_duration('City','Assemble','Ana',1) matches the E01-S02 worked table",
      "eligible_workers('Paint') returns Ben and Chloé; eligible_workers('Cut') returns Ana only",
      "raw_load(sample day) prints worker-minutes needed vs 3 × 480 available",
      "A grep shows no other module divides by speed"
     ],
     "subtasks": [
      {
       "id": "E01-S06-T01",
       "title": "Implement effective_duration",
       "detail": "Apply the chosen formula and rounding, multiplied by quantity per E01-S03."
      },
      {
       "id": "E01-S06-T02",
       "title": "Implement eligibility",
       "detail": "Derived from worker skills, cached on the Factory object."
      },
      {
       "id": "E01-S06-T03",
       "title": "Implement raw_load",
       "detail": "Sum of minimum-speed-adjusted work per step, reported per step and total."
      },
      {
       "id": "E01-S06-T04",
       "title": "Table-driven tests",
       "detail": "One parametrised test per row of the E01-S02 worked table."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E01-S04",
      "E01-S02"
     ],
     "priority": "must",
     "size": "S",
     "estimate": {
      "tokens": 40000,
      "model": "sonnet",
      "why": "small pure functions with table tests",
      "effort": "medium"
     },
     "tags": [
      "data",
      "sim"
     ],
     "check": "`pytest tests/test_durations.py` passes and matches the D-entry table",
     "status": "done",
     "result": {
      "prs": [
       7
      ],
      "model": "sonnet",
      "tokens": 50294
     }
    },
    {
     "id": "E01-S07",
     "title": "Print the factory and a day from the CLI",
     "type": "feature",
     "user_story": "As Leo, I want `bikefactory show` to print the factory and a day, so that Step 1's 'done when' (load and print) is met and I can eyeball the data.",
     "description": "Add a CLI entry point (e.g. typer or argparse, as a small choice for Leo) with `show factory` and `show day <file>`: tables of machines by step, model durations, workers with speeds and effective durations, and orders with deadline in HH:MM. Output is deterministic so it can be snapshot-tested.",
     "acceptance_criteria": [
      "`bikefactory show factory` prints steps in order Cut, Weld, Paint, Assemble with machine and capable workers",
      "`bikefactory show day data/days/sample-day.json` prints 8 orders with model, quantity and deadline as HH:MM",
      "A bad file prints the validation errors and exits with code 2",
      "Tests check the rows both commands show, with values worked out by hand"
     ],
     "subtasks": [
      {
       "id": "E01-S07-T01",
       "title": "Pick the CLI library",
       "detail": "Offer argparse vs typer in two lines and wait for Leo's choice."
      },
      {
       "id": "E01-S07-T02",
       "title": "Add the entry point",
       "detail": "[project.scripts] bikefactory = bikefactory.cli:main."
      },
      {
       "id": "E01-S07-T03",
       "title": "Render tables",
       "detail": "Plain aligned text (or rich if chosen) with effective durations from E01-S06."
      },
      {
       "id": "E01-S07-T04",
       "title": "Snapshot tests",
       "detail": "Compare output to tests/snapshots/*.txt."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E01-S05",
      "E01-S06"
     ],
     "priority": "must",
     "size": "S",
     "estimate": {
      "tokens": 40000,
      "model": "haiku",
      "why": "CLI formatting on top of finished loaders",
      "effort": "low"
     },
     "tags": [
      "data"
     ],
     "check": "`bikefactory show factory` output pasted in the kb/05 Step 1 log",
     "status": "done",
     "result": {
      "prs": [
       11
      ],
      "model": "haiku",
      "tokens": 68224
     }
    },
    {
     "id": "E01-S08",
     "title": "Export a JSON Schema and document the data format",
     "type": "docs",
     "user_story": "As a future UI or API developer, I want a machine-readable schema of the factory and day files, so that the factory editor (E11) and API (E10) validate the same way as the loader.",
     "description": "Generate schemas/factory.schema.json and schemas/day.schema.json from the models (or write them by hand under option A), check them in, and add a test that they are up to date. Write docs/data-format.md with every field, unit and an example.",
     "acceptance_criteria": [
      "`bikefactory schema --check` exits 0 when schemas match the code and 1 when stale",
      "The sample factory and day files validate against the schemas with jsonschema",
      "docs/data-format.md documents units (minutes, speed factor) and the rounding rule"
     ],
     "subtasks": [
      {
       "id": "E01-S08-T01",
       "title": "Generate schemas",
       "detail": "Write a small command that dumps both schemas deterministically (sorted keys)."
      },
      {
       "id": "E01-S08-T02",
       "title": "Add the staleness test",
       "detail": "Regenerate in memory and compare with the checked-in files."
      },
      {
       "id": "E01-S08-T03",
       "title": "Write docs/data-format.md",
       "detail": "Field table plus the kb/02 example, linking to the decisions."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E01-S05"
     ],
     "priority": "could",
     "size": "S",
     "estimate": {
      "tokens": 40000,
      "model": "haiku",
      "why": "generation and docs, no new logic",
      "effort": "low"
     },
     "tags": [
      "data",
      "docs"
     ],
     "check": "`pytest tests/test_schema.py` passes",
     "status": "done",
     "result": {
      "prs": [
       12
      ],
      "model": "sonnet",
      "tokens": 67870
     }
    },
    {
     "id": "E01-S09",
     "title": "Say which file is wrong, and nothing false",
     "type": "feature",
     "user_story": "As Leo, I want an error message to name the file and only real problems, so that I fix the right thing straight away.",
     "description": "Found while reworking the tests (PR #17). `show day` reads two files, but a JSON syntax error only gives the line. And when every order of a day is invalid, the message ends with a false extra line about needing at least 1 item.",
     "acceptance_criteria": [
      "Every message about a bad file names that file",
      "A day whose orders are all invalid lists each order's problem and nothing else"
     ],
     "subtasks": [
      {
       "id": "E01-S09-T01",
       "title": "Name the file",
       "detail": "In the shared loader, so both files get it."
      },
      {
       "id": "E01-S09-T02",
       "title": "Drop the false line",
       "detail": "Only report an empty day when the file has no orders."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E01-S05",
      "E01-S07"
     ],
     "priority": "should",
     "size": "S",
     "estimate": {
      "tokens": 50000,
      "model": "haiku",
      "effort": "low",
      "why": "two small fixes in one function"
     },
     "tags": [
      "data"
     ],
     "check": "`bikefactory show day` on a file with broken JSON names that file",
     "status": "done",
     "result": {
      "prs": [
       20
      ],
      "model": "sonnet",
      "tokens": 69849
     }
    }
   ]
  },
  {
   "id": "E02",
   "phase": "M1",
   "title": "Simulation engine",
   "goal": "A deterministic discrete-event engine simulates a full day through Cut→Weld→Paint→Assemble with worker constraints, emits a Gantt-ready event log, and runs oldest-first from the CLI.",
   "showcase_value": "The engine is the core of a digital twin: correct, deterministic and fast enough for thousands of GA evaluations, with seams for disruptions, RL and live sync.",
   "kb_refs": [
    "kb/01 Step 2",
    "kb/03 Q2",
    "kb/03 Q3",
    "kb/03 Q14"
   ],
   "stories": [
    {
     "id": "E02-S01",
     "title": "Decide the time model",
     "type": "decision",
     "user_story": "As Leo, I want to choose how simulated time advances, so that the engine is correct and fast enough for the GA budget.",
     "description": "kb/01 Step 2 asks minute-by-minute vs event-to-event. A GA run is about 100 individuals × 50 generations × 10 days = 50,000 day simulations, so speed matters. A library option (SimPy) is included for completeness.",
     "acceptance_criteria": [
      "2-3 options are presented with pros, cons and a recommendation, and the session stops for Leo's choice",
      "Leo's choice is written in kb/04-decisions.md with Context, Options, Decision, Why and Revisit if",
      "Q14 is deleted from kb/03-open-questions.md and the D-entry says 'Resolves: Q14'",
      "The decision gives a rough cost per day simulation for each option (ticks or events per day)",
      "Q17 is answered: the options say whether the engine stays pure (one call per day, no randomness inside, policy as data) so a Rust port in E19-S05 stays cheap"
     ],
     "subtasks": [
      {
       "id": "E02-S01-T01",
       "title": "Count work per day",
       "detail": "Estimate ticks (480+ per day) vs events (~4 steps × 8 orders × 2 = 64) for the sample day."
      },
      {
       "id": "E02-S01-T02",
       "title": "Check fit with later epics",
       "detail": "Note how each option serves disruptions (E08), RL steps (E13) and live sync (E17)."
      },
      {
       "id": "E02-S01-T03",
       "title": "Stop and wait for Leo",
       "detail": "Present the options in chat and write nothing else until Leo picks one and gives a Why."
      },
      {
       "id": "E02-S01-T04",
       "title": "Record the decision",
       "detail": "Write the D-entry in kb/04 (format at the top of that file) and update kb/03 and kb/05."
      }
     ],
     "decision": {
      "question": "Does simulated time move minute by minute or event to event?",
      "options": [
       {
        "label": "A) Event-to-event, hand-written (heap of timed events)",
        "pros": "Fast (tens of events per day), exact with fractional times, natural decision points for policies and RL; no dependency.",
        "cons": "Must get tie-breaking and same-time event ordering right; slightly more code."
       },
       {
        "label": "B) Minute-by-minute tick loop",
        "pros": "Easiest to read and debug; disruptions are trivial to apply at a minute.",
        "cons": "~10× slower; needs integer durations (only valid with Q1 option B); wasted ticks when nothing happens."
       },
       {
        "label": "C) SimPy processes",
        "pros": "Battle-tested DES library; resources and queues built in; good docs.",
        "cons": "Dispatching via a central policy is awkward in process style; harder to step for RL; generator overhead."
       }
      ],
      "recommendation": "A, because it is the fastest for the GA budget, gives explicit decision points that the policy interface and RL env reuse, and is barely harder here.",
      "blocks": [
       "E02-S05"
      ]
     },
     "resolves": [
      "Q14",
      "Q17"
     ],
     "depends_on": [],
     "priority": "must",
     "size": "S",
     "estimate": {
      "tokens": 40000,
      "model": "opus",
      "why": "core architecture decision",
      "effort": "high"
     },
     "tags": [
      "sim"
     ],
     "check": "kb/04 has the time-model D-entry and Q14 is gone from kb/03",
     "status": "todo"
    },
    {
     "id": "E02-S02",
     "title": "Decide what the engine schedules",
     "type": "decision",
     "user_story": "As Leo, I want to fix whether the policy picks whole orders or one step of an order at a time, so that urgency and 'quick jobs' are computed on the right quantity.",
     "description": "An order passes 4 machines and each machine's queue holds different orders. Q3 notes that 'quick jobs' and 'urgency' should use remaining work and slack, not the whole order. The answer depends on E01-S03 (batch vs units).",
     "acceptance_criteria": [
      "2-3 options are presented with pros, cons and a recommendation, and the session stops for Leo's choice",
      "Leo's choice is written in kb/04-decisions.md with Context, Options, Decision, Why and Revisit if",
      "Q3 is deleted from kb/03-open-questions.md and the D-entry says 'Resolves: Q3'",
      "The decision defines the candidate set at a decision point and the features available for each candidate (remaining work, slack, processing time here)"
     ],
     "subtasks": [
      {
       "id": "E02-S02-T01",
       "title": "Write the candidate definitions",
       "detail": "For each option, say what a 'candidate' is when Weld frees up at 10:20."
      },
      {
       "id": "E02-S02-T02",
       "title": "Define slack",
       "detail": "Propose slack = deadline − now − remaining effective work and show it for 2 sample orders."
      },
      {
       "id": "E02-S02-T03",
       "title": "Stop and wait for Leo",
       "detail": "Present the options in chat and write nothing else until Leo picks one and gives a Why."
      },
      {
       "id": "E02-S02-T04",
       "title": "Record the decision",
       "detail": "Write the D-entry in kb/04 (format at the top of that file) and update kb/03 and kb/05."
      }
     ],
     "decision": {
      "question": "What is a dispatch decision about: an operation (order × step) or a whole order?",
      "options": [
       {
        "label": "A) Operations: at each free machine, choose among orders whose previous step is done",
        "pros": "Standard job-shop dispatching; every machine is a decision point; features on remaining work and slack are meaningful.",
        "cons": "More decisions per day (32 for 8 orders); the policy runs often."
       },
       {
        "label": "B) Whole orders: choose the next order at Cut only; later steps take it first-come-first-served",
        "pros": "Only 8 decisions per day; simple to explain ('which bike do we start next').",
        "cons": "Weld/Paint/Assemble queues are not optimised; the GA learns less."
       },
       {
        "label": "C) Operations, but features are computed on the whole order",
        "pros": "Simple features, many decision points.",
        "cons": "Q3 says this is misleading: urgency ignores work already done."
       }
      ],
      "recommendation": "A, because it makes every machine a decision point and lets urgency/quick-jobs use remaining work and slack, which also gives the GA room to beat EDD (Q6).",
      "blocks": [
       "E02-S04",
       "E04-S01"
      ]
     },
     "resolves": [
      "Q3"
     ],
     "depends_on": [
      "E01-S03"
     ],
     "priority": "must",
     "size": "S",
     "estimate": {
      "tokens": 40000,
      "model": "opus",
      "why": "modelling decision shared by engine, policies, GA and RL",
      "effort": "high"
     },
     "tags": [
      "sim"
     ],
     "check": "kb/04 has the scheduling-unit D-entry and Q3 is gone from kb/03",
     "status": "todo"
    },
    {
     "id": "E02-S03",
     "title": "Decide how workers are assigned",
     "type": "decision",
     "user_story": "As Leo, I want a clear rule for which eligible worker runs a step, so that the engine can simulate Paint (Ben/Chloé) and Assemble (Ana/Chloé) before the GA exists.",
     "description": "The 3 learned weights only score orders, but Paint and Assemble have two eligible workers, and Chloé is shared between them. The engine needs this rule from its first run (Step 2), so the decision is taken here; E04-S03 then makes it a swappable strategy.",
     "acceptance_criteria": [
      "2-3 options are presented with pros, cons and a recommendation, and the session stops for Leo's choice",
      "Leo's choice is written in kb/04-decisions.md with Context, Options, Decision, Why and Revisit if",
      "Q2 is deleted from kb/03-open-questions.md and the D-entry says 'Resolves: Q2'",
      "The decision says whether the policy interface (E04-S01) returns an order or an (order, worker) pair"
     ],
     "subtasks": [
      {
       "id": "E02-S03-T01",
       "title": "Find the conflict cases",
       "detail": "Show a moment on the sample day where Chloé is wanted at Paint and Assemble at once."
      },
      {
       "id": "E02-S03-T02",
       "title": "Compare rules on that case",
       "detail": "Hand-simulate fastest-free vs least-loaded for the next 60 minutes."
      },
      {
       "id": "E02-S03-T03",
       "title": "Stop and wait for Leo",
       "detail": "Present the options in chat and write nothing else until Leo picks one and gives a Why."
      },
      {
       "id": "E02-S03-T04",
       "title": "Record the decision",
       "detail": "Write the D-entry in kb/04 (format at the top of that file) and update kb/03 and kb/05."
      }
     ],
     "decision": {
      "question": "Who runs a step when several eligible workers are free?",
      "options": [
       {
        "label": "A) Fixed rule: fastest free eligible worker (ties by data order)",
        "pros": "Deterministic, simple, keeps the GA at 3 weights; Chloé (Assemble 1.2) is preferred over Ana (0.8).",
        "cons": "Greedy: may pull Chloé to Assemble while Paint starves."
       },
       {
        "label": "B) Fixed rule: the eligible worker whose other skills are least needed right now",
        "pros": "Protects shared workers like Chloé; often better flow.",
        "cons": "Needs a look at other queues; harder to explain and test."
       },
       {
        "label": "C) The policy chooses (order, worker) and learns 1-2 extra weights for worker choice",
        "pros": "Learns the trade-off; more room to beat the baselines.",
        "cons": "Bigger search space; baselines need a worker rule anyway; comparison less clean."
       }
      ],
      "recommendation": "A for M1, because it keeps the GA at the 3 weights of kb/01 and the comparison clean; keep the strategy swappable so C can be an E14 experiment.",
      "blocks": [
       "E02-S05",
       "E04-S03"
      ]
     },
     "resolves": [
      "Q2"
     ],
     "depends_on": [],
     "priority": "must",
     "size": "S",
     "estimate": {
      "tokens": 40000,
      "model": "opus",
      "why": "decision that shapes the policy interface and the GA's search space",
      "effort": "high"
     },
     "tags": [
      "sim",
      "ml"
     ],
     "check": "kb/04 has the worker-rule D-entry and Q2 is gone from kb/03",
     "status": "todo"
    },
    {
     "id": "E02-S04",
     "title": "Define simulation state and the event log",
     "type": "feature",
     "user_story": "As a developer, I want the engine's state and output defined as data, so that the KPIs, the Gantt, golden tests and the API all read one event log.",
     "description": "Define (e.g. src/bikefactory/sim/model.py) the runtime state (machine and worker busy-until, queue per machine, operation status) and an immutable DayResult with an ordered event log. Each record has time, kind (release, start, finish, idle), machine, worker, order, step, unit. Also a schedule view (one row per operation: start, end, machine, worker) for the Gantt. Include empty machine/worker unavailability lists in the state so E08 can fill them.",
     "acceptance_criteria": [
      "DayResult serialises to JSON and back without loss, with a test",
      "The schedule view can be built from the event log alone (no hidden state)",
      "Event kinds are an enum with a documented sort order for events at the same time",
      "State types carry no factory constants; everything comes from Factory and Day"
     ],
     "subtasks": [
      {
       "id": "E02-S04-T01",
       "title": "Define operations",
       "detail": "Operation = (order, step[, unit per E01-S03]) with status waiting/ready/running/done."
      },
      {
       "id": "E02-S04-T02",
       "title": "Define event records",
       "detail": "Frozen record type plus the same-time ordering (finish before release before start)."
      },
      {
       "id": "E02-S04-T03",
       "title": "Define DayResult and schedule view",
       "detail": "Completion time per order, event log, schedule rows; to_json/from_json."
      },
      {
       "id": "E02-S04-T04",
       "title": "Reserve disruption fields",
       "detail": "Empty availability windows per machine and worker, unused by the engine for now."
      },
      {
       "id": "E02-S04-T05",
       "title": "Round-trip tests",
       "detail": "Serialise a hand-built result and compare."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E02-S02",
      "E01-S05"
     ],
     "priority": "must",
     "size": "M",
     "estimate": {
      "tokens": 100000,
      "model": "sonnet",
      "why": "data modelling with clear specs from the decisions",
      "effort": "medium"
     },
     "tags": [
      "sim",
      "data"
     ],
     "check": "`pytest tests/test_sim_model.py` passes",
     "status": "todo"
    },
    {
     "id": "E02-S05",
     "title": "Build the event engine with oldest-first",
     "type": "feature",
     "user_story": "As Leo, I want a full day simulated with 'oldest order first', so that Step 2's engine exists and later policies only change one choice.",
     "description": "Implement the engine (e.g. src/bikefactory/sim/engine.py) per E02-S01: a heap of timed events; at each decision point, for every free machine with a free eligible worker, pick an operation with a selector function (oldest first for now, ties by order id) and the worker with the E02-S03 rule. Enforce Cut→Weld→Paint→Assemble precedence, one worker per machine, one machine per worker. Run until every order is done, even past 16:00. No randomness inside the engine.",
     "acceptance_criteria": [
      "The sample day completes with every order finishing Assemble after its Paint finish",
      "Running twice gives identical event logs (byte-equal JSON)",
      "Internal invariant checks (debug flag) never fire on the sample day and 100 shuffled variants",
      "The selector is a plain function argument, so E04 can replace it without touching the loop",
      "A day of 8 orders runs in under 5 ms on a laptop (printed by a quick timing)"
     ],
     "subtasks": [
      {
       "id": "E02-S05-T01",
       "title": "Write the event loop",
       "detail": "Pop events in (time, kind order, id) order; update state; collect decision points."
      },
      {
       "id": "E02-S05-T02",
       "title": "Dispatch at decision points",
       "detail": "Loop free machines in step order; ask the selector; assign a worker by the E02-S03 rule."
      },
      {
       "id": "E02-S05-T03",
       "title": "Apply durations",
       "detail": "Use effective_duration from E01-S06 only."
      },
      {
       "id": "E02-S05-T04",
       "title": "Add invariant assertions",
       "detail": "Behind a debug flag: no double booking, precedence, skills respected."
      },
      {
       "id": "E02-S05-T05",
       "title": "Test small days",
       "detail": "One-order and two-order days with hand-computed end times."
      },
      {
       "id": "E02-S05-T06",
       "title": "Time it",
       "detail": "Measure the sample day over 1,000 runs and print the mean."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E02-S01",
      "E02-S03",
      "E02-S04",
      "E01-S06"
     ],
     "priority": "must",
     "size": "L",
     "estimate": {
      "tokens": 200000,
      "model": "opus",
      "why": "algorithm core with subtle same-time and precedence rules",
      "effort": "high"
     },
     "tags": [
      "sim",
      "test"
     ],
     "check": "`pytest tests/test_engine.py` passes and two runs produce identical logs",
     "status": "todo"
    },
    {
     "id": "E02-S06",
     "title": "Print a day's results from the CLI",
     "type": "feature",
     "user_story": "As Leo, I want `bikefactory run` to print when each order finished and whether it was on time, so that Step 2's 'done when' is met.",
     "description": "Add `bikefactory run --day data/days/sample-day.json` printing, per order: model × quantity, deadline, finish time (HH:MM), on time or minutes late; then a per-machine text timeline. Add `--json` to write the DayResult, which later feeds the Gantt.",
     "acceptance_criteria": [
      "The command prints 8 rows with finish time and on-time/late status",
      "`--json out.json` writes a file that loads back into DayResult",
      "Output is identical on two runs (snapshot test)",
      "kb/05 Step 2 log contains the pasted output"
     ],
     "subtasks": [
      {
       "id": "E02-S06-T01",
       "title": "Add the run command",
       "detail": "Load factory and day, run the engine with oldest-first."
      },
      {
       "id": "E02-S06-T02",
       "title": "Format the order table",
       "detail": "Times in HH:MM, late minutes as integers or per the rounding rule."
      },
      {
       "id": "E02-S06-T03",
       "title": "Add a text timeline",
       "detail": "One line per machine listing operations with start-end."
      },
      {
       "id": "E02-S06-T04",
       "title": "Snapshot test",
       "detail": "Pin the printed output in tests/snapshots/run_sample.txt."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E02-S05"
     ],
     "priority": "must",
     "size": "S",
     "estimate": {
      "tokens": 40000,
      "model": "haiku",
      "why": "presentation over a finished engine",
      "effort": "low"
     },
     "tags": [
      "sim"
     ],
     "check": "`bikefactory run --day data/days/sample-day.json` output pasted in kb/05",
     "status": "todo"
    },
    {
     "id": "E02-S07",
     "title": "Add an injection hook for timed external events",
     "type": "feature",
     "user_story": "As the developer of E08 and E17, I want the engine to accept timed external events, so that breakdowns, sick workers, rush orders and live events plug in without rewriting the loop.",
     "description": "Let the engine take an optional list of external events (e.g. machine_unavailable(start, end, machine), worker_unavailable, order_arrives(time, order)) and a handler interface. Implement only order_arrives and unavailability windows that start between operations; what happens to a job in progress is left to Q11 in E08 and raises NotImplementedError for now.",
     "acceptance_criteria": [
      "With no external events, results are byte-identical to E02-S05 (golden comparison)",
      "An order_arrives event at 10:00 makes that order a candidate only from 10:00",
      "A machine unavailability window starting when the machine is idle delays the next start to the window end",
      "A window that overlaps a running job raises a clear 'semantics decided in E08 (Q11)' error"
     ],
     "subtasks": [
      {
       "id": "E02-S07-T01",
       "title": "Define external event types",
       "detail": "Frozen records with time and payload; sorted into the main heap."
      },
      {
       "id": "E02-S07-T02",
       "title": "Handle order arrivals",
       "detail": "Insert operations into the Cut queue at the event time."
      },
      {
       "id": "E02-S07-T03",
       "title": "Handle idle-time unavailability",
       "detail": "Block machine or worker for the window; resume at its end."
      },
      {
       "id": "E02-S07-T04",
       "title": "Guard in-progress overlap",
       "detail": "Raise with a message pointing to E08 and Q11."
      },
      {
       "id": "E02-S07-T05",
       "title": "Tests",
       "detail": "No-event equivalence, arrival timing, idle window delay, guarded overlap."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E02-S05"
     ],
     "priority": "should",
     "size": "M",
     "estimate": {
      "tokens": 100000,
      "model": "opus",
      "why": "touches the engine core and must not change existing results",
      "effort": "high"
     },
     "tags": [
      "sim"
     ],
     "check": "`pytest tests/test_engine_events.py` passes and the golden run is unchanged",
     "status": "todo"
    },
    {
     "id": "E02-S08",
     "title": "Benchmark the engine against the GA budget",
     "type": "test",
     "user_story": "As Leo, I want to know how many day simulations per second the engine does, so that I can size the GA (E06) and spot regressions later (E19).",
     "description": "Add a small benchmark (e.g. bench/bench_engine.py, pytest-benchmark optional) that runs the sample day and 100 generated variants, reports days per second and projects the time of one 100 × 50 × 10 GA run. Store the result line in kb/05 as the baseline.",
     "acceptance_criteria": [
      "`make bench` (or the stub from E00-S04, now real) prints days/second and the projected GA run time",
      "The benchmark uses fixed seeds and reports the machine and Python version",
      "The baseline number is recorded in kb/05 Step 2 log"
     ],
     "subtasks": [
      {
       "id": "E02-S08-T01",
       "title": "Write the benchmark",
       "detail": "Warm up, then time N runs with time.perf_counter, report median and p95."
      },
      {
       "id": "E02-S08-T02",
       "title": "Project the GA cost",
       "detail": "Multiply by 50,000 day-simulations and print minutes."
      },
      {
       "id": "E02-S08-T03",
       "title": "Wire the task target",
       "detail": "Replace the bench stub in the task runner."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E02-S05"
     ],
     "priority": "could",
     "size": "S",
     "estimate": {
      "tokens": 40000,
      "model": "sonnet",
      "why": "small measurement script",
      "effort": "medium"
     },
     "tags": [
      "perf",
      "sim"
     ],
     "check": "`make bench` prints days/second and projected GA time",
     "status": "todo"
    }
   ]
  },
  {
   "id": "E03",
   "phase": "M1",
   "title": "Scoring, KPIs & verification",
   "goal": "Every simulated day yields one score and a set of standard KPIs, and a layered test suite (kb/01's 3 tests, invariants, property-based tests, golden runs) proves the engine is right.",
   "showcase_value": "Verification is what separates a digital twin from a toy: property-based tests and golden runs show the simulator can be trusted before any ML claim.",
   "kb_refs": [
    "kb/01 Step 3",
    "kb/03 Q10"
   ],
   "stories": [
    {
     "id": "E03-S01",
     "title": "Decide the scoring rule",
     "type": "decision",
     "user_story": "As Leo, I want one scoring rule for a day, so that the GA optimises and the report compares the same number.",
     "description": "kb/02 has +100 per on-time order and −1 per minute late as an example; Q10 warns the late term can dominate if uncapped. The rule must also say how an order still unfinished at 16:00 counts (the engine runs past day end). Parameters go in the factory file, not in code.",
     "acceptance_criteria": [
      "2-3 options are presented with pros, cons and a recommendation, and the session stops for Leo's choice",
      "Leo's choice is written in kb/04-decisions.md with Context, Options, Decision, Why and Revisit if",
      "Q10 is deleted from kb/03-open-questions.md and the D-entry says 'Resolves: Q10'",
      "The decision shows each option's score for the sample day under oldest-first (from E02-S06 output)",
      "The decision states where the score parameters live in the data file"
     ],
     "subtasks": [
      {
       "id": "E03-S01-T01",
       "title": "Score the sample day by hand",
       "detail": "Apply each option to the E02-S06 output and compare the numbers."
      },
      {
       "id": "E03-S01-T02",
       "title": "Check sensitivity",
       "detail": "Show which option makes one very late order outweigh several on-time ones."
      },
      {
       "id": "E03-S01-T03",
       "title": "Stop and wait for Leo",
       "detail": "Present the options in chat and write nothing else until Leo picks one and gives a Why."
      },
      {
       "id": "E03-S01-T04",
       "title": "Record the decision",
       "detail": "Write the D-entry in kb/04 (format at the top of that file) and update kb/03 and kb/05."
      }
     ],
     "decision": {
      "question": "How is a day scored?",
      "options": [
       {
        "label": "A) +100 per on-time order, −1 per minute late, uncapped",
        "pros": "Simple and matches kb/02; rewards cutting lateness everywhere.",
        "cons": "One disastrous order dominates; scores hard to compare across days."
       },
       {
        "label": "B) +100 per on-time order, −1 per minute late capped at −100 per order",
        "pros": "On-time count stays the main driver; bounded per-day range; easy to explain.",
        "cons": "Beyond the cap, extra lateness is free, so very late orders can be abandoned."
       },
       {
        "label": "C) Lexicographic: maximise on-time count, then minimise total tardiness (encoded as on_time × 10,000 − tardiness)",
        "pros": "Clear priority; no arbitrary cap.",
        "cons": "Large magic constant; less intuitive in charts."
       }
      ],
      "recommendation": "B, because it keeps 'orders on time' as the headline and bounds each day's range, which stabilises GA fitness; report total tardiness as a KPI so abandoned orders stay visible.",
      "blocks": [
       "E03-S02"
      ]
     },
     "resolves": [
      "Q10"
     ],
     "depends_on": [],
     "priority": "must",
     "size": "S",
     "estimate": {
      "tokens": 40000,
      "model": "opus",
      "why": "decision that defines the optimisation target",
      "effort": "high"
     },
     "tags": [
      "sim",
      "ml"
     ],
     "check": "kb/04 has the scoring D-entry and Q10 is gone from kb/03",
     "status": "todo"
    },
    {
     "id": "E03-S02",
     "title": "Implement the score function from data",
     "type": "feature",
     "user_story": "As the GA, I want `score(day_result)` to return one number from parameters in the data file, so that fitness never depends on hard-coded constants.",
     "description": "Implement the rule from E03-S01 (e.g. src/bikefactory/scoring.py), reading bonus, penalty and cap from the factory file. Return a breakdown (on-time count, bonus total, penalty total) alongside the number so the UI and report can explain it.",
     "acceptance_criteria": [
      "score(sample day, oldest-first) equals the value computed by hand in the E03-S01 decision",
      "Changing the penalty in the data file changes the score without code changes (test with a modified fixture)",
      "An order finishing exactly at its deadline counts as on time (test)",
      "The breakdown fields sum to the score"
     ],
     "subtasks": [
      {
       "id": "E03-S02-T01",
       "title": "Add score parameters to the data file",
       "detail": "Fields per the E03-S01 decision, validated by the E01 loader."
      },
      {
       "id": "E03-S02-T02",
       "title": "Write score()",
       "detail": "Pure function of DayResult and scoring params; returns ScoreBreakdown."
      },
      {
       "id": "E03-S02-T03",
       "title": "Edge-case tests",
       "detail": "Exactly on deadline, 1 minute late, beyond the cap, all on time."
      },
      {
       "id": "E03-S02-T04",
       "title": "Add score to the CLI",
       "detail": "`bikefactory run` prints the score line at the bottom."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E03-S01",
      "E02-S05"
     ],
     "priority": "must",
     "size": "S",
     "estimate": {
      "tokens": 40000,
      "model": "sonnet",
      "why": "small pure function with edge tests",
      "effort": "medium"
     },
     "tags": [
      "sim",
      "ml"
     ],
     "check": "`pytest tests/test_scoring.py` passes",
     "status": "todo"
    },
    {
     "id": "E03-S03",
     "title": "Compute standard KPIs from the event log",
     "type": "feature",
     "user_story": "As a manager using the twin, I want standard shop-floor KPIs for a day, so that I see more than one score when comparing policies or scenarios.",
     "description": "Add a KPI module (e.g. src/bikefactory/kpis.py) computed only from the event log: on-time rate, total/mean/max tardiness, number late, makespan, utilisation per machine and per worker, mean flow time (release to finish), average WIP over the day and idle time per machine. Document each definition in docs/kpis.md.",
     "acceptance_criteria": [
      "Each KPI has a hand-computed test on a 2-order day",
      "Machine utilisation for Cut on the sample day equals busy minutes / makespan as defined in docs/kpis.md",
      "KPIs are computed from DayResult only; a test builds a DayResult from JSON and gets the same KPIs",
      "`bikefactory run --kpis` prints a KPI table"
     ],
     "subtasks": [
      {
       "id": "E03-S03-T01",
       "title": "Define KPI formulas",
       "detail": "Write docs/kpis.md with formula, unit and denominator for each KPI."
      },
      {
       "id": "E03-S03-T02",
       "title": "Implement KPIs",
       "detail": "One pure function per KPI plus a kpis(result) -> dict aggregator."
      },
      {
       "id": "E03-S03-T03",
       "title": "Hand-computed tests",
       "detail": "Small days where every KPI is checkable on paper."
      },
      {
       "id": "E03-S03-T04",
       "title": "CLI output",
       "detail": "Add --kpis to the run command; JSON output includes KPIs."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E02-S05"
     ],
     "priority": "must",
     "size": "M",
     "estimate": {
      "tokens": 100000,
      "model": "sonnet",
      "why": "several formulas with careful tests",
      "effort": "medium"
     },
     "tags": [
      "sim",
      "test"
     ],
     "check": "`pytest tests/test_kpis.py` passes",
     "status": "todo"
    },
    {
     "id": "E03-S04",
     "title": "Prove the basic promises of the simulator",
     "type": "test",
     "user_story": "As Leo, I want the three tests named in kb/01 Step 3, so that the basic promises of the simulator are proven.",
     "description": "The promises named in kb/01 Step 3, each as one test through the public simulate function. The single-bike values are in D-009 and were worked out outside the engine. Rules that must hold on every day are checked over many seeded days in one test.",
     "acceptance_criteria": [
      "One City bike alone finishes 97 minutes after the start and one Kids bike after 59 (D-009), written as numbers in the test",
      "On 50 seeded days, no worker and no machine is ever in two places, every running machine has a worker, and each order goes Cut, Weld, Paint, Assemble",
      "The same day simulated twice, in separate processes, gives the same result",
      "Each test was seen failing with a bug injected on purpose, named in the PR"
     ],
     "subtasks": [
      {
       "id": "E03-S04-T01",
       "title": "Hand-checked example",
       "detail": "City and Kids, quantity 1, values from D-009."
      },
      {
       "id": "E03-S04-T02",
       "title": "Rules that always hold",
       "detail": "One property test over seeded days, reading the event log only."
      },
      {
       "id": "E03-S04-T03",
       "title": "Determinism",
       "detail": "Two processes, to catch hash-order effects."
      },
      {
       "id": "E03-S04-T04",
       "title": "Break it on purpose",
       "detail": "Double-book a worker, swap two steps, use an unseeded choice."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E03-S02",
      "E01-S02"
     ],
     "priority": "must",
     "size": "S",
     "estimate": {
      "tokens": 40000,
      "model": "sonnet",
      "why": "focused tests with clear expectations",
      "effort": "medium"
     },
     "tags": [
      "test",
      "sim"
     ],
     "check": "`pytest tests/test_correctness.py` passes, and fails when a worker is double-booked on purpose",
     "status": "todo"
    },
    {
     "id": "E03-S05",
     "title": "Add property-based tests of engine invariants",
     "type": "test",
     "user_story": "As a reviewer, I want invariants checked on thousands of random valid days, so that edge cases I did not think of are found automatically.",
     "description": "Use Hypothesis to generate valid days (1-12 orders, City/Kids, quantity 1-2, deadlines in the day) and optionally random small factories from the schema. Check: no machine or worker overlap, skills respected, precedence, every order completes, sum of operation durations equals the effective work, completion ≥ release + minimum work. Seed Hypothesis via its database/derandomize option to keep CI deterministic.",
     "acceptance_criteria": [
      "`pytest tests/test_properties.py` runs ≥ 500 examples per property in under 60 s",
      "Hypothesis runs with derandomize=True in CI so failures reproduce",
      "Each property fails on a deliberately injected bug (shown once, then reverted)",
      "A found counter-example is saved as a regular regression test"
     ],
     "subtasks": [
      {
       "id": "E03-S05-T01",
       "title": "Write day strategies",
       "detail": "Hypothesis strategies building valid Day objects from the loaded Factory."
      },
      {
       "id": "E03-S05-T02",
       "title": "Encode invariants",
       "detail": "One test per invariant using the event log."
      },
      {
       "id": "E03-S05-T03",
       "title": "Add factory strategy",
       "detail": "Optionally vary speeds and durations within schema bounds."
      },
      {
       "id": "E03-S05-T04",
       "title": "Configure profiles",
       "detail": "A fast dev profile and a thorough CI profile in conftest.py."
      },
      {
       "id": "E03-S05-T05",
       "title": "Inject bugs",
       "detail": "Prove each property catches its bug class."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E03-S04"
     ],
     "priority": "should",
     "size": "M",
     "estimate": {
      "tokens": 100000,
      "model": "opus",
      "why": "property design and shrinking failures need careful reasoning",
      "effort": "high"
     },
     "tags": [
      "test",
      "sim"
     ],
     "check": "`pytest tests/test_properties.py` passes with the CI profile",
     "status": "todo"
    },
    {
     "id": "E03-S06",
     "title": "Pin golden runs",
     "type": "test",
     "user_story": "As a developer refactoring the engine, I want known days' full results pinned, so that any behaviour change shows up as a readable diff.",
     "description": "Store the event log, score and KPIs of the sample day and 3 more fixed days under oldest-first in tests/golden/*.json. A test compares fresh runs to them; an explicit `--update-golden` flag (or script) regenerates them and prints a summary diff. Later stories (E04 refactor, E02-S07 hook) must keep these green.",
     "acceptance_criteria": [
      "`pytest tests/test_golden.py` passes on a clean tree",
      "Changing one duration in a fixture factory makes the test fail with a diff naming the first differing event",
      "Golden files are regenerated only with the explicit flag, never silently",
      "The README of tests/golden says how and when to update them"
     ],
     "subtasks": [
      {
       "id": "E03-S06-T01",
       "title": "Choose golden days",
       "detail": "The sample day plus 3 days covering light, tight and quantity-2-heavy mixes."
      },
      {
       "id": "E03-S06-T02",
       "title": "Write the comparison",
       "detail": "Load JSON, compare field by field, report the first difference clearly."
      },
      {
       "id": "E03-S06-T03",
       "title": "Add the update flag",
       "detail": "A pytest option or script that rewrites files and prints what changed."
      },
      {
       "id": "E03-S06-T04",
       "title": "Document",
       "detail": "Short tests/golden/README.md: update only with a kb/05 log note."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E03-S03",
      "E02-S06"
     ],
     "priority": "must",
     "size": "S",
     "estimate": {
      "tokens": 40000,
      "model": "sonnet",
      "why": "straightforward test infrastructure",
      "effort": "medium"
     },
     "tags": [
      "test"
     ],
     "check": "`pytest tests/test_golden.py` passes",
     "status": "todo"
    },
    {
     "id": "E03-S07",
     "title": "Report a day's score and KPIs and close Step 3",
     "type": "chore",
     "user_story": "As Leo, I want Step 3 closed with a clear printout and a reviewed diff, so that the score and tests are trusted before policies are compared.",
     "description": "Polish `bikefactory run --kpis` output (score breakdown + KPI table), make sure all tests pass, run the reviewer agent, and close the epic through /work: kb/05 updated, decisions D-entries checked, tag step-3 prepared.",
     "acceptance_criteria": [
      "`pytest -q` shows all tests passing and the line is pasted in kb/05",
      "The reviewer agent's findings are shown and each is fixed or noted as rejected with a reason",
      "kb/05 Now line moves to Step 4 and its first decision (E04-S01)"
     ],
     "subtasks": [
      {
       "id": "E03-S07-T01",
       "title": "Polish output",
       "detail": "Score breakdown on top, then KPIs grouped by orders, machines, workers."
      },
      {
       "id": "E03-S07-T02",
       "title": "Run all checks",
       "detail": "`make check` and paste the summary line."
      },
      {
       "id": "E03-S07-T03",
       "title": "Run the reviewer",
       "detail": "Show findings; fix the accepted ones."
      },
      {
       "id": "E03-S07-T04",
       "title": "Close the epic",
       "detail": "Run the reviewer on the epic, update kb/05 and tag step-3."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E03-S04",
      "E03-S06"
     ],
     "priority": "must",
     "size": "S",
     "estimate": {
      "tokens": 40000,
      "model": "haiku",
      "why": "close-out chore driven by existing skill",
      "effort": "low"
     },
     "tags": [
      "test",
      "docs"
     ],
     "check": "kb/05 Step 3 log has the pytest result line and step-3 tag command",
     "status": "todo"
    }
   ]
  },
  {
   "id": "E04",
   "phase": "M1",
   "title": "Policies & baselines",
   "goal": "Dispatch rules plug into the engine through one policy interface, five classic baselines (FIFO, EDD, SPT, critical ratio, ATC) plus a seeded random policy run on the same day, and a CLI prints them side by side.",
   "showcase_value": "Strong, well-known baselines make every later ML claim credible: the GA, RL and GP are judged against what a real planner would use.",
   "kb_refs": [
    "kb/01 Step 4",
    "kb/03 Q2",
    "kb/03 Q6"
   ],
   "stories": [
    {
     "id": "E04-S01",
     "title": "Decide the shape of the policy interface",
     "type": "decision",
     "user_story": "As Leo, I want one policy interface that rules, the GA, RL and GP can all implement, so that every policy is compared on exactly the same engine.",
     "description": "kb/01 Step 4 asks function vs class. The interface must work for priority rules (EDD, ATC, the GA weighted sum), for an RL agent that picks an index (E13), for evolved formulas (E14) and for explanations ('why this order', E14). It follows E02-S02 (candidates are operations) and E02-S03 (who picks the worker).",
     "acceptance_criteria": [
      "2-3 options are presented with pros, cons and a recommendation, and the session stops for Leo's choice",
      "Leo's choice is written in kb/04-decisions.md with Context, Options, Decision, Why and Revisit if",
      "The decision includes a 10-line code sketch of EDD and the GA weighted sum under the chosen shape"
     ],
     "subtasks": [
      {
       "id": "E04-S01-T01",
       "title": "List consumers",
       "detail": "Write what E06 GA, E13 RL, E14 GP/explanations and E10 API each need from a policy."
      },
      {
       "id": "E04-S01-T02",
       "title": "Sketch EDD and weighted-sum in each option",
       "detail": "5-10 lines each, to compare readability."
      },
      {
       "id": "E04-S01-T03",
       "title": "Stop and wait for Leo",
       "detail": "Present the options in chat and write nothing else until Leo picks one and gives a Why."
      },
      {
       "id": "E04-S01-T04",
       "title": "Record the decision",
       "detail": "Write the D-entry in kb/04 (format at the top of that file) and update kb/03 and kb/05."
      }
     ],
     "decision": {
      "question": "What shape does a dispatch policy have?",
      "options": [
       {
        "label": "A) A plain function: choose(view, candidates) -> candidate",
        "pros": "Smallest; trivial to test; closures carry parameters.",
        "cons": "No place for name, params, reset per day or explanations; RL state needs a wrapper."
       },
       {
        "label": "B) A Protocol/class with name, params, reset(day) and choose(view, candidates)",
        "pros": "Explicit metadata for reports and the API; reset supports stateful policies (RL); easy registry.",
        "cons": "A little more boilerplate per rule."
       },
       {
        "label": "C) A priority index: priority(view, candidate) -> float, engine picks the max with fixed tie-breaks",
        "pros": "Matches EDD, SPT, CR, ATC, weighted sum and GP exactly; per-candidate scores give explanations for free.",
        "cons": "RL that outputs a choice directly needs an adapter; non-index rules are awkward."
       }
      ],
      "recommendation": "B with a PriorityPolicy base implementing C, because index rules stay one-liners and expose scores for explanations, while RL and future policies can implement choose directly.",
      "blocks": [
       "E04-S02"
      ]
     },
     "resolves": [],
     "depends_on": [
      "E02-S03"
     ],
     "priority": "must",
     "size": "S",
     "estimate": {
      "tokens": 40000,
      "model": "opus",
      "why": "interface decision reused by every optimiser",
      "effort": "high"
     },
     "tags": [
      "sim",
      "ml"
     ],
     "check": "kb/04 has the policy-interface D-entry with a Why",
     "status": "todo"
    },
    {
     "id": "E04-S02",
     "title": "Implement the policy interface and a policy registry",
     "type": "feature",
     "user_story": "As a developer, I want the engine to ask a policy which operation goes next, so that adding a rule never touches the engine.",
     "description": "Implement the interface from E04-S01 (e.g. src/bikefactory/policies/base.py) and a read-only DecisionView exposing now, machine, and per-candidate features: deadline, release, processing time here, remaining work, slack (per E02-S02). Add a registry name → factory function, and refactor E02-S05's oldest-first selector into a registered policy. Golden runs from E03-S06 must stay green.",
     "acceptance_criteria": [
      "`pytest tests/test_golden.py` still passes after the refactor",
      "The engine module imports no concrete policy",
      "A policy that tries to mutate the view raises (frozen view test)",
      "`bikefactory policies` lists registered policy names with a one-line description"
     ],
     "subtasks": [
      {
       "id": "E04-S02-T01",
       "title": "Write the base types",
       "detail": "Policy protocol, PriorityPolicy helper, DecisionView and Candidate features."
      },
      {
       "id": "E04-S02-T02",
       "title": "Compute candidate features",
       "detail": "Remaining work and slack from effective durations; no factory constants."
      },
      {
       "id": "E04-S02-T03",
       "title": "Add the registry",
       "detail": "Decorator-based registration with unique names and docstring descriptions."
      },
      {
       "id": "E04-S02-T04",
       "title": "Refactor oldest-first",
       "detail": "Move it to policies/fifo.py and wire the engine to take a Policy."
      },
      {
       "id": "E04-S02-T05",
       "title": "Prove no behaviour change",
       "detail": "Run golden tests and paste the result."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E04-S01",
      "E03-S06"
     ],
     "priority": "must",
     "size": "M",
     "estimate": {
      "tokens": 100000,
      "model": "opus",
      "why": "refactor of the engine seam with no behaviour change",
      "effort": "high"
     },
     "tags": [
      "sim",
      "ml"
     ],
     "check": "`pytest` passes including golden runs, and `bikefactory policies` lists fifo",
     "status": "todo"
    },
    {
     "id": "E04-S03",
     "title": "Make the worker-assignment rule a swappable strategy",
     "type": "feature",
     "user_story": "As a researcher, I want the worker rule separate from the order policy, so that I can test other rules later (E14) without changing baselines.",
     "description": "Extract the E02-S03 worker rule into a WorkerRule strategy with a registry (e.g. fastest_free as default). Add a second simple rule for comparison only if Leo agrees. Results with the default must equal the golden runs.",
     "acceptance_criteria": [
      "The default worker rule reproduces golden runs exactly",
      "A test shows Paint assigned to Ben vs Chloé per the rule when both are free",
      "A test shows Assemble assigned per the rule when Ana and Chloé are both free",
      "Run configs and CLI accept `--worker-rule <name>`"
     ],
     "subtasks": [
      {
       "id": "E04-S03-T01",
       "title": "Extract the strategy",
       "detail": "WorkerRule protocol: choose(view, op, free_eligible_workers) -> worker."
      },
      {
       "id": "E04-S03-T02",
       "title": "Register the default",
       "detail": "Implement the E02-S03 decision as the default rule."
      },
      {
       "id": "E04-S03-T03",
       "title": "Write conflict tests",
       "detail": "Hand-built states where Chloé is wanted at Paint and Assemble."
      },
      {
       "id": "E04-S03-T04",
       "title": "Expose in CLI",
       "detail": "Add --worker-rule to run and compare commands."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E04-S02",
      "E02-S03"
     ],
     "priority": "should",
     "size": "S",
     "estimate": {
      "tokens": 40000,
      "model": "sonnet",
      "why": "clean extraction with targeted tests",
      "effort": "medium"
     },
     "tags": [
      "sim"
     ],
     "check": "`pytest tests/test_worker_rules.py` passes and golden runs are unchanged",
     "status": "todo"
    },
    {
     "id": "E04-S04",
     "title": "Add FIFO and EDD baselines",
     "type": "feature",
     "user_story": "As Leo, I want 'oldest order first' and 'closest deadline first' as named policies, so that the two baselines from kb/01 exist.",
     "description": "FIFO picks the candidate with the earliest release (then order id); EDD picks the earliest deadline (then release, then id). With all orders released at 08:00 FIFO degenerates to order-id order (Q5, decided in E05); note it in the docstring. Both are PriorityPolicy one-liners.",
     "acceptance_criteria": [
      "`bikefactory run --policy edd` runs the sample day and prints a score",
      "A hand-built 3-order day gives the expected order of Cut starts for FIFO and for EDD",
      "Tie-breaking is documented and tested (equal deadlines)",
      "Both policies are deterministic across processes"
     ],
     "subtasks": [
      {
       "id": "E04-S04-T01",
       "title": "Implement FIFO",
       "detail": "Priority = −release, ties by order id."
      },
      {
       "id": "E04-S04-T02",
       "title": "Implement EDD",
       "detail": "Priority = −deadline, ties by release then id."
      },
      {
       "id": "E04-S04-T03",
       "title": "Hand-built tests",
       "detail": "Small days where the two rules produce different sequences."
      },
      {
       "id": "E04-S04-T04",
       "title": "Document the FIFO caveat",
       "detail": "Docstring and docs/policies.md note about release times (Q5)."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E04-S02"
     ],
     "priority": "must",
     "size": "S",
     "estimate": {
      "tokens": 40000,
      "model": "sonnet",
      "why": "small rules with tests",
      "effort": "medium"
     },
     "tags": [
      "sim"
     ],
     "check": "`pytest tests/test_policies_basic.py` passes",
     "status": "todo"
    },
    {
     "id": "E04-S05",
     "title": "Add SPT, critical ratio, ATC and a seeded random policy",
     "type": "feature",
     "user_story": "As a reviewer, I want the standard dispatching rules from the literature, so that the GA is compared against more than two easy rules.",
     "description": "SPT: shortest processing time at this machine. Critical ratio: (deadline − now) / remaining work, smallest first. ATC (apparent tardiness cost): exp(−max(slack, 0) / (k × mean processing time)) / processing time, with k in the data/config file (default 2, never tuned on test days). Random: uniform choice from a seeded numpy Generator passed in, as a lower bound.",
     "acceptance_criteria": [
      "Each rule has a test on a hand-built state where it picks a different candidate than EDD",
      "ATC's k comes from config; changing it changes the choice in a test",
      "The random policy with the same seed gives the same day result; different seeds differ",
      "Critical ratio handles remaining work = 0 and negative slack without dividing by zero"
     ],
     "subtasks": [
      {
       "id": "E04-S05-T01",
       "title": "Implement SPT",
       "detail": "Priority = −processing time here."
      },
      {
       "id": "E04-S05-T02",
       "title": "Implement critical ratio",
       "detail": "Guarded division; overdue candidates first."
      },
      {
       "id": "E04-S05-T03",
       "title": "Implement ATC",
       "detail": "Formula with k and mean processing time from candidates, documented in docs/policies.md."
      },
      {
       "id": "E04-S05-T04",
       "title": "Implement random",
       "detail": "Takes a numpy Generator in reset(day, rng); no global RNG."
      },
      {
       "id": "E04-S05-T05",
       "title": "Contrast tests",
       "detail": "One state per rule where its choice is unique."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E04-S04"
     ],
     "priority": "must",
     "size": "M",
     "estimate": {
      "tokens": 100000,
      "model": "sonnet",
      "why": "known formulas, careful edge cases",
      "effort": "medium"
     },
     "tags": [
      "sim",
      "ml"
     ],
     "check": "`pytest tests/test_policies_classic.py` passes",
     "status": "todo"
    },
    {
     "id": "E04-S06",
     "title": "Compare policies side by side from the CLI",
     "type": "feature",
     "user_story": "As Leo, I want one command that runs all baselines on the same day and prints their scores side by side, so that Step 4's 'done when' is met.",
     "description": "Add `bikefactory compare --day <file> --policies fifo,edd,spt,cr,atc,random --seed 0`: same day and worker rule for every policy, a table of score, on-time count, total tardiness, makespan and utilisation, sorted by score, plus --json output. Multi-day statistics belong to E07; this compares one or a few named days.",
     "acceptance_criteria": [
      "The command prints one row per policy with score and KPIs for the sample day",
      "All rows use the same day; a test asserts the day hash is identical across rows",
      "`--json` writes a list of {policy, params, score, kpis}",
      "kb/05 Step 4 log contains the pasted table"
     ],
     "subtasks": [
      {
       "id": "E04-S06-T01",
       "title": "Add the compare command",
       "detail": "Loop policies, run engine, collect score and KPIs."
      },
      {
       "id": "E04-S06-T02",
       "title": "Format the table",
       "detail": "Aligned columns, best score highlighted with a marker, not colour only."
      },
      {
       "id": "E04-S06-T03",
       "title": "Add JSON output",
       "detail": "Stable key order for snapshot tests."
      },
      {
       "id": "E04-S06-T04",
       "title": "Snapshot test",
       "detail": "Pin the compare output for the sample day."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E04-S05",
      "E03-S03"
     ],
     "priority": "must",
     "size": "S",
     "estimate": {
      "tokens": 40000,
      "model": "sonnet",
      "why": "CLI wiring with a snapshot test",
      "effort": "medium"
     },
     "tags": [
      "sim"
     ],
     "check": "`bikefactory compare --day data/days/sample-day.json` output pasted in kb/05",
     "status": "todo"
    },
    {
     "id": "E04-S07",
     "title": "Add policy contract tests and close Step 4",
     "type": "test",
     "user_story": "As a developer adding a policy later (GA, RL, GP), I want a shared test suite every policy must pass, so that a new policy cannot break the engine's assumptions.",
     "description": "Write a parametrised contract suite run over every registered policy: returns one of the given candidates, never mutates the view, is deterministic given seed, handles a single candidate, works on property-based days from E03-S05. Then close the epic through /work.",
     "acceptance_criteria": [
      "The contract suite runs automatically for every name in the registry",
      "A deliberately bad policy (returns a non-candidate) fails the suite",
      "Reviewer findings are shown and handled; kb/05 Step 4 log has the pytest line",
      "kb/05 Now line moves to the first story of the next step"
     ],
     "subtasks": [
      {
       "id": "E04-S07-T01",
       "title": "Write the contract suite",
       "detail": "tests/test_policy_contract.py parametrised over the registry."
      },
      {
       "id": "E04-S07-T02",
       "title": "Reuse Hypothesis days",
       "detail": "Run each policy on a small set of generated days."
      },
      {
       "id": "E04-S07-T03",
       "title": "Bad-policy check",
       "detail": "A test-only policy proving the suite catches violations."
      },
      {
       "id": "E04-S07-T04",
       "title": "Close the step",
       "detail": "Run the reviewer on the epic and tag step-4."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E04-S06",
      "E03-S05"
     ],
     "priority": "must",
     "size": "S",
     "estimate": {
      "tokens": 40000,
      "model": "sonnet",
      "why": "test suite plus close-out",
      "effort": "medium"
     },
     "tags": [
      "test",
      "sim"
     ],
     "check": "`pytest tests/test_policy_contract.py` passes for all registered policies",
     "status": "todo"
    }
   ]
  },
  {
   "id": "E05",
   "phase": "M1",
   "title": "Day generator & experiment harness",
   "goal": "Any number of seeded, feasible-but-tight factory days can be generated into disjoint train/validation/test sets, and every experiment is run from a config file and logged as one row in results/runs.tsv with its config hash and git SHA.",
   "showcase_value": "Shows the reproducibility discipline of real ML research: seeded data generation, leakage-proof splits and an append-only experiment registry instead of hand-copied numbers.",
   "kb_refs": [
    "kb/01 Step 5",
    "kb/01 Step 6",
    "kb/05 results/runs.tsv columns"
   ],
   "stories": [
    {
     "id": "E05-S01",
     "title": "Decide when orders are released (Q5)",
     "type": "decision",
     "user_story": "As Leo, I want to choose how order release times work, so that 'waiting time' and 'oldest order first' have real content instead of being identical for all 8 orders.",
     "description": "Today all 8 orders implicitly exist at 08:00, which makes the waiting-time feature constant and FIFO degenerate (kb/03 Q5). Present the options for giving each order a release time, how it interacts with the deadline, and where its parameters live in the data file. Do not implement; the generator story (E05-S03) follows the choice.",
     "acceptance_criteria": [
      "Options A-C are presented with pros/cons and one recommendation, then the session stops",
      "Leo's choice is recorded in kb/04 with Why and 'Resolves: Q5'",
      "Q5 is deleted from kb/03",
      "The chosen release-time parameters (e.g. window or rate) exist as named fields in the factory data file, not in code"
     ],
     "subtasks": [
      {
       "id": "E05-S01-T01",
       "title": "Show why FIFO is degenerate now",
       "detail": "Run the oldest-first sim from E02 on the kb/02 day and show that every order has waiting time 0 at 08:00."
      },
      {
       "id": "E05-S01-T02",
       "title": "Write the options",
       "detail": "Describe A/B/C with an example day of 8 orders for each, including what FIFO does differently."
      },
      {
       "id": "E05-S01-T03",
       "title": "Wait for Leo's choice",
       "detail": "Stop after presenting the options; an unanswered proposal stays open, no code is written."
      },
      {
       "id": "E05-S01-T04",
       "title": "Record the decision",
       "detail": "Write the D-00N entry in kb/04-decisions.md with Why and Revisit-if, Resolves: Q5."
      },
      {
       "id": "E05-S01-T05",
       "title": "Clean kb/03",
       "detail": "Delete Q5 from kb/03-open-questions.md and update kb/05-progress.md (board + log)."
      },
      {
       "id": "E05-S01-T06",
       "title": "Put the numbers in data",
       "detail": "Add the release-time fields (e.g. `day_generator.release`) to kb/02-factory-data.json, values chosen by Leo."
      }
     ],
     "decision": {
      "question": "How does each order get a release (arrival) time?",
      "options": [
       {
        "label": "A) All orders released at 08:00 (status quo)",
        "pros": "Simplest; matches kb/01 literally; no new parameters.",
        "cons": "Waiting time is constant so w3 learns nothing and FIFO = arbitrary order; weak baseline story."
       },
       {
        "label": "B) Seeded uniform release over a morning window (e.g. 08:00-12:00), deadline set relative to release",
        "pros": "Easy to explain and plot; FIFO and waiting time become meaningful; one window parameter in data.",
        "cons": "Uniform arrivals are less realistic than a process; window end is an arbitrary choice."
       },
       {
        "label": "C) Poisson arrival process (rate from data) with first orders at 08:00",
        "pros": "Standard in dynamic job-shop literature; scales naturally to bigger factories (E19).",
        "cons": "Order count per day varies unless conditioned to 8; harder to keep days comparable; more parameters to tune."
       }
      ],
      "recommendation": "B, because it gives FIFO and the waiting feature real content with a single readable parameter while keeping exactly 8 orders per day as kb/01 specifies; C can be revisited in E19.",
      "blocks": [
       "E05-S03"
      ]
     },
     "resolves": [
      "Q5"
     ],
     "depends_on": [
      "E02-S05"
     ],
     "priority": "must",
     "size": "S",
     "estimate": {
      "tokens": 40000,
      "model": "opus",
      "why": "architecture/methodology trade-off that shapes later stories",
      "effort": "high"
     },
     "tags": [
      "data",
      "sim"
     ],
     "check": "kb/04 contains the D-entry with 'Resolves: Q5' and `grep -c 'Release times' kb/03-open-questions.md` returns 0",
     "status": "todo"
    },
    {
     "id": "E05-S02",
     "title": "Decide how to make days feasible but tight (Q8)",
     "type": "decision",
     "user_story": "As Leo, I want to choose how random days are made hard but possible, so that policies can actually be told apart instead of all scoring 'all on time' or 'all late'.",
     "description": "kb/03 Q8: 6 City + 6 Kids bikes is about 975 worker-minutes of 1440 available, 12 City bikes about 1220, close to saturation. Present ways to control load and deadline tightness, and how each day gets a load label (light/normal/tight) for stratified evaluation in E07. Do not implement.",
     "acceptance_criteria": [
      "Options A-C are presented with a load calculation for this factory (worker-minutes and Weld/Assemble bottleneck minutes per model)",
      "Leo's choice is recorded in kb/04 with Why and 'Resolves: Q8'",
      "Q8 is deleted from kb/03",
      "The decision states how a day's load stratum (light/normal/tight) is defined"
     ],
     "subtasks": [
      {
       "id": "E05-S02-T01",
       "title": "Compute load bounds",
       "detail": "Using E01's loader and speed semantics, print worker-minutes and per-machine minutes for City and Kids bikes from the data file."
      },
      {
       "id": "E05-S02-T02",
       "title": "Sketch each option on 20 days",
       "detail": "For each option describe the expected range of FIFO on-time rate, so Leo sees the 'flat score' risk."
      },
      {
       "id": "E05-S02-T03",
       "title": "Define the strata",
       "detail": "Propose load-ratio cut points for light/normal/tight as part of each option."
      },
      {
       "id": "E05-S02-T04",
       "title": "Wait for Leo's choice",
       "detail": "Stop after presenting the options; an unanswered proposal stays open, no code is written."
      },
      {
       "id": "E05-S02-T05",
       "title": "Record the decision",
       "detail": "Write the D-00N entry in kb/04-decisions.md with Why and Revisit-if, Resolves: Q8."
      },
      {
       "id": "E05-S02-T06",
       "title": "Clean kb/03",
       "detail": "Delete Q8 from kb/03-open-questions.md and update kb/05-progress.md (board + log)."
      },
      {
       "id": "E05-S02-T07",
       "title": "Put the numbers in data",
       "detail": "Add generator parameters (load band, tightness range, strata cut points) to the data file with Leo's values."
      }
     ],
     "decision": {
      "question": "How does the generator keep deadlines tight but not impossible?",
      "options": [
       {
        "label": "A) Rejection sampling on load: draw model/quantity mixes, keep days whose total worker-minutes lie in a band (e.g. 60-85% of capacity)",
        "pros": "Directly controls the knob Q8 names; simple to test; load label falls out naturally.",
        "cons": "Says nothing about deadlines, so a light day can still have impossible deadlines."
       },
       {
        "label": "B) Load band (A) plus deadlines = release + k x own processing time, k drawn from a tightness range (TWK rule)",
        "pros": "Controls both load and per-order slack; classic in scheduling literature; every order is individually feasible by construction.",
        "cons": "Two parameter groups to tune; k range needs a short calibration run."
       },
       {
        "label": "C) Calibrate on a baseline: keep days where EDD's on-time rate is in [0.3, 0.9]",
        "pros": "Guarantees non-flat scores for at least one policy.",
        "cons": "Couples the test data to a policy, which biases the comparison in its favour; hard to defend in the README."
       }
      ],
      "recommendation": "B, because it is defensible (no policy in the loop), guarantees each order alone can make its deadline, and its load label gives E07 its strata.",
      "blocks": [
       "E05-S03"
      ]
     },
     "resolves": [
      "Q8"
     ],
     "depends_on": [
      "E05-S01",
      "E03-S02"
     ],
     "priority": "must",
     "size": "S",
     "estimate": {
      "tokens": 40000,
      "model": "opus",
      "why": "architecture/methodology trade-off that shapes later stories",
      "effort": "high"
     },
     "tags": [
      "data",
      "ml"
     ],
     "check": "kb/04 contains the D-entry with 'Resolves: Q8'; Q8 absent from kb/03",
     "status": "todo"
    },
    {
     "id": "E05-S03",
     "title": "Build the seeded day generator",
     "type": "feature",
     "user_story": "As a developer, I want `generate_day(seed)` to return a valid day of 8 orders from the data file's generator parameters, so that every experiment can use as many reproducible days as it needs.",
     "description": "Implement the generator chosen in E05-S01/S02 in a module such as `src/<pkg>/days.py`, using `numpy.random.SeedSequence`/`Generator` only (no global RNG). It returns orders (id, model City/Kids, quantity, release, deadline) plus the day's load ratio and stratum, and validates against the E01 order schema. A CLI command prints N days for a seed.",
     "acceptance_criteria": [
      "`generate_day(42)` called twice returns identical orders; a different seed returns a different day",
      "Every generated order is individually feasible: release + its speed-adjusted processing time on Cut/Weld/Paint/Assemble <= deadline",
      "Over 1000 generated days the load ratios stay inside the band from E05-S02 and all three strata occur",
      "No generator parameter is a literal in the code: changing the data file changes the output",
      "CLI `days --seed 42 --n 3` prints 3 days with model, quantity, release, deadline (HH:MM) and stratum"
     ],
     "subtasks": [
      {
       "id": "E05-S03-T01",
       "title": "Load generator params",
       "detail": "Read the `day_generator` section through the E01 loader and validate it (ranges, cut points)."
      },
      {
       "id": "E05-S03-T02",
       "title": "Implement sampling",
       "detail": "Draw mixes, release times and deadlines per the decided rule with one Generator built from the seed."
      },
      {
       "id": "E05-S03-T03",
       "title": "Compute load and stratum",
       "detail": "Compute worker-minutes / capacity per day and assign light/normal/tight from the cut points."
      },
      {
       "id": "E05-S03-T04",
       "title": "Add the CLI command",
       "detail": "Expose `days --seed --n` printing a readable table."
      },
      {
       "id": "E05-S03-T05",
       "title": "Write tests",
       "detail": "Determinism, per-order feasibility, load band over 1000 days, and a 'params from data' test that patches the data file."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E05-S02",
      "E01-S01"
     ],
     "priority": "must",
     "size": "M",
     "estimate": {
      "tokens": 100000,
      "model": "sonnet",
      "why": "well-specified implementation once the rules are decided",
      "effort": "medium"
     },
     "tags": [
      "data",
      "sim",
      "test"
     ],
     "check": "`pytest tests/test_days.py` passes and `days --seed 42 --n 3` prints 3 stratified days",
     "status": "todo"
    },
    {
     "id": "E05-S04",
     "title": "Decide train / validation / test day counts",
     "type": "decision",
     "user_story": "As Leo, I want to choose how many training, validation and test days we use, so that results are statistically meaningful without making a GA run take hours.",
     "description": "kb/01 Step 6 says 'train on 10 days, test on 10 different days'. The ML report recommends a separate validation set for hyper-parameters and >= 200 test days because per-day noise with 8 orders is large. Present the cost (simulations per GA run, measured sim speed from E02) and the expected CI width for each option.",
     "acceptance_criteria": [
      "Each option shows: GA cost in day-simulations (population x generations x train days) and measured seconds per day-simulation",
      "Each option shows the rough width of a paired 95% CI on mean score difference, estimated from 200 pilot days of EDD vs FIFO",
      "Leo's choice is recorded in kb/04 with Why (kb/01 Step 6 decision)",
      "The counts and seed ranges are stored in the experiment config, not in code"
     ],
     "subtasks": [
      {
       "id": "E05-S04-T01",
       "title": "Measure sim speed",
       "detail": "Time 1000 oldest-first day simulations and report ms per day."
      },
      {
       "id": "E05-S04-T02",
       "title": "Pilot the noise",
       "detail": "Run FIFO and EDD on 200 generated days and compute the std of the paired difference."
      },
      {
       "id": "E05-S04-T03",
       "title": "Tabulate the options",
       "detail": "For A/B/C show GA wall time and CI half-width."
      },
      {
       "id": "E05-S04-T04",
       "title": "Wait for Leo's choice",
       "detail": "Stop after presenting the options; an unanswered proposal stays open, no code is written."
      },
      {
       "id": "E05-S04-T05",
       "title": "Record the decision",
       "detail": "Write the D-00N entry in kb/04-decisions.md with Why and Revisit-if."
      },
      {
       "id": "E05-S04-T06",
       "title": "Update progress",
       "detail": "Add the decision to the step's row in kb/05-progress.md and to its log entry."
      },
      {
       "id": "E05-S04-T07",
       "title": "Put the numbers in data",
       "detail": "Record the chosen counts and seed ranges as defaults in the experiment config schema (E05-S06)."
      }
     ],
     "decision": {
      "question": "How many train, validation and test days, from which seed ranges?",
      "options": [
       {
        "label": "A) 10 train / 0 validation / 10 test (kb/01 as written)",
        "pros": "Fastest; matches the original plan exactly.",
        "cons": "A 10-day test set gives CIs too wide to call a win or a tie; hyper-params would be tuned on the test set."
       },
       {
        "label": "B) 10 train / 50 validation / 200 test, disjoint seed ranges",
        "pros": "Same GA cost as A; validation separates tuning from testing; 200 paired days make bootstrap CIs and Wilcoxon meaningful.",
        "cons": "Evaluation of every policy on 250 extra days (cheap with an event engine); two more numbers to justify."
       },
       {
        "label": "C) 30 train / 100 validation / 500 test",
        "pros": "Less overfitting to training days; tighter CIs.",
        "cons": "GA cost 3x A; slower iteration in every later story."
       }
      ],
      "recommendation": "B, because it keeps the GA as cheap as kb/01 (10 fitness days) while giving the evaluation the statistical power the 'honest' claim needs.",
      "blocks": [
       "E05-S05",
       "E06-S05",
       "E07-S01"
      ]
     },
     "resolves": [],
     "depends_on": [
      "E05-S03",
      "E04-S02"
     ],
     "priority": "must",
     "size": "S",
     "estimate": {
      "tokens": 40000,
      "model": "opus",
      "why": "statistical power vs compute trade-off; needs judgement",
      "effort": "high"
     },
     "tags": [
      "ml",
      "data"
     ],
     "check": "kb/04 contains the day-count D-entry and the pilot numbers are in the kb/05 Step 6 log",
     "status": "todo"
    },
    {
     "id": "E05-S05",
     "title": "Create disjoint day sets with a leakage guard",
     "type": "feature",
     "user_story": "As a reviewer of the results, I want train, validation and test days drawn from disjoint seed ranges with a manifest, so that I can trust no test day was ever seen in training.",
     "description": "Build named day sets (`train`, `val`, `test`, plus later `scenario/*`) from seed ranges in the experiment config, using `SeedSequence.spawn` so each day has its own derived seed. Write a manifest (e.g. `results/daysets/<name>.json`) with per-day seed, content hash and stratum. Tests assert the sets are disjoint by seed and by content hash.",
     "acceptance_criteria": [
      "`daysets build` writes three manifests whose sizes match the E05-S04 decision",
      "A test fails if any seed or day-content hash appears in two sets",
      "Re-running `daysets build` produces byte-identical manifests",
      "Each manifest reports the count of light/normal/tight days",
      "Test-set loading goes through one function that logs each access (used later by E07 to count test-set touches)"
     ],
     "subtasks": [
      {
       "id": "E05-S05-T01",
       "title": "Define the dayset config",
       "detail": "Add seed range and size per set to the experiment config schema."
      },
      {
       "id": "E05-S05-T02",
       "title": "Spawn per-day seeds",
       "detail": "Use `SeedSequence(root).spawn(n)` so day k's seed does not depend on how many days are drawn."
      },
      {
       "id": "E05-S05-T03",
       "title": "Write manifests",
       "detail": "Store seed, sha256 of the canonical day JSON and stratum per day."
      },
      {
       "id": "E05-S05-T04",
       "title": "Guard against leakage",
       "detail": "Write tests for disjoint seeds and hashes and for manifest stability."
      },
      {
       "id": "E05-S05-T05",
       "title": "Log test access",
       "detail": "Add `load_dayset('test', purpose=...)` that appends to an access log."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E05-S04"
     ],
     "priority": "must",
     "size": "S",
     "estimate": {
      "tokens": 40000,
      "model": "sonnet",
      "why": "small, mechanical but must be exact",
      "effort": "medium"
     },
     "tags": [
      "data",
      "test"
     ],
     "check": "`pytest tests/test_daysets.py` passes and `daysets build` prints 10/50/200 days (or the chosen counts) with strata counts",
     "status": "todo"
    },
    {
     "id": "E05-S06",
     "title": "Write the experiment config and the runs.tsv registry",
     "type": "feature",
     "user_story": "As Leo, I want every experiment described by a config file and recorded as one row in results/runs.tsv by code, so that each number in the README can be traced back to a run.",
     "description": "Define an experiment config (TOML or YAML, per E00 conventions) holding policy, seeds, day sets, GA params and scenario. Implement an append-only writer for `results/runs.tsv` with exactly the kb/05 columns (date commit run_id policy seed train_days test_days population elite generations mutation scenario train_score test_score_mean test_score_std on_time_rate wall_s status note) and per-run artifacts in `results/runs/<run_id>/` (resolved config, per-day scores). Propose to Leo adding a `config_hash` column; add it only if he agrees.",
     "acceptance_criteria": [
      "Writing a run appends exactly one row with all kb/05 columns in that order; the header is written once",
      "`run_id` is deterministic from config hash + seed, and `commit` is the current git SHA (or 'dirty-<sha>' with uncommitted changes)",
      "The writer refuses to rewrite or delete existing rows (test)",
      "`results/runs/<run_id>/config.resolved.toml` and `per_day.csv` exist after a run",
      "A schema test fails if a column is added or reordered without updating the test and kb/05"
     ],
     "subtasks": [
      {
       "id": "E05-S06-T01",
       "title": "Define the config schema",
       "detail": "Model the experiment config with validation and defaults from E05-S04."
      },
      {
       "id": "E05-S06-T02",
       "title": "Compute hash and run id",
       "detail": "Hash the canonical resolved config; derive run_id from hash and seed."
      },
      {
       "id": "E05-S06-T03",
       "title": "Implement the TSV writer",
       "detail": "Append-only writer with column order taken from one constant matching kb/05."
      },
      {
       "id": "E05-S06-T04",
       "title": "Store run artifacts",
       "detail": "Write resolved config and per-day scores under results/runs/<run_id>/."
      },
      {
       "id": "E05-S06-T05",
       "title": "Test the registry",
       "detail": "Column order, append-only behaviour, dirty-tree commit marker."
      },
      {
       "id": "E05-S06-T06",
       "title": "Ask about config_hash",
       "detail": "Present the extra column to Leo; update kb/05 columns only if accepted."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E05-S05",
      "E03-S02"
     ],
     "priority": "must",
     "size": "M",
     "estimate": {
      "tokens": 100000,
      "model": "sonnet",
      "why": "standard plumbing with a strict schema",
      "effort": "medium"
     },
     "tags": [
      "infra",
      "data",
      "test"
     ],
     "check": "`pytest tests/test_registry.py` passes and a dummy run appends one well-formed row to results/runs.tsv",
     "status": "todo"
    },
    {
     "id": "E05-S07",
     "title": "Run baselines over a day set from one command",
     "type": "feature",
     "user_story": "As a developer, I want `run configs/baselines.toml` to evaluate every baseline policy on a day set and log it, so that the harness is proven end to end before the GA exists.",
     "description": "Implement the experiment runner: load config, build/load day sets, run each policy from E04 (FIFO, EDD and any of SPT/CR/ATC already present) on the same days, write per-day scores and one runs.tsv row per policy. Sequential and deterministic here; E06-S07 adds parallel evaluation. Prints a short summary table.",
     "acceptance_criteria": [
      "`run configs/baselines.toml` on the validation set prints mean score and on-time rate per policy",
      "Every policy is evaluated on exactly the same day ids (asserted in code and tested)",
      "Running the same config twice yields identical per_day.csv files and identical scores",
      "One runs.tsv row per policy is appended with status=ok and wall_s filled",
      "A failing policy writes a row with status=error and the message in note, without stopping the other policies"
     ],
     "subtasks": [
      {
       "id": "E05-S07-T01",
       "title": "Implement the runner",
       "detail": "Loop policies x days through the E02 engine and E03 scoring, collecting per-day KPIs."
      },
      {
       "id": "E05-S07-T02",
       "title": "Add baselines config",
       "detail": "Create configs/baselines.toml targeting the validation set."
      },
      {
       "id": "E05-S07-T03",
       "title": "Print the summary",
       "detail": "Show mean score, on-time rate and tardiness per policy, sorted."
      },
      {
       "id": "E05-S07-T04",
       "title": "Handle errors",
       "detail": "Catch per-policy failures and log them as status=error rows."
      },
      {
       "id": "E05-S07-T05",
       "title": "Test determinism",
       "detail": "Run twice in a test with a small day set and compare outputs."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E05-S06",
      "E04-S02"
     ],
     "priority": "must",
     "size": "M",
     "estimate": {
      "tokens": 100000,
      "model": "sonnet",
      "why": "integration of existing pieces",
      "effort": "medium"
     },
     "tags": [
      "ml",
      "infra",
      "test"
     ],
     "check": "`run configs/baselines.toml` prints a policy table and `pytest tests/test_runner.py` passes",
     "status": "todo"
    }
   ]
  },
  {
   "id": "E06",
   "phase": "M1",
   "title": "Genetic algorithm",
   "goal": "A seeded genetic algorithm learns the 3 dispatch weights (urgency, quick jobs, waiting time) on fixed training days, logs best/mean fitness per generation, runs in parallel, can be resumed from a checkpoint, and records each run in results/runs.tsv.",
   "showcase_value": "A from-scratch, readable, reproducible evolutionary optimizer wired to a real simulator shows algorithmic skill, not just library calls.",
   "kb_refs": [
    "kb/01 Step 5"
   ],
   "stories": [
    {
     "id": "E06-S01",
     "title": "Decide feature definitions and scaling (Q7)",
     "type": "decision",
     "user_story": "As Leo, I want to choose exactly how urgency, quick jobs and waiting time are computed and scaled, so that the 3 learned weights are comparable and explainable.",
     "description": "The three features are in different units (minutes of slack, minutes of work, minutes waited) and must be computed on what E02 decided is scheduled (operation vs order, Q3). Present scaling options, the sign convention (positive weight = 'prefer more urgent / quicker / longer-waiting') and the deterministic tie-break. Do not implement.",
     "acceptance_criteria": [
      "Each option gives the exact formula of all 3 features for an operation waiting at Weld, with a worked example from a real generated day",
      "The sign convention and tie-break (e.g. lowest order id) are stated",
      "Leo's choice is recorded in kb/04 with Why and 'Resolves: Q7'",
      "Q7 is deleted from kb/03",
      "Any scale constants are derived from the data file (e.g. day length 480, max step duration), not typed in"
     ],
     "subtasks": [
      {
       "id": "E06-S01-T01",
       "title": "Read the Q3 decision",
       "detail": "Check E02's decision on what is scheduled and define features on remaining work / slack accordingly."
      },
      {
       "id": "E06-S01-T02",
       "title": "Write a worked example",
       "detail": "Take one decision point from a generated day and compute raw and scaled features for every waiting job."
      },
      {
       "id": "E06-S01-T03",
       "title": "Present the options",
       "detail": "Show A/B/C and what the weights mean under each."
      },
      {
       "id": "E06-S01-T04",
       "title": "Wait for Leo's choice",
       "detail": "Stop after presenting the options; an unanswered proposal stays open, no code is written."
      },
      {
       "id": "E06-S01-T05",
       "title": "Record the decision",
       "detail": "Write the D-00N entry in kb/04-decisions.md with Why and Revisit-if, Resolves: Q7."
      },
      {
       "id": "E06-S01-T06",
       "title": "Clean kb/03",
       "detail": "Delete Q7 from kb/03-open-questions.md and update kb/05-progress.md (board + log)."
      },
      {
       "id": "E06-S01-T07",
       "title": "Put the numbers in data",
       "detail": "If scaling uses constants, name which data-file fields they come from."
      }
     ],
     "decision": {
      "question": "How are the 3 features scaled so the weights are comparable?",
      "options": [
       {
        "label": "A) Per-decision min-max over the jobs currently in the queue",
        "pros": "Scale-free; each feature in [0,1] at every decision.",
        "cons": "Undefined or 0/0 with one waiting job; the same raw value scores differently on different decisions, so weights are harder to explain."
       },
       {
        "label": "B) Fixed scales from the data file (e.g. slack / day length, remaining work / longest route, waiting / day length)",
        "pros": "Deterministic, no state, no leakage; weights have a stable meaning; trivial to explain in the UI.",
        "cons": "Features are not exactly in [0,1] on unusual days (e.g. negative slack); scales change if the factory grows."
       },
       {
        "label": "C) z-score using means/stds computed on training days only",
        "pros": "Statistically clean; equal variance per feature.",
        "cons": "Needs a fitted normaliser stored with the policy and a leakage guard; the scale depends on the training set."
       }
      ],
      "recommendation": "B, because it is deterministic and leak-free by construction and keeps 'w1 x urgency' explainable in E14; negative slack is meaningful (already late) and can stay unclipped.",
      "blocks": [
       "E06-S02"
      ]
     },
     "resolves": [
      "Q7"
     ],
     "depends_on": [
      "E04-S02",
      "E05-S03"
     ],
     "priority": "must",
     "size": "S",
     "estimate": {
      "tokens": 40000,
      "model": "opus",
      "why": "architecture/methodology trade-off that shapes later stories",
      "effort": "high"
     },
     "tags": [
      "ml",
      "data"
     ],
     "check": "kb/04 has the D-entry with 'Resolves: Q7'; Q7 absent from kb/03",
     "status": "todo"
    },
    {
     "id": "E06-S02",
     "title": "Implement the weighted-sum policy",
     "type": "feature",
     "user_story": "As a developer, I want a `WeightedPolicy(w_urgency, w_quick, w_waiting)` that plugs into the E04 policy interface, so that any weight vector can play a full factory day.",
     "description": "Implement the features from E06-S01 in a pure module (e.g. `features.py`) and a policy that scores each waiting job as w1*urgency + w2*quick + w3*waiting and picks the highest with the decided tie-break. Worker choice stays with the E04 worker-assignment rule (Q2). Also expose the per-candidate score breakdown, which E14 explanations will reuse.",
     "acceptance_criteria": [
      "`WeightedPolicy((0,0,0))` falls back to the tie-break and runs a full day without error",
      "If urgency is defined on deadline/slack, `WeightedPolicy((1,0,0))` makes the same choices as EDD or least-slack on 50 validation days (test documents which)",
      "Scaling all weights by a positive constant does not change any decision (test)",
      "`explain(state)` returns each candidate's 3 contributions and total, summing to the score used",
      "Feature scales are read from the data file"
     ],
     "subtasks": [
      {
       "id": "E06-S02-T01",
       "title": "Implement features",
       "detail": "Pure functions of the sim state for urgency, quick, waiting with the decided scaling."
      },
      {
       "id": "E06-S02-T02",
       "title": "Implement the policy",
       "detail": "Score, argmax, deterministic tie-break, through the E04 interface."
      },
      {
       "id": "E06-S02-T03",
       "title": "Expose the breakdown",
       "detail": "Return per-candidate contributions for later explanation and the demo."
      },
      {
       "id": "E06-S02-T04",
       "title": "Test special cases",
       "detail": "Equivalence to EDD/SPT corners, scale invariance, single-job queue."
      },
      {
       "id": "E06-S02-T05",
       "title": "Add a CLI flag",
       "detail": "`simulate --policy weighted --weights 1,0.5,0.2` prints the day result."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E06-S01"
     ],
     "priority": "must",
     "size": "M",
     "estimate": {
      "tokens": 100000,
      "model": "sonnet",
      "why": "clear spec, mostly tests",
      "effort": "medium"
     },
     "tags": [
      "ml",
      "sim",
      "test"
     ],
     "check": "`pytest tests/test_weighted_policy.py` passes and `simulate --policy weighted --weights 1,0,0` prints a day",
     "status": "todo"
    },
    {
     "id": "E06-S03",
     "title": "Decide the fitness function on training days (Q9)",
     "type": "decision",
     "user_story": "As Leo, I want to choose how an individual's fitness is computed over training days, so that the GA does not chase noise or overfit a single day.",
     "description": "kb/03 Q9: a single day overfits; averaging over the same fixed training days for everyone in a generation removes comparison noise. Present the options and how validation days (E05-S04) are used for picking the final individual. Do not implement.",
     "acceptance_criteria": [
      "Options A-C are presented with their effect on noise and overfitting, using the E05-S04 pilot std as a number",
      "The decision states which days fitness uses and how the final individual is selected (last best, or best on validation)",
      "Leo's choice is recorded in kb/04 with Why and 'Resolves: Q9'",
      "Q9 is deleted from kb/03"
     ],
     "subtasks": [
      {
       "id": "E06-S03-T01",
       "title": "Quantify per-day noise",
       "detail": "Show the spread of EDD scores across the training days to motivate averaging."
      },
      {
       "id": "E06-S03-T02",
       "title": "Present the options",
       "detail": "Explain A/B/C with the cost in simulations per generation."
      },
      {
       "id": "E06-S03-T03",
       "title": "Wait for Leo's choice",
       "detail": "Stop after presenting the options; an unanswered proposal stays open, no code is written."
      },
      {
       "id": "E06-S03-T04",
       "title": "Record the decision",
       "detail": "Write the D-00N entry in kb/04-decisions.md with Why and Revisit-if, Resolves: Q9."
      },
      {
       "id": "E06-S03-T05",
       "title": "Clean kb/03",
       "detail": "Delete Q9 from kb/03-open-questions.md and update kb/05-progress.md (board + log)."
      }
     ],
     "decision": {
      "question": "What is an individual's fitness, and how is the final individual chosen?",
      "options": [
       {
        "label": "A) Mean score over all fixed training days, identical for every individual and generation; final = best on validation days among the last generation's elite",
        "pros": "Noise-free ranking inside and across generations; deterministic; validation guards against overfit.",
        "cons": "Can still overfit the fixed training days; cost = train days per evaluation."
       },
       {
        "label": "B) Fresh random subset of training days each generation (same subset for all individuals in that generation)",
        "pros": "Less overfitting to specific days; cheaper per generation.",
        "cons": "Best-so-far fitness is not comparable across generations; convergence chart looks noisy."
       },
       {
        "label": "C) Risk-averse: mean minus lambda x std over the fixed training days",
        "pros": "Rewards robust weights, a nice story for the README.",
        "cons": "Extra hyper-parameter lambda; changes the objective vs the score Leo chose in E03."
       }
      ],
      "recommendation": "A, because it keeps the convergence chart honest and monotone with elitism, and the separate validation days handle overfitting without touching the test set.",
      "blocks": [
       "E06-S05"
      ]
     },
     "resolves": [
      "Q9"
     ],
     "depends_on": [
      "E05-S05",
      "E06-S02"
     ],
     "priority": "must",
     "size": "S",
     "estimate": {
      "tokens": 40000,
      "model": "opus",
      "why": "architecture/methodology trade-off that shapes later stories",
      "effort": "high"
     },
     "tags": [
      "ml",
      "data"
     ],
     "check": "kb/04 has the D-entry with 'Resolves: Q9'; Q9 absent from kb/03",
     "status": "todo"
    },
    {
     "id": "E06-S04",
     "title": "Decide GA hyper-parameters and operators",
     "type": "decision",
     "user_story": "As Leo, I want to choose the population, elite count, generations, operators and weight bounds, so that the GA matches the spirit of kb/01 Step 5 and stays fast.",
     "description": "kb/01 Step 5's decision: population size, how many to keep, mutation amount. kb/02 currently says 100/10/50. Explain selection, crossover and mutation in simple terms (kb/01 prompt), give the budget in day-simulations and wall time measured in E05-S04, and say whether to write a custom GA or use DEAP. Do not implement.",
     "acceptance_criteria": [
      "The session explains selection, crossover and mutation in plain words with a 3-weight example",
      "Each option lists population, elite, generations, selection, crossover, mutation sigma, weight bounds and total day-simulations",
      "Leo's choice is recorded in kb/04 with Why (kb/01 Step 5 decision)",
      "The chosen values are in kb/02-factory-data.json `genetic_algorithm` (or the experiment config), not in code"
     ],
     "subtasks": [
      {
       "id": "E06-S04-T01",
       "title": "Explain the operators",
       "detail": "Plain-language explanation of truncation/tournament selection, blend crossover and Gaussian mutation on (w1, w2, w3)."
      },
      {
       "id": "E06-S04-T02",
       "title": "Cost each option",
       "detail": "Compute population x generations x train days and the expected wall time."
      },
      {
       "id": "E06-S04-T03",
       "title": "Compare custom vs DEAP",
       "detail": "Note seeding, readability and dependency trade-offs."
      },
      {
       "id": "E06-S04-T04",
       "title": "Wait for Leo's choice",
       "detail": "Stop after presenting the options; an unanswered proposal stays open, no code is written."
      },
      {
       "id": "E06-S04-T05",
       "title": "Record the decision",
       "detail": "Write the D-00N entry in kb/04-decisions.md with Why and Revisit-if."
      },
      {
       "id": "E06-S04-T06",
       "title": "Update progress",
       "detail": "Add the decision to the step's row in kb/05-progress.md and to its log entry."
      },
      {
       "id": "E06-S04-T07",
       "title": "Put the numbers in data",
       "detail": "Update the genetic_algorithm block (population, elite_kept, generations, mutation, bounds) with Leo's values."
      }
     ],
     "decision": {
      "question": "Which GA settings and implementation?",
      "options": [
       {
        "label": "A) kb/01 as written: 100 individuals, keep 10 best (truncation + elitism), 50 generations, blend crossover, Gaussian mutation sigma 0.1, weights in [-1, 1]; custom ~80-line GA",
        "pros": "Matches the spec Leo wrote; easy to explain; custom code is trivially seedable and readable.",
        "cons": "50,000 day-simulations per run with 10 train days; probably more budget than 3 weights need."
       },
       {
        "label": "B) Leaner: 40 individuals, tournament k=3, elitism 2, 30 generations, sigma decaying from 0.2 to 0.02; custom GA",
        "pros": "About 4x cheaper, faster iteration, decaying sigma converges cleanly.",
        "cons": "Departs from kb/01; more knobs to explain."
       },
       {
        "label": "C) A's numbers implemented with DEAP (eaMuPlusLambda)",
        "pros": "Battle-tested library, less code, familiar to reviewers.",
        "cons": "Extra dependency; global-random seeding needs care; less 'I built it' value."
       }
      ],
      "recommendation": "A, because it is the spec, its cost is affordable with the event engine, and a custom GA keeps determinism obvious; the E07 ablation will show whether a leaner budget is enough.",
      "blocks": [
       "E06-S05"
      ]
     },
     "resolves": [],
     "depends_on": [
      "E06-S03"
     ],
     "priority": "must",
     "size": "S",
     "estimate": {
      "tokens": 40000,
      "model": "opus",
      "why": "architecture/methodology trade-off that shapes later stories",
      "effort": "high"
     },
     "tags": [
      "ml"
     ],
     "check": "kb/04 has the GA hyper-parameter D-entry and the data/config file holds the values",
     "status": "todo"
    },
    {
     "id": "E06-S05",
     "title": "Implement the GA core",
     "type": "feature",
     "user_story": "As a developer, I want a seeded GA that evolves weight vectors against a fitness function, so that the learning part of the project exists and is testable without the simulator.",
     "description": "Implement `evolve(fitness, config, seed) -> History` (e.g. `src/<pkg>/ga.py`) with the operators decided in E06-S04, one `numpy.random.Generator` derived from the seed, and an `optimize(fitness, budget, seed)` shape that E07's random search / Optuna / CMA-ES ablation can share. History holds per-generation best, mean, std and best weights. Then wire fitness per E06-S03 (mean score over fixed training days via the E05 runner).",
     "acceptance_criteria": [
      "Same seed and config give an identical History (test compares all generations)",
      "With elitism, best fitness never decreases across generations (test)",
      "Mutated weights always stay inside the bounds from the data file (test)",
      "On a toy fitness with a known optimum (e.g. negative distance to (0.7, 0.2, 0.1)) the GA gets within 0.05 in the configured budget (test)",
      "Evaluation count equals population x generations (minus cached elites if caching is used), reported in History"
     ],
     "subtasks": [
      {
       "id": "E06-S05-T01",
       "title": "Implement operators",
       "detail": "Selection, crossover, mutation and elitism per the decision, all drawing from one Generator."
      },
      {
       "id": "E06-S05-T02",
       "title": "Implement the loop",
       "detail": "Initialise, evaluate, select, breed, record history; stop at the generation limit."
      },
      {
       "id": "E06-S05-T03",
       "title": "Define the optimizer signature",
       "detail": "`optimize(fitness, budget, seed)` returning best weights and history, reused by E07-S05."
      },
      {
       "id": "E06-S05-T04",
       "title": "Wire the simulator fitness",
       "detail": "Mean score of WeightedPolicy over the fixed training days per E06-S03."
      },
      {
       "id": "E06-S05-T05",
       "title": "Write unit tests",
       "detail": "Determinism, monotone best, bounds, toy-optimum convergence."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E06-S04",
      "E05-S07"
     ],
     "priority": "must",
     "size": "L",
     "estimate": {
      "tokens": 200000,
      "model": "opus",
      "why": "algorithm core where subtle seeding/elitism bugs hide",
      "effort": "high"
     },
     "tags": [
      "ml",
      "test"
     ],
     "check": "`pytest tests/test_ga.py` passes, including the toy-optimum and determinism tests",
     "status": "todo"
    },
    {
     "id": "E06-S06",
     "title": "Train from the CLI with a convergence log and chart",
     "type": "feature",
     "user_story": "As Leo, I want `train configs/ga.toml` to print the best score per generation and save a convergence chart, so that I can see the best score go up (kb/01 Step 5 'done when').",
     "description": "CLI command that runs the GA on the training day set, prints one line per generation (gen, best, mean, best weights), writes `history.csv` and `convergence.png` (best, mean, mean +/- std band) into `results/runs/<run_id>/`, selects the final individual on validation days per E06-S03 and appends one runs.tsv row with train_score and validation score in note. The test set is not touched.",
     "acceptance_criteria": [
      "`train configs/ga.toml` prints 50 generation lines (or the configured number) and best score in the last line is higher than in the first",
      "results/runs/<run_id>/ contains history.csv, convergence.png and best_weights.json",
      "One runs.tsv row is appended with population, elite, generations, mutation, train_score filled and test columns empty",
      "The test day set's access log shows no access from training",
      "Ctrl-C stops cleanly and writes status=interrupted"
     ],
     "subtasks": [
      {
       "id": "E06-S06-T01",
       "title": "Add the train command",
       "detail": "Parse config, build fitness, call evolve, stream per-generation lines."
      },
      {
       "id": "E06-S06-T02",
       "title": "Save history and chart",
       "detail": "Write history.csv and a matplotlib convergence.png with best, mean and band."
      },
      {
       "id": "E06-S06-T03",
       "title": "Select on validation",
       "detail": "Evaluate the final elite on validation days and keep the best."
      },
      {
       "id": "E06-S06-T04",
       "title": "Log the run",
       "detail": "Append the runs.tsv row through the E05 registry."
      },
      {
       "id": "E06-S06-T05",
       "title": "Smoke test",
       "detail": "Run a 5x5 GA on 2 days in a test and check the artifacts exist."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E06-S05"
     ],
     "priority": "must",
     "size": "M",
     "estimate": {
      "tokens": 100000,
      "model": "sonnet",
      "why": "CLI and artifact plumbing around the core",
      "effort": "medium"
     },
     "tags": [
      "ml",
      "infra"
     ],
     "check": "`train configs/ga.toml` output shows best score rising and `pytest tests/test_train_cli.py` passes",
     "status": "todo"
    },
    {
     "id": "E06-S07",
     "title": "Evaluate in parallel and resume from checkpoints",
     "type": "feature",
     "user_story": "As a developer, I want population evaluation to use all CPU cores and runs to resume after interruption, so that multi-seed studies and ablations in E07 finish in minutes.",
     "description": "Add a process-pool evaluator that maps individuals x days to workers and gathers results in a fixed order so outputs stay bit-identical to the sequential path. Write a checkpoint each generation (population, history, RNG state) and a `--resume <run_id>` flag. Record evaluations per second in the run artifacts as a first performance number (E19 builds on it).",
     "acceptance_criteria": [
      "Parallel and sequential evaluation give identical History for the same seed (test with 2 workers)",
      "Killing a run at generation k and resuming gives the same final History as an uninterrupted run (test)",
      "With 4 cores a 100x50x10 run is at least 2.5x faster than sequential (measured, printed)",
      "Checkpoints are written atomically (temp file + rename) and contain the RNG bit-generator state",
      "`--workers 1` forces the sequential path"
     ],
     "subtasks": [
      {
       "id": "E06-S07-T01",
       "title": "Build the pool evaluator",
       "detail": "ProcessPoolExecutor with ordered gathering and per-task derived seeds only if the sim is stochastic."
      },
      {
       "id": "E06-S07-T02",
       "title": "Checkpoint each generation",
       "detail": "Serialise population, history and Generator.bit_generator.state atomically."
      },
      {
       "id": "E06-S07-T03",
       "title": "Implement resume",
       "detail": "Restore state and continue; refuse if the config hash differs."
      },
      {
       "id": "E06-S07-T04",
       "title": "Measure speed",
       "detail": "Print evaluations/second and speed-up vs sequential."
      },
      {
       "id": "E06-S07-T05",
       "title": "Test equivalence",
       "detail": "Parallel = sequential and resume = uninterrupted tests."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E06-S06"
     ],
     "priority": "should",
     "size": "M",
     "estimate": {
      "tokens": 100000,
      "model": "sonnet",
      "why": "known patterns, but determinism must be verified carefully",
      "effort": "medium"
     },
     "tags": [
      "ml",
      "perf",
      "test"
     ],
     "check": "`pytest tests/test_ga_parallel.py` passes and `train --workers 4` prints the measured speed-up",
     "status": "todo"
    },
    {
     "id": "E06-S08",
     "title": "Pin a GA golden run and a planted-weights test",
     "type": "test",
     "user_story": "As a maintainer, I want a golden GA run and a test where the right answer is known, so that later refactors (E19 performance, E10 service layer) cannot silently change what the GA learns.",
     "description": "Add a small pinned configuration (e.g. 20 individuals x 10 generations x 3 days, seed 7) whose best weights and score are stored as a golden file and compared exactly. Add a planted-weights test: build days where EDD is provably optimal (all on time only in deadline order) and check the GA's learned weights rank jobs like EDD. Document both in docs/optimizer-card.md (purpose, assumptions, limits; a kb/05 trigger for Step 9).",
     "acceptance_criteria": [
      "`pytest tests/test_ga_golden.py` compares the pinned run to a stored golden JSON and passes",
      "An intentional change to mutation sigma makes the golden test fail with a readable diff",
      "The planted-weights test passes: learned weights reproduce EDD's choices on the constructed days",
      "Regenerating the golden file needs an explicit `--update-golden` flag",
      "docs/optimizer-card.md states what the GA optimises, on which days, and its known limits"
     ],
     "subtasks": [
      {
       "id": "E06-S08-T01",
       "title": "Choose the pinned config",
       "detail": "Small enough to run in under 5 seconds in CI."
      },
      {
       "id": "E06-S08-T02",
       "title": "Write the golden test",
       "detail": "Store best weights, best score and per-generation best; compare exactly."
      },
      {
       "id": "E06-S08-T03",
       "title": "Construct planted days",
       "detail": "Build days where only deadline order makes everything on time."
      },
      {
       "id": "E06-S08-T04",
       "title": "Add the update flag",
       "detail": "pytest option to rewrite the golden file deliberately."
      },
      {
       "id": "E06-S08-T05",
       "title": "Write the optimizer card",
       "detail": "Short doc: objective, data, hyper-params, determinism, limits."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E06-S06"
     ],
     "priority": "should",
     "size": "S",
     "estimate": {
      "tokens": 40000,
      "model": "sonnet",
      "why": "test authoring with a clear target",
      "effort": "medium"
     },
     "tags": [
      "test",
      "ml",
      "docs"
     ],
     "check": "`pytest tests/test_ga_golden.py` passes in under 10 s",
     "status": "todo"
    }
   ]
  },
  {
   "id": "E07",
   "phase": "M1",
   "title": "Honest evaluation",
   "goal": "The GA and every baseline are compared on the same held-out test days with paired bootstrap CIs, Wilcoxon tests, win/tie/loss counts, multi-seed spread, load strata and an equal-budget optimizer ablation, all rendered into an auto-generated results report.",
   "showcase_value": "Reporting ties and confidence intervals instead of a cherry-picked win is the strongest signal of scientific maturity a portfolio can give.",
   "kb_refs": [
    "kb/01 Step 6"
   ],
   "stories": [
    {
     "id": "E07-S01",
     "title": "Evaluate policies on held-out test days",
     "type": "feature",
     "user_story": "As Leo, I want one command that scores the trained GA and the simple rules on test days it never saw, so that I get the kb/01 Step 6 table: AI vs oldest first vs closest deadline first.",
     "description": "Implement `evaluate configs/eval.toml`: loads a trained GA run's best_weights.json plus FIFO, EDD and the other E04 baselines, runs all of them on exactly the same test days (through the logged test-set loader from E05-S05) and writes a long-format per-day table (day_id, seed, stratum, policy, score, on_time, tardiness, makespan). Prints the mean table and appends runs.tsv rows with test_score_mean, test_score_std and on_time_rate.",
     "acceptance_criteria": [
      "The printed table has one row per policy with mean score, std, on-time rate and mean tardiness on the test set",
      "A test asserts every policy has the same set of day_ids in the per-day table",
      "The test-set access log gains exactly one entry tagged with the eval run_id",
      "Rerunning gives an identical per-day table",
      "runs.tsv rows for this evaluation carry test_days equal to the test-set size"
     ],
     "subtasks": [
      {
       "id": "E07-S01-T01",
       "title": "Load policies",
       "detail": "Build baselines from E04 and WeightedPolicy from a run's best_weights.json."
      },
      {
       "id": "E07-S01-T02",
       "title": "Run the evaluation",
       "detail": "Policies x test days through the runner, collecting per-day KPIs."
      },
      {
       "id": "E07-S01-T03",
       "title": "Write the per-day table",
       "detail": "Long-format CSV in results/runs/<run_id>/per_day.csv."
      },
      {
       "id": "E07-S01-T04",
       "title": "Print and log",
       "detail": "Mean table to stdout and runs.tsv rows through the registry."
      },
      {
       "id": "E07-S01-T05",
       "title": "Test same-days invariant",
       "detail": "Fail if any policy misses or adds a day."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E06-S06",
      "E05-S05"
     ],
     "priority": "must",
     "size": "M",
     "estimate": {
      "tokens": 100000,
      "model": "sonnet",
      "why": "integration on top of the runner",
      "effort": "medium"
     },
     "tags": [
      "ml",
      "test"
     ],
     "check": "`evaluate configs/eval.toml` prints the AI vs FIFO vs EDD table and `pytest tests/test_evaluate.py` passes",
     "status": "todo"
    },
    {
     "id": "E07-S02",
     "title": "Add paired statistics: bootstrap CI, Wilcoxon, win/tie/loss",
     "type": "feature",
     "user_story": "As a reader of the results, I want every 'AI vs rule' comparison backed by paired statistics, so that I know whether a difference is real or noise.",
     "description": "Implement a stats module over the per-day table: per-day paired difference vs a reference policy, mean difference with a seeded bootstrap 95% CI (10,000 resamples), Wilcoxon signed-rank p-value (scipy), win/tie/loss counts with the tie rule from E07-S03 (exact equality until then), and Holm correction when comparing more than two policies. Output a comparison table.",
     "acceptance_criteria": [
      "`compare --ref EDD` prints, per policy: mean diff, 95% CI, Wilcoxon p, Holm-adjusted p, wins/ties/losses",
      "Bootstrap with the same seed returns the same CI (test)",
      "On synthetic data with a known shift of +5 and 1000 days, the CI contains 5 and excludes 0 (test)",
      "On two identical policies all days are ties, the CI is [0, 0] and the Wilcoxon call does not crash (test)",
      "Wilcoxon p matches scipy.stats.wilcoxon on a fixed vector (test)"
     ],
     "subtasks": [
      {
       "id": "E07-S02-T01",
       "title": "Compute paired differences",
       "detail": "Join per-day rows by day_id against the reference policy."
      },
      {
       "id": "E07-S02-T02",
       "title": "Implement the bootstrap",
       "detail": "Seeded percentile bootstrap of the mean difference, 10k resamples, vectorised."
      },
      {
       "id": "E07-S02-T03",
       "title": "Add Wilcoxon and Holm",
       "detail": "scipy.stats.wilcoxon with zero-difference handling; Holm step-down for multiple policies."
      },
      {
       "id": "E07-S02-T04",
       "title": "Count win/tie/loss",
       "detail": "Use a tie tolerance parameter, default 0, from the eval config."
      },
      {
       "id": "E07-S02-T05",
       "title": "Test the statistics",
       "detail": "Known shift, identical policies, scipy reference, determinism."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E07-S01"
     ],
     "priority": "must",
     "size": "M",
     "estimate": {
      "tokens": 100000,
      "model": "opus",
      "why": "statistics where small mistakes give false claims",
      "effort": "high"
     },
     "tags": [
      "ml",
      "test"
     ],
     "check": "`pytest tests/test_stats.py` passes and `compare --ref EDD` prints the comparison table",
     "status": "todo"
    },
    {
     "id": "E07-S03",
     "title": "Decide policy expressiveness and how ties are reported (Q6)",
     "type": "decision",
     "user_story": "As Leo, I want to decide whether the GA keeps only 3 weights or also gets a richer variant, and what counts as a tie, so that the result is honest even if the AI only matches EDD.",
     "description": "kb/03 Q6: EDD is a special case of the 3-weight policy (urgency only), so the GA can match it but may barely beat it. With the first E07-S01/S02 results in hand, present the options: report the tie as is, add a richer named variant (e.g. with slack = deadline - now - remaining work, and remaining work) evaluated next to the original, or replace the features. Also decide the tie tolerance used in win/tie/loss.",
     "acceptance_criteria": [
      "The current GA vs EDD result (mean diff, CI, win/tie/loss) is shown as the motivation",
      "Options A-C are presented, each stating which policies appear in the final table",
      "The tie rule (exact equality or a tolerance in score points) is part of the decision",
      "Leo's choice is recorded in kb/04 with Why and 'Resolves: Q6'; Q6 deleted from kb/03",
      "If a variant is chosen, its features are named and defined from data, not hard-coded"
     ],
     "subtasks": [
      {
       "id": "E07-S03-T01",
       "title": "Show the first result",
       "detail": "Paste the E07-S02 comparison of GA-3 vs EDD and FIFO on the test set."
      },
      {
       "id": "E07-S03-T02",
       "title": "Present the options",
       "detail": "Write A/B/C with the expected effect on the table and the README story."
      },
      {
       "id": "E07-S03-T03",
       "title": "Propose tie tolerance",
       "detail": "Show how win/tie/loss changes at tolerance 0, 1 and 10 points."
      },
      {
       "id": "E07-S03-T04",
       "title": "Wait for Leo's choice",
       "detail": "Stop after presenting the options; an unanswered proposal stays open, no code is written."
      },
      {
       "id": "E07-S03-T05",
       "title": "Record the decision",
       "detail": "Write the D-00N entry in kb/04-decisions.md with Why and Revisit-if, Resolves: Q6."
      },
      {
       "id": "E07-S03-T06",
       "title": "Clean kb/03",
       "detail": "Delete Q6 from kb/03-open-questions.md and update kb/05-progress.md (board + log)."
      },
      {
       "id": "E07-S03-T07",
       "title": "Put the numbers in data",
       "detail": "Write the tie tolerance into the eval config defaults."
      }
     ],
     "decision": {
      "question": "Does the GA get more expressive features, and what is a tie?",
      "options": [
       {
        "label": "A) Keep 3 weights only; report ties and losses as they are",
        "pros": "Pure to kb/01; simplest; the honest tie is itself the finding.",
        "cons": "If GA-3 ties EDD on most days the README headline is weak."
       },
       {
        "label": "B) Keep GA-3 and add a named GA-5 variant (+ slack, + remaining work), both in every table",
        "pros": "Keeps the original result visible and gives the learner room to beat EDD/ATC on tight days; good ablation story.",
        "cons": "One more feature implementation and training run; more rows to explain."
       },
       {
        "label": "C) Replace the 3 features by slack-based ones (slack, remaining work, waiting)",
        "pros": "Likely stronger single policy; still 3 weights.",
        "cons": "Changes the kb/01 spec; loses the 'AI contains EDD' explanation; earlier runs no longer comparable."
       }
      ],
      "recommendation": "B, because it never hides the spec result and turns Q6 into a measured question; tie tolerance = exact equality on score, since scores are deterministic.",
      "blocks": [
       "E07-S04"
      ]
     },
     "resolves": [
      "Q6"
     ],
     "depends_on": [
      "E07-S02"
     ],
     "priority": "must",
     "size": "S",
     "estimate": {
      "tokens": 40000,
      "model": "opus",
      "why": "architecture/methodology trade-off that shapes later stories",
      "effort": "high"
     },
     "tags": [
      "ml"
     ],
     "check": "kb/04 has the D-entry with 'Resolves: Q6'; Q6 absent from kb/03",
     "status": "todo"
    },
    {
     "id": "E07-S04",
     "title": "Train 5+ GA seeds and report median and spread",
     "type": "feature",
     "user_story": "As a skeptical reviewer, I want the GA trained with at least 5 seeds and reported by median and spread, so that the result is not one lucky run.",
     "description": "Add a `study` command that trains the GA (and the E07-S03 variant if chosen) with N >= 5 seeds, evaluates each on the same test days and reports median, IQR and min/max of test score and on-time rate, plus how much the learned weights vary across seeds. Every seed is one runs.tsv row; no best-seed selection on the test set.",
     "acceptance_criteria": [
      "`study configs/ga_seeds.toml` trains 5 seeds and prints median, IQR and min-max of test score per GA variant",
      "The report uses all seeds; a test checks no seed is dropped",
      "A weight-spread table (per weight: median and range across seeds) is printed and saved",
      "A box/strip plot of test score per seed vs baselines is saved as PNG",
      "Each seed has its own runs.tsv row with status ok"
     ],
     "subtasks": [
      {
       "id": "E07-S04-T01",
       "title": "Implement the study command",
       "detail": "Loop seeds, call train and evaluate, collect results."
      },
      {
       "id": "E07-S04-T02",
       "title": "Implement the GA variant",
       "detail": "If Leo chose B in E07-S03, add the extra features to the features module and a GA-5 config."
      },
      {
       "id": "E07-S04-T03",
       "title": "Aggregate across seeds",
       "detail": "Median, IQR, min-max of test score; spread of weights."
      },
      {
       "id": "E07-S04-T04",
       "title": "Plot seeds vs baselines",
       "detail": "Strip plot with one dot per seed and baseline lines."
      },
      {
       "id": "E07-S04-T05",
       "title": "Test aggregation",
       "detail": "Small fake results check medians and that no seed is filtered."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E07-S03",
      "E06-S07"
     ],
     "priority": "must",
     "size": "M",
     "estimate": {
      "tokens": 100000,
      "model": "sonnet",
      "why": "orchestration plus a small feature addition",
      "effort": "medium"
     },
     "tags": [
      "ml"
     ],
     "check": "`study configs/ga_seeds.toml` prints median/IQR over 5 seeds and the strip plot exists",
     "status": "todo"
    },
    {
     "id": "E07-S05",
     "title": "Run the equal-budget optimizer ablation",
     "type": "feature",
     "user_story": "As an ML engineer reading the repo, I want the GA compared with random search, Optuna TPE and CMA-ES at the same number of evaluations, so that I know whether a GA was actually needed.",
     "description": "Implement random search, an Optuna TPE adapter (sequential, seeded sampler for determinism) and a CMA-ES adapter (`cma` library) behind the `optimize(fitness, budget, seed)` signature from E06-S05. Run each with the same evaluation budget (the GA's population x generations) and the same 5 seeds, evaluate on the same test days and report median/spread plus paired stats vs the GA. Expect ties; say so.",
     "acceptance_criteria": [
      "All four optimizers run through one interface and each reports exactly the configured number of fitness evaluations",
      "Optuna runs are reproducible: same seed gives the same best weights (test, n_jobs=1)",
      "A table shows per optimizer: median test score, IQR, paired diff vs GA with CI, win/tie/loss",
      "A best-so-far vs evaluations chart overlays the 4 optimizers (median across seeds)",
      "Optuna and cma are optional dependencies; the core install does not need them"
     ],
     "subtasks": [
      {
       "id": "E07-S05-T01",
       "title": "Implement random search",
       "detail": "Uniform sampling inside the weight bounds from the data file."
      },
      {
       "id": "E07-S05-T02",
       "title": "Add the Optuna adapter",
       "detail": "TPESampler(seed), sequential trials, budget = evaluations."
      },
      {
       "id": "E07-S05-T03",
       "title": "Add the CMA-ES adapter",
       "detail": "cma.CMAEvolutionStrategy with seed, bounds and population matched to budget."
      },
      {
       "id": "E07-S05-T04",
       "title": "Run the ablation",
       "detail": "configs/ablation.toml: 4 optimizers x 5 seeds, same train/test days."
      },
      {
       "id": "E07-S05-T05",
       "title": "Report and plot",
       "detail": "Ablation table with paired stats and the best-so-far curve."
      },
      {
       "id": "E07-S05-T06",
       "title": "Test budget accounting",
       "detail": "Each optimizer stops at exactly the budget."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E07-S04"
     ],
     "priority": "should",
     "size": "L",
     "estimate": {
      "tokens": 200000,
      "model": "sonnet",
      "why": "adapters over known libraries; stats already exist",
      "effort": "medium"
     },
     "tags": [
      "ml",
      "perf"
     ],
     "check": "`ablation configs/ablation.toml` prints the 4-optimizer table and `pytest tests/test_optimizers.py` passes",
     "status": "todo"
    },
    {
     "id": "E07-S06",
     "title": "Stratify results by load and test robustness",
     "type": "feature",
     "user_story": "As Leo, I want results split into light, normal and tight days and checked on a shifted day mix, so that I can show where the AI helps and where it does not.",
     "description": "Extend the comparison output with per-stratum rows (light/normal/tight from E05) including CIs and win/tie/loss per stratum. Add a shifted test set (e.g. City-heavy mix or tighter deadlines via a generator-parameter override) that training never saw, and report each policy's drop from the normal test set.",
     "acceptance_criteria": [
      "`compare --by stratum` prints one block per stratum with n days, mean diff, CI and win/tie/loss",
      "Strata with fewer than 20 days are flagged as 'too few days' instead of showing a CI",
      "A `test_shifted` day set is built from a parameter override and is disjoint from train/val/test (leakage test)",
      "A robustness table shows each policy's score on test vs test_shifted",
      "All numbers come from per-day tables of logged runs"
     ],
     "subtasks": [
      {
       "id": "E07-S06-T01",
       "title": "Group by stratum",
       "detail": "Run the E07-S02 stats per stratum."
      },
      {
       "id": "E07-S06-T02",
       "title": "Guard small strata",
       "detail": "Minimum-n rule with a clear message."
      },
      {
       "id": "E07-S06-T03",
       "title": "Build the shifted set",
       "detail": "Generator override in config, own seed range, manifest and leakage test."
      },
      {
       "id": "E07-S06-T04",
       "title": "Report robustness",
       "detail": "Table and short text: drop per policy."
      },
      {
       "id": "E07-S06-T05",
       "title": "Test grouping",
       "detail": "Synthetic per-day table with known per-stratum means."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E07-S04"
     ],
     "priority": "should",
     "size": "M",
     "estimate": {
      "tokens": 100000,
      "model": "sonnet",
      "why": "extensions of existing stats",
      "effort": "medium"
     },
     "tags": [
      "ml",
      "data"
     ],
     "check": "`compare --by stratum` prints three strata blocks and `pytest tests/test_strata.py` passes",
     "status": "todo"
    },
    {
     "id": "E07-S07",
     "title": "Generate the results report from runs.tsv",
     "type": "feature",
     "user_story": "As Leo, I want `report` to rebuild a markdown results report from logged runs, so that the README and docs never contain hand-typed numbers.",
     "description": "Implement a report generator that reads results/runs.tsv and the per-run artifacts and writes `docs/results.md` (suggested location; reports/ is for background research) with: the headline table (policy, mean score, CI vs EDD, on-time rate, win/tie/loss), seed spread, ablation, strata, robustness, convergence and strip plots, and a 'how to reproduce' block with run_ids and the command. Ties are stated in words. A placeholder column notes 'optimality gap: see E12' without computing it.",
     "acceptance_criteria": [
      "`report` writes docs/results.md and its images; running it twice produces byte-identical output",
      "Every number in the report has its run_id next to it or in its table caption",
      "The headline table is also written as a standalone markdown snippet that E09's README includes",
      "If any GA variant ties EDD on the majority of days, the report says so in a sentence",
      "A test builds a report from a fixture runs.tsv and compares it to a golden markdown file"
     ],
     "subtasks": [
      {
       "id": "E07-S07-T01",
       "title": "Read the registry",
       "detail": "Load runs.tsv and the referenced per-day tables, failing loudly on a missing artifact."
      },
      {
       "id": "E07-S07-T02",
       "title": "Render tables",
       "detail": "Headline, seeds, ablation, strata, robustness as markdown with captions and run_ids."
      },
      {
       "id": "E07-S07-T03",
       "title": "Render figures",
       "detail": "Convergence, seed strip plot, ablation curve to docs/img/."
      },
      {
       "id": "E07-S07-T04",
       "title": "Write the narrative lines",
       "detail": "Templated sentences for wins, ties and losses based on the stats."
      },
      {
       "id": "E07-S07-T05",
       "title": "Export the README snippet",
       "detail": "docs/results-table.md for E09."
      },
      {
       "id": "E07-S07-T06",
       "title": "Golden test",
       "detail": "Fixture registry -> golden report comparison."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E07-S05",
      "E07-S06"
     ],
     "priority": "must",
     "size": "M",
     "estimate": {
      "tokens": 100000,
      "model": "sonnet",
      "why": "templated generation with a golden test",
      "effort": "medium"
     },
     "tags": [
      "docs",
      "ml",
      "test"
     ],
     "check": "`report` regenerates docs/results.md identically and `pytest tests/test_report.py` passes",
     "status": "todo"
    }
   ]
  },
  {
   "id": "E08",
   "phase": "M1",
   "title": "What-if scenarios",
   "goal": "Scenarios are data files that patch a day or the factory (Weld down 2 h, Chloé sick, City x2 rush order), the engine supports them, and a what-if command shows before/after impact per policy over many held-out days, with the trained AI reused and retrained as decided.",
   "showcase_value": "Turns the simulator into a decision tool a manager would use, which is the actual point of a digital twin.",
   "kb_refs": [
    "kb/01 Step 7"
   ],
   "stories": [
    {
     "id": "E08-S01",
     "title": "Decide the scenario format",
     "type": "decision",
     "user_story": "As Leo, I want to choose how a scenario describes a change to the factory or the day, so that scenarios are readable files that the CLI, the demo and later the web scenario builder (E11) can all use.",
     "description": "kb/01 Step 7's decision: 'how a scenario changes the factory (small patch on config)'. Two of the three scenarios are time-bound events (Weld down from a time, a rush order arriving at a time), which a pure config patch cannot express. Present the options with the three kb/01 scenarios written out in each format.",
     "acceptance_criteria": [
      "Each option shows all three kb/01 scenarios written in that format",
      "Each option says how it handles time-bound events and how it is validated",
      "Leo's choice is recorded in kb/04 with Why (kb/01 Step 7 decision)",
      "The decision names where scenario files live (e.g. scenarios/*.json)"
     ],
     "subtasks": [
      {
       "id": "E08-S01-T01",
       "title": "Write the three scenarios per option",
       "detail": "Weld down 120 min, Chloé absent, City x2 due 3 h after arrival, in A, B and C."
      },
      {
       "id": "E08-S01-T02",
       "title": "Assess forward use",
       "detail": "Note how each option maps to E10 API payloads and E11 scenario cards."
      },
      {
       "id": "E08-S01-T03",
       "title": "Wait for Leo's choice",
       "detail": "Stop after presenting the options; an unanswered proposal stays open, no code is written."
      },
      {
       "id": "E08-S01-T04",
       "title": "Record the decision",
       "detail": "Write the D-00N entry in kb/04-decisions.md with Why and Revisit-if."
      },
      {
       "id": "E08-S01-T05",
       "title": "Update progress",
       "detail": "Add the decision to the step's row in kb/05-progress.md and to its log entry."
      }
     ],
     "decision": {
      "question": "How is a scenario represented?",
      "options": [
       {
        "label": "A) JSON Patch (RFC 6902) on the factory data file",
        "pros": "A standard; generic; no new schema.",
        "cons": "Cannot express 'from 10:00 for 120 min' without engine fields; paths like /workers/Chloé are brittle; unreadable in a UI."
       },
       {
        "label": "B) Typed list of change events validated by a schema, e.g. {type: machine_down, machine: weld, start: 10:00, minutes: 120}, {type: worker_absent, worker: Chloé}, {type: add_order, ...}",
        "pros": "Readable; time-bound by design; each type maps 1:1 to a UI card and an API payload; easy to validate.",
        "cons": "Each new scenario type needs engine support and a schema entry."
       },
       {
        "label": "C) Python functions that mutate the day/factory",
        "pros": "Maximum flexibility, no schema.",
        "cons": "Not data: cannot be saved, shared, sent over an API or edited in a UI; harder to keep deterministic."
       }
      ],
      "recommendation": "B, because two of three kb/01 scenarios are time-bound events and the same typed events become the E10 API body and E11 scenario cards without translation.",
      "blocks": [
       "E08-S05",
       "E08-S06"
      ]
     },
     "resolves": [],
     "depends_on": [
      "E02-S05",
      "E05-S03"
     ],
     "priority": "must",
     "size": "S",
     "estimate": {
      "tokens": 40000,
      "model": "opus",
      "why": "architecture/methodology trade-off that shapes later stories",
      "effort": "high"
     },
     "tags": [
      "sim",
      "data"
     ],
     "check": "kb/04 has the scenario-format D-entry",
     "status": "todo"
    },
    {
     "id": "E08-S02",
     "title": "Decide breakdown semantics (Q11)",
     "type": "decision",
     "user_story": "As Leo, I want to choose what happens to a job on Weld when the machine stops, and when the 2-hour outage starts, so that the 'machine breaks' scenario has one clear meaning.",
     "description": "kb/03 Q11: is a job in progress lost, paused or finished, and when does the outage start? Also decide what the freed worker (Ben) may do during the outage. Show each option's effect on one example day with a timeline.",
     "acceptance_criteria": [
      "Each option is illustrated on one generated day: what happens to the Weld job running at the outage start",
      "The decision includes the outage start rule (fixed clock time vs seeded random per day) and what the freed worker can do",
      "Leo's choice is recorded in kb/04 with Why and 'Resolves: Q11'; Q11 deleted from kb/03",
      "Default start time and duration are fields of the scenario file, not code"
     ],
     "subtasks": [
      {
       "id": "E08-S02-T01",
       "title": "Illustrate the options",
       "detail": "Hand-trace the example day under preempt-resume, preempt-restart and non-preemptive."
      },
      {
       "id": "E08-S02-T02",
       "title": "Cover the worker",
       "detail": "State that the operator becomes free and can be assigned elsewhere per E04's worker rule."
      },
      {
       "id": "E08-S02-T03",
       "title": "Wait for Leo's choice",
       "detail": "Stop after presenting the options; an unanswered proposal stays open, no code is written."
      },
      {
       "id": "E08-S02-T04",
       "title": "Record the decision",
       "detail": "Write the D-00N entry in kb/04-decisions.md with Why and Revisit-if, Resolves: Q11."
      },
      {
       "id": "E08-S02-T05",
       "title": "Clean kb/03",
       "detail": "Delete Q11 from kb/03-open-questions.md and update kb/05-progress.md (board + log)."
      },
      {
       "id": "E08-S02-T06",
       "title": "Put the numbers in data",
       "detail": "Put default start and minutes into scenarios/weld_down_2h.json once the format exists."
      }
     ],
     "decision": {
      "question": "What happens to the job on a machine that breaks, and when does the outage start?",
      "options": [
       {
        "label": "A) Preempt-resume: the running job pauses and continues with its remaining time after repair; start at a fixed time from the scenario (default 10:00)",
        "pros": "Realistic for welding a frame; no work lost; deterministic and easy to test.",
        "cons": "Engine needs pause/resume of an operation (remaining-time bookkeeping)."
       },
       {
        "label": "B) Preempt-restart: the running job's progress is lost and it restarts from zero",
        "pros": "Harsher, shows bigger impact; simple bookkeeping.",
        "cons": "Pessimistic for this process; impact depends heavily on the exact start minute."
       },
       {
        "label": "C) Non-preemptive: the running job finishes, then the machine goes down for 120 min",
        "pros": "Simplest engine change (just block the machine).",
        "cons": "Outage start shifts per day, so 'Weld down 10:00-12:00' is not what is simulated; underestimates impact."
       }
      ],
      "recommendation": "A with a fixed start time in the scenario file, because it matches the physical process, keeps days comparable, and a seeded random start can be added as a parameter later.",
      "blocks": [
       "E08-S06"
      ]
     },
     "resolves": [
      "Q11"
     ],
     "depends_on": [
      "E08-S01"
     ],
     "priority": "must",
     "size": "S",
     "estimate": {
      "tokens": 40000,
      "model": "opus",
      "why": "architecture/methodology trade-off that shapes later stories",
      "effort": "high"
     },
     "tags": [
      "sim"
     ],
     "check": "kb/04 has the D-entry with 'Resolves: Q11'; Q11 absent from kb/03",
     "status": "todo"
    },
    {
     "id": "E08-S03",
     "title": "Decide rush-order timing (Q12)",
     "type": "decision",
     "user_story": "As Leo, I want to choose when the City x2 rush order arrives and how its deadline is set, so that 'can we accept it?' is a fair, answerable question.",
     "description": "kb/03 Q12: 'due in 3 hours' is relative to arrival, which is unspecified; one City bike needs about 110 min of raw work, so two in 180 min is only feasible on a light day. Present arrival options and whether the scenario output includes an accept/reject verdict (accept = rush order on time and no other order becomes late).",
     "acceptance_criteria": [
      "Each option states arrival time rule, deadline rule and the feasibility on a light/normal/tight day from E05",
      "The accept/reject rule is stated explicitly",
      "Leo's choice is recorded in kb/04 with Why and 'Resolves: Q12'; Q12 deleted from kb/03",
      "Arrival and deadline offset are scenario fields"
     ],
     "subtasks": [
      {
       "id": "E08-S03-T01",
       "title": "Compute minimal makespan",
       "detail": "Speed-adjusted minimum time for City x2 through Cut/Weld/Paint/Assemble with pipelining per Q4."
      },
      {
       "id": "E08-S03-T02",
       "title": "Present the options",
       "detail": "A/B/C with how often the order is feasible across strata."
      },
      {
       "id": "E08-S03-T03",
       "title": "Wait for Leo's choice",
       "detail": "Stop after presenting the options; an unanswered proposal stays open, no code is written."
      },
      {
       "id": "E08-S03-T04",
       "title": "Record the decision",
       "detail": "Write the D-00N entry in kb/04-decisions.md with Why and Revisit-if, Resolves: Q12."
      },
      {
       "id": "E08-S03-T05",
       "title": "Clean kb/03",
       "detail": "Delete Q12 from kb/03-open-questions.md and update kb/05-progress.md (board + log)."
      },
      {
       "id": "E08-S03-T06",
       "title": "Put the numbers in data",
       "detail": "Put arrival and due offset into scenarios/rush_city_x2.json once the format exists."
      }
     ],
     "decision": {
      "question": "When does the rush order arrive, and how is 'acceptable' judged?",
      "options": [
       {
        "label": "A) Fixed arrival (e.g. 10:00), due arrival + 180 min, same for every day; verdict = accept if the rush order and all previously on-time orders stay on time",
        "pros": "Comparable across days; simple to explain and test; clear verdict.",
        "cons": "One arrival time may be unrepresentative (always mid-morning)."
       },
       {
        "label": "B) Seeded random arrival in a window (e.g. 09:00-13:00) per day, due + 180; same verdict",
        "pros": "Covers the whole day; more realistic over many days.",
        "cons": "Harder to read a single day; results depend on window choice."
       },
       {
        "label": "C) Fixed arrival, no verdict: report only the change in score and on-time rate",
        "pros": "Least logic.",
        "cons": "Does not answer kb/01's actual question 'can we accept it without making others late?'."
       }
      ],
      "recommendation": "A, because it keeps before/after comparisons paired and readable, answers the kb/01 question directly, and B is just a parameter change later.",
      "blocks": [
       "E08-S05",
       "E08-S07"
      ]
     },
     "resolves": [
      "Q12"
     ],
     "depends_on": [
      "E08-S01"
     ],
     "priority": "must",
     "size": "S",
     "estimate": {
      "tokens": 40000,
      "model": "opus",
      "why": "architecture/methodology trade-off that shapes later stories",
      "effort": "high"
     },
     "tags": [
      "sim",
      "data"
     ],
     "check": "kb/04 has the D-entry with 'Resolves: Q12'; Q12 absent from kb/03",
     "status": "todo"
    },
    {
     "id": "E08-S04",
     "title": "Decide retrain vs reuse under scenarios (Q13)",
     "type": "decision",
     "user_story": "As Leo, I want to choose whether scenarios use the AI trained on normal days or an AI retrained for the scenario, so that the what-if answers the question I mean.",
     "description": "kb/03 Q13: reusing the trained weights answers 'what happens to our current plan'; retraining answers 'the best we can do'. Both must be shown over several days, not one. Present the options with their compute cost (one GA run per scenario per seed).",
     "acceptance_criteria": [
      "Each option names the question it answers and the GA runs it costs",
      "The decision states the day sets used (scenario applied to train days for retraining, to test days for evaluation)",
      "Leo's choice is recorded in kb/04 with Why and 'Resolves: Q13'; Q13 deleted from kb/03"
     ],
     "subtasks": [
      {
       "id": "E08-S04-T01",
       "title": "Estimate costs",
       "detail": "GA runs and wall time per option using the E06-S07 speed."
      },
      {
       "id": "E08-S04-T02",
       "title": "Present the options",
       "detail": "Explain each with the sentence it lets the demo say."
      },
      {
       "id": "E08-S04-T03",
       "title": "Wait for Leo's choice",
       "detail": "Stop after presenting the options; an unanswered proposal stays open, no code is written."
      },
      {
       "id": "E08-S04-T04",
       "title": "Record the decision",
       "detail": "Write the D-00N entry in kb/04-decisions.md with Why and Revisit-if, Resolves: Q13."
      },
      {
       "id": "E08-S04-T05",
       "title": "Clean kb/03",
       "detail": "Delete Q13 from kb/03-open-questions.md and update kb/05-progress.md (board + log)."
      }
     ],
     "decision": {
      "question": "Under a scenario, reuse the trained AI or retrain it?",
      "options": [
       {
        "label": "A) Reuse only: evaluate the normal-day weights under the scenario",
        "pros": "Zero extra training; answers the operational question.",
        "cons": "Cannot show how much a scenario-aware policy would recover."
       },
       {
        "label": "B) Retrain only: new GA run on scenario-patched training days",
        "pros": "Shows the best achievable response.",
        "cons": "Hides the robustness question; costs a GA run per scenario."
       },
       {
        "label": "C) Both side by side: reuse and retrain, same scenario-patched test days, plus baselines",
        "pros": "Answers both questions; the gap (retrain - reuse) measures robustness; strong demo story.",
        "cons": "Two arms to compute and explain; about 3 extra GA runs (one per scenario)."
       }
      ],
      "recommendation": "C, because the reuse-vs-retrain gap is the most interesting what-if number and 3 extra GA runs are cheap with parallel evaluation.",
      "blocks": [
       "E08-S08"
      ]
     },
     "resolves": [
      "Q13"
     ],
     "depends_on": [
      "E08-S01",
      "E06-S06"
     ],
     "priority": "must",
     "size": "S",
     "estimate": {
      "tokens": 40000,
      "model": "opus",
      "why": "architecture/methodology trade-off that shapes later stories",
      "effort": "high"
     },
     "tags": [
      "ml"
     ],
     "check": "kb/04 has the D-entry with 'Resolves: Q13'; Q13 absent from kb/03",
     "status": "todo"
    },
    {
     "id": "E08-S05",
     "title": "Load and apply scenario files (worker absent, rush order)",
     "type": "feature",
     "user_story": "As a developer, I want scenario files validated and applied to a day or the factory, so that 'Chloé sick' and 'City x2 rush order' run through the existing engine.",
     "description": "Implement the scenario schema and loader for the format chosen in E08-S01, plus the two data-level changes: worker_absent (remove a worker's skills for the day) and add_order (insert an order with the arrival and deadline rules from E08-S03). Applying a scenario returns new objects and never mutates the base factory or day. The machine_down type is accepted by the schema but implemented in E08-S06.",
     "acceptance_criteria": [
      "Invalid scenarios (unknown worker, unknown machine, deadline before arrival) are rejected with a clear message (tests)",
      "With worker_absent Chloé, the event log of a full day contains no task by Chloé (test)",
      "With add_order, the rush order appears in the event log after its arrival time and nowhere before (test)",
      "Applying a scenario leaves the base factory and day objects unchanged (test)",
      "`simulate --scenario scenarios/chloe_sick.json` prints the day result"
     ],
     "subtasks": [
      {
       "id": "E08-S05-T01",
       "title": "Write the schema",
       "detail": "Typed events with validation against factory ids from the data file."
      },
      {
       "id": "E08-S05-T02",
       "title": "Implement apply()",
       "detail": "Pure function producing a patched factory/day pair."
      },
      {
       "id": "E08-S05-T03",
       "title": "Implement worker_absent",
       "detail": "Remove the worker for the day; fail clearly if a step then has no eligible worker."
      },
      {
       "id": "E08-S05-T04",
       "title": "Implement add_order",
       "detail": "Insert the rush order with release/deadline rules from the scenario."
      },
      {
       "id": "E08-S05-T05",
       "title": "Add the CLI flag and tests",
       "detail": "`--scenario` on simulate; tests listed above."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E08-S01",
      "E08-S03"
     ],
     "priority": "must",
     "size": "M",
     "estimate": {
      "tokens": 100000,
      "model": "sonnet",
      "why": "schema and data transforms",
      "effort": "medium"
     },
     "tags": [
      "sim",
      "data",
      "test"
     ],
     "check": "`pytest tests/test_scenarios.py` passes and `simulate --scenario scenarios/chloe_sick.json` prints a day without Chloé",
     "status": "todo"
    },
    {
     "id": "E08-S06",
     "title": "Support machine breakdowns in the engine",
     "type": "feature",
     "user_story": "As a developer, I want the event engine to take a machine out of service for a time window with the decided semantics, so that 'Weld down for 2 hours' is simulated correctly.",
     "description": "Add machine_down events to the E02 engine per E08-S02 (e.g. preempt-resume: pause the running operation, release the worker, resume remaining time after repair). The engine stays free of dispatch logic: policies just see Weld as unavailable. Extend the invariant tests from E03 to cover outages.",
     "acceptance_criteria": [
      "No operation runs on Weld during [start, start + minutes) in any of 200 generated days (property test)",
      "The interrupted job's total processing time equals its normal speed-adjusted time under preempt-resume (or the decided rule) (test)",
      "The worker freed by the outage can be assigned to another eligible machine during it (test)",
      "Without a machine_down event, outputs are identical to before (golden runs from E03 unchanged)",
      "`simulate --scenario scenarios/weld_down_2h.json` prints which orders became late"
     ],
     "subtasks": [
      {
       "id": "E08-S06-T01",
       "title": "Add the event type",
       "detail": "Machine down/up events in the event queue with deterministic ordering against completions."
      },
      {
       "id": "E08-S06-T02",
       "title": "Handle the running job",
       "detail": "Implement the Q11 semantics with remaining-time bookkeeping."
      },
      {
       "id": "E08-S06-T03",
       "title": "Free the worker",
       "detail": "Release the operator and trigger a dispatch decision."
      },
      {
       "id": "E08-S06-T04",
       "title": "Extend invariants",
       "detail": "Property test: no work on a down machine; worker never on two machines."
      },
      {
       "id": "E08-S06-T05",
       "title": "Check golden runs",
       "detail": "Confirm E03 golden runs are unchanged without outages."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E08-S02",
      "E08-S05"
     ],
     "priority": "must",
     "size": "M",
     "estimate": {
      "tokens": 100000,
      "model": "opus",
      "why": "engine change with subtle event-ordering edge cases",
      "effort": "high"
     },
     "tags": [
      "sim",
      "test"
     ],
     "check": "`pytest tests/test_breakdown.py tests/test_golden.py` passes",
     "status": "todo"
    },
    {
     "id": "E08-S07",
     "title": "Show before/after impact over many days",
     "type": "feature",
     "user_story": "As a manager, I want `whatif scenarios/<name>.json` to show how a scenario changes on-time rate and score for each policy over many held-out days, so that I see the typical impact, not one lucky day.",
     "description": "Implement the what-if runner: apply a scenario to every test day (validation by default during development), run baselines and the trained GA (reuse arm), and report per policy the before/after mean, paired difference with CI (E07 stats), and the share of days where at least one order becomes late. For the rush order also report the accept/reject verdict per E08-S03 and the accept rate across days. A `--day <id>` mode prints which orders became late on one day.",
     "acceptance_criteria": [
      "The three files scenarios/weld_down_2h.json, chloe_sick.json and rush_city_x2.json exist and validate",
      "`whatif scenarios/weld_down_2h.json` prints per policy: before, after, diff with 95% CI, n days",
      "`whatif scenarios/rush_city_x2.json` also prints the accept rate overall and per stratum",
      "`whatif ... --day <id>` lists orders late after but not before",
      "Each what-if run appends runs.tsv rows with the scenario column filled"
     ],
     "subtasks": [
      {
       "id": "E08-S07-T01",
       "title": "Write the three scenario files",
       "detail": "Use the decided format and defaults from E08-S02/S03."
      },
      {
       "id": "E08-S07-T02",
       "title": "Implement paired before/after",
       "detail": "Same days with and without the scenario, per policy."
      },
      {
       "id": "E08-S07-T03",
       "title": "Reuse E07 stats",
       "detail": "Paired bootstrap CI and win/tie/loss on before vs after."
      },
      {
       "id": "E08-S07-T04",
       "title": "Add the accept verdict",
       "detail": "Per-day verdict for add_order scenarios and accept rate per stratum."
      },
      {
       "id": "E08-S07-T05",
       "title": "Add single-day mode",
       "detail": "List newly late orders with their deadlines and finish times."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E08-S06",
      "E07-S02"
     ],
     "priority": "must",
     "size": "M",
     "estimate": {
      "tokens": 100000,
      "model": "sonnet",
      "why": "orchestration reusing stats and engine",
      "effort": "medium"
     },
     "tags": [
      "sim",
      "ml"
     ],
     "check": "`whatif scenarios/weld_down_2h.json` prints the impact table and `pytest tests/test_whatif.py` passes",
     "status": "todo"
    },
    {
     "id": "E08-S08",
     "title": "Add the retrain arm and the scenarios report section",
     "type": "feature",
     "user_story": "As Leo, I want the what-if results to include the retrained AI (if chosen in E08-S04) and appear in the generated report, so that scenario impact is documented with the same rigor as the main results.",
     "description": "If E08-S04 chose retraining (B or C), train a GA per scenario on scenario-patched training days and add it as an arm next to the reused weights. Extend the E07-S07 report generator with a 'What-if scenarios' section: one table per scenario (policy, before, after, diff CI, accept rate for the rush order, reuse vs retrain gap) and one example-day timeline image.",
     "acceptance_criteria": [
      "If retraining was chosen, `whatif --retrain` trains one GA per scenario and logs each as a runs.tsv row with the scenario column",
      "docs/results.md gains a 'What-if scenarios' section with 3 tables and run_ids",
      "The reuse-vs-retrain gap is reported with a CI (or the section states reuse-only per the decision)",
      "Re-running `report` stays byte-identical",
      "The report golden test is updated and passes"
     ],
     "subtasks": [
      {
       "id": "E08-S08-T01",
       "title": "Implement the retrain arm",
       "detail": "GA training on scenario-patched train days, guarded by the E08-S04 decision."
      },
      {
       "id": "E08-S08-T02",
       "title": "Compute the gap",
       "detail": "Paired diff retrain vs reuse on the same scenario test days."
      },
      {
       "id": "E08-S08-T03",
       "title": "Extend the report",
       "detail": "Scenario section with tables and run_ids."
      },
      {
       "id": "E08-S08-T04",
       "title": "Render an example timeline",
       "detail": "Static per-machine timeline PNG for one test day per scenario."
      },
      {
       "id": "E08-S08-T05",
       "title": "Update the golden test",
       "detail": "Fixture with scenario rows and expected section."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E08-S04",
      "E08-S07",
      "E07-S07"
     ],
     "priority": "should",
     "size": "M",
     "estimate": {
      "tokens": 100000,
      "model": "sonnet",
      "why": "extension of existing runner and report",
      "effort": "medium"
     },
     "tags": [
      "ml",
      "docs"
     ],
     "check": "`report` includes the scenarios section and `pytest tests/test_report.py` passes",
     "status": "todo"
    }
   ]
  },
  {
   "id": "E09",
   "phase": "M1",
   "title": "First demo & README v1",
   "goal": "A clickable demo with the three kb/01 screens (GA convergence, day timeline per machine, what-if buttons) runs locally from precomputed results, the README v1 explains the project with a GIF and the generated results table, and M1 is released as v0.1.",
   "showcase_value": "Gives a recruiter something to see in 30 seconds and a README a friend understands alone, closing the first fully working version.",
   "kb_refs": [
    "kb/01 Step 8",
    "kb/01 Step 9"
   ],
   "stories": [
    {
     "id": "E09-S01",
     "title": "Decide the demo framework",
     "type": "decision",
     "user_story": "As Leo, I want to choose the technology for the first demo knowing that M2 will build a FastAPI-style API (E10) and a professional web UI (E11), so that M1 finishes fast without wasting work.",
     "description": "kb/01 Step 8's decision: Streamlit (Python) or React (TypeScript). The UI research recommends a quick Python demo in M1 and the full web app in M2. Present the options, stating for each exactly what carries forward into E10/E11 and what is thrown away. Do not implement.",
     "acceptance_criteria": [
      "Each option states what carries forward to E10/E11 and what is discarded",
      "Each option states local run command and free hosting path",
      "Leo's choice is recorded in kb/04 with Why (kb/01 Step 8 decision)",
      "kb/05 trigger '.claude/rules/demo.md with paths:' is noted for the chosen framework"
     ],
     "subtasks": [
      {
       "id": "E09-S01-T01",
       "title": "Read the UI research",
       "detail": "Use reports/ui-and-showcase.md sections 1-2 only for the comparison."
      },
      {
       "id": "E09-S01-T02",
       "title": "Write the carry-forward table",
       "detail": "For each option: view-models, charts, layout, tests reused or not in M2."
      },
      {
       "id": "E09-S01-T03",
       "title": "Wait for Leo's choice",
       "detail": "Stop after presenting the options; an unanswered proposal stays open, no code is written."
      },
      {
       "id": "E09-S01-T04",
       "title": "Record the decision",
       "detail": "Write the D-00N entry in kb/04-decisions.md with Why and Revisit-if."
      },
      {
       "id": "E09-S01-T05",
       "title": "Update progress",
       "detail": "Add the decision to the step's row in kb/05-progress.md and to its log entry."
      }
     ],
     "decision": {
      "question": "Which framework for the M1 demo?",
      "options": [
       {
        "label": "A) Streamlit over a pure-Python view-model layer",
        "pros": "Fastest; one language; free Community Cloud hosting; AppTest for tests. Carries forward: the view-model functions (Gantt rows, convergence series, before/after tables) become E10 endpoint payloads unchanged; Streamlit itself is retired or kept as a 'lite' demo.",
        "cons": "Page reruns and limited Gantt interaction; default look; the UI code is thrown away in E11."
       },
       {
        "label": "B) Minimal FastAPI + React (Vite, TypeScript) now",
        "pros": "Everything carries forward: endpoints seed E10, components seed E11; strongest signal.",
        "cons": "Two toolchains and a deploy story before the core is proven; doubles M1 UI work; E10/E11 decisions get pre-empted."
       },
       {
        "label": "C) NiceGUI (or Dash) over the same view-model layer",
        "pros": "Python only; websockets give live GA progress; ECharts/Plotly timeline built in. Carries forward: same view-models as A.",
        "cons": "Smaller ecosystem and less recruiter signal; still replaced by E11; hosting less turnkey than Streamlit Cloud."
       }
      ],
      "recommendation": "A, because M1's job is a demo in days, not weeks; the view-model layer is the part worth keeping and it moves into E10 as-is, while E11 does the professional UI properly.",
      "blocks": [
       "E09-S02",
       "E09-S03",
       "E09-S04",
       "E09-S05"
      ]
     },
     "resolves": [],
     "depends_on": [
      "E07-S01"
     ],
     "priority": "must",
     "size": "S",
     "estimate": {
      "tokens": 40000,
      "model": "opus",
      "why": "architecture choice that affects M2",
      "effort": "high"
     },
     "tags": [
      "ui"
     ],
     "check": "kb/04 has the demo-framework D-entry",
     "status": "todo"
    },
    {
     "id": "E09-S02",
     "title": "Build the view-model layer and demo shell",
     "type": "feature",
     "user_story": "As a developer, I want UI-independent functions that turn runs into chart-ready data and an app shell with three screens, so that the demo is thin and the same data can be served by the API later.",
     "description": "Create a view-model module (e.g. `src/<pkg>/viewmodels.py`) with pure functions: convergence_series(run_id), gantt_rows(day, policy) (machine, order, model, worker, start, end, deadline, late), kpi_cards(day, policy), whatif_summary(scenario). Add `make demo-data` that precomputes everything the demo needs into `demo_data/` deterministically. Then scaffold the app (framework per E09-S01) with navigation for the three screens and a sidebar for day and policy.",
     "acceptance_criteria": [
      "View-model functions return plain dicts/dataframes with a documented schema and have unit tests",
      "`make demo-data` (or the task-runner equivalent) produces identical files when run twice",
      "The app starts with one command and shows three navigable screens with placeholders",
      "The app loads only from demo_data/ and works with no training at start-up",
      "Factory names (machines, workers, models) shown in the UI come from the data file"
     ],
     "subtasks": [
      {
       "id": "E09-S02-T01",
       "title": "Write view-model functions",
       "detail": "Pure functions from run artifacts and sim results to chart-ready structures."
      },
      {
       "id": "E09-S02-T02",
       "title": "Test the schemas",
       "detail": "Unit tests on a fixture run and day."
      },
      {
       "id": "E09-S02-T03",
       "title": "Precompute demo data",
       "detail": "Script building convergence, Gantt rows for 10 test days x policies, and what-if summaries."
      },
      {
       "id": "E09-S02-T04",
       "title": "Scaffold the app",
       "detail": "Three screens, sidebar with day and policy selectors."
      },
      {
       "id": "E09-S02-T05",
       "title": "Add rules file",
       "detail": "Create .claude/rules/demo.md with conventions for the demo folder (kb/05 trigger)."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E09-S01",
      "E07-S07"
     ],
     "priority": "must",
     "size": "M",
     "estimate": {
      "tokens": 100000,
      "model": "sonnet",
      "why": "standard UI scaffolding plus data functions",
      "effort": "medium"
     },
     "tags": [
      "ui",
      "data",
      "test"
     ],
     "check": "`pytest tests/test_viewmodels.py` passes and the demo starts showing three screens",
     "status": "todo"
    },
    {
     "id": "E09-S03",
     "title": "Screen 1: GA convergence chart",
     "type": "feature",
     "user_story": "As a recruiter, I want to see the AI's score climbing generation after generation next to the simple rules, so that I understand in seconds that it learned something.",
     "description": "Build the first screen: line chart of best and mean fitness per generation with a std band, horizontal reference lines for FIFO and EDD on the same training days, the final 3 weights (urgency, quick jobs, waiting time) as labelled bars, and the headline held-out table from docs/results-table.md with CIs. A seed selector switches between the 5 GA seeds.",
     "acceptance_criteria": [
      "The chart shows best, mean and band for the selected run and the FIFO/EDD reference lines",
      "The final weights are shown with their names from the data file's policy_weights",
      "The held-out table matches docs/results-table.md exactly (test compares rendered data)",
      "Switching seed updates chart and weights without errors",
      "Colours are not the only cue: lines have labels or a legend"
     ],
     "subtasks": [
      {
       "id": "E09-S03-T01",
       "title": "Render the convergence chart",
       "detail": "Best, mean and band from convergence_series."
      },
      {
       "id": "E09-S03-T02",
       "title": "Add baseline reference lines",
       "detail": "FIFO and EDD mean training score as labelled lines."
      },
      {
       "id": "E09-S03-T03",
       "title": "Show learned weights",
       "detail": "Bar or chip display with the three named weights."
      },
      {
       "id": "E09-S03-T04",
       "title": "Embed the results table",
       "detail": "Render the generated snippet with CIs and win/tie/loss."
      },
      {
       "id": "E09-S03-T05",
       "title": "Add a smoke test",
       "detail": "Framework test client renders the screen without exceptions."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E09-S02"
     ],
     "priority": "must",
     "size": "S",
     "estimate": {
      "tokens": 40000,
      "model": "sonnet",
      "why": "small, well-defined UI screen",
      "effort": "medium"
     },
     "tags": [
      "ui",
      "ml"
     ],
     "check": "Screen 1 smoke test passes and a screenshot of the chart is saved to docs/img/",
     "status": "todo"
    },
    {
     "id": "E09-S04",
     "title": "Screen 2: day timeline per machine",
     "type": "feature",
     "user_story": "As a recruiter, I want a timeline of the day with one row per machine (Cut, Weld, Paint, Assemble), so that I can see how a policy actually schedules the bikes.",
     "description": "Build a Gantt-style timeline from gantt_rows: rows Cut/Weld/Paint/Assemble, bars coloured by order with the worker (Ana/Ben/Chloé) as label, deadline markers per order, late operations shown with outline or hatch (not colour alone), and hover with order, model, worker, start/end and slack. Day selector over the precomputed test days, policy selector, and KPI cards (on-time rate, tardiness, makespan, utilisation) above it.",
     "acceptance_criteria": [
      "Four machine rows are shown in step order and every bar's start/end equals the event log (test on gantt_rows)",
      "Late orders are marked by a pattern or outline plus a legend entry",
      "Changing policy updates both the timeline and the KPI cards",
      "Hover shows order id, model, quantity, worker, start, end and slack",
      "The screen renders a 10-day x 5-policy selection without errors (smoke test)"
     ],
     "subtasks": [
      {
       "id": "E09-S04-T01",
       "title": "Render the timeline",
       "detail": "Plotly timeline or framework-native chart from gantt_rows."
      },
      {
       "id": "E09-S04-T02",
       "title": "Mark deadlines and lateness",
       "detail": "Deadline markers and hatch/outline on late bars."
      },
      {
       "id": "E09-S04-T03",
       "title": "Add KPI cards",
       "detail": "Four cards from kpi_cards with delta vs EDD."
      },
      {
       "id": "E09-S04-T04",
       "title": "Wire selectors",
       "detail": "Day and policy selectors from demo_data/."
      },
      {
       "id": "E09-S04-T05",
       "title": "Smoke test",
       "detail": "Render every day/policy combination once in a test."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E09-S02"
     ],
     "priority": "must",
     "size": "M",
     "estimate": {
      "tokens": 100000,
      "model": "sonnet",
      "why": "charting work with a few details to get right",
      "effort": "medium"
     },
     "tags": [
      "ui",
      "sim"
     ],
     "check": "Screen 2 smoke test passes over all precomputed days and a screenshot is saved",
     "status": "todo"
    },
    {
     "id": "E09-S05",
     "title": "Screen 3: what-if buttons",
     "type": "feature",
     "user_story": "As a manager, I want three buttons (Weld breaks, Chloé sick, rush order) that show before/after results, so that I can explore the twin's what-if power without the CLI.",
     "description": "Build the third screen: three buttons that load the precomputed what-if results from E08: before/after KPI cards, the impact table over all test days (diff with CI per policy), the reuse vs retrain gap if computed, the rush-order accept rate, and the selected day's timeline before and after with newly late orders highlighted. An optional 'run live on this day' button re-simulates one day in under a second.",
     "acceptance_criteria": [
      "Each of the three buttons shows before/after KPIs and the multi-day impact table for its scenario",
      "The selected day's before and after timelines are shown with newly late orders listed",
      "The rush-order view shows the accept/reject verdict for the day and the accept rate",
      "'Run live on this day' result equals the precomputed one (test)",
      "No button triggers GA training in the UI"
     ],
     "subtasks": [
      {
       "id": "E09-S05-T01",
       "title": "Render scenario buttons",
       "detail": "Three buttons with scenario names and one-line descriptions from the scenario files."
      },
      {
       "id": "E09-S05-T02",
       "title": "Show before/after",
       "detail": "KPI cards and multi-day impact table from whatif_summary."
      },
      {
       "id": "E09-S05-T03",
       "title": "Compare timelines",
       "detail": "Side-by-side or stacked timelines with newly late orders highlighted."
      },
      {
       "id": "E09-S05-T04",
       "title": "Add live re-simulation",
       "detail": "One-day simulate call with the scenario and selected policy."
      },
      {
       "id": "E09-S05-T05",
       "title": "Smoke and equality tests",
       "detail": "Render each scenario; live result equals precomputed."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E09-S04",
      "E08-S07"
     ],
     "priority": "must",
     "size": "M",
     "estimate": {
      "tokens": 100000,
      "model": "sonnet",
      "why": "UI screen reusing built pieces",
      "effort": "medium"
     },
     "tags": [
      "ui",
      "sim"
     ],
     "check": "Screen 3 smoke test passes and clicking each button in the running demo shows its results",
     "status": "todo"
    },
    {
     "id": "E09-S06",
     "title": "Test the demo end to end and record the GIF",
     "type": "test",
     "user_story": "As Leo, I want an automated click-through of all three screens and a recorded GIF, so that the demo keeps working and the README shows it moving.",
     "description": "Add an end-to-end test that starts the app and walks the three screens (Streamlit AppTest if A, Playwright if B/C), asserting key texts and that no exception appears. Record a 20-30 s GIF (convergence -> timeline -> Weld breaks) at a readable size (under ~5 MB) and screenshots into docs/img/. Document the click-through path as a short script in docs/demo.md.",
     "acceptance_criteria": [
      "The e2e test visits all three screens and every what-if button and passes locally and in CI",
      "docs/img/demo.gif exists, shows the three screens, and is under 5 MB",
      "docs/demo.md lists the click-through path and the start command",
      "A cold start (fresh clone + install + make demo-data + run) works following docs/demo.md only"
     ],
     "subtasks": [
      {
       "id": "E09-S06-T01",
       "title": "Write the e2e test",
       "detail": "Drive the three screens and buttons with the framework's test tool."
      },
      {
       "id": "E09-S06-T02",
       "title": "Add it to CI",
       "detail": "Run the e2e test in the existing CI workflow from E00."
      },
      {
       "id": "E09-S06-T03",
       "title": "Record the GIF",
       "detail": "Capture the 20-30 s path and optimise its size."
      },
      {
       "id": "E09-S06-T04",
       "title": "Write docs/demo.md",
       "detail": "Start command and click-through steps."
      },
      {
       "id": "E09-S06-T05",
       "title": "Do a cold-start check",
       "detail": "Fresh clone in a temp dir following the doc only."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E09-S05",
      "E00-S01"
     ],
     "priority": "must",
     "size": "S",
     "estimate": {
      "tokens": 40000,
      "model": "sonnet",
      "why": "test automation and capture",
      "effort": "medium"
     },
     "tags": [
      "test",
      "ui",
      "docs"
     ],
     "check": "e2e demo test passes in CI and docs/img/demo.gif is committed",
     "status": "todo"
    },
    {
     "id": "E09-S07",
     "title": "Write README v1 and how-it-works",
     "type": "docs",
     "user_story": "As a friend or recruiter landing on the repo, I want a README that explains the objective, shows the demo, how it works, the results and the limits, so that I understand the project without asking anyone (kb/01 Step 9 'done when').",
     "description": "Write README.md v1: one-line pitch and the GIF, objective in plain words, the factory (Cut/Weld/Paint/Assemble, Ana/Ben/Chloé, City/Kids), how it works (event sim -> policies -> GA on train days -> honest test), the generated results table included from docs/results-table.md (with ties stated), what-if summary, quick start, repo layout, and limitations (tiny synthetic factory, offline deadlines, ties with EDD where true, no optimal baseline yet: see M3/E12). Add docs/how-it-works.md with a simple architecture diagram (Mermaid) and link the optimizer card.",
     "acceptance_criteria": [
      "README contains: objective, GIF, how it works, results table, limitations, quick start",
      "The results table in README is byte-identical to docs/results-table.md (CI check or test)",
      "Limitations list at least: synthetic data, factory size, foresight of deadlines, honest tie statement, missing optimality gap",
      "docs/how-it-works.md has a Mermaid diagram that renders on GitHub",
      "A friend-test is done: one person reads only the README and explains the project back; their feedback is noted in kb/05 Step 9 log"
     ],
     "subtasks": [
      {
       "id": "E09-S07-T01",
       "title": "Draft the README",
       "detail": "Sections in the order above, short sentences, no hand-typed numbers."
      },
      {
       "id": "E09-S07-T02",
       "title": "Include the results table",
       "detail": "Copy step in `report` or a check that README matches the snippet."
      },
      {
       "id": "E09-S07-T03",
       "title": "Write how-it-works",
       "detail": "Mermaid diagram of data -> engine -> policy -> GA -> evaluation -> demo."
      },
      {
       "id": "E09-S07-T04",
       "title": "Write limitations honestly",
       "detail": "Pull tie/loss facts from the generated report."
      },
      {
       "id": "E09-S07-T05",
       "title": "Run the friend test",
       "detail": "Record what the reader misunderstood and fix it."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E09-S06",
      "E07-S07"
     ],
     "priority": "must",
     "size": "M",
     "estimate": {
      "tokens": 100000,
      "model": "sonnet",
      "why": "writing quality matters; haiku would be too thin",
      "effort": "medium"
     },
     "tags": [
      "docs"
     ],
     "check": "README renders on GitHub with the GIF and table, and the table-sync check passes",
     "status": "todo"
    },
    {
     "id": "E09-S08",
     "title": "Release v0.1 and close M1",
     "type": "chore",
     "user_story": "As Leo, I want a tagged v0.1 release with a changelog and the demo reachable, so that M1 is visibly finished before M2 starts.",
     "description": "Write CHANGELOG.md (Keep a Changelog format) for v0.1, bump the package version, ensure CI is green, tag `v0.1.0` (alongside the `step-9` tag from CLAUDE.md, only when Leo asks to commit) and draft GitHub release notes with the GIF, results table and limitations. Optionally deploy the demo to a free host (e.g. Streamlit Community Cloud if A) and add the link and CI badge to the README. Update kb/05: all 10 steps done with check lines.",
     "acceptance_criteria": [
      "CHANGELOG.md has a v0.1.0 section listing the M1 features",
      "CI is green on the release commit and the tests result line is in kb/05",
      "Tag v0.1.0 exists and a GitHub release draft links the GIF and results",
      "If a free host is used, the README link opens the working demo; otherwise the README says how to run it locally",
      "kb/05 shows Steps 0-9 done, each with its check output"
     ],
     "subtasks": [
      {
       "id": "E09-S08-T01",
       "title": "Write the changelog",
       "detail": "Group M1 features by epic (E00-E09) in one v0.1.0 section."
      },
      {
       "id": "E09-S08-T02",
       "title": "Bump the version",
       "detail": "Set 0.1.0 in package metadata and the app footer."
      },
      {
       "id": "E09-S08-T03",
       "title": "Run the final checks",
       "detail": "Full test suite, reviewer agent, `report` regeneration unchanged."
      },
      {
       "id": "E09-S08-T04",
       "title": "Tag and draft the release",
       "detail": "On Leo's go: `Step 9: README and publish`, tags step-9 and v0.1.0, release notes via gh."
      },
      {
       "id": "E09-S08-T05",
       "title": "Optional deploy",
       "detail": "Deploy the demo to a free host and add the link and badges."
      },
      {
       "id": "E09-S08-T06",
       "title": "Close M1 in kb",
       "detail": "Update kb/05 board and log; note what M2 starts with."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E09-S07"
     ],
     "priority": "must",
     "size": "S",
     "estimate": {
      "tokens": 40000,
      "model": "haiku",
      "why": "mechanical release chores",
      "effort": "low"
     },
     "tags": [
      "ops",
      "docs"
     ],
     "check": "`git tag` shows v0.1.0, CI badge is green and kb/05 lists Steps 0-9 as done",
     "status": "todo"
    }
   ]
  },
  {
   "id": "E10",
   "phase": "M2",
   "title": "Backend API",
   "goal": "A versioned, typed HTTP API exposes the factory, simulation, policies, optimizer jobs with live progress, scenarios and results over the M1 core package, with no business logic in the endpoints and the same results as the CLI for the same seed.",
   "showcase_value": "Shows clean layering (core, services, transport), long-running jobs with streamed progress and cancellation, and a contract-tested typed client: the backbone of a real product, not a notebook.",
   "kb_refs": [
    "kb/01 Step 8",
    "reports/ui-and-showcase.md section 2"
   ],
   "stories": [
    {
     "id": "E10-S01",
     "title": "Decide the API framework",
     "type": "decision",
     "user_story": "As Leo, I want to choose the HTTP framework for the backend, so that the API, its OpenAPI contract and the job streaming are built on a stack I understand and can defend in an interview.",
     "description": "The M2 web UI needs an HTTP layer over the M1 core package (factory loader, engine, policies, GA, evaluation, scenarios). This story compares frameworks on typed request/response models, OpenAPI generation, async and streaming support and testability, and records Leo's choice. It writes no production code. If E09-S01 chose a Python-only demo (Streamlit or NiceGUI), that demo stays; the API is still needed for the pro UI in E11.",
     "acceptance_criteria": [
      "A proposal lists 3 framework options with pros/cons and a recommendation, and states that Leo decides.",
      "Leo's choice is recorded as a D-entry in kb/04-decisions.md with a Why and a Revisit-if.",
      "The chosen framework's version line and Python version compatibility with the E00 tooling decision are noted in the entry.",
      "No production code or dependency is added in this story."
     ],
     "subtasks": [
      {
       "id": "E10-S01-T01",
       "title": "Read the prior decisions",
       "detail": "Read the E00 language/tooling decision and the E09-S01 demo decision so every option fits the chosen Python version and packaging."
      },
      {
       "id": "E10-S01-T02",
       "title": "Sketch one endpoint per option",
       "detail": "In a scratch file that is not committed, write `GET /factory` for each option to compare OpenAPI output and test-client ergonomics."
      },
      {
       "id": "E10-S01-T03",
       "title": "Check streaming support",
       "detail": "Note for each option how server-sent events and WebSockets are supported, since E10-S05 depends on it."
      },
      {
       "id": "E10-S01-T04",
       "title": "Present options and wait",
       "detail": "Show Leo the 2-3 options with pros/cons and the recommendation, then stop until he chooses; an unanswered proposal stays open."
      },
      {
       "id": "E10-S01-T05",
       "title": "Record the decision",
       "detail": "Write the D-entry in kb/04-decisions.md with Context, Options, Decision, Why, Rejected and Revisit-if, and update the Now line in kb/05-progress.md."
      }
     ],
     "decision": {
      "question": "Which Python web framework serves the backend API?",
      "options": [
       {
        "label": "A) FastAPI + Pydantic v2 + Uvicorn",
        "pros": "Automatic OpenAPI 3.1 from type hints; Pydantic models double as DTOs; SSE via sse-starlette or a built-in response class; httpx TestClient; the most recognised choice for recruiters; pairs with the React stack in the UI report.",
        "cons": "Dependency-injection magic can hide control flow; some OpenAPI quirks with discriminated unions; another layer of models next to the core dataclasses."
       },
       {
        "label": "B) Litestar + msgspec",
        "pros": "Typed, fast, built-in SSE and DTO layer, OpenAPI generation, clean class-based controllers.",
        "cons": "Smaller community and fewer examples; less recognised by reviewers; fewer third-party integrations (e.g. schemathesis examples)."
       },
       {
        "label": "C) Flask + flask-smorest (or Django Ninja)",
        "pros": "Mature and familiar; simple mental model; good docs.",
        "cons": "Sync-first, so streaming progress and concurrent jobs are awkward; OpenAPI via plugins; more boilerplate for typed models."
       }
      ],
      "recommendation": "A, because it generates the OpenAPI contract the typed TypeScript client needs for free, supports SSE for optimizer progress, and matches the UI report's recommended FastAPI + React stack.",
      "blocks": [
       "E10-S02",
       "E10-S03",
       "E10-S05",
       "E10-S09"
      ]
     },
     "resolves": [],
     "depends_on": [
      "E00-S01",
      "E09-S01"
     ],
     "priority": "must",
     "size": "S",
     "estimate": {
      "tokens": 40000,
      "model": "opus",
      "why": "Architecture decision with long-lived consequences; needs careful trade-off writing.",
      "effort": "high"
     },
     "tags": [
      "api",
      "infra"
     ],
     "check": "kb/04 contains the API framework D-entry with a Why; kb/05 Now line points to E10-S02.",
     "status": "todo"
    },
    {
     "id": "E10-S02",
     "title": "Build a service layer over the core package",
     "type": "feature",
     "user_story": "As a backend developer, I want a thin service layer that wraps the core package, so that the endpoints, the CLI and the tests call the same functions and no business logic lives in HTTP handlers.",
     "description": "Create a services module (e.g. `src/<pkg>/services/`) with functions such as `load_factory()`, `simulate_day(factory, day, policy_spec)`, `evaluate_policies(...)` and `run_scenario(...)` that take typed request objects and return serialisable result DTOs (schedule rows, KPIs, event log). Point the M1 CLI at these services so CLI and API share one code path. Policies are resolved by name from a registry so new ones (ATC, GA weights, later CP-SAT and RL) plug in without touching endpoints.",
     "acceptance_criteria": [
      "The M1 CLI commands (simulate, compare, evaluate, scenario) run through the service functions and their golden-run tests still pass unchanged.",
      "`simulate_day` on the demo day with oldest_first returns per-order finish times and on-time flags equal to the E02 golden run.",
      "The policy registry resolves oldest_first, closest_deadline_first, spt, critical_ratio, atc and `ga:<run_id>` (weights loaded from the run registry).",
      "An architecture test fails if `services` imports the web framework or if endpoint modules import engine internals directly.",
      "Factory numbers reach the services only through the E01 loader; no durations or speeds are hard-coded."
     ],
     "subtasks": [
      {
       "id": "E10-S02-T01",
       "title": "Define the DTOs",
       "detail": "Define FactoryDTO, DaySpec (seed or explicit orders), PolicySpec, ScheduleRow (order, bike, step, machine, worker, start, end, late flag), KpiSet and SimulationResult with stable field names."
      },
      {
       "id": "E10-S02-T02",
       "title": "Build the policy registry",
       "detail": "Map policy names to E04 policy objects and resolve `ga:<run_id>` by reading the evolved weights (urgency, quick_jobs, waiting_time) from the E05 run registry."
      },
      {
       "id": "E10-S02-T03",
       "title": "Implement the service functions",
       "detail": "Write simulate_day, evaluate_policies and run_scenario as wrappers that only call engine, evaluation and scenario code."
      },
      {
       "id": "E10-S02-T04",
       "title": "Route the CLI through services",
       "detail": "Change the CLI entry points to call the services and keep every existing CLI golden test green."
      },
      {
       "id": "E10-S02-T05",
       "title": "Add the layering test",
       "detail": "Add a test (import-linter contract or AST import check) that enforces core <- services <- api with no reverse imports."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E10-S01",
      "E04-S02",
      "E05-S05",
      "E07-S02",
      "E08-S02"
     ],
     "priority": "must",
     "size": "M",
     "estimate": {
      "tokens": 100000,
      "model": "sonnet",
      "why": "Mechanical refactor around existing core code, guided by golden tests.",
      "effort": "medium"
     },
     "tags": [
      "api",
      "sim"
     ],
     "check": "`pytest tests/services` passes and the CLI golden-run tests still pass.",
     "status": "todo"
    },
    {
     "id": "E10-S03",
     "title": "Expose factory, policy and simulate endpoints",
     "type": "feature",
     "user_story": "As the web UI, I want endpoints to read the factory, list policies, generate a day and simulate it, so that the Overview, Factory and Schedule screens show real data.",
     "description": "Add a versioned router: `GET /api/v1/factory` (machines, models, durations, workers with skills and speeds, plus effective durations per worker/step/model computed by the core), `GET /api/v1/policies`, `GET /api/v1/days/{seed}` (generated orders with release times and deadlines) and `POST /api/v1/simulate` (day, policy, optional factory override) returning schedule rows, KPIs and the event log. Errors use RFC 9457 problem+json with field paths. Add `GET /api/health` with package version and git SHA.",
     "acceptance_criteria": [
      "`GET /api/v1/factory` returns Cut, Weld, Paint, Assemble and Ana, Ben, Chloé with the speeds from kb/02-factory-data.json; editing the data file changes the response without code changes.",
      "`POST /api/v1/simulate` with the demo day and closest_deadline_first returns one schedule row per operation and the KPI set (on-time rate, total tardiness, makespan, utilisation).",
      "An unknown policy name returns 422 problem+json naming the offending field.",
      "The same simulate request sent twice returns byte-identical JSON.",
      "Each endpoint handler only parses input, calls one service and maps the result (no loops over orders in handlers)."
     ],
     "subtasks": [
      {
       "id": "E10-S03-T01",
       "title": "Create the app factory",
       "detail": "Add `create_app()` with the v1 router, CORS for the local UI dev origin and problem+json error handlers."
      },
      {
       "id": "E10-S03-T02",
       "title": "Implement read endpoints",
       "detail": "Implement GET factory, policies and days/{seed} on top of the services, including effective durations from the core."
      },
      {
       "id": "E10-S03-T03",
       "title": "Implement simulate",
       "detail": "Implement POST /simulate with request validation; validate an optional factory override against the E01 schema."
      },
      {
       "id": "E10-S03-T04",
       "title": "Add health and serve task",
       "detail": "Add /api/health (version, git SHA) and a `serve` target in the task runner."
      },
      {
       "id": "E10-S03-T05",
       "title": "Write endpoint tests",
       "detail": "Test each endpoint with the framework test client, including the 422 case and the byte-identical repeat."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E10-S02"
     ],
     "priority": "must",
     "size": "M",
     "estimate": {
      "tokens": 100000,
      "model": "sonnet",
      "why": "Standard endpoint implementation on a decided framework.",
      "effort": "medium"
     },
     "tags": [
      "api"
     ],
     "check": "`pytest tests/api/test_read_and_simulate.py` passes and `curl -s localhost:8000/api/v1/factory` prints the 4 machines.",
     "status": "todo"
    },
    {
     "id": "E10-S04",
     "title": "Decide persistence for runs, jobs and artifacts",
     "type": "decision",
     "user_story": "As Leo, I want to choose where API runs, jobs and their artifacts are stored, so that results survive restarts and stay consistent with results/runs.tsv.",
     "description": "Jobs (optimizer runs, evaluations, scenario runs) need ids, status, config, results and artifacts (convergence log, schedules, per-day scores). M1 already appends results/runs.tsv from code only. This decision sets whether the API reads and writes that file plus a folder per run, a database, or an analytical engine over the files, behind a small repository interface either way.",
     "acceptance_criteria": [
      "The proposal lists entities (job, run, event, artifact, saved scenario) and access patterns (create, update status per generation, list with filters, fetch artifact).",
      "Three options are documented with pros/cons and a recommendation; Leo's choice is recorded in kb/04 with a Why.",
      "The entry states how runs.tsv stays appended by code only (CLAUDE.md rule) under the chosen option.",
      "No code is written in this story."
     ],
     "subtasks": [
      {
       "id": "E10-S04-T01",
       "title": "List access patterns",
       "detail": "Write the entities and the queries the UI needs (Compare filters by policy, seed, day set; Optimizer replays events)."
      },
      {
       "id": "E10-S04-T02",
       "title": "Check runs.tsv columns",
       "detail": "Read the E05 runs.tsv writer and list which columns an API run needs that are missing (job status, artifact path)."
      },
      {
       "id": "E10-S04-T03",
       "title": "Present options and wait",
       "detail": "Show Leo the 2-3 options with pros/cons and the recommendation, then stop until he chooses; an unanswered proposal stays open."
      },
      {
       "id": "E10-S04-T04",
       "title": "Record the decision",
       "detail": "Write the D-entry in kb/04-decisions.md with Context, Options, Decision, Why, Rejected and Revisit-if, and update the Now line in kb/05-progress.md."
      }
     ],
     "decision": {
      "question": "Where are API jobs, runs and their artifacts stored?",
      "options": [
       {
        "label": "A) Files: runs.tsv as index + results/runs/<run_id>/ (config.json, events.jsonl, convergence.tsv, schedules.json)",
        "pros": "Zero new dependencies; same format as the CLI; git-diffable; the static GitHub Pages demo can read it directly.",
        "cons": "Concurrent writes need a file lock; filtering is done in Python; job status needs its own small file."
       },
       {
        "label": "B) SQLite (stdlib sqlite3 or SQLModel), with runs.tsv exported from it",
        "pros": "Transactions and concurrency-safe status updates; easy filters for Compare; one file.",
        "cons": "Two sources of truth unless runs.tsv is generated; schema migrations; harder static export."
       },
       {
        "label": "C) DuckDB querying runs.tsv and Parquet artifacts in place",
        "pros": "SQL over the existing TSV without import; fast analytics for Compare and reports.",
        "cons": "Not built for many small transactional writes (status per generation); extra dependency; file locking still needed for writes."
       }
      ],
      "recommendation": "A behind a repository interface so B can replace it later, because runs.tsv is already the record of truth and the static demo needs files anyway. Revisit if concurrent jobs corrupt the index.",
      "blocks": [
       "E10-S06",
       "E10-S08"
      ]
     },
     "resolves": [],
     "depends_on": [
      "E10-S01",
      "E05-S05"
     ],
     "priority": "must",
     "size": "S",
     "estimate": {
      "tokens": 40000,
      "model": "opus",
      "why": "Data-architecture trade-off that affects CLI, API and the static demo.",
      "effort": "high"
     },
     "tags": [
      "api",
      "data"
     ],
     "check": "kb/04 contains the persistence D-entry with a Why; blocked stories are listed in it.",
     "status": "todo"
    },
    {
     "id": "E10-S05",
     "title": "Decide job execution and progress streaming",
     "type": "decision",
     "user_story": "As Leo, I want to choose how long optimizer jobs run and how their progress reaches the browser, so that the Optimizer screen updates live without a fragile setup.",
     "description": "A GA run (100 individuals x 50 generations x 10 training days) takes seconds to minutes. The API must start it without blocking, report best/mean fitness and best weights each generation, allow stop/resume, and keep results deterministic. This decision covers both the executor and the transport; stop and resume are plain POSTs in every option.",
     "acceptance_criteria": [
      "Three options with pros/cons and a recommendation are presented; Leo's choice is recorded in kb/04 with a Why and Revisit-if.",
      "The entry states how determinism is preserved under the chosen executor (e.g. GA parallel evaluation stays seeded per individual).",
      "The entry notes whether the live twin (E17) would reuse the transport.",
      "No code is written in this story."
     ],
     "subtasks": [
      {
       "id": "E10-S05-T01",
       "title": "Measure a realistic job",
       "detail": "Time one CLI GA run with the default config to size the problem (seconds per generation)."
      },
      {
       "id": "E10-S05-T02",
       "title": "Check the GA progress hook",
       "detail": "Confirm the E06 GA exposes a per-generation callback and a cancellation check; list what is missing."
      },
      {
       "id": "E10-S05-T03",
       "title": "Present options and wait",
       "detail": "Show Leo the 2-3 options with pros/cons and the recommendation, then stop until he chooses; an unanswered proposal stays open."
      },
      {
       "id": "E10-S05-T04",
       "title": "Record the decision",
       "detail": "Write the D-entry in kb/04-decisions.md with Context, Options, Decision, Why, Rejected and Revisit-if, and update the Now line in kb/05-progress.md."
      }
     ],
     "decision": {
      "question": "How are long jobs executed and how does progress reach the browser?",
      "options": [
       {
        "label": "A) In-process job manager (asyncio task, GA in a worker process/thread) + Server-Sent Events",
        "pros": "One-way stream fits progress; EventSource reconnects by itself and Last-Event-ID allows replay; plain HTTP, testable with curl; no broker.",
        "cons": "Jobs die with the server process (mitigated by checkpoints); single machine only; gzip middleware must be disabled on the stream route."
       },
       {
        "label": "B) Same job manager + WebSocket",
        "pros": "Bidirectional, so stop/resume could ride the same socket; reusable by the live twin (E17).",
        "cons": "Reconnect and replay written by hand; more protocol code; harder to test and proxy."
       },
       {
        "label": "C) External queue (RQ or Celery + Redis) + polling GET /jobs/{id}",
        "pros": "Jobs survive restarts; scales to many workers.",
        "cons": "Redis service to run; heavy for a solo local project and free CI; polling feels laggy."
       }
      ],
      "recommendation": "A, because progress is one-way, SSE is the report's default fit, nothing extra runs locally or in CI, and WebSocket can still be added for E17.",
      "blocks": [
       "E10-S06",
       "E10-S07",
       "E11-S13"
      ]
     },
     "resolves": [],
     "depends_on": [
      "E10-S01",
      "E06-S05"
     ],
     "priority": "must",
     "size": "S",
     "estimate": {
      "tokens": 40000,
      "model": "opus",
      "why": "Concurrency and transport trade-offs need careful reasoning about determinism.",
      "effort": "high"
     },
     "tags": [
      "api",
      "infra"
     ],
     "check": "kb/04 contains the job-execution D-entry with a Why.",
     "status": "todo"
    },
    {
     "id": "E10-S06",
     "title": "Run optimizer jobs asynchronously with live progress",
     "type": "feature",
     "user_story": "As the Optimizer screen, I want to start a GA run and receive best and mean fitness and the best weights every generation, so that the user watches learning happen instead of waiting on a frozen button.",
     "description": "Add `POST /api/v1/jobs` (kind optimize; population, generations, elite, mutation, seed, train day count) returning 202 and a job id, `GET /api/v1/jobs/{id}` for status and `GET /api/v1/jobs/{id}/events` streaming numbered `generation` events (gen, best, mean, std, best weights urgency/quick_jobs/waiting_time, elapsed, eta) and a final `done` event with the run id. Events are persisted per E10-S04 so late or reconnecting subscribers replay them. The API only calls the E06 GA through its progress callback.",
     "acceptance_criteria": [
      "A pop-20, 10-generation job returns 202 within 200 ms and streams exactly 10 generation events then done.",
      "Reconnecting with Last-Event-ID 5 replays events 6 to done with no duplicates and no gaps.",
      "The final best weights and fitness series equal a CLI run with the same config and seed.",
      "The run is persisted and appears once in runs.tsv, written by core code.",
      "Max concurrent jobs is configurable (default 1); extra jobs report status queued and start in order."
     ],
     "subtasks": [
      {
       "id": "E10-S06-T01",
       "title": "Model jobs",
       "detail": "Add a Job model with states queued, running, succeeded, failed, cancelled and a JobManager service with a registry backed by the persistence repository."
      },
      {
       "id": "E10-S06-T02",
       "title": "Bridge the GA callback",
       "detail": "Connect the E06 per-generation callback to a numbered event channel without changing GA logic."
      },
      {
       "id": "E10-S06-T03",
       "title": "Implement the stream route",
       "detail": "Implement the events endpoint with keep-alive pings and compression disabled on that route."
      },
      {
       "id": "E10-S06-T04",
       "title": "Replay from storage",
       "detail": "Serve missed events from the persisted events file when Last-Event-ID is given."
      },
      {
       "id": "E10-S06-T05",
       "title": "Test streaming and parity",
       "detail": "Consume the stream in tests with a tiny GA config and assert parity with the CLI result."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E10-S03",
      "E10-S04",
      "E10-S05",
      "E06-S05"
     ],
     "priority": "must",
     "size": "L",
     "estimate": {
      "tokens": 200000,
      "model": "opus",
      "why": "Async execution plus determinism and replay are easy to get subtly wrong.",
      "effort": "high"
     },
     "tags": [
      "api",
      "ml"
     ],
     "check": "`pytest tests/api/test_jobs_stream.py` passes and `curl -N localhost:8000/api/v1/jobs/<id>/events` prints one line per generation.",
     "status": "todo"
    },
    {
     "id": "E10-S07",
     "title": "Cancel, resume and recover optimizer jobs",
     "type": "feature",
     "user_story": "As a user, I want to stop a running optimisation and resume it later from its last checkpoint, so that a long run is never lost or stuck.",
     "description": "Add `POST /api/v1/jobs/{id}/cancel` (cooperative flag checked by the GA between generations) and `POST /api/v1/jobs/{id}/resume` (new job continuing from the E06 checkpoint, including the RNG state). On server start, jobs still marked running are set to interrupted and remain resumable. A cancelled-then-resumed run must equal an uninterrupted run with the same seed.",
     "acceptance_criteria": [
      "Cancelling during generation 3 of 10 ends within one generation; status is cancelled and a checkpoint for generation 3 exists.",
      "Resuming runs generations 4 to 10; the full fitness series and final weights equal an uninterrupted run with the same seed (test).",
      "Cancelling a finished job returns 409 problem+json; an unknown id returns 404.",
      "After a restart, orphaned running jobs show status interrupted with a resume action.",
      "A failed job exposes a short error message in the API; the stack trace goes to the log only."
     ],
     "subtasks": [
      {
       "id": "E10-S07-T01",
       "title": "Add a cancellation token",
       "detail": "Pass a cooperative cancel token from JobManager through the service into the GA loop."
      },
      {
       "id": "E10-S07-T02",
       "title": "Resume from checkpoint",
       "detail": "Load population, generation number and the numpy bit-generator state from the E06 checkpoint and continue the same event numbering."
      },
      {
       "id": "E10-S07-T03",
       "title": "Recover on startup",
       "detail": "Mark running jobs as interrupted when the app starts."
      },
      {
       "id": "E10-S07-T04",
       "title": "Define error rules",
       "detail": "Return 404/409 problem+json for invalid transitions and log stack traces separately."
      },
      {
       "id": "E10-S07-T05",
       "title": "Prove equivalence",
       "detail": "Write a test comparing cancel-at-3-then-resume with a straight run, generation by generation."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E10-S06",
      "E06-S06"
     ],
     "priority": "must",
     "size": "M",
     "estimate": {
      "tokens": 100000,
      "model": "sonnet",
      "why": "Well-specified lifecycle work; the equivalence test catches mistakes.",
      "effort": "medium"
     },
     "tags": [
      "api",
      "ml"
     ],
     "check": "`pytest tests/api/test_jobs_lifecycle.py` passes, including the cancel+resume equivalence test.",
     "status": "todo"
    },
    {
     "id": "E10-S08",
     "title": "Expose scenario, evaluation and results endpoints",
     "type": "feature",
     "user_story": "As the Scenarios and Compare screens, I want to run what-ifs and policy comparisons on held-out days and browse past runs, so that every number in the UI comes from the same evaluation code as the CLI.",
     "description": "Add `POST /api/v1/scenarios/run` (scenario patch, policies, day set, n days) as a job kind returning before/after KPIs per policy; `POST /api/v1/evaluations` wrapping E07 (per-day scores, means, bootstrap CIs, win/tie/loss, adjusted p-values); `GET /api/v1/runs` with filters and pagination, `GET /api/v1/runs/{id}` and `GET /api/v1/runs/{id}/schedule?day=`; and saved scenarios CRUD stored as files. Test days are never selectable for training through the API.",
     "acceptance_criteria": [
      "Running \"Weld down 120 min\" with closest_deadline_first on the test days returns the same before/after on-time rate as the E08 CLI.",
      "An evaluation of GA vs oldest_first vs closest_deadline_first returns CI bounds and win/tie/loss counts equal to the E07 report for the same seeds.",
      "`GET /runs?policy=ga&limit=20` paginates and filters; an unknown run id returns 404.",
      "A scenario patch with an unknown machine id returns 422 problem+json with the JSON path.",
      "A test asserts that an optimize job cannot be configured with test-split days (leakage guard)."
     ],
     "subtasks": [
      {
       "id": "E10-S08-T01",
       "title": "Add the scenario job kind",
       "detail": "Reuse JobManager so a scenario run over many days streams progress like an optimize job."
      },
      {
       "id": "E10-S08-T02",
       "title": "Wrap the evaluation",
       "detail": "Expose the E07 evaluation through a service and endpoint returning paired statistics."
      },
      {
       "id": "E10-S08-T03",
       "title": "List and fetch runs",
       "detail": "Implement runs listing, detail and per-day schedule fetch over the persistence repository."
      },
      {
       "id": "E10-S08-T04",
       "title": "Store saved scenarios",
       "detail": "Implement create/list/get/delete for saved scenarios as validated JSON files."
      },
      {
       "id": "E10-S08-T05",
       "title": "Test parity and leakage",
       "detail": "Assert API results equal CLI results for the 3 standard scenarios and that test days are rejected for training."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E10-S06",
      "E07-S03",
      "E08-S03"
     ],
     "priority": "must",
     "size": "L",
     "estimate": {
      "tokens": 200000,
      "model": "sonnet",
      "why": "Several endpoints over existing evaluation code; parity tests guide it.",
      "effort": "medium"
     },
     "tags": [
      "api",
      "ml"
     ],
     "check": "`pytest tests/api/test_scenarios_eval_runs.py` passes.",
     "status": "todo"
    },
    {
     "id": "E10-S09",
     "title": "Publish the OpenAPI contract and a typed TypeScript client",
     "type": "feature",
     "user_story": "As the frontend developer, I want a TypeScript client generated from the API's OpenAPI document, so that a renamed field breaks the build instead of the UI at runtime.",
     "description": "Export openapi.json with a task (e.g. `just openapi`) using sorted keys so it is stable, commit it, and generate a typed client package (e.g. openapi-typescript + openapi-fetch, or orval) into a small `clients/typescript/` package that E11 consumes. CI fails if the committed schema or the generated client is stale. SSE event payloads are documented as schema components even though OpenAPI cannot type the stream.",
     "acceptance_criteria": [
      "`just openapi` writes the same openapi.json byte for byte on repeated runs, and it is committed.",
      "A CI job fails when an endpoint changes and the schema or client was not regenerated.",
      "The generated client compiles with `tsc --noEmit` in CI.",
      "Every endpoint has a summary, tag, typed response models and at least one example payload.",
      "GenerationEvent and DoneEvent schemas appear under components."
     ],
     "subtasks": [
      {
       "id": "E10-S09-T01",
       "title": "Export the schema",
       "detail": "Add the export task with sorted keys and commit openapi.json."
      },
      {
       "id": "E10-S09-T02",
       "title": "Enrich the schema",
       "detail": "Add summaries, tags, examples and the SSE event components to the models."
      },
      {
       "id": "E10-S09-T03",
       "title": "Generate the client",
       "detail": "Generate the typed client into clients/typescript with its own package.json and tsconfig."
      },
      {
       "id": "E10-S09-T04",
       "title": "Add the staleness check",
       "detail": "Add a CI step that regenerates both and fails on any git diff."
      },
      {
       "id": "E10-S09-T05",
       "title": "Document usage",
       "detail": "Add a short section to the API docs page showing a typed call to /simulate."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E10-S08",
      "E11-S01"
     ],
     "priority": "must",
     "size": "M",
     "estimate": {
      "tokens": 100000,
      "model": "sonnet",
      "why": "Tooling and schema polish with clear checks.",
      "effort": "medium"
     },
     "tags": [
      "api",
      "infra"
     ],
     "check": "CI contract job is green; `git diff --exit-code openapi.json clients/` passes after regeneration.",
     "status": "todo"
    },
    {
     "id": "E10-S10",
     "title": "Lock API behaviour with contract tests and CLI parity",
     "type": "test",
     "user_story": "As Leo, I want an API test suite that proves determinism and parity with the CLI, so that the web app can never show a number the CLI would not reproduce.",
     "description": "Add property-based contract tests (schemathesis against openapi.json), parity tests (seeded days x every baseline policy through API vs CLI services), a GA job parity test, and a concurrency test showing two jobs with different seeds give the same result as when run alone. Add a coverage gate for the api package.",
     "acceptance_criteria": [
      "Schemathesis over all endpoints finds no 5xx and no schema violations.",
      "For 20 seeded days x 5 policies (oldest_first, closest_deadline_first, spt, critical_ratio, atc), API KPIs and schedule rows equal the CLI output exactly.",
      "Two concurrent optimize jobs with seeds 1 and 2 produce the same results as each run alone.",
      "api package coverage is at least 90% in CI.",
      "The suite runs in under 60 s in CI using small configs."
     ],
     "subtasks": [
      {
       "id": "E10-S10-T01",
       "title": "Add schemathesis",
       "detail": "Run schemathesis against the app in pytest with a bounded number of examples."
      },
      {
       "id": "E10-S10-T02",
       "title": "Write parity tests",
       "detail": "Parametrise seeds and policies and compare API JSON with the service output."
      },
      {
       "id": "E10-S10-T03",
       "title": "Write the concurrency test",
       "detail": "Start two jobs at once and compare with sequential runs."
      },
      {
       "id": "E10-S10-T04",
       "title": "Gate coverage",
       "detail": "Add a coverage threshold for the api package in the CI workflow."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E10-S09",
      "E10-S07"
     ],
     "priority": "must",
     "size": "M",
     "estimate": {
      "tokens": 100000,
      "model": "sonnet",
      "why": "Test writing over a known surface.",
      "effort": "medium"
     },
     "tags": [
      "api",
      "test"
     ],
     "check": "`pytest tests/api -q` result line shows all passed and coverage >= 90% for the api package.",
     "status": "todo"
    }
   ]
  },
  {
   "id": "E11",
   "phase": "M2",
   "title": "Pro web UI",
   "goal": "A professional, accessible, keyboard-friendly web app (Overview, Factory, Schedule Gantt, Optimizer live view, Scenarios, Compare) runs against the real API, passes e2e and axe checks in CI, and works in light and dark themes.",
   "showcase_value": "A Linear/Vercel-quality interface over a real simulator is what makes a visitor stay; a custom accessible Gantt and live-streamed optimizer show frontend depth beyond dashboard templates.",
   "kb_refs": [
    "kb/01 Step 8",
    "reports/ui-and-showcase.md sections 1-3"
   ],
   "stories": [
    {
     "id": "E11-S01",
     "title": "Confirm or change the frontend stack",
     "type": "decision",
     "user_story": "As Leo, I want to confirm or change the frontend stack for the pro UI, so that the M2 app is built on a stack chosen on purpose rather than inherited from the quick M1 demo.",
     "description": "E09-S01 picked the M1 demo framework (possibly Streamlit or NiceGUI). The pro UI has higher demands: a custom interactive Gantt, live streaming, WCAG 2.2 AA, keyboard operation and Playwright tests. This story re-opens the stack question for M2 only; the M1 demo can stay as it is.",
     "acceptance_criteria": [
      "The proposal starts from the E09-S01 choice and says explicitly whether it is kept or replaced for M2.",
      "Three options with pros/cons and a recommendation are presented; Leo's choice is in kb/04 with a Why.",
      "The entry names the chart library and the Gantt approach (custom SVG vs library) and their licences.",
      "No code is written in this story."
     ],
     "subtasks": [
      {
       "id": "E11-S01-T01",
       "title": "Review the M1 demo",
       "detail": "Read the E09 demo code and decision to list what can be reused (data loading, screens) under each option."
      },
      {
       "id": "E11-S01-T02",
       "title": "Check licences",
       "detail": "Confirm the licences of the candidate component, chart and Gantt libraries (avoid GPL or paid Gantt packages)."
      },
      {
       "id": "E11-S01-T03",
       "title": "Present options and wait",
       "detail": "Show Leo the 2-3 options with pros/cons and the recommendation, then stop until he chooses; an unanswered proposal stays open."
      },
      {
       "id": "E11-S01-T04",
       "title": "Record the decision",
       "detail": "Write the D-entry in kb/04-decisions.md with Context, Options, Decision, Why, Rejected and Revisit-if, and update the Now line in kb/05-progress.md."
      }
     ],
     "decision": {
      "question": "Which stack builds the pro web UI (confirm or change the E09-S01 demo choice)?",
      "options": [
       {
        "label": "A) React + Vite + TypeScript + Tailwind + shadcn/ui + TanStack Query/Table + ECharts, custom SVG Gantt",
        "pros": "Full UX control; strongest portfolio signal; typed client from OpenAPI; large ecosystem; Playwright and axe well supported; all MIT/Apache-2.0.",
        "cons": "Second toolchain (Node, pnpm); the most work; needs its own build and deploy story."
       },
       {
        "label": "B) SvelteKit + TypeScript + Tailwind + ECharts, custom SVG Gantt",
        "pros": "Less boilerplate; reactive stores suit streamed progress; small bundles.",
        "cons": "Smaller component ecosystem (shadcn port only); less recruiter recognition; fewer examples for accessible complex widgets."
       },
       {
        "label": "C) Stay in Python: extend the M1 NiceGUI/Streamlit demo",
        "pros": "One language; fastest to extend; NiceGUI has websocket updates built in.",
        "cons": "Hard to reach professional polish and WCAG AA; custom keyboard-operable Gantt is difficult; weaker frontend signal; no typed client."
       }
      ],
      "recommendation": "A, because the UI report recommends it for UX control and portfolio signal, it consumes the E10 typed client, and the M1 demo can stay as the quick Python demo.",
      "blocks": [
       "E11-S02",
       "E10-S09"
      ]
     },
     "resolves": [],
     "depends_on": [
      "E09-S01",
      "E10-S01"
     ],
     "priority": "must",
     "size": "S",
     "estimate": {
      "tokens": 40000,
      "model": "opus",
      "why": "Stack decision shapes all of M2; needs balanced trade-offs.",
      "effort": "high"
     },
     "tags": [
      "ui"
     ],
     "check": "kb/04 contains the frontend-stack D-entry with a Why; kb/05 Now line points to E11-S02.",
     "status": "todo"
    },
    {
     "id": "E11-S02",
     "title": "Scaffold the web app and wire the typed API client",
     "type": "chore",
     "user_story": "As a frontend developer, I want a scaffolded web app with lint, typecheck, unit tests and the generated API client wired in, so that every screen story starts from a working, tested base.",
     "description": "Create `web/` with the chosen stack (if A: Vite + React + strict TypeScript, pnpm, ESLint, Prettier, Vitest + Testing Library, TanStack Query provider). Consume `clients/typescript` from E10-S09, configure the API base URL by env and a dev proxy to the local API. A single placeholder page lists the machine names from `GET /api/v1/factory` to prove the wiring. Add a CI job for lint, typecheck, test and build.",
     "acceptance_criteria": [
      "With the API running, `pnpm dev` shows Cut, Weld, Paint, Assemble loaded from the API, not hard-coded.",
      "`pnpm lint && pnpm typecheck && pnpm test && pnpm build` pass locally and in CI.",
      "TypeScript strict mode is on and the build fails on a type error in an API call.",
      "The task runner has `web` and `web-test` targets documented in CONTRIBUTING."
     ],
     "subtasks": [
      {
       "id": "E11-S02-T01",
       "title": "Create the app",
       "detail": "Scaffold the app with the chosen tool, strict tsconfig and path aliases."
      },
      {
       "id": "E11-S02-T02",
       "title": "Add quality tooling",
       "detail": "Configure ESLint, Prettier and Vitest with one sample component test."
      },
      {
       "id": "E11-S02-T03",
       "title": "Wire the client",
       "detail": "Add the TanStack Query provider and a typed `useFactory()` hook calling the generated client."
      },
      {
       "id": "E11-S02-T04",
       "title": "Proxy to the API",
       "detail": "Configure the dev proxy and env-based base URL for local and preview builds."
      },
      {
       "id": "E11-S02-T05",
       "title": "Add CI",
       "detail": "Add a web job to the CI workflow running lint, typecheck, test and build with pnpm cache."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E11-S01",
      "E10-S09",
      "E10-S03"
     ],
     "priority": "must",
     "size": "M",
     "estimate": {
      "tokens": 100000,
      "model": "sonnet",
      "why": "Boilerplate setup with a few integration points.",
      "effort": "medium"
     },
     "tags": [
      "ui",
      "infra"
     ],
     "check": "CI web job is green and the placeholder page lists the 4 machines from the API.",
     "status": "todo"
    },
    {
     "id": "E11-S03",
     "title": "Create design tokens, light/dark themes and base components",
     "type": "feature",
     "user_story": "As a user, I want a consistent, readable interface in light and dark mode, so that the app looks professional and is comfortable to use.",
     "description": "Define tokens as CSS variables (colour roles background, surface, surface-raised, border, text, text-muted, primary, accent, success, warning, danger, info; type scale 12/14/16/20/24/32 with tabular numerals; 4 px spacing; 8 px radius) with a light and a dark set, `prefers-color-scheme` default and a stored user choice. Define machine status colours (running green, idle grey, waiting amber, blocked orange, down red with hatch, maintenance blue), each paired with an icon and label, an SVG hatch pattern for late/down, and a colour-blind-safe categorical palette of up to 6 order colours. Build base components (Button, IconButton, Card, KpiCard, StatusPill, Tabs, DataTable, Drawer, Dialog, Tooltip, Select, NumberInput, Toast) and a component gallery route.",
     "acceptance_criteria": [
      "A contrast script checks every text/background token pair at 4.5:1 and UI/chart marks at 3:1 in both themes and fails CI otherwise.",
      "The theme toggle persists across reloads with no flash of the wrong theme.",
      "Every base component is keyboard operable and shows a visible 2 px focus ring.",
      "A lint rule or test fails if a hex colour appears outside the token file.",
      "The gallery route renders all components in both themes with zero serious axe violations."
     ],
     "subtasks": [
      {
       "id": "E11-S03-T01",
       "title": "Write the token file",
       "detail": "Define light and dark token sets as CSS variables and map them into the Tailwind config."
      },
      {
       "id": "E11-S03-T02",
       "title": "Add the status system",
       "detail": "Implement StatusPill with colour, icon and label for each machine status and the reusable hatch pattern."
      },
      {
       "id": "E11-S03-T03",
       "title": "Build base components",
       "detail": "Implement the base components on accessible primitives (e.g. Radix via shadcn/ui)."
      },
      {
       "id": "E11-S03-T04",
       "title": "Add the contrast check",
       "detail": "Write a script that computes WCAG contrast for token pairs and runs in CI."
      },
      {
       "id": "E11-S03-T05",
       "title": "Build the gallery",
       "detail": "Add a `/dev/components` route showing each component and state in both themes."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E11-S02"
     ],
     "priority": "must",
     "size": "L",
     "estimate": {
      "tokens": 200000,
      "model": "sonnet",
      "why": "Design-system build-out with clear, checkable rules.",
      "effort": "medium"
     },
     "tags": [
      "ui"
     ],
     "check": "`pnpm test` and the contrast check pass; the gallery route shows all components in light and dark.",
     "status": "todo"
    },
    {
     "id": "E11-S04",
     "title": "Build the app shell, navigation and keyboard shortcuts",
     "type": "feature",
     "user_story": "As a user, I want a clear sidebar, a top bar with the day and policy pickers and keyboard shortcuts, so that I can move around the app quickly and share a link to exactly what I see.",
     "description": "Left sidebar with six items (Overview, Factory, Schedule, Optimizer, Scenarios, Compare), collapsible, with icons and labels. Top bar with day picker (seed and day set: validation or test), policy selector, theme toggle and API status dot. Routing keeps view state in the URL (`?seed=42&policy=edd`) so links are shareable. Shortcuts: `g o`, `g f`, `g s`, `g p`, `g c`, `g x` and `?` for a shortcut dialog. Responsive: sidebar turns into a drawer below 1024 px and the shell works at 375 px.",
     "acceptance_criteria": [
      "Every route is reachable by click and by shortcut; `?` opens the shortcut list.",
      "Reloading `/schedule?seed=42&policy=edd` restores the same day and policy.",
      "A skip-to-content link and landmark roles (nav, main, banner) are present.",
      "At 375 px width the shell has no horizontal scroll and the drawer opens and closes with the keyboard.",
      "Shortcuts are ignored while typing in an input."
     ],
     "subtasks": [
      {
       "id": "E11-S04-T01",
       "title": "Add routing",
       "detail": "Set up the router with the six routes and URL search-param state for seed, day set and policy."
      },
      {
       "id": "E11-S04-T02",
       "title": "Build the sidebar",
       "detail": "Implement the collapsible sidebar with active state and the mobile drawer."
      },
      {
       "id": "E11-S04-T03",
       "title": "Build the top bar",
       "detail": "Implement day picker, policy selector (from GET /policies), theme toggle and health dot."
      },
      {
       "id": "E11-S04-T04",
       "title": "Add shortcuts",
       "detail": "Implement the shortcut handler and the `?` dialog, disabled inside form fields."
      },
      {
       "id": "E11-S04-T05",
       "title": "Test the shell",
       "detail": "Write component tests for URL state and shortcuts."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E11-S03"
     ],
     "priority": "must",
     "size": "M",
     "estimate": {
      "tokens": 100000,
      "model": "sonnet",
      "why": "Normal frontend implementation against a typed API.",
      "effort": "medium"
     },
     "tags": [
      "ui"
     ],
     "check": "`pnpm test` passes and manual check: all routes reachable by `g` shortcuts, URL state restored after reload.",
     "status": "todo"
    },
    {
     "id": "E11-S05",
     "title": "Add loading, empty and error states everywhere",
     "type": "feature",
     "user_story": "As a user, I want every view to show a skeleton while loading, a helpful empty state and a clear error with retry, so that I never face a blank or frozen screen.",
     "description": "Build shared `Skeleton`, `EmptyState` (icon, one sentence, one primary action) and `ErrorState` (problem+json title and detail, Retry) components, a per-route error boundary, toasts for job events, and an offline banner driven by `/api/health`. Skeletons appear only after 300 ms to avoid flicker. 422 field paths map to form fields. Use MSW in unit tests to simulate each state.",
     "acceptance_criteria": [
      "With the API stopped, every route shows ErrorState with a working Retry, never a blank page.",
      "With no runs stored, Overview shows \"No runs yet, run the demo day\" with one primary button that runs it.",
      "With a 1 s simulated delay, views show skeletons, not spinners; under 300 ms nothing flickers.",
      "A 422 response highlights the matching form field with the server message.",
      "Unit tests cover loading, empty, error and success for at least one view with MSW."
     ],
     "subtasks": [
      {
       "id": "E11-S05-T01",
       "title": "Build state components",
       "detail": "Implement Skeleton, EmptyState and ErrorState using tokens."
      },
      {
       "id": "E11-S05-T02",
       "title": "Add error boundaries",
       "detail": "Wrap each route in an error boundary that renders ErrorState."
      },
      {
       "id": "E11-S05-T03",
       "title": "Map problem+json",
       "detail": "Write a helper that turns problem+json into a display error and field errors."
      },
      {
       "id": "E11-S05-T04",
       "title": "Add health banner",
       "detail": "Poll /api/health and show an offline banner with reconnect."
      },
      {
       "id": "E11-S05-T05",
       "title": "Test with MSW",
       "detail": "Add MSW handlers and tests for each state."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E11-S04"
     ],
     "priority": "must",
     "size": "M",
     "estimate": {
      "tokens": 100000,
      "model": "sonnet",
      "why": "Normal frontend implementation against a typed API.",
      "effort": "medium"
     },
     "tags": [
      "ui",
      "test"
     ],
     "check": "`pnpm test` passes, including the MSW state tests.",
     "status": "todo"
    },
    {
     "id": "E11-S06",
     "title": "Set up Playwright e2e tests with axe accessibility checks",
     "type": "test",
     "user_story": "As Leo, I want end-to-end tests that drive the real app against the real API with accessibility checks, so that every later screen ships with a test that proves it works.",
     "description": "Configure Playwright to start the API (with a seeded fixture data dir) and the web preview build, add fixtures for a known demo day seed, an axe-core helper `expectNoA11yViolations(page)` run in light and dark, first specs for shell navigation and theme toggle, and a CI job that uploads traces on failure. Each later E11 screen story adds its own spec here.",
     "acceptance_criteria": [
      "`pnpm e2e` runs headless Chromium locally against the real API; CI also runs WebKit.",
      "The shell spec visits all six routes with zero serious or critical axe violations in both themes.",
      "A failing test uploads its Playwright trace as a CI artifact.",
      "The e2e job finishes in under 3 minutes.",
      "The fixture data dir makes results deterministic (same seed, same KPIs on every run)."
     ],
     "subtasks": [
      {
       "id": "E11-S06-T01",
       "title": "Configure Playwright",
       "detail": "Add the config with webServer entries for the API and the preview build."
      },
      {
       "id": "E11-S06-T02",
       "title": "Add fixtures",
       "detail": "Create a fixture factory data dir and a demo-day seed shared by all specs."
      },
      {
       "id": "E11-S06-T03",
       "title": "Add the axe helper",
       "detail": "Wrap @axe-core/playwright in a helper that fails on serious and critical issues."
      },
      {
       "id": "E11-S06-T04",
       "title": "Write shell specs",
       "detail": "Test navigation, shortcuts and theme toggle."
      },
      {
       "id": "E11-S06-T05",
       "title": "Add the CI job",
       "detail": "Run e2e in CI with browser cache and trace upload on failure."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E11-S05"
     ],
     "priority": "must",
     "size": "M",
     "estimate": {
      "tokens": 100000,
      "model": "sonnet",
      "why": "Test infrastructure with known tools.",
      "effort": "medium"
     },
     "tags": [
      "ui",
      "test",
      "infra"
     ],
     "check": "CI e2e job is green; `pnpm e2e` result line shows all specs passed.",
     "status": "todo"
    },
    {
     "id": "E11-S07",
     "title": "Build the Overview screen",
     "type": "feature",
     "user_story": "As a factory manager, I want one screen with the day's KPIs, machine and worker status and quick what-if shortcuts, so that I understand the factory at a glance.",
     "description": "Four KPI cards (on-time rate, total tardiness, makespan, utilisation) for the URL's day and policy, each with the delta vs the best baseline (lower-is-better handled for tardiness and makespan) and a sparkline over recent runs. Four Andon-style machine tiles (Cut, Weld, Paint, Assemble) with status colour, icon, label, current job and queue length at end of day (or at the playback time later). Worker chips for Ana, Ben and Chloé with current task and utilisation. A last-optimizer-run card and three what-if buttons that open the Scenario builder prefilled.",
     "acceptance_criteria": [
      "KPI values equal the `POST /simulate` response for the URL's seed and policy (e2e assertion against the API).",
      "Deltas show the right sign, wording and icon, including lower-is-better KPIs.",
      "Machine tiles show a text label and icon, never colour alone.",
      "The empty state appears when no runs exist; the what-if buttons open Scenarios with the preset filled.",
      "The layout is 4 columns on desktop, 2 on tablet, 1 on mobile, and the axe check passes."
     ],
     "subtasks": [
      {
       "id": "E11-S07-T01",
       "title": "Build KPI cards",
       "detail": "Implement KpiCard with value, unit, delta and sparkline from GET /runs."
      },
      {
       "id": "E11-S07-T02",
       "title": "Build machine tiles",
       "detail": "Implement the Andon tiles from the simulate result and event log."
      },
      {
       "id": "E11-S07-T03",
       "title": "Build worker chips",
       "detail": "Show each worker's current task and utilisation from the schedule rows."
      },
      {
       "id": "E11-S07-T04",
       "title": "Add shortcuts and last run",
       "detail": "Add the last-optimizer-run card and the three what-if buttons."
      },
      {
       "id": "E11-S07-T05",
       "title": "Write the e2e spec",
       "detail": "Add an Overview spec comparing values with a direct API call."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E11-S06",
      "E10-S08"
     ],
     "priority": "must",
     "size": "M",
     "estimate": {
      "tokens": 100000,
      "model": "sonnet",
      "why": "Normal frontend implementation against a typed API.",
      "effort": "medium"
     },
     "tags": [
      "ui"
     ],
     "check": "`pnpm e2e overview.spec.ts` passes with no axe violations.",
     "status": "todo"
    },
    {
     "id": "E11-S08",
     "title": "Build the Factory screen (read-only)",
     "type": "feature",
     "user_story": "As a curious visitor, I want to see the factory's machines, durations and worker skills clearly, so that I understand what the simulator and the optimizer work with.",
     "description": "Show the route Cut -> Weld -> Paint -> Assemble as a small diagram, a durations table (City and Kids x 4 steps), a worker skill matrix (Ana, Ben, Chloé x steps) with speeds and effective durations (e.g. Ana on Assemble at 0.8) computed by the core and returned by the API, and a capacity summary (worker-minutes available vs a typical day's load). All values come from `GET /api/v1/factory`.",
     "acceptance_criteria": [
      "Changing a duration in the data file and reloading changes the screen with no frontend change.",
      "Effective durations shown equal the core computation returned by the API (no maths in the frontend).",
      "The skill matrix is a real table with row and column headers readable by a screen reader.",
      "A \"Copy as JSON\" button copies the factory data.",
      "The e2e spec and axe check pass."
     ],
     "subtasks": [
      {
       "id": "E11-S08-T01",
       "title": "Draw the route diagram",
       "detail": "Render the 4-step route as an accessible SVG with a text alternative."
      },
      {
       "id": "E11-S08-T02",
       "title": "Build the tables",
       "detail": "Render durations and the skill matrix with DataTable, using tabular numerals."
      },
      {
       "id": "E11-S08-T03",
       "title": "Add capacity summary",
       "detail": "Show available worker-minutes vs the demo day's required minutes from the API."
      },
      {
       "id": "E11-S08-T04",
       "title": "Write the e2e spec",
       "detail": "Assert values against GET /factory."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E11-S06"
     ],
     "priority": "must",
     "size": "S",
     "estimate": {
      "tokens": 40000,
      "model": "sonnet",
      "why": "Small read-only screen.",
      "effort": "medium"
     },
     "tags": [
      "ui",
      "data"
     ],
     "check": "`pnpm e2e factory.spec.ts` passes.",
     "status": "todo"
    },
    {
     "id": "E11-S09",
     "title": "Add a validated factory editor with diff and draft simulation",
     "type": "feature",
     "user_story": "As a factory manager, I want to edit durations, skills and speeds with instant validation and try a draft before saving, so that I can explore changes without breaking the factory file.",
     "description": "Edit mode on the Factory screen for durations, worker skills and speeds. Validation uses a thin `POST /api/v1/factory/validate` endpoint backed by the E01 schema, with inline errors at the field. A diff panel lists changes against the saved file. \"Simulate with draft\" passes the draft as the factory override to `/simulate` and shows the KPI delta. Saving writes a new versioned file under `data/factories/`; the default file is never overwritten silently. Reset restores the default.",
     "acceptance_criteria": [
      "Entering speed 0 for Ben on Weld shows the server's validation message at that field.",
      "The diff lists exactly the changed fields with old and new values.",
      "\"Simulate with draft\" shows the KPI delta vs the saved factory for the current day and policy.",
      "Saving creates a new versioned file and the default file is unchanged unless the user confirms in a dialog.",
      "All edits are possible with the keyboard only."
     ],
     "subtasks": [
      {
       "id": "E11-S09-T01",
       "title": "Add validate and save endpoints",
       "detail": "Add thin validate and save-draft endpoints that only call the E01 loader and schema."
      },
      {
       "id": "E11-S09-T02",
       "title": "Build edit mode",
       "detail": "Turn the tables into editable NumberInput and skill toggles with field-level errors."
      },
      {
       "id": "E11-S09-T03",
       "title": "Build the diff panel",
       "detail": "Compute and show the diff between draft and saved data."
      },
      {
       "id": "E11-S09-T04",
       "title": "Simulate the draft",
       "detail": "Call /simulate with the override and show deltas with KpiCard."
      },
      {
       "id": "E11-S09-T05",
       "title": "Write tests",
       "detail": "Add API tests for validation and an e2e spec for edit, simulate and reset."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E11-S08",
      "E01-S02"
     ],
     "priority": "should",
     "size": "L",
     "estimate": {
      "tokens": 200000,
      "model": "sonnet",
      "why": "Form-heavy feature with a small API addition.",
      "effort": "medium"
     },
     "tags": [
      "ui",
      "api",
      "data"
     ],
     "check": "`pytest tests/api/test_factory_edit.py` and `pnpm e2e factory-editor.spec.ts` pass.",
     "status": "todo"
    },
    {
     "id": "E11-S10",
     "title": "Render the schedule Gantt (static)",
     "type": "feature",
     "user_story": "As a planner, I want a clear Gantt of the day per machine with deadlines and late jobs marked, so that I can see at once what the policy did.",
     "description": "A custom SVG Gantt component: rows Cut, Weld, Paint, Assemble with an optional worker-lane toggle (Ana, Ben, Chloé); one bar per schedule row, coloured by order (categorical palette) or by status; a time axis for the factory day from the data file; deadline markers per order; late operations with a red outline plus diagonal hatch; a legend; and a data-table view toggle showing the same rows. Scale maths lives in a pure, unit-tested module.",
     "acceptance_criteria": [
      "For the demo day with oldest_first, there is one bar per schedule row and each bar's x and width match start and end within 1 px.",
      "Late operations have outline and hatch, and the legend explains both.",
      "The table view lists the same rows as the chart (unit test).",
      "Rendering 50 bars takes under 16 ms per frame on a laptop (measured in a test or devtools note).",
      "Both themes pass the axe check."
     ],
     "subtasks": [
      {
       "id": "E11-S10-T01",
       "title": "Write scale maths",
       "detail": "Implement time-to-pixel scales and row layout as pure functions with unit tests."
      },
      {
       "id": "E11-S10-T02",
       "title": "Render rows and bars",
       "detail": "Render machine rows, optional worker lanes and bars from the schedule rows."
      },
      {
       "id": "E11-S10-T03",
       "title": "Add markers and late styling",
       "detail": "Draw deadline markers and the late outline + hatch pattern."
      },
      {
       "id": "E11-S10-T04",
       "title": "Add legend and table view",
       "detail": "Add the legend and a DataTable toggle with the same data."
      },
      {
       "id": "E11-S10-T05",
       "title": "Write the e2e spec",
       "detail": "Assert bar count and a late bar's aria attributes for a known seed."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E11-S06",
      "E10-S03"
     ],
     "priority": "must",
     "size": "L",
     "estimate": {
      "tokens": 200000,
      "model": "sonnet",
      "why": "Custom SVG component with careful geometry; tests guide it.",
      "effort": "medium"
     },
     "tags": [
      "ui"
     ],
     "check": "`pnpm test gantt` and `pnpm e2e schedule.spec.ts` pass.",
     "status": "todo"
    },
    {
     "id": "E11-S11",
     "title": "Make the Gantt interactive and keyboard-accessible",
     "type": "feature",
     "user_story": "As a planner, I want to zoom, pan, hover and open any job, by mouse or keyboard, so that I can inspect exactly why the day turned out as it did.",
     "description": "Add zoom presets (1 h, 30 min, 5 min) plus ctrl-wheel/pinch, pan by drag, shift-wheel and buttons, a tooltip on hover and focus (order, model, worker, start, end, slack), and a side drawer opened by click or Enter with the job details and a placeholder slot for the decision explanation (filled by E14). Arrow keys move between bars (roving tabindex). Each bar has an aria-label such as \"Order 12, Weld, 09:10 to 09:40, late by 5 min\". The policy selector swaps the schedule with a transition that respects prefers-reduced-motion.",
     "acceptance_criteria": [
      "A keyboard-only user can reach every bar with arrow keys and open its drawer with Enter (Playwright spec).",
      "Bar aria-labels follow the agreed format, including \"late by N min\" when late.",
      "Zoom presets change the tick spacing; pan never scrolls past the day bounds.",
      "Tooltips appear on focus as well as hover.",
      "Switching policy updates bars and the KPI strip; with reduced motion there is no animation."
     ],
     "subtasks": [
      {
       "id": "E11-S11-T01",
       "title": "Add zoom and pan",
       "detail": "Implement zoom presets, wheel/pinch zoom and bounded pan on the scale module."
      },
      {
       "id": "E11-S11-T02",
       "title": "Add tooltip and drawer",
       "detail": "Implement the tooltip and the job drawer with a slot for explanations."
      },
      {
       "id": "E11-S11-T03",
       "title": "Add keyboard navigation",
       "detail": "Implement roving tabindex across rows and bars with arrow keys, Home and End."
      },
      {
       "id": "E11-S11-T04",
       "title": "Add aria labels",
       "detail": "Generate aria-labels from schedule rows with unit tests for the format."
      },
      {
       "id": "E11-S11-T05",
       "title": "Write the e2e spec",
       "detail": "Cover keyboard navigation, drawer and policy switching."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E11-S10"
     ],
     "priority": "must",
     "size": "L",
     "estimate": {
      "tokens": 200000,
      "model": "sonnet",
      "why": "Interaction and accessibility work on an existing component.",
      "effort": "medium"
     },
     "tags": [
      "ui"
     ],
     "check": "`pnpm e2e schedule-interaction.spec.ts` passes with no axe violations.",
     "status": "todo"
    },
    {
     "id": "E11-S12",
     "title": "Replay the day with a now-line synced to the event log",
     "type": "feature",
     "user_story": "As a visitor, I want to play the day like a video and see machines and queues change, so that the simulation feels alive and easy to follow.",
     "description": "Playback controls (play/pause, speed 1x/10x/60x, scrub) move a now-line across the Gantt; bars before now are solid, after now faded. Machine and queue state at time t come from the E02 event log through a shared selector, also used by the Overview tiles. Space toggles play; `?t=09:30` in the URL is restored; prefers-reduced-motion switches to step mode.",
     "acceptance_criteria": [
      "Scrubbing to 10:00 shows the same machine states and queue lengths as the event log at 10:00 (unit test on a fixture log).",
      "Space toggles play and pause; the scrubber is operable with arrow keys.",
      "`?t=09:30` is restored after reload.",
      "Playback runs smoothly (no dropped frames reported over a full demo day replay at 60x).",
      "With reduced motion, playback advances in discrete steps."
     ],
     "subtasks": [
      {
       "id": "E11-S12-T01",
       "title": "Write the state selector",
       "detail": "Implement stateAt(eventLog, t) as a pure function with tests."
      },
      {
       "id": "E11-S12-T02",
       "title": "Build playback controls",
       "detail": "Implement play, pause, speed and an accessible scrubber."
      },
      {
       "id": "E11-S12-T03",
       "title": "Draw the now-line",
       "detail": "Render the now-line and before/after bar styling in the Gantt."
      },
      {
       "id": "E11-S12-T04",
       "title": "Share with Overview",
       "detail": "Make Overview tiles read the same selector at the playback time."
      },
      {
       "id": "E11-S12-T05",
       "title": "Write the e2e spec",
       "detail": "Scrub to a time and assert a machine tile's status."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E11-S11",
      "E11-S07",
      "E02-S05"
     ],
     "priority": "must",
     "size": "M",
     "estimate": {
      "tokens": 100000,
      "model": "sonnet",
      "why": "Normal frontend implementation against a typed API.",
      "effort": "medium"
     },
     "tags": [
      "ui",
      "sim"
     ],
     "check": "`pnpm test stateAt` and `pnpm e2e playback.spec.ts` pass.",
     "status": "todo"
    },
    {
     "id": "E11-S13",
     "title": "Build the Optimizer screen with live convergence",
     "type": "feature",
     "user_story": "As a visitor, I want to start a GA run and watch fitness and weights update live, so that I see the AI learning instead of reading about it.",
     "description": "A run config form (population, generations, elite kept, mutation, seed, training days) with one-sentence help per field and defaults from the data file. Start calls `POST /jobs`; a `useJobEvents` hook subscribes to the stream with reconnect and Last-Event-ID. An ECharts line chart shows best and mean fitness with a std band per generation; a weight panel shows urgency, quick jobs and waiting time live; a progress bar shows ETA; a toast announces completion. Every chart has a data-table alternative.",
     "acceptance_criteria": [
      "Starting a small run updates the chart once per generation without page reload.",
      "Restarting the API mid-run leads to reconnect and replay with no duplicate or missing points.",
      "Invalid form values show the 422 message at the field; defaults match the data file.",
      "While running, the Start button shows progress and the page stays interactive.",
      "The chart's table view lists the same per-generation values."
     ],
     "subtasks": [
      {
       "id": "E11-S13-T01",
       "title": "Build the form",
       "detail": "Implement the config form with help text, defaults from the API and validation."
      },
      {
       "id": "E11-S13-T02",
       "title": "Write the stream hook",
       "detail": "Implement useJobEvents with EventSource, Last-Event-ID and dedupe by event id."
      },
      {
       "id": "E11-S13-T03",
       "title": "Build the charts",
       "detail": "Implement the convergence chart and the live weight panel with tokens-based colours."
      },
      {
       "id": "E11-S13-T04",
       "title": "Add progress and toasts",
       "detail": "Show progress with ETA and completion or failure toasts."
      },
      {
       "id": "E11-S13-T05",
       "title": "Write the e2e spec",
       "detail": "Run a tiny GA job end to end and assert N points are drawn."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E11-S07",
      "E10-S06"
     ],
     "priority": "must",
     "size": "L",
     "estimate": {
      "tokens": 200000,
      "model": "sonnet",
      "why": "Streaming UI with charts; well-defined API underneath.",
      "effort": "medium"
     },
     "tags": [
      "ui",
      "ml"
     ],
     "check": "`pnpm e2e optimizer.spec.ts` passes with a tiny GA config.",
     "status": "todo"
    },
    {
     "id": "E11-S14",
     "title": "Add optimizer stop/resume, population view and result card",
     "type": "feature",
     "user_story": "As a user, I want to stop and resume a run, see how the population spreads and get an honest final verdict, so that I trust what the optimizer found.",
     "description": "Stop and Resume buttons wired to E10-S07 with a checkpoint indicator; the chart continues seamlessly after resume. A population view (parallel coordinates or scatter of the three weights) scrubbable by generation, with a table fallback. A final card: evolved weights vs oldest_first and closest_deadline_first on held-out test days with 95% CIs and win/tie/loss from `/evaluations`. A history list of past optimizer runs opens any run's chart.",
     "acceptance_criteria": [
      "Stop ends within one generation and shows \"Cancelled at generation N\"; Resume continues the same chart.",
      "The result card numbers equal the E07 report for that run and seeds.",
      "Ties are shown explicitly (e.g. \"tie with closest deadline first on 62% of days\").",
      "The population view has a keyboard-operable generation slider and a table fallback.",
      "Opening a past run from the history list shows its stored convergence chart."
     ],
     "subtasks": [
      {
       "id": "E11-S14-T01",
       "title": "Wire stop and resume",
       "detail": "Call cancel and resume endpoints and keep chart continuity by event id."
      },
      {
       "id": "E11-S14-T02",
       "title": "Build the population view",
       "detail": "Render the three weights per individual for a chosen generation."
      },
      {
       "id": "E11-S14-T03",
       "title": "Build the result card",
       "detail": "Call /evaluations for the finished run and show means, CIs and win/tie/loss."
      },
      {
       "id": "E11-S14-T04",
       "title": "Add run history",
       "detail": "List past optimize runs from /runs and open their stored events."
      },
      {
       "id": "E11-S14-T05",
       "title": "Write the e2e spec",
       "detail": "Stop, resume and check the result card against the API."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E11-S13",
      "E10-S07",
      "E10-S08"
     ],
     "priority": "must",
     "size": "M",
     "estimate": {
      "tokens": 100000,
      "model": "sonnet",
      "why": "Normal frontend implementation against a typed API.",
      "effort": "medium"
     },
     "tags": [
      "ui",
      "ml"
     ],
     "check": "`pnpm e2e optimizer-control.spec.ts` passes.",
     "status": "todo"
    },
    {
     "id": "E11-S15",
     "title": "Build the Scenario builder with a before/after panel",
     "type": "feature",
     "user_story": "As a factory manager, I want to compose what-ifs (machine breaks, worker sick, rush order) and see their impact across many days, so that I can decide before it happens.",
     "description": "Cards for Machine breaks (machine, start, duration), Worker sick (worker, from, to) and Rush order (model, quantity, arrival, deadline). The scenario is shown as readable chips (\"Weld down 10:00-12:00\"), validated against the E08 patch schema. Run executes a scenario job over N held-out days under chosen policies; the before/after panel shows on-time rate and tardiness with CIs per policy and lists orders that become late on the example day, linking to the Gantt. Save and load scenarios.",
     "acceptance_criteria": [
      "The three preset scenarios (Weld down 2 h, Chloé sick, City x2 rush order) load in one click and their results equal the E08 CLI.",
      "An invalid patch (breakdown past the end of the day) shows an inline error from the API.",
      "Chips can be removed with the keyboard; the form is fully keyboard operable.",
      "Saved scenarios persist across API restarts.",
      "Each KPI in the before/after panel states its direction (\"lower is better\")."
     ],
     "subtasks": [
      {
       "id": "E11-S15-T01",
       "title": "Build scenario cards",
       "detail": "Implement the three cards with pickers fed by GET /factory."
      },
      {
       "id": "E11-S15-T02",
       "title": "Build the chip list",
       "detail": "Render the patch as removable chips with readable text."
      },
      {
       "id": "E11-S15-T03",
       "title": "Run and stream",
       "detail": "Start the scenario job and show progress over days."
      },
      {
       "id": "E11-S15-T04",
       "title": "Build the before/after panel",
       "detail": "Show per-policy before/after with CIs and the newly late orders linking to the Gantt."
      },
      {
       "id": "E11-S15-T05",
       "title": "Save and load",
       "detail": "Use the saved-scenarios endpoints and add an e2e spec for a preset."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E11-S12",
      "E10-S08",
      "E08-S05"
     ],
     "priority": "must",
     "size": "L",
     "estimate": {
      "tokens": 200000,
      "model": "sonnet",
      "why": "Normal frontend implementation against a typed API.",
      "effort": "medium"
     },
     "tags": [
      "ui",
      "sim"
     ],
     "check": "`pnpm e2e scenarios.spec.ts` passes and preset results match the CLI.",
     "status": "todo"
    },
    {
     "id": "E11-S16",
     "title": "Build the Compare view with confidence intervals",
     "type": "feature",
     "user_story": "As an engineer, I want to compare 2-4 policies or runs side by side with confidence intervals, so that I can judge differences honestly instead of eyeballing averages.",
     "description": "A picker for 2-4 runs, policies or scenarios (combobox from /runs and /policies). A KPI table with best-in-row highlighting (bold plus icon, respecting lower/higher is better), mean with 95% bootstrap CI, win/tie/loss vs a chosen reference and a significance marker from the Holm-adjusted p-values of E07. A CI forest plot. The selection is encoded in the URL.",
     "acceptance_criteria": [
      "Comparing GA vs closest_deadline_first vs oldest_first on test days shows the same means and CIs as the E07 report.",
      "Ties are shown explicitly, not hidden.",
      "Best-in-row is marked by weight and icon, not colour only.",
      "The table is sortable with the keyboard; the forest plot has a table alternative.",
      "Reloading the URL restores the selection."
     ],
     "subtasks": [
      {
       "id": "E11-S16-T01",
       "title": "Build the picker",
       "detail": "Implement the multi-select combobox with run metadata."
      },
      {
       "id": "E11-S16-T02",
       "title": "Build the KPI table",
       "detail": "Render the comparison table with CIs, best-in-row and significance markers."
      },
      {
       "id": "E11-S16-T03",
       "title": "Build the forest plot",
       "detail": "Draw CIs per policy per KPI with ECharts or SVG."
      },
      {
       "id": "E11-S16-T04",
       "title": "Encode in URL",
       "detail": "Store selection and reference in search params."
      },
      {
       "id": "E11-S16-T05",
       "title": "Write the e2e spec",
       "detail": "Compare three policies and assert values against /evaluations."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E11-S07",
      "E10-S08",
      "E07-S03"
     ],
     "priority": "must",
     "size": "M",
     "estimate": {
      "tokens": 100000,
      "model": "sonnet",
      "why": "Normal frontend implementation against a typed API.",
      "effort": "medium"
     },
     "tags": [
      "ui",
      "ml"
     ],
     "check": "`pnpm e2e compare.spec.ts` passes.",
     "status": "todo"
    },
    {
     "id": "E11-S17",
     "title": "Add a ghost-bar schedule diff and export to Compare",
     "type": "feature",
     "user_story": "As an engineer, I want to see exactly which jobs moved between two schedules and export the comparison, so that I can explain the difference and paste it into the README.",
     "description": "For a chosen day, a paired Gantt: the reference policy as ghost bars, the candidate solid, moved operations flagged with a badge and the shift in minutes. A delta waterfall of on-time contribution per order. Export the comparison as a Markdown table and a PNG in either theme.",
     "acceptance_criteria": [
      "For a day where GA and closest_deadline_first differ, the moved operations and their minute shifts equal a diff computed from the two schedules (unit test).",
      "Identical schedules show \"No difference\" instead of an empty chart.",
      "The Markdown export renders correctly on GitHub (checked by pasting into a test markdown file).",
      "PNG export works in light and dark.",
      "Moved-job badges have text, not colour alone."
     ],
     "subtasks": [
      {
       "id": "E11-S17-T01",
       "title": "Write the diff function",
       "detail": "Implement scheduleDiff(a, b) as a pure, tested function."
      },
      {
       "id": "E11-S17-T02",
       "title": "Render ghost bars",
       "detail": "Extend the Gantt with a ghost layer and moved-job badges."
      },
      {
       "id": "E11-S17-T03",
       "title": "Build the waterfall",
       "detail": "Show per-order on-time deltas."
      },
      {
       "id": "E11-S17-T04",
       "title": "Add exports",
       "detail": "Export Markdown and PNG of the comparison."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E11-S16",
      "E11-S11"
     ],
     "priority": "should",
     "size": "M",
     "estimate": {
      "tokens": 100000,
      "model": "sonnet",
      "why": "Normal frontend implementation against a typed API.",
      "effort": "medium"
     },
     "tags": [
      "ui"
     ],
     "check": "`pnpm test scheduleDiff` and `pnpm e2e compare-diff.spec.ts` pass.",
     "status": "todo"
    },
    {
     "id": "E11-S18",
     "title": "Add an onboarding tour, sample day and command palette",
     "type": "feature",
     "user_story": "As a first-time visitor, I want a short guided tour and a quick way to jump anywhere, so that I understand the app in under a minute.",
     "description": "A 5-step skippable tour (Overview, Schedule, Optimizer, Scenarios, Compare) shown on first visit and re-openable from the help menu; a \"Load sample day\" action that sets a known demo seed; a Cmd-K command palette to jump to routes, runs and saved scenarios and to toggle the theme. Esc closes everything and focus returns where it was.",
     "acceptance_criteria": [
      "The tour appears once per browser and can be restarted from the help menu.",
      "Cmd-K finds a run by id prefix and a scenario by name.",
      "With the tour or palette open, the axe check passes and focus is trapped correctly.",
      "Esc closes the overlay and returns focus to the trigger."
     ],
     "subtasks": [
      {
       "id": "E11-S18-T01",
       "title": "Build the tour",
       "detail": "Implement the tour steps anchored to elements with accessible dialogs."
      },
      {
       "id": "E11-S18-T02",
       "title": "Add sample day",
       "detail": "Add the sample-day action to the empty states and the help menu."
      },
      {
       "id": "E11-S18-T03",
       "title": "Build the palette",
       "detail": "Implement Cmd-K with routes, runs, scenarios and actions."
      },
      {
       "id": "E11-S18-T04",
       "title": "Write the e2e spec",
       "detail": "Test first-visit tour, skip, restart and palette search."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E11-S15",
      "E11-S16"
     ],
     "priority": "could",
     "size": "M",
     "estimate": {
      "tokens": 100000,
      "model": "sonnet",
      "why": "Normal frontend implementation against a typed API.",
      "effort": "medium"
     },
     "tags": [
      "ui"
     ],
     "check": "`pnpm e2e onboarding.spec.ts` passes.",
     "status": "todo"
    },
    {
     "id": "E11-S19",
     "title": "Run a full-journey e2e, accessibility and responsive audit",
     "type": "test",
     "user_story": "As Leo, I want one end-to-end journey plus accessibility and performance budgets in CI, so that the showcase keeps working and stays usable as features land.",
     "description": "A journey spec: load sample day, open the Schedule, run a tiny GA, stop and resume, run the Weld breakdown scenario, compare GA vs closest_deadline_first and export Markdown. Add Lighthouse CI budgets on key routes, axe on all routes in both themes, a viewport matrix (375, 768, 1280, 1920) and a committed keyboard-only checklist with results.",
     "acceptance_criteria": [
      "The journey spec passes in CI on Chromium and WebKit, and 5 consecutive local runs pass (no flakes).",
      "Lighthouse CI asserts accessibility 100 and performance at least 90 on Overview and Schedule.",
      "Axe reports no serious or critical issues on any route in either theme.",
      "No route has horizontal scroll at 375 px.",
      "The keyboard-only checklist is committed under docs with pass/fail per screen."
     ],
     "subtasks": [
      {
       "id": "E11-S19-T01",
       "title": "Write the journey spec",
       "detail": "Chain the steps with stable test ids and the fixture seed."
      },
      {
       "id": "E11-S19-T02",
       "title": "Add Lighthouse CI",
       "detail": "Configure budgets and run them on the preview build in CI."
      },
      {
       "id": "E11-S19-T03",
       "title": "Run the viewport matrix",
       "detail": "Parametrise key specs over the four viewports."
      },
      {
       "id": "E11-S19-T04",
       "title": "Do the keyboard audit",
       "detail": "Walk every screen with the keyboard only and record results."
      },
      {
       "id": "E11-S19-T05",
       "title": "Fix findings",
       "detail": "Fix the issues found or open follow-up stories for larger ones."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E11-S15",
      "E11-S17"
     ],
     "priority": "must",
     "size": "M",
     "estimate": {
      "tokens": 100000,
      "model": "sonnet",
      "why": "Test and audit work with known tools.",
      "effort": "medium"
     },
     "tags": [
      "ui",
      "test"
     ],
     "check": "CI e2e and Lighthouse jobs are green; checklist file committed.",
     "status": "todo"
    },
    {
     "id": "E11-S20",
     "title": "Add visual regression snapshots",
     "type": "test",
     "user_story": "As Leo, I want screenshot tests of the key screens, so that an accidental style change is caught before it reaches the showcase.",
     "description": "Playwright `toHaveScreenshot` for the six routes in both themes with deterministic data (fixture seed, frozen clock, bundled fonts), run in a Linux container to avoid OS rendering differences, with an update command documented.",
     "acceptance_criteria": [
      "Snapshots for 6 routes x 2 themes are committed.",
      "An intentional token change produces a visible diff in the CI report.",
      "Three consecutive CI runs pass with no snapshot drift.",
      "`pnpm e2e:update-snapshots` is documented in CONTRIBUTING."
     ],
     "subtasks": [
      {
       "id": "E11-S20-T01",
       "title": "Make rendering deterministic",
       "detail": "Freeze the clock, bundle fonts and disable animations in snapshot mode."
      },
      {
       "id": "E11-S20-T02",
       "title": "Add snapshot specs",
       "detail": "Capture the six routes in both themes."
      },
      {
       "id": "E11-S20-T03",
       "title": "Run in a container",
       "detail": "Run snapshot tests in the official Playwright Docker image in CI."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E11-S19"
     ],
     "priority": "could",
     "size": "S",
     "estimate": {
      "tokens": 40000,
      "model": "sonnet",
      "why": "Small test addition; determinism details need care.",
      "effort": "medium"
     },
     "tags": [
      "ui",
      "test"
     ],
     "check": "CI visual job is green on three consecutive runs.",
     "status": "todo"
    }
   ]
  },
  {
   "id": "E12",
   "phase": "M3",
   "title": "Optimal baseline (OR)",
   "goal": "Every evaluated day has a proven-optimal (or best-bound) schedule from an exact solver, every policy reports its optimality gap on the same held-out days, and replaying the optimal schedule in the simulator cross-checks the engine.",
   "showcase_value": "Turns \"GA beats EDD\" into \"closest deadline first is X% from optimal, the GA Y%\", and adds a differential test of the simulator against an independent model: rigour most portfolio projects lack.",
   "kb_refs": [
    "kb/01 Step 3",
    "kb/01 Step 6",
    "reports/ml-for-scheduling.md sections 1-3"
   ],
   "stories": [
    {
     "id": "E12-S01",
     "title": "Decide the exact solver and objective formulation",
     "type": "decision",
     "user_story": "As Leo, I want to choose the exact method and objective for the optimal day schedule, so that the optimality gap is measured on the same score the simulator uses.",
     "description": "The exact baseline must optimise the E03 scoring rule exactly (e.g. +100 per on-time order, capped minutes-late penalty), with the factory's skills, speeds, release times and precedence. Fractional effective durations (e.g. 35 / 0.8 = 43.75 min) may need integer scaling consistent with the E02 time model. This decision picks the solver family and how time is discretised.",
     "acceptance_criteria": [
      "Three options with pros/cons and a recommendation are presented; Leo's choice is in kb/04 with a Why.",
      "The entry states the time unit and scale factor so solver durations equal engine durations exactly, or documents the rounding.",
      "The entry states how the E03 score maps to the solver objective (including the penalty cap).",
      "The entry states that the optimum has perfect foresight and is a ceiling, not an online policy."
     ],
     "subtasks": [
      {
       "id": "E12-S01-T01",
       "title": "Read scoring and time decisions",
       "detail": "Read the E03 scoring decision, the E02 time-model decision and the Q1 speed-semantics decision."
      },
      {
       "id": "E12-S01-T02",
       "title": "Check duration granularity",
       "detail": "List all effective durations from the data file and find the smallest scale that makes them integers."
      },
      {
       "id": "E12-S01-T03",
       "title": "Present options and wait",
       "detail": "Show Leo the 2-3 options with pros/cons and the recommendation, then stop until he chooses; an unanswered proposal stays open."
      },
      {
       "id": "E12-S01-T04",
       "title": "Record the decision",
       "detail": "Write the D-entry in kb/04-decisions.md with Context, Options, Decision, Why, Rejected and Revisit-if, and update the Now line in kb/05-progress.md."
      }
     ],
     "decision": {
      "question": "Which exact method computes the optimal day schedule, and how is time discretised?",
      "options": [
       {
        "label": "A) OR-Tools CP-SAT with interval variables and optional intervals for worker alternatives",
        "pros": "Native scheduling primitives (NoOverlap, optional intervals); 32 operations solve in seconds; reports best bound and gap; Apache-2.0; deterministic with fixed seed and one worker.",
        "cons": "Integer time only, so fractional durations need a scale factor; solver internals are a black box; a sizeable dependency."
       },
       {
        "label": "B) MILP with big-M disjunctions (PuLP or HiGHS)",
        "pros": "Textbook formulation that is easy to explain; LP relaxation gives insight.",
        "cons": "Weak big-M bounds; worker alternatives multiply binaries; slower to prove optimality."
       },
       {
        "label": "C) Custom branch and bound over dispatch sequences",
        "pros": "No dependency; very educational.",
        "cons": "Much more code and bug risk; slow; no mature bound or gap machinery; only explores non-delay schedules unless extended."
       }
      ],
      "recommendation": "A, with time scaled to the smallest integer unit that makes every effective duration exact, because it is the standard tool for this problem size and gives a proven gap.",
      "blocks": [
       "E12-S02"
      ]
     },
     "resolves": [],
     "depends_on": [
      "E03-S01",
      "E02-S01",
      "E01-S03"
     ],
     "priority": "must",
     "size": "S",
     "estimate": {
      "tokens": 40000,
      "model": "opus",
      "why": "OR modelling decision; must stay consistent with several earlier decisions.",
      "effort": "high"
     },
     "tags": [
      "ml",
      "sim"
     ],
     "check": "kb/04 contains the exact-solver D-entry with a Why and the time scale factor.",
     "status": "todo"
    },
    {
     "id": "E12-S02",
     "title": "Model one day in CP-SAT: operations, precedence and machines",
     "type": "feature",
     "user_story": "As an engineer, I want an exact model of one day's operations on the four machines, so that I can compute the best possible schedule before adding worker constraints.",
     "description": "Create `src/<pkg>/optimal/cpsat_model.py` that builds a model from a factory and a day: one interval per operation (per order or per bike, following the Q4 decision), release times (Q5), precedence Cut -> Weld -> Paint -> Assemble, NoOverlap per machine and the objective from the E03 score. Workers are ignored in this story (nominal durations) so the model can be tested alone. The solution is extracted into the same ScheduleRow format the engine produces.",
     "acceptance_criteria": [
      "On a one-order day the optimal makespan equals the sum of the step durations from the data file.",
      "On the demo day, an independent validator (not the solver) confirms no machine overlap, precedence and release times.",
      "The objective value equals the E03 scorer applied to the extracted schedule.",
      "All durations come from the data file; no numbers are hard-coded in the model.",
      "A solve of the demo day without workers finishes in under 2 s."
     ],
     "subtasks": [
      {
       "id": "E12-S02-T01",
       "title": "Build the model",
       "detail": "Create interval variables per operation with start bounds from release times and end bounds from the day length."
      },
      {
       "id": "E12-S02-T02",
       "title": "Add precedence and machines",
       "detail": "Add Cut -> Weld -> Paint -> Assemble precedence and NoOverlap per machine."
      },
      {
       "id": "E12-S02-T03",
       "title": "Encode the objective",
       "detail": "Encode lateness indicators and capped tardiness so the objective equals the E03 score."
      },
      {
       "id": "E12-S02-T04",
       "title": "Extract the schedule",
       "detail": "Convert the solution into ScheduleRow objects."
      },
      {
       "id": "E12-S02-T05",
       "title": "Write the validator and tests",
       "detail": "Write an independent schedule validator and tests for the one-order and demo days."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E12-S01",
      "E05-S03"
     ],
     "priority": "must",
     "size": "L",
     "estimate": {
      "tokens": 200000,
      "model": "opus",
      "why": "Algorithm core: exact modelling must match the engine's semantics.",
      "effort": "high"
     },
     "tags": [
      "ml",
      "sim"
     ],
     "check": "`pytest tests/optimal/test_cpsat_machines.py` passes.",
     "status": "todo"
    },
    {
     "id": "E12-S03",
     "title": "Add workers: skills, speeds and worker no-overlap",
     "type": "feature",
     "user_story": "As an engineer, I want the exact model to include Ana, Ben and Chloé with their skills and speeds, so that the optimum respects the same dual-resource constraints as the simulator.",
     "description": "For each operation, add one optional interval per eligible worker with duration = base duration / speed (scaled per E12-S01), exactly one chosen, linked to the machine interval, and NoOverlap per worker. Support fixed unavailability windows for machines and workers so scenarios can reuse them. Extend the independent validator to worker constraints.",
     "acceptance_criteria": [
      "Over 200 seeded days, the validator finds no worker on two operations at once and no worker on a step they cannot do (e.g. Ana never on Weld).",
      "Paint uses Ben or Chloé and Assemble uses Ana or Chloé with the matching speed-adjusted duration.",
      "Scaled solver durations equal engine durations exactly for every worker/step/model pair (test).",
      "The demo day solves to OPTIMAL in under 5 s on a laptop.",
      "Unavailability windows are respected in a unit test with Weld down 10:00-12:00."
     ],
     "subtasks": [
      {
       "id": "E12-S03-T01",
       "title": "Add worker alternatives",
       "detail": "Create optional intervals per eligible worker and an exactly-one constraint per operation."
      },
      {
       "id": "E12-S03-T02",
       "title": "Add worker no-overlap",
       "detail": "Add NoOverlap per worker across all their optional intervals."
      },
      {
       "id": "E12-S03-T03",
       "title": "Add unavailability windows",
       "detail": "Add fixed intervals for machine down time and absent workers."
      },
      {
       "id": "E12-S03-T04",
       "title": "Extend the validator",
       "detail": "Check worker skills, speeds and no double booking."
      },
      {
       "id": "E12-S03-T05",
       "title": "Test on 200 days",
       "detail": "Run the validator on 200 generated days with a time limit and report status counts."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E12-S02"
     ],
     "priority": "must",
     "size": "L",
     "estimate": {
      "tokens": 200000,
      "model": "opus",
      "why": "Algorithm core with dual-resource constraints.",
      "effort": "high"
     },
     "tags": [
      "ml",
      "sim"
     ],
     "check": "`pytest tests/optimal/test_cpsat_workers.py` passes, including the 200-day validator run.",
     "status": "todo"
    },
    {
     "id": "E12-S04",
     "title": "Make solving deterministic, time-limited and cached",
     "type": "feature",
     "user_story": "As an engineer, I want solver runs that are reproducible, bounded in time and cached, so that evaluating 200 days is fast and gives the same numbers every time.",
     "description": "Fix solver parameters (one search worker or deterministic mode, random_seed from the day seed, configurable max time). Return status (OPTIMAL, FEASIBLE, INFEASIBLE, UNKNOWN), objective, best bound, relative gap and wall time. Cache solutions per (factory hash, day hash, objective version) under `results/optimal/`. Add a CLI command such as `optimal solve --seed 42` and write solve stats through the E05 runs.tsv writer.",
     "acceptance_criteria": [
      "Solving the same day twice returns an identical schedule.",
      "With a 0.1 s limit on a tight day, the result is FEASIBLE with bound and gap reported.",
      "A cache hit skips the solver (test with a call counter).",
      "The CLI prints status, objective, bound and gap.",
      "Solve rows appear in runs.tsv with config hash and git SHA."
     ],
     "subtasks": [
      {
       "id": "E12-S04-T01",
       "title": "Fix solver parameters",
       "detail": "Set seed, worker count and time limit from config, never from global state."
      },
      {
       "id": "E12-S04-T02",
       "title": "Return solve stats",
       "detail": "Return a SolveResult with status, objective, bound, gap and time."
      },
      {
       "id": "E12-S04-T03",
       "title": "Add the cache",
       "detail": "Store and load solutions keyed by factory, day and objective version hashes."
      },
      {
       "id": "E12-S04-T04",
       "title": "Add the CLI command",
       "detail": "Add `optimal solve` with seed and time-limit options."
      },
      {
       "id": "E12-S04-T05",
       "title": "Log to runs.tsv",
       "detail": "Write solve stats through the E05 writer."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E12-S03",
      "E05-S05"
     ],
     "priority": "must",
     "size": "M",
     "estimate": {
      "tokens": 100000,
      "model": "sonnet",
      "why": "Plumbing around an existing model; determinism is checked by tests.",
      "effort": "medium"
     },
     "tags": [
      "ml",
      "perf"
     ],
     "check": "`pytest tests/optimal/test_determinism_cache.py` passes and `optimal solve --seed 42` prints OPTIMAL with gap 0.",
     "status": "todo"
    },
    {
     "id": "E12-S05",
     "title": "Replay the optimal schedule in the simulator (differential test)",
     "type": "test",
     "user_story": "As Leo, I want the optimal schedule replayed through the simulator to give the same score, so that two independent implementations check each other.",
     "description": "Replay the CP-SAT schedule through the E02 engine and assert that the engine's score and KPIs equal the solver's. A dispatch-only engine may not be able to wait for a planned job (an optimal schedule can contain deliberate idle time), so first left-shift the solution and use a fixed-plan replay; if the E04 policy interface cannot express \"wait\", propose an engine plan-executor mode or a hold action to Leo before changing the interface (the E04 decision is binding). Run it as a property test over many seeded days.",
     "acceptance_criteria": [
      "On at least 200 seeded days, the replayed engine score equals the solver objective after left-shift.",
      "A mismatch prints the day seed and the first diverging operation.",
      "Engine invariants (no worker or machine double booking) hold during replay.",
      "Any discrepancy found is fixed or recorded in kb with its cause (engine bug or model bug).",
      "No change to the policy interface lands without a recorded decision."
     ],
     "subtasks": [
      {
       "id": "E12-S05-T01",
       "title": "Left-shift the solution",
       "detail": "Write a function that turns the solver schedule into a semi-active schedule with the same sequences."
      },
      {
       "id": "E12-S05-T02",
       "title": "Build the replay path",
       "detail": "Implement a FixedPlanPolicy or plan-executor mode that follows the per-machine and per-worker sequences."
      },
      {
       "id": "E12-S05-T03",
       "title": "Write the property test",
       "detail": "Use Hypothesis or seeded parametrisation over 200 days comparing scores and KPIs."
      },
      {
       "id": "E12-S05-T04",
       "title": "Report divergences",
       "detail": "Print the seed and the first diverging operation on failure."
      },
      {
       "id": "E12-S05-T05",
       "title": "Record findings",
       "detail": "Write any bug found and its fix in the step log in kb/05."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E12-S04",
      "E04-S02"
     ],
     "priority": "must",
     "size": "L",
     "estimate": {
      "tokens": 200000,
      "model": "opus",
      "why": "Tricky semantics (non-delay vs semi-active schedules) and debugging across two implementations.",
      "effort": "high"
     },
     "tags": [
      "test",
      "sim",
      "ml"
     ],
     "check": "`pytest tests/optimal/test_replay_differential.py` passes on 200 days.",
     "status": "todo"
    },
    {
     "id": "E12-S06",
     "title": "Add an optimality-gap column for every policy",
     "type": "feature",
     "user_story": "As an engineer, I want every policy's distance from the optimum on the same held-out days, so that I know how much headroom any smarter method could still win.",
     "description": "Extend the E07 evaluation: for each test day, solve (cached) and compute the gap per policy (relative to the optimum, or absolute when the optimal score is near zero, as decided in this story's description and documented). Report mean gap with bootstrap CI per policy (oldest_first, closest_deadline_first, spt, critical_ratio, atc, GA), solver status counts, and stratify by load (light, normal, tight). The optimum row is labelled \"CP-SAT (perfect foresight: a ceiling, not an online policy)\".",
     "acceptance_criteria": [
      "The results table has a gap column for every policy on the same test days.",
      "No policy has a negative gap on OPTIMAL days; a test asserts this (a negative gap means a bug).",
      "Days without an OPTIMAL status are flagged and counted in the report.",
      "The report includes the perfect-foresight caveat in plain words.",
      "runs.tsv rows carry the gap and solver status."
     ],
     "subtasks": [
      {
       "id": "E12-S06-T01",
       "title": "Define the gap metric",
       "detail": "Implement the gap formula and its near-zero fallback with tests."
      },
      {
       "id": "E12-S06-T02",
       "title": "Extend the evaluation",
       "detail": "Add the optimum to the E07 harness using the cache."
      },
      {
       "id": "E12-S06-T03",
       "title": "Stratify by load",
       "detail": "Group days by load class from the E05 generator and report gaps per class."
      },
      {
       "id": "E12-S06-T04",
       "title": "Update the report",
       "detail": "Add the gap column, status counts and the caveat to the generated report."
      },
      {
       "id": "E12-S06-T05",
       "title": "Add the sanity test",
       "detail": "Assert non-negative gaps on OPTIMAL days."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E12-S05",
      "E07-S03"
     ],
     "priority": "must",
     "size": "M",
     "estimate": {
      "tokens": 100000,
      "model": "opus",
      "why": "Statistics and honest reporting need care.",
      "effort": "high"
     },
     "tags": [
      "ml",
      "test"
     ],
     "check": "`pytest tests/optimal/test_gap.py` passes and the evaluation report shows a gap column for all policies.",
     "status": "todo"
    },
    {
     "id": "E12-S07",
     "title": "Compute the optimum under what-if scenarios",
     "type": "feature",
     "user_story": "As a factory manager, I want to know the best possible outcome under a breakdown, a sick worker or a rush order, so that I can tell whether a bad result is the policy's fault or simply unavoidable.",
     "description": "Apply E08 scenario patches to the exact model: machine down windows following the Q11 breakdown semantics, an absent worker removed, a rush order added with its arrival time (Q12). Add a \"best possible\" row to scenario reports and state explicitly when even the optimum cannot deliver the rush order on time.",
     "acceptance_criteria": [
      "For Weld down 120 min, the optimal on-time rate is not higher than the no-breakdown optimum on the same days.",
      "When the optimum misses the rush order's deadline, the report says so in one sentence.",
      "The differential replay test from E12-S05 passes on scenario days.",
      "Scenario reports show the optimum row next to every policy."
     ],
     "subtasks": [
      {
       "id": "E12-S07-T01",
       "title": "Map patches to the model",
       "detail": "Translate each E08 patch type into model changes."
      },
      {
       "id": "E12-S07-T02",
       "title": "Match breakdown semantics",
       "detail": "Implement the decided in-progress job behaviour for breakdowns."
      },
      {
       "id": "E12-S07-T03",
       "title": "Extend scenario reports",
       "detail": "Add the best-possible row and the rush-order feasibility sentence."
      },
      {
       "id": "E12-S07-T04",
       "title": "Test on scenario days",
       "detail": "Run the replay test and monotonicity checks on scenario days."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E12-S06",
      "E08-S05"
     ],
     "priority": "should",
     "size": "M",
     "estimate": {
      "tokens": 100000,
      "model": "sonnet",
      "why": "Extends an existing model with known patch types.",
      "effort": "medium"
     },
     "tags": [
      "ml",
      "sim"
     ],
     "check": "`pytest tests/optimal/test_scenarios_optimal.py` passes.",
     "status": "todo"
    },
    {
     "id": "E12-S08",
     "title": "Show the optimum in the API and UI",
     "type": "feature",
     "user_story": "As a visitor, I want to see how far each policy is from the optimum and compare the optimal schedule to the policy's, so that the gap is visible, not buried in a table.",
     "description": "Register a read-only `optimal` entry in the service registry (flagged perfect foresight) usable by `/simulate` with a time limit and the cache, and add gap fields to `/evaluations`. In the UI: an optimality-gap gauge per policy on Compare and Overview, a \"show optimal\" ghost layer on the Gantt reusing the E11-S17 ghost bars, and a tooltip with solver status.",
     "acceptance_criteria": [
      "`POST /simulate` with policy optimal returns the schedule, solver status and gap.",
      "UI gauge values equal the API values (e2e).",
      "The ghost layer toggle works with mouse and keyboard.",
      "A \"perfect foresight\" badge is visible wherever the optimum appears."
     ],
     "subtasks": [
      {
       "id": "E12-S08-T01",
       "title": "Register the optimum",
       "detail": "Add the optimal entry to the registry with time limit and cache."
      },
      {
       "id": "E12-S08-T02",
       "title": "Extend the API",
       "detail": "Add gap fields to evaluation responses and regenerate the client."
      },
      {
       "id": "E12-S08-T03",
       "title": "Add the gauge",
       "detail": "Build the gap gauge component with a text value and table fallback."
      },
      {
       "id": "E12-S08-T04",
       "title": "Add the ghost layer",
       "detail": "Overlay the optimal schedule on the Gantt with a toggle."
      },
      {
       "id": "E12-S08-T05",
       "title": "Write tests",
       "detail": "Add API and e2e tests for the optimum."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E12-S06",
      "E10-S08",
      "E11-S17"
     ],
     "priority": "should",
     "size": "M",
     "estimate": {
      "tokens": 100000,
      "model": "sonnet",
      "why": "Integration across existing API and UI pieces.",
      "effort": "medium"
     },
     "tags": [
      "ml",
      "ui",
      "api"
     ],
     "check": "`pytest tests/api/test_optimal.py` and `pnpm e2e optimal.spec.ts` pass.",
     "status": "todo"
    }
   ]
  },
  {
   "id": "E13",
   "phase": "M3",
   "title": "Reinforcement learning dispatcher",
   "goal": "A Gymnasium environment wraps the engine, a masked policy-gradient dispatcher is trained reproducibly over at least 5 seeds, and it is compared honestly with the GA, the rules and the CP-SAT ceiling on the same held-out days.",
   "showcase_value": "Shows the ability to frame scheduling as an MDP, train RL reproducibly and report a likely tie plainly, which signals scientific honesty over hype.",
   "kb_refs": [
    "kb/01 Step 5",
    "kb/01 Step 6",
    "reports/ml-for-scheduling.md sections 1-5"
   ],
   "stories": [
    {
     "id": "E13-S01",
     "title": "Decide whether and how to build an RL dispatcher",
     "type": "decision",
     "user_story": "As Leo, I want to decide if RL is worth building and with which library, so that I spend M3 effort where it pays off.",
     "description": "The ML report expects RL to tie or lose against closest deadline first and the GA at this size (about 32 decisions per day), with high seed variance. RL still adds breadth to the showcase. This decision chooses the stack or explicitly skips RL and documents why.",
     "acceptance_criteria": [
      "Three options with pros/cons and a recommendation are presented, including the option to skip.",
      "Leo's choice is in kb/04 with a Why and a Revisit-if.",
      "If RL is skipped, the entry says what the effort goes to instead and E13 stories are marked dropped.",
      "No code is written in this story."
     ],
     "subtasks": [
      {
       "id": "E13-S01-T01",
       "title": "Summarise expected payoff",
       "detail": "Quote the ML report's expected outcome and the token cost of E13-S02 to S07."
      },
      {
       "id": "E13-S01-T02",
       "title": "Check dependencies",
       "detail": "Check that PyTorch CPU, Gymnasium and sb3-contrib versions fit the pinned Python version."
      },
      {
       "id": "E13-S01-T03",
       "title": "Present options and wait",
       "detail": "Show Leo the 2-3 options with pros/cons and the recommendation, then stop until he chooses; an unanswered proposal stays open."
      },
      {
       "id": "E13-S01-T04",
       "title": "Record the decision",
       "detail": "Write the D-entry in kb/04-decisions.md with Context, Options, Decision, Why, Rejected and Revisit-if, and update the Now line in kb/05-progress.md."
      }
     ],
     "decision": {
      "question": "Which RL stack, if any, builds the dispatcher?",
      "options": [
       {
        "label": "A) Gymnasium + Stable-Baselines3 + sb3-contrib MaskablePPO (PyTorch, CPU)",
        "pros": "Maintained; action masking built in; seeding support; recognised by reviewers; little algorithm code to write.",
        "cons": "Heavy dependency (torch); less control over internals; bit-exact determinism needs fixed threads and flags."
       },
       {
        "label": "B) CleanRL-style single-file masked PPO written in the repo",
        "pros": "Every line readable and explainable; full control over seeding and logging.",
        "cons": "More code and bug risk; needs validation on a known env first; still needs torch."
       },
       {
        "label": "C) Skip RL and document why",
        "pros": "Honest given the low expected payoff; frees budget for E14/E15.",
        "cons": "Loses the RL line on the CV; the showcase covers fewer ML families."
       }
      ],
      "recommendation": "A, scoped as a study at priority could, because it reuses the env, held-out days and CP-SAT gap with the least new code; choose C if M3 time runs short.",
      "blocks": [
       "E13-S02"
      ]
     },
     "resolves": [],
     "depends_on": [
      "E07-S03",
      "E04-S01"
     ],
     "priority": "should",
     "size": "S",
     "estimate": {
      "tokens": 40000,
      "model": "opus",
      "why": "Scope and library decision with honest cost/benefit.",
      "effort": "high"
     },
     "tags": [
      "ml"
     ],
     "check": "kb/04 contains the RL D-entry with a Why.",
     "status": "todo"
    },
    {
     "id": "E13-S02",
     "title": "Wrap the engine as a Gymnasium environment with action masking",
     "type": "feature",
     "user_story": "As an ML engineer, I want the factory day as a Gymnasium environment, so that any RL algorithm can learn the same dispatch decision the GA learns.",
     "description": "Build `FactoryDispatchEnv`: `reset(seed)` draws a day from the E05 generator (train split only); at each decision point the action is the index of a waiting operation, the worker being chosen by the E04 worker rule (Q2 decision). The observation is fixed-size: per-slot features (remaining work, slack, waiting time, normalised like the E06 features), machine and worker free flags and time of day, padded, with `action_masks()` for empty slots. If the engine calls policies as callbacks, add a generator or coroutine adapter so the env can pause at decision points without changing engine semantics.",
     "acceptance_criteria": [
      "`gymnasium.utils.env_checker.check_env` passes.",
      "A random masked agent completes 100 days with no invalid action.",
      "Choosing the closest-deadline action at every step reproduces the E04 closest_deadline_first schedule and score exactly (parity test).",
      "`reset(seed)` is deterministic, and the env cannot produce a test-split day (assert).",
      "Observation normalisation statistics come from training days only."
     ],
     "subtasks": [
      {
       "id": "E13-S02-T01",
       "title": "Add the decision-point adapter",
       "detail": "Expose engine decision points through a generator or coroutine without changing results."
      },
      {
       "id": "E13-S02-T02",
       "title": "Define spaces",
       "detail": "Define the observation Box and Discrete action space with a slot limit derived from the data."
      },
      {
       "id": "E13-S02-T03",
       "title": "Implement masking",
       "detail": "Return a boolean mask of valid slots at each step."
      },
      {
       "id": "E13-S02-T04",
       "title": "Implement reset and step",
       "detail": "Draw seeded training days and advance to the next decision point or the end of the day."
      },
      {
       "id": "E13-S02-T05",
       "title": "Write parity and checker tests",
       "detail": "Run check_env, the random-agent test and the EDD parity test."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E13-S01",
      "E05-S04",
      "E06-S02"
     ],
     "priority": "could",
     "size": "L",
     "estimate": {
      "tokens": 200000,
      "model": "opus",
      "why": "Engine inversion of control and exact parity are subtle.",
      "effort": "high"
     },
     "tags": [
      "ml",
      "sim"
     ],
     "check": "`pytest tests/rl/test_env.py` passes, including the EDD parity test.",
     "status": "todo"
    },
    {
     "id": "E13-S03",
     "title": "Decide the reward design",
     "type": "decision",
     "user_story": "As Leo, I want to choose what reward the agent optimises, so that RL is trained on the same objective it is judged on.",
     "description": "The agent is evaluated on the E03 day score. A sparse terminal reward matches it exactly but makes credit assignment hard over about 32 decisions; a dense reward learns faster but can drift from the score. This decision fixes the main reward; the others become ablations in E13-S06.",
     "acceptance_criteria": [
      "Three reward options with pros/cons and a recommendation are presented.",
      "Leo's choice is in kb/04 with a Why.",
      "The entry states the test that proves the per-episode reward sum relates to the E03 score (equal, or equal up to a potential term).",
      "No training code is written in this story."
     ],
     "subtasks": [
      {
       "id": "E13-S03-T01",
       "title": "Measure episode length",
       "detail": "Count decision points per day over 100 training days to size the credit-assignment problem."
      },
      {
       "id": "E13-S03-T02",
       "title": "Write the reward equations",
       "detail": "Write each option as a formula over E03 score components."
      },
      {
       "id": "E13-S03-T03",
       "title": "Present options and wait",
       "detail": "Show Leo the 2-3 options with pros/cons and the recommendation, then stop until he chooses; an unanswered proposal stays open."
      },
      {
       "id": "E13-S03-T04",
       "title": "Record the decision",
       "detail": "Write the D-entry in kb/04-decisions.md with Context, Options, Decision, Why, Rejected and Revisit-if, and update the Now line in kb/05-progress.md."
      }
     ],
     "decision": {
      "question": "What reward does the RL agent optimise?",
      "options": [
       {
        "label": "A) Sparse terminal reward: the E03 day score at the end of the episode",
        "pros": "Exactly the evaluation objective; no shaping bias; simplest to explain.",
        "cons": "Hard credit assignment; slower, noisier learning."
       },
       {
        "label": "B) Dense reward: per-step tardiness increment plus on-time bonus at completion, built so the episode sum equals the E03 score",
        "pros": "Faster learning; still the same objective if the sum identity holds and is tested.",
        "cons": "Easy to get subtly wrong with penalty caps; needs a sum-equals-score test."
       },
       {
        "label": "C) Terminal reward plus potential-based shaping on slack (Ng et al. 1999)",
        "pros": "Provably preserves the optimal policy while adding guidance.",
        "cons": "Harder to explain; potential choice adds a design parameter."
       }
      ],
      "recommendation": "B with a test that the episode sum equals the E03 score, because it learns faster with no change in objective; keep A as the ablation.",
      "blocks": [
       "E13-S04"
      ]
     },
     "resolves": [],
     "depends_on": [
      "E13-S02",
      "E03-S01"
     ],
     "priority": "could",
     "size": "S",
     "estimate": {
      "tokens": 40000,
      "model": "opus",
      "why": "Reward design determines whether the comparison is fair.",
      "effort": "high"
     },
     "tags": [
      "ml"
     ],
     "check": "kb/04 contains the reward-design D-entry with a Why.",
     "status": "todo"
    },
    {
     "id": "E13-S04",
     "title": "Train a masked PPO dispatcher reproducibly over 5 seeds",
     "type": "feature",
     "user_story": "As an ML engineer, I want a one-command, seeded training pipeline, so that anyone can reproduce the RL results and their spread across seeds.",
     "description": "Add `rl train --seed N --config configs/rl/ppo.toml` (MaskablePPO with an MLP if option A won) training on the same training-day distribution as the GA, evaluating on validation days every K steps and keeping the best checkpoint by validation score (never test). Fix torch threads and deterministic flags. Log training curves (episode reward, validation score, entropy) to `results/rl/<run_id>/curves.tsv` and a row in runs.tsv with config hash and git SHA. One command runs 5 seeds.",
     "acceptance_criteria": [
      "Two runs with the same seed on CPU produce identical curves.tsv files.",
      "Five seeds complete on a laptop CPU within the documented budget per seed.",
      "Validation score improves clearly over the random masked policy.",
      "Checkpoints are saved with their config; no test day is evaluated during training (checked by a test on the day-id log).",
      "The reward sum-equals-score test from the reward decision passes."
     ],
     "subtasks": [
      {
       "id": "E13-S04-T01",
       "title": "Write the config",
       "detail": "Define PPO hyper-parameters, step budget and evaluation interval in a config file."
      },
      {
       "id": "E13-S04-T02",
       "title": "Implement the reward",
       "detail": "Implement the decided reward with the sum-equals-score test."
      },
      {
       "id": "E13-S04-T03",
       "title": "Write the training loop",
       "detail": "Train with seeded env and model, validation callback and best-checkpoint saving."
      },
      {
       "id": "E13-S04-T04",
       "title": "Log curves and runs",
       "detail": "Write curves.tsv and the runs.tsv row through the E05 writer."
      },
      {
       "id": "E13-S04-T05",
       "title": "Run 5 seeds",
       "detail": "Add a command that trains seeds 0-4 and summarises validation scores."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E13-S03"
     ],
     "priority": "could",
     "size": "L",
     "estimate": {
      "tokens": 200000,
      "model": "opus",
      "why": "RL core with reproducibility pitfalls.",
      "effort": "high"
     },
     "tags": [
      "ml"
     ],
     "check": "`pytest tests/rl/test_training_determinism.py` passes and `rl train --seeds 0-4` writes 5 curves.tsv files.",
     "status": "todo"
    },
    {
     "id": "E13-S05",
     "title": "Evaluate RL against the GA, rules and the optimum on held-out days",
     "type": "test",
     "user_story": "As an engineer reading the repo, I want RL compared with every other policy on the same held-out days with proper statistics, so that I can trust whatever the result is, including a tie.",
     "description": "Run the E07 harness with the RL policy (all 5 seeds) on the same test days as the GA, oldest_first, closest_deadline_first and ATC, adding the CP-SAT gap from E12-S06. Report paired bootstrap CIs, Wilcoxon with Holm correction, win/tie/loss, the median and spread across seeds (never the best seed), stratification by load, and robustness on a shifted distribution (Weld breakdown days). The report states the expected tie and the actual result in plain words.",
     "acceptance_criteria": [
      "The results table has an RL row with median and IQR across 5 seeds and its optimality gap.",
      "The report plots training curves for all seeds with a band.",
      "A plain-language verdict (win, tie or loss with CIs) is written, with no best-seed cherry-picking.",
      "A robustness table on breakdown days is included.",
      "One command reproduces the whole RL section from saved checkpoints."
     ],
     "subtasks": [
      {
       "id": "E13-S05-T01",
       "title": "Wrap RL as a policy for evaluation",
       "detail": "Load each seed's best checkpoint for deterministic evaluation."
      },
      {
       "id": "E13-S05-T02",
       "title": "Run the paired evaluation",
       "detail": "Evaluate all policies on the same test days with the E07 statistics."
      },
      {
       "id": "E13-S05-T03",
       "title": "Add robustness",
       "detail": "Evaluate on breakdown-scenario days not seen in training."
      },
      {
       "id": "E13-S05-T04",
       "title": "Write the report section",
       "detail": "Generate the RL section with tables, curves and the verdict."
      },
      {
       "id": "E13-S05-T05",
       "title": "Add the reproduce command",
       "detail": "Add a command that rebuilds the section from checkpoints."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E13-S04",
      "E07-S03",
      "E12-S06"
     ],
     "priority": "could",
     "size": "M",
     "estimate": {
      "tokens": 100000,
      "model": "opus",
      "why": "Statistical analysis and honest write-up.",
      "effort": "high"
     },
     "tags": [
      "ml",
      "test",
      "docs"
     ],
     "check": "`rl report` regenerates the RL section and `pytest tests/rl/test_eval.py` passes.",
     "status": "todo"
    },
    {
     "id": "E13-S06",
     "title": "Ablate the reward design",
     "type": "research",
     "user_story": "As an ML engineer, I want to compare reward designs at equal training budgets, so that the reward choice is backed by evidence.",
     "description": "Train the alternative reward options from E13-S03 (sparse terminal and, if time allows, potential-based shaping) with 5 seeds each at the same step budget as the main run. Compare sample efficiency (validation score vs steps) and final test score with CIs, and add the findings to the RL report.",
     "acceptance_criteria": [
      "Curves for each reward variant across 5 seeds appear in one plot with bands.",
      "Final test scores are compared with paired CIs.",
      "A short conclusion paragraph is added to the RL report.",
      "All runs are recorded in runs.tsv."
     ],
     "subtasks": [
      {
       "id": "E13-S06-T01",
       "title": "Add variant configs",
       "detail": "Create configs for each reward variant with identical budgets."
      },
      {
       "id": "E13-S06-T02",
       "title": "Train variants",
       "detail": "Train 5 seeds per variant with the existing pipeline."
      },
      {
       "id": "E13-S06-T03",
       "title": "Compare and plot",
       "detail": "Plot sample efficiency and compare final test scores."
      },
      {
       "id": "E13-S06-T04",
       "title": "Write findings",
       "detail": "Add the ablation section to the RL report."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E13-S05"
     ],
     "priority": "could",
     "size": "M",
     "estimate": {
      "tokens": 100000,
      "model": "sonnet",
      "why": "Reuses the pipeline; mostly running and summarising experiments.",
      "effort": "medium"
     },
     "tags": [
      "ml"
     ],
     "check": "The RL report has an ablation section with a plot and CIs; runs.tsv has the variant rows.",
     "status": "todo"
    },
    {
     "id": "E13-S07",
     "title": "Plug the trained policy into the policy interface and UI",
     "type": "feature",
     "user_story": "As a visitor, I want to run the RL dispatcher in the app like any other policy, so that I can see its schedule next to the GA's and the rules'.",
     "description": "Add an `RLPolicy` implementing the E04 policy interface that loads a checkpoint (torch, or ONNX via onnxruntime for light inference) and acts deterministically (argmax over masked logits). Register it as `rl:<run_id>` in the service registry so `/simulate`, Compare and the Gantt can use it. Add a model card (training days, seeds, results, limits).",
     "acceptance_criteria": [
      "`simulate --policy rl:<id>` returns the same score as the env evaluation for that day.",
      "`GET /api/v1/policies` lists the RL policy; Compare can select it.",
      "Inference takes under 5 ms per decision on CPU.",
      "The model card is committed and linked from the RL report."
     ],
     "subtasks": [
      {
       "id": "E13-S07-T01",
       "title": "Implement RLPolicy",
       "detail": "Map engine state to the env observation and pick the masked argmax."
      },
      {
       "id": "E13-S07-T02",
       "title": "Export for inference",
       "detail": "Optionally export to ONNX and check outputs match torch."
      },
      {
       "id": "E13-S07-T03",
       "title": "Register the policy",
       "detail": "Add rl:<run_id> to the registry and regenerate the API client."
      },
      {
       "id": "E13-S07-T04",
       "title": "Write the model card",
       "detail": "Document data, seeds, results and limits."
      },
      {
       "id": "E13-S07-T05",
       "title": "Test parity",
       "detail": "Assert simulator and env give the same score for the same day."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E13-S05",
      "E10-S02",
      "E11-S16"
     ],
     "priority": "could",
     "size": "M",
     "estimate": {
      "tokens": 100000,
      "model": "sonnet",
      "why": "Integration of an existing model into existing interfaces.",
      "effort": "medium"
     },
     "tags": [
      "ml",
      "api",
      "ui"
     ],
     "check": "`pytest tests/rl/test_rl_policy.py` passes and the RL policy appears in the Compare picker.",
     "status": "todo"
    }
   ]
  },
  {
   "id": "E14",
   "phase": "M3",
   "title": "Evolved rules & explainability",
   "goal": "Every dispatch decision can be explained in numbers and words, the 3 GA weights have a measured sensitivity and landscape, a Pareto front of policies is selectable, and a GP-evolved dispatch formula is compared honestly with ATC, EDD and the GA on the same held-out days.",
   "showcase_value": "Shows interpretable ML done properly: exact linear attributions, Sobol sensitivity, multi-objective trade-offs and symbolic policy discovery, each with an honest held-out comparison instead of a headline claim.",
   "kb_refs": [
    "kb/01 How the AI learns",
    "kb/01 Step 6",
    "reports/ml-for-scheduling.md#explainability-and-sensitivity"
   ],
   "stories": [
    {
     "id": "E14-S01",
     "title": "Record a decision trace for every dispatch choice",
     "type": "feature",
     "user_story": "As Leo, I want the simulator to record, at each dispatch decision, every candidate order with its normalised features, the weights and the resulting scores, so that any decision can later be explained exactly.",
     "description": "Add an opt-in tracing hook to the engine/policy boundary (e.g. `twin/explain/trace.py`). When a machine and a worker become free (e.g. Weld at 09:40 with Ben), the trace stores time, machine, worker, the candidate set, each candidate's normalised urgency / quick_jobs / waiting_time values, w_i * feature_i contributions, total score, the chosen order and the runner-up. Rule policies (FIFO, EDD, SPT, ATC) emit their single priority value so they are traceable too. Tracing must never change the schedule.",
     "acceptance_criteria": [
      "With tracing on and off, the event log of the same day and seed is byte-identical (test).",
      "For the GA policy, each traced candidate's score equals the sum of its 3 contributions to 1e-9 (test).",
      "The chosen order in each trace record is the argmax of the recorded scores, with the documented tie-break (test).",
      "Traces serialise to a versioned JSON (`trace_version` field) and a schema test validates one full day.",
      "Tracing overhead on a 1,000-day run is reported in the story log and tracing is off by default."
     ],
     "subtasks": [
      {
       "id": "E14-S01-T01",
       "title": "Define trace record types",
       "detail": "Dataclasses for DecisionRecord and CandidateRecord with time, machine, worker, features, contributions, score, chosen, runner_up."
      },
      {
       "id": "E14-S01-T02",
       "title": "Add the hook at the policy call site",
       "detail": "Engine passes an optional tracer to the policy call; no tracer means zero extra work."
      },
      {
       "id": "E14-S01-T03",
       "title": "Make policies report their priority values",
       "detail": "Linear GA policy returns per-feature contributions; FIFO/EDD/SPT/ATC return one named priority term."
      },
      {
       "id": "E14-S01-T04",
       "title": "Write invariance and decomposition tests",
       "detail": "Same day+seed with and without tracer gives identical event log; scores equal sum of contributions."
      },
      {
       "id": "E14-S01-T05",
       "title": "Add CLI dump",
       "detail": "`twin trace --day <seed> --policy ga` writes the day's trace JSON and prints the first 5 decisions."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E04-S02",
      "E06-S01",
      "E02-S04"
     ],
     "priority": "must",
     "size": "M",
     "estimate": {
      "tokens": 100000,
      "model": "sonnet",
      "why": "Engine hook plus dataclasses and tests; the engine design is already settled.",
      "effort": "medium"
     },
     "tags": [
      "ml",
      "sim",
      "test"
     ],
     "check": "`pytest tests/explain/test_trace.py` passes and `twin trace --day 7 --policy ga` prints 5 decision records.",
     "status": "todo"
    },
    {
     "id": "E14-S02",
     "title": "Explain \"why this order\" in text, margin and counterfactual",
     "type": "feature",
     "user_story": "As a factory manager using the demo, I want a plain sentence and a score breakdown telling me why Weld took order O5 rather than O3, so that I trust or challenge the AI's choice.",
     "description": "Build `twin/explain/why.py` that turns one DecisionRecord into: a sentence (\"At 09:40 Weld (Ben) picked O5 City x2 due 12:00 over O3: urgency added +0.62 vs +0.41\"), the margin to the runner-up, a near-tie flag, and for the linear policy the smallest single-weight change that would flip the decision (exact, since margin / feature difference). Produce a UI payload (JSON) for the decision drawer that E11 renders; do not build the screen here.",
     "acceptance_criteria": [
      "For every decision on 20 test days, the sentence names the chosen order, the runner-up, the top contributing feature and the margin (test on string content).",
      "The flip-threshold for each weight, when applied, actually flips the decision in a re-run of the policy on that record (test).",
      "Decisions with margin below a configurable epsilon are flagged `near_tie: true`, and their count per day is reported.",
      "The drawer payload validates against a JSON Schema checked into the repo, and an API-ready function `explain_decision(day_seed, policy, decision_index)` returns it.",
      "Rule policies (EDD, FIFO) get a one-term explanation (\"closest deadline: 11:30 vs 12:15\") with no fake weights."
     ],
     "subtasks": [
      {
       "id": "E14-S02-T01",
       "title": "Write the sentence templates",
       "detail": "Templates per policy family with times in HH:MM, order labels like O5 City x2, and feature names from the data file."
      },
      {
       "id": "E14-S02-T02",
       "title": "Compute margin and near-tie flag",
       "detail": "Margin = chosen score minus runner-up score; epsilon read from config."
      },
      {
       "id": "E14-S02-T03",
       "title": "Compute analytic flip thresholds",
       "detail": "For each weight w_i, delta = margin / (f_runnerup_i - f_chosen_i) when the denominator is non-zero; report 'cannot flip' otherwise."
      },
      {
       "id": "E14-S02-T04",
       "title": "Define the drawer payload schema",
       "detail": "JSON Schema with candidates table, contributions per feature, sentence, margin, flips; schema test."
      },
      {
       "id": "E14-S02-T05",
       "title": "Expose data for the UI",
       "detail": "Add `explain_decision` to the service layer so E10 can wrap it as an endpoint and E11 can render the drawer."
      },
      {
       "id": "E14-S02-T06",
       "title": "Add a CLI view",
       "detail": "`twin why --day 7 --decision 12` prints the sentence and a small contribution table."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E14-S01"
     ],
     "priority": "must",
     "size": "M",
     "estimate": {
      "tokens": 100000,
      "model": "sonnet",
      "why": "Mostly formatting and exact arithmetic on traces; logic is simple once traces exist.",
      "effort": "medium"
     },
     "tags": [
      "ml",
      "ui",
      "api",
      "test"
     ],
     "check": "`pytest tests/explain/test_why.py` passes and `twin why --day 7 --decision 12` prints a sentence, margin and flip thresholds.",
     "status": "todo"
    },
    {
     "id": "E14-S03",
     "title": "Map the weight landscape and measure weight sensitivity",
     "type": "feature",
     "user_story": "As an engineer reading the repo, I want a heatmap of fitness over the 3 GA weights and Sobol sensitivity indices, so that I can see how flat the optimum is and why the GA, random search and EDD may tie.",
     "description": "Because the argmax of w·f is invariant to positive scaling of w, the real search space is 2-D: plot mean training fitness on the weight simplex (ternary heatmap) whose corners are pure urgency (EDD-like), pure quick_jobs (SPT-like) and pure waiting_time (FIFO-like), and mark the GA best. If E06 allows negative weights, use a sphere parameterisation instead. Add a one-at-a-time sweep around the GA best and a Sobol analysis (SALib if Leo accepts the dependency, otherwise Morris screening in plain numpy) on train days only.",
     "acceptance_criteria": [
      "The ternary heatmap is produced on a grid of step 0.05 (231 points) over the same fixed train days used by the GA, with seeds recorded.",
      "A test checks that scaling all weights by a positive constant gives an identical schedule (scale invariance used by the plot).",
      "One-at-a-time curves for urgency, quick_jobs and waiting_time (±100% around the GA best) are saved as figures with the fitness of EDD, FIFO and SPT as horizontal reference lines.",
      "First-order and total Sobol indices (or Morris mu*/sigma) with bootstrap CIs are written to a results file and appended as rows to results/runs.tsv with tag `sensitivity`.",
      "The story log states in one sentence how flat the region within 1% of the best fitness is (share of grid points)."
     ],
     "subtasks": [
      {
       "id": "E14-S03-T01",
       "title": "Add a scale-invariance test",
       "detail": "Run one day with w and 3.7*w and assert identical event logs."
      },
      {
       "id": "E14-S03-T02",
       "title": "Evaluate the simplex grid",
       "detail": "Batch-evaluate 231 weight points on the train days with the E05 harness, reusing parallel evaluation if E06 provides it."
      },
      {
       "id": "E14-S03-T03",
       "title": "Plot the ternary heatmap",
       "detail": "Matplotlib figure with corners labelled EDD-like / SPT-like / FIFO-like and the GA best marked; saved under results/figures/."
      },
      {
       "id": "E14-S03-T04",
       "title": "Run the one-at-a-time sweep",
       "detail": "Vary each weight around the GA best with the others fixed; plot with baseline reference lines."
      },
      {
       "id": "E14-S03-T05",
       "title": "Run Sobol or Morris analysis",
       "detail": "Seeded sampling, fitness on train days, indices with bootstrap CIs; rows appended to results/runs.tsv."
      },
      {
       "id": "E14-S03-T06",
       "title": "Expose data for the UI",
       "detail": "Write the grid and indices as JSON so E11 can show an interactive landscape view."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E06-S03",
      "E05-S03",
      "E07-S01"
     ],
     "priority": "should",
     "size": "L",
     "estimate": {
      "tokens": 200000,
      "model": "opus",
      "why": "Sensitivity methods and the scale-invariance argument need careful statistics and honest interpretation.",
      "effort": "high"
     },
     "tags": [
      "ml",
      "data",
      "test"
     ],
     "check": "`pytest tests/explain/test_landscape.py` passes and `twin landscape --train-days` writes the heatmap, OAT figure and Sobol rows.",
     "status": "todo"
    },
    {
     "id": "E14-S04",
     "title": "Decide the multi-objective method and objectives",
     "type": "decision",
     "user_story": "As Leo, I want to choose how the multi-objective GA is built and which objectives it trades off, so that the Pareto front is meaningful and fits the existing GA code.",
     "description": "NSGA-II needs non-dominated sorting, crowding distance and the same fixed days for every individual. Objectives candidates: on-time rate, mean machine utilisation, mean tardiness. At 8 orders/day objectives conflict only mildly, so the front may be short; that is an acceptable finding. Claude presents the options below and waits.",
     "acceptance_criteria": [
      "Options with pros/cons are presented and Leo's choice is recorded in kb/04-decisions.md with a Why.",
      "The chosen objectives (2 or 3) and their direction (max/min) are written in the decision entry.",
      "The decision states which existing GA components (selection, crossover, mutation, evaluation) are reused."
     ],
     "subtasks": [
      {
       "id": "E14-S04-T01",
       "title": "Summarise the E06 GA implementation",
       "detail": "List what the current GA exposes (operators, evaluation API, RNG handling) in 5 lines."
      },
      {
       "id": "E14-S04-T02",
       "title": "Measure objective conflict quickly",
       "detail": "Evaluate 200 random weight vectors on train days and report the correlation between on-time rate, utilisation and tardiness."
      },
      {
       "id": "E14-S04-T03",
       "title": "Present options and wait",
       "detail": "Show the options table with a recommendation; record Leo's choice and Why in kb/04."
      }
     ],
     "decision": {
      "question": "How do we implement NSGA-II, and on which objectives?",
      "options": [
       {
        "label": "A) pymoo NSGA-II",
        "pros": "Tested implementation, hypervolume and plotting utilities, seedable.",
        "cons": "New dependency with its own problem API; GA operators from E06 must be rewrapped."
       },
       {
        "label": "B) DEAP selNSGA2",
        "pros": "Small change if E06 already uses DEAP; operators reused as is.",
        "cons": "DEAP relies on Python's global random module, so seeding must be done carefully; adds DEAP if E06 is custom."
       },
       {
        "label": "C) Custom NSGA-II on top of the E06 GA",
        "pros": "About 100 lines (fast non-dominated sort, crowding), one seeded RNG, fully readable, reuses E06 operators.",
        "cons": "Must be tested against a known front (e.g. ZDT1) to trust it; no built-in hypervolume."
       }
      ],
      "recommendation": "C if E06 is custom, B if E06 uses DEAP, because reusing the GA's operators and RNG keeps runs deterministic and comparable; objectives on-time rate (max) vs mean utilisation (max), with mean tardiness as an optional third.",
      "blocks": [
       "E14-S05"
      ]
     },
     "resolves": [],
     "depends_on": [
      "E06-S03"
     ],
     "priority": "should",
     "size": "S",
     "estimate": {
      "tokens": 40000,
      "model": "opus",
      "why": "Architecture choice that must weigh library fit against the existing GA code.",
      "effort": "high"
     },
     "tags": [
      "ml"
     ],
     "check": "kb/04-decisions.md has the new entry with options, choice and Why; no code changed.",
     "status": "todo"
    },
    {
     "id": "E14-S05",
     "title": "Evolve a Pareto front of dispatch policies and make it selectable",
     "type": "feature",
     "user_story": "As a factory manager, I want to see the trade-off between on-time rate and utilisation as a set of policies and pick one, so that I choose a policy that fits today's priorities.",
     "description": "Implement NSGA-II per the E14-S04 decision over the 3 weights, evaluated on the same fixed train days for every individual. Re-evaluate the final front on the held-out test days (E07 protocol) and report which points stay non-dominated. Export any front point as a policy file usable by every other command, and expose the front for the UI scatter plot owned by E11.",
     "acceptance_criteria": [
      "If option C was chosen, the NSGA-II code reproduces the known ZDT1 front within tolerance (test).",
      "A run with seed s gives an identical front twice (test); 5 seeds are run and the spread of hypervolume is reported.",
      "Each front point is evaluated on the held-out test days and rows (policy id, objectives, seed, config hash) are appended to results/runs.tsv with tag `nsga2`.",
      "`twin pareto export --pick knee|max-ontime|<index>` writes a policy file that `twin simulate --policy <file>` runs.",
      "The report states honestly how long the front is and how many train-front points are dominated on test days."
     ],
     "subtasks": [
      {
       "id": "E14-S05-T01",
       "title": "Implement or wire the NSGA-II core",
       "detail": "Non-dominated sort and crowding per the decision, using the E06 RNG and operators."
      },
      {
       "id": "E14-S05-T02",
       "title": "Add a reference-front test",
       "detail": "ZDT1 or a 2-objective toy with a known front, run only if the core is custom."
      },
      {
       "id": "E14-S05-T03",
       "title": "Run on train days with hypervolume log",
       "detail": "Log hypervolume per generation for each of 5 seeds."
      },
      {
       "id": "E14-S05-T04",
       "title": "Re-evaluate on held-out days",
       "detail": "Use the E07 evaluator so test days and stats match every other policy."
      },
      {
       "id": "E14-S05-T05",
       "title": "Export a selected policy",
       "detail": "Knee point by maximum distance to the line between extremes; policy file uses the E04 format."
      },
      {
       "id": "E14-S05-T06",
       "title": "Expose data for the UI",
       "detail": "Write front JSON (objectives on train and test, weights, policy id) for E10/E11 to show a clickable Pareto plot."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E14-S04",
      "E07-S02"
     ],
     "priority": "should",
     "size": "L",
     "estimate": {
      "tokens": 200000,
      "model": "opus",
      "why": "Algorithm core with determinism and a held-out re-evaluation that is easy to get subtly wrong.",
      "effort": "high"
     },
     "tags": [
      "ml",
      "test"
     ],
     "check": "`pytest tests/ml/test_nsga2.py` passes and `twin pareto run --seeds 5` prints the front size, hypervolume and held-out non-dominated count.",
     "status": "todo"
    },
    {
     "id": "E14-S06",
     "title": "Decide how genetic programming of dispatch formulas is built",
     "type": "decision",
     "user_story": "As Leo, I want to choose the GP implementation, terminal set and bloat control, so that evolved formulas are reproducible, readable and comparable with ATC.",
     "description": "GP evolves priority expressions over terminals such as slack, remaining work, speed-adjusted operation time for the candidate worker, waiting time, queue length at the next machine and constants. Literature (Branke et al. 2016) says trees mostly rediscover ATC-like forms and bloat unless controlled. Claude presents the options below and waits.",
     "acceptance_criteria": [
      "Options with pros/cons are presented and Leo's choice is recorded in kb/04-decisions.md with a Why.",
      "The decision lists the terminal set, function set, maximum depth and bloat-control method.",
      "The decision says how the evolved tree plugs into the E04 policy interface."
     ],
     "subtasks": [
      {
       "id": "E14-S06-T01",
       "title": "Draft the terminal and function set",
       "detail": "Propose terminals from E06 features plus slack and next-queue length; functions + - * protected-/ max min neg."
      },
      {
       "id": "E14-S06-T02",
       "title": "Compare bloat controls",
       "detail": "Static depth limit, lexicographic parsimony tournament, double tournament: one line each."
      },
      {
       "id": "E14-S06-T03",
       "title": "Present options and wait",
       "detail": "Show options with a recommendation; record Leo's choice and Why in kb/04."
      }
     ],
     "decision": {
      "question": "Which GP implementation do we use for evolved dispatch formulas?",
      "options": [
       {
        "label": "A) DEAP gp module",
        "pros": "Mature tree operators, staticLimit and selDoubleTournament bloat control, compile to a Python callable.",
        "cons": "Uses Python's global random module (seed at run start, evaluate in a deterministic order); string-based compile is harder to read."
       },
       {
        "label": "B) Custom typed expression tree",
        "pros": "Own seeded RNG, readable code, easy pretty-printing and simplification.",
        "cons": "About 250-300 lines of operators to write and test; risk of subtle crossover bugs."
       },
       {
        "label": "C) gplearn",
        "pros": "Simple API, parsimony coefficient built in.",
        "cons": "Built for symbolic regression on (X, y); a simulation-based fitness does not fit its fitness interface."
       }
      ],
      "recommendation": "A, because its bloat controls and tree operators are battle-tested and the simulator fitness plugs in as the evaluate function; seed `random` explicitly and keep evaluation sequential or order-preserving for determinism.",
      "blocks": [
       "E14-S07",
       "E14-S08"
      ]
     },
     "resolves": [],
     "depends_on": [
      "E06-S03",
      "E04-S05"
     ],
     "priority": "could",
     "size": "S",
     "estimate": {
      "tokens": 40000,
      "model": "opus",
      "why": "Library and representation choice with determinism trade-offs.",
      "effort": "high"
     },
     "tags": [
      "ml"
     ],
     "check": "kb/04-decisions.md has the GP entry with library, terminals, depth limit and bloat control; no code changed.",
     "status": "todo"
    },
    {
     "id": "E14-S07",
     "title": "Evolve dispatch formulas with GP and bloat control",
     "type": "feature",
     "user_story": "As an engineer, I want GP to evolve a dispatch priority formula on the training days and pick it on validation days, so that we can test whether a machine-discovered rule matches or beats ATC.",
     "description": "Implement GP per E14-S06 with the same fitness as the GA (mean score on the fixed train days). Select the final formula on the validation days, never on test days. Compile the best tree into a policy that implements the E04 interface and runs anywhere a policy runs. Run 5 seeds and log best fitness and mean tree size per generation so bloat is visible.",
     "acceptance_criteria": [
      "A seeded GP run gives the identical best tree twice (test on a 3-generation run).",
      "Tree depth never exceeds the decided limit in any generation (test).",
      "The compiled tree runs as a policy in `twin simulate` and in the E07 evaluator.",
      "Convergence logs (best fitness, median fitness, mean size per generation) for 5 seeds are saved; the final pick per seed is made on validation days only (test that test-day seeds are not touched).",
      "Rows for each seed's validation score are appended to results/runs.tsv with tag `gp`."
     ],
     "subtasks": [
      {
       "id": "E14-S07-T01",
       "title": "Build the primitive set from data",
       "detail": "Terminals computed from the engine state and factory data file; no hard-coded durations."
      },
      {
       "id": "E14-S07-T02",
       "title": "Wire the simulator fitness",
       "detail": "Evaluate each tree on the fixed train days through the E05 harness; protected operators avoid NaN."
      },
      {
       "id": "E14-S07-T03",
       "title": "Add bloat control",
       "detail": "Depth limit plus the decided parsimony method; log mean size per generation."
      },
      {
       "id": "E14-S07-T04",
       "title": "Select on validation days",
       "detail": "Hall-of-fame members re-scored on validation days; pick the best; assert test seeds unused."
      },
      {
       "id": "E14-S07-T05",
       "title": "Compile to a policy",
       "detail": "Wrap the tree as an E04 policy class with a stable id and a serialised tree file."
      },
      {
       "id": "E14-S07-T06",
       "title": "Run 5 seeds and save logs",
       "detail": "CLI `twin gp run --seeds 5` writes convergence CSVs and the 5 chosen trees."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E14-S06",
      "E05-S03"
     ],
     "priority": "could",
     "size": "L",
     "estimate": {
      "tokens": 220000,
      "model": "opus",
      "why": "Evolutionary algorithm core with leakage guards and determinism.",
      "effort": "high"
     },
     "tags": [
      "ml",
      "test"
     ],
     "check": "`pytest tests/ml/test_gp.py` passes and `twin gp run --seeds 5 --generations 30` prints best validation score and tree size per seed.",
     "status": "todo"
    },
    {
     "id": "E14-S08",
     "title": "Print evolved formulas readably and compare GP with ATC, EDD and the GA",
     "type": "feature",
     "user_story": "As a recruiter reading the README, I want to see the evolved formula written like a human rule and a fair table against ATC, EDD and the GA, so that I understand what the machine discovered and whether it matters.",
     "description": "Simplify each evolved tree (constant folding, x-x, x*1, x/1 and similar rules; sympy only if Leo accepts the dependency), print it in infix with feature names and as LaTeX. Measure how ATC-like it is with Kendall's tau between GP and ATC priorities on the decision traces of the test days. Compare the median-seed GP policy with ATC, EDD, FIFO and the GA on the same held-out test days with the E07 paired statistics, reporting win/tie/loss honestly.",
     "acceptance_criteria": [
      "Simplified and original trees give identical priorities on all decisions of 20 test days (test).",
      "`twin gp show <tree>` prints an infix formula with feature names (e.g. `slack / (remaining_work + 3.2)`) and its size.",
      "A results table lists mean score, paired difference vs ATC with bootstrap 95% CI, Wilcoxon p and win/tie/loss per policy on the same test days; rows appended to results/runs.tsv.",
      "The median seed is reported, not the best seed, and the Kendall tau vs ATC per seed is shown.",
      "The formula, tree JSON and the table are exposed as data for the UI (E11) and docs (E21)."
     ],
     "subtasks": [
      {
       "id": "E14-S08-T01",
       "title": "Write the simplifier",
       "detail": "Rule-based rewrite to fixpoint with a test that semantics are preserved on recorded decision states."
      },
      {
       "id": "E14-S08-T02",
       "title": "Pretty-print infix and LaTeX",
       "detail": "Feature names from the terminal registry, minimal parentheses."
      },
      {
       "id": "E14-S08-T03",
       "title": "Compute ATC-likeness",
       "detail": "Kendall tau between GP and ATC priority rankings over traced candidate sets (uses E14-S01 traces)."
      },
      {
       "id": "E14-S08-T04",
       "title": "Run the held-out comparison",
       "detail": "E07 evaluator on test days: GP median seed, ATC, EDD, FIFO, GA; paired stats and win/tie/loss."
      },
      {
       "id": "E14-S08-T05",
       "title": "Expose data for the UI",
       "detail": "Write formula, tree JSON and comparison rows for E11 and E21."
      },
      {
       "id": "E14-S08-T06",
       "title": "Write the findings paragraph",
       "detail": "Short honest paragraph in reports/ or the docs draft: rediscovered ATC or not, tie or win."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E14-S07",
      "E14-S01",
      "E07-S02"
     ],
     "priority": "could",
     "size": "M",
     "estimate": {
      "tokens": 120000,
      "model": "sonnet",
      "why": "Simplifier and reporting on top of existing evaluator; statistics already implemented in E07.",
      "effort": "medium"
     },
     "tags": [
      "ml",
      "docs",
      "test"
     ],
     "check": "`pytest tests/ml/test_gp_simplify.py` passes and `twin gp compare` prints the held-out table with CIs and win/tie/loss.",
     "status": "todo"
    }
   ]
  },
  {
   "id": "E15",
   "phase": "M3",
   "title": "Surrogate & forecasting",
   "goal": "A versioned dataset of simulated days trains a surrogate that predicts a day's KPIs with calibrated uncertainty, powers a rush-order accept/reject advisor checked against the real simulator, and a labelled-synthetic demand forecast, each with a model card and an honest baseline.",
   "showcase_value": "Demonstrates an end-to-end, leakage-safe ML pipeline (data generation, versioning, baselines, calibration, conformal intervals, model cards) where the simulator provides ground truth for every prediction.",
   "kb_refs": [
    "kb/01 What-if questions (Rush order)",
    "kb/01 Step 6",
    "reports/ml-for-scheduling.md#surrogate-model"
   ],
   "stories": [
    {
     "id": "E15-S01",
     "title": "Decide how datasets, models and ML metrics are versioned",
     "type": "decision",
     "user_story": "As Leo, I want to choose how generated datasets, trained models and their metrics are stored and versioned, so that every number in a model card can be traced to exact data and code.",
     "description": "The surrogate, forecaster and maintenance models (E16) all produce datasets, model files and metrics (MAE, R², coverage, PR-AUC) whose columns differ from results/runs.tsv policy rows. Decide where they live and how they are hashed. Everything must run locally and in free CI. Claude presents the options below and waits.",
     "acceptance_criteria": [
      "Options with pros/cons are presented and Leo's choice is recorded in kb/04-decisions.md with a Why.",
      "The decision names the file (or store) for ML metric rows and its required columns (at least config hash, git SHA, seed, dataset hash).",
      "The decision says what is committed to git and what is regenerated."
     ],
     "subtasks": [
      {
       "id": "E15-S01-T01",
       "title": "List the artefacts",
       "detail": "Datasets (E15, E16), model files, metrics rows, figures: estimated sizes for each."
      },
      {
       "id": "E15-S01-T02",
       "title": "Check the runs.tsv schema",
       "detail": "Show which existing runs.tsv columns (E05) can be reused for ML rows."
      },
      {
       "id": "E15-S01-T03",
       "title": "Present options and wait",
       "detail": "Options table with recommendation; record Leo's choice and Why in kb/04."
      }
     ],
     "decision": {
      "question": "How are ML datasets, models and metrics versioned and recorded?",
      "options": [
       {
        "label": "A) Plain files + SHA-256 manifest + results/ml_runs.tsv",
        "pros": "No new tool; datasets regenerate from seeds, manifest hashes prove identity; metrics rows share runs.tsv's config-hash/git-SHA columns.",
        "cons": "No UI for browsing runs; manual discipline to update manifests (mitigated by a verify command)."
       },
       {
        "label": "B) DVC with a local remote",
        "pros": "Standard data versioning, pipeline stages, reproducible `dvc repro`.",
        "cons": "Extra tool and concepts for datasets that are cheap to regenerate from seeds; remote storage for CI is awkward on free tiers."
       },
       {
        "label": "C) MLflow local file store",
        "pros": "Run browser UI, model registry, well known to recruiters.",
        "cons": "Heavy dependency, mlruns/ folder churn, duplicates what runs.tsv already does."
       }
      ],
      "recommendation": "A, because every dataset is a deterministic function of seeds and code, so hashes plus regeneration give full reproducibility with zero infrastructure; MLflow can be added later as a viewer only.",
      "blocks": [
       "E15-S03",
       "E15-S04",
       "E16-S02"
      ]
     },
     "resolves": [],
     "depends_on": [
      "E05-S05"
     ],
     "priority": "must",
     "size": "S",
     "estimate": {
      "tokens": 40000,
      "model": "opus",
      "why": "Cross-epic architecture choice affecting E15 and E16.",
      "effort": "high"
     },
     "tags": [
      "ml",
      "data",
      "infra"
     ],
     "check": "kb/04-decisions.md has the versioning entry with storage location, hashing and committed vs regenerated artefacts.",
     "status": "todo"
    },
    {
     "id": "E15-S02",
     "title": "Decide the surrogate model family",
     "type": "decision",
     "user_story": "As Leo, I want to choose which model family predicts a day's KPIs, so that the surrogate is accurate enough, deterministic and light to install.",
     "description": "The dataset will hold roughly 10,000-30,000 simulated days with about 15 tabular features. Candidates differ in dependency weight, quantile support and attribution tools. A trivial baseline (mean, linear on total work) is always trained regardless of the choice. Claude presents the options below and waits.",
     "acceptance_criteria": [
      "Options with pros/cons are presented and Leo's choice is recorded in kb/04-decisions.md with a Why.",
      "The decision states how uncertainty will be obtained with the chosen family (quantile loss, conformal or both).",
      "The decision states the attribution method (permutation importance, SHAP or none)."
     ],
     "subtasks": [
      {
       "id": "E15-S02-T01",
       "title": "Estimate dataset size and training time",
       "detail": "From E05 day-sim speed, estimate rows per minute of generation and training cost."
      },
      {
       "id": "E15-S02-T02",
       "title": "Check determinism of each library",
       "detail": "Note seed parameters and thread settings that make training reproducible."
      },
      {
       "id": "E15-S02-T03",
       "title": "Present options and wait",
       "detail": "Options table with recommendation; record Leo's choice and Why in kb/04."
      }
     ],
     "decision": {
      "question": "Which model family is the KPI surrogate?",
      "options": [
       {
        "label": "A) scikit-learn HistGradientBoostingRegressor",
        "pros": "Already in the stack via scikit-learn, quantile loss, deterministic with random_state, fast at this size.",
        "cons": "Fewer tuning knobs than LightGBM; SHAP support is less direct (permutation importance instead)."
       },
       {
        "label": "B) LightGBM",
        "pros": "Fast, native quantile objective, SHAP TreeExplainer, widely recognised.",
        "cons": "Extra compiled dependency; determinism needs `deterministic=True` and fixed threads."
       },
       {
        "label": "C) Regularised linear model with spline features",
        "pros": "Fully interpretable, tiny, stable.",
        "cons": "Likely misses interactions (e.g. tight deadlines times high City share) that drive lateness."
       }
      ],
      "recommendation": "A, because at ~20k rows LightGBM's speed is irrelevant, it adds no dependency, and quantile loss plus split conformal covers uncertainty; switch to B only if A clearly underfits.",
      "blocks": [
       "E15-S04"
      ]
     },
     "resolves": [],
     "depends_on": [
      "E05-S02"
     ],
     "priority": "should",
     "size": "S",
     "estimate": {
      "tokens": 40000,
      "model": "opus",
      "why": "Model-family choice with trade-offs in dependencies and uncertainty.",
      "effort": "high"
     },
     "tags": [
      "ml"
     ],
     "check": "kb/04-decisions.md has the surrogate model entry; no code changed.",
     "status": "todo"
    },
    {
     "id": "E15-S03",
     "title": "Generate a versioned dataset of simulated days with a day-level split",
     "type": "feature",
     "user_story": "As an ML engineer, I want thousands of simulated days turned into features of the order mix and KPI targets per policy, split by day with disjoint seeds, so that the surrogate learns without leakage.",
     "description": "Use the E05 day generator on a seed range disjoint from the E07 train/test days. Features per day: City and Kids bike counts, total work minutes per machine (Cut/Weld/Paint/Assemble, speed-adjusted for the best eligible worker), load ratio of the bottleneck, deadline tightness statistics (min/mean slack), release-time spread, and the load stratum (light/normal/tight). Targets per policy (FIFO, EDD, ATC, GA best): score, on-time count, total tardiness, makespan. Store per the E15-S01 decision with a manifest hash.",
     "acceptance_criteria": [
      "`twin ml dataset build --n 20000` produces train/calibration/test files from three disjoint seed ranges; a test asserts the seed sets do not overlap with each other or with E07 test days.",
      "Every feature is computed from the order list and factory data only, never from simulation outputs (test that features are unchanged when the policy changes).",
      "Rebuilding with the same seeds yields the same file hash (test on a 200-day build).",
      "A summary prints target distributions per stratum and flags degenerate strata (e.g. 100% on time).",
      "The dataset manifest records seed ranges, generator config hash, git SHA and the policy versions used."
     ],
     "subtasks": [
      {
       "id": "E15-S03-T01",
       "title": "Define the feature schema",
       "detail": "Typed feature list with units and source (order list or factory data)."
      },
      {
       "id": "E15-S03-T02",
       "title": "Write feature extraction",
       "detail": "Pure function `day_features(day, factory) -> dict` using data-file durations and worker speeds."
      },
      {
       "id": "E15-S03-T03",
       "title": "Generate targets per policy",
       "detail": "Run each policy on each day through the E05 harness; parallel if available; deterministic ordering."
      },
      {
       "id": "E15-S03-T04",
       "title": "Split by day seed ranges",
       "detail": "Train, calibration, test from disjoint ranges; leakage tests."
      },
      {
       "id": "E15-S03-T05",
       "title": "Write files and manifest",
       "detail": "Format and hashing per E15-S01; add `twin ml dataset verify`."
      },
      {
       "id": "E15-S03-T06",
       "title": "Print the dataset summary",
       "detail": "Rows per split, stratum counts and target statistics."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E15-S01",
      "E05-S03",
      "E06-S05"
     ],
     "priority": "should",
     "size": "M",
     "estimate": {
      "tokens": 120000,
      "model": "sonnet",
      "why": "Pipeline code with clear specs; leakage tests are straightforward.",
      "effort": "medium"
     },
     "tags": [
      "ml",
      "data",
      "test"
     ],
     "check": "`pytest tests/ml/test_dataset.py` passes and `twin ml dataset build --n 2000` prints the summary and manifest hash.",
     "status": "todo"
    },
    {
     "id": "E15-S04",
     "title": "Train the KPI surrogate against honest baselines with a calibration plot",
     "type": "feature",
     "user_story": "As a recruiter, I want to see the surrogate's accuracy next to a predict-the-mean and a linear-on-total-work baseline, with a calibration plot, so that I can judge whether ML adds anything here.",
     "description": "Train the E15-S02 model per policy target (start with GA-best score and on-time count). Baselines: global mean and linear regression on total work minutes plus bottleneck load. Report MAE and R² overall and per stratum on the test split, a calibration plot (binned predicted vs actual), permutation importance, and an out-of-distribution check on shifted days (e.g. 10 orders/day or all-City days) to show where it fails.",
     "acceptance_criteria": [
      "Training with the same seed and data hash produces identical predictions (test).",
      "A metrics table (model vs both baselines, MAE and R², overall and per stratum) is written and rows appended to the ML metrics file with dataset hash and seed.",
      "The calibration figure and permutation-importance figure are saved under results/figures/.",
      "The OOD evaluation reports MAE on at least one shifted distribution and the story log states the degradation in one sentence.",
      "If the model does not beat the linear baseline by a meaningful margin, the report says so plainly."
     ],
     "subtasks": [
      {
       "id": "E15-S04-T01",
       "title": "Implement the baselines",
       "detail": "Mean predictor and ordinary least squares on 2 load features; same API as the model."
      },
      {
       "id": "E15-S04-T02",
       "title": "Train the surrogate",
       "detail": "Model per E15-S02 with fixed seed and threads; hyper-parameters chosen on the calibration split only."
      },
      {
       "id": "E15-S04-T03",
       "title": "Evaluate per stratum",
       "detail": "Test-split MAE/R² for light, normal and tight days."
      },
      {
       "id": "E15-S04-T04",
       "title": "Make the calibration and importance plots",
       "detail": "Binned reliability plot and permutation importance with seeded repeats."
      },
      {
       "id": "E15-S04-T05",
       "title": "Run the OOD check",
       "detail": "Generate a shifted day set from new seeds and report the error jump."
      },
      {
       "id": "E15-S04-T06",
       "title": "Save the model with its hash",
       "detail": "Model file and metadata (features, dataset hash, metrics) per E15-S01."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E15-S02",
      "E15-S03"
     ],
     "priority": "should",
     "size": "M",
     "estimate": {
      "tokens": 120000,
      "model": "sonnet",
      "why": "Standard supervised training and evaluation on a prepared dataset.",
      "effort": "medium"
     },
     "tags": [
      "ml",
      "test"
     ],
     "check": "`pytest tests/ml/test_surrogate.py` passes and `twin ml surrogate train` prints the model-vs-baseline table.",
     "status": "todo"
    },
    {
     "id": "E15-S05",
     "title": "Add calibrated uncertainty with conformal and quantile intervals",
     "type": "feature",
     "user_story": "As a factory manager, I want every surrogate prediction to come with a range that is right 90% of the time, so that I do not over-trust a single number.",
     "description": "Implement split conformal intervals on the calibration split (model-agnostic) and, as a comparison, quantile models at 5%/95%. Measure empirical coverage and mean width on the test split, overall and per stratum, since tight days are where coverage usually breaks. Provide `predict_day(day) -> {mean, lo, hi}` for the advisor and UI.",
     "acceptance_criteria": [
      "Empirical coverage of 90% conformal intervals on the test split is within 88-92% overall (test on a fixed dataset).",
      "Coverage and width per stratum are reported for both methods, and under-covered strata are named.",
      "`predict_day` returns mean and interval and is deterministic for a given model hash (test).",
      "Coverage rows are appended to the ML metrics file with method, level and dataset hash."
     ],
     "subtasks": [
      {
       "id": "E15-S05-T01",
       "title": "Implement split conformal",
       "detail": "Absolute-residual quantile from the calibration split with the finite-sample correction."
      },
      {
       "id": "E15-S05-T02",
       "title": "Train quantile models",
       "detail": "5% and 95% quantile versions of the surrogate as a comparison."
      },
      {
       "id": "E15-S05-T03",
       "title": "Evaluate coverage and width",
       "detail": "Overall and per stratum on the test split."
      },
      {
       "id": "E15-S05-T04",
       "title": "Expose `predict_day`",
       "detail": "Service-layer function returning mean, lo, hi and model hash."
      },
      {
       "id": "E15-S05-T05",
       "title": "Expose data for the UI",
       "detail": "JSON payload for an interval display that E11 can render next to KPIs."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E15-S04"
     ],
     "priority": "should",
     "size": "M",
     "estimate": {
      "tokens": 100000,
      "model": "opus",
      "why": "Conformal correctness and honest per-stratum coverage need statistical care.",
      "effort": "high"
     },
     "tags": [
      "ml",
      "api",
      "test"
     ],
     "check": "`pytest tests/ml/test_intervals.py` passes and `twin ml surrogate coverage` prints coverage and width per stratum.",
     "status": "todo"
    },
    {
     "id": "E15-S06",
     "title": "Build a rush-order accept/reject advisor and check it against the real sim",
     "type": "feature",
     "user_story": "As a factory manager, I want an instant answer to \"can we accept a City x2 rush order due in 3 hours without making others late?\", confirmed by a real simulation, so that I can promise the customer safely.",
     "description": "Given a day, an arrival time and a rush order (timing semantics from the E08 rush-order decision), use the surrogate with intervals to predict the change in on-time count of the existing orders and accept only if the pessimistic bound keeps them on time. Then run the real simulator to confirm. Evaluate the advisor on 500 held-out (day, rush order) pairs against a simple load-threshold rule and report the confusion matrix, false-accept rate and time per answer.",
     "acceptance_criteria": [
      "`twin rush advise --day <seed> --at 10:30 --order City:2 --due 13:30` prints the advice, interval, the real-sim verdict and whether they agree.",
      "On 500 held-out pairs, a table reports accuracy, false-accept rate and false-reject rate for the advisor and the load-threshold baseline; rows appended to the ML metrics file.",
      "The real-sim confirmation uses the same policy and seed as the base day (test that the base-day result without the rush order is unchanged).",
      "Median time per surrogate answer and per real-sim answer are reported, with an honest note on whether the speed-up matters at this factory size.",
      "The advisor payload (advice, interval, confirmed verdict, agree flag) is exposed for the UI."
     ],
     "subtasks": [
      {
       "id": "E15-S06-T01",
       "title": "Define rush-order features",
       "detail": "Features of the day plus the rush order (arrival, due, extra work per machine) consistent with E15-S03."
      },
      {
       "id": "E15-S06-T02",
       "title": "Write the decision rule",
       "detail": "Accept if the upper bound of predicted extra late orders is zero; threshold configurable."
      },
      {
       "id": "E15-S06-T03",
       "title": "Confirm with the simulator",
       "detail": "Apply the E08 rush-order patch and run the real day."
      },
      {
       "id": "E15-S06-T04",
       "title": "Implement the load-threshold baseline",
       "detail": "Accept if bottleneck load after the rush order stays below a level tuned on the calibration split."
      },
      {
       "id": "E15-S06-T05",
       "title": "Evaluate on 500 held-out pairs",
       "detail": "Confusion matrices, error rates, timings."
      },
      {
       "id": "E15-S06-T06",
       "title": "Expose data for the UI",
       "detail": "Service function returning the advisor payload for E10/E11."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E15-S05",
      "E08-S04"
     ],
     "priority": "could",
     "size": "M",
     "estimate": {
      "tokens": 120000,
      "model": "sonnet",
      "why": "Combines existing surrogate and scenario code; evaluation is mechanical.",
      "effort": "medium"
     },
     "tags": [
      "ml",
      "api",
      "test"
     ],
     "check": "`pytest tests/ml/test_rush_advisor.py` passes and `twin rush evaluate --pairs 500` prints the advisor vs baseline table.",
     "status": "todo"
    },
    {
     "id": "E15-S07",
     "title": "Forecast order demand on a labelled-synthetic history",
     "type": "feature",
     "user_story": "As a planner, I want a forecast of tomorrow's order count and City/Kids mix with an honest seasonal-naive baseline, so that the twin can simulate predicted days, not only random ones.",
     "description": "Write a synthetic order-history generator (two years of daily orders with weekly and yearly seasonality such as a spring bike peak, mild trend, holidays and noise; parameters in a data file, output clearly labelled SYNTHETIC). Compare naive, seasonal-naive (weekly) and moving-average baselines with a gradient-boosted model on calendar and lag features, using a rolling-origin backtest. Feed the forecast into the E05 day generator to produce a predicted day and its simulated KPIs.",
     "acceptance_criteria": [
      "The history generator is seeded, its parameters come from a data file, and every output file and plot carries a 'synthetic' label (test checks the header).",
      "The backtest uses rolling origins with no future data in features (test that lag features at date t only use dates < t).",
      "A table reports MAE and MASE for naive, seasonal-naive, moving average and the model; rows appended to the ML metrics file.",
      "`twin forecast tomorrow --history <file>` prints the predicted count and mix with an interval and simulates one predicted day under the GA policy.",
      "The report states whether the model beats seasonal-naive and by how much."
     ],
     "subtasks": [
      {
       "id": "E15-S07-T01",
       "title": "Write the history generator",
       "detail": "Seasonality, trend, holidays, noise and City/Kids mix shift from a data file; seeded."
      },
      {
       "id": "E15-S07-T02",
       "title": "Implement baselines",
       "detail": "Naive, weekly seasonal-naive and 7-day moving average."
      },
      {
       "id": "E15-S07-T03",
       "title": "Build calendar and lag features",
       "detail": "Day of week, month, holiday flag, lags 1/7/14, with a no-lookahead test."
      },
      {
       "id": "E15-S07-T04",
       "title": "Run the rolling-origin backtest",
       "detail": "Expanding window, one-day-ahead, MAE and MASE per model."
      },
      {
       "id": "E15-S07-T05",
       "title": "Connect to the day generator",
       "detail": "Turn forecast count and mix into a day spec for the E05 generator and run the sim."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E15-S01",
      "E05-S02"
     ],
     "priority": "could",
     "size": "L",
     "estimate": {
      "tokens": 180000,
      "model": "sonnet",
      "why": "Self-contained time-series pipeline with standard baselines.",
      "effort": "medium"
     },
     "tags": [
      "ml",
      "data",
      "test"
     ],
     "check": "`pytest tests/ml/test_forecast.py` passes and `twin forecast backtest` prints MAE/MASE for all models.",
     "status": "todo"
    },
    {
     "id": "E15-S08",
     "title": "Write model cards generated from recorded metrics",
     "type": "docs",
     "user_story": "As a reviewer, I want a model card for each ML model stating data origin, metrics against baselines and limits, generated from the recorded results, so that no number in the docs is hand-typed or stale.",
     "description": "Create a model-card template (intended use, data and its synthetic origin, training/test split and seeds, metrics vs baselines, calibration/coverage, OOD behaviour, known limits, hashes). Generate cards for the surrogate, the conformal intervals, the rush advisor and the demand forecaster from the ML metrics file and manifests. E16 reuses the template; E21 publishes the cards in the docs site.",
     "acceptance_criteria": [
      "`twin ml cards` writes one Markdown card per model under docs/model-cards/ (or the path E21 chooses).",
      "A test checks that every metric in each card equals the latest matching row in the ML metrics file.",
      "Each card states the dataset hash, git SHA and that data are synthetic.",
      "Each card has a 'When not to use this model' section with at least one OOD finding from E15-S04."
     ],
     "subtasks": [
      {
       "id": "E15-S08-T01",
       "title": "Write the template",
       "detail": "Jinja2 or string template with the sections listed in the description."
      },
      {
       "id": "E15-S08-T02",
       "title": "Collect metrics and manifests",
       "detail": "Read the ML metrics file and manifests; pick the latest row per model and metric."
      },
      {
       "id": "E15-S08-T03",
       "title": "Generate the cards",
       "detail": "One card per model; missing metrics raise an error rather than leaving blanks."
      },
      {
       "id": "E15-S08-T04",
       "title": "Add the consistency test",
       "detail": "Parse cards back and compare numbers with the metrics file."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E15-S04",
      "E15-S05"
     ],
     "priority": "should",
     "size": "S",
     "estimate": {
      "tokens": 50000,
      "model": "haiku",
      "why": "Templated documentation from existing data.",
      "effort": "low"
     },
     "tags": [
      "docs",
      "ml"
     ],
     "check": "`pytest tests/ml/test_model_cards.py` passes and `twin ml cards` lists the generated card files.",
     "status": "todo"
    }
   ]
  },
  {
   "id": "E16",
   "phase": "M3",
   "title": "Predictive maintenance",
   "goal": "Cut, Weld, Paint and Assemble emit synthetic degradation sensor data tied to failure events in the simulator; anomaly and remaining-useful-life models, validated first on AI4I 2020 and NASA C-MAPSS, feed predicted breakdowns into what-if scenarios and a maintenance-window planner that minimises lateness.",
   "showcase_value": "Closes the loop the BMW-style twin promises: sensor data to failure prediction to a maintenance slot chosen by simulation, with leakage-safe validation on public benchmarks and MTBF/MTTR reported like a real plant.",
   "kb_refs": [
    "kb/01 What-if questions (Machine breaks)",
    "kb/01 Step 7",
    "reports/ml-for-scheduling.md#predictive-maintenance",
    "reports/digital-twin-industry.md#5-feature-ideas-scaled-to-our-bike-factory"
   ],
   "stories": [
    {
     "id": "E16-S01",
     "title": "Decide the degradation model behind the synthetic sensors",
     "type": "decision",
     "user_story": "As Leo, I want to choose how machine wear and failures are generated, so that the sensor data are credible and the models have a real hidden signal to learn.",
     "description": "Each machine gets a hidden health state that degrades with busy minutes from the simulator (load-dependent wear); sensors (vibration, temperature, current) are noisy functions of that state; a failure happens when the hidden state crosses a threshold, never decided from sensor values. Breakdown handling in the sim follows the E08 breakdown-semantics decision. Claude presents the options below and waits.",
     "acceptance_criteria": [
      "Options with pros/cons are presented and Leo's choice is recorded in kb/04-decisions.md with a Why.",
      "The decision lists the per-machine parameters that go into a data file (drift, noise, threshold, repair-time distribution).",
      "The decision states how true RUL is computed for evaluation."
     ],
     "subtasks": [
      {
       "id": "E16-S01-T01",
       "title": "Sketch each machine's sensors",
       "detail": "Cut: vibration and spindle current; Weld: temperature and current; Paint: pump current and booth temperature; Assemble: tool vibration and current."
      },
      {
       "id": "E16-S01-T02",
       "title": "Draft parameter ranges",
       "detail": "Target MTBF in working days per machine so that a 60-day horizon sees several failures."
      },
      {
       "id": "E16-S01-T03",
       "title": "Present options and wait",
       "detail": "Options table with recommendation; record Leo's choice and Why in kb/04."
      }
     ],
     "decision": {
      "question": "Which stochastic process drives machine wear and failure?",
      "options": [
       {
        "label": "A) Wiener process with drift",
        "pros": "Simple; first-passage time is inverse Gaussian, so true RUL has a closed form to test against.",
        "cons": "Wear can decrease between samples, which is physically odd for blade or tool wear."
       },
       {
        "label": "B) Gamma process",
        "pros": "Monotone wear, standard in degradation literature, load-dependent increments are natural.",
        "cons": "First-passage distribution needs simulation or approximation; true RUL computed by seeded forward simulation."
       },
       {
        "label": "C) Weibull hazard with age covariate",
        "pros": "Directly sets MTBF; easy to calibrate.",
        "cons": "Failure is not tied to a degradation path, so sensors carry little signal and the RUL model has nothing real to learn."
       }
      ],
      "recommendation": "B, because monotone, load-driven wear is what a recruiter or engineer expects from a cutting blade or weld tip, and seeded forward simulation gives exact RUL truth; keep A as a unit-test reference.",
      "blocks": [
       "E16-S02"
      ]
     },
     "resolves": [],
     "depends_on": [
      "E08-S02"
     ],
     "priority": "should",
     "size": "S",
     "estimate": {
      "tokens": 40000,
      "model": "opus",
      "why": "Modelling choice that determines whether the ML has a learnable signal.",
      "effort": "high"
     },
     "tags": [
      "ml",
      "data",
      "sim"
     ],
     "check": "kb/04-decisions.md has the degradation-model entry with parameters list and RUL-truth method.",
     "status": "todo"
    },
    {
     "id": "E16-S02",
     "title": "Generate run-to-failure sensor histories linked to simulated days",
     "type": "feature",
     "user_story": "As an ML engineer, I want seeded multi-day sensor histories for Cut, Weld, Paint and Assemble with failure and repair events, so that anomaly and RUL models train on data tied to the factory's real workload.",
     "description": "Implement the E16-S01 process with per-machine parameters in a data file (e.g. `data/maintenance.json`, referenced from the factory data). Chain simulated days (E05 generator plus a policy) so wear accumulates with each machine's busy minutes; sample sensors every N busy minutes; record failures, repair durations, preventive replacements (right-censoring) and the hidden state in a separate truth file that is never used as a feature. Export failure events in the E08 scenario patch format.",
     "acceptance_criteria": [
      "Same seed and parameters give byte-identical sensor and event files (test).",
      "Hidden state never appears in the feature files; a test asserts the column sets are disjoint.",
      "A failure is logged exactly when the hidden state crosses its threshold (test), and wear is monotone if option B was chosen.",
      "Over 1,000 seeded runs, mean time to failure per machine is within 10% of the configured target (test, marked slow).",
      "Failure events convert to valid E08 breakdown patches (e.g. Weld down 10:30 for 95 min) that the simulator runs.",
      "Dataset files and manifest follow the E15-S01 decision."
     ],
     "subtasks": [
      {
       "id": "E16-S02-T01",
       "title": "Add the maintenance data file",
       "detail": "Per-machine drift, noise, threshold, sensor gains and repair-time distribution, validated at load."
      },
      {
       "id": "E16-S02-T02",
       "title": "Implement the degradation process",
       "detail": "Seeded increments driven by busy minutes from the simulator's event log."
      },
      {
       "id": "E16-S02-T03",
       "title": "Sample sensors",
       "detail": "Vibration, temperature, current as functions of the hidden state plus noise and load."
      },
      {
       "id": "E16-S02-T04",
       "title": "Chain days and record events",
       "detail": "Multi-day loop with failures, repairs, censoring; truth file kept separate."
      },
      {
       "id": "E16-S02-T05",
       "title": "Export breakdown patches",
       "detail": "Convert failure events into the E08 scenario format."
      },
      {
       "id": "E16-S02-T06",
       "title": "Write tests and a CLI",
       "detail": "`twin pdm generate --runs 50 --days 60` prints failures per machine and the manifest hash."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E16-S01",
      "E15-S01",
      "E08-S01",
      "E05-S02"
     ],
     "priority": "should",
     "size": "L",
     "estimate": {
      "tokens": 220000,
      "model": "opus",
      "why": "Stochastic process core coupled to the engine with strict determinism and no-leakage guarantees.",
      "effort": "high"
     },
     "tags": [
      "ml",
      "data",
      "sim",
      "test"
     ],
     "check": "`pytest tests/pdm/test_generator.py` passes and `twin pdm generate --runs 50 --days 60` prints failures per machine.",
     "status": "todo"
    },
    {
     "id": "E16-S03",
     "title": "Detect anomalies and failure risk, validated on AI4I 2020 first",
     "type": "feature",
     "user_story": "As a maintenance lead, I want a failure-risk score per machine validated on a public benchmark before it runs on our synthetic sensors, so that I know the model code is sound.",
     "description": "Step 1: download AI4I 2020 (UCI 601, CC BY 4.0) via a script with a SHA-256 check into an untracked cache; train a classifier for 'machine failure' and compare it with the majority class and a single-threshold rule; report PR-AUC and recall at fixed precision overall and per failure mode, with a stratified split (rows are independent products, noted in the report). Step 2: on the E16-S02 data, train an unsupervised IsolationForest and a supervised 'fails within H busy hours' classifier, split by run, against a z-score threshold baseline; report PR-AUC, alert lead time and false alarms per machine-week.",
     "acceptance_criteria": [
      "The AI4I download script verifies the checksum and CI uses a small committed fixture instead of the network.",
      "A test asserts that no run id appears in both train and test on the synthetic data.",
      "Tables report PR-AUC and recall at precision 0.8 for model and baselines on AI4I and on synthetic data; accuracy is not used as a headline metric.",
      "The median alert lead time before failure and false alarms per machine-week are reported per machine (Cut/Weld/Paint/Assemble).",
      "Rows are appended to the ML metrics file with dataset hashes and seeds."
     ],
     "subtasks": [
      {
       "id": "E16-S03-T01",
       "title": "Write the AI4I fetch script",
       "detail": "Download, checksum, cache outside git; tiny fixture for CI."
      },
      {
       "id": "E16-S03-T02",
       "title": "Train and evaluate on AI4I",
       "detail": "Classifier vs majority and threshold baselines; per-failure-mode PR-AUC."
      },
      {
       "id": "E16-S03-T03",
       "title": "Build window features on synthetic data",
       "detail": "Rolling mean, slope and std of each sensor over the last K samples."
      },
      {
       "id": "E16-S03-T04",
       "title": "Train IsolationForest and the horizon classifier",
       "detail": "Split by run id; seeded."
      },
      {
       "id": "E16-S03-T05",
       "title": "Report lead time and false alarms",
       "detail": "Per machine, with the z-score baseline alongside."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E16-S02",
      "E15-S02"
     ],
     "priority": "should",
     "size": "L",
     "estimate": {
      "tokens": 200000,
      "model": "sonnet",
      "why": "Standard classification pipelines; the leakage rules are clearly specified.",
      "effort": "medium"
     },
     "tags": [
      "ml",
      "data",
      "test"
     ],
     "check": "`pytest tests/pdm/test_anomaly.py` passes and `twin pdm anomaly evaluate` prints PR-AUC tables for AI4I and synthetic data.",
     "status": "todo"
    },
    {
     "id": "E16-S04",
     "title": "Predict remaining useful life, validated on NASA C-MAPSS first",
     "type": "feature",
     "user_story": "As a maintenance lead, I want a remaining-useful-life estimate with an interval per machine, validated on C-MAPSS, so that I can plan maintenance before Weld or Cut fails.",
     "description": "Step 1: fetch C-MAPSS FD001 via a checksummed script; split strictly by engine unit (official train/test files); use the usual piecewise-linear RUL cap; compare a gradient-boosted regressor on rolling sensor features with baselines (mean training RUL at the same cycle, linear on cycle count); report RMSE and the NASA asymmetric score. Step 2: train the same pipeline on E16-S02 data with RUL in busy minutes, split by run, and add conformal intervals reusing E15-S05 code.",
     "acceptance_criteria": [
      "Tests assert no unit (C-MAPSS) or run id (synthetic) appears in both train and test.",
      "Tables report RMSE and NASA score for the model and both baselines on FD001, and RMSE plus interval coverage on synthetic data.",
      "Predicted vs true RUL plots per machine are saved under results/figures/.",
      "`predict_rul(machine_history) -> {rul, lo, hi}` is deterministic for a given model hash (test).",
      "Rows are appended to the ML metrics file; the report notes honestly if the model only matches the baseline."
     ],
     "subtasks": [
      {
       "id": "E16-S04-T01",
       "title": "Write the C-MAPSS fetch script",
       "detail": "Download, checksum, cache outside git; tiny fixture for CI."
      },
      {
       "id": "E16-S04-T02",
       "title": "Build the FD001 pipeline",
       "detail": "RUL cap, rolling features, unit-level split, model and baselines."
      },
      {
       "id": "E16-S04-T03",
       "title": "Port the pipeline to synthetic data",
       "detail": "RUL in busy minutes per machine, split by run."
      },
      {
       "id": "E16-S04-T04",
       "title": "Add conformal intervals",
       "detail": "Reuse the split-conformal code from E15-S05 on a calibration set of runs."
      },
      {
       "id": "E16-S04-T05",
       "title": "Expose `predict_rul`",
       "detail": "Service-layer function used by E16-S05 and E16-S06."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E16-S02",
      "E15-S05"
     ],
     "priority": "should",
     "size": "L",
     "estimate": {
      "tokens": 200000,
      "model": "sonnet",
      "why": "Well-known benchmark pipeline; reuses conformal code.",
      "effort": "medium"
     },
     "tags": [
      "ml",
      "data",
      "test"
     ],
     "check": "`pytest tests/pdm/test_rul.py` passes and `twin pdm rul evaluate` prints the FD001 and synthetic tables.",
     "status": "todo"
    },
    {
     "id": "E16-S05",
     "title": "Report MTBF, MTTR and availability per machine and expose machine health",
     "type": "feature",
     "user_story": "As a plant manager, I want MTBF, MTTR and availability per machine next to the anomaly score and RUL, so that I read the twin like a real shop-floor report.",
     "description": "Extend the E03 KPI module to compute MTBF, MTTR and availability (the availability factor of OEE) from failure and repair events in the event log over a multi-day horizon. Build a machine-health payload per machine (status, anomaly score, RUL with interval, MTBF, MTTR, last failure) for the UI health panel owned by E11.",
     "acceptance_criteria": [
      "On a hand-written event log with known failures, MTBF, MTTR and availability match hand-computed values (test).",
      "With no failures in the horizon, MTBF is reported as 'no failures in N busy hours' rather than infinity or zero (test).",
      "`twin pdm health --run <id>` prints a table for Cut, Weld, Paint and Assemble.",
      "The health payload validates against a JSON Schema and is exposed through the service layer for E10/E11."
     ],
     "subtasks": [
      {
       "id": "E16-S05-T01",
       "title": "Add maintenance KPIs",
       "detail": "MTBF, MTTR, availability from event-log failure and repair records, horizon-aware."
      },
      {
       "id": "E16-S05-T02",
       "title": "Write hand-computed tests",
       "detail": "Small event logs with known answers, including the no-failure case."
      },
      {
       "id": "E16-S05-T03",
       "title": "Build the health payload",
       "detail": "Combine KPIs with anomaly score (E16-S03) and RUL (E16-S04)."
      },
      {
       "id": "E16-S05-T04",
       "title": "Expose data for the UI",
       "detail": "Service function and JSON Schema for the machine-health panel."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E16-S02",
      "E03-S02",
      "E16-S04"
     ],
     "priority": "should",
     "size": "M",
     "estimate": {
      "tokens": 90000,
      "model": "sonnet",
      "why": "KPI arithmetic and payload assembly with clear tests.",
      "effort": "medium"
     },
     "tags": [
      "ml",
      "api",
      "test"
     ],
     "check": "`pytest tests/pdm/test_maintenance_kpis.py` passes and `twin pdm health --run 3` prints the per-machine table.",
     "status": "todo"
    },
    {
     "id": "E16-S06",
     "title": "Feed predicted breakdowns into what-if scenarios",
     "type": "feature",
     "user_story": "As a planner, I want tomorrow's predicted breakdown risk turned into scenario patches and simulated, so that I see which orders are at risk before a machine fails.",
     "description": "From the RUL distribution at the start of a day, compute per-machine breakdown probability within the day and sample seeded breakdown patches (start time and repair duration) in the E08 format. Simulate each held-out day under each policy with N sampled patches and report expected on-time rate and tardiness under risk. Check predictions against the synthetic ground truth of actual failures.",
     "acceptance_criteria": [
      "Same seed gives the same sampled patches (test).",
      "For days whose true failure falls inside the day, the predicted probability is on average higher than for days without (reported with a reliability plot).",
      "A table compares FIFO, EDD, ATC and the GA under predicted-risk scenarios on the same held-out days, with rows appended to results/runs.tsv tagged `pdm-risk`.",
      "`twin pdm risk --day <seed>` prints per-machine breakdown probability and the orders most likely to be late."
     ],
     "subtasks": [
      {
       "id": "E16-S06-T01",
       "title": "Convert RUL to in-day failure probability",
       "detail": "Use the RUL interval or quantiles to get P(failure before 16:00) per machine."
      },
      {
       "id": "E16-S06-T02",
       "title": "Sample breakdown patches",
       "detail": "Seeded start time and repair duration from the maintenance data file."
      },
      {
       "id": "E16-S06-T03",
       "title": "Simulate under risk",
       "detail": "N samples per held-out day per policy via the E08 runner."
      },
      {
       "id": "E16-S06-T04",
       "title": "Check against ground truth",
       "detail": "Reliability of predicted probabilities vs actual synthetic failures."
      },
      {
       "id": "E16-S06-T05",
       "title": "Expose data for the UI",
       "detail": "Per-order lateness risk payload that E11 can show on the Gantt."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E16-S04",
      "E08-S05"
     ],
     "priority": "could",
     "size": "M",
     "estimate": {
      "tokens": 110000,
      "model": "sonnet",
      "why": "Glue between existing RUL and scenario code with a probabilistic twist.",
      "effort": "medium"
     },
     "tags": [
      "ml",
      "sim",
      "test"
     ],
     "check": "`pytest tests/pdm/test_risk_scenarios.py` passes and `twin pdm risk --day 12` prints probabilities and at-risk orders.",
     "status": "todo"
    },
    {
     "id": "E16-S07",
     "title": "Decide how maintenance windows are planned",
     "type": "decision",
     "user_story": "As Leo, I want to choose how a maintenance slot is picked, so that the planner minimises lateness with a method I can explain.",
     "description": "A preventive maintenance job takes a machine down for a set time (from the data file) and resets wear. The planner must choose whether and when to maintain each machine to minimise expected lateness over a multi-day horizon. Claude presents the options below and waits.",
     "acceptance_criteria": [
      "Options with pros/cons are presented and Leo's choice is recorded in kb/04-decisions.md with a Why.",
      "The decision lists the comparison strategies: run-to-failure, fixed interval, RUL threshold and the chosen planner.",
      "The decision states the horizon length and how wear carries across days."
     ],
     "subtasks": [
      {
       "id": "E16-S07-T01",
       "title": "Quantify the search space",
       "detail": "Candidate slots per day (e.g. every 15 min plus before/after shift) times machines times horizon days."
      },
      {
       "id": "E16-S07-T02",
       "title": "Check CP-SAT readiness",
       "detail": "Whether the E12 model can take an optional maintenance interval per machine."
      },
      {
       "id": "E16-S07-T03",
       "title": "Present options and wait",
       "detail": "Options table with recommendation; record Leo's choice and Why in kb/04."
      }
     ],
     "decision": {
      "question": "How does the planner choose maintenance windows?",
      "options": [
       {
        "label": "A) Simulation-based slot search",
        "pros": "Tries each candidate slot with the production policy and picks the lowest expected lateness; reuses the sim; easy to explain.",
        "cons": "Greedy per day, not optimal over the horizon; cost grows with slots times risk samples."
       },
       {
        "label": "B) CP-SAT with an optional maintenance interval",
        "pros": "Exact for one day, consistent with the E12 benchmark.",
        "cons": "Perfect foresight of orders; expected-risk objective is awkward in CP-SAT; more modelling work."
       },
       {
        "label": "C) RUL-threshold rule at the first idle gap",
        "pros": "Trivial, very fast, a natural baseline.",
        "cons": "Ignores order deadlines, so it can schedule maintenance right before a tight order."
       }
      ],
      "recommendation": "A, because at 4 machines and about 34 slots per day the search is cheap, it uses the same policy and simulator the rest of the project trusts, and C is kept as a baseline.",
      "blocks": [
       "E16-S08"
      ]
     },
     "resolves": [],
     "depends_on": [
      "E16-S06",
      "E12-S02"
     ],
     "priority": "could",
     "size": "S",
     "estimate": {
      "tokens": 40000,
      "model": "opus",
      "why": "Planning-method choice between simulation search and exact optimisation.",
      "effort": "high"
     },
     "tags": [
      "ml",
      "sim"
     ],
     "check": "kb/04-decisions.md has the maintenance-planner entry; no code changed.",
     "status": "todo"
    },
    {
     "id": "E16-S08",
     "title": "Plan maintenance windows and compare against run-to-failure and fixed intervals",
     "type": "feature",
     "user_story": "As a plant manager, I want the twin to schedule preventive maintenance where it costs the least lateness and prove it beats simpler strategies, so that I can justify the maintenance plan.",
     "description": "Implement the E16-S07 planner over a horizon of chained held-out days (e.g. 60 days, wear carrying over). Compare run-to-failure, fixed-interval preventive maintenance, RUL threshold and the planner on the same days and seeds with the E07 paired statistics. Metrics: on-time rate, total tardiness, unplanned breakdowns, maintenance minutes and availability. Write the maintenance model card with the E15-S08 template.",
     "acceptance_criteria": [
      "Same seed gives the same plan and results for each strategy (test).",
      "The planner never schedules maintenance overlapping a running operation on that machine (test on the event log).",
      "A table reports all metrics per strategy with paired bootstrap CIs vs run-to-failure; rows appended to results/runs.tsv tagged `pdm-plan`.",
      "`twin pdm plan --day <seed>` prints the chosen window per machine (e.g. 'Weld 12:15-12:45') and the expected lateness saved.",
      "A model card for the anomaly, RUL and planner components is generated and states the synthetic origin of data.",
      "The planned maintenance blocks are exposed as Gantt data for the UI."
     ],
     "subtasks": [
      {
       "id": "E16-S08-T01",
       "title": "Implement the planner",
       "detail": "Per the decision, using the E08 runner and the production policy."
      },
      {
       "id": "E16-S08-T02",
       "title": "Implement comparison strategies",
       "detail": "Run-to-failure, fixed interval (K days), RUL threshold."
      },
      {
       "id": "E16-S08-T03",
       "title": "Run the multi-day evaluation",
       "detail": "Chained held-out days, same seeds per strategy, paired stats from E07."
      },
      {
       "id": "E16-S08-T04",
       "title": "Add overlap and determinism tests",
       "detail": "Event-log check that maintenance never overlaps an operation."
      },
      {
       "id": "E16-S08-T05",
       "title": "Generate the model card",
       "detail": "Reuse the E15-S08 template with metrics from the ML metrics file."
      },
      {
       "id": "E16-S08-T06",
       "title": "Expose data for the UI",
       "detail": "Maintenance blocks and saved-lateness numbers for the E11 Gantt."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E16-S07",
      "E07-S02",
      "E15-S08"
     ],
     "priority": "could",
     "size": "L",
     "estimate": {
      "tokens": 200000,
      "model": "opus",
      "why": "Planner core plus multi-day paired evaluation with subtle carry-over state.",
      "effort": "high"
     },
     "tags": [
      "ml",
      "sim",
      "test",
      "docs"
     ],
     "check": "`pytest tests/pdm/test_planner.py` passes and `twin pdm plan evaluate --days 60` prints the strategy comparison table.",
     "status": "todo"
    }
   ]
  },
  {
   "id": "E17",
   "phase": "M4",
   "title": "Live shop-floor twin",
   "goal": "A seeded shop-floor emulator runs the 'real' bike factory with noisy durations and breakdowns, streams machine and worker events, and the twin syncs its state, detects plan-vs-actual divergence, replans on a rolling horizon and sends the new plan back to the emulator, closing the loop.",
   "showcase_value": "It moves the project honestly from a digital model to a digital shadow to a closed-loop digital twin (Kritzinger et al. 2018), with industrial vocabulary (Sparkplug-style topics, OEE, MTBF/MTTR, ISA-95 level 3) that engineers recognise.",
   "kb_refs": [
    "reports/digital-twin-industry.md §3-§5",
    "kb/02-factory-data.json"
   ],
   "stories": [
    {
     "id": "E17-S01",
     "title": "Decide the event transport between emulator and twin",
     "type": "decision",
     "user_story": "As Leo, I want to choose how the emulator and the twin exchange events, so that the live twin runs locally and in free CI without a paid service.",
     "description": "The emulator publishes machine/worker events and receives dispatch plans; the twin subscribes. The transport must be deterministic in tests (virtual clock) and runnable with one command. This story compares an in-process bus, a real MQTT broker in Docker, and an abstraction that supports both.",
     "acceptance_criteria": [
      "Three options are written with pros and cons, each stating how it runs in GitHub Actions without paid services",
      "Each option states how the CI test of a full emulated day stays deterministic (same seed, same event sequence)",
      "A recommendation is given and no transport code is written before Leo chooses",
      "The chosen option is recorded in kb/04-decisions.md with Why and Revisit-if"
     ],
     "subtasks": [
      {
       "id": "E17-S01-T01",
       "title": "Read the relevant decisions and reports",
       "detail": "Read kb/04, kb/01 and the cited report sections so the options respect accepted decisions (determinism, data-driven numbers)."
      },
      {
       "id": "E17-S01-T02",
       "title": "Sketch the event flow",
       "detail": "Draw emulator -> bus -> twin -> plan -> bus -> emulator for one Weld breakdown so each option can be judged on the same example."
      },
      {
       "id": "E17-S01-T03",
       "title": "Check broker options",
       "detail": "Verify licence and Docker image of Eclipse Mosquitto (EPL/EDL) and a pure-Python broker such as amqtt for a CI service container."
      },
      {
       "id": "E17-S01-T04",
       "title": "Present options and stop",
       "detail": "Write the 2-3 options with pros/cons and a recommendation in the session, then wait for Leo's choice without writing code."
      },
      {
       "id": "E17-S01-T05",
       "title": "Record the choice",
       "detail": "When Leo answers, add the D-entry with its Why and Revisit-if to kb/04-decisions.md and update kb/05-progress.md."
      }
     ],
     "decision": {
      "question": "How do the shop-floor emulator and the twin exchange events and plans?",
      "options": [
       {
        "label": "A) In-process async bus (asyncio queues behind a Publisher/Subscriber interface)",
        "pros": "Zero infrastructure, trivially deterministic with a virtual clock, fastest tests, nothing to install for CI or the static demo",
        "cons": "Not a real industrial protocol, so the 'standard interfaces' twin criterion is only simulated; emulator and twin must share a process"
       },
       {
        "label": "B) MQTT with a local Mosquitto broker in docker compose, Sparkplug-B-style topics",
        "pros": "Real protocol engineers recognise, birth/death via last will, separate processes like a real shop floor, broker runs as a free CI service container",
        "cons": "Extra moving part, network timing makes tests flaky unless the virtual clock is driven by messages, Protobuf payloads add work"
       },
       {
        "label": "C) Transport interface with both adapters: in-process for tests and demo, MQTT for the live docker compose mode",
        "pros": "Deterministic CI and a real protocol in the showcase; the twin code never knows which transport it uses",
        "cons": "Two adapters to maintain; must test the MQTT adapter separately (contract test) to avoid drift"
       }
      ],
      "recommendation": "C, because CI stays deterministic on the in-process bus while the docker compose demo shows a real MQTT broker with Sparkplug-style birth/death, and the extra adapter is small.",
      "blocks": [
       "E17-S02",
       "E17-S03"
      ]
     },
     "resolves": [],
     "depends_on": [
      "E02-S05",
      "E10-S01"
     ],
     "priority": "must",
     "size": "S",
     "estimate": {
      "tokens": 40000,
      "model": "opus",
      "why": "Architecture decision shaping all of M4; needs trade-off judgement.",
      "effort": "high"
     },
     "tags": [
      "infra",
      "sim",
      "api"
     ],
     "check": "Decision entry present in kb/04-decisions.md and E17-S02 updated to name the chosen transport",
     "status": "todo"
    },
    {
     "id": "E17-S02",
     "title": "Define the live event contract and bus adapters",
     "type": "feature",
     "user_story": "As a developer, I want one versioned schema and topic namespace for every machine, worker, order and plan event, so that the emulator, twin, recorder and UI all speak the same language.",
     "description": "Extend the E02 event log schema into a live contract (suggested live/contract.py): MachineBirth/Death, OpStarted/OpFinished, MachineDown/Up, WorkerCheckIn/Out, OrderReleased, PlanIssued, PlanAck, each with a sequence number and sim timestamp. Topics follow a Sparkplug-style namespace such as dbf/v1/<site>/<node>/DDATA/<device> (device = cut, weld, paint, assemble, Ana, Ben, Chloé). Implement the transport adapter(s) chosen in E17-S01.",
     "acceptance_criteria": [
      "A JSON Schema (or Pydantic model) exists for every event type and is exported to a file that the frontend can consume",
      "Every published event carries schema_version, seq and sim_time; a consumer rejects an unknown major version with a clear error",
      "Round-trip test: serialising then parsing 1,000 generated events gives identical objects",
      "If MQTT was chosen, a contract test publishes and receives one event of each type through a broker started in CI",
      "Topic names are built from factory data (machine ids, worker names), never hard-coded strings"
     ],
     "subtasks": [
      {
       "id": "E17-S02-T01",
       "title": "Map E02 event log to live events",
       "detail": "List every field of the existing event log and decide which live event carries it so replay of a batch run is possible."
      },
      {
       "id": "E17-S02-T02",
       "title": "Write the models and topic builder",
       "detail": "Implement event models plus a topic_for(event, factory) helper that reads ids from the factory data file."
      },
      {
       "id": "E17-S02-T03",
       "title": "Implement the bus interface",
       "detail": "Add Publisher/Subscriber protocols and the in-process adapter (and the MQTT adapter if chosen) with seq numbering."
      },
      {
       "id": "E17-S02-T04",
       "title": "Add birth/death semantics",
       "detail": "Emit a birth event with static attributes (step, eligible workers) when a machine node connects and a death event on disconnect or last will."
      },
      {
       "id": "E17-S02-T05",
       "title": "Export the schema",
       "detail": "Generate schemas/live-events.schema.json in a test so the UI and docs can use it and CI fails if it drifts."
      },
      {
       "id": "E17-S02-T06",
       "title": "Test round trips",
       "detail": "Add property-based round-trip tests with Hypothesis over all event types."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E17-S01",
      "E02-S05"
     ],
     "priority": "must",
     "size": "M",
     "estimate": {
      "tokens": 100000,
      "model": "sonnet",
      "why": "Well-specified schema and adapter work once the transport is chosen.",
      "effort": "medium"
     },
     "tags": [
      "sim",
      "api",
      "infra",
      "test"
     ],
     "check": "`pytest tests/live/test_contract.py` passes, including the round-trip property test",
     "status": "todo"
    },
    {
     "id": "E17-S03",
     "title": "Build the seeded shop-floor emulator",
     "type": "feature",
     "user_story": "As the twin, I want a stand-in 'real' factory that behaves unlike the model in realistic ways, so that sync, divergence and rescheduling have something true to react to.",
     "description": "The emulator (suggested live/emulator.py) runs a day of the bike factory on a virtual clock: operation durations are the speed-adjusted kb/02 durations times seeded lognormal noise, machines fail with exponential time-between-failures and lognormal repair times (MTBF/MTTR parameters added to the factory data, not code), and workers can be absent. It executes the dispatch plan it is given (falling back to oldest-first if none) and publishes events through the bus. A pace factor maps sim minutes to wall seconds for live mode; tests run unpaced.",
     "acceptance_criteria": [
      "Same seed and same plan produce a byte-identical event stream across two runs",
      "With noise and failures switched off in the data, the emulator's event stream equals the deterministic engine's event log for the same day and policy",
      "Over 200 seeded days, measured mean duration per step/model is within 2% of the configured mean and measured MTBF/MTTR within 10% of the configured values",
      "Noise, MTBF and MTTR parameters live in the factory data file and are validated by the E01 schema",
      "`emulate --day 3 --seed 42 --pace 60` streams events to the console and ends with a per-order finish summary"
     ],
     "subtasks": [
      {
       "id": "E17-S03-T01",
       "title": "Add stochastic parameters to the data",
       "detail": "Extend the factory data with per-step duration noise sigma and per-machine mtbf_min/mttr_min, with schema validation and defaults that disable noise."
      },
      {
       "id": "E17-S03-T02",
       "title": "Implement the virtual clock",
       "detail": "Write a clock that advances event-to-event in tests and sleeps sim_minutes/pace in live mode, injected into the emulator."
      },
      {
       "id": "E17-S03-T03",
       "title": "Implement stochastic execution",
       "detail": "Run operations with noisy durations from independent seeded RNG streams per machine (SeedSequence.spawn) so adding a machine does not shift other streams."
      },
      {
       "id": "E17-S03-T04",
       "title": "Implement breakdowns and absences",
       "detail": "Generate failure and repair events per machine and apply the breakdown semantics decided in E08 (Q11) to the job in progress."
      },
      {
       "id": "E17-S03-T05",
       "title": "Execute received plans",
       "detail": "Accept a PlanIssued event, ack it, and follow its per-machine order sequence from the next free slot, falling back to oldest-first."
      },
      {
       "id": "E17-S03-T06",
       "title": "Validate the statistics",
       "detail": "Add a slow-marked test that checks sample means of durations, MTBF and MTTR over 200 seeded days."
      },
      {
       "id": "E17-S03-T07",
       "title": "Add the CLI",
       "detail": "Add an `emulate` command with --day, --seed, --pace and --no-noise flags."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E17-S02",
      "E02-S06",
      "E08-S03",
      "E08-S06"
     ],
     "priority": "must",
     "size": "L",
     "estimate": {
      "tokens": 200000,
      "model": "opus",
      "why": "Stochastic simulation core with determinism and statistical validation; easy to get subtly wrong.",
      "effort": "high"
     },
     "tags": [
      "sim",
      "data",
      "test"
     ],
     "check": "`pytest tests/live/test_emulator.py -m 'not slow'` passes and `pytest -m slow tests/live/test_emulator_stats.py` prints measured vs configured MTBF/MTTR within tolerance",
     "status": "todo"
    },
    {
     "id": "E17-S04",
     "title": "Sync the twin state from events and compute live KPIs",
     "type": "feature",
     "user_story": "As a shift supervisor, I want the twin to know at any moment what every machine and worker is doing and how the day's KPIs look, so that I can trust it as a digital shadow of the floor.",
     "description": "A TwinState (suggested live/state.py) is updated by a pure reducer apply(state, event) -> state: machine status (running, idle, starved, down), current job, queues per machine, worker location and task, order progress. Live KPIs are computed incrementally: OEE per machine (availability x performance x quality, quality = 1 because scrap is not modelled, stated in the output), MTBF, MTTR, on-time rate so far, WIP, utilisation. Handles duplicate and out-of-order events by seq.",
     "acceptance_criteria": [
      "Folding the full event stream of an emulated day through the reducer gives the same final state as the emulator's own ground truth snapshot",
      "Incremental KPIs at end of day equal the batch E03 KPIs computed on the same event log (exact match for counts, 1e-9 for ratios)",
      "Duplicate events are ignored and a gap in seq raises a 'resync needed' flag instead of silently corrupting state",
      "OEE output documents quality = 1 and availability counts only unplanned downtime, matching the docs definition",
      "A snapshot can be serialised to JSON and restored, and the restored state reduces further events identically"
     ],
     "subtasks": [
      {
       "id": "E17-S04-T01",
       "title": "Define TwinState",
       "detail": "Model machine, worker, queue and order state with static vs dynamic attributes separated, in the spirit of ISO 23247 OMEs."
      },
      {
       "id": "E17-S04-T02",
       "title": "Write the reducer",
       "detail": "Implement apply(state, event) as a pure function with one handler per event type and seq-based dedup and gap detection."
      },
      {
       "id": "E17-S04-T03",
       "title": "Add incremental KPIs",
       "detail": "Compute OEE, MTBF, MTTR, WIP and on-time rate incrementally and reuse E03 KPI definitions instead of re-deriving them."
      },
      {
       "id": "E17-S04-T04",
       "title": "Snapshot and restore",
       "detail": "Add to_json/from_json for TwinState and a test that restore-then-continue equals uninterrupted reduction."
      },
      {
       "id": "E17-S04-T05",
       "title": "Equivalence tests",
       "detail": "Test reducer final state and KPIs against the emulator ground truth and the batch KPI functions over 20 seeds."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E17-S03",
      "E03-S02"
     ],
     "priority": "must",
     "size": "L",
     "estimate": {
      "tokens": 200000,
      "model": "sonnet",
      "why": "Clear functional design with strong tests; standard implementation work.",
      "effort": "medium"
     },
     "tags": [
      "sim",
      "test",
      "data"
     ],
     "check": "`pytest tests/live/test_state.py tests/live/test_live_kpis.py` passes with the batch-equivalence test over 20 seeds",
     "status": "todo"
    },
    {
     "id": "E17-S05",
     "title": "Detect plan-vs-actual divergence and calibrate the model",
     "type": "feature",
     "user_story": "As a planner, I want the twin to tell me when the floor drifts from the plan and whether its own duration data is wrong, so that I replan in time and fix the model instead of trusting stale numbers.",
     "description": "Compare each operation's planned start/end (from the last issued plan, simulated by the deterministic engine) with actual events: start delay, duration ratio, and the projected tardiness of each order if the rest of the plan runs as is. Emit DivergenceAlert events with severity (info / warning / critical) when thresholds from config are crossed. A calibration report estimates per step/model mean durations, per-worker speed and MTBF/MTTR from recorded events and compares them with the factory data file.",
     "acceptance_criteria": [
      "A Weld breakdown of 120 min on a seeded day produces a critical alert naming the orders projected to become late, within one event of the breakdown",
      "With noise and failures off, a full day produces zero alerts",
      "Thresholds live in a config file, not in code, and each alert includes the measured value and the threshold",
      "`twin calibrate --events runs/live/day3.jsonl` prints estimated vs configured durations per step and model with 95% intervals",
      "If an emulator is configured 15% slower on Paint than the data file, the calibration report flags Paint as out of tolerance"
     ],
     "subtasks": [
      {
       "id": "E17-S05-T01",
       "title": "Project the plan",
       "detail": "Simulate the issued plan with the deterministic engine to get planned start/end per operation and keep it with the plan version."
      },
      {
       "id": "E17-S05-T02",
       "title": "Compute divergence metrics",
       "detail": "Calculate start delay, duration ratio and projected tardiness per order after each event."
      },
      {
       "id": "E17-S05-T03",
       "title": "Emit alerts",
       "detail": "Publish DivergenceAlert events with severity, affected orders and the threshold crossed, reading thresholds from config."
      },
      {
       "id": "E17-S05-T04",
       "title": "Write the calibration estimator",
       "detail": "Estimate step durations, worker speeds and MTBF/MTTR from an event log with bootstrap intervals."
      },
      {
       "id": "E17-S05-T05",
       "title": "Add the calibrate CLI and tests",
       "detail": "Add `twin calibrate` and tests for the no-noise, breakdown and mis-specified-Paint cases."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E17-S04"
     ],
     "priority": "must",
     "size": "M",
     "estimate": {
      "tokens": 100000,
      "model": "sonnet",
      "why": "Metric and estimator code with clear test cases.",
      "effort": "medium"
     },
     "tags": [
      "sim",
      "ml",
      "test"
     ],
     "check": "`pytest tests/live/test_divergence.py tests/live/test_calibration.py` passes and the calibrate command output is pasted in the log",
     "status": "todo"
    },
    {
     "id": "E17-S06",
     "title": "Decide when and how far ahead the twin replans",
     "type": "decision",
     "user_story": "As Leo, I want to choose the rescheduling trigger and horizon, so that the closed loop reacts to breakdowns without thrashing the floor with new plans.",
     "description": "Rolling-horizon rescheduling can be triggered on every disruption, on a fixed period, or by divergence severity, and can replan the rest of the day or a window. The choice affects plan stability (how many jobs move between plans), compute cost per replan and what the experiment in E17-S07 measures. Options also cover which optimiser replans: reuse the trained GA weights, re-run a short GA, or CP-SAT for the window.",
     "acceptance_criteria": [
      "Each option states trigger, horizon, frozen window (jobs already started or starting within N minutes are not moved) and replan optimiser",
      "Each option gives an estimate of replans per day and compute time per replan on the M1 factory",
      "A plan-stability metric (share of operations that change machine slot between consecutive plans) is proposed for all options",
      "No rescheduling code is written before Leo chooses; the choice is recorded in kb/04 with Why"
     ],
     "subtasks": [
      {
       "id": "E17-S06-T01",
       "title": "Read the relevant decisions and reports",
       "detail": "Read kb/04, kb/01 and the cited report sections so the options respect accepted decisions (determinism, data-driven numbers)."
      },
      {
       "id": "E17-S06-T02",
       "title": "Measure replan cost",
       "detail": "Time one rest-of-day simulation per policy on the M1 factory so options quote real numbers."
      },
      {
       "id": "E17-S06-T03",
       "title": "Link to Q13",
       "detail": "Read the E08 decision on retrain vs reuse (Q13) and keep the replan optimiser consistent with it or state the difference."
      },
      {
       "id": "E17-S06-T04",
       "title": "Present options and stop",
       "detail": "Write the 2-3 options with pros/cons and a recommendation in the session, then wait for Leo's choice without writing code."
      },
      {
       "id": "E17-S06-T05",
       "title": "Record the choice",
       "detail": "When Leo answers, add the D-entry with its Why and Revisit-if to kb/04-decisions.md and update kb/05-progress.md."
      }
     ],
     "decision": {
      "question": "What triggers a replan, how far ahead does it look, and which optimiser produces the new plan?",
      "options": [
       {
        "label": "A) Event-driven: replan on every disruption (MachineDown, worker absent, rush order) for the rest of the day with the trained GA weights",
        "pros": "Simple, reacts immediately, cheap (one simulation per policy), easy to explain in the demo",
        "cons": "Ignores slow drift (noisy durations) until it is too late; many disruptions mean many plan changes"
       },
       {
        "label": "B) Periodic rolling horizon: every 30 sim-minutes replan the next 2 hours with a 15-minute frozen window",
        "pros": "Textbook rolling horizon, bounded compute, handles drift and disruptions alike, stable plans",
        "cons": "Reacts up to 30 minutes late to a breakdown; period and horizon are more knobs to justify"
       },
       {
        "label": "C) Hybrid: periodic rolling horizon plus immediate replan on critical divergence alerts, optimiser chosen per replan (GA weights by default, CP-SAT window if under a time limit)",
        "pros": "Best reaction and stability, showcases E12 CP-SAT in the loop, matches how APS systems are described",
        "cons": "Most complex to test and explain; CP-SAT time limit makes runs depend on machine speed unless a deterministic work limit is used"
       }
      ],
      "recommendation": "C with the GA weights as default optimiser, because it reacts to the Weld breakdown at once and still stabilises plans; CP-SAT stays an optional flag with a deterministic work limit so results stay reproducible.",
      "blocks": [
       "E17-S07"
      ]
     },
     "resolves": [],
     "depends_on": [
      "E17-S05",
      "E08-S01"
     ],
     "priority": "must",
     "size": "S",
     "estimate": {
      "tokens": 40000,
      "model": "opus",
      "why": "Control-design trade-off with consequences for evaluation; needs careful reasoning.",
      "effort": "high"
     },
     "tags": [
      "sim",
      "ml"
     ],
     "check": "Decision entry in kb/04-decisions.md, and E17-S07 text updated to the chosen trigger",
     "status": "todo"
    },
    {
     "id": "E17-S07",
     "title": "Close the loop: replan from the live state and send the plan back",
     "type": "feature",
     "user_story": "As a planner, I want the twin to compute a new plan from the current floor state and push it to the floor, so that the system is a real two-way digital twin and not just a shadow.",
     "description": "Add warm-start to the engine: simulate forward from a TwinState snapshot (jobs in progress, machine down until t, queues) instead of from 08:00. On the trigger chosen in E17-S06, the replanner builds candidate plans with the configured policies, picks the best by the E03 score, publishes PlanIssued with a version, and the emulator acks and executes it. Then run the headline experiment: closed loop vs open loop (initial plan only) over the same seeded emulated days with breakdowns.",
     "acceptance_criteria": [
      "Warm-start test: snapshot at 11:00 then simulate to end of day gives the same event log as an uninterrupted run with the same policy",
      "On the seeded Weld-breakdown day, a new plan version is issued, acked by the emulator and visibly followed in the next OpStarted events",
      "Jobs inside the frozen window are never moved between plans (asserted on every replan)",
      "`twin experiment closed-loop --days test --seeds 30` appends rows to results/runs.tsv for open loop and closed loop with on-time rate mean, 95% CI and replans per day",
      "The result is reported honestly in the log even if the closed loop does not improve on-time rate"
     ],
     "subtasks": [
      {
       "id": "E17-S07-T01",
       "title": "Engine warm start",
       "detail": "Add simulate_from(state, policy, until) to the engine using the existing event engine and test it against uninterrupted runs."
      },
      {
       "id": "E17-S07-T02",
       "title": "Replanner service",
       "detail": "Implement a replanner that listens to triggers, snapshots state, evaluates candidate policies and publishes a versioned plan."
      },
      {
       "id": "E17-S07-T03",
       "title": "Frozen window and stability metric",
       "detail": "Enforce the frozen window and log the plan-stability metric for each replan."
      },
      {
       "id": "E17-S07-T04",
       "title": "Emulator plan handover",
       "detail": "Make the emulator switch to the new plan at the next free slot and emit PlanAck with the version."
      },
      {
       "id": "E17-S07-T05",
       "title": "Closed vs open loop experiment",
       "detail": "Run both arms on the same held-out seeded days with the same emulator seeds and write results through the E05 run registry."
      },
      {
       "id": "E17-S07-T06",
       "title": "Paired statistics",
       "detail": "Report the paired difference in on-time rate with a bootstrap CI using the E07 statistics helpers."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E17-S06",
      "E06-S06",
      "E07-S03"
     ],
     "priority": "must",
     "size": "XL",
     "estimate": {
      "tokens": 320000,
      "model": "opus",
      "why": "Engine warm start plus a feedback loop and a fair experiment; the algorithmic core of M4.",
      "effort": "high"
     },
     "tags": [
      "sim",
      "ml",
      "test"
     ],
     "check": "`pytest tests/live/test_warm_start.py tests/live/test_closed_loop.py` passes and the closed-vs-open table with CIs is pasted in the step log",
     "status": "todo"
    },
    {
     "id": "E17-S08",
     "title": "Stream the live twin over WebSocket with record and replay",
     "type": "feature",
     "user_story": "As a UI developer, I want one WebSocket channel that streams twin events and accepts commands, plus recorded streams I can replay, so that the live UI works with or without a running emulator.",
     "description": "Add a /ws/live endpoint to the E10 API: server pushes state deltas, KPI ticks, alerts and plan versions; the client can send pause, resume, set_pace and inject (machine breakdown, worker absent, rush order) commands, which are validated and turned into emulator events. A recorder writes every event to runs/live/<run_id>.jsonl with a header (seed, factory hash, git commit); replay streams a recording at any pace and produces the same TwinState sequence.",
     "acceptance_criteria": [
      "A test client connects, receives the birth events and a full state snapshot first, then deltas in seq order",
      "An `inject breakdown weld 60` command over the socket produces MachineDown for weld and a divergence alert in the stream",
      "Replaying a recording at pace 1000 reproduces the recorded TwinState at every seq (checked by hash)",
      "Invalid commands get a typed error message and do not crash the session; reconnecting resumes from the last seq",
      "The endpoint and message types appear in the API docs (AsyncAPI file or documented OpenAPI extension)"
     ],
     "subtasks": [
      {
       "id": "E17-S08-T01",
       "title": "WebSocket endpoint",
       "detail": "Implement /ws/live with snapshot-then-delta protocol and a heartbeat."
      },
      {
       "id": "E17-S08-T02",
       "title": "Command handling",
       "detail": "Validate pause/resume/set_pace/inject commands against the event contract and route them to the emulator."
      },
      {
       "id": "E17-S08-T03",
       "title": "Recorder",
       "detail": "Write a JSONL recorder with a header and a reader that verifies the factory hash before replay."
      },
      {
       "id": "E17-S08-T04",
       "title": "Replay source",
       "detail": "Implement a replay source that publishes a recording on the bus with the virtual clock so the twin cannot tell it from live."
      },
      {
       "id": "E17-S08-T05",
       "title": "Resume on reconnect",
       "detail": "Keep a bounded ring buffer of recent events so a client can resume from last seq or gets a fresh snapshot."
      },
      {
       "id": "E17-S08-T06",
       "title": "Document the protocol",
       "detail": "Write an AsyncAPI (or markdown) description of the messages generated from the event schema."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E17-S04",
      "E17-S05",
      "E10-S05"
     ],
     "priority": "must",
     "size": "L",
     "estimate": {
      "tokens": 200000,
      "model": "sonnet",
      "why": "API and streaming plumbing on top of a fixed contract.",
      "effort": "medium"
     },
     "tags": [
      "api",
      "sim",
      "test"
     ],
     "check": "`pytest tests/api/test_ws_live.py tests/live/test_replay.py` passes and a 30-second asciinema/console capture of a live session is linked in the log",
     "status": "todo"
    },
    {
     "id": "E17-S09",
     "title": "Add the Live mode screen to the web UI",
     "type": "feature",
     "user_story": "As a recruiter opening the demo, I want a Live page where I watch the floor run, break the Weld machine with one click and see the twin replan, so that I understand in 30 seconds what a closed-loop digital twin is.",
     "description": "A Live page in the E11 app shell: connection status, pace control, plan-vs-actual Gantt (ghost bars for the plan, solid bars for actual, plan version markers), live KPI cards (OEE per machine, MTBF/MTTR, on-time rate so far), an alerts panel, inject buttons (break Weld, Chloé sick, rush City x2) and a replay picker for recorded days. Includes a short docs/live-twin.md that maps components to ISA-95 levels and Kritzinger model/shadow/twin with the emulator clearly labelled as an emulator.",
     "acceptance_criteria": [
      "With the docker compose stack or the replay source, the page shows events within 1 s of emission and a 'Replay' badge when not live",
      "Clicking 'Break Weld' shows the machine as down (red, icon and label, not colour only), an alert, and a new plan version on the Gantt within 2 s",
      "Plan-vs-actual bars are distinguishable without colour (outline vs fill) and each bar has an ARIA label",
      "A Playwright e2e test runs the replay of a recorded breakdown day and asserts the alert and plan-version marker appear; axe reports no serious violations",
      "docs/live-twin.md states which twin level each mode reaches (batch = model, replay/live without replanning = shadow, closed loop = twin against an emulator)"
     ],
     "subtasks": [
      {
       "id": "E17-S09-T01",
       "title": "Live data hook",
       "detail": "Write a typed WebSocket client hook with reconnect and seq resume using the generated event types."
      },
      {
       "id": "E17-S09-T02",
       "title": "Plan-vs-actual Gantt",
       "detail": "Extend the E11 Gantt with a ghost-bar plan layer and plan-version markers."
      },
      {
       "id": "E17-S09-T03",
       "title": "KPI and alerts panels",
       "detail": "Add live KPI cards and an alerts list with severity icons and timestamps."
      },
      {
       "id": "E17-S09-T04",
       "title": "Inject controls and replay picker",
       "detail": "Add the three what-if buttons and a recorded-day selector with pace control."
      },
      {
       "id": "E17-S09-T05",
       "title": "E2E and a11y test",
       "detail": "Add a Playwright test on a committed recording with axe-core checks."
      },
      {
       "id": "E17-S09-T06",
       "title": "Write docs/live-twin.md",
       "detail": "Document the loop, the emulator caveat and the ISA-95 / Kritzinger mapping in one page linked from the UI help."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E17-S08",
      "E11-S05",
      "E11-S04"
     ],
     "priority": "must",
     "size": "L",
     "estimate": {
      "tokens": 200000,
      "model": "sonnet",
      "why": "Frontend feature work on an existing design system and Gantt.",
      "effort": "medium"
     },
     "tags": [
      "ui",
      "docs",
      "test"
     ],
     "check": "`npx playwright test e2e/live.spec.ts` passes and a screenshot of the Live page after 'Break Weld' is added to the log",
     "status": "todo"
    }
   ]
  },
  {
   "id": "E18",
   "phase": "M4",
   "title": "2D/3D factory floor",
   "goal": "An animated, accessible 2D floor view of Cut, Weld, Paint and Assemble with Ana, Ben and Chloé moving between stations and WIP queues filling, driven by the same event log and time cursor as the Gantt, plus an optional 3D view behind a toggle.",
   "showcase_value": "It is the 'BMW virtual factory' moment at student scale: the first thing people see, but built on the real event log so it never lies about the schedule.",
   "kb_refs": [
    "reports/ui-and-showcase.md §1, §3",
    "reports/digital-twin-industry.md §1-§2"
   ],
   "stories": [
    {
     "id": "E18-S01",
     "title": "Describe the floor layout as data",
     "type": "feature",
     "user_story": "As a developer, I want machine positions, worker home spots, WIP buffers and walking paths in a data file, so that the floor view is drawn from data and bigger factories get a layout without code changes.",
     "description": "Add a layout section (suggested data/layout.json, or a block in the factory data) with a coordinate system in metres: machine footprints and anchors for Cut, Weld, Paint and Assemble, an input buffer per machine, worker home positions, and a walkway graph. Validate that every machine in the factory data has a footprint and that the walkway graph connects all stations. Provide an auto-layout function for factories without a layout (grid by step) for E19 instances.",
     "acceptance_criteria": [
      "The default layout loads and validates; removing the Weld footprint gives a validation error that names 'weld'",
      "Every pair of stations has a path in the walkway graph and its length in metres is computed",
      "Auto-layout produces a valid layout for a factory with 3 parallel Cut machines without overlapping footprints",
      "The layout is exposed by the API (e.g. GET /factory/layout) and typed in the frontend client"
     ],
     "subtasks": [
      {
       "id": "E18-S01-T01",
       "title": "Define the layout schema",
       "detail": "Write the schema for footprints, buffers, worker homes and the walkway graph with units."
      },
      {
       "id": "E18-S01-T02",
       "title": "Write the default layout",
       "detail": "Draw a plausible U-shaped line for the 4 machines and put the numbers in the data file."
      },
      {
       "id": "E18-S01-T03",
       "title": "Validate and compute paths",
       "detail": "Add validation and shortest-path lengths between stations."
      },
      {
       "id": "E18-S01-T04",
       "title": "Auto-layout",
       "detail": "Implement a grid-by-step auto-layout used when no layout is given."
      },
      {
       "id": "E18-S01-T05",
       "title": "Expose via API",
       "detail": "Add the layout endpoint and regenerate the TypeScript client."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E01-S04",
      "E10-S03"
     ],
     "priority": "must",
     "size": "M",
     "estimate": {
      "tokens": 100000,
      "model": "sonnet",
      "why": "Schema and small geometry code.",
      "effort": "medium"
     },
     "tags": [
      "data",
      "ui",
      "api"
     ],
     "check": "`pytest tests/test_layout.py` passes and `GET /factory/layout` returns the default layout",
     "status": "todo"
    },
    {
     "id": "E18-S02",
     "title": "Decide the 2D rendering technology",
     "type": "decision",
     "user_story": "As Leo, I want to choose how the floor is drawn, so that it is smooth, accessible and maintainable.",
     "description": "The floor shows 4 machines and 3 workers in M4 but up to ~50 machines and 30 workers on E19 benchmark instances. Options trade accessibility and simplicity (SVG) against raw performance (Canvas / WebGL).",
     "acceptance_criteria": [
      "Three options with pros/cons covering accessibility, performance at 50 machines, testability and bundle size",
      "Each option says how status (running, idle, starved, down, maintenance) is shown with icon plus label, not colour only",
      "A recommendation is given and no rendering code is written before Leo chooses",
      "The choice is recorded in kb/04 with Why and Revisit-if (e.g. frame time over budget)"
     ],
     "subtasks": [
      {
       "id": "E18-S02-T01",
       "title": "Read the relevant decisions and reports",
       "detail": "Read kb/04, kb/01 and the cited report sections so the options respect accepted decisions (determinism, data-driven numbers)."
      },
      {
       "id": "E18-S02-T02",
       "title": "Prototype cost check",
       "detail": "Estimate element counts for the M1 factory and the largest E19 instance to ground the performance argument."
      },
      {
       "id": "E18-S02-T03",
       "title": "Present options and stop",
       "detail": "Write the 2-3 options with pros/cons and a recommendation in the session, then wait for Leo's choice without writing code."
      },
      {
       "id": "E18-S02-T04",
       "title": "Record the choice",
       "detail": "When Leo answers, add the D-entry with its Why and Revisit-if to kb/04-decisions.md and update kb/05-progress.md."
      }
     ],
     "decision": {
      "question": "How is the 2D floor rendered in the React app?",
      "options": [
       {
        "label": "A) Plain SVG with React components",
        "pros": "Each machine and worker is a DOM node, so ARIA labels, focus and hit-testing come free; easy to unit test; tiny bundle",
        "cons": "Many animated nodes can drop frames on the largest instances; animation must avoid React re-render per frame"
       },
       {
        "label": "B) Canvas 2D with a hand-written draw loop",
        "pros": "Fast for hundreds of moving items, full control of the frame loop",
        "cons": "No DOM, so accessibility needs a parallel hidden structure; harder to test; more code"
       },
       {
        "label": "C) PixiJS (WebGL 2D, MIT) via @pixi/react",
        "pros": "Very fast, sprites and filters, scales far beyond our needs",
        "cons": "Extra dependency and learning curve; accessibility as weak as canvas; overkill for 4 machines"
       }
      ],
      "recommendation": "A, because our scale is small, accessibility and testability matter for a showcase, and frames can be driven by a single requestAnimationFrame loop that updates SVG attributes without React re-renders; revisit if the largest E19 instance misses the frame budget.",
      "blocks": [
       "E18-S03",
       "E18-S04"
      ]
     },
     "resolves": [],
     "depends_on": [
      "E18-S01",
      "E11-S01"
     ],
     "priority": "must",
     "size": "S",
     "estimate": {
      "tokens": 40000,
      "model": "opus",
      "why": "Frontend architecture decision with a11y and performance trade-offs.",
      "effort": "high"
     },
     "tags": [
      "ui",
      "perf"
     ],
     "check": "Decision entry in kb/04-decisions.md",
     "status": "todo"
    },
    {
     "id": "E18-S03",
     "title": "Compute floor frames from the event log",
     "type": "feature",
     "user_story": "As a developer, I want a pure function that turns the event log and a time t into a floor frame, so that the 2D view, the 3D view, replay and live mode all show exactly the same state.",
     "description": "Write frameAt(events, layout, t) in TypeScript (suggested ui/src/floor/frame.ts): machine status and current job, queue contents per buffer, each worker's position interpolated along the walkway path when moving between stations, order colours. Worker walking time is a visual interpolation only and must not change schedule times (stated in code docs). Index events for O(log n) lookup so scrubbing is instant.",
     "acceptance_criteria": [
      "Vitest: at an OpStarted time on weld the frame shows weld running with the right order and Ben at the weld anchor",
      "Frames for t before 08:00 and after the last event are valid (idle factory, finished factory)",
      "Scrubbing 1,000 random times over a 200-order day completes in under 50 ms total in the test",
      "The same frames are produced from a batch run and from a replayed live recording of the same day",
      "No factory numbers or names are hard-coded; everything comes from the layout and factory data"
     ],
     "subtasks": [
      {
       "id": "E18-S03-T01",
       "title": "Event index",
       "detail": "Build a time-sorted index per machine and worker for binary-search lookups."
      },
      {
       "id": "E18-S03-T02",
       "title": "Machine and queue state",
       "detail": "Derive status, current job and queue contents at time t."
      },
      {
       "id": "E18-S03-T03",
       "title": "Worker interpolation",
       "detail": "Interpolate worker positions along walkway paths during handovers, clamped to visual-only timing."
      },
      {
       "id": "E18-S03-T04",
       "title": "Fixtures from the backend",
       "detail": "Export two golden event logs from the Python engine as JSON fixtures for the TS tests."
      },
      {
       "id": "E18-S03-T05",
       "title": "Unit and perf tests",
       "detail": "Write Vitest cases for the edge times and a scrub benchmark assertion."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E18-S02",
      "E02-S05"
     ],
     "priority": "must",
     "size": "M",
     "estimate": {
      "tokens": 100000,
      "model": "sonnet",
      "why": "Pure, testable TS logic with clear fixtures.",
      "effort": "medium"
     },
     "tags": [
      "ui",
      "sim",
      "test"
     ],
     "check": "`npm run test -- floor/frame` passes including the scrub timing test",
     "status": "todo"
    },
    {
     "id": "E18-S04",
     "title": "Render the animated 2D floor view",
     "type": "feature",
     "user_story": "As a factory manager, I want to see the floor move: machines changing status, workers walking, WIP queues growing, so that I see bottlenecks at a glance.",
     "description": "A FloorView component in the E11 app renders frames from E18-S03 with the chosen technology. Machines show status colour plus icon plus text label (running, idle, starved, down with hatch, maintenance) per the E11 design tokens; workers are labelled chips (Ana, Ben, Chloé); queues are stacked order tokens with counts; hovering a machine shows current order, worker and time left; clicking opens the same drawer as the Gantt. Works in light and dark themes.",
     "acceptance_criteria": [
      "The Schedule page has a 'Floor' tab that animates the selected run at 60 sim-minutes per second by default",
      "Every status is identifiable in a greyscale screenshot (icon and label present), checked in a Playwright visual test",
      "Clicking the Weld machine opens the job drawer for the order currently on Weld",
      "On the M1 factory, frame time stays under 8 ms (measured with the Performance API in an e2e test)",
      "Light and dark themes both pass axe contrast checks"
     ],
     "subtasks": [
      {
       "id": "E18-S04-T01",
       "title": "Static floor",
       "detail": "Draw footprints, labels, buffers and walkways from the layout."
      },
      {
       "id": "E18-S04-T02",
       "title": "Status styling",
       "detail": "Map statuses to tokens, icons and hatch patterns shared with the Gantt."
      },
      {
       "id": "E18-S04-T03",
       "title": "Animation loop",
       "detail": "Drive one requestAnimationFrame loop that updates positions without React re-renders per frame."
      },
      {
       "id": "E18-S04-T04",
       "title": "Interaction",
       "detail": "Add hover tooltips, click-to-drawer and keyboard focus on machines."
      },
      {
       "id": "E18-S04-T05",
       "title": "Visual and perf tests",
       "detail": "Add Playwright screenshots in both themes and a frame-time assertion."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E18-S03",
      "E11-S02"
     ],
     "priority": "must",
     "size": "L",
     "estimate": {
      "tokens": 200000,
      "model": "sonnet",
      "why": "Frontend rendering and styling work within a decided stack.",
      "effort": "medium"
     },
     "tags": [
      "ui",
      "test"
     ],
     "check": "`npx playwright test e2e/floor.spec.ts` passes and a GIF of the floor animating is added to the log",
     "status": "todo"
    },
    {
     "id": "E18-S05",
     "title": "Share one time cursor between Gantt and floor with playback controls",
     "type": "feature",
     "user_story": "As a user, I want play, pause, speed and scrub controls that move the Gantt now-line and the floor together, so that I can follow one order through the day in both views.",
     "description": "Introduce a shared playback store (suggested ui/src/playback/store.ts) holding t, playing, speed and mode (batch, replay, live). The Gantt now-line, the floor view and the event list subscribe to it. Controls: play/pause (space), speed presets (1x, 10x, 60x, 600x), scrub bar with deadline markers, jump to next event (arrow keys). In live mode the cursor follows the stream and scrubbing switches to a 'paused history' state with a 'Back to live' button.",
     "acceptance_criteria": [
      "Scrubbing the Gantt to 10:30 moves the floor to the same frame and vice versa (asserted in Playwright by reading both data-t attributes)",
      "Keyboard: space toggles play, left/right jump to the previous/next event, all controls have visible focus and labels",
      "In live mode, scrubbing back pauses history view and 'Back to live' returns to the stream head",
      "The URL holds t and speed so a shared link opens at the same moment"
     ],
     "subtasks": [
      {
       "id": "E18-S05-T01",
       "title": "Playback store",
       "detail": "Implement the store with batch, replay and live modes and a single clock source."
      },
      {
       "id": "E18-S05-T02",
       "title": "Wire the Gantt",
       "detail": "Connect the E11 Gantt now-line and scroll position to the store."
      },
      {
       "id": "E18-S05-T03",
       "title": "Wire the floor",
       "detail": "Connect FloorView to the store and remove its local clock."
      },
      {
       "id": "E18-S05-T04",
       "title": "Controls component",
       "detail": "Build the transport bar with speed presets, scrub with deadline markers and keyboard shortcuts."
      },
      {
       "id": "E18-S05-T05",
       "title": "URL sync and tests",
       "detail": "Sync t and speed to the query string and add a Playwright sync test."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E18-S04",
      "E11-S05",
      "E11-S12"
     ],
     "priority": "must",
     "size": "M",
     "estimate": {
      "tokens": 100000,
      "model": "sonnet",
      "why": "State wiring across existing components.",
      "effort": "medium"
     },
     "tags": [
      "ui",
      "test"
     ],
     "check": "`npx playwright test e2e/playback.spec.ts` passes",
     "status": "todo"
    },
    {
     "id": "E18-S06",
     "title": "Make the floor accessible and hold it to a performance budget",
     "type": "test",
     "user_story": "As a keyboard or screen-reader user, I want a non-visual equivalent of the floor, so that I get the same information without the animation.",
     "description": "Add a 'Floor as table' view (machine, status, current order, worker, queue length) that follows the same cursor, aria-live announcements for status changes throttled to at most one per second, and prefers-reduced-motion support (no tweening, jumps per event). Define a performance budget: frame time on the M1 factory and on the largest E19 instance, plus the floor bundle size, checked in CI.",
     "acceptance_criteria": [
      "With prefers-reduced-motion emulated, workers jump between stations with no interpolation",
      "The table view lists the same statuses as the visual floor at three sampled times (Playwright assertion)",
      "A screen reader announcement 'Weld down at 10:00' is emitted once when the breakdown starts in the what-if run",
      "CI fails if floor frame time exceeds the budget in kb/04 or the floor chunk grows beyond its size budget",
      "Axe-core reports no serious or critical violations on the Floor tab"
     ],
     "subtasks": [
      {
       "id": "E18-S06-T01",
       "title": "Table fallback",
       "detail": "Build the table view bound to the playback store."
      },
      {
       "id": "E18-S06-T02",
       "title": "Live announcements",
       "detail": "Add a throttled aria-live region for status changes."
      },
      {
       "id": "E18-S06-T03",
       "title": "Reduced motion",
       "detail": "Honour prefers-reduced-motion in the animation loop and in CSS."
      },
      {
       "id": "E18-S06-T04",
       "title": "Performance budget",
       "detail": "Write the frame-time and bundle-size budgets and a CI check that reads them."
      },
      {
       "id": "E18-S06-T05",
       "title": "A11y tests",
       "detail": "Add axe-core and reduced-motion Playwright tests."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E18-S05"
     ],
     "priority": "should",
     "size": "M",
     "estimate": {
      "tokens": 100000,
      "model": "sonnet",
      "why": "Accessibility and CI checks with known techniques.",
      "effort": "medium"
     },
     "tags": [
      "ui",
      "test",
      "perf"
     ],
     "check": "`npx playwright test e2e/floor-a11y.spec.ts` passes and the CI budget job is green",
     "status": "todo"
    },
    {
     "id": "E18-S07",
     "title": "Decide whether to build a 3D floor view",
     "type": "decision",
     "user_story": "As Leo, I want to decide if a 3D view is worth the cost, so that the showcase gets a 'wow' only if it does not weaken the rest.",
     "description": "A 3D view is what people associate with BMW's Omniverse factory, but the industry research says the value is in the data, simulation and decision layers; 3D is only the visual layer. This decision weighs time, bundle size and accessibility against showcase effect.",
     "acceptance_criteria": [
      "Options include not building 3D at all, with honest pros and cons",
      "Each option states bundle-size impact and the fallback when WebGL is unavailable",
      "Each option states how it reuses frameAt so 3D never shows a different state than the 2D view",
      "No 3D code is written before Leo chooses; the choice is recorded in kb/04"
     ],
     "subtasks": [
      {
       "id": "E18-S07-T01",
       "title": "Read the relevant decisions and reports",
       "detail": "Read kb/04, kb/01 and the cited report sections so the options respect accepted decisions (determinism, data-driven numbers)."
      },
      {
       "id": "E18-S07-T02",
       "title": "Check licences and weight",
       "detail": "Verify licences (MIT) and approximate gzip size of three, @react-three/fiber and drei for the chosen import set."
      },
      {
       "id": "E18-S07-T03",
       "title": "Present options and stop",
       "detail": "Write the 2-3 options with pros/cons and a recommendation in the session, then wait for Leo's choice without writing code."
      },
      {
       "id": "E18-S07-T04",
       "title": "Record the choice",
       "detail": "When Leo answers, add the D-entry with its Why and Revisit-if to kb/04-decisions.md and update kb/05-progress.md."
      }
     ],
     "decision": {
      "question": "Do we add a 3D view of the floor, and how?",
      "options": [
       {
        "label": "A) No 3D: polish the 2D view and invest the time elsewhere",
        "pros": "Zero risk and bundle cost; honest with the report's finding that 3D is only the visual layer",
        "cons": "Loses the instant visual hook that BMW-style twins create for non-technical viewers"
       },
       {
        "label": "B) react-three-fiber + drei low-poly view, lazy-loaded behind a toggle, built from primitives (no downloaded models)",
        "pros": "Real WebGL 3D with orbit camera, same frameAt data, no asset licences, 2D stays default and accessible",
        "cons": "Adds a few hundred kB lazily, needs WebGL fallback and its own tests; one or two sessions of work"
       },
       {
        "label": "C) Isometric 2.5D rendered in SVG from the same layout",
        "pros": "3D look with no new dependency and full SVG accessibility",
        "cons": "Not real 3D (no camera), depth sorting by hand, less impressive than B"
       }
      ],
      "recommendation": "B behind a toggle, because it gives the visual hook at a bounded cost while the 2D view remains the accessible default; choose A if M4 is late.",
      "blocks": [
       "E18-S08"
      ]
     },
     "resolves": [],
     "depends_on": [
      "E18-S04"
     ],
     "priority": "could",
     "size": "S",
     "estimate": {
      "tokens": 40000,
      "model": "opus",
      "why": "Scope and value judgement on a costly optional feature.",
      "effort": "high"
     },
     "tags": [
      "ui",
      "perf"
     ],
     "check": "Decision entry in kb/04-decisions.md",
     "status": "todo"
    },
    {
     "id": "E18-S08",
     "title": "Build the optional 3D floor view",
     "type": "feature",
     "user_story": "As a recruiter, I want to orbit around a 3D bike factory that runs the real schedule, so that the project feels like a real digital factory.",
     "description": "If option B (or C) of E18-S07 was chosen: a lazy-loaded Floor3D component with extruded machine footprints, low-poly workers, stacked WIP crates and status lights with labels (HTML overlays via drei), camera presets (overview, per machine), driven by frameAt and the shared playback store. Toggle '2D / 3D' persists per user; without WebGL it shows a notice and stays on 2D.",
     "acceptance_criteria": [
      "The 3D chunk is loaded only when the toggle is used (verified in the build report) and stays under the size budget in kb/04",
      "At the same t, 2D and 3D show the same machine statuses and worker positions (e2e assertion through exposed debug state)",
      "Status lights always have a text label overlay; down machines show a hatched or icon marker, not red only",
      "With WebGL disabled in the browser test, the toggle shows an explanation and the 2D view remains",
      "On the M1 factory the 3D frame time is measured in the e2e test and stays within the (software-rendering) budget recorded in kb/04"
     ],
     "subtasks": [
      {
       "id": "E18-S08-T01",
       "title": "Lazy toggle",
       "detail": "Add the 2D/3D toggle with React.lazy and a WebGL capability check."
      },
      {
       "id": "E18-S08-T02",
       "title": "Scene from layout",
       "detail": "Build machines, buffers and walkways from layout data using primitives only."
      },
      {
       "id": "E18-S08-T03",
       "title": "Bind to frames",
       "detail": "Animate workers, WIP crates and status lights from frameAt and the playback store."
      },
      {
       "id": "E18-S08-T04",
       "title": "Camera and labels",
       "detail": "Add orbit controls, camera presets and HTML label overlays."
      },
      {
       "id": "E18-S08-T05",
       "title": "Tests and budget",
       "detail": "Add the 2D/3D equivalence e2e test, WebGL-off test and bundle budget entry."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E18-S07",
      "E18-S05"
     ],
     "priority": "could",
     "size": "L",
     "estimate": {
      "tokens": 200000,
      "model": "sonnet",
      "why": "Library-driven 3D implementation on an existing data model.",
      "effort": "medium"
     },
     "tags": [
      "ui",
      "perf",
      "test"
     ],
     "check": "`npx playwright test e2e/floor3d.spec.ts` passes and the build report shows the 3D chunk lazy-loaded",
     "status": "todo"
    }
   ]
  },
  {
   "id": "E19",
   "phase": "M5",
   "title": "Scale & performance",
   "goal": "The same engine, policies and optimizers run bigger factories described as data (parallel machines, more models, setup times, shifts, worker calendars) on a versioned benchmark set, fast enough to be held to a CI performance budget, with a scaling study of GA vs rules vs CP-SAT.",
   "showcase_value": "It shows the design was not tuned to a toy: the same code scales, it is profiled and measured, and the results say honestly where each method wins.",
   "kb_refs": [
    "kb/01 'Make it bigger later'",
    "kb/02-factory-data.json",
    "reports/digital-twin-industry.md §5"
   ],
   "stories": [
    {
     "id": "E19-S01",
     "title": "Decide how the factory schema grows",
     "type": "decision",
     "user_story": "As Leo, I want to choose how parallel machines, setup times, shifts and calendars enter the factory data, so that bigger factories are possible without breaking the M1 factory or its tests.",
     "description": "The M1 schema assumes one machine per step, no setups and one 8-hour day. This decision picks the extension strategy and the exact semantics: is a 'station' a step with N machines, are setup times per model pair, are breaks paid idle time or blocked time, can an operation span a break.",
     "acceptance_criteria": [
      "Each option shows how the unchanged M1 kb/02 file is read and proves M1 golden runs stay identical",
      "Each option defines setup-time and break semantics precisely (e.g. operation pauses over a break or must fit before it)",
      "A recommendation is given and no schema code is written before Leo chooses",
      "The choice is recorded in kb/04 with Why and Revisit-if"
     ],
     "subtasks": [
      {
       "id": "E19-S01-T01",
       "title": "Read the relevant decisions and reports",
       "detail": "Read kb/04, kb/01 and the cited report sections so the options respect accepted decisions (determinism, data-driven numbers)."
      },
      {
       "id": "E19-S01-T02",
       "title": "Collect the new concepts",
       "detail": "List parallel machines, more models, sequence-dependent setups, shifts, breaks and worker calendars with one bike-factory example each (e.g. 2 Paint booths, colour change setup)."
      },
      {
       "id": "E19-S01-T03",
       "title": "Present options and stop",
       "detail": "Write the 2-3 options with pros/cons and a recommendation in the session, then wait for Leo's choice without writing code."
      },
      {
       "id": "E19-S01-T04",
       "title": "Record the choice",
       "detail": "When Leo answers, add the D-entry with its Why and Revisit-if to kb/04-decisions.md and update kb/05-progress.md."
      }
     ],
     "decision": {
      "question": "How does the factory schema support parallel machines, setup times, shifts and worker calendars?",
      "options": [
       {
        "label": "A) Extend schema v1 with optional fields whose defaults reproduce M1 (machines list may hold several per step, setup matrix optional, shifts default to one 08:00-16:00 shift)",
        "pros": "One schema, old files load unchanged, smallest code change",
        "cons": "Optional fields multiply branches in the engine; implicit defaults can hide mistakes"
       },
       {
        "label": "B) Schema v2 with explicit stations, calendars and setups, plus an automatic v1 -> v2 migration on load",
        "pros": "Clear, explicit model; one code path in the engine; versioned like real APS data",
        "cons": "Migration code and tests; every fixture and doc example needs a v2 form"
       },
       {
        "label": "C) Keep v1 for M1 and add a separate 'large factory' schema handled by a second loader",
        "pros": "Zero risk to M1",
        "cons": "Two models of the world; policies and optimizers must handle both; duplicate logic"
       }
      ],
      "recommendation": "B, because a single explicit model keeps the engine simple, the v1 -> v2 migration makes the M1 file and golden tests a regression check for free, and versioned data is the professional pattern.",
      "blocks": [
       "E19-S02",
       "E19-S03"
      ]
     },
     "resolves": [],
     "depends_on": [
      "E01-S03",
      "E03-S04"
     ],
     "priority": "must",
     "size": "S",
     "estimate": {
      "tokens": 40000,
      "model": "opus",
      "why": "Schema evolution affects every module; needs careful compatibility reasoning.",
      "effort": "high"
     },
     "tags": [
      "data",
      "sim"
     ],
     "check": "Decision entry in kb/04-decisions.md",
     "status": "todo"
    },
    {
     "id": "E19-S02",
     "title": "Support parallel machines per step and more bike models",
     "type": "feature",
     "user_story": "As a planner, I want two Paint booths and a third bike model like 'Cargo', so that I can model a realistic small plant and test whether a second booth fixes the bottleneck.",
     "description": "Implement the chosen schema change for stations with several identical or non-identical machines and any number of models. The engine picks a free machine at a station via the policy (machine choice rule documented, e.g. earliest free then lowest id for determinism). Policies and GA features work unchanged because they score operations, not machines.",
     "acceptance_criteria": [
      "All M1 golden-run and invariant tests pass unchanged on the migrated M1 data",
      "With 2 Paint machines, a test shows two Paint operations running at the same time and a worker still never on two machines",
      "A factory with 3 models (City, Kids, Cargo) loads, runs with every baseline and the GA, and KPIs are reported per model",
      "Machine choice at a multi-machine station is deterministic for the same seed and documented",
      "Engine throughput on the M1 factory does not regress by more than 5% (measured with the bench harness if present, else timed test)"
     ],
     "subtasks": [
      {
       "id": "E19-S02-T01",
       "title": "Schema and migration",
       "detail": "Implement the station/machine change and the v1 migration (or optional fields) with validation."
      },
      {
       "id": "E19-S02-T02",
       "title": "Engine dispatch at stations",
       "detail": "Let the event engine handle several machines per station with a deterministic machine-choice rule."
      },
      {
       "id": "E19-S02-T03",
       "title": "Policies and features",
       "detail": "Check every policy and GA feature uses operation-level data and fix any that assumed one machine per step."
      },
      {
       "id": "E19-S02-T04",
       "title": "Per-model KPIs",
       "detail": "Add per-model breakdowns to the KPI report."
      },
      {
       "id": "E19-S02-T05",
       "title": "Tests",
       "detail": "Add parallel-machine invariants and a 3-model integration test, and rerun M1 golden runs."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E19-S01"
     ],
     "priority": "must",
     "size": "L",
     "estimate": {
      "tokens": 200000,
      "model": "opus",
      "why": "Change to the engine core where determinism and invariants must hold.",
      "effort": "high"
     },
     "tags": [
      "sim",
      "data",
      "test"
     ],
     "check": "`pytest` full suite passes, including unchanged M1 golden runs and new tests/test_parallel_machines.py",
     "status": "todo"
    },
    {
     "id": "E19-S03",
     "title": "Add setup times, shifts, breaks and worker calendars",
     "type": "feature",
     "user_story": "As a planner, I want colour-change setups at Paint, lunch breaks and part-time workers, so that schedules reflect what really limits a small plant.",
     "description": "Implement sequence-dependent setup times (e.g. Paint setup when the model or colour changes) as a matrix in data, shifts and breaks as calendars per factory, and worker calendars (Chloé works 08:00-12:00). The engine applies the break semantics decided in E19-S01. Add a 'setup time' feature option for policies so the GA can learn to batch similar models, without changing the default 3-weight GA.",
     "acceptance_criteria": [
      "A test where City then Kids on Paint inserts exactly the configured setup minutes and a setup event appears in the log and on the Gantt",
      "No operation runs during a break or outside a worker's calendar (invariant checked over 100 seeded days)",
      "With all new fields absent, results are byte-identical to the M1 golden runs",
      "Utilisation and OEE count setup and breaks as defined in the docs (planned vs unplanned downtime)",
      "The 3-weight GA still runs; an optional 4th 'same setup' feature is behind a config flag and documented"
     ],
     "subtasks": [
      {
       "id": "E19-S03-T01",
       "title": "Setup matrix",
       "detail": "Add a per-station setup matrix by model (or attribute) and apply it in the engine with a Setup event."
      },
      {
       "id": "E19-S03-T02",
       "title": "Calendars",
       "detail": "Add factory shifts/breaks and worker calendars, honouring the chosen break semantics."
      },
      {
       "id": "E19-S03-T03",
       "title": "KPI definitions",
       "detail": "Update utilisation and OEE to separate setup, planned breaks and unplanned downtime."
      },
      {
       "id": "E19-S03-T04",
       "title": "Optional setup feature",
       "detail": "Add a normalised 'avoids setup' feature behind a flag for GA and GP policies."
      },
      {
       "id": "E19-S03-T05",
       "title": "Invariant tests",
       "detail": "Add property-based tests for breaks, calendars and setups."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E19-S02",
      "E03-S02"
     ],
     "priority": "should",
     "size": "L",
     "estimate": {
      "tokens": 200000,
      "model": "opus",
      "why": "Time-calendar logic in the engine is a classic source of off-by-one bugs.",
      "effort": "high"
     },
     "tags": [
      "sim",
      "data",
      "test"
     ],
     "check": "`pytest tests/test_calendars.py tests/test_setups.py` passes and M1 golden runs are unchanged",
     "status": "todo"
    },
    {
     "id": "E19-S04",
     "title": "Create the benchmark instance set and bench harness",
     "type": "feature",
     "user_story": "As an engineer, I want named, versioned benchmark factories and a command that times every method on them, so that performance and quality claims are reproducible.",
     "description": "Generate a benchmark set from seeds (suggested benchmarks/): tiny (M1), small (2 Paint booths, 3 models, 15 orders), medium (8 machines, 6 workers, 40 orders, setups), large (20 machines, 15 workers, 6 models, 200 orders over a week with shifts). Each instance has a manifest with checksum and generator seed. `bench run` reports evaluations/second for the engine, wall time per GA generation, and profile output (cProfile + flamegraph via py-spy if installed) to results/bench.tsv.",
     "acceptance_criteria": [
      "`bench list` shows the 4 instances with size stats; regenerating from seeds reproduces the checksums",
      "Each instance passes the day-generator feasibility check (tight but not impossible, from E05) and the large one is documented with its load ratio",
      "`bench run --instance medium` writes a row to results/bench.tsv with commit, instance, evals/s, p50/p95 sim time",
      "A profile of the engine on 'large' is saved and the top 5 hot functions are written in the step log",
      "Benchmark runs are excluded from the default test run (pytest marker)"
     ],
     "subtasks": [
      {
       "id": "E19-S04-T01",
       "title": "Instance generator",
       "detail": "Write a seeded generator for the 4 sizes using the E05 day generator and the extended schema."
      },
      {
       "id": "E19-S04-T02",
       "title": "Manifests and checksums",
       "detail": "Store instances with a manifest holding seed, checksum and size stats."
      },
      {
       "id": "E19-S04-T03",
       "title": "Bench harness",
       "detail": "Implement `bench run` timing engine evals, GA generations and baseline runs with warm-up and repeats."
      },
      {
       "id": "E19-S04-T04",
       "title": "Profiling",
       "detail": "Add a --profile flag that writes cProfile stats and an optional py-spy flamegraph."
      },
      {
       "id": "E19-S04-T05",
       "title": "Results file",
       "detail": "Append results to results/bench.tsv through the run registry."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E19-S03",
      "E05-S04"
     ],
     "priority": "must",
     "size": "M",
     "estimate": {
      "tokens": 100000,
      "model": "sonnet",
      "why": "Generator and harness code with clear requirements.",
      "effort": "medium"
     },
     "tags": [
      "perf",
      "data",
      "test"
     ],
     "check": "`bench run --instance medium` prints evals/s and writes results/bench.tsv; profile top-5 pasted in the log",
     "status": "todo"
    },
    {
     "id": "E19-S05",
     "title": "Decide how to make evaluation faster",
     "type": "decision",
     "user_story": "As Leo, I want to choose the speed-up strategy from the profile, so that GA and experiment runs on large instances take minutes, not hours, without losing determinism.",
     "description": "Using the E19-S04 profile, compare process-level parallelism, JIT compilation of the inner loop, and a compiled core. The criterion is the speed-up on 'large', code complexity for a solo student, CI friendliness and bit-identical results.",
     "acceptance_criteria": [
      "Options quote the measured hot spots and expected speed-up for each, with the source of the estimate",
      "Each option explains how bit-identical results with the reference engine are guaranteed and tested",
      "A recommendation is given and no optimisation code is written before Leo chooses",
      "The choice is recorded in kb/04 with Why and Revisit-if"
     ],
     "subtasks": [
      {
       "id": "E19-S05-T01",
       "title": "Read the relevant decisions and reports",
       "detail": "Read kb/04, kb/01 and the cited report sections so the options respect accepted decisions (determinism, data-driven numbers). D-005 and Q17 cover the Rust option."
      },
      {
       "id": "E19-S05-T02",
       "title": "Read the profile",
       "detail": "Summarise the top hot functions and the share of time in the event loop, policy scoring and KPI computation."
      },
      {
       "id": "E19-S05-T03",
       "title": "Quick spike",
       "detail": "Time a 20-line numba or multiprocessing spike on one function to ground the estimate, then discard it."
      },
      {
       "id": "E19-S05-T04",
       "title": "Present options and stop",
       "detail": "Write the 2-3 options with pros/cons and a recommendation in the session, then wait for Leo's choice without writing code."
      },
      {
       "id": "E19-S05-T05",
       "title": "Record the choice",
       "detail": "When Leo answers, add the D-entry with its Why and Revisit-if to kb/04-decisions.md and update kb/05-progress.md."
      }
     ],
     "decision": {
      "question": "How do we speed up evaluation of many policies on many days?",
      "options": [
       {
        "label": "A) Process parallelism: evaluate (individual, day) pairs in a multiprocessing / joblib pool with per-task seeds",
        "pros": "No change to engine code, near-linear speed-up with cores, deterministic if results are ordered by task id",
        "cons": "Gains capped by CPU count (2-4 on free CI), pickling overhead for small tasks"
       },
       {
        "label": "B) numba-jit the inner event loop and policy scoring on array-based state",
        "pros": "Large single-core speed-up (often 10x or more on loops), stays in Python repo",
        "cons": "Requires rewriting hot paths into numba-friendly arrays; two engine paths to keep identical; compile time in CI"
       },
       {
        "label": "C) Rust core via PyO3/maturin for the engine loop",
        "pros": "Highest speed and a strong portfolio signal; the same core can compile to WebAssembly so the demo runs in the browser with no backend (D-005); PyO3 per-call overhead is tens of ns, so one call per simulated day keeps the boundary cheap",
        "cons": "Second language and toolchain, wheels for CI, much more code; the Python engine stays the oracle and an equivalence test must keep them identical; only cheap if the engine stayed pure (Q17)"
       }
      ],
      "recommendation": "A first, then B only for the measured hottest function if the budget is still missed, because A is low risk and keeps one engine. C is worth it only if the profile shows the engine loop dominates or the web demo must run in the browser without a backend (D-005 Revisit if).",
      "blocks": [
       "E19-S06"
      ]
     },
     "resolves": [],
     "depends_on": [
      "E19-S04",
      "E06-S06"
     ],
     "priority": "must",
     "size": "S",
     "estimate": {
      "tokens": 40000,
      "model": "opus",
      "why": "Performance architecture choice informed by measurements.",
      "effort": "high"
     },
     "tags": [
      "perf",
      "sim"
     ],
     "check": "Decision entry in kb/04-decisions.md",
     "status": "todo"
    },
    {
     "id": "E19-S06",
     "title": "Implement the chosen speed-up with identical results",
     "type": "feature",
     "user_story": "As a user of the optimizer, I want GA runs on the medium instance to finish quickly, so that I can iterate on the scaling study and in the UI.",
     "description": "Implement the option chosen in E19-S05. Keep the reference engine as the oracle: an equivalence test compares event logs and KPIs of the fast path with the reference on all benchmark instances and 50 seeds. Expose a --workers flag and make the API job runner use it.",
     "acceptance_criteria": [
      "Equivalence test: fast path and reference give identical event logs and scores on all 4 instances x 50 seeds",
      "GA run results (best weights per generation) are identical with --workers 1 and --workers 4",
      "`bench run --instance large` shows the speed-up vs the E19-S04 baseline row, pasted in the log",
      "Default settings still work on a 2-core GitHub Actions runner within the existing CI timeout"
     ],
     "subtasks": [
      {
       "id": "E19-S06-T01",
       "title": "Implement the speed-up",
       "detail": "Build the chosen approach behind a clear interface, leaving the reference engine intact."
      },
      {
       "id": "E19-S06-T02",
       "title": "Ordered, seeded tasks",
       "detail": "Make parallel or compiled evaluation order-independent by keying seeds and results by task id."
      },
      {
       "id": "E19-S06-T03",
       "title": "Equivalence suite",
       "detail": "Add the reference-vs-fast equivalence test over instances and seeds."
      },
      {
       "id": "E19-S06-T04",
       "title": "Wire into GA and API",
       "detail": "Add --workers to CLI commands and the API job runner config."
      },
      {
       "id": "E19-S06-T05",
       "title": "Measure",
       "detail": "Run the bench harness and record before/after in results/bench.tsv."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E19-S05"
     ],
     "priority": "must",
     "size": "L",
     "estimate": {
      "tokens": 200000,
      "model": "opus",
      "why": "Performance work where correctness of determinism is subtle.",
      "effort": "high"
     },
     "tags": [
      "perf",
      "sim",
      "ml",
      "test"
     ],
     "check": "`pytest tests/test_fast_equivalence.py` passes and the before/after bench rows are pasted in the log",
     "status": "todo"
    },
    {
     "id": "E19-S07",
     "title": "Check a performance budget in CI",
     "type": "chore",
     "user_story": "As a maintainer, I want CI to fail when the engine gets much slower, so that performance stays a tested property like correctness.",
     "description": "Add a CI job that runs a short benchmark (small and medium instances, fixed repeats) and compares evals/second with a committed baseline in benchmarks/budget.json, using a relative threshold to absorb runner noise. Publish the latest numbers as a badge or a job summary table, and document how to update the baseline intentionally.",
     "acceptance_criteria": [
      "The job fails when an artificial 30% slowdown is injected in a test branch and passes on main",
      "Threshold and baseline live in benchmarks/budget.json, not in the workflow file",
      "The job summary shows a table of instance, baseline, current and delta",
      "docs explain how and when to update the baseline (a commit with the reason)"
     ],
     "subtasks": [
      {
       "id": "E19-S07-T01",
       "title": "Short bench profile",
       "detail": "Add a `bench ci` preset with fixed repeats tuned to run under 3 minutes."
      },
      {
       "id": "E19-S07-T02",
       "title": "Budget comparison",
       "detail": "Write a script that compares results to budget.json and exits non-zero on regression."
      },
      {
       "id": "E19-S07-T03",
       "title": "Workflow job",
       "detail": "Add the GitHub Actions job with a job summary table."
      },
      {
       "id": "E19-S07-T04",
       "title": "Validate the gate",
       "detail": "Prove the gate fails on a deliberate slowdown in a throwaway branch."
      },
      {
       "id": "E19-S07-T05",
       "title": "Document",
       "detail": "Document the budget and update procedure in CONTRIBUTING or the docs site."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E19-S06",
      "E00-S08"
     ],
     "priority": "should",
     "size": "M",
     "estimate": {
      "tokens": 100000,
      "model": "sonnet",
      "why": "CI scripting with a simple comparison.",
      "effort": "medium"
     },
     "tags": [
      "perf",
      "infra",
      "test"
     ],
     "check": "CI performance job green on main and red on the deliberate-slowdown branch (both run links in the log)",
     "status": "todo"
    },
    {
     "id": "E19-S08",
     "title": "Run the scaling study: GA vs rules vs CP-SAT by factory size",
     "type": "research",
     "user_story": "As a reader of the results, I want to see how the gap between the GA, simple rules and the exact optimum changes as the factory grows, so that I know where learning a dispatch rule actually pays off.",
     "description": "On every benchmark instance, evaluate FIFO, EDD, SPT, ATC, the GA (retrained per instance with the same budget), RL if available, and CP-SAT with a deterministic work limit (proven optimum on small instances, best bound and gap on larger ones). Use held-out seeded days and paired statistics. Produce plots (on-time rate and optimality gap vs size, compute time vs size) and a markdown report that the docs site can include.",
     "acceptance_criteria": [
      "results/runs.tsv gains rows for every method x instance x seed, written by code",
      "The report shows mean on-time rate with 95% CIs per method and instance and the CP-SAT gap where it is proven or bounded",
      "The report states compute budget per method and flags where CP-SAT hit its limit",
      "Conclusions are stated honestly, including any instance where a simple rule ties or beats the GA",
      "`make scaling-study` regenerates the report and plots from scratch with the same numbers"
     ],
     "subtasks": [
      {
       "id": "E19-S08-T01",
       "title": "Experiment config",
       "detail": "Write one experiment config listing methods, instances, seeds and budgets."
      },
      {
       "id": "E19-S08-T02",
       "title": "Run the study",
       "detail": "Run all arms through the E05 harness with the fast evaluator."
      },
      {
       "id": "E19-S08-T03",
       "title": "CP-SAT bounds",
       "detail": "Collect optimum or best bound and gap with a deterministic work limit."
      },
      {
       "id": "E19-S08-T04",
       "title": "Statistics and plots",
       "detail": "Compute paired CIs with E07 helpers and plot metric vs size."
      },
      {
       "id": "E19-S08-T05",
       "title": "Write the report",
       "detail": "Generate reports/scaling-study.md with tables, plots and honest conclusions."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E19-S06",
      "E12-S03",
      "E07-S03"
     ],
     "priority": "should",
     "size": "L",
     "estimate": {
      "tokens": 200000,
      "model": "opus",
      "why": "Experimental design and honest statistical interpretation.",
      "effort": "high"
     },
     "tags": [
      "ml",
      "perf",
      "docs"
     ],
     "check": "`make scaling-study` regenerates reports/scaling-study.md and its plots; key table pasted in the log",
     "status": "todo"
    }
   ]
  },
  {
   "id": "E20",
   "phase": "M5",
   "title": "Packaging, deploy & ops",
   "goal": "The whole system starts with one `docker compose up`, is configured without secrets in the repo, logs and reports health like a service, releases itself from conventional commits, is scanned for vulnerabilities, and has a free public demo with a scheduled smoke test.",
   "showcase_value": "It shows production habits (containers, health checks, structured logs, supply-chain security, automated releases) that separate a real project from a notebook.",
   "kb_refs": [
    "reports/ui-and-showcase.md §4"
   ],
   "stories": [
    {
     "id": "E20-S01",
     "title": "Containerise the app with a one-command compose stack",
     "type": "feature",
     "user_story": "As a visitor, I want to run the whole factory app with one command, so that I can try it without installing Python or Node.",
     "description": "Add a multi-stage Dockerfile for the backend (uv-based, non-root user, slim base) and one for the frontend build (static files served by a small web server or by the API), plus compose.yaml with api, web and, if E17 chose MQTT, a mosquitto broker. Seed the demo data at start-up. `docker compose up` gives the app on http://localhost:8080 with the M1 factory and precomputed demo runs.",
     "acceptance_criteria": [
      "`docker compose up --wait` on a clean machine reaches healthy state and serves the UI at localhost:8080",
      "Containers run as non-root and images are tagged with the git version",
      "Image sizes are recorded in the log and the backend image is under a size target written in kb/04",
      "A CI job builds the images and runs a smoke request against the composed stack",
      "README quick start shows the single command"
     ],
     "subtasks": [
      {
       "id": "E20-S01-T01",
       "title": "Backend Dockerfile",
       "detail": "Write a multi-stage uv build with a non-root user and a healthcheck."
      },
      {
       "id": "E20-S01-T02",
       "title": "Frontend image",
       "detail": "Build the UI and serve it statically, proxying /api and /ws to the backend."
      },
      {
       "id": "E20-S01-T03",
       "title": "Compose file",
       "detail": "Write compose.yaml with services, healthchecks, depends_on conditions and optional broker profile."
      },
      {
       "id": "E20-S01-T04",
       "title": "Demo seed on start",
       "detail": "Load demo factory, days and precomputed runs at first start if the store is empty."
      },
      {
       "id": "E20-S01-T05",
       "title": "CI build and smoke",
       "detail": "Add a workflow job that builds, starts the stack and curls the health and UI endpoints."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E10-S03",
      "E11-S03"
     ],
     "priority": "must",
     "size": "M",
     "estimate": {
      "tokens": 100000,
      "model": "sonnet",
      "why": "Standard container work with known patterns.",
      "effort": "medium"
     },
     "tags": [
      "ops",
      "infra"
     ],
     "check": "`docker compose up --wait && curl -f localhost:8080/api/health` succeeds locally and in CI",
     "status": "todo"
    },
    {
     "id": "E20-S02",
     "title": "Clean up configuration and secrets",
     "type": "chore",
     "user_story": "As a maintainer, I want all settings in typed config with no secrets in git, so that the app is safe to publish and easy to configure.",
     "description": "Centralise settings (suggested pydantic-settings) with env-prefixed variables and documented defaults; add .env.example; make sure no tokens, keys or personal data are committed; add a secret scanner (gitleaks) to pre-commit and CI. Factory numbers remain in data files, not in settings.",
     "acceptance_criteria": [
      "Every runtime setting is listed with type, default and description in one settings module and in the docs",
      ".env is git-ignored and .env.example contains only placeholders",
      "gitleaks runs in pre-commit and CI and passes on the full git history",
      "The app starts with zero environment variables set using safe defaults"
     ],
     "subtasks": [
      {
       "id": "E20-S02-T01",
       "title": "Inventory settings",
       "detail": "Grep for os.environ and constants that are really configuration and move them to the settings module."
      },
      {
       "id": "E20-S02-T02",
       "title": "Settings module",
       "detail": "Implement typed settings with validation and an auto-generated settings table for docs."
      },
      {
       "id": "E20-S02-T03",
       "title": "Env example",
       "detail": "Write .env.example and update .gitignore."
      },
      {
       "id": "E20-S02-T04",
       "title": "Secret scanning",
       "detail": "Add gitleaks to pre-commit and a CI job, scanning the full history once."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E20-S01"
     ],
     "priority": "must",
     "size": "S",
     "estimate": {
      "tokens": 40000,
      "model": "haiku",
      "why": "Mechanical configuration and tooling changes.",
      "effort": "low"
     },
     "tags": [
      "ops",
      "infra"
     ],
     "check": "`gitleaks detect` reports no leaks and the app starts with an empty environment",
     "status": "todo"
    },
    {
     "id": "E20-S03",
     "title": "Add structured logging, health and version endpoints",
     "type": "feature",
     "user_story": "As an operator, I want JSON logs with run ids and health endpoints, so that I can tell if the demo is alive and trace a slow optimizer job.",
     "description": "Configure structured logging (suggested structlog) emitting JSON in containers and pretty logs locally, with request id, run_id, seed and factory hash bound in context. Add /health (liveness), /ready (store and broker reachable) and /version (semver, git commit, build time). Log GA generations and replans at info level with timings.",
     "acceptance_criteria": [
      "Every API request log line has a request id, path, status and duration in JSON",
      "An optimizer job's log lines all carry the same run_id and seed",
      "/ready returns 503 when the store or broker is unavailable and 200 otherwise (tested)",
      "/version returns the same version as the package and the image tag",
      "No log line contains secrets or full request bodies (test with a fake token)"
     ],
     "subtasks": [
      {
       "id": "E20-S03-T01",
       "title": "Logging setup",
       "detail": "Configure structlog with JSON and console renderers chosen by settings."
      },
      {
       "id": "E20-S03-T02",
       "title": "Context binding",
       "detail": "Bind request id, run_id and seed in middleware and job runner."
      },
      {
       "id": "E20-S03-T03",
       "title": "Health endpoints",
       "detail": "Implement /health, /ready and /version with dependency checks."
      },
      {
       "id": "E20-S03-T04",
       "title": "Redaction",
       "detail": "Add a processor that redacts known secret fields and test it."
      },
      {
       "id": "E20-S03-T05",
       "title": "Compose healthchecks",
       "detail": "Point compose healthchecks to /ready."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E20-S01",
      "E10-S05"
     ],
     "priority": "should",
     "size": "M",
     "estimate": {
      "tokens": 100000,
      "model": "sonnet",
      "why": "Routine service hardening.",
      "effort": "medium"
     },
     "tags": [
      "ops",
      "api",
      "test"
     ],
     "check": "`pytest tests/api/test_health.py tests/test_logging.py` passes",
     "status": "todo"
    },
    {
     "id": "E20-S04",
     "title": "Decide the release and versioning tooling",
     "type": "decision",
     "user_story": "As Leo, I want to pick how versions, changelogs and GitHub Releases are produced, so that releases are automatic and consistent with the step tags.",
     "description": "The repo already tags steps (step-N). Releases should follow semver (v0.x during M1-M4, v1.0.0 at the end of M5) with a changelog from conventional commits. Commits follow D-013: `<type>: <summary> [DBF-N]`.",
     "acceptance_criteria": [
      "Options state how they coexist with step-N tags and the commit format of D-013",
      "Each option states how commit messages are enforced (commitlint, commitizen hook) and the cost for a solo developer",
      "A recommendation is given and no release tooling is installed before Leo chooses",
      "The choice is recorded in kb/04 and CLAUDE.md's Git rule is updated only if Leo agrees"
     ],
     "subtasks": [
      {
       "id": "E20-S04-T01",
       "title": "Read the relevant decisions and reports",
       "detail": "Read kb/04, kb/01 and the cited report sections so the options respect accepted decisions (determinism, data-driven numbers)."
      },
      {
       "id": "E20-S04-T02",
       "title": "Draft commit format",
       "detail": "Propose a combined format such as 'feat(engine): step 2 event loop' and show it on three example commits."
      },
      {
       "id": "E20-S04-T03",
       "title": "Present options and stop",
       "detail": "Write the 2-3 options with pros/cons and a recommendation in the session, then wait for Leo's choice without writing code."
      },
      {
       "id": "E20-S04-T04",
       "title": "Record the choice",
       "detail": "When Leo answers, add the D-entry with its Why and Revisit-if to kb/04-decisions.md and update kb/05-progress.md."
      }
     ],
     "decision": {
      "question": "Which tool produces versions, changelogs and GitHub Releases?",
      "options": [
       {
        "label": "A) release-please (GitHub Action) with conventional commits",
        "pros": "Fully automated release PRs, changelog and tags; widely used; free",
        "cons": "Opinionated flow (release PR per change set); config for a Python + TS monorepo needs care"
       },
       {
        "label": "B) git-cliff for the changelog plus a manual `make release VERSION=x.y.z` that tags and creates the release",
        "pros": "Simple, transparent, works with any commit style including ours",
        "cons": "Manual step each release; version bump is a human action"
       },
       {
        "label": "C) python-semantic-release (or commitizen bump) driven by commit types",
        "pros": "Python-native, bumps pyproject version and tags automatically",
        "cons": "Less natural for the TypeScript frontend package; strict commit parsing"
       }
      ],
      "recommendation": "A, because a release PR with an auto-generated changelog shows professional hygiene with no manual steps, and step-N tags can stay as lightweight tags alongside semver releases.",
      "blocks": [
       "E20-S05"
      ]
     },
     "resolves": [],
     "depends_on": [
      "E00-S08"
     ],
     "priority": "should",
     "size": "S",
     "estimate": {
      "tokens": 40000,
      "model": "opus",
      "why": "Process decision that touches CLAUDE.md rules and must be weighed carefully.",
      "effort": "high"
     },
     "tags": [
      "ops",
      "infra"
     ],
     "check": "Decision entry in kb/04-decisions.md",
     "status": "todo"
    },
    {
     "id": "E20-S05",
     "title": "Automate releases, changelog and commit conventions",
     "type": "chore",
     "user_story": "As a visitor, I want clean versioned releases with notes, so that I can see the project's history and download a known-good version.",
     "description": "Implement the tooling chosen in E20-S04: commit message enforcement (hook and CI check), changelog generation, semver tags, GitHub Releases with notes, and attached artifacts (wheel, docker image pushed to GHCR, precomputed demo data). Backfill the changelog for the tags that exist.",
     "acceptance_criteria": [
      "A commit with a non-conforming message is rejected by the hook and by the CI check",
      "Merging a release PR (or running the release command) creates a tag, a GitHub Release with notes and a GHCR image tagged with the version",
      "CHANGELOG.md is generated and covers existing step tags and v0.1",
      "The package version, image tag and /version endpoint agree after a release (checked in CI)"
     ],
     "subtasks": [
      {
       "id": "E20-S05-T01",
       "title": "Commit enforcement",
       "detail": "Add the commit-msg hook and a CI job checking PR commit messages."
      },
      {
       "id": "E20-S05-T02",
       "title": "Release workflow",
       "detail": "Configure the chosen release tool for the Python and TS packages."
      },
      {
       "id": "E20-S05-T03",
       "title": "Artifacts",
       "detail": "Build and attach the wheel, push the image to GHCR and upload demo data on release."
      },
      {
       "id": "E20-S05-T04",
       "title": "Backfill changelog",
       "detail": "Generate CHANGELOG.md for past tags and fix messages that do not parse by grouping them."
      },
      {
       "id": "E20-S05-T05",
       "title": "Version consistency check",
       "detail": "Add a CI step that compares pyproject, package.json, image label and /version."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E20-S04",
      "E20-S01"
     ],
     "priority": "should",
     "size": "M",
     "estimate": {
      "tokens": 100000,
      "model": "sonnet",
      "why": "Configuration of release tools with a few scripts.",
      "effort": "medium"
     },
     "tags": [
      "ops",
      "infra"
     ],
     "check": "A test release (e.g. v0.9.0-rc.1) exists on GitHub with notes, wheel and GHCR image",
     "status": "todo"
    },
    {
     "id": "E20-S06",
     "title": "Scan dependencies and code for security issues",
     "type": "chore",
     "user_story": "As a maintainer, I want free automated security scanning, so that the public repo does not ship known-vulnerable dependencies.",
     "description": "Enable Dependabot (pip/uv, npm, GitHub Actions, Docker) with grouped weekly updates, pip-audit and npm audit in CI, CodeQL for Python and JavaScript/TypeScript, an image scan (e.g. Trivy) on the built images, and an SBOM (CycloneDX or SPDX) attached to releases. Add SECURITY.md with a reporting address placeholder that Leo fills in.",
     "acceptance_criteria": [
      "Dependabot config covers all four ecosystems and opens grouped PRs",
      "pip-audit and npm audit run in CI and fail on high-severity issues with a documented ignore list",
      "CodeQL runs on push and PR for both languages with no open high alerts",
      "The release workflow attaches an SBOM file",
      "SECURITY.md exists and is linked from the README"
     ],
     "subtasks": [
      {
       "id": "E20-S06-T01",
       "title": "Dependabot",
       "detail": "Write .github/dependabot.yml with groups and schedules."
      },
      {
       "id": "E20-S06-T02",
       "title": "Audit jobs",
       "detail": "Add pip-audit and npm audit jobs with an ignore file that requires a reason per entry."
      },
      {
       "id": "E20-S06-T03",
       "title": "CodeQL",
       "detail": "Add the CodeQL workflow for Python and JS/TS."
      },
      {
       "id": "E20-S06-T04",
       "title": "Image scan and SBOM",
       "detail": "Scan built images and generate an SBOM attached to releases."
      },
      {
       "id": "E20-S06-T05",
       "title": "SECURITY.md",
       "detail": "Write the security policy and supported versions table."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E20-S01",
      "E00-S05"
     ],
     "priority": "should",
     "size": "S",
     "estimate": {
      "tokens": 40000,
      "model": "haiku",
      "why": "Standard config files from well-known templates.",
      "effort": "low"
     },
     "tags": [
      "ops",
      "infra",
      "test"
     ],
     "check": "All security workflows green on main; Dependabot PR list visible in the repo",
     "status": "todo"
    },
    {
     "id": "E20-S07",
     "title": "Decide where the public live demo is hosted",
     "type": "decision",
     "user_story": "As Leo, I want to choose a free hosting path for the demo, so that recruiters can click a link without me paying or the demo silently dying.",
     "description": "Free tiers changed in 2025-2026 (the UI report notes Render sleeps after ~15 min idle, Fly.io no longer has a free allowance for new orgs, Hugging Face Spaces Docker tiers reportedly paid). This story re-checks current provider pages and compares a static demo with precomputed data, a free-tier backend, and an in-browser Python (Pyodide) demo.",
     "acceptance_criteria": [
      "Each provider claim is re-checked on its official pricing or docs page with the date and URL in the decision",
      "Each option states what works in the demo (precomputed runs, live GA, live twin) and what does not",
      "Each option states cold-start time and the cost risk (card required or not)",
      "No deploy is configured before Leo chooses; the choice is recorded in kb/04"
     ],
     "subtasks": [
      {
       "id": "E20-S07-T01",
       "title": "Read the relevant decisions and reports",
       "detail": "Read kb/04, kb/01 and the cited report sections so the options respect accepted decisions (determinism, data-driven numbers)."
      },
      {
       "id": "E20-S07-T02",
       "title": "Re-check free tiers",
       "detail": "Visit the pricing pages of GitHub Pages, Render, Hugging Face Spaces, Fly.io, Koyeb or Railway and note today's free limits."
      },
      {
       "id": "E20-S07-T03",
       "title": "Test Pyodide feasibility",
       "detail": "Check whether the engine's dependencies load in Pyodide and how long one simulated day takes in the browser."
      },
      {
       "id": "E20-S07-T04",
       "title": "Present options and stop",
       "detail": "Write the 2-3 options with pros/cons and a recommendation in the session, then wait for Leo's choice without writing code."
      },
      {
       "id": "E20-S07-T05",
       "title": "Record the choice",
       "detail": "When Leo answers, add the D-entry with its Why and Revisit-if to kb/04-decisions.md and update kb/05-progress.md."
      }
     ],
     "decision": {
      "question": "Where and how is the public demo hosted for free?",
      "options": [
       {
        "label": "A) Static UI on GitHub Pages with precomputed runs, replays and scenario results as JSON, plus 'run it locally' Docker for live features",
        "pros": "Free, never sleeps, fast, no backend to keep alive, already used for docs",
        "cons": "No live GA or live twin online; every interactive result must be precomputed"
       },
       {
        "label": "B) Free-tier container host for the API plus static UI on Pages",
        "pros": "Real live optimizer and live twin online",
        "cons": "Cold starts, sleep, quotas and tier changes; may need a card; demo can break without notice"
       },
       {
        "label": "C) Static UI with the engine running in the browser via Pyodide (WebAssembly)",
        "pros": "Live simulations and small GA runs with no server, free on Pages, impressive",
        "cons": "Heavy first load, numeric libraries may not be available, two runtime targets to test"
       }
      ],
      "recommendation": "A, with C as a stretch for single-day simulations, because it is free and reliable for recruiters and the full live twin is one `docker compose up` away; re-check if a reliable free container tier appears.",
      "blocks": [
       "E20-S08"
      ]
     },
     "resolves": [],
     "depends_on": [
      "E20-S01"
     ],
     "priority": "must",
     "size": "S",
     "estimate": {
      "tokens": 40000,
      "model": "opus",
      "why": "Needs fresh research and judgement about cost and reliability risk.",
      "effort": "high"
     },
     "tags": [
      "ops",
      "infra"
     ],
     "check": "Decision entry in kb/04-decisions.md with dated sources",
     "status": "todo"
    },
    {
     "id": "E20-S08",
     "title": "Deploy the public demo with seed data and a scheduled smoke test",
     "type": "feature",
     "user_story": "As a recruiter, I want a link in the README that opens a working demo in seconds, so that I can judge the project without installing anything.",
     "description": "Implement the chosen hosting: a demo build mode (suggested `make demo-build`) that exports precomputed demo data (M1 factory, held-out days, all policy runs, the 3 what-ifs, GA convergence, a recorded live-twin breakdown day) with a manifest, builds the UI against it, and deploys via GitHub Actions. Add a scheduled workflow that runs a Playwright smoke test against the deployed URL and opens an issue on failure.",
     "acceptance_criteria": [
      "The demo URL loads the Overview with KPI cards in under 3 s on a cold cache (Lighthouse CI performance score recorded)",
      "Demo data is regenerated by one command and its manifest lists seed, commit and factory hash; the UI shows them in an 'About this demo' panel",
      "The UI clearly labels precomputed results as such and links to the Docker quick start for live features",
      "A scheduled smoke test (daily) checks Overview, Schedule, Scenarios and Live replay pages and opens a GitHub issue on failure",
      "Deploy runs on every release tag and the deployed /version matches the tag"
     ],
     "subtasks": [
      {
       "id": "E20-S08-T01",
       "title": "Demo data export",
       "detail": "Write the export of precomputed runs, scenarios, GA logs and a live recording to versioned JSON."
      },
      {
       "id": "E20-S08-T02",
       "title": "Static data adapter",
       "detail": "Add a UI data source that reads the exported JSON instead of the API when built in demo mode."
      },
      {
       "id": "E20-S08-T03",
       "title": "Deploy workflow",
       "detail": "Add the deploy workflow for the chosen host triggered on release tags."
      },
      {
       "id": "E20-S08-T04",
       "title": "Smoke test",
       "detail": "Write a Playwright smoke suite against the public URL and a scheduled workflow that files an issue on failure."
      },
      {
       "id": "E20-S08-T05",
       "title": "Lighthouse",
       "detail": "Run Lighthouse CI on the deployed demo and record the scores in the log."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E20-S07",
      "E20-S05",
      "E17-S08"
     ],
     "priority": "must",
     "size": "L",
     "estimate": {
      "tokens": 200000,
      "model": "sonnet",
      "why": "Build and deploy plumbing plus a data adapter on a decided design.",
      "effort": "medium"
     },
     "tags": [
      "ops",
      "ui",
      "test"
     ],
     "check": "Public demo URL live, scheduled smoke workflow green, Lighthouse scores pasted in the log",
     "status": "todo"
    }
   ]
  },
  {
   "id": "E21",
   "phase": "M5",
   "title": "Docs & showcase",
   "goal": "A published docs site with architecture diagrams, how-it-works pages, ADRs, model cards, an auto-generated results page and an honest twin-maturity page, plus demo media, a final README, a write-up, a fresh-clone review and the v1.0.0 release.",
   "showcase_value": "It is what a recruiter or engineer actually reads: clear claims backed by reproducible numbers and honest limits make the whole project credible.",
   "kb_refs": [
    "kb/01 Step 9",
    "kb/04-decisions.md",
    "results/runs.tsv",
    "reports/digital-twin-industry.md §3-§4",
    "reports/ui-and-showcase.md §4"
   ],
   "stories": [
    {
     "id": "E21-S01",
     "title": "Decide the documentation site tool",
     "type": "decision",
     "user_story": "As Leo, I want to choose the docs tool, so that the site is easy to maintain, looks professional and deploys for free.",
     "description": "The UI research recommends MkDocs Material on GitHub Pages with mkdocstrings. The Material for MkDocs team announced in late 2025 a move toward a successor (Zensical) with Material in maintenance mode; this must be re-checked on the project's site before deciding.",
     "acceptance_criteria": [
      "Options include the maintenance status of each tool, re-checked on its official site with the date",
      "Each option states how API reference is generated from docstrings and how Mermaid diagrams render",
      "Each option states how it deploys to GitHub Pages next to (or together with) the static demo",
      "No docs tooling is installed before Leo chooses; the choice is recorded in kb/04"
     ],
     "subtasks": [
      {
       "id": "E21-S01-T01",
       "title": "Read the relevant decisions and reports",
       "detail": "Read kb/04, kb/01 and the cited report sections so the options respect accepted decisions (determinism, data-driven numbers)."
      },
      {
       "id": "E21-S01-T02",
       "title": "Re-check project status",
       "detail": "Read the current status pages of Material for MkDocs, Zensical and Sphinx/Furo."
      },
      {
       "id": "E21-S01-T03",
       "title": "Present options and stop",
       "detail": "Write the 2-3 options with pros/cons and a recommendation in the session, then wait for Leo's choice without writing code."
      },
      {
       "id": "E21-S01-T04",
       "title": "Record the choice",
       "detail": "When Leo answers, add the D-entry with its Why and Revisit-if to kb/04-decisions.md and update kb/05-progress.md."
      }
     ],
     "decision": {
      "question": "Which tool builds the documentation site?",
      "options": [
       {
        "label": "A) MkDocs + Material theme + mkdocstrings",
        "pros": "Most common for Python projects, beautiful defaults, Mermaid support, simple markdown",
        "cons": "Theme is in maintenance mode if the 2025 announcement holds; future features go to its successor"
       },
       {
        "label": "B) Zensical (successor from the Material team), if stable",
        "pros": "Same look and markdown, actively developed, compatible configuration claimed",
        "cons": "Young project; plugin and mkdocstrings support must be verified"
       },
       {
        "label": "C) Sphinx + Furo + MyST markdown + autodoc",
        "pros": "Mature, strong API docs and cross-references, long-term stable",
        "cons": "More configuration, reST habits leak in, less polished landing pages"
       }
      ],
      "recommendation": "A if the re-check confirms it is still maintained for fixes (lowest risk, migration path to B exists), else B; C only if API reference depth becomes the priority.",
      "blocks": [
       "E21-S02"
      ]
     },
     "resolves": [],
     "depends_on": [
      "E09-S07"
     ],
     "priority": "must",
     "size": "S",
     "estimate": {
      "tokens": 40000,
      "model": "opus",
      "why": "Tooling decision with an ecosystem-status risk to verify.",
      "effort": "high"
     },
     "tags": [
      "docs",
      "infra"
     ],
     "check": "Decision entry in kb/04-decisions.md with dated sources",
     "status": "todo"
    },
    {
     "id": "E21-S02",
     "title": "Publish the docs site skeleton with C4 architecture diagrams",
     "type": "docs",
     "user_story": "As an engineer, I want a docs site with a clear architecture overview, so that I understand how the engine, optimizers, API, UI and live twin fit together in five minutes.",
     "description": "Set up the chosen tool with navigation (Getting started, How it works, Architecture, Decisions, Results, Models, Twin maturity, API reference), deploy to GitHub Pages on push to main, and write C4 diagrams in Mermaid: context (user, demo, repo), containers (engine library, API, web UI, emulator, broker, store), components of the engine (factory data, event engine, policies, GA, evaluator). API reference generated from docstrings.",
     "acceptance_criteria": [
      "`make docs` builds the site locally with zero warnings in strict mode",
      "The site deploys on push to main and the URL is in the README",
      "Three C4 diagrams (context, container, engine components) render as Mermaid and match the code's module names",
      "API reference pages exist for the engine, policies and GA modules",
      "A link checker runs in CI with no broken internal links"
     ],
     "subtasks": [
      {
       "id": "E21-S02-T01",
       "title": "Site config",
       "detail": "Configure the tool, theme tokens close to the UI design system, and navigation."
      },
      {
       "id": "E21-S02-T02",
       "title": "Deploy workflow",
       "detail": "Add the Pages deploy job, coordinating paths with the static demo from E20."
      },
      {
       "id": "E21-S02-T03",
       "title": "C4 diagrams",
       "detail": "Write context, container and component diagrams in Mermaid in docs/architecture.md."
      },
      {
       "id": "E21-S02-T04",
       "title": "API reference",
       "detail": "Generate API pages from docstrings for the core modules."
      },
      {
       "id": "E21-S02-T05",
       "title": "Link check",
       "detail": "Add strict build and a link checker to CI."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E21-S01"
     ],
     "priority": "must",
     "size": "M",
     "estimate": {
      "tokens": 100000,
      "model": "sonnet",
      "why": "Docs setup plus diagrams derived from code.",
      "effort": "medium"
     },
     "tags": [
      "docs",
      "infra"
     ],
     "check": "`make docs` strict build passes and the deployed docs URL opens the architecture page",
     "status": "todo"
    },
    {
     "id": "E21-S03",
     "title": "Write the how-it-works pages",
     "type": "docs",
     "user_story": "As a curious reader, I want plain-language pages on the simulation, the GA, the evaluation and the live twin, so that I can follow the ideas without reading the code.",
     "description": "Write pages: the factory (Cut, Weld, Paint, Assemble, Ana/Ben/Chloé with speeds, from the data file), the event engine and its invariants, policies and the 3 GA weights (urgency, quick jobs, waiting time) with a worked example of one dispatch decision, the GA loop, honest evaluation (held-out days, paired CIs), what-if scenarios, ML lab (CP-SAT, RL, GP, surrogate, predictive maintenance) and the live twin loop. Tables are generated from the data file so they never drift.",
     "acceptance_criteria": [
      "Each page has one diagram or figure and a 'try it' command or demo link",
      "Factory tables on the pages are generated from the data file at build time (changing a duration in data changes the page)",
      "The worked dispatch example's numbers are produced by a script and checked by a test against the engine",
      "Every page links to the decisions (D-numbers) that shaped it",
      "A non-technical friend reviews the factory and GA pages and their questions are fixed (noted in the log)"
     ],
     "subtasks": [
      {
       "id": "E21-S03-T01",
       "title": "Factory page",
       "detail": "Generate factory tables from data and explain speed semantics as decided (Q1)."
      },
      {
       "id": "E21-S03-T02",
       "title": "Engine and policies pages",
       "detail": "Explain event-to-event simulation, invariants and the dispatch score with a scripted worked example."
      },
      {
       "id": "E21-S03-T03",
       "title": "GA and evaluation pages",
       "detail": "Explain selection, crossover, mutation, held-out days and CIs with figures from real runs."
      },
      {
       "id": "E21-S03-T04",
       "title": "ML lab and live twin pages",
       "detail": "Summarise each M3/M4 method with links to its model card and the live-twin page."
      },
      {
       "id": "E21-S03-T05",
       "title": "Example check",
       "detail": "Add a test that the worked example's printed numbers match the engine."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E21-S02",
      "E07-S03"
     ],
     "priority": "must",
     "size": "M",
     "estimate": {
      "tokens": 100000,
      "model": "sonnet",
      "why": "Technical writing from existing code and results.",
      "effort": "medium"
     },
     "tags": [
      "docs"
     ],
     "check": "`make docs` passes and `pytest tests/docs/test_worked_example.py` passes",
     "status": "todo"
    },
    {
     "id": "E21-S04",
     "title": "Generate decision, results and model-card pages from the repo",
     "type": "feature",
     "user_story": "As a reviewer, I want ADRs, results and model cards in the docs to be generated from kb/04, results/runs.tsv and model metadata, so that docs cannot disagree with the project.",
     "description": "Write generators run at docs build: (1) ADR pages from kb/04-decisions.md, one page per D-entry with status, context, options, choice, Why and Revisit-if; (2) a results page from results/runs.tsv: headline held-out table (GA vs FIFO vs EDD and others) with CIs, scenario before/after, scaling-study table, each row linked to its run_id, commit and seed; (3) model/optimizer cards (GA, RL, GP, surrogate, predictive maintenance, CP-SAT) from a card template filled with training data, metrics, intended use and limitations.",
     "acceptance_criteria": [
      "Adding a new D-entry to kb/04 adds a page on the next build without editing docs",
      "The headline results table on the site equals the one printed by the E07 report command (test compares them)",
      "Every results row shows run_id, commit and seed, and a 'reproduce' command",
      "Each model card has intended use, training data, metrics on held-out days, limitations and an 'out of scope' section",
      "A malformed kb/04 entry fails the docs build with a clear message"
     ],
     "subtasks": [
      {
       "id": "E21-S04-T01",
       "title": "ADR generator",
       "detail": "Parse kb/04-decisions.md into one page per decision with a decisions index."
      },
      {
       "id": "E21-S04-T02",
       "title": "Results generator",
       "detail": "Build results pages from runs.tsv using the E07 aggregation code, not a second implementation."
      },
      {
       "id": "E21-S04-T03",
       "title": "Model card template",
       "detail": "Write a card template and metadata files for each optimizer and ML model."
      },
      {
       "id": "E21-S04-T04",
       "title": "Build integration",
       "detail": "Hook generators into the docs build and CI."
      },
      {
       "id": "E21-S04-T05",
       "title": "Consistency tests",
       "detail": "Test that site tables equal CLI report output and that a bad ADR fails the build."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E21-S02",
      "E07-S04"
     ],
     "priority": "must",
     "size": "M",
     "estimate": {
      "tokens": 100000,
      "model": "sonnet",
      "why": "Parsing and templating code with clear tests.",
      "effort": "medium"
     },
     "tags": [
      "docs",
      "data",
      "test"
     ],
     "check": "`pytest tests/docs/` passes and the results page shows the headline table with run links",
     "status": "todo"
    },
    {
     "id": "E21-S05",
     "title": "Write the honest twin-maturity page",
     "type": "docs",
     "user_story": "As an industrial engineer, I want to see exactly which twin level each feature reaches and which standards concepts it maps to, so that I trust the project's 'digital twin' claim.",
     "description": "One page that maps the project to Kritzinger et al. (2018) model / shadow / twin, the ISO 23247 observable manufacturing elements (personnel = Ana/Ben/Chloé, equipment = the 4 machines, materials/products = bikes and orders), ISA-95 levels (the twin at level 3, emulator standing in for levels 0-2), and the 12-point checklist from reports/digital-twin-industry.md §4 with status per item. States clearly that the shop floor is an emulator and lists what a real deployment would need (OPC UA, AAS, real sensors). Short comparison with BMW iFACTORY/Omniverse: same loop, not the same scale, with only sourced claims.",
     "acceptance_criteria": [
      "A table lists every project feature with its Kritzinger level and the evidence (test, page or run link)",
      "The 12-item checklist from the industry report appears with done / partial / not done and a reason for each",
      "Every BMW or vendor claim on the page cites a primary source from the report and marks unverified items",
      "The page states that ISO 23247 mapping is based on public previews only",
      "A reviewer agent pass finds no claim on the page that the code does not support"
     ],
     "subtasks": [
      {
       "id": "E21-S05-T01",
       "title": "Feature-level table",
       "detail": "List features with level, evidence link and caveat."
      },
      {
       "id": "E21-S05-T02",
       "title": "Standards mapping",
       "detail": "Map OMEs, ISA-95 levels and Sparkplug-style topics to project components."
      },
      {
       "id": "E21-S05-T03",
       "title": "Checklist status",
       "detail": "Fill in the report's 12-point checklist honestly with reasons."
      },
      {
       "id": "E21-S05-T04",
       "title": "Industry comparison",
       "detail": "Write a short sourced comparison with BMW, Siemens and Mercedes patterns."
      },
      {
       "id": "E21-S05-T05",
       "title": "Claim audit",
       "detail": "Run the reviewer agent on the page and fix unsupported claims."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E21-S02",
      "E17-S09"
     ],
     "priority": "must",
     "size": "S",
     "estimate": {
      "tokens": 40000,
      "model": "sonnet",
      "why": "Careful writing from an existing research report; low code.",
      "effort": "medium"
     },
     "tags": [
      "docs"
     ],
     "check": "`make docs` passes and the reviewer agent's findings on the page are pasted in the log",
     "status": "todo"
    },
    {
     "id": "E21-S06",
     "title": "Record reproducible demo GIFs and a short video",
     "type": "docs",
     "user_story": "As a visitor skimming the README, I want a hero GIF and a 90-second video, so that I see the product working before reading anything.",
     "description": "Script the recordings with Playwright (or a similar headless recorder) against the demo build so media can be regenerated after UI changes: hero GIF (Schedule Gantt + floor playing, then 'Break Weld' and replan), optimizer GIF (GA convergence), scenarios GIF, and a 90-second narrated or captioned video. Optimise sizes and store them in docs/assets with alt text.",
     "acceptance_criteria": [
      "`make media` regenerates all GIFs and the video from the demo build with no manual steps",
      "The hero GIF is under 5 MB and shows the closed loop (breakdown, alert, new plan) within 15 s",
      "Every image has alt text and the video has captions",
      "Media are referenced from README and docs and render on GitHub"
     ],
     "subtasks": [
      {
       "id": "E21-S06-T01",
       "title": "Recording script",
       "detail": "Write Playwright scripts that drive each scenario with fixed timing on the demo data."
      },
      {
       "id": "E21-S06-T02",
       "title": "Encode and optimise",
       "detail": "Convert recordings to GIF/MP4 with ffmpeg/gifski within size targets."
      },
      {
       "id": "E21-S06-T03",
       "title": "Captions and alt text",
       "detail": "Write captions for the video and alt text for each GIF."
      },
      {
       "id": "E21-S06-T04",
       "title": "make media target",
       "detail": "Add the target and document prerequisites."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E20-S08",
      "E18-S05"
     ],
     "priority": "should",
     "size": "M",
     "estimate": {
      "tokens": 100000,
      "model": "sonnet",
      "why": "Scripting and media tooling, little logic.",
      "effort": "medium"
     },
     "tags": [
      "docs",
      "ui"
     ],
     "check": "`make media` produces the files listed in docs/assets and the hero GIF renders in the README preview",
     "status": "todo"
    },
    {
     "id": "E21-S07",
     "title": "Write the final README and a blog-style write-up",
     "type": "docs",
     "user_story": "As a recruiter, I want the README to tell me in 30 seconds what this is, that it works and what it achieved, so that I can decide to look deeper.",
     "description": "Rewrite README.md (replacing the E09 v1): title and one-line pitch, badges (CI, coverage, docs, release, licence, Python/Node versions, performance budget), hero GIF, 'why this exists' in 3 lines, headline held-out results with CIs (generated), one-command quick start (`docker compose up`) and demo link, Mermaid architecture, feature list by milestone, project layout, how-it-works links, honest limitations, roadmap, AI-native workflow note linking E22, contributing, citation and licence. Write a blog-style article (docs/blog/building-a-bike-factory-twin.md) on the journey, decisions and lessons.",
     "acceptance_criteria": [
      "The results table in the README is generated and matches the docs results page (CI check)",
      "Every badge resolves to a live status and every link works (link checker)",
      "The quick start works verbatim on a fresh clone (verified in E21-S08)",
      "Limitations name at least: emulated shop floor, small factory scale, synthetic data, any method that did not beat the baselines",
      "The write-up has an intro, 4-6 sections with figures, and a lessons-learned list with concrete examples from kb/05 logs"
     ],
     "subtasks": [
      {
       "id": "E21-S07-T01",
       "title": "README structure",
       "detail": "Draft the README in the order above and keep it under ~250 lines with details linked to docs."
      },
      {
       "id": "E21-S07-T02",
       "title": "Generated sections",
       "detail": "Inject the results table and badges via a script run in CI."
      },
      {
       "id": "E21-S07-T03",
       "title": "Limitations and roadmap",
       "detail": "Write honest limitations and a roadmap of stories not done."
      },
      {
       "id": "E21-S07-T04",
       "title": "Write-up",
       "detail": "Write the blog-style article using real decisions and step logs."
      },
      {
       "id": "E21-S07-T05",
       "title": "Friend test",
       "detail": "Ask a friend to read the README only and fix what they misunderstood."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E21-S04",
      "E21-S06",
      "E09-S07"
     ],
     "priority": "must",
     "size": "M",
     "estimate": {
      "tokens": 100000,
      "model": "sonnet",
      "why": "Writing with a small generation script.",
      "effort": "medium"
     },
     "tags": [
      "docs"
     ],
     "check": "Link checker passes on README and docs, and the README results check in CI is green",
     "status": "todo"
    },
    {
     "id": "E21-S08",
     "title": "Run the final review checklist and release v1.0.0",
     "type": "chore",
     "user_story": "As Leo, I want a final checklist proving the project works from a fresh clone, so that v1.0.0 is a release I can stand behind.",
     "description": "Run a release checklist (suggested docs/release-checklist.md): fresh clone on a clean machine or container follows the README quick start; full CI green on all matrix jobs; all M1-M5 must stories done or moved to roadmap; kb/05 board up to date; reviewer agent run on the whole repo; demo URL and docs URL live; results reproduced from scratch with `make reproduce` matching committed runs; licence, citation, security files present. Then cut v1.0.0 with the release tooling and announce in the README.",
     "acceptance_criteria": [
      "Fresh-clone run log (commands and outputs) is committed in the release notes or log",
      "`make reproduce` regenerates the headline table with identical numbers to the committed results",
      "All CI workflows, the scheduled smoke test and the performance budget are green on the release commit",
      "GitHub Release v1.0.0 exists with notes, SBOM, wheel, image and demo data; docs and demo show version 1.0.0",
      "Open issues are triaged into a roadmap section; no must story is left open without a written reason"
     ],
     "subtasks": [
      {
       "id": "E21-S08-T01",
       "title": "Write the checklist",
       "detail": "Create the checklist file with one checkable line per item above."
      },
      {
       "id": "E21-S08-T02",
       "title": "Fresh clone test",
       "detail": "Run the quick start in a clean container and record the output."
      },
      {
       "id": "E21-S08-T03",
       "title": "Reproduce results",
       "detail": "Run `make reproduce` and diff against committed results."
      },
      {
       "id": "E21-S08-T04",
       "title": "Reviewer pass",
       "detail": "Run the reviewer agent over the repo and fix or ticket every finding."
      },
      {
       "id": "E21-S08-T05",
       "title": "Cut the release",
       "detail": "Tag v1.0.0 through the release tooling and verify artifacts and deployed versions."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E21-S07",
      "E20-S05",
      "E20-S08",
      "E19-S07"
     ],
     "priority": "must",
     "size": "M",
     "estimate": {
      "tokens": 100000,
      "model": "opus",
      "why": "Final cross-cutting review where judgement matters more than code.",
      "effort": "high"
     },
     "tags": [
      "docs",
      "ops",
      "test"
     ],
     "check": "GitHub Release v1.0.0 published; checklist file fully ticked with links to green CI runs",
     "status": "todo"
    }
   ]
  },
  {
   "id": "E22",
   "phase": "M1",
   "title": "AI-native workflow (meta)",
   "goal": "The backlog, planning dashboard, story-to-session prompts, estimate-vs-actual tracking, GitHub issue sync and kb discipline form a documented workflow that builds the project one Claude Code session per story.",
   "showcase_value": "Shows how to run a real project with AI agents under human control: every decision has a Why, every story has a budget, and the numbers are public.",
   "kb_refs": [
    "kb/04 D-001",
    "kb/04 D-002",
    "kb/05",
    "CLAUDE.md"
   ],
   "stories": [
    {
     "id": "E22-S01",
     "title": "Planning dashboard and backlog",
     "type": "feature",
     "user_story": "As Leo, I want the whole roadmap in one validated backlog with a dashboard, so that I can pick a story, its model and its token budget before each session.",
     "description": "Built during the planning session; this story verifies and closes it. plan/backlog.json is the source of truth (epics, stories, subtasks, decisions, estimates). plan/build.py validates it (id patterns, types, priorities, sizes, models, dependency existence and cycles, decision blocks, Q1-Q15 coverage) and renders plan/backlog.js and plan/ROADMAP.md; plan/dashboard.html reads backlog.js to filter stories and choose model and budget.",
     "acceptance_criteria": [
      "`python3 plan/build.py --check` exits 0 and prints no unresolved Q1-Q15 warning",
      "`python3 plan/build.py` regenerates backlog.js and ROADMAP.md deterministically (second run gives no git diff)",
      "plan/dashboard.html opens from the file system without a server and lists every epic and story",
      "In the dashboard, choosing a story shows its model and token estimate and lets Leo change both",
      "A broken id or a dependency cycle in backlog.json makes build.py exit non-zero with a message"
     ],
     "subtasks": [
      {
       "id": "E22-S01-T01",
       "title": "Run the validator",
       "detail": "Run `python3 plan/build.py --check` and fix any reported error in the backlog."
      },
      {
       "id": "E22-S01-T02",
       "title": "Check determinism",
       "detail": "Run build twice and confirm `git diff --stat plan/` is empty."
      },
      {
       "id": "E22-S01-T03",
       "title": "Open the dashboard",
       "detail": "Open plan/dashboard.html, select E02-S05, change its model, and confirm the totals update."
      },
      {
       "id": "E22-S01-T04",
       "title": "Add a minimal test",
       "detail": "tests/test_plan_build.py running build.validate on a tiny valid and an invalid backlog."
      },
      {
       "id": "E22-S01-T05",
       "title": "Record in kb",
       "detail": "Log the planning system in kb/05 Step 0 and add a D-entry for 'backlog.json is the source of truth' if Leo agrees."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [],
     "priority": "must",
     "size": "S",
     "estimate": {
      "tokens": 40000,
      "model": "sonnet",
      "why": "mostly verification of existing work",
      "effort": "medium"
     },
     "tags": [
      "docs",
      "infra"
     ],
     "check": "`python3 plan/build.py --check` exits 0 and the dashboard opens",
     "status": "done"
    },
    {
     "id": "E22-S02",
     "title": "Decide how the roadmap relates to kb/01",
     "type": "decision",
     "user_story": "As Leo, I want to decide whether kb/01 or the backlog is the spec, so that sessions never follow two plans that disagree.",
     "description": "Decided in D-015: kb/01 is the objective, plan/backlog.json is the work list.",
     "acceptance_criteria": [
      "2-3 options are presented with pros, cons and a recommendation, and the session stops for Leo's choice",
      "Leo's choice is written in kb/04-decisions.md with Context, Options, Decision, Why and Revisit if",
      "The decision says what the kb/05 Now line references (step, story id, or both)",
      "If the decision changes CLAUDE.md, the exact new lines are shown before editing"
     ],
     "subtasks": [
      {
       "id": "E22-S02-T01",
       "title": "List the overlaps",
       "detail": "Map kb/01 Steps 0-9 to backlog story ids and note any conflicts in wording."
      },
      {
       "id": "E22-S02-T02",
       "title": "Draft the CLAUDE.md changes per option",
       "detail": "Show the 2-3 lines each option would change."
      },
      {
       "id": "E22-S02-T03",
       "title": "Stop and wait for Leo",
       "detail": "Present the options in chat and write nothing else until Leo picks one and gives a Why."
      },
      {
       "id": "E22-S02-T04",
       "title": "Record the decision",
       "detail": "Write the D-entry in kb/04 (format at the top of that file) and update kb/03 and kb/05."
      }
     ],
     "decision": {
      "question": "Which document is the spec once the backlog exists?",
      "options": [
       {
        "label": "A) kb/01 stays the spec for M1; backlog.json adds M2-M5 and the story breakdown",
        "pros": "No change to kb/01 or the 'don't edit kb/01' rule; the original plan stays visible as the backbone.",
        "cons": "Two sources for M1; a story and kb/01 wording can drift."
       },
       {
        "label": "B) backlog.json becomes the single spec; kb/01 is frozen as 'original plan' with a pointer",
        "pros": "One source of truth; dashboard, issues and sessions all read the same data.",
        "cons": "CLAUDE.md, the reviewer and /end-step must be updated to read stories; kb/01 edit needs Leo's go."
       },
       {
        "label": "C) A for now, switch to B automatically when M1 is tagged v0.1",
        "pros": "Keeps the current flow for M1 and avoids two specs for M2+.",
        "cons": "A planned future migration that someone must remember (put it in 'Add when the trigger appears')."
       }
      ],
      "recommendation": "C, because M1 maps 1:1 to kb/01 steps and the current hooks and skills already use them, while M2+ only exists in the backlog.",
      "blocks": [
       "E22-S03",
       "E22-S07"
      ]
     },
     "resolves": [
      "Q16"
     ],
     "depends_on": [],
     "priority": "must",
     "size": "S",
     "estimate": {
      "tokens": 40000,
      "model": "opus",
      "why": "process decision affecting every later session",
      "effort": "high"
     },
     "tags": [
      "docs"
     ],
     "check": "kb/04 has the spec-source D-entry and CLAUDE.md matches it",
     "status": "done"
    },
    {
     "id": "E22-S03",
     "title": "Work loop: ask what to work on, delegate, critique the PR",
     "type": "feature",
     "user_story": "As Leo, I want to ask an AI what could be worked on, talk it through if needed, and have it start the right agent and critique the result, so that work moves without me writing prompts and I can still trust it.",
     "description": "Decided in D-013 and D-014. plan/story.py answers from the backlog without loading it; .claude/skills/work is the lead, .claude/agents/story-worker builds, .claude/agents/reviewer is the independent critic, kb/06-quality.md holds the test and review rules. Replaces /end-step.",
     "acceptance_criteria": [
      "`/work` suggests ready stories and `/work E02-S05` starts from that story",
      "`python3 plan/story.py show E02-S05` prints one story without reading the whole backlog into context",
      "Each story carries the model and effort its worker is started with",
      "Every PR says how to see the feature work and which test protects each promise"
     ],
     "subtasks": [
      {
       "id": "E22-S03-T01",
       "title": "Backlog command",
       "detail": "plan/story.py: ready, show, done."
      },
      {
       "id": "E22-S03-T02",
       "title": "Lead, worker and critic",
       "detail": "The /work skill and the two agents."
      },
      {
       "id": "E22-S03-T03",
       "title": "Quality rules",
       "detail": "kb/06-quality.md and the PR template."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E22-S01",
      "E22-S02"
     ],
     "priority": "should",
     "size": "M",
     "estimate": {
      "tokens": 100000,
      "model": "sonnet",
      "why": "tooling script plus skill edits",
      "effort": "medium"
     },
     "tags": [
      "infra",
      "docs"
     ],
     "check": "`/work` in a fresh session lists the ready stories and proposes one",
     "status": "done"
    },
    {
     "id": "E22-S04",
     "title": "Record actual tokens and compare with estimates",
     "type": "feature",
     "user_story": "As Leo, I want each finished story's real token use recorded next to its estimate, so that my budgets get more honest over time and the showcase shows real numbers.",
     "description": "`story.py done` already stores the model, tokens and PRs of each story in its `result`. Compare them with the estimates per size and model, and use the ratio to correct the estimates of the stories still to do.",
     "acceptance_criteria": [
      "One command prints estimate vs actual per size and per model from the stories that have a `result`",
      "The dashboard shows the actual next to the estimate for done stories",
      "Estimates of stories to do are corrected once, with the ratio written in the PR"
     ],
     "subtasks": [
      {
       "id": "E22-S04-T01",
       "title": "Report the ratio",
       "detail": "Median actual/estimate per size and per model."
      },
      {
       "id": "E22-S04-T02",
       "title": "Show it in the dashboard",
       "detail": "Read `result` from backlog.js."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E22-S01"
     ],
     "priority": "should",
     "size": "S",
     "estimate": {
      "tokens": 40000,
      "model": "sonnet",
      "why": "small data pipeline across script, skill and dashboard",
      "effort": "medium"
     },
     "tags": [
      "infra",
      "data"
     ],
     "check": "`python3 plan/story.py report` prints the calibration table",
     "status": "todo"
    },
    {
     "id": "E22-S05",
     "title": "Sync the backlog to GitHub issues, milestones and labels",
     "type": "feature",
     "user_story": "As a visitor to the repo, I want the roadmap visible as GitHub issues and milestones, so that progress is public and each commit links to a story.",
     "description": "Write plan/sync_github.py using the gh CLI: milestones M1-M5, labels for type, tags, priority, size and model, and one issue per story with acceptance criteria and a subtask checklist. Idempotent: each issue body carries a hidden marker `<!-- story:E02-S05 -->` used to find and update it; dry-run is the default and prints planned creates/updates; `--apply` performs them; done stories are closed. Never deletes issues.",
     "acceptance_criteria": [
      "A dry run prints the number of milestones, labels and issues it would create and changes nothing",
      "Running --apply twice in a row makes no changes the second time",
      "Editing a story's title in backlog.json and re-syncing updates that issue only",
      "Issues for done stories (per actuals or status) are closed with a link to the commit",
      "The script fails clearly if gh is not authenticated"
     ],
     "subtasks": [
      {
       "id": "E22-S05-T01",
       "title": "Plan the mapping",
       "detail": "Story → issue title/body/labels/milestone; epic → label `epic:E02`."
      },
      {
       "id": "E22-S05-T02",
       "title": "Read current state",
       "detail": "List existing milestones, labels and marked issues via `gh api`."
      },
      {
       "id": "E22-S05-T03",
       "title": "Compute a diff",
       "detail": "Create, update or close actions; print them in dry-run."
      },
      {
       "id": "E22-S05-T04",
       "title": "Apply with rate limiting",
       "detail": "Batch API calls and stop on first error with a resumable state."
      },
      {
       "id": "E22-S05-T05",
       "title": "Test offline",
       "detail": "Unit-test the diff function with fake current-state JSON."
      },
      {
       "id": "E22-S05-T06",
       "title": "Run it",
       "detail": "Dry-run, show Leo, then --apply on his go."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E22-S01",
      "E00-S07"
     ],
     "priority": "should",
     "size": "M",
     "estimate": {
      "tokens": 100000,
      "model": "sonnet",
      "why": "API scripting with idempotency logic",
      "effort": "medium"
     },
     "tags": [
      "infra",
      "ops"
     ],
     "check": "second `python3 plan/sync_github.py --apply` reports 0 changes",
     "status": "todo"
    },
    {
     "id": "E22-S06",
     "title": "Validate the backlog and rendered files in CI",
     "type": "chore",
     "user_story": "As Leo, I want CI to fail if the backlog is invalid or ROADMAP.md is stale, so that the plan on GitHub always matches the source of truth.",
     "description": "Extend the CI workflow from E00-S08 with a job that runs build.py --check and then build.py followed by `git diff --exit-code plan/`. Add a pre-commit hook doing the same locally.",
     "acceptance_criteria": [
      "A commit with an invalid story id fails CI with build.py's message",
      "Editing backlog.json without regenerating ROADMAP.md fails CI",
      "The pre-commit hook runs only when plan/ files change"
     ],
     "subtasks": [
      {
       "id": "E22-S06-T01",
       "title": "Add the CI job",
       "detail": "Python stdlib only, no uv needed."
      },
      {
       "id": "E22-S06-T02",
       "title": "Add the pre-commit hook",
       "detail": "Local hook with files: ^plan/."
      },
      {
       "id": "E22-S06-T03",
       "title": "Prove failure",
       "detail": "Show one failing run on a branch, then revert."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E00-S08",
      "E22-S01"
     ],
     "priority": "could",
     "size": "S",
     "estimate": {
      "tokens": 40000,
      "model": "haiku",
      "why": "small CI config",
      "effort": "low"
     },
     "tags": [
      "infra"
     ],
     "check": "CI shows the plan job green on main",
     "status": "todo"
    },
    {
     "id": "E22-S07",
     "title": "Keep kb discipline as the project grows",
     "type": "chore",
     "user_story": "As Leo, I want the kb checks to scale from 10 steps to 150 stories, so that decisions stay short, true and actually read.",
     "description": "Keep the kb small and true as it grows. The /work lead and the reviewer already check acceptance criteria and decisions; what is missing is a cheap automatic check of the kb itself, and an index once kb/04 is long.",
     "acceptance_criteria": [
      "`python3 plan/build.py --check` fails when a question resolved in kb/04 is still open in kb/03",
      "kb/04 has an area index once it passes about 20 entries"
     ],
     "subtasks": [
      {
       "id": "E22-S07-T01",
       "title": "Check resolved questions",
       "detail": "Compare `Resolves: Q#` in kb/04 with the ids in kb/03."
      },
      {
       "id": "E22-S07-T02",
       "title": "Index the decisions",
       "detail": "Group by area at the top of kb/04."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E22-S02",
      "E22-S03"
     ],
     "priority": "should",
     "size": "M",
     "estimate": {
      "tokens": 100000,
      "model": "sonnet",
      "why": "careful edits to existing hooks without breaking them",
      "effort": "medium"
     },
     "tags": [
      "infra",
      "docs"
     ],
     "check": "`python3 plan/build.py --check` fails on a scratch copy with a resolved question left open",
     "status": "todo"
    },
    {
     "id": "E22-S08",
     "title": "Show the AI-native workflow in the showcase",
     "type": "docs",
     "user_story": "As a recruiter or engineer reading the repo, I want a page explaining how the project was built with AI agents under human control, so that I see the process, not only the result.",
     "description": "Write docs/ai-native-workflow.md and a short README section: the CLAUDE.md map and kb files (D-001), the decision lifecycle with real examples (D-002), hooks and reviewer, one-story-per-session prompts, the dashboard screenshot, and the estimate-vs-actual table with real numbers from E22-S04. Link the GitHub milestones. Honest: include what did not work.",
     "acceptance_criteria": [
      "The page explains the workflow in under 800 words with one diagram (Mermaid)",
      "It shows at least 3 real decisions with their Why, linked to kb/04",
      "It includes a dashboard screenshot and an estimate-vs-actual table generated from actuals.json",
      "README links to the page in one line"
     ],
     "subtasks": [
      {
       "id": "E22-S08-T01",
       "title": "Draft the outline",
       "detail": "Problem, setup, a session's life, numbers, lessons."
      },
      {
       "id": "E22-S08-T02",
       "title": "Draw the flow",
       "detail": "Mermaid: backlog → /work → talk → worker → critique → merge → sync."
      },
      {
       "id": "E22-S08-T03",
       "title": "Generate the numbers",
       "detail": "Use build.py --report output, not hand-typed numbers."
      },
      {
       "id": "E22-S08-T04",
       "title": "Capture the screenshot",
       "detail": "Dashboard with one epic expanded."
      },
      {
       "id": "E22-S08-T05",
       "title": "Link from README",
       "detail": "One line under 'How it was built'."
      }
     ],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E22-S04",
      "E22-S05"
     ],
     "priority": "could",
     "size": "S",
     "estimate": {
      "tokens": 40000,
      "model": "haiku",
      "why": "documentation from existing material",
      "effort": "low"
     },
     "tags": [
      "docs"
     ],
     "check": "docs/ai-native-workflow.md exists and renders on GitHub with the diagram",
     "status": "todo"
    }
   ]
  }
 ]
};
