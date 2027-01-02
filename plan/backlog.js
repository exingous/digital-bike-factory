window.BACKLOG = {
 "meta": {
  "project": "digital-bike-factory",
  "tagline": "Watch a neural network learn to run a bike factory.",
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
    "title": "The factory",
    "description": "A fast, checked simulator of the large factory, random days, a score and strong opponents."
   },
   {
    "id": "M2",
    "title": "The AI",
    "description": "A genetic algorithm as the opponent to beat, then a neural network that visibly learns by reinforcement, from nothing."
   },
   {
    "id": "M3",
    "title": "The real factory and the show",
    "description": "The factory gets a map, money, machines that can be converted, bought and sold, and orders that can be refused. The brain plays for profit. Everybody can describe a factory, train for it on the website, get advice and run it live in 3D. A director buys the machines and hires the people for years. Then the final training, the judgement and v1.0."
   },
   {
    "id": "M4",
    "title": "Live twin",
    "description": "Optional, after v1.0: follow and steer an emulated real factory."
   },
   {
    "id": "M5",
    "title": "The people",
    "description": "After v1.0: workers with stats, shifts and breaks, who can be assigned to a place and a time."
   },
   {
    "id": "M7",
    "title": "The contest",
    "description": "After v1.0: try to beat the brain with the same budget."
   }
  ],
  "version": "2026-12-22",
  "source": "Rewritten on 2026-12-22 around the large factory and the neural network (D-017 to D-019), from a prototype's results; Leo decides every decision story."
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
   "title": "The large factory and its simulator",
   "goal": "One command simulates the large factory (30 machines, 40 workers in 2 shifts, 2 mechanics, 200 orders a day) for one or several days, and the result obeys every rule of the floor.",
   "showcase_value": "Everything else stands on this: a fast, checked simulator is what lets an AI play thousands of days.",
   "kb_refs": [
    "kb/01"
   ],
   "stories": [
    {
     "id": "E02-S01",
     "title": "Decide what the simulator is written in",
     "type": "decision",
     "user_story": "As Leo, I want to choose this with its consequences in front of me: Which language runs the simulator, knowing training needs thousands of days per minute and the web page should run what-ifs live?",
     "description": "D-005 says to revisit Python-only if the simulator dominates run time or the demo must run in a browser without a server. Both are now true. If A, D-005 must be updated.",
     "acceptance_criteria": [
      "Leo sees each option with a concrete consequence, and chooses",
      "kb/04 records the choice and its Why; answered questions leave kb/03"
     ],
     "subtasks": [],
     "decision": {
      "question": "Which language runs the simulator, knowing training needs thousands of days per minute and the web page should run what-ifs live?",
      "options": [
       {
        "label": "A) Rust core, used from Python and in the browser (WebAssembly)",
        "pros": "One simulator for training and for the website; visitors run real what-ifs with no server; very fast",
        "cons": "A second language to read and build; CI builds two targets"
       },
       {
        "label": "B) Python with Numba, plus a TypeScript copy for the browser",
        "pros": "The prototype proves the speed (about 2 ms a day for simple rules); quick start",
        "cons": "Two simulators that must agree for ever; Numba code is hard to read"
       },
       {
        "label": "C) Python with Numba, website plays recorded days only",
        "pros": "Least work",
        "cons": "What-ifs limited to combinations computed in advance"
       }
      ],
      "recommendation": "A: the website running the real simulator and the real network is the strongest thing a visitor can see, and one simulator cannot disagree with itself. B if learning Rust is not wanted.",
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
      "tokens": 60000,
      "model": "opus",
      "why": "needs judgement with Leo",
      "effort": "high"
     },
     "tags": [
      "decision"
     ],
     "check": "kb/04 has the entry",
     "status": "done",
     "result": {
      "prs": [
       22
      ],
      "model": "opus"
     }
    },
    {
     "id": "E02-S02",
     "title": "Decide what one choice is",
     "type": "decision",
     "user_story": "As Leo, I want to choose this with its consequences in front of me: When does the AI choose, and between what?",
     "description": "No extra notes.",
     "acceptance_criteria": [
      "Leo sees each option with a concrete consequence, and chooses",
      "kb/04 records the choice and its Why; answered questions leave kb/03"
     ],
     "subtasks": [],
     "decision": {
      "question": "When does the AI choose, and between what?",
      "options": [
       {
        "label": "A) A free worker picks the next job among all they can do now",
        "pros": "One simple question, ~1,100 real choices a day; the worker question disappears; proven in the prototype",
        "cons": "Workers are served in a fixed order (fewest skills first)"
       },
       {
        "label": "B) A free machine picks a job, then a rule picks the worker",
        "pros": "Closer to textbooks",
        "cons": "Needs a second rule that affects the result"
       },
       {
        "label": "C) One central brain picks worker, bike and machine together",
        "pros": "Most freedom",
        "cons": "Many more options per choice, harder to learn and to explain"
       }
      ],
      "recommendation": "A: workers are the scarce resource (20 present for 30 machines), and it is easy to explain. C can be an experiment later.",
      "blocks": [
       "E02-S05"
      ]
     },
     "resolves": [
      "Q2",
      "Q3"
     ],
     "depends_on": [],
     "priority": "must",
     "size": "S",
     "estimate": {
      "tokens": 60000,
      "model": "opus",
      "why": "needs judgement with Leo",
      "effort": "high"
     },
     "tags": [
      "decision"
     ],
     "check": "kb/04 has the entry",
     "status": "done",
     "result": {
      "prs": [
       22
      ],
      "model": "opus"
     }
    },
    {
     "id": "E02-S03",
     "title": "Decide the rules of the floor",
     "type": "decision",
     "user_story": "As Leo, I want to choose this with its consequences in front of me: How do paint colours, breakdowns, varying step times, shifts and order size behave?",
     "description": "No extra notes.",
     "acceptance_criteria": [
      "Leo sees each option with a concrete consequence, and chooses",
      "kb/04 records the choice and its Why; answered questions leave kb/03"
     ],
     "subtasks": [],
     "decision": {
      "question": "How do paint colours, breakdowns, varying step times, shifts and order size behave?",
      "options": [
       {
        "label": "A) The prototype's rules",
        "pros": "Known to give an interesting problem: +8 min to change paint colour; a broken machine finishes its job then takes no new one; step times vary around their average; a worker finishes the started job at shift end; one bike per order",
        "cons": "A real breakdown would interrupt the job"
       },
       {
        "label": "B) A, but a breakdown interrupts the job, which resumes after the repair",
        "pros": "More realistic and more dramatic on screen",
        "cons": "More simulator state; the prototype's results must be measured again"
       },
       {
        "label": "C) A, with orders of several bikes",
        "pros": "Closer to today's tiny factory (D-010)",
        "cons": "Order size changes nothing the AI story needs"
       }
      ],
      "recommendation": "B: a machine that stops in the middle of a job is what people expect to see when they click 'break it'.",
      "blocks": [
       "E02-S04",
       "E02-S05"
      ]
     },
     "resolves": [
      "Q11",
      "Q18"
     ],
     "depends_on": [],
     "priority": "must",
     "size": "S",
     "estimate": {
      "tokens": 60000,
      "model": "opus",
      "why": "needs judgement with Leo",
      "effort": "high"
     },
     "tags": [
      "decision"
     ],
     "check": "kb/04 has the entry",
     "status": "done",
     "result": {
      "prs": [
       22
      ],
      "model": "opus"
     }
    },
    {
     "id": "E02-S04",
     "title": "Describe the large factory as data",
     "type": "feature",
     "user_story": "As Leo, I want the large factory in one readable file, so that its numbers can be checked and changed without touching code.",
     "description": "Reference: research_notes/prototype-large-factory/ (throwaway code: copy ideas and numbers, not the code). fac.py holds the numbers. Today's loader wants every model to have every step. E10 will later add breaks, personal hours and assignments: give each worker their own entry so that these can be added, but don't build them now.",
     "acceptance_criteria": [
      "The large factory loads: 10 steps, 30 machines, 40 workers in 2 shifts, 12 models that each skip some steps",
      "A model may skip steps, and a step may have several machines",
      "The tiny factory still loads and is kept for checks by hand",
      "A factory that could not build one of its bikes is refused with the reason",
      "Shifts, the paint change time and how much step times vary are in the file, not in code",
      "The 2 mechanics with their shifts, and how often small, medium and large breakdowns happen and how long they last, are in the file (D-023)"
     ],
     "subtasks": [],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E02-S03",
      "E01-S04"
     ],
     "priority": "must",
     "size": "L",
     "estimate": {
      "tokens": 200000,
      "model": "opus",
      "why": "well-defined feature",
      "effort": "high"
     },
     "tags": [],
     "check": "`bikefactory show factory` prints the large factory readably",
     "status": "done",
     "result": {
      "prs": [
       24
      ],
      "model": "opus",
      "tokens": 143000
     }
    },
    {
     "id": "E02-S07",
     "title": "Set up the Rust core",
     "type": "feature",
     "user_story": "As Leo, I want a first piece of Rust that runs from Python and in a browser, so that the simulator has a proven place to live.",
     "description": "Small on purpose: it proves the path before the simulator is written. Usual tools: PyO3 with maturin for Python, wasm-bindgen for the browser; check their current docs. Needs Rust on the Mac (rustup): ask Leo to install it. If a new CI job must block merges, Leo adds its name to the main rule (D-016). D-020 says what belongs in Rust.",
     "acceptance_criteria": [
      "One small function written in Rust gives the same answer when called from Python and from a web page",
      "`make setup` builds it on a fresh clone, and says what to install if Rust is missing",
      "`make check` also checks the Rust code: format, lint and tests",
      "CI builds and checks it on Linux, without making pull requests much slower"
     ],
     "subtasks": [],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E02-S01"
     ],
     "priority": "must",
     "size": "M",
     "estimate": {
      "tokens": 110000,
      "model": "opus",
      "why": "build tools for two targets, easy to get subtly wrong",
      "effort": "high"
     },
     "tags": [],
     "check": "`make check` passes, and a test page shows the same number as Python",
     "status": "done",
     "result": {
      "prs": [
       25
      ],
      "model": "opus",
      "tokens": 150419
     }
    },
    {
     "id": "E02-S05",
     "title": "Simulate a normal day",
     "type": "feature",
     "user_story": "As Leo, I want a day played from first order to last delivery, so that I can see when each order finishes.",
     "description": "Written in Rust (D-020), following D-021, D-022 and D-025, without breakdowns: they come in E02-S08, together with days in a row, so keep room for a job that stops and for a second kind of choice. Reference: research_notes/prototype-large-factory/ (throwaway code: copy ideas, not the code): eng.py is the prototype simulator, check.py the independent rule check. The prototype let a free worker pick and let broken machines finish their job: both changed.",
     "acceptance_criteria": [
      "A one-order day finishes exactly when worked out by hand",
      "Rules checked over many random days in one test: steps stay in order; no worker, bike or machine is in two places; only skilled, present workers run a machine",
      "The same day and seed always give the same result",
      "At each choice the simulator lists the possible trios (worker, bike, machine), and what picks among them can be swapped without changing the simulator",
      "A day can be stopped at any choice, copied, and continued differently",
      "Every start, end and choice is in an event log",
      "A 200-order day with a simple rule takes under 5 ms"
     ],
     "subtasks": [],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E02-S01",
      "E02-S02",
      "E02-S03",
      "E02-S04",
      "E02-S07"
     ],
     "priority": "must",
     "size": "L",
     "estimate": {
      "tokens": 200000,
      "model": "opus",
      "why": "everything depends on it; mistakes are hard to notice",
      "effort": "high"
     },
     "tags": [],
     "check": "Simulate a day twice: identical logs, and the rule check passes",
     "status": "done",
     "result": {
      "prs": [
       26
      ],
      "model": "opus",
      "tokens": 204644
     }
    },
    {
     "id": "E02-S08",
     "title": "Break machines and send the mechanic",
     "type": "feature",
     "user_story": "As Leo, I want machines to break for 30 minutes or for days and to need a mechanic, so that the brain has real problems to solve.",
     "description": "D-023. The breakdowns of a run are drawn from the seed before it starts, never inside the simulator (D-020). The wait for a part runs on the clock, nights included (docs/data-format.md). Settle first: does the wait come before or after the mechanic's hands-on work? The factory file accepts any name for a size of breakdown: refuse unknown ones if the code looks sizes up by name.",
     "acceptance_criteria": [
      "The weld example of D-022 ends at 11:10, and the pause is in the event log",
      "A machine stays broken until a mechanic has been sent and has finished; no mechanic is in two places",
      "When several machines are broken, whatever makes the choices picks which one is repaired first",
      "During the wait for a part the mechanic can repair something else",
      "Several days run in a row: nobody starts a job or a repair between midnight and 08:00; unfinished bikes, broken machines and repairs carry over",
      "The one test over many random days now also covers breakdowns, mechanics and nights"
     ],
     "subtasks": [],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E02-S05"
     ],
     "priority": "must",
     "size": "L",
     "estimate": {
      "tokens": 200000,
      "model": "opus",
      "why": "touches the simulator, the AI or the published numbers",
      "effort": "high"
     },
     "tags": [],
     "check": "Run 3 days with a large breakdown on day 1 and follow that machine in the log",
     "status": "done",
     "result": {
      "prs": [
       28
      ],
      "model": "opus",
      "tokens": 221885
     }
    },
    {
     "id": "E02-S06",
     "title": "See a day in the terminal",
     "type": "feature",
     "user_story": "As Leo, I want one command that plays a day and says what happened, so that I can trust the simulator before there is a website.",
     "description": "On most days a bike or two finishes just after midnight, and format_time in orders.py refuses those times. `show day` does not print the colours of the orders.",
     "acceptance_criteria": [
      "It prints orders on time, how late the others were, and the busiest steps",
      "It can print the journey of one order, step by step with times and workers",
      "It lists the breakdowns: when, how long until the mechanic came, and how long the repair took"
     ],
     "subtasks": [],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E02-S05",
      "E02-S08"
     ],
     "priority": "must",
     "size": "S",
     "estimate": {
      "tokens": 60000,
      "model": "sonnet",
      "why": "well-defined feature",
      "effort": "medium"
     },
     "tags": [],
     "check": "`bikefactory run` on a sample day",
     "status": "done",
     "result": {
      "prs": [
       31
      ],
      "model": "sonnet",
      "tokens": 139321
     }
    }
   ]
  },
  {
   "id": "E03",
   "phase": "M1",
   "title": "Days, score and strong opponents",
   "goal": "Any number of days can be generated from seeds, every method is scored on the same days, and the AI has opponents that are hard to beat.",
   "showcase_value": "A win only means something against a strong opponent, on days nobody trained on.",
   "kb_refs": [
    "kb/01"
   ],
   "stories": [
    {
     "id": "E03-S01",
     "title": "Decide how hard a day is and how long a run lasts",
     "type": "decision",
     "user_story": "As Leo, I want to choose this with its consequences in front of me: How many orders, when do they arrive, how tight are their deadlines, and how many days in a row does one run last?",
     "description": "The prototype's numbers came from other rules (a free worker picked its job, machines finished their job when broken). Measure the options again with the real simulator before showing them to Leo. For Q20, a proposal to measure: train on single days that may start with unfinished bikes and machines already broken, and test and show full weeks of 5 days. The prototype's last bikes were finished after midnight; the factory now closes at midnight, so 200 orders may be too many. Seen in E02-S05: with the closest deadline first and no breakdowns, about 39 of 200 orders were unfinished at midnight on made-up days like the prototype's.",
     "acceptance_criteria": [
      "Leo sees each option with a concrete consequence, and chooses",
      "kb/04 records the choice and its Why; answered questions leave kb/03"
     ],
     "subtasks": [],
     "decision": {
      "question": "How many orders, when do they arrive, how tight are their deadlines, and how many days in a row does one run last?",
      "options": [
       {
        "label": "A) The prototype's tight days",
        "pros": "200 orders over 14 h, deadline 1.5 to 4 times the work, 10% rush: closest deadline first gets 39% on time, the tuned expert rule 88%, so there is room to improve",
        "cons": "Tuned to be interesting; must be said openly"
       },
       {
        "label": "B) Looser days (2 to 6 times the work)",
        "pros": "More comfortable factory",
        "cons": "Every good method gets 98%: nothing to learn or show"
       },
       {
        "label": "C) A mix from easy to very hard",
        "pros": "Shows where the AI helps and where it doesn't",
        "cons": "Averages are harder to read"
       }
      ],
      "recommendation": "A for training and the headline, and report B and harder days beside it so nobody can say the test was picked to win.",
      "blocks": [
       "E03-S03"
      ]
     },
     "resolves": [
      "Q5",
      "Q8",
      "Q20"
     ],
     "depends_on": [
      "E02-S08"
     ],
     "priority": "must",
     "size": "S",
     "estimate": {
      "tokens": 60000,
      "model": "opus",
      "why": "needs judgement with Leo",
      "effort": "high"
     },
     "tags": [
      "decision"
     ],
     "check": "kb/04 has the entry",
     "status": "done",
     "result": {
      "prs": [
       30
      ],
      "model": "opus"
     }
    },
    {
     "id": "E03-S02",
     "title": "Decide the score",
     "type": "decision",
     "user_story": "As Leo, I want to choose this with its consequences in front of me: What is a day's score?",
     "description": "No extra notes.",
     "acceptance_criteria": [
      "Leo sees each option with a concrete consequence, and chooses",
      "kb/04 records the choice and its Why; answered questions leave kb/03"
     ],
     "subtasks": [],
     "decision": {
      "question": "What is a day's score?",
      "options": [
       {
        "label": "A) +1 per order on time, down to −1 for one 2 h late or more; rush orders count 3 times; shown out of 100",
        "pros": "Used by the prototype; bounded, so one disaster can't hide a good day",
        "cons": "Three numbers to explain"
       },
       {
        "label": "B) Share of orders on time only",
        "pros": "One obvious number",
        "cons": "An order 1 minute late counts like one 5 hours late, so the AI abandons late orders"
       }
      ],
      "recommendation": "A for learning, and always show the plain share of orders on time next to it.",
      "blocks": [
       "E03-S04"
      ]
     },
     "resolves": [
      "Q10"
     ],
     "depends_on": [],
     "priority": "must",
     "size": "S",
     "estimate": {
      "tokens": 60000,
      "model": "opus",
      "why": "needs judgement with Leo",
      "effort": "high"
     },
     "tags": [
      "decision"
     ],
     "check": "kb/04 has the entry",
     "status": "done",
     "result": {
      "prs": [
       29
      ],
      "model": "opus"
     }
    },
    {
     "id": "E03-S03",
     "title": "Generate days from a seed",
     "type": "feature",
     "user_story": "As Leo, I want endless different days, so that the AI learns the job and not one day by heart.",
     "description": "D-028 fixes the numbers. The run ends with a morning without new orders, so the simulator must accept a day without orders. Orders need a rush flag.",
     "acceptance_criteria": [
      "The same seed always gives the same day",
      "Training, tuning and test days can never overlap, and asking for a test day during training fails",
      "Breakdowns come from the same seed: every method meets the same ones",
      "The same command can make calm and hard days (D-028), and a run of one or several days"
     ],
     "subtasks": [],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E03-S01",
      "E02-S04"
     ],
     "priority": "must",
     "size": "M",
     "estimate": {
      "tokens": 110000,
      "model": "sonnet",
      "why": "well-defined feature",
      "effort": "high"
     },
     "tags": [],
     "check": "Generate a day twice; try to train on a test day",
     "status": "done",
     "result": {
      "prs": [
       32
      ],
      "model": "opus",
      "tokens": 176275
     }
    },
    {
     "id": "E03-S04",
     "title": "Score a day",
     "type": "feature",
     "user_story": "As Leo, I want one score and a few plain numbers per day, so that two methods can be compared.",
     "description": "D-027. Remove score_example from the tiny factory file, its schema and the docs: the decided score replaces it.",
     "acceptance_criteria": [
      "A small day scored by hand gets the same score",
      "It reports orders on time, average lateness, and how busy machines and workers were",
      "It also reports how long machines were broken and how long they waited for a mechanic"
     ],
     "subtasks": [],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E03-S02",
      "E02-S05"
     ],
     "priority": "must",
     "size": "S",
     "estimate": {
      "tokens": 60000,
      "model": "sonnet",
      "why": "well-defined feature",
      "effort": "high"
     },
     "tags": [],
     "check": "Score the sample day and compare with the sum in the test",
     "status": "done",
     "result": {
      "prs": [
       33
      ],
      "model": "opus",
      "tokens": 154132
     }
    },
    {
     "id": "E03-S05",
     "title": "Add simple rules and a tuned expert rule",
     "type": "feature",
     "user_story": "As Leo, I want opponents from naive to expert, so that beating them means something.",
     "description": "Written in Rust, next to the simulator (D-020). The textbook rules only rank bikes; D-021 also needs a worker. Give the expert rule a good way to choose the worker (fastest, and keep rare skills free), or beating it means little.",
     "acceptance_criteria": [
      "Oldest first, closest deadline first, quickest first, and the expert rule from the literature (ATCS: weighs urgency, speed and paint changes) all run on the same days",
      "Every rule chooses a trio (worker, bike, machine), and all use the same simple way to choose among workers, so that the comparison is fair",
      "The expert rule's settings are tuned on tuning days only",
      "Every rule also sends the mechanic in a sensible way: the shortest repair first (changed by E03-S07; it was the machine with the most work waiting)"
     ],
     "subtasks": [],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E03-S03",
      "E03-S04"
     ],
     "priority": "must",
     "size": "M",
     "estimate": {
      "tokens": 110000,
      "model": "opus",
      "why": "well-defined feature",
      "effort": "high"
     },
     "tags": [],
     "check": "The comparison table shows the expert rule well ahead of the others",
     "status": "done",
     "result": {
      "prs": [
       34
      ],
      "model": "opus",
      "tokens": 264161
     }
    },
    {
     "id": "E03-S06",
     "title": "Compare methods fairly in one command",
     "type": "feature",
     "user_story": "As Leo, I want a table of every method on the same unseen days, so that every claim has a run behind it.",
     "description": "D-028: the headline is on normal weeks; calm and hard weeks are always reported beside it.",
     "acceptance_criteria": [
      "For each pair it gives the average difference, its margin of error and the share of days won",
      "Each run is added to results/runs.tsv with its seed, settings and commit",
      "A tie is called a tie"
     ],
     "subtasks": [],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E03-S05"
     ],
     "priority": "must",
     "size": "M",
     "estimate": {
      "tokens": 110000,
      "model": "opus",
      "why": "well-defined feature",
      "effort": "high"
     },
     "tags": [],
     "check": "`bikefactory compare` prints the table",
     "status": "done",
     "result": {
      "prs": [
       35
      ],
      "model": "opus",
      "tokens": 149729
     }
    },
    {
     "id": "E03-S07",
     "title": "Fix what the review of stage M1 found",
     "type": "chore",
     "user_story": "As a visitor, I want the README, its commands and its numbers to be true today, so that I can trust the rest.",
     "description": "Found by the review of E02 and E03 as a whole. The opponents also got a better order of repairs.",
     "acceptance_criteria": [
      "Every rule sends the mechanic to the shortest repair first, and the expert rule is tuned again",
      "\"On time\" has one definition, and breaking it fails a test",
      "Following the README leaves a clean clone",
      "The README shows the results of today, not those of the prototype"
     ],
     "subtasks": [],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E03-S06"
     ],
     "priority": "must",
     "size": "M",
     "estimate": {
      "tokens": 110000,
      "model": "opus",
      "why": "touches the published results",
      "effort": "high"
     },
     "tags": [],
     "check": "`bikefactory compare` gives the numbers of the README",
     "status": "done",
     "result": {
      "prs": [
       36
      ],
      "model": "opus",
      "tokens": 212811
     }
    }
   ]
  },
  {
   "id": "E04",
   "phase": "M2",
   "title": "The rival: a genetic algorithm",
   "goal": "A genetic algorithm learns how much each of 40 facts matters when choosing a job, and beats the expert rule on unseen days.",
   "showcase_value": "The first AI of the project: simple, fast, explainable, and so strong that the neural network has to earn its place.",
   "kb_refs": [
    "kb/01"
   ],
   "stories": [
    {
     "id": "E04-S01",
     "title": "Decide what the AI sees",
     "type": "decision",
     "user_story": "As Leo, I want to choose this with its consequences in front of me: Which facts about each possible trio (worker, bike, machine) does the AI get, and on what scale?",
     "description": "Also settle Q9: every candidate of one generation plays the same training days, and new days come each generation.",
     "acceptance_criteria": [
      "Leo sees each option with a concrete consequence, and chooses",
      "kb/04 records the choice and its Why; answered questions leave kb/03"
     ],
     "subtasks": [],
     "decision": {
      "question": "Which facts about each possible trio (worker, bike, machine) does the AI get, and on what scale?",
      "options": [
       {
        "label": "A) The prototype's 18 facts, plus facts about the worker",
        "pros": "Time left, work left, paint change, rush, queues, worker's speed; new: how rare the worker's skills are, and who else could do it. The 18 are proven to work. Also facts about each broken machine: size of the repair, work waiting for it, other machines that can do the same step",
        "cons": "Someone had to think of them"
       },
       {
        "label": "B) Raw state only, the network finds its own facts",
        "pros": "Purer machine learning",
        "cons": "Needs far more training; no genetic algorithm to compare with; harder to explain on screen"
       }
      ],
      "recommendation": "A, each on a fixed scale written in the settings. Facts with names are what lets the website explain a choice.",
      "blocks": [
       "E04-S02"
      ]
     },
     "resolves": [
      "Q7",
      "Q9"
     ],
     "depends_on": [
      "E03-S06"
     ],
     "priority": "must",
     "size": "S",
     "estimate": {
      "tokens": 60000,
      "model": "opus",
      "why": "needs judgement with Leo",
      "effort": "high"
     },
     "tags": [
      "decision"
     ],
     "check": "kb/04 has the entry",
     "status": "done",
     "result": {
      "prs": [
       37
      ],
      "model": "opus"
     }
    },
    {
     "id": "E04-S02",
     "title": "Evolve the weights",
     "type": "feature",
     "user_story": "As Leo, I want 60 candidates to compete and improve over generations, so that a good way of choosing is found without me writing it.",
     "description": "Reference: research_notes/prototype-large-factory/rl.py, part 1 (throwaway code: copy ideas, not the code).",
     "acceptance_criteria": [
      "The score on tuning days rises over the generations",
      "The same seed gives the same weights",
      "It beats the tuned expert rule on unseen days, or the result says it doesn't",
      "The best weights print as a readable list: what matters most"
     ],
     "subtasks": [],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E04-S01"
     ],
     "priority": "must",
     "size": "L",
     "estimate": {
      "tokens": 200000,
      "model": "opus",
      "why": "well-defined feature",
      "effort": "high"
     },
     "tags": [],
     "check": "Train, then `bikefactory compare`",
     "status": "done",
     "result": {
      "prs": [
       40
      ],
      "model": "opus",
      "tokens": 330768
     }
    },
    {
     "id": "E04-S03",
     "title": "Limit the space between steps",
     "type": "feature",
     "user_story": "As Leo, I want only a few bikes to fit before each step, so that one choice can cause a jam three machines further.",
     "description": "D-030: 2 places per machine of a step. Before the first step there is no limit: orders wait on paper.",
     "acceptance_criteria": [
      "A waiting area never holds more bikes than its places, except a bike whose machine broke, which is put aside there",
      "A finished bike without a place stays on its machine and blocks it; the worker is free; the bike that has been blocked the longest takes the first free place",
      "The factory can never lock up for ever, on many random weeks",
      "The report says how long machines were blocked and before which step; the journey of an order shows it too",
      "A factory file without places has no limit, and gives the same results as before"
     ],
     "subtasks": [],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E04-S02"
     ],
     "priority": "must",
     "size": "L",
     "estimate": {
      "tokens": 200000,
      "model": "opus",
      "why": "engine: mistakes are hard to notice",
      "effort": "xhigh"
     },
     "tags": [],
     "check": "`bikefactory run --week 3 --rule expert` names the worst jams",
     "status": "done",
     "result": {
      "prs": [
       41
      ],
      "model": "opus",
      "tokens": 349824
     }
    },
    {
     "id": "E04-S04",
     "title": "Teach everybody about space",
     "type": "feature",
     "user_story": "As Leo, I want every method to see full areas and blocked machines, so that the comparison is fair in the new factory.",
     "description": "The facts of D-029 get about five more. The expert rule gets two more marks: starting a bike whose next area is full costs, starting one that frees a blocked machine wins. Trial numbers are in D-030.",
     "acceptance_criteria": [
      "The expert rule and the genetic algorithm see how full the areas are, and are tuned and trained again",
      "All methods play the test weeks once with the final code, and results/runs.tsv and the README show the result",
      "It says what seeing the space is worth to each of them"
     ],
     "subtasks": [],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E04-S03"
     ],
     "priority": "must",
     "size": "L",
     "estimate": {
      "tokens": 200000,
      "model": "opus",
      "why": "touches training and the published results",
      "effort": "high"
     },
     "tags": [],
     "check": "`bikefactory compare`",
     "status": "done",
     "result": {
      "prs": [
       42
      ],
      "model": "opus",
      "tokens": 218382
     }
    }
   ]
  },
  {
   "id": "E05",
   "phase": "M2",
   "title": "The brain: a neural network that learns by reinforcement",
   "goal": "A neural network learns to run the factory from nothing, only by playing, with several goals. One short training shows that it works; the big one and the judgement come when the factory is final (E12).",
   "showcase_value": "The heart of the project: a real learning system, trained from scratch on a laptop, with its progress recorded.",
   "kb_refs": [
    "kb/01"
   ],
   "stories": [
    {
     "id": "E05-S01",
     "title": "Decide the shape of the network",
     "type": "decision",
     "user_story": "As Leo, I want to choose this with its consequences in front of me: How does the network look at a list of possible trios of any length?",
     "description": "No extra notes.",
     "acceptance_criteria": [
      "Leo sees each option with a concrete consequence, and chooses",
      "kb/04 records the choice and its Why; answered questions leave kb/03"
     ],
     "subtasks": [],
     "decision": {
      "question": "How does the network look at a list of possible trios of any length?",
      "options": [
       {
        "label": "A) Each trio is read alone, then compared with the average of the list (about 2,700 numbers)",
        "pros": "Fast, and worked in the prototype",
        "cons": "Trios do not look at each other directly"
       },
       {
        "label": "B) Attention: every trio looks at every other trio",
        "pros": "Modern (the idea behind language models), and the links between jobs make a beautiful picture of the AI thinking",
        "cons": "Slower to train; its gain is not measured yet"
       }
      ],
      "recommendation": "Measure both on the same training budget; take B if it is at least as good, because it can be shown.",
      "blocks": [
       "E05-S03"
      ]
     },
     "resolves": [],
     "depends_on": [
      "E04-S02"
     ],
     "priority": "must",
     "size": "S",
     "estimate": {
      "tokens": 60000,
      "model": "opus",
      "why": "needs judgement with Leo",
      "effort": "high"
     },
     "tags": [
      "decision"
     ],
     "check": "kb/04 has the entry",
     "status": "done",
     "result": {
      "prs": [
       43
      ],
      "model": "opus"
     }
    },
    {
     "id": "E05-S02",
     "title": "Decide how the network improves by itself",
     "type": "decision",
     "user_story": "As Leo, I want to choose this with its consequences in front of me: Which reinforcement learning method trains the network?",
     "description": "No extra notes.",
     "acceptance_criteria": [
      "Leo sees each option with a concrete consequence, and chooses",
      "kb/04 records the choice and its Why; answered questions leave kb/03"
     ],
     "subtasks": [],
     "decision": {
      "question": "Which reinforcement learning method trains the network?",
      "options": [
       {
        "label": "A) Evolution strategies: changed copies play whole weeks, the weights move towards what scored better",
        "pros": "Measured: from nothing it beats the trial's expert rule by 1.8 points in about 10 minutes; easy to show",
        "cons": "Needs about 100,000 weeks of play; says nothing about single choices"
       },
       {
        "label": "B) Practice on single choices, each played to the end",
        "pros": "A clear signal per choice",
        "cons": "Measured: no gain after 2 rounds"
       },
       {
        "label": "C) PPO, the standard method, from a library",
        "pros": "Well known to recruiters",
        "cons": "Not measured; one choice among 8,400 barely moves the score of a week"
       }
      ],
      "recommendation": "A, from nothing (D-018).",
      "blocks": [
       "E05-S05"
      ]
     },
     "resolves": [
      "Q19"
     ],
     "depends_on": [
      "E04-S01"
     ],
     "priority": "must",
     "size": "S",
     "estimate": {
      "tokens": 60000,
      "model": "opus",
      "why": "needs judgement with Leo",
      "effort": "high"
     },
     "tags": [
      "decision"
     ],
     "check": "kb/04 has the entry",
     "status": "done",
     "result": {
      "prs": [
       39
      ],
      "model": "opus"
     }
    },
    {
     "id": "E05-S09",
     "title": "Decide the goals of the network",
     "type": "decision",
     "user_story": "As Leo, I want to choose this with its consequences in front of me: Which goals does the network balance, and how?",
     "description": "Goals that can be measured today: points won (D-027), days a bike spends in the factory, minutes and paint lost to colour changes, how evenly the work is shared. With the floor (E12): way travelled and jams; with E11: money. Measure in throwaway code what each goal costs the others.",
     "acceptance_criteria": [
      "Leo sees each option with a concrete consequence, and chooses",
      "kb/04 records the choice and its Why; answered questions leave kb/03"
     ],
     "subtasks": [],
     "decision": {
      "question": "Which goals does the network balance, and how?",
      "options": [
       {
        "label": "A) One mix, fixed before training",
        "pros": "Simple; training stays as it is",
        "cons": "Another mix needs another training, and nobody sees the goals pull against each other"
       },
       {
        "label": "B) One network that is told what matters today",
        "pros": "The priorities are an input: a visitor moves a slider and the same network runs the factory differently",
        "cons": "Harder to learn; it may lose a little on the headline score, to be measured"
       },
       {
        "label": "C) A family of networks, each the best at another balance",
        "pros": "Shows the whole choice as one curve",
        "cons": "Several trainings, several files to load"
       }
      ],
      "recommendation": "B if it costs at most a tie on the headline score, otherwise A.",
      "blocks": [
       "E05-S05"
      ]
     },
     "resolves": [],
     "depends_on": [
      "E05-S01"
     ],
     "priority": "must",
     "size": "S",
     "estimate": {
      "tokens": 60000,
      "model": "opus",
      "why": "needs judgement with Leo",
      "effort": "high"
     },
     "tags": [
      "decision"
     ],
     "check": "kb/04 has the entry",
     "status": "done",
     "result": {
      "prs": [
       44
      ],
      "model": "opus"
     }
    },
    {
     "id": "E05-S03",
     "title": "Let a network run the factory",
     "type": "feature",
     "user_story": "As Leo, I want the neural network to be the central brain, for bikes and for the mechanic, so that it can be trained and shown.",
     "description": "Python makes and changes the numbers of the network, Rust plays (D-018, D-020). The shape is D-031.",
     "acceptance_criteria": [
      "The order in which trios are listed never changes the choice",
      "The network runs in Rust only, in training too, and makes the same choices in Python and in the browser build",
      "A whole day takes under 50 ms",
      "The same network also chooses which broken machine the mechanic repairs first"
     ],
     "subtasks": [],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E05-S01",
      "E04-S04"
     ],
     "priority": "must",
     "size": "M",
     "estimate": {
      "tokens": 110000,
      "model": "opus",
      "why": "well-defined feature",
      "effort": "high"
     },
     "tags": [],
     "check": "Run a day with an untrained network: it works, badly",
     "status": "done",
     "result": {
      "prs": [
       46
      ],
      "model": "opus",
      "tokens": 274972
     }
    },
    {
     "id": "E05-S05",
     "title": "Learn from nothing",
     "type": "feature",
     "user_story": "As Leo, I want the network to learn only by running the factory, so that everything it knows is its own.",
     "description": "Evolution strategies (D-018). In the trial: 16 units, 60 pairs of changed copies, 3 weeks each, 150 generations, about 14 minutes. One short training only (D-032): it proves that the network learns; the big one is E12-S07. Uses the fast play of many weeks built in E04-S02. Keep the best generation on tuning weeks. Every generation is saved, for the website. First step: `play_many` takes a number of cores and gives back a few numbers per week (score, share on time, hours in the factory, colour changes), so that `compare` and `tune` can use it too.",
     "acceptance_criteria": [
      "The score on tuning weeks rises from that of a random network to above the expert rule, or the result says it doesn't",
      "Each goal of D-033 is shown at each step, not only the headline score (that a priority improves its goal was asked here first; it failed, and moved to E12-S06)",
      "Training can be stopped and resumed",
      "Every round saves the network and its scores, so the website can replay the learning",
      "Training can continue later from the best network, for example with new kinds of days, without starting again",
      "Same seed, same network, whatever the number of cores",
      "Training leaves the computer usable: the number of cores can be chosen, and it runs at low priority"
     ],
     "subtasks": [],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E05-S02",
      "E05-S03",
      "E05-S09"
     ],
     "priority": "must",
     "size": "L",
     "estimate": {
      "tokens": 200000,
      "model": "opus",
      "why": "the hardest story of the project",
      "effort": "xhigh"
     },
     "tags": [],
     "check": "Train and watch the score per round",
     "status": "done",
     "result": {
      "prs": [
       47
      ],
      "model": "opus",
      "tokens": 362057
     }
    },
    {
     "id": "E05-S06",
     "title": "Watch it train live",
     "type": "feature",
     "user_story": "As Leo, I want to see the AI improve while it trains, so that learning is something I can watch.",
     "description": "No extra notes.",
     "acceptance_criteria": [
      "A local page shows the score rising, with lines for the expert rule and the genetic algorithm",
      "It updates while training runs and can be opened on a finished run"
     ],
     "subtasks": [],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E05-S05"
     ],
     "priority": "must",
     "size": "M",
     "estimate": {
      "tokens": 110000,
      "model": "sonnet",
      "why": "well-defined feature",
      "effort": "medium"
     },
     "tags": [],
     "check": "Start training and open the page",
     "status": "done",
     "result": {
      "prs": [
       52
      ],
      "model": "opus",
      "tokens": 195165
     }
    }
   ]
  },
  {
   "id": "E12",
   "phase": "M3",
   "title": "The floor: every metre counts",
   "goal": "The factory stands on a map with limited room. Bikes travel from machine to machine, each model by its own route, and a full waiting area blocks the machine before it. Then everybody is trained once more, and judged by points; the judgement by profit is in E11.",
   "showcase_value": "Explains at a glance why running a factory is hard: a choice at one machine causes a jam three machines further.",
   "kb_refs": [
    "kb/04 D-030"
   ],
   "stories": [
    {
     "id": "E12-S01",
     "title": "Measure what makes a floor interesting",
     "type": "research",
     "user_story": "As Leo, I want numbers before we build, so that we only add rules that change who wins.",
     "description": "Throwaway code, like the test of limited waiting space (D-030), but without training any network (D-032): the expert rule is tuned again in a few minutes and that is enough to see whether a rule of the floor matters.",
     "acceptance_criteria": [
      "For travel time, a limited number of carts and one extra machine at each step: the score of the simple rules and of the expert rule, tuned again, on weeks they have not seen, with margins of error",
      "It says which of them hardly change anything, and those are dropped from the plan",
      "A layout made by hand and a bad one are compared, so that we know what a good place is worth"
     ],
     "subtasks": [],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E04-S02"
     ],
     "priority": "must",
     "size": "M",
     "estimate": {
      "tokens": 110000,
      "model": "opus",
      "why": "its result decides what gets built",
      "effort": "high"
     },
     "tags": [],
     "check": "A table with one line per rule tried",
     "status": "done",
     "result": {
      "prs": [
       48
      ],
      "model": "opus",
      "tokens": 225375
     }
    },
    {
     "id": "E12-S02",
     "title": "Decide how bikes travel",
     "type": "decision",
     "user_story": "As Leo, I want to choose this with its consequences in front of me: Who or what moves a bike to its next machine?",
     "description": "No extra notes.",
     "acceptance_criteria": [
      "Leo sees each option with a concrete consequence, and chooses",
      "kb/04 records the choice and its Why; answered questions leave kb/03"
     ],
     "subtasks": [],
     "decision": {
      "question": "Who or what moves a bike to its next machine?",
      "options": [
       {
        "label": "A) It just takes time",
        "pros": "Simple and fast to simulate; a bad layout already costs time",
        "cons": "Nothing gets stuck on the way, so there is less to watch"
       },
       {
        "label": "B) A few carts carry them",
        "pros": "Carts become scarce when it is busy: real, visible, and a good reason to put machines close together",
        "cons": "The brain gets a third kind of choice (which bike the cart fetches first), so training is slower"
       },
       {
        "label": "C) The worker pushes it to the next machine",
        "pros": "No new vehicle, and it links people and places",
        "cons": "Workers are already the limit; it could drown every other choice"
       }
      ],
      "recommendation": "B if E12-S01 shows that carts change the result, otherwise A. With B, a simple rule (the longest wait first) sends the carts at first.",
      "blocks": [
       "E12-S05"
      ]
     },
     "resolves": [],
     "depends_on": [
      "E12-S01"
     ],
     "priority": "must",
     "size": "S",
     "estimate": {
      "tokens": 60000,
      "model": "opus",
      "why": "needs judgement with Leo",
      "effort": "high"
     },
     "tags": [
      "decision"
     ],
     "check": "kb/04 has the entry",
     "status": "done",
     "result": {
      "prs": [
       49
      ],
      "model": "opus"
     }
    },
    {
     "id": "E12-S03",
     "title": "Decide what the map is",
     "type": "decision",
     "user_story": "As Leo, I want to choose this with its consequences in front of me: How exact is the map of the factory?",
     "description": "No extra notes.",
     "acceptance_criteria": [
      "Leo sees each option with a concrete consequence, and chooses",
      "kb/04 records the choice and its Why; answered questions leave kb/03"
     ],
     "subtasks": [],
     "decision": {
      "question": "How exact is the map of the factory?",
      "options": [
       {
        "label": "A) Only distances between machines",
        "pros": "Quick: a table of minutes",
        "cons": "Nothing to draw, and no reason why a machine doesn't fit"
       },
       {
        "label": "B) A grid of squares",
        "pros": "Machines, waiting areas, aisles and doors take squares; easy to draw, to check and to rearrange with a mouse",
        "cons": "Less exact than a real plan"
       },
       {
        "label": "C) Free positions in metres",
        "pros": "Closest to a real factory plan",
        "cons": "Overlaps, paths and turning machines become a project of their own"
       }
      ],
      "recommendation": "B: the simulator, the brain and the visitor all understand the same squares.",
      "blocks": [
       "E12-S04"
      ]
     },
     "resolves": [],
     "depends_on": [
      "E12-S01"
     ],
     "priority": "must",
     "size": "S",
     "estimate": {
      "tokens": 60000,
      "model": "opus",
      "why": "needs judgement with Leo",
      "effort": "high"
     },
     "tags": [
      "decision"
     ],
     "check": "kb/04 has the entry",
     "status": "done",
     "result": {
      "prs": [
       50
      ],
      "model": "opus"
     }
    },
    {
     "id": "E12-S04",
     "title": "Put the factory on a map",
     "type": "feature",
     "user_story": "As Leo, I want every machine, waiting area and aisle to have a place, so that room becomes something you can run out of.",
     "description": "The map lives in the factory file (D-008). The tiny factory gets one too, to check by hand.",
     "acceptance_criteria": [
      "`bikefactory show floor` draws the map as text",
      "Two things on the same place, a machine nobody can reach or one outside the walls is refused with the reason",
      "The distance between any two machines follows the aisles, and an example worked out by hand gives the same",
      "Moving a machine in the file is enough to get another factory; no code changes"
     ],
     "subtasks": [],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E12-S03"
     ],
     "priority": "must",
     "size": "L",
     "estimate": {
      "tokens": 200000,
      "model": "opus",
      "why": "every later story stands on it",
      "effort": "high"
     },
     "tags": [],
     "check": "`bikefactory show floor`",
     "status": "done",
     "result": {
      "prs": [
       51
      ],
      "model": "opus",
      "tokens": 190951
     }
    },
    {
     "id": "E12-S05",
     "title": "Send bikes through the factory",
     "type": "feature",
     "user_story": "As Leo, I want bikes to travel to their next machine and wait where there is room, so that jams happen for real reasons.",
     "description": "D-035 says how: 4 carts, nearest first, a kept place in the next area, the way counts in the deadline. The rules that were tried, and the traps, are in research_notes/floor. Each model already has its own route and skips steps: those bikes really drive past the machines they skip. Check the number of carts again: small changes of pace or distance move the point where the factory collapses.",
     "acceptance_criteria": [
      "A bike goes only to the steps its model needs, and the way there takes time that follows the map",
      "A waiting area never holds more than its places; when it is full, the finished bike stays on its machine and blocks it, until a place gets free",
      "The factory can never lock up for ever, on many random weeks and layouts",
      "The report shows the way travelled, how busy the carts were, the minutes lost to blocked machines, and the three worst jams",
      "Same input and same seed, same result",
      "A factory file without a map or carts gives the same results as before"
     ],
     "subtasks": [],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E12-S02",
      "E12-S04"
     ],
     "priority": "must",
     "size": "L",
     "estimate": {
      "tokens": 200000,
      "model": "opus",
      "why": "engine: mistakes are hard to notice",
      "effort": "xhigh"
     },
     "tags": [],
     "check": "`bikefactory run --week 3` names the worst jams",
     "status": "done",
     "result": {
      "prs": [
       53
      ],
      "model": "opus",
      "tokens": 338988
     }
    },
    {
     "id": "E12-S06",
     "title": "Teach everybody the new floor",
     "type": "feature",
     "user_story": "As Leo, I want every method to know about room and distance, so that the comparison stays fair.",
     "description": "The facts of D-029 get a few more. The expert rule gets them too, otherwise the win would be rigged. No long training here (D-032): that is E12-S07. Train in this order: tune, genetic, network (the network's commands load the genetic algorithm and refuse one made for other facts). Weeks 2001 to 2300 led to D-033, so use others to judge a new idea.",
     "acceptance_criteria": [
      "The expert rule may use room and distance, sends the mechanic first where most machines are blocked (D-026), and is tuned again",
      "The genetic algorithm and the network see the same new facts, and a short training shows that both still learn",
      "A factory without a map gives the same results as before, except that the expert rule repairs in its new order",
      "Quick orders is gone, and the main training is for points only (D-033)"
     ],
     "subtasks": [],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E12-S05",
      "E05-S05"
     ],
     "priority": "must",
     "size": "L",
     "estimate": {
      "tokens": 200000,
      "model": "opus",
      "why": "touches training and the published results",
      "effort": "high"
     },
     "tags": [],
     "check": "`bikefactory run --week 3 --rule expert` on the map",
     "status": "done",
     "result": {
      "prs": [
       54
      ],
      "model": "opus",
      "tokens": 219295
     }
    },
    {
     "id": "E12-S09",
     "title": "Teach the network to save paint",
     "type": "feature",
     "user_story": "As Leo, I want a slider for saving paint that really works, so that a visitor can change what the AI cares about.",
     "description": "D-033: a second, short learning step after the main training. Only the 16 numbers of the paint priority learn, everything else is frozen. One minute of it saved 9 colour changes in throwaway code.",
     "acceptance_criteria": [
      "With the slider at 0 the network plays exactly as before the second step",
      "With it at 1 it clearly saves colour changes, on weeks that nobody practised or judged on, with its cost in points and a margin of error",
      "The page of the training or the command says what the slider costs and brings; if the effect is too small to see, the slider goes"
     ],
     "subtasks": [],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E12-S06"
     ],
     "priority": "must",
     "size": "M",
     "estimate": {
      "tokens": 130000,
      "model": "opus",
      "effort": "high",
      "why": "touches training"
     },
     "tags": [],
     "check": "`bikefactory compare` with the network at both ends of the slider",
     "status": "done",
     "result": {
      "prs": [
       55
      ],
      "model": "opus",
      "tokens": 244056
     }
    },
    {
     "id": "E12-S07",
     "title": "Train once, and judge honestly",
     "type": "test",
     "user_story": "As Leo, I want one big training when the factory is final, and to know if the network really wins, so that the README tells the truth.",
     "description": "D-032: one session, started once, that trains everybody. D-028: the headline is on normal weeks; calm and hard weeks are always reported beside it. Today every training writes its best network to data/network.json, so the last one wins: here the middle one must. D-037 fixes how it is judged. `train genetic` can't be stopped and resumed yet.",
     "acceptance_criteria": [
      "One command trains 5 networks and 5 genetic algorithms, one after the other, can be stopped and resumed, and leaves the computer usable",
      "The middle result and the spread are reported, never the best one",
      "All play 300 or more test weeks of each kind once, after everything is final",
      "The report says plainly win, tie or loss against the genetic algorithm and the expert rule",
      "It says what the slider for saving paint costs and brings on the 5 networks (D-033)",
      "The report shows the score of all 5 networks before learning, not only of a lucky one, and the course of the middle training is kept in the repository, so that anybody can watch it again"
     ],
     "subtasks": [],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E12-S06",
      "E12-S09"
     ],
     "priority": "must",
     "size": "L",
     "estimate": {
      "tokens": 200000,
      "model": "opus",
      "why": "the published result",
      "effort": "xhigh"
     },
     "tags": [],
     "check": "Read the generated report",
     "status": "done",
     "result": {
      "prs": [
       61
      ],
      "model": "opus"
     }
    },
    {
     "id": "E12-S08",
     "title": "Decide the headline",
     "type": "decision",
     "user_story": "As Leo, I want to choose this with its consequences in front of me: Given E12-S07, what does the project claim?",
     "description": "No extra notes.",
     "acceptance_criteria": [
      "Leo sees each option with a concrete consequence, and chooses",
      "kb/04 records the choice and its Why; answered questions leave kb/03"
     ],
     "subtasks": [],
     "decision": {
      "question": "Given E12-S07, what does the project claim?",
      "options": [
       {
        "label": "A) The network wins: it is the star",
        "pros": "Clean story",
        "cons": "Only if the margin of error excludes a tie on most seeds"
       },
       {
        "label": "B) It ties with the genetic algorithm: both clearly beat the expert rule",
        "pros": "Honest and still strong against the expert rule",
        "cons": "Needs a good explanation"
       },
       {
        "label": "C) Train longer or change the network first",
        "pros": "May turn a tie into a win",
        "cons": "Costs time; agree a limit before starting"
       }
      ],
      "recommendation": "Follow the numbers. The prototype points to B. If the real one ties too, spend one limited try on C, then publish what is true.",
      "blocks": [
       "E08-S01"
      ]
     },
     "resolves": [
      "Q6"
     ],
     "depends_on": [
      "E12-S07"
     ],
     "priority": "must",
     "size": "S",
     "estimate": {
      "tokens": 60000,
      "model": "opus",
      "why": "needs judgement with Leo",
      "effort": "high"
     },
     "tags": [
      "decision"
     ],
     "check": "kb/04 has the entry",
     "status": "done",
     "result": {
      "prs": [
       64
      ],
      "model": "opus"
     }
    }
   ]
  },
  {
   "id": "E11",
   "phase": "M3",
   "title": "The money: the brain plays for profit",
   "goal": "Everything the factory earns and spends is counted, so that Leo and visitors see whether it is profitable, why, and what would make it more so.",
   "showcase_value": "Turns 'more bikes on time' into the number every company cares about: profit.",
   "kb_refs": [
    "kb/04 D-045",
    "kb/04 D-046"
   ],
   "stories": [
    {
     "id": "E11-S01",
     "title": "Decide what money is counted and how",
     "type": "decision",
     "user_story": "As Leo, I want to choose this with its consequences in front of me: Which money goes in and out, and how detailed is it?",
     "description": "No extra notes.",
     "acceptance_criteria": [
      "Leo sees each option with a concrete consequence, and chooses",
      "kb/04 records the choice and its Why; answered questions leave kb/03"
     ],
     "subtasks": [],
     "decision": {
      "question": "Which money goes in and out, and how detailed is it?",
      "options": [
       {
        "label": "A) Money that changes with the day: sales, late penalties, materials, wages, energy, repairs",
        "pros": "Shows directly what the brain's choices earn or cost",
        "cons": "Not the whole factory: it can look profitable when it isn't"
       },
       {
        "label": "B) Everything: A, plus rent, wear of the machines, insurance, storage, delivery, office costs, loan interest and taxes, spread per day",
        "pros": "The true answer to 'are we profitable?'",
        "cons": "About 15 numbers to find and defend, all invented or taken from public averages"
       },
       {
        "label": "C) B, plus cash over time: invoices paid late, loans, buying machines",
        "pros": "A small business simulator",
        "cons": "A project of its own"
       }
      ],
      "recommendation": "B: Leo asked for all the money. Show the costs that choices can change apart from the fixed ones, so that it stays easy to read.",
      "blocks": [
       "E11-S02"
      ]
     },
     "resolves": [],
     "depends_on": [],
     "priority": "should",
     "size": "S",
     "estimate": {
      "tokens": 60000,
      "model": "opus",
      "why": "needs judgement with Leo",
      "effort": "high"
     },
     "tags": [
      "decision"
     ],
     "check": "kb/04 has the entry",
     "status": "done",
     "result": {
      "prs": [
       64
      ],
      "model": "opus"
     }
    },
    {
     "id": "E11-S02",
     "title": "Describe all the money in one file",
     "type": "feature",
     "user_story": "As Leo, I want every price and cost in one readable file with where it comes from, so that I can check and change them.",
     "description": "D-045 has the list and the size of the numbers. The numbers go in data/factory.json (D-008), so that a file with money is still one factory. The tiny factory gets round numbers that can be worked out by hand.",
     "acceptance_criteria": [
      "In: the price of each bike model, and what a rush order pays on top",
      "Out, changed by choices: materials, late penalties, paint thrown away at a colour change, energy, repair parts, work after the shift",
      "Out, whatever happens: wages, rent, wear of the machines, insurance and office",
      "Each number says if it is invented or where it was found; the currency is in the file",
      "A missing or impossible number is refused with the reason"
     ],
     "subtasks": [],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E11-S01"
     ],
     "priority": "must",
     "size": "M",
     "estimate": {
      "tokens": 110000,
      "model": "opus",
      "why": "touches the simulator, the AI or the published numbers",
      "effort": "high"
     },
     "tags": [],
     "check": "`bikefactory show money`",
     "status": "done",
     "result": {
      "prs": [
       65
      ],
      "model": "opus"
     }
    },
    {
     "id": "E11-S03",
     "title": "Work out the profit of a run",
     "type": "feature",
     "user_story": "As Leo, I want to see what the factory earned and spent, so that I know if it is profitable.",
     "description": "Worked out in Rust, because training needs it for every week played. The browser gets it too. Profit does not change how anybody plays yet: play stays the same, event for event.",
     "acceptance_criteria": [
      "A small day worked out by hand gives the same profit",
      "The report shows sales, each kind of cost, and the profit per day, per bike and per model",
      "Every amount can be traced to what happened in the event log, and nothing is counted twice",
      "It says how many bikes a day are needed to stop losing money"
     ],
     "subtasks": [],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E11-S02"
     ],
     "priority": "must",
     "size": "L",
     "estimate": {
      "tokens": 200000,
      "model": "opus",
      "why": "touches the simulator, the AI or the published numbers",
      "effort": "high"
     },
     "tags": [],
     "check": "`bikefactory money` on a week",
     "status": "done",
     "result": {
      "prs": [
       67
      ],
      "model": "opus",
      "tokens": 189000
     }
    },
    {
     "id": "E11-S04",
     "title": "Decide what the brain aims for",
     "type": "decision",
     "user_story": "As Leo, I want to choose this with its consequences in front of me: Does the network aim for bikes on time, or for profit?",
     "description": "No extra notes.",
     "acceptance_criteria": [
      "Leo sees each option with a concrete consequence, and chooses",
      "kb/04 records the choice and its Why; answered questions leave kb/03"
     ],
     "subtasks": [],
     "decision": {
      "question": "Does the network aim for bikes on time, or for profit?",
      "options": [
       {
        "label": "A) Keep bikes on time, and report the profit",
        "pros": "Nothing to train again",
        "cons": "The brain may choose something expensive without knowing"
       },
       {
        "label": "B) Aim for profit; late penalties make lateness cost money",
        "pros": "The real goal of a factory, in one number",
        "cons": "It may let a cheap bike be late to earn more; must be trained again"
       },
       {
        "label": "C) Train both and compare them",
        "pros": "Shows a real dilemma: happy customers or more money",
        "cons": "Two trainings and one more thing to explain"
       }
      ],
      "recommendation": "C: the difference between the two brains is the most interesting result of this epic.",
      "blocks": [
       "E11-S05"
      ]
     },
     "resolves": [],
     "depends_on": [],
     "priority": "should",
     "size": "S",
     "estimate": {
      "tokens": 60000,
      "model": "opus",
      "why": "needs judgement with Leo",
      "effort": "high"
     },
     "tags": [
      "decision"
     ],
     "check": "kb/04 has the entry",
     "status": "done",
     "result": {
      "prs": [
       64
      ],
      "model": "opus"
     }
    },
    {
     "id": "E11-S05",
     "title": "Train once more, for profit, and judge honestly",
     "type": "feature",
     "user_story": "As Leo, I want to know what a brain that thinks about money earns, so that its value is an amount of money.",
     "description": "As E12-S07 (train all, publish, judge), with profit as the goal (D-046) and new test weeks. The rules of D-037 stay, except that the headline is money. It comes when the product is finished; Claude tells Leo that it is ready, and Leo starts it (D-032). It turns all the choices on. No rule answers for the network (D-052). To keep learning and permission apart, the methods of E15-S04 also play with the new choices answered by the rule by hand (D-046). The report also says what aiming for profit costs in bikes on time, against the networks of E12-S07. For the best purchase of `bikefactory advice` it also says what training again for the new factory adds (left out of E13-S05, because nothing was to be trained). Look again at when a training hardly gets better any more (`still_learns` in rust/src/training.rs, PR 150): less than 1% in 30 generations comes from 12 trainings, and only one was for profit.",
     "acceptance_criteria": [
      "10 networks and 10 genetic algorithms, the same practice, judged once on test weeks nobody has played",
      "The report says plainly win, tie or loss in profit against the genetic algorithm and the expert rule, with the margin of error, and shows bikes on time beside it",
      "The genetic algorithm and the expert rule also know the money: they are tuned for profit, so the comparison is fair",
      "On fresh tuning weeks it says what each new choice brings to each method, and how the network's own answers compare with the rule by hand, also when they are worse",
      "The published methods, the website and the training room fit together, and the website has a week in which an express part comes"
     ],
     "subtasks": [],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E15-S04",
      "E11-S03",
      "E15-S06",
      "E15-S07",
      "E15-S08",
      "E15-S09",
      "E15-S10",
      "E15-S05",
      "E07-S02",
      "E06-S09",
      "E18-S02",
      "E13-S04",
      "E19-S02",
      "E20-S01",
      "E21-S02",
      "E21-S03",
      "E20-S03",
      "E18-S11",
      "E20-S04",
      "E21-S05"
     ],
     "priority": "must",
     "size": "L",
     "estimate": {
      "tokens": 200000,
      "model": "opus",
      "why": "touches the simulator, the AI or the published numbers",
      "effort": "high"
     },
     "tags": [],
     "check": "Read the new comparison table",
     "status": "todo"
    },
    {
     "id": "E11-S06",
     "title": "Show the money on the website",
     "type": "feature",
     "user_story": "As a visitor, I want to watch the money during the day, so that I understand what a choice costs.",
     "description": "No extra notes.",
     "acceptance_criteria": [
      "The profit so far moves with the day, with what came in and what went out",
      "Clicking an amount shows what it is made of",
      "A what-if shows its cost in money, for example a machine broken for two days"
     ],
     "subtasks": [],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E11-S03",
      "E16-S02"
     ],
     "priority": "must",
     "size": "L",
     "estimate": {
      "tokens": 200000,
      "model": "opus",
      "why": "touches the simulator, the AI or the published numbers",
      "effort": "high"
     },
     "tags": [],
     "check": "Break a machine for two days and read what it costs",
     "status": "done",
     "result": {
      "prs": [
       70
      ],
      "model": "opus",
      "tokens": 314000
     }
    },
    {
     "id": "E11-S08",
     "title": "Make every late hour count",
     "type": "feature",
     "user_story": "As Leo, I want a late bike to cost something from the first minute, so that the brain does not play with a few minutes.",
     "description": "D-049. The number stays in the factory file. Results that are quoted in the README and kb/05 are worked out again.",
     "acceptance_criteria": [
      "A bike that is 1 minute late costs 5% of its price, 61 minutes 10%, never more than 50%",
      "The command, the page and Rust say the same to the cent, also while the day plays",
      "A profit that is quoted anywhere is the new one"
     ],
     "subtasks": [],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E11-S06"
     ],
     "priority": "must",
     "size": "S",
     "estimate": {
      "tokens": 60000,
      "model": "opus",
      "why": "engine: mistakes are hard to notice",
      "effort": "xhigh"
     },
     "tags": [],
     "check": "`bikefactory money --week 3 --rule network --order ...` on a late order",
     "status": "done",
     "result": {
      "prs": [
       73
      ],
      "model": "opus"
     }
    }
   ]
  },
  {
   "id": "E15",
   "phase": "M3",
   "title": "A factory that changes itself",
   "goal": "When something goes wrong or the factory falls behind, the brain can do what a real factory can: refuse an order, convert a machine, pay for an express part, and whatever else a measurement shows to matter.",
   "showcase_value": "The AI does more than sort jobs: it rebuilds the floor to make money, and you see it happen.",
   "kb_refs": [
    "kb/04 D-042",
    "kb/04 D-046",
    "kb/04 D-050"
   ],
   "stories": [
    {
     "id": "E15-S01",
     "title": "Measure which changes are worth it",
     "type": "research",
     "user_story": "As Leo, I want to know which changes of the factory really earn money, so that we build those and not others.",
     "description": "Throwaway code, as for the floor (research_notes/floor). Large breakdowns are where converting should pay.",
     "acceptance_criteria": [
      "Converting a machine to another step, moving one, and refusing orders are each tried in the simulator, on tuning weeks, with the margin of error",
      "It says how much each is worth and when, with one example told as a story",
      "It says how often the brain should be asked, and what that costs in training time",
      "A clear recommendation, with prices and minutes for each change"
     ],
     "subtasks": [],
     "decision": null,
     "resolves": [],
     "depends_on": [],
     "priority": "must",
     "size": "M",
     "estimate": {
      "tokens": 110000,
      "model": "opus",
      "why": "easy to fool ourselves",
      "effort": "xhigh"
     },
     "tags": [],
     "check": "research_notes/layout/README.md",
     "status": "done",
     "result": {
      "prs": [
       71
      ],
      "model": "opus",
      "tokens": 99000
     }
    },
    {
     "id": "E15-S02",
     "title": "Convert a machine to another step",
     "type": "feature",
     "user_story": "As a visitor, I want the brain to turn one machine into another when that helps, so that a breakdown is not only waited out.",
     "description": "D-048 says which machines, when it is offered, the minutes and the cost; research_notes/layout has the measurements. Built after E15-S03. Switched off in data/factory.json until E15-S04. Moving a machine is not built: it earns nothing.",
     "acceptance_criteria": [
      "Which machines can become which, the minutes and the cost are in the factory file; a paint booth can't become a welding table",
      "The machine stands still while it is converted, somebody does the work, it costs money, and the log says so",
      "The brain chooses it among the other choices, and may choose to do nothing",
      "The checker of the rules (tests/rule_check.py) knows the new rule, over many random days",
      "Without conversions in the file, play is the same as before, event for event"
     ],
     "subtasks": [],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E15-S03"
     ],
     "priority": "must",
     "size": "L",
     "estimate": {
      "tokens": 200000,
      "model": "opus",
      "why": "engine: mistakes are hard to notice",
      "effort": "xhigh"
     },
     "tags": [],
     "check": "`bikefactory run --week N` names the conversions",
     "status": "done",
     "result": {
      "prs": [
       77
      ],
      "model": "opus",
      "tokens": 327000
     }
    },
    {
     "id": "E15-S03",
     "title": "Refuse an order that would lose money",
     "type": "feature",
     "user_story": "As Leo, I want the brain to sell fewer bikes when that earns more, so that it runs a business and not only a queue.",
     "description": "D-048, and \"What I would build\" in research_notes/layout/README.md: what the brain should see, and the rule by hand for the expert rule. Switched off in data/factory.json until E15-S04, so that the published methods still fit the factory.",
     "acceptance_criteria": [
      "An order can be refused when it arrives; a refused order brings no money, and no penalty beyond what the file says",
      "The report says how many were refused and what that did to the profit",
      "Bikes on time count accepted orders, and the refused ones are always shown beside it"
     ],
     "subtasks": [],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E11-S08",
      "E15-S01"
     ],
     "priority": "must",
     "size": "M",
     "estimate": {
      "tokens": 110000,
      "model": "opus",
      "why": "engine: mistakes are hard to notice",
      "effort": "xhigh"
     },
     "tags": [],
     "check": "`bikefactory run --week N` counts the refused orders",
     "status": "done",
     "result": {
      "prs": [
       75
      ],
      "model": "opus",
      "tokens": 320000
     }
    },
    {
     "id": "E15-S04",
     "title": "Teach the AI the new choices",
     "type": "feature",
     "user_story": "As Leo, I want every method to play for profit with all the choices, so that the comparison is fair.",
     "description": "Switches on in data/factory.json: refusing, converting, 220 orders a day (D-048, D-049). New facts for conversions, refusals and money (D-029 says how facts are chosen). One short training only, to show that it learns (D-032). The website and the training room get the new network, so that everything fits together again. The slider for saving paint (D-033) goes if it has no use left.",
     "acceptance_criteria": [
      "The network and the genetic algorithm learn for profit (D-046)",
      "The expert rule gets a sensible way to convert and to refuse, tuned on tuning weeks",
      "One short training from nothing earns more than the network of E12-S07 on the same tuning weeks, with the margin of error, or the report says plainly that it does not",
      "It says how much of the gain comes from conversions and from refusals, measured by forbidding them",
      "It says how many accepted orders are late, and how many cheap bikes wait 10 hours or more (D-046, D-049)",
      "If the network does not learn to convert, the simple rule does it for every method, and that is said"
     ],
     "subtasks": [],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E15-S02",
      "E15-S03"
     ],
     "priority": "must",
     "size": "L",
     "estimate": {
      "tokens": 200000,
      "model": "opus",
      "why": "touches the simulator, the AI or the published numbers",
      "effort": "xhigh"
     },
     "tags": [],
     "check": "`bikefactory compare --pool tuning` shows profit",
     "status": "done",
     "result": {
      "prs": [
       80
      ],
      "model": "opus",
      "tokens": 341000
     }
    },
    {
     "id": "E15-S05",
     "title": "Say what to do next",
     "type": "feature",
     "user_story": "As a factory owner, I want to ask 'this is what I have, what can I do next?', so that the simulator is useful to me.",
     "description": "D-056, step 3: the advice for the factory that was described. It tries one change at a time in the simulator: a machine converted for good, one more worker able to do a step, one more cart, one more machine. Not learning, but measuring; E13 later lets the brain buy. What was measured and does not pay (overtime, Saturdays, temporary workers, another firm: research_notes/choices) is worth a line too, and so is what does for good: a third mechanic from 12:00 to 20:00 brings $1,904 a week and costs $1,440. Also one person fewer at a step and shift, when there are too few orders for long (Leo, D-072): how many are needed, never who (D-064). The search is there in rust/src/advice.rs (E13-S05), for machines only. It never plays by itself, so Web Workers can share the runs. Add conversions, one more or one fewer person and a cart as more kinds of `Try`, and call the command `advice`, which exists.",
     "acceptance_criteria": [
      "One command and one panel on the page list the best changes, each with the extra profit a week and its margin of error",
      "Changes that don't clearly pay are said not to",
      "Each comes with one plain sentence: why it helps"
     ],
     "subtasks": [],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E15-S10",
      "E13-S05"
     ],
     "priority": "must",
     "size": "M",
     "estimate": {
      "tokens": 110000,
      "model": "opus",
      "why": "well-defined feature",
      "effort": "high"
     },
     "tags": [],
     "check": "`bikefactory advise`",
     "status": "todo"
    },
    {
     "id": "E15-S06",
     "title": "Pay for an express part",
     "type": "feature",
     "user_story": "As Leo, I want the brain to pay more for a part that comes sooner, so that a broken paint booth does not ruin a week.",
     "description": "D-051, measured in research_notes/choices. $1,500 more and the part is there after 6 hours. Asked once, when the machine breaks, only if the other machines of the step can't do the usual work alone and at least an opening hour is won (0.55 times a week; yes is right about once in 11 weeks). By hand: yes if no other machine can be converted to this step, which means paint booths. Since orders can be refused, a paint booth broken for 46 hours costs about $12,700, no longer $37,800.",
     "acceptance_criteria": [
      "When a machine breaks for long, the brain chooses between the usual part and an express one, with their prices and hours in the factory file",
      "It is worth it for some steps and not for others, so it is a real choice, measured on tuning weeks",
      "Every method gets the choice, and the page shows that an express part was ordered and what it cost"
     ],
     "subtasks": [],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E15-S04",
      "E15-S07"
     ],
     "priority": "must",
     "size": "M",
     "estimate": {
      "tokens": 110000,
      "model": "opus",
      "why": "well-defined feature",
      "effort": "high"
     },
     "tags": [],
     "check": "`bikefactory run --week N` names the express parts",
     "status": "done",
     "result": {
      "prs": [
       81
      ],
      "model": "opus",
      "tokens": 339000
     }
    },
    {
     "id": "E15-S07",
     "title": "Measure what else a real factory would do",
     "type": "research",
     "user_story": "As Leo, I want the factory to be able to do what a real one can, so that its advice would be useful in real life.",
     "description": "Leo: 'be realistic for everything a factory could be able to do' (D-050). Throwaway code, as E15-S01. Candidates: express parts, overtime, temporary workers, another firm that does a step while its machines are broken, servicing a machine before it breaks, promising a later delivery. Buying machines is E13. Measure in the factory of E15-S04: 220 orders, refusing and converting allowed.",
     "acceptance_criteria": [
      "A list of what a real factory of this size does when it is short of machines, people or time, with realistic prices, and which of it our factory can't do yet",
      "Each candidate that fits this simulator is tried with a simple rule by hand, on tuning weeks, on top of refusing and converting, with the margin of error",
      "It says for each one whether it is a real choice (right in some weeks and wrong in others), how often it is asked, and what it costs to build",
      "A clear recommendation: which ones to build before the final training, in which order"
     ],
     "subtasks": [],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E15-S02"
     ],
     "priority": "must",
     "size": "M",
     "estimate": {
      "tokens": 110000,
      "model": "opus",
      "why": "easy to fool ourselves",
      "effort": "xhigh"
     },
     "tags": [],
     "check": "research_notes/choices/README.md",
     "status": "done",
     "result": {
      "prs": [
       79
      ],
      "model": "opus",
      "tokens": 207000
     }
    },
    {
     "id": "E15-S08",
     "title": "The mechanic finishes the repair he began",
     "type": "feature",
     "user_story": "As Leo, I want a mechanic to stay for the last part of a repair, as in a real factory, so that a machine doesn't wait all night for 20 minutes of work.",
     "description": "D-051: it nearly always pays, so it is a rule of the factory and nobody is asked. At midnight always, at 16:00 only if another repair waits. Measured in research_notes/choices.",
     "acceptance_criteria": [
      "Who has a repair in hand when the shift ends stays until it is done, if that takes 4 hours at most; the hours and the wage for them are in the factory file",
      "The log, the money and the page show who stayed and what it cost",
      "Every method gets the rule, and the rules of the floor hold over many random days"
     ],
     "subtasks": [],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E15-S06"
     ],
     "priority": "must",
     "size": "S",
     "estimate": {
      "tokens": 80000,
      "model": "opus",
      "why": "touches the simulator",
      "effort": "high"
     },
     "tags": [],
     "check": "`bikefactory run --week N` says who stayed",
     "status": "done",
     "result": {
      "prs": [
       82
      ],
      "model": "opus",
      "tokens": 181000
     }
    },
    {
     "id": "E15-S09",
     "title": "Call in the other mechanic",
     "type": "feature",
     "user_story": "As Leo, I want the brain to call in the mechanic who is at home when repairs queue, so that it can pay for help when help is worth it.",
     "description": "D-051. $216: 4 hours at 1.5 times the wage, there within the hour. Asked when a machine breaks, no part is missing and our own mechanic would come in 2 opening hours or later; never if the other one is still busy or would rest less than 11 hours (1.7 times a week). By hand: always yes. It is the question of E15-S06 with other numbers, so one answer of the network may serve both. Trap: in the measurement a mechanic could first be in two places at once. The facts \"sooner for money\" (rust/src/express.rs, `Sooner`) are made to serve both questions. From the review of PR 82: when several mechanics are on one shift, one can be paid to stay for a repair that a free one could take, which matters as soon as a second one is at work at 16:00; and no test notices if the price of staying drops out of the factory fingerprint.",
     "acceptance_criteria": [
      "When repairs queue, the brain can pay for the other mechanic, with the price, the least hours and the rest in the factory file",
      "Nobody is in two places at once, or works without enough rest, over many random days",
      "Every method gets the choice, and the page shows the mechanic who was called in"
     ],
     "subtasks": [],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E15-S06",
      "E15-S08"
     ],
     "priority": "must",
     "size": "M",
     "estimate": {
      "tokens": 110000,
      "model": "opus",
      "why": "touches the simulator",
      "effort": "xhigh"
     },
     "tags": [],
     "check": "`bikefactory run --week N` names who was called in",
     "status": "done",
     "result": {
      "prs": [
       83
      ],
      "model": "opus",
      "tokens": 509000
     }
    },
    {
     "id": "E15-S11",
     "title": "The network takes every choice itself",
     "type": "feature",
     "user_story": "As Leo, I want the network to get only the objective and the rules of the game, so that everything it does is its own idea.",
     "description": "D-052. What goes: a mechanic who stays by rule (rust/src/stays.rs), the filters is_missed and least_hours_won for vans and calls, the single machine picked for a conversion, and the rule by hand that answers for a network or a genetic algorithm that never learned. What stays is what is possible and what it costs. The expert rule keeps its own answers as an opponent. To make learning possible, change the training and not the game: what the untrained network starts with, how long, which weeks. Measure first what random answers cost for each question. Waiting on purpose is a story of its own, E15-S13. A step may lose its last machine: nothing in the game forbids it. From PR 83: the older facts (how busy a step is, which step misses a machine: works_again_in in rust/src/outlook.rs) forget the queue before the mechanic; without_help in rust/src/mechanics.rs knows it. Correct them here, because every method is trained again anyway. And a weighted sum that learned from the facts about vans and calls decided no better than the rule by hand (+$3 ± 10 a week): maybe the facts lack something.",
     "acceptance_criteria": [
      "At the end of a shift the network says for each repair in hand whether the mechanic stays, wherever law and hours allow it",
      "A van, a call and a conversion are asked whenever they are possible, for every machine that qualifies, and no is always an answer",
      "No rule ever answers for a network or a genetic algorithm: what it never learned it doesn't do, and the report and the page say so",
      "One list in the docs names every choice and who takes it, and every rule that is left says what is possible or what it costs"
     ],
     "subtasks": [],
     "decision": null,
     "resolves": [
      "Q22"
     ],
     "depends_on": [
      "E15-S09"
     ],
     "priority": "must",
     "size": "L",
     "estimate": {
      "tokens": 300000,
      "model": "opus",
      "why": "touches the simulator, the AI or the published numbers",
      "effort": "xhigh"
     },
     "tags": [],
     "check": "`bikefactory run --rule network` lists each choice and that the network took it",
     "status": "done",
     "result": {
      "prs": [
       87
      ],
      "model": "opus",
      "tokens": 872000
     }
    },
    {
     "id": "E15-S12",
     "title": "The network sets the rules for the carts",
     "type": "feature",
     "user_story": "As Leo, I want the carts to drive by themselves by rules that the network sets, so that bikes go where the factory is fastest.",
     "description": "D-052, Leo's answer to Q22. D-075. Part 1 measured all rules in throwaway code (research_notes/carts): only this one is worth building. Switched off in data/factory.json.",
     "acceptance_criteria": [
      "Every morning the network and the genetic algorithm choose whether a finished bike may wait beside its machine when the next area is full (D-075)",
      "With a yes the machine goes on, and a bike that waits beside it still reaches its next step",
      "The page shows today's rule in one plain sentence, and one sees the bikes that wait beside a machine",
      "It says what the rule brings a week, with the margin of error"
     ],
     "subtasks": [],
     "decision": null,
     "depends_on": [
      "E15-S13"
     ],
     "priority": "must",
     "size": "L",
     "estimate": {
      "tokens": 300000,
      "model": "opus",
      "why": "touches the simulator, the AI or the published numbers",
      "effort": "xhigh"
     },
     "tags": [],
     "check": "`bikefactory run --rule network` says which rules the carts followed, and when they changed",
     "status": "done",
     "resolves": [],
     "result": {
      "prs": [
       153
      ],
      "model": "sonnet"
     }
    },
    {
     "id": "E15-S10",
     "title": "Get the factory ready for the one big training",
     "type": "feature",
     "user_story": "As Leo, I want everything ready and tried before the big training, so that it runs once and the network has a real chance to beat the expert rule.",
     "description": "No real training here (D-032): the published network of E15-S04 stays until E11-S05. The expert rule is tuned again for the new choices, because it must stay a serious opponent (D-053). How much there is to win: a slow player that tries each answer in copies of the run with made-up futures, as in research_notes/choices. Worth one real try before: steps by rank instead of plain profit (PR 80). A new network starts at 0 for conversions and paid help, and about half of its first changed copies convert machine after machine. For 3 new networks that did not drown what they learn elsewhere: look at more before the big training. With few orders the genetic algorithm of 27 December converts both machines of Bend and nothing is built any more: with 175 bikes a day 5 of 6 tuning runs leave bikes unfinished. Lost reputation makes such weeks possible, so the learners have to practise with few orders too. Facts about the reputation are still missing (PR 97 lists them): how good it is now, how many of this week's bikes are late already or still open, and for each bike whether it is due this week. Being late on purpose can still pay in single runs with far too many orders (E21-S02): look whether a trained method does it. Of a bike that is days late the learners see too little (PR 98): the fact `time past the deadline` stands still from 8 hours and `time to spare` from 5 days, but the cost grows until day 10. The expert rule puts every bike that is 8 or more hours late behind the others, which fitted the penalty by the hour. A copy that always pays for something may never unlearn it, because all its changed copies pay too. Buying (PR 99): with the expert's jobs at most about $620 a week is left to win above its buying, so the learners have to win with their jobs. A bike that is begun without its paint blocks the factory: look whether the training finds the five facts about the material of a job. With one of them weighted by hand the genetic algorithm went from $7,480 to about $47,000. Large machines (PR 100): in a factory with stock the expert rule can fill the warehouse with one material until a bike waits for ever (1 of 600 random small factories): look at it before it is tuned again. Waiting on purpose: a network says yes above 0.3; try in a small training whether that can be learned. The genetic algorithm has no such limit, and 6 of 12 with numbers by chance waited themselves to ruin. Before the training, read what the methods really do in some runs, a tiny training included: each kind of action has to be one that a real factory would take (Leo, 2026-12-28, D-072). Many conversions there and back, or buying by express every day, mean that a price or a rule is wrong. `conversions.families` becomes one family, Decals, Drivetrain and Assemble (D-074). `train all` trains 10 of each (D-037). The expert rule can leave one machine at a step by converting the other one: tuning run 21 with learned speeds stood still for 2.5 days when the last Decals table broke, $22,700 a week. Look at it when the rule is tuned again, with the smaller family of D-074. The page \"My factory\" gets the table of finished jobs (rust/src/past_jobs.rs) when learned speeds are switched on there. The page only opens a file that builds on factory.json itself: data/factory-with-lessons.json builds on another example and is refused (PR 149). The rule for the carts (D-075, PR 151): the expert rule always says yes, which is right in the small factory and costs $8,118 a week in the mega factory, so there it has to say no, or it is no serious opponent. A factory can lock for ever when the last machine of a step is converted away, also without that rule: 82 of 300 cramped random factories, with choices made by chance. Look whether a trained method does that. If one does, ask Leo before a rule forbids it (D-052).",
     "acceptance_criteria": [
      "One switch turns all the new choices on, for the simulator, the training, the website and the training room; until the big training it stays off for what is published",
      "`train all` learns and judges in profit, tried from start to report with a tiny training that is thrown away",
      "For each new choice, a test fails when the learners can't see it",
      "On tuning weeks a slow player that looks ahead earns more than the tuned expert rule, by more than the margin of error, and it says for which choices the expert rule is wrong. If not, Leo hears it before any training"
     ],
     "subtasks": [],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E15-S06",
      "E15-S08",
      "E15-S09",
      "E15-S11",
      "E15-S12",
      "E15-S13",
      "E15-S14",
      "E20-S03",
      "E20-S04",
      "E21-S05",
      "E19-S04",
      "E21-S06",
      "E20-S05"
     ],
     "priority": "must",
     "size": "L",
     "estimate": {
      "tokens": 200000,
      "model": "opus",
      "why": "touches the simulator, the AI or the published numbers",
      "effort": "high"
     },
     "tags": [],
     "check": "`bikefactory train all` with a tiny training, and the table of what there is to win over the expert rule",
     "status": "done",
     "result": {
      "prs": [
       177
      ],
      "model": "sonnet",
      "tokens": 1326000
     }
    },
    {
     "id": "E15-S13",
     "title": "The network may let people wait",
     "type": "feature",
     "user_story": "As Leo, I want the network to let a free worker or mechanic wait on purpose, so that it can keep them for something better.",
     "description": "D-052, split off from E15-S11. One more option beside the jobs: start nothing more now. Measured on 600 fresh tuning weeks: an expert rule that waits for a machine in the right colour, or for a better bike, earns $5,659 ± 294 more a week. Random waiting costs $161,662, so an untrained network leans to no. About 8,000 questions a week, a week plays 2% slower. A mechanic who waits brought nothing (-$246 ± 254), but the choice is the network's. The published network never learned to wait.",
     "acceptance_criteria": [
      "The network and the genetic algorithm may start nothing although a job or a repair is possible, and are asked again when something changes",
      "A player who always waits still reaches the end of the week, and pays for what is not finished",
      "Switched off for every method until the big training (E11-S05); with it off, everybody plays as before",
      "The report and the page say when somebody waits on purpose"
     ],
     "subtasks": [],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E15-S11"
     ],
     "priority": "must",
     "size": "L",
     "estimate": {
      "tokens": 300000,
      "model": "opus",
      "why": "touches the simulator, the AI or the published numbers",
      "effort": "xhigh"
     },
     "tags": [],
     "check": "`bikefactory run --rule network` in a factory with waiting switched on",
     "status": "done",
     "result": {
      "prs": [
       102
      ],
      "model": "opus",
      "tokens": 280598
     }
    },
    {
     "id": "E15-S14",
     "title": "The expert rule learns to wait",
     "type": "feature",
     "user_story": "As Leo, I want the expert rule to wait when that pays, so that the network wins by deciding better and not because it alone may wait.",
     "description": "D-053. The rule tried in E15-S11, tuned on 300 tuning weeks: wait up to 40 minutes for a machine in the right colour, or for a clearly better bike. With it the expert rule ties with the published network (network -$571 ± 353), so it takes back most of the lead of the network. Switched on together with waiting for all.",
     "acceptance_criteria": [
      "With waiting on, the expert rule earns clearly more on fresh tuning weeks than without, with the margin of error",
      "It uses only what is known at that moment",
      "One plain sentence in the docs and on the page says when it waits"
     ],
     "subtasks": [],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E15-S13"
     ],
     "priority": "must",
     "size": "M",
     "estimate": {
      "tokens": 200000,
      "model": "opus",
      "why": "touches the simulator, the AI or the published numbers",
      "effort": "xhigh"
     },
     "tags": [],
     "check": "`bikefactory compare --pool tuning` with waiting switched on",
     "status": "done",
     "result": {
      "prs": [
       104
      ],
      "model": "opus",
      "tokens": 297435
     }
    }
   ]
  },
  {
   "id": "E16",
   "phase": "M3",
   "title": "The factory in 3D",
   "goal": "One large, beautiful factory in 3D, where you see every machine, worker, bike and cart at work and can turn and zoom.",
   "showcase_value": "The first impression: a real factory at work, not a page of icons.",
   "kb_refs": [
    "kb/04 D-043"
   ],
   "stories": [
    {
     "id": "E16-S01",
     "title": "Sketch the factory in 3D",
     "type": "research",
     "user_story": "As Leo, I want to see a real day in 3D before we build it, so that I can say if this is the look I had in mind.",
     "description": "Throwaway page that plays a real day of the simulator, like research_notes/floor-look. Three.js.",
     "acceptance_criteria": [
      "A real day plays in 3D: machines with a shape of their own for each step, workers, bikes, carts, a jam",
      "It can be turned and zoomed, and still reads as a factory from the first view",
      "It says how fast it draws on this Mac and how large the download is"
     ],
     "subtasks": [],
     "decision": null,
     "resolves": [],
     "depends_on": [],
     "priority": "must",
     "size": "M",
     "estimate": {
      "tokens": 110000,
      "model": "opus",
      "why": "design judgement",
      "effort": "high"
     },
     "tags": [],
     "check": "open research_notes/floor-3d/",
     "status": "done",
     "result": {
      "prs": [
       66
      ],
      "model": "opus",
      "tokens": 297000
     }
    },
    {
     "id": "E16-S02",
     "title": "Build the 3D factory into the website",
     "type": "feature",
     "user_story": "As a visitor, I want one large 3D factory that fills the screen, so that I see the work and not icons.",
     "description": "Replaces the two small flat factories (D-043). The code that knows where everything is at each minute (day.ts, moves.ts, carts.ts) stays. The flat view stays for phones and computers without 3D.",
     "acceptance_criteria": [
      "One factory fills the first screen; a clean, professional frame around it",
      "Everything the flat view tells can still be seen: bare and painted bikes, late and rush, blocked, broken, being repaired, changing colour, full areas",
      "A switch changes who runs the factory at the same minute of the same day, and the difference between two brains is shown in numbers",
      "The camera can be moved with mouse, touch and keyboard, and goes back with one click",
      "A new made-up week can be played with one click, live in the browser; the first one is no longer always the same",
      "The screen agrees with Python's log at every minute, as today; it stays smooth on this Mac"
     ],
     "subtasks": [],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E16-S01"
     ],
     "priority": "must",
     "size": "L",
     "estimate": {
      "tokens": 200000,
      "model": "opus",
      "why": "the first thing everybody sees",
      "effort": "xhigh"
     },
     "tags": [],
     "check": "`make demo`",
     "status": "done",
     "result": {
      "prs": [
       69
      ],
      "model": "opus",
      "tokens": 310000
     }
    },
    {
     "id": "E16-S03",
     "title": "The 3D comes back by itself",
     "type": "feature",
     "user_story": "As a visitor, I want to see the factory in 3D each time I come, so that the page never looks like a lesser one by accident.",
     "description": "Leo saw the page flat at one address and in 3D at another on 2026-12-27; the address was not the reason. The page tries the 3D once. If the graphics chip drops it, or the 3D file is gone because a new version was put online (GitHub keeps the old page for 10 minutes), it stays flat for good, without a word.",
     "acceptance_criteria": [
      "When the browser takes the 3D away, it comes back by itself, at the same moment of the run",
      "When the 3D file can't be loaded because the page is from before an update, the page gets the new version once, and never reloads in a circle",
      "Where the page stays flat on a computer, it says why in a few words and one button tries the 3D"
     ],
     "subtasks": [],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E16-S02"
     ],
     "priority": "must",
     "size": "S",
     "estimate": {
      "tokens": 80000,
      "model": "opus",
      "why": "well-defined fix",
      "effort": "high"
     },
     "tags": [],
     "check": "In Chrome, take the 3D away with WEBGL_lose_context: the hall comes back",
     "status": "done",
     "result": {
      "prs": [
       96
      ],
      "model": "opus",
      "tokens": 178000
     }
    }
   ]
  },
  {
   "id": "E17",
   "phase": "M3",
   "title": "The training room",
   "goal": "A page on your own computer where you start, continue and stop trainings, by generations or by hours, and watch each new network run the factory.",
   "showcase_value": "Machine learning you can hold in your hands: press start and watch a brain get better.",
   "kb_refs": [
    "kb/04 D-055"
   ],
   "stories": [
    {
     "id": "E17-S01",
     "title": "Train from a page",
     "type": "feature",
     "user_story": "As Leo, I want to start a training from a page, for some generations or some hours, and to continue an older one, so that I train without the terminal.",
     "description": "One command opens it. A small Python server on this computer only (D-044), around the training functions that exist: `train network` can already stop and continue. The look is that of the website.",
     "acceptance_criteria": [
      "Start from nothing or continue a saved training; choose generations or hours, and how many cores",
      "Stop at any moment without losing a finished generation; closing the page does not stop the training",
      "The page shows the curve growing, the time left, and what this training has reached against the genetic algorithm and the expert rule",
      "All trainings on this computer are listed, with their length and result",
      "Nobody else on the network can reach it"
     ],
     "subtasks": [],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E12-S07"
     ],
     "priority": "must",
     "size": "L",
     "estimate": {
      "tokens": 200000,
      "model": "opus",
      "why": "well-defined feature",
      "effort": "high"
     },
     "tags": [],
     "check": "`uv run bikefactory studio`",
     "status": "done",
     "result": {
      "prs": [
       68
      ],
      "model": "opus",
      "tokens": 310000
     }
    },
    {
     "id": "E17-S02",
     "title": "Watch the newest network at work",
     "type": "feature",
     "user_story": "As Leo, I want to see each new network run the factory while it learns, so that I see it get better in real time.",
     "description": "The 3D factory of E16 in the training room. A new week each time, so nothing is recorded.",
     "acceptance_criteria": [
      "The factory is always run by the newest generation, and changes to the next one by itself",
      "Any earlier generation can be chosen and played on the same week, to compare",
      "A trained network can be given to the website's menu of this computer with one click"
     ],
     "subtasks": [],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E17-S01",
      "E16-S02"
     ],
     "priority": "must",
     "size": "M",
     "estimate": {
      "tokens": 110000,
      "model": "opus",
      "why": "well-defined feature",
      "effort": "high"
     },
     "tags": [],
     "check": "`uv run bikefactory studio`",
     "status": "done",
     "result": {
      "prs": [
       72
      ],
      "model": "opus"
     }
    }
   ]
  },
  {
   "id": "E18",
   "phase": "M3",
   "title": "My factory",
   "goal": "Somebody describes a bike factory, trains for it on the website, gets advice, and runs it live against the other methods.",
   "showcase_value": "The AI works on the visitor's own numbers, in the visitor's own browser.",
   "kb_refs": [
    "kb/04 D-055",
    "kb/04 D-056"
   ],
   "stories": [
    {
     "id": "E18-S08",
     "title": "Count equal bikes once",
     "type": "feature",
     "user_story": "As Leo, I want a week with many waiting bikes to play fast, so that a training stays possible.",
     "description": "D-061. Bikes of one order in the same state are one option: 157 options become about 46 (research_notes/orders/slow.py). The first of them is the one that is offered, so whoever takes the best option takes the same as before.",
     "acceptance_criteria": [
      "Every method plays exactly as before, move for move, on weeks without equal bikes and on weeks of batches; only the number of options in the log is smaller",
      "Two bikes that differ in anything that a method can see are still two options",
      "A run of three weeks from research_notes/orders is at least twice as fast, and a week of today is not slower"
     ],
     "subtasks": [],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E22-S10"
     ],
     "priority": "must",
     "size": "M",
     "estimate": {
      "tokens": 150000,
      "model": "opus",
      "why": "touches the simulator, the AI or the published numbers",
      "effort": "xhigh"
     },
     "tags": [],
     "check": "`uv run python research_notes/orders/slow.py`",
     "status": "done",
     "result": {
      "prs": [
       91
      ],
      "model": "opus",
      "tokens": 361000
     }
    },
    {
     "id": "E18-S09",
     "title": "The new orders: batches, dates in weeks, and nobody says no",
     "type": "feature",
     "user_story": "As the boss of a bike factory, I want the orders to be like mine, so that I believe the result.",
     "description": "D-061, tried in research_notes/orders/weeks.py. Still in Python; E18-S01 moves it to Rust. All in one story, because the website is published from main: without refusing and with the old dates it would show a factory that loses $37,000 a week. The published methods never learned these orders: the page and the report say so until E11-S05.",
     "acceptance_criteria": [
      "Orders come as in D-061, checked over many weeks: batches of one model and colour, how many on Monday, dates, express",
      "No method can refuse an order, and nothing about refusing is left in the code or on the page",
      "The website plays the new weeks, shows an order as one line with its bikes, and says that the network did not learn with these orders",
      "The expert rule is tuned for the new orders; no training (D-032)"
     ],
     "subtasks": [],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E18-S08"
     ],
     "priority": "must",
     "size": "L",
     "estimate": {
      "tokens": 250000,
      "model": "opus",
      "why": "touches the simulator, the AI or the published numbers",
      "effort": "xhigh"
     },
     "tags": [],
     "check": "`bikefactory run --week 3`, then `make demo`",
     "status": "done",
     "result": {
      "prs": [
       92
      ],
      "model": "opus",
      "tokens": 475000
     }
    },
    {
     "id": "E18-S01",
     "title": "Make up weeks in Rust, with orders in batches",
     "type": "feature",
     "user_story": "As Leo, I want one way to make up weeks, so that a training in the browser and one in the terminal meet the same.",
     "description": "D-055, D-061. Orders, step times and breakdowns are drawn in Python today (runs.py, simulator.py), which the browser can't do. All made-up weeks change, so website files and tuned settings are made again. Pools stay apart as now. A run has several weeks of orders in a row, because dates are up to two weeks away.",
     "acceptance_criteria": [
      "The same pool and number give the same week in Python and in the browser",
      "No week of one pool can be a week of another; test weeks stay closed during a training",
      "An order is 1 to 12 bikes of one model and colour; batches on Monday, dates and express orders are as in D-061, checked over many weeks; breakdowns and step times are like the old ones",
      "Making up a week takes less than 1 ms (10 ms today)"
     ],
     "subtasks": [],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E18-S09"
     ],
     "priority": "must",
     "size": "L",
     "estimate": {
      "tokens": 250000,
      "model": "opus",
      "why": "touches the simulator, the AI or the published numbers",
      "effort": "xhigh"
     },
     "tags": [],
     "check": "`make bench`",
     "status": "done",
     "result": {
      "prs": [
       93
      ],
      "model": "opus",
      "tokens": 600000
     }
    },
    {
     "id": "E18-S02",
     "title": "Learn in Rust",
     "type": "feature",
     "user_story": "As Leo, I want the learning itself in Rust, so that the website can train without a second copy of it.",
     "description": "D-055. One step of the network (learning.py) and one of the genetic algorithm (genetic.py). Python keeps the commands, files and reports.",
     "acceptance_criteria": [
      "The network and the genetic algorithm learn the same in the browser and in the terminal, number for number",
      "A training that was stopped goes on as if it had not been",
      "It is as fast as today or faster",
      "No training for the published methods: only tiny ones inside tests (D-032)"
     ],
     "subtasks": [],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E18-S01"
     ],
     "priority": "must",
     "size": "L",
     "estimate": {
      "tokens": 250000,
      "model": "opus",
      "why": "touches the simulator, the AI or the published numbers",
      "effort": "xhigh"
     },
     "tags": [],
     "check": "A tiny training in the browser and in the terminal ends with the same numbers",
     "status": "done",
     "result": {
      "prs": [
       114
      ],
      "model": "opus",
      "tokens": 180000
     }
    },
    {
     "id": "E18-S04",
     "title": "Create my factory",
     "type": "feature",
     "user_story": "As the boss of a bike factory, I want to say what I have, so that everything after it is about my factory.",
     "description": "D-056, step 1. A clickable sketch exists. A typical factory is filled in.",
     "acceptance_criteria": [
      "A button starts a new factory, from today's one or from an empty hall; place, move and take away machines; set people and bikes a day",
      "What can't work is said at once in plain words, like a step without a machine or a machine that no cart can reach",
      "The factory can be saved, opened again and sent to somebody as a file",
      "A week plays in that factory, run by the expert rule"
     ],
     "subtasks": [],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E16-S02",
      "E18-S10"
     ],
     "priority": "must",
     "size": "L",
     "estimate": {
      "tokens": 250000,
      "model": "opus",
      "why": "well-defined feature",
      "effort": "high"
     },
     "tags": [],
     "check": "Take away a paint booth, add a welding machine, and watch a week in that factory",
     "status": "done",
     "result": {
      "prs": [
       111
      ],
      "model": "opus",
      "tokens": 334398
     }
    },
    {
     "id": "E18-S12",
     "title": "My factory: the hall and the past orders",
     "type": "feature",
     "user_story": "As the boss of a bike factory, I want to add my hall and my past orders, so that what I see is about my factory and not about usual numbers.",
     "description": "D-056, step 1, second part of E18-S04. Built in three PRs. Split on 2026-12-28, because nothing uses the rest yet: money to invest and the prices of machines went to E13-S04, finished jobs to E20-S01. The mega factory is a third start once it has its 3D models (E19-S03). Later the seasons, the stock and the seasonal people of the example files belong on this page too: one short table each, filled in with usual numbers.",
     "acceptance_criteria": [
      "The size of the hall can be set",
      "Past orders can be given as a file, and are optional: without them the page starts with usual numbers and says so",
      "A file that makes no sense is refused with the line and the reason, and changes nothing"
     ],
     "subtasks": [],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E18-S04",
      "E13-S03"
     ],
     "priority": "must",
     "size": "L",
     "estimate": {
      "tokens": 200000,
      "model": "opus",
      "why": "well-defined feature",
      "effort": "high"
     },
     "tags": [],
     "check": "Give a file with three weeks of orders, and watch them come",
     "status": "done",
     "result": {
      "prs": [
       119
      ],
      "model": "opus",
      "tokens": 440000
     }
    },
    {
     "id": "E18-S05",
     "title": "Train in the browser",
     "type": "feature",
     "user_story": "As the boss of a bike factory, I want to train for my factory on the page, so that I install nothing.",
     "description": "D-055. Web Workers, one for each core, and SIMD. In the final build measure Safari and Firefox too. D-060: every new factory is trained, and the page says when a change makes a new training worth it. From E18-S02: a training never plays by itself (`games`, `play`, `goOn` of `Training` in rust/src/browser.rs), so each Web Worker can play a part. The fingerprints of the factory, the facts and the runs are still made in Python: they have to move to Rust first, or the page can't refuse the file of another factory. Picking the best generation is in Python too.",
     "acceptance_criteria": [
      "Start, pause, go on and stop; choose how many cores; the page stays usable meanwhile",
      "At most 20% slower than the terminal on the same computer, with the same cores",
      "A training is saved as a file and goes on from it, also on another computer",
      "A trained file for another factory is refused with the reason"
     ],
     "subtasks": [],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E18-S02",
      "E18-S04"
     ],
     "priority": "must",
     "size": "L",
     "estimate": {
      "tokens": 250000,
      "model": "opus",
      "why": "touches the simulator, the AI or the published numbers",
      "effort": "xhigh"
     },
     "tags": [],
     "check": "Train 10 generations in Chrome and in the terminal, and compare",
     "status": "done",
     "result": {
      "prs": [
       150
      ],
      "model": "opus"
     }
    },
    {
     "id": "E18-S06",
     "title": "See everything about a training",
     "type": "feature",
     "user_story": "As the boss of a bike factory, I want to see how it learns, so that I trust what comes out.",
     "description": "D-055, asked by Leo: real, clean and beautiful. From the sketch: the curve against the other methods, any generation with one slider, what it does (on time, refused, colour changes, hours), and the 60 changes that it tries now.",
     "acceptance_criteria": [
      "Every number on it comes from the training that runs, none is made up",
      "One sentence says in plain words what it has learned until now",
      "It says when more training hardly helps any more",
      "All methods that learn can be seen side by side with the same practice",
      "Works on a phone, with a keyboard, light and dark"
     ],
     "subtasks": [],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E18-S05"
     ],
     "priority": "must",
     "size": "L",
     "estimate": {
      "tokens": 200000,
      "model": "opus",
      "why": "well-defined feature",
      "effort": "high"
     },
     "tags": [],
     "check": "Watch a training from its first generation",
     "status": "done",
     "result": {
      "prs": [
       166
      ],
      "model": "sonnet"
     }
    },
    {
     "id": "E18-S07",
     "title": "Run it live, order by order",
     "type": "feature",
     "user_story": "As the boss of a bike factory, I want to see each order come in and what the network does with it, so that I can imagine it in my factory.",
     "description": "D-056, step 4, and Leo on 2026-12-26: \"I have this order, what do I do with it?\" The 3D factory with the orders beside it, and the profit of each method during the same week.",
     "acceptance_criteria": [
      "An order can be typed in or loaded from a file, and the page says at once when it will be ready and what it changes for the others",
      "The profit until this minute is compared with the other methods in the same week, also when the network is behind",
      "A click on an order follows it through the factory",
      "A list says for each person what to do now and next, at which machine"
     ],
     "subtasks": [],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E18-S04",
      "E18-S05"
     ],
     "priority": "must",
     "size": "M",
     "estimate": {
      "tokens": 150000,
      "model": "opus",
      "why": "well-defined feature",
      "effort": "high"
     },
     "tags": [],
     "check": "Play a week in your own factory",
     "status": "done",
     "result": {
      "prs": [
       172
      ],
      "model": "sonnet",
      "tokens": 313000
     }
    },
    {
     "id": "E18-S10",
     "title": "Check the factory in Rust",
     "type": "feature",
     "user_story": "As the boss of a bike factory, I want to hear at once what cannot work in my factory, so that I don't train on a mistake.",
     "description": "D-068. What a factory is and when it is valid is in factory.py (pydantic) today, and the page can't use that. Move it to Rust, one group of rules at a time, and let Python and the browser ask Rust.",
     "acceptance_criteria": [
      "Python and the browser refuse the same factories with the same words",
      "Every mistake that is found today is still found, and several at once are all named",
      "Only Rust knows these rules: the old checks are gone from Python"
     ],
     "subtasks": [],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E18-S01"
     ],
     "priority": "must",
     "size": "L",
     "estimate": {
      "tokens": 250000,
      "model": "opus",
      "why": "touches the simulator, the AI or the published numbers",
      "effort": "xhigh"
     },
     "tags": [],
     "check": "Break data/factory.json in five ways and read the same message in the terminal and in the browser",
     "status": "done",
     "result": {
      "prs": [
       107
      ],
      "model": "opus",
      "tokens": 147309
     }
    },
    {
     "id": "E18-S11",
     "title": "No business rule left in Python",
     "type": "chore",
     "user_story": "As Leo, I want all the rules of the business in Rust, so that each rule has one place.",
     "description": "D-068. The last step of the move. Known today: orders and dates (orders.py), what a bike needs and costs (stock.py, money.py), who can do what (workload.py), what everybody plays for (aim.py). Go through every Python and TypeScript file and list what is left. Learning moves in E18-S02.",
     "acceptance_criteria": [
      "A list of every Python and TypeScript file says what it does; none of them decides something about the factory, money, people, orders or stock",
      "Python keeps the files, commands, reports and charts, and asks Rust for the rest",
      "Every method plays exactly as before, move for move"
     ],
     "subtasks": [],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E18-S10",
      "E18-S02",
      "E13-S04",
      "E19-S01",
      "E20-S03",
      "E21-S02",
      "E21-S03",
      "E20-S04"
     ],
     "priority": "must",
     "size": "L",
     "estimate": {
      "tokens": 250000,
      "model": "opus",
      "why": "touches the simulator, the AI or the published numbers",
      "effort": "high"
     },
     "tags": [],
     "check": "Read the list, and `make check`",
     "status": "done",
     "result": {
      "prs": [
       180
      ],
      "model": "sonnet"
     }
    }
   ]
  },
  {
   "id": "E21",
   "phase": "M3",
   "title": "Stock and reputation",
   "goal": "The factory buys its material in time, in a warehouse with a limit, and feels it for weeks when it is late.",
   "showcase_value": "The brain runs the whole company: it buys, plans, builds and keeps its customers.",
   "kb_refs": [],
   "stories": [
    {
     "id": "E21-S01",
     "title": "Material that is used up, bought and delivered",
     "type": "feature",
     "user_story": "As the boss of a bike factory, I want my stock in the simulator, so that a missing part stops work as it does for me.",
     "description": "D-065. The warehouse, deliveries, express, and the money for them. A factory file without stock plays as before.",
     "acceptance_criteria": [
      "A job only starts if its material is there, and uses it up",
      "Material that is bought comes after its delivery time, never fits more than the warehouse, and is paid when it is bought",
      "What came in, was used and is left adds up for every material, on many random weeks",
      "An example with an express delivery, worked by hand, agrees with the simulator"
     ],
     "subtasks": [],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E18-S09"
     ],
     "priority": "must",
     "size": "L",
     "estimate": {
      "tokens": 250000,
      "model": "opus",
      "why": "touches the simulator, the AI or the published numbers",
      "effort": "xhigh"
     },
     "tags": [],
     "check": "`bikefactory run --week 3` says what ran out and when",
     "status": "done",
     "result": {
      "prs": [
       94
      ],
      "model": "opus",
      "tokens": 660000
     }
    },
    {
     "id": "E21-S02",
     "title": "Late orders cost reputation",
     "type": "feature",
     "user_story": "As the boss of a bike factory, I want late orders to cost me customers, so that the advice does not cheat.",
     "description": "D-066.",
     "acceptance_criteria": [
      "The number of orders follows the reputation, by the rule of D-066 worked out by hand",
      "Two methods with the same reputation meet exactly the same orders",
      "The report shows the reputation of each week and what was lost by it"
     ],
     "subtasks": [],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E18-S09",
      "E18-S01"
     ],
     "priority": "must",
     "size": "M",
     "estimate": {
      "tokens": 150000,
      "model": "opus",
      "why": "touches the simulator, the AI or the published numbers",
      "effort": "xhigh"
     },
     "tags": [],
     "check": "`bikefactory run` with a method that is often late",
     "status": "done",
     "result": {
      "prs": [
       97
      ],
      "model": "opus",
      "tokens": 525000
     }
    },
    {
     "id": "E21-S03",
     "title": "The methods learn to buy",
     "type": "feature",
     "user_story": "As the boss of a bike factory, I want the brain to say when to buy what, so that nothing runs out and the warehouse is not full of the wrong things.",
     "description": "D-065. A question each morning for each material. The expert rule gets a simple way to buy: fill up to some days of use, tuned. Measured in E21-S01, 20 tuning runs: the methods of 27 December don't see the stock, paint long runs of one colour until its paint is gone, and lose $290,633 (network) and $168,383 (genetic algorithm) a week, the expert rule $14,588. With paint for 8 days instead of 3 all are on time again. So the facts have to say how long the paint of a colour lasts, also for jobs at Cut. The simple rule buys too much by express.",
     "acceptance_criteria": [
      "The network and the genetic algorithm are asked each morning, and see what is there, what is coming and what the orders need",
      "The expert rule buys sensibly, tuned on tuning weeks",
      "It is measured how much good buying can win over the simple rule, with its margin of error; if nothing, we say so",
      "Taking a fact away from the learners makes a test fail"
     ],
     "subtasks": [],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E21-S01"
     ],
     "priority": "must",
     "size": "L",
     "estimate": {
      "tokens": 250000,
      "model": "opus",
      "why": "touches the simulator, the AI or the published numbers",
      "effort": "xhigh"
     },
     "tags": [],
     "check": "`bikefactory compare` on tuning weeks",
     "status": "done",
     "result": {
      "prs": [
       99
      ],
      "model": "opus",
      "tokens": 550000
     }
    },
    {
     "id": "E21-S04",
     "title": "Show the warehouse",
     "type": "feature",
     "user_story": "As a visitor, I want to see the stock go up and down, so that I understand why something was bought.",
     "description": "D-065, D-066. In 3D: shelves that fill, and a truck.",
     "acceptance_criteria": [
      "For each material: how much is there, for how many days it lasts, and what is on its way",
      "The warehouse shows how full it is, in 3D too",
      "The reputation stands beside the profit, and a click says what changed it"
     ],
     "subtasks": [],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E21-S03",
      "E21-S02"
     ],
     "priority": "must",
     "size": "L",
     "estimate": {
      "tokens": 250000,
      "model": "opus",
      "why": "touches the simulator, the AI or the published numbers",
      "effort": "xhigh"
     },
     "tags": [],
     "check": "`make demo`",
     "status": "done",
     "result": {
      "prs": [
       141
      ],
      "model": "opus"
     }
    },
    {
     "id": "E21-S05",
     "title": "A late bike costs money by the working day",
     "type": "feature",
     "user_story": "As the boss of a bike factory, I want a late bike to cost more each day, so that it is always worth finishing.",
     "description": "D-071. The published methods have every bike on time in normal runs, so their results should not move there; check it. Is the lateness that the learners see (facts.rs) still right when bikes are days late?",
     "acceptance_criteria": [
      "5% of the price for each working day late, a day begun counts whole, at most 50%, worked out by hand in a test",
      "The report, the money report and the page say it in days, and no text says hours any more",
      "The page still shows the published methods, and says nothing about them that is no longer true"
     ],
     "subtasks": [],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E21-S01"
     ],
     "priority": "must",
     "size": "S",
     "estimate": {
      "tokens": 100000,
      "model": "opus",
      "why": "touches the simulator, the AI or the published numbers",
      "effort": "high"
     },
     "tags": [],
     "check": "`bikefactory money --week 3 --kind hard --rule quickest-first`",
     "status": "done",
     "result": {
      "prs": [
       98
      ],
      "model": "opus",
      "tokens": 301000
     }
    },
    {
     "id": "E21-S06",
     "title": "Orders go up and down",
     "type": "feature",
     "user_story": "As a boss, I want the orders to change with the season and by chance, so that the factory has to plan like a real one.",
     "description": "D-072. Made in rust/src/made_up.rs, numbers in the factory file. Switched off in data/factory.json until the big training, with an example file, like the other new rules. Calm, normal and hard are about dates and stay. The usual week of the reputation (D-066) stays the average, not the season. The buying facts and the expert's buying reckon with a usual day: they must use what is known now, not the average. The learners need a fact about how much there is to do in this season. Published numbers don't change.",
     "acceptance_criteria": [
      "Over many runs the small factory gets 200 bikes a day on average and the mega factory 1,000; single weeks go from about half to about one and a half times that",
      "Models are asked for unevenly, and no two weeks of a run need the same material",
      "No method can know orders that have not come",
      "Switched off, every run stays the same as before",
      "The report says how many bikes were ordered each week, how many were built, and how many are left"
     ],
     "subtasks": [],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E21-S03",
      "E18-S01",
      "E19-S02"
     ],
     "priority": "must",
     "size": "M",
     "estimate": {
      "tokens": 200000,
      "model": "opus",
      "why": "touches the simulator, the AI or the published numbers",
      "effort": "xhigh"
     },
     "tags": [],
     "check": "`bikefactory run` with the example file, for a quiet and a busy run",
     "status": "done",
     "result": {
      "prs": [
       105
      ],
      "model": "opus",
      "tokens": 305569
     }
    }
   ]
  },
  {
   "id": "E19",
   "phase": "M3",
   "title": "The mega factory",
   "goal": "A second factory, 5 times the small one, with the large machines of really large factories.",
   "showcase_value": "The same brain idea works for a small company and for one that builds bikes almost on a chain.",
   "kb_refs": [],
   "stories": [
    {
     "id": "E19-S01",
     "title": "Machines that do two steps, or several bikes",
     "type": "feature",
     "user_story": "As the boss of a large factory, I want my robots and lines in the simulator, so that it is my factory.",
     "description": "D-063, research_notes/mega-factory. All the bikes in a paint tunnel have one colour, and its colour change takes longer.",
     "acceptance_criteria": [
      "A machine says which steps it does, for how many bikes at once, in how many minutes and with how many people; the small factory plays as before, move for move",
      "A paint tunnel only takes bikes of one colour",
      "A day worked by hand, with a machine for two steps and one for several bikes, agrees with the simulator"
     ],
     "subtasks": [],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E18-S08"
     ],
     "priority": "must",
     "size": "L",
     "estimate": {
      "tokens": 250000,
      "model": "opus",
      "why": "touches the simulator, the AI or the published numbers",
      "effort": "xhigh"
     },
     "tags": [],
     "check": "`make check`",
     "status": "done",
     "result": {
      "prs": [
       100
      ],
      "model": "opus",
      "tokens": 440000
     }
    },
    {
     "id": "E19-S02",
     "title": "Describe the mega factory",
     "type": "feature",
     "user_story": "As a visitor, I want a second factory that is really different, so that I see what the brain can do.",
     "description": "D-062, D-063. Numbers from research_notes/mega-factory; what is invented says so.",
     "acceptance_criteria": [
      "It builds 1,250 bikes a day in a normal week, and not many more",
      "All rules and the methods can play it",
      "It says for each number where it comes from"
     ],
     "subtasks": [],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E15-S13",
      "E19-S01",
      "E18-S01"
     ],
     "priority": "must",
     "size": "M",
     "estimate": {
      "tokens": 150000,
      "model": "opus",
      "why": "touches the simulator, the AI or the published numbers",
      "effort": "xhigh"
     },
     "tags": [],
     "check": "`bikefactory show factory` with the new file",
     "status": "done",
     "result": {
      "prs": [
       103
      ],
      "model": "opus",
      "tokens": 128119
     }
    },
    {
     "id": "E19-S03",
     "title": "Build the mega factory in 3D",
     "type": "feature",
     "user_story": "As a visitor, I want to see robots and large machines at work, so that it feels like a real large factory.",
     "description": "D-062, D-063. New models: tube machine with laser and bender, welding robots with a turning table, sanding robot, paint tunnel with frames on hooks, wheel machine, assembly station with lifts, test stand, warehouse. With a tunnel the page sometimes says \"all 7 workers who know Paint are busy\" although some are free but too few (1,176 of 29,705 machine-minutes, seen in E15-S13): correct it here.",
     "acceptance_criteria": [
      "Each large machine has a model of its own, and one sees how many bikes are in it",
      "A switch goes from one factory to the other",
      "It stays smooth on an ordinary laptop"
     ],
     "subtasks": [],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E19-S02"
     ],
     "priority": "must",
     "size": "L",
     "estimate": {
      "tokens": 250000,
      "model": "opus",
      "why": "touches the simulator, the AI or the published numbers",
      "effort": "xhigh"
     },
     "tags": [],
     "check": "`make demo`, then switch to the mega factory",
     "status": "done",
     "result": {
      "prs": [
       138
      ],
      "model": "opus",
      "tokens": 640000
     }
    },
    {
     "id": "E19-S04",
     "title": "Play the mega factory faster",
     "type": "feature",
     "user_story": "As Leo, I want a week in the mega factory to play much faster, so that its training fits in a night.",
     "description": "Measured in E19-S02: a week takes the network 3.2 s, the genetic algorithm 2.5 s, the expert rule 0.8 s (small factory: network 0.3 s). Half of the time goes to scoring options, a quarter to collecting the facts about all unfinished bikes at every choice, a fifth to listing the options. First idea: keep the collected facts while a machine is being loaded. The build setting `lto` brought only 3%.",
     "acceptance_criteria": [
      "Every run gives the same log and the same money as before, in both factories",
      "A game that a training plays in the mega factory takes the network at most half as long as today (a week with the published network: about 75%)",
      "It says how long one training of the network and one of the genetic algorithm would take there"
     ],
     "subtasks": [],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E19-S02"
     ],
     "priority": "must",
     "size": "M",
     "estimate": {
      "tokens": 150000,
      "model": "opus",
      "why": "touches the simulator, the AI or the published numbers",
      "effort": "xhigh"
     },
     "tags": [],
     "check": "the same runs before and after, with their seconds",
     "status": "done",
     "result": {
      "prs": [
       112
      ],
      "model": "opus",
      "tokens": 330000
     }
    }
   ]
  },
  {
   "id": "E20",
   "phase": "M3",
   "title": "The people get known",
   "goal": "The factory learns from finished jobs what each person can do and how fast, and uses it to place and to teach them.",
   "showcase_value": "The brain does not get the speeds for free, it finds them out.",
   "kb_refs": [],
   "stories": [
    {
     "id": "E20-S01",
     "title": "Learn how fast each person is",
     "type": "feature",
     "user_story": "As the boss of a bike factory, I want the system to find out who is good at what, so that I type in nothing.",
     "description": "research_notes/people: a week is enough for a first picture. Steps that somebody can do are given, speeds are learned. From E18-S12: finished jobs as a file, beside the past orders (rust/src/past_orders.rs reads those, with the same rules for a file that makes no sense).",
     "acceptance_criteria": [
      "Every method decides with the learned speeds, never with the true ones",
      "Without past jobs everybody starts as average; with a file of finished jobs, in the terminal or on the page, from there",
      "When a person gets faster or slower, the number follows"
     ],
     "subtasks": [],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E18-S01"
     ],
     "priority": "must",
     "size": "L",
     "estimate": {
      "tokens": 250000,
      "model": "opus",
      "why": "touches the simulator, the AI or the published numbers",
      "effort": "xhigh"
     },
     "tags": [],
     "check": "Play two weeks and compare the learned speeds with the true ones",
     "status": "done",
     "result": {
      "prs": [
       125
      ],
      "model": "opus",
      "tokens": 600000
     }
    },
    {
     "id": "E20-S02",
     "title": "What if somebody is ill or leaves",
     "type": "feature",
     "user_story": "As the boss of a bike factory, I want to see what each person means for the factory, so that I plan my team well.",
     "description": "D-064. The method of D-059: play the same weeks without the person. How much somebody matters is never shown as a score or a ranking.",
     "acceptance_criteria": [
      "Ill for some days, or gone for good: the page shows the profit, the late orders and who can take over, with the margin of error",
      "It names the steps that only one or two people of a shift know, and which lesson helps most",
      "No page, file or text ranks people or proposes to let somebody go",
      "A click on a person in 3D opens it"
     ],
     "subtasks": [],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E20-S01",
      "E18-S04"
     ],
     "priority": "must",
     "size": "L",
     "estimate": {
      "tokens": 250000,
      "model": "opus",
      "why": "touches the simulator, the AI or the published numbers",
      "effort": "xhigh"
     },
     "tags": [],
     "check": "Click on Noah, then \"What if Noah is ill?\"",
     "status": "done",
     "result": {
      "prs": [
       152
      ],
      "model": "sonnet"
     }
    },
    {
     "id": "E20-S03",
     "title": "One person teaches another",
     "type": "feature",
     "user_story": "As the boss of a bike factory, I want people to teach each other a machine, so that the factory does not depend on one person.",
     "description": "D-069. The numbers go in the factory file. A lesson is one more thing the brain may start: a job with a teacher and a learner. Mind the speed: with 40 people there are many pairs. Switched off for the published methods until the big training. Measured before (research_notes/people): with everybody there a second sander brings +$111 a week, a tie; without Noah the factory loses $105,212 a week. So lessons only pay with people who are ill by chance (D-070, E20-S04).",
     "acceptance_criteria": [
      "Nobody works alone at a step they don't know; a lesson needs a teacher who knows it, and both are busy until the slower job ends",
      "After enough lessons the learner works alone, slowly at first and faster with each job, worked out by hand in a test",
      "The network and the genetic algorithm choose by themselves who teaches whom, what and when; no rule by hand does it for them",
      "The report and the 3D show who teaches whom, and what people can do at the end"
     ],
     "subtasks": [],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E20-S01",
      "E20-S04"
     ],
     "priority": "must",
     "size": "L",
     "estimate": {
      "tokens": 300000,
      "model": "opus",
      "why": "touches the simulator, the AI or the published numbers",
      "effort": "xhigh"
     },
     "tags": [],
     "check": "Play a run with a method that teaches a third person to sand, and read who can sand at the end",
     "status": "done",
     "result": {
      "prs": [
       149
      ],
      "model": "opus"
     }
    },
    {
     "id": "E20-S04",
     "title": "People are ill by chance",
     "type": "feature",
     "user_story": "As the boss of a bike factory, I want people to be ill now and then during a run, so that the brain gets ready for it as I have to.",
     "description": "D-070. Drawn in Rust before the run, like breakdowns, from a stream of its own. Off in data/factory.json until the big training, as the stock is. E20-S03 (lessons) comes after it.",
     "acceptance_criteria": [
      "Everybody is ill about as many days a year as the factory file says; every method meets the same ill people on the same days",
      "Nobody knows it before the morning of the first day, and no method can see how long it will last",
      "The wage is still paid, and the report says who was missing when",
      "Switched off, everybody plays as before, move for move"
     ],
     "subtasks": [],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E18-S01"
     ],
     "priority": "must",
     "size": "M",
     "estimate": {
      "tokens": 150000,
      "model": "opus",
      "why": "touches the simulator, the AI or the published numbers",
      "effort": "xhigh"
     },
     "tags": [],
     "check": "`bikefactory run` with illness switched on says who was missing",
     "status": "done",
     "result": {
      "prs": [
       128
      ],
      "model": "opus",
      "tokens": 200000
     }
    },
    {
     "id": "E20-S05",
     "title": "Seasonal people come when there is much to do",
     "type": "feature",
     "user_story": "As a boss, I want some people to work only in the busy weeks, so that a quiet season earns money too.",
     "description": "D-073. Switched off in data/factory.json, on in the example files with seasons, like the other new rules. The simplest way: the factory file marks people as seasonal, and before each week the method gives one number per shift; who comes follows the order in the file, so nobody is picked by name. The expert rule and the simple rule need a plain answer of their own: enough people for the work of this season and the pile. The learners need the choice and its facts, and a new network starts with everybody coming. The fixed costs were set for 220 orders a day: lower them in the example files, for both factories. Published numbers don't change until E15-S10. First measurement, expert rule, 8 quiet tuning runs: 40 people -$17,800 a week, 32 people -$6,900, 24 people -$11,800.",
     "acceptance_criteria": [
      "Before each week every method says how many seasonal people come, per shift, and only those are paid",
      "A quiet season earns money on tuning runs in both factories when the expert rule runs them, by more than the margin of error, and a usual one earns 3% to 8% of its sales",
      "Nobody is told about orders that have not come",
      "The report says how many people came each week and what they cost",
      "Switched off, every run stays the same as before"
     ],
     "subtasks": [],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E21-S06"
     ],
     "priority": "must",
     "size": "L",
     "estimate": {
      "tokens": 250000,
      "model": "opus",
      "why": "touches the simulator, the AI or the published numbers",
      "effort": "xhigh"
     },
     "tags": [],
     "check": "`bikefactory run` with the example file, for a quiet and a busy run",
     "status": "done",
     "result": {
      "prs": [
       117
      ],
      "model": "opus",
      "tokens": 640000
     }
    }
   ]
  },
  {
   "id": "E06",
   "phase": "M3",
   "title": "The website: see it, understand it, break it",
   "goal": "A public page where anyone sees the whole factory running, clicks any choice to see why the AI made it, watches the AI go from beginner to expert, and breaks things to see what happens.",
   "showcase_value": "What a recruiter actually opens. Understood in 30 seconds, interesting for 10 minutes.",
   "kb_refs": [
    "kb/01",
    "reports/ui-and-showcase.md"
   ],
   "stories": [
    {
     "id": "E06-S01",
     "title": "Decide the look and the screens",
     "type": "decision",
     "user_story": "As Leo, I want to choose this with its consequences in front of me: Does the preview show the right thing?",
     "description": "docs/preview.html is a clickable sketch made from real prototype data.",
     "acceptance_criteria": [
      "Leo sees each option with a concrete consequence, and chooses",
      "kb/04 records the choice and its Why; answered questions leave kb/03"
     ],
     "subtasks": [],
     "decision": {
      "question": "Does the preview show the right thing?",
      "options": [
       {
        "label": "A) One page: the factory in the centre, the AI's choice beside it, the learning slider below, what-if buttons on top",
        "pros": "Everything visible at once, nothing to find",
        "cons": "Dense on a phone"
       },
       {
        "label": "B) Separate pages: Factory, Brain, Training, What-if",
        "pros": "Room for detail",
        "cons": "Visitors miss pages they don't open"
       }
      ],
      "recommendation": "A, starting from docs/preview.html.",
      "blocks": [
       "E06-S03"
      ]
     },
     "resolves": [],
     "depends_on": [],
     "priority": "must",
     "size": "S",
     "estimate": {
      "tokens": 60000,
      "model": "opus",
      "why": "needs judgement with Leo",
      "effort": "high"
     },
     "tags": [
      "decision"
     ],
     "check": "kb/04 has the entry",
     "status": "done",
     "result": {
      "prs": [
       57
      ],
      "model": "opus"
     }
    },
    {
     "id": "E06-S02",
     "title": "Decide how the website is built and hosted",
     "type": "decision",
     "user_story": "As Leo, I want to choose this with its consequences in front of me: Which web tools and which host?",
     "description": "No extra notes.",
     "acceptance_criteria": [
      "Leo sees each option with a concrete consequence, and chooses",
      "kb/04 records the choice and its Why; answered questions leave kb/03"
     ],
     "subtasks": [],
     "decision": {
      "question": "Which web tools and which host?",
      "options": [
       {
        "label": "A) TypeScript + Svelte + canvas, on GitHub Pages",
        "pros": "Small, fast, free, no server to keep alive",
        "cons": "Fewer job adverts ask for Svelte"
       },
       {
        "label": "B) TypeScript + React + canvas, on GitHub Pages",
        "pros": "The most asked-for skill; also free",
        "cons": "More code for the same page"
       },
       {
        "label": "C) Python app (Streamlit) on a free server",
        "pros": "No web code",
        "cons": "Sleeps when unused, looks generic, can't animate 30 machines well"
       }
      ],
      "recommendation": "B if you want web jobs, otherwise A. Both need no server if the simulator runs in the browser (E02-S01 A).",
      "blocks": [
       "E06-S03"
      ]
     },
     "resolves": [],
     "depends_on": [
      "E02-S01"
     ],
     "priority": "must",
     "size": "S",
     "estimate": {
      "tokens": 60000,
      "model": "opus",
      "why": "needs judgement with Leo",
      "effort": "high"
     },
     "tags": [
      "decision"
     ],
     "check": "kb/04 has the entry",
     "status": "done",
     "result": {
      "prs": [
       58
      ],
      "model": "opus"
     }
    },
    {
     "id": "E06-S03",
     "title": "Put a first page online",
     "type": "feature",
     "user_story": "As a visitor, I want a link that opens instantly, so that I can look without installing anything.",
     "description": "No extra notes.",
     "acceptance_criteria": [
      "The page is public and rebuilt from main by CI",
      "It loads one recorded day"
     ],
     "subtasks": [],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E06-S01",
      "E06-S02",
      "E02-S05"
     ],
     "priority": "must",
     "size": "M",
     "estimate": {
      "tokens": 110000,
      "model": "sonnet",
      "why": "well-defined feature",
      "effort": "medium"
     },
     "tags": [],
     "check": "Open the public link",
     "status": "done",
     "result": {
      "prs": [
       60
      ],
      "model": "opus",
      "tokens": 178877
     }
    },
    {
     "id": "E06-S04",
     "title": "Show the whole factory running",
     "type": "feature",
     "user_story": "As a visitor, I want to see every machine, worker and order move through the day, so that I understand the job at a glance.",
     "description": "The map of E12 is the centre of the page.",
     "acceptance_criteria": [
      "All 30 machines, the workers on shift and the mechanic are visible with their state: working, idle, changing colour, broken and waiting, being repaired",
      "Bikes move from step to step; late and rush orders stand out without relying on colour alone",
      "Play, pause, speed and drag to any time",
      "What is on screen always matches the event log",
      "Every bike moves along the aisles, on the ways that the simulator counts",
      "It stays smooth on a phone"
     ],
     "subtasks": [],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E06-S03",
      "E06-S10",
      "E12-S05",
      "E06-S11"
     ],
     "priority": "must",
     "size": "L",
     "estimate": {
      "tokens": 200000,
      "model": "opus",
      "why": "well-defined feature",
      "effort": "high"
     },
     "tags": [],
     "check": "Play a day and compare one order with its journey in the terminal",
     "status": "done",
     "result": {
      "prs": [
       63
      ],
      "model": "opus",
      "tokens": 365849
     }
    },
    {
     "id": "E06-S05",
     "title": "Show the AI making a choice",
     "type": "feature",
     "user_story": "As a visitor, I want to click a choice and see the network think, so that the AI isn't a black box.",
     "description": "Measure 'what mattered' by changing one fact at a time and watching the score.",
     "acceptance_criteria": [
      "The possible trios (worker, bike, machine) are shown with their scores, and the winner is clear",
      "The network is drawn with the real signals of that choice",
      "One plain sentence says what mattered most, and it is measured, not guessed",
      "It shows what the expert rule would have picked"
     ],
     "subtasks": [],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E06-S04",
      "E05-S05",
      "E12-S07",
      "E16-S02",
      "E15-S04"
     ],
     "priority": "must",
     "size": "L",
     "estimate": {
      "tokens": 200000,
      "model": "opus",
      "why": "well-defined feature",
      "effort": "high"
     },
     "tags": [],
     "check": "Click any choice and read why",
     "status": "done",
     "result": {
      "prs": [
       147
      ],
      "model": "sonnet"
     }
    },
    {
     "id": "E06-S06",
     "title": "Show the AI learning",
     "type": "feature",
     "user_story": "As a visitor, I want to slide from the untrained AI to the trained one, so that I see learning happen.",
     "description": "The public page shows trainings that were made before (D-044); the training room (E17) is where you train yourself.",
     "acceptance_criteria": [
      "A curve shows the score per training round, with the expert rule and the genetic algorithm as lines",
      "Choosing a round replays the same day with that round's network",
      "Untrained and trained can be compared at the same minute of the same day",
      "It says that 5 networks were trained and that the middle one plays (D-037)"
     ],
     "subtasks": [],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E06-S04",
      "E05-S05",
      "E12-S07",
      "E16-S02"
     ],
     "priority": "must",
     "size": "L",
     "estimate": {
      "tokens": 200000,
      "model": "opus",
      "why": "well-defined feature",
      "effort": "high"
     },
     "tags": [],
     "check": "Slide from first to last round on one day",
     "status": "done",
     "result": {
      "prs": [
       76
      ],
      "model": "opus",
      "tokens": 278000
     }
    },
    {
     "id": "E06-S07",
     "title": "Let visitors break things",
     "type": "feature",
     "user_story": "As a visitor, I want to stop a machine, send workers home or add rush orders, so that I see how the AI reacts.",
     "description": "No extra notes.",
     "acceptance_criteria": [
      "Click a machine to break it now, with a small, medium or large breakdown, and see the brain send the mechanic",
      "Remove a worker or the mechanic, or add rush orders",
      "It shows before and after, for the AI and for the expert rule, on the same day",
      "Changes can be combined and undone"
     ],
     "subtasks": [],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E06-S04",
      "E07-S02",
      "E05-S05",
      "E16-S02"
     ],
     "priority": "must",
     "size": "L",
     "estimate": {
      "tokens": 200000,
      "model": "opus",
      "why": "well-defined feature",
      "effort": "high"
     },
     "tags": [],
     "check": "Break two welding machines at 10:00 and read the difference",
     "status": "done",
     "result": {
      "prs": [
       157
      ],
      "model": "sonnet",
      "tokens": 420000
     }
    },
    {
     "id": "E06-S08",
     "title": "Make it clear in 30 seconds",
     "type": "feature",
     "user_story": "As a recruiter, I want to understand the point without reading, so that I keep looking.",
     "description": "No extra notes. Seen on a phone of 390 pixels: the day is cut off (\"Monday of wee\"), and in \"My factory\" at 1280 x 800 the bar at the bottom covers the end of a long side panel (PRs 153 and 152).",
     "acceptance_criteria": [
      "The page opens already playing, with one sentence and one number that say what is special",
      "A short tour points at the four things to try",
      "Works on a phone, with a keyboard, and with animations reduced"
     ],
     "subtasks": [],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E06-S05",
      "E06-S06",
      "E06-S07",
      "E06-S12",
      "E18-S04",
      "E18-S12"
     ],
     "priority": "must",
     "size": "M",
     "estimate": {
      "tokens": 110000,
      "model": "opus",
      "why": "well-defined feature",
      "effort": "high"
     },
     "tags": [],
     "check": "Show it to someone who has never seen it and ask what it does",
     "status": "done",
     "result": {
      "prs": [
       167
      ],
      "model": "sonnet",
      "tokens": 308000
     }
    },
    {
     "id": "E06-S09",
     "title": "Check the website like a visitor",
     "type": "test",
     "user_story": "As Leo, I want the main visit tested in CI, so that the public link never breaks silently.",
     "description": "No extra notes.",
     "acceptance_criteria": [
      "One test plays a day, opens a choice, moves the learning slider and breaks a machine",
      "It fails if the page's numbers differ from the simulator's"
     ],
     "subtasks": [],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E06-S08"
     ],
     "priority": "should",
     "size": "M",
     "estimate": {
      "tokens": 110000,
      "model": "sonnet",
      "why": "well-defined feature",
      "effort": "medium"
     },
     "tags": [],
     "check": "Break the page on purpose: CI fails",
     "status": "todo"
    },
    {
     "id": "E06-S10",
     "title": "Decide the look of the floor",
     "type": "decision",
     "user_story": "As Leo, I want to choose this with its consequences in front of me: What does the living floor look like?",
     "description": "Colour never carries a meaning alone: late, rush and blocked also have a shape. See E06-S01 for the whole page.",
     "acceptance_criteria": [
      "Leo sees each option with a concrete consequence, and chooses",
      "kb/04 records the choice and its Why; answered questions leave kb/03"
     ],
     "subtasks": [],
     "decision": {
      "question": "What does the living floor look like?",
      "options": [
       {
        "label": "A) A glowing blueprint seen from above",
        "pros": "A dark plan, every bike a point of light with a trail, jams glow red-hot; clear even with 200 bikes, light on a phone",
        "cons": "Flat"
       },
       {
        "label": "B) A small world seen at an angle",
        "pros": "Machines and people look like a model you want to touch; still drawn in 2D",
        "cons": "All machines must be drawn by hand; things hide behind others"
       },
       {
        "label": "C) Real 3D",
        "pros": "The most spectacular",
        "cons": "D-019 left 3D out: heavy, slow on phones, and it takes the time of three other stories"
       }
      ],
      "recommendation": "A, with a sketch of A and B side by side before choosing.",
      "blocks": [
       "E06-S04"
      ]
     },
     "resolves": [],
     "depends_on": [],
     "priority": "must",
     "size": "S",
     "estimate": {
      "tokens": 60000,
      "model": "opus",
      "why": "needs judgement with Leo",
      "effort": "high"
     },
     "tags": [
      "decision"
     ],
     "check": "kb/04 has the entry",
     "status": "done",
     "result": {
      "prs": [
       56
      ],
      "model": "opus"
     }
    },
    {
     "id": "E06-S11",
     "title": "Play the real simulator in the browser",
     "type": "feature",
     "user_story": "As a visitor, I want to choose who runs each factory, so that I can compare any two brains on the same day.",
     "description": "D-020: one simulator, in Rust, also in the browser. Everything after this needs it: the moving floor (S04), the choices (S05), the learning (S06) and the what-ifs (S07). The luck of a week is drawn by Python, so the week itself comes as a file.",
     "acceptance_criteria": [
      "Each of the two factories has a menu of who decides: the simple rules, the expert rule, the genetic algorithm and the network, and the slider for saving paint when it is the network",
      "The browser plays the week itself, and every event is the same as in Python, for every method",
      "The page is ready to look at within 3 seconds on a phone, and stays usable while a week is played",
      "The expert rule's result on the same day stays in sight (D-039)"
     ],
     "subtasks": [],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E06-S03",
      "E12-S09"
     ],
     "priority": "must",
     "size": "M",
     "estimate": {
      "tokens": 180000,
      "model": "opus",
      "effort": "high",
      "why": "the browser and Python must agree"
     },
     "tags": [],
     "check": "Choose the expert rule on the left and compare its score with `bikefactory run`",
     "status": "done",
     "result": {
      "prs": [
       62
      ],
      "model": "opus",
      "tokens": 267767
     }
    },
    {
     "id": "E06-S12",
     "title": "Show why it jams",
     "type": "feature",
     "user_story": "As a visitor, I want to ask a jam where it comes from, so that I see why one choice matters three machines further.",
     "description": "Split from E06-S04. The report of `bikefactory run` already names the worst jams and what blocked machines waited for.",
     "acceptance_criteria": [
      "A jam is seen growing, and clicking it says which machine or step causes it",
      "Following one model shows its own route and the steps it skips",
      "A slider or button shows where bikes wait the most over a whole week, as heat on the map"
     ],
     "subtasks": [],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E06-S04",
      "E16-S02"
     ],
     "priority": "must",
     "size": "M",
     "estimate": {
      "tokens": 150000,
      "model": "opus",
      "effort": "high",
      "why": "must be true and easy to understand"
     },
     "tags": [],
     "check": "Click a red machine and compare the answer with the jams in `bikefactory run`",
     "status": "done",
     "result": {
      "prs": [
       74
      ],
      "model": "opus",
      "tokens": 162000
     }
    }
   ]
  },
  {
   "id": "E07",
   "phase": "M3",
   "title": "What-if",
   "goal": "A change to the day or the factory is a small readable file, and its effect is measured over many days for every method.",
   "showcase_value": "This is what a factory manager would pay for: test the bad day before it happens.",
   "kb_refs": [
    "kb/01"
   ],
   "stories": [
    {
     "id": "E07-S01",
     "title": "Decide how a what-if works",
     "type": "decision",
     "user_story": "As Leo, I want to choose this with its consequences in front of me: Is the AI trained again for each what-if, and what does it know?",
     "description": "No extra notes.",
     "acceptance_criteria": [
      "Leo sees each option with a concrete consequence, and chooses",
      "kb/04 records the choice and its Why; answered questions leave kb/03"
     ],
     "subtasks": [],
     "decision": {
      "question": "Is the AI trained again for each what-if, and what does it know?",
      "options": [
       {
        "label": "A) Same AI, no new training; it learns of the event when it happens",
        "pros": "The honest question: how does today's AI cope with a surprise? Instant on the website",
        "cons": "The AI may do badly on events it never met"
       },
       {
        "label": "B) Train again for each what-if",
        "pros": "Best possible answer",
        "cons": "Minutes of waiting; can't be live"
       }
      ],
      "recommendation": "A. Breakdowns are already in the training days, so the AI has met surprises.",
      "blocks": [
       "E07-S02"
      ]
     },
     "resolves": [
      "Q12",
      "Q13"
     ],
     "depends_on": [
      "E03-S06"
     ],
     "priority": "must",
     "size": "S",
     "estimate": {
      "tokens": 60000,
      "model": "opus",
      "why": "needs judgement with Leo",
      "effort": "high"
     },
     "tags": [
      "decision"
     ],
     "check": "kb/04 has the entry",
     "status": "done",
     "result": {
      "prs": [
       59
      ],
      "model": "opus"
     }
    },
    {
     "id": "E07-S02",
     "title": "Run a what-if",
     "type": "feature",
     "user_story": "As Leo, I want to break a machine, remove workers or add rush orders and see the effect, so that I know what a bad day costs.",
     "description": "No extra notes.",
     "acceptance_criteria": [
      "The three changes work alone and together",
      "Breaking a machine in the middle of a job pauses that job, as in D-022",
      "A breakdown of several days and a missing mechanic can be tried too",
      "Before and after use exactly the same day apart from the change",
      "The effect is given over many days with its margin of error, for the AI and the expert rule"
     ],
     "subtasks": [],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E07-S01",
      "E02-S05",
      "E02-S08",
      "E15-S04"
     ],
     "priority": "must",
     "size": "M",
     "estimate": {
      "tokens": 110000,
      "model": "opus",
      "why": "well-defined feature",
      "effort": "high"
     },
     "tags": [],
     "check": "`bikefactory whatif` with 3 of 5 welding machines down for 4 hours",
     "status": "done",
     "result": {
      "prs": [
       135
      ],
      "model": "opus",
      "tokens": 309000
     }
    }
   ]
  },
  {
   "id": "E23",
   "phase": "M3",
   "title": "Years, not weeks",
   "goal": "Orders never stop, seasons and prices move, and three years can be played on a normal computer, so that a better factory shows.",
   "showcase_value": "A company that lives for years, with crises and growth, and not a test of three weeks.",
   "kb_refs": [
    "kb/04 D-077"
   ],
   "stories": [
    {
     "id": "E23-S01",
     "title": "Orders that never stop",
     "type": "feature",
     "user_story": "As the boss of a growing factory, I want orders until the last day, along a curve that I give, so that a faster factory earns more.",
     "description": "D-077. Rust (made_up.rs, seasons.rs) already takes a number of days; today the season is fixed for the whole run and everybody goes on until the last bike. An unfinished late order must not be cheaper than a finished one. Orders come on every working day until the end, also for the 5 days after which nobody could finish them.",
     "acceptance_criteria": [
      "A run can be told how many weeks of orders it has, up to 156, and ends on that day; bikes that are not finished, material and machines then count for what they are worth",
      "The season moves through the year inside one run, and the usual amount follows a curve given as a few points (day, bikes a day)",
      "Same number, same orders for everybody; the runs of 3 weeks give the same results as before, to the cent",
      "No method can read how much of the run is left"
     ],
     "subtasks": [],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E21-S06"
     ],
     "priority": "must",
     "size": "L",
     "estimate": {
      "tokens": 220000,
      "model": "sonnet",
      "why": "touches the simulator: mistakes are hard to notice",
      "effort": "high"
     },
     "tags": [],
     "check": "`bikefactory run --weeks 52 --orders \"day 1: 100, day 260: 150\"`",
     "status": "done",
     "result": {
      "prs": [
       186
      ],
      "model": "sonnet",
      "tokens": 350000
     }
    },
    {
     "id": "E23-S02",
     "title": "Three years without filling the memory",
     "type": "feature",
     "user_story": "As a visitor, I want three years in my browser, so that the page does not crash.",
     "description": "Measured on 2026-12-30: 130 days keep a million events, 729 MB. Idea: keep the state at the start of each week and the sums of the week, and play a week again when somebody looks at it (the simulator is copyable and always gives the same). Stop a trial that passes 2 GB: this Mac has 8.",
     "acceptance_criteria": [
      "156 weeks of the small factory need less than 300 MB in the terminal and in the browser",
      "Every week can still be opened again and shows the same events, and the money of each week stays",
      "The time to play 156 weeks is measured and written down, for the expert rule and the network"
     ],
     "subtasks": [],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E23-S01"
     ],
     "priority": "must",
     "size": "L",
     "estimate": {
      "tokens": 220000,
      "model": "sonnet",
      "why": "touches the simulator: mistakes are hard to notice",
      "effort": "high"
     },
     "tags": [],
     "check": "Play 156 weeks and look at the memory",
     "status": "done",
     "result": {
      "prs": [
       196
      ],
      "model": "sonnet",
      "tokens": 510000
     }
    },
    {
     "id": "E23-S03",
     "title": "A world that changes without a word",
     "type": "feature",
     "user_story": "As Leo, I want surprises like in a real market, so that whoever runs the factory has to adapt.",
     "description": "D-077. How often and how large: look for real examples, else say that they are invented. In the trial of research_notes/director a jump of -45% to +65% came about once in 90 weeks. Off in all present factory files.",
     "acceptance_criteria": [
      "Demand can jump or fall for good, material and wages can become dearer, a customer can order a lot at once: each drawn before the run by its number, with how often and how large in the factory file",
      "Everybody meets the same surprises, and no method, fact or sentence tells them before they happen",
      "The report and the page say afterwards what happened and when"
     ],
     "subtasks": [],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E23-S01"
     ],
     "priority": "must",
     "size": "M",
     "estimate": {
      "tokens": 150000,
      "model": "sonnet",
      "why": "touches the simulator: mistakes are hard to notice",
      "effort": "high"
     },
     "tags": [],
     "check": "`bikefactory run --weeks 156` names the surprises",
     "status": "done",
     "result": {
      "prs": [
       198
      ],
      "model": "sonnet",
      "tokens": 322000
     }
    }
   ]
  },
  {
   "id": "E24",
   "phase": "M3",
   "title": "The director",
   "goal": "From the size, the budget and the orders alone, the AI buys, places, moves and sells machines and says how many people it needs, every Monday.",
   "showcase_value": "Three numbers in, a whole factory out, and it goes on growing by itself.",
   "kb_refs": [
    "kb/04 D-078"
   ],
   "stories": [
    {
     "id": "E24-S01",
     "title": "Hire people and let them go, by number",
     "type": "feature",
     "user_story": "As a boss, I want to ask for more or fewer people, so that the team fits the orders.",
     "description": "Beside seasonal people (D-073). New people know the step asked for and a few others, and get faster as E20-S01 and E20-S03 already do. Costs and weeks: look for sources, else say that they are invented (the trial used $3,000 and 3 weeks to hire, 4 weeks of wages to leave).",
     "acceptance_criteria": [
      "\"3 more who can weld\" or \"2 fewer in the evening\" costs money, takes weeks, and a new person is slow at first",
      "The method never names a person (D-064): a fixed rule of the game says who comes and who leaves, and no step loses its last person by it",
      "The plan of a boss can do it too: `--change \"day 6: hire 3 for Weld in the morning\"`",
      "The wages, the cost of hiring and of leaving stand in the money of the week"
     ],
     "subtasks": [],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E13-S04",
      "E20-S03"
     ],
     "priority": "must",
     "size": "L",
     "estimate": {
      "tokens": 220000,
      "model": "sonnet",
      "why": "touches the simulator: mistakes are hard to notice",
      "effort": "high"
     },
     "tags": [],
     "check": "A run with a hire in week 2 and a leave in week 6",
     "status": "done",
     "result": {
      "prs": [
       189
      ],
      "model": "sonnet",
      "tokens": 590000
     }
    },
    {
     "id": "E24-S02",
     "title": "Open an empty hall with a budget",
     "type": "feature",
     "user_story": "As a visitor, I want to give a size and a budget, so that a factory opens without me placing anything.",
     "description": "The place hardly mattered in research_notes/machine-choice, so a simple rule of the game places them (steps in order, room to wait beside them). The small factory, opened like this with its own 30 machines, must earn about what it earns today. In the trial, a budget spent on machines alone killed the factory in a few weeks.",
     "acceptance_criteria": [
      "From an empty hall, a list of machines and numbers of people becomes a factory that works: every machine has a place that carts can reach, and every step has a machine and people in each shift",
      "The rent follows the size of the hall",
      "What the budget or the room does not allow is refused with the reason; a budget too small for one machine for each step and 4 weeks of wages says so at once"
     ],
     "subtasks": [],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E24-S01"
     ],
     "priority": "must",
     "size": "M",
     "estimate": {
      "tokens": 170000,
      "model": "sonnet",
      "why": "touches the simulator: mistakes are hard to notice",
      "effort": "high"
     },
     "tags": [],
     "check": "`bikefactory open --size 78x36 --money 900000 --orders 100`",
     "status": "done",
     "result": {
      "prs": [
       194
      ],
      "model": "sonnet",
      "tokens": 293000
     }
    },
    {
     "id": "E24-S03",
     "title": "The factory in weeks",
     "type": "feature",
     "user_story": "As Leo, I want a quick copy of the factory that thinks in weeks, so that a director can learn in minutes.",
     "description": "Rust, beside the simulator and with the same factory file: ten steps, people by step, queues, late orders, reputation, material as money, hires, purchases that take weeks. research_notes/director/main.rs is a rough start: ideas, not code. Its few unknown numbers (how much a full floor slows down) are fitted on tuning runs. If 9 of 10 is not reached, stop and tell Leo: E24-S06 would then learn something wrong.",
     "acceptance_criteria": [
      "156 weeks take about a millisecond (0.7 ms at 100 bikes a day, 1.6 ms at 500)",
      "On 100 factories and plans that it was not fitted to, it says which of two plans earns more as the real simulator does in at least 9 of 10 pairs that differ clearly there",
      "How far its profit is off is written down, by size of factory and by how busy it is"
     ],
     "subtasks": [],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E23-S01",
      "E24-S02"
     ],
     "priority": "must",
     "size": "L",
     "estimate": {
      "tokens": 260000,
      "model": "sonnet",
      "why": "touches the simulator: mistakes are hard to notice",
      "effort": "high"
     },
     "tags": [],
     "check": "The table of quick against real",
     "status": "done",
     "result": {
      "prs": [
       199
      ],
      "model": "sonnet",
      "tokens": 290000
     }
    },
    {
     "id": "E24-S04",
     "title": "Ask the director every Monday",
     "type": "feature",
     "user_story": "As Leo, I want one question for each step and for the people, so that the AI decides and not a rule.",
     "description": "D-078, D-052. The rule by hand buys what will be too small when it arrives and keeps some weeks of wages. What nobody learned is a no.",
     "acceptance_criteria": [
      "Before the opening and every Monday: one more, one less, or nothing, again and again until it says nothing or the money is gone",
      "Its facts are shares and never names or sizes, and fit a factory of 10 or 200 machines; none tells how long the run still lasts",
      "A tuned rule by hand answers the same questions, as the opponent; so does trying each purchase (D-059)",
      "The log says each decision, the facts behind it and what it cost"
     ],
     "subtasks": [],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E24-S02"
     ],
     "priority": "must",
     "size": "L",
     "estimate": {
      "tokens": 240000,
      "model": "sonnet",
      "why": "touches the simulator: mistakes are hard to notice",
      "effort": "high"
     },
     "tags": [],
     "check": "`bikefactory run --weeks 52 --director rule`",
     "status": "done",
     "result": {
      "prs": [
       200
      ],
      "model": "sonnet",
      "tokens": 260000
     }
    },
    {
     "id": "E24-S05",
     "title": "Try the ideas before acting",
     "type": "feature",
     "user_story": "As a visitor, I want the AI to test its ideas first, so that it buys what really helps.",
     "description": "D-078. Today `--director try` plays from week 1 with an invented past, in one future, half a year ahead, and loses $8,447 ± 6,305 a week against nobody (PR 200). `play` in weeks.rs is 270 lines: cut it into its parts, so that it can begin and stop at any Monday. In the trial: 8 futures, every 4 weeks, +0.5 to +0.8 for good directors and +5.5 to +7.4 for stuck ones. Clear means more than the standard error there; try 2 as well. The check with a changed future is the one of research_notes/look-ahead.",
     "acceptance_criteria": [
      "The best few ideas and 'do nothing' are played for a year in the factory in weeks, in the same made-up futures for all; the best one is taken if it is clearly better",
      "The factory in weeks begins from this Monday: the bikes that wait and are late, the reputation, the people and machines that are there or on their way",
      "On 20 opened factories, 52 weeks in the real simulator, trying each purchase earns more than nobody, beyond the margin; if not, stop and tell Leo",
      "The futures are never the real one: changing everything that comes later changes no decision",
      "It takes less than a second for each Monday in the browser"
     ],
     "subtasks": [],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E24-S03",
      "E24-S04",
      "E24-S07"
     ],
     "priority": "must",
     "size": "M",
     "estimate": {
      "tokens": 160000,
      "model": "sonnet",
      "why": "new and easy to get wrong",
      "effort": "high"
     },
     "tags": [],
     "check": "A Monday with its ideas and what each would earn",
     "status": "done",
     "result": {
      "prs": [
       204
      ],
      "model": "sonnet",
      "tokens": 342000
     }
    },
    {
     "id": "E24-S06",
     "title": "Teach the director",
     "type": "feature",
     "user_story": "As Leo, I want it to learn in thousands of different factories, so that it can run one that it never saw.",
     "description": "D-078. First the six numbers of the quick factory are fitted again, on what single changes bring (purchases, sales, hires, leaving) and not on what whole runs earn: with the old ones quick and real gains had nothing to do with each other (correlation -0.01, PR 204), and a sale looks four times too bad. Then the learning: practice in the quick factory, and the last part in the real simulator with the expert rule on the floor (a year of an opened factory takes a few seconds; 84 weights). In the trial the genetic algorithm got stuck in 2 of 12 and the network in 6 of 10; the two stuck networks that were followed had never learned to let somebody go. 120 generations of 120 candidates took about 15 seconds there. The workers only run tiny trainings.",
     "acceptance_criteria": [
      "On factories that no fit saw, the quick factory says of single clear changes whether they earn or lose, right in at least 8 of 10; the PR shows it for each kind of change",
      "The last part of each training is played in the real simulator, and the report says what each part brought",
      "The genetic algorithm and a network learn the same questions with the same practice, from nothing, on runs of a year that begin at any moment",
      "A training that gets stuck is seen and said (for example it never lets anybody go), and the report shows every training, not only the good ones",
      "One command starts it, it goes on after a stop, and its time is measured before Leo starts the real one (D-032)"
     ],
     "subtasks": [],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E23-S03",
      "E24-S03",
      "E24-S04",
      "E24-S05",
      "E24-S07",
      "E24-S08"
     ],
     "priority": "must",
     "size": "L",
     "estimate": {
      "tokens": 240000,
      "model": "sonnet",
      "why": "learning can fail without a word",
      "effort": "high"
     },
     "tags": [],
     "check": "A tiny training of each",
     "status": "todo"
    },
    {
     "id": "E24-S07",
     "title": "Hire and let go with patience",
     "type": "feature",
     "user_story": "As Leo, I want rules as in real life, so that nobody is hired and let go week after week.",
     "description": "D-081. The rules are of the game (hiring.rs), so they also hold for the sentences of a boss; what can't be done is not offered to the director and the reason is said. The quick factory keeps them too. Also D-066: 6 points a good week in the long runs, in data/factory-with-director.json only. The numbers stand in the factory file.",
     "acceptance_criteria": [
      "Whoever has let somebody go hires nobody for 26 weeks, and whoever has hired lets nobody go for 26 weeks, in the whole factory",
      "The director is asked about people on the first Monday of every 4 weeks, about machines every Monday",
      "10 people or more let go within 8 weeks are paid 8 weeks of wages each, not 4",
      "In the runs with a director the reputation rises by 6 points in a good week; the published networks and the 3-week results stay the same"
     ],
     "subtasks": [],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E24-S04"
     ],
     "priority": "must",
     "size": "M",
     "estimate": {
      "tokens": 120000,
      "model": "sonnet",
      "why": "touches the simulator: mistakes are hard to notice",
      "effort": "high"
     },
     "tags": [],
     "check": "A run of 52 weeks with the rule by hand, and the same 20 factories measured again",
     "status": "done",
     "result": {
      "prs": [
       202
      ],
      "model": "sonnet",
      "tokens": 63000
     }
    },
    {
     "id": "E24-S08",
     "title": "Move a machine when the director says so",
     "type": "feature",
     "user_story": "As Leo, I want the director to move machines too, and that it takes time, so that a hall that has grown can be put in order.",
     "description": "D-078, D-059. Moving is there for the boss: the machine ends its job and stands still for 2 to 40 open hours (`moving_takes_hours`). The question, for each step: move the machine that stands farthest to the best free square. Its fact is how much of the way it saves, as a share. The quick factory needs the ways of the map for it, or nobody can learn or try it there. Measured once, for one small factory: even free, moving earned +$86 ± 213 a week (D-059), so an answer of 'almost never' may be right.",
     "acceptance_criteria": [
      "The director can move a machine on a Monday: the machine stands still as long as the factory file says, and the log says where from, where to, why, and how long",
      "The quick factory counts both the time that it stands still and the ways that get shorter",
      "On opened factories that have grown, moves are measured in the real simulator and in the quick one, and the PR says how far they agree"
     ],
     "subtasks": [],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E24-S05"
     ],
     "priority": "must",
     "size": "M",
     "estimate": {
      "tokens": 140000,
      "model": "sonnet",
      "why": "touches the simulator: mistakes are hard to notice",
      "effort": "high"
     },
     "tags": [],
     "check": "A grown factory before and after a move",
     "status": "done",
     "result": {
      "prs": [
       205
      ],
      "model": "sonnet",
      "tokens": 246000
     }
    }
   ]
  },
  {
   "id": "E25",
   "phase": "M3",
   "title": "A floor that adapts",
   "goal": "One network runs the floor of a factory that changes every month, and the whole is judged over three years.",
   "showcase_value": "The AI is not trained for one factory: it copes with one that it never saw.",
   "kb_refs": [
    "kb/04 D-079",
    "kb/04 D-078"
   ],
   "stories": [
    {
     "id": "E25-S01",
     "title": "Teach the floor in many situations, tried small",
     "type": "feature",
     "user_story": "As Leo, I want one network for changing factories, so that a purchase does not make it useless.",
     "description": "D-079. The published network loses to the expert rule in 6 of 8 runs of 26 weeks (tuning runs 5002 to 5009): it learned on 3 weeks. Look first at which facts depend on the size of the factory. Fixed time for the trial: 2 hours on 8 cores, started by Leo.",
     "acceptance_criteria": [
      "Runs to learn from differ in machines, people, season and queue, in the kinds of parts that are asked for (D-080), and begin in the middle of the life of a factory",
      "A small trial says whether it earns more than the expert rule on factories that it never saw, by more than the margin; the rule for yes or no is written before",
      "If not, the expert rule stays on the floor, and kb/05 says so"
     ],
     "subtasks": [],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E23-S02",
      "E24-S02",
      "E27-S02"
     ],
     "priority": "must",
     "size": "L",
     "estimate": {
      "tokens": 240000,
      "model": "sonnet",
      "why": "learning can fail without a word",
      "effort": "high"
     },
     "tags": [],
     "check": "The table of the small trial",
     "status": "todo"
    },
    {
     "id": "E25-S02",
     "title": "The big training for long runs",
     "type": "feature",
     "user_story": "As Leo, I want one set of commands, so that I start the training and find everything finished.",
     "description": "As docs/big-training.md for the small factory. Leo starts it (D-032).",
     "acceptance_criteria": [
      "Director and floor learn one after the other, each with its opponents, and it goes on after a stop, also on another Mac",
      "The hours are measured and told before",
      "How it is judged is written in kb/04 before it starts"
     ],
     "subtasks": [],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E23-S03",
      "E24-S05",
      "E24-S06",
      "E25-S01"
     ],
     "priority": "must",
     "size": "M",
     "estimate": {
      "tokens": 150000,
      "model": "sonnet",
      "why": "one mistake costs days",
      "effort": "high"
     },
     "tags": [],
     "check": "A rehearsal with 1 generation",
     "status": "todo"
    },
    {
     "id": "E25-S03",
     "title": "Judge three years",
     "type": "feature",
     "user_story": "As a visitor, I want to know if the AI builds the better factory, so that I can believe it.",
     "description": "D-078. New test numbers. A tie is a tie. If trying each purchase with the rule is as good, the page says so and D-078 is looked at again.",
     "acceptance_criteria": [
      "On factories, orders and surprises that nobody saw, over 3 years in the real simulator, once",
      "Against: a plan made at the opening and never changed, the rule by hand, and trying each purchase; the floor of all is the same, then once more with the network on the floor",
      "The report says win, tie or loss in profit with the margin, each training on its own, and what it costs when a surprise comes"
     ],
     "subtasks": [],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E25-S02"
     ],
     "priority": "must",
     "size": "M",
     "estimate": {
      "tokens": 150000,
      "model": "sonnet",
      "why": "the number that everybody will read",
      "effort": "high"
     },
     "tags": [],
     "check": "`bikefactory judge` for long runs",
     "status": "todo"
    }
   ]
  },
  {
   "id": "E26",
   "phase": "M3",
   "title": "Type three numbers, watch it grow",
   "goal": "A visitor types size, budget and orders, and watches the AI open a factory and change it week after week for three years.",
   "showcase_value": "The moment people show to a friend: my factory, built by an AI in front of my eyes.",
   "kb_refs": [
    "kb/04 D-077",
    "kb/04 D-078"
   ],
   "stories": [
    {
     "id": "E26-S01",
     "title": "A factory from three numbers",
     "type": "feature",
     "user_story": "As the boss of a bike factory, I want to type size, budget and orders, so that I have a factory in a minute.",
     "description": "Beside 'Today's factory' and 'An empty hall' in 'Create my factory'. All rules in Rust. That factory has stock, reputation and seasons, like the small one of the website.",
     "acceptance_criteria": [
      "Three fields: size of the hall, budget, bikes a day; the orders can also be drawn as a curve over three years by moving a few points",
      "A press on one button opens the hall: machines come in one by one with their price, then the people, and what is left of the budget stays on screen",
      "Placing everything by hand stays possible, as today",
      "It works with the keyboard and on a phone, and says in plain words when a budget is too small"
     ],
     "subtasks": [],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E24-S05",
      "E24-S06"
     ],
     "priority": "must",
     "size": "L",
     "estimate": {
      "tokens": 220000,
      "model": "sonnet",
      "why": "on the page, must look right",
      "effort": "high"
     },
     "tags": [],
     "check": "Open one with a small and one with a large budget",
     "status": "todo"
    },
    {
     "id": "E26-S02",
     "title": "Week after week, what it decides and why",
     "type": "feature",
     "user_story": "As a visitor, I want to follow three years of decisions, so that I see it think.",
     "description": "Replaces E14-S01. The page plays ahead in the background and never waits. Nothing staged: a random factory opens for a new visitor.",
     "acceptance_criteria": [
      "Three years run by at about a week a second, or stop at any day in 3D; machines arrive, move and leave, people come and go",
      "A list of the decisions: the week, what, why in one sentence, what the other ideas would have earned, and later what it really brought",
      "Money, bikes, people and machines over the weeks, beside the same factory with a plan that never changes",
      "A purchase that turned out badly is shown too, and so is every surprise"
     ],
     "subtasks": [],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E23-S02",
      "E26-S01"
     ],
     "priority": "must",
     "size": "L",
     "estimate": {
      "tokens": 260000,
      "model": "sonnet",
      "why": "on the page, must look right",
      "effort": "high"
     },
     "tags": [],
     "check": "Play three years",
     "status": "todo"
    },
    {
     "id": "E26-S03",
     "title": "Change the world while it runs",
     "type": "feature",
     "user_story": "As a visitor, I want to double the orders or cut the budget in the middle, so that I see it adapt.",
     "description": "As the what-if of today (E06-S07), for weeks and not for minutes.",
     "acceptance_criteria": [
      "From any week: orders up or down for good, dearer material, a gift or a loss of money, a machine gone",
      "The run goes on from there; the decisions that change are marked, and the money with and without stands side by side",
      "Each change can be taken back"
     ],
     "subtasks": [],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E26-S02"
     ],
     "priority": "must",
     "size": "M",
     "estimate": {
      "tokens": 170000,
      "model": "sonnet",
      "why": "on the page, must look right",
      "effort": "high"
     },
     "tags": [],
     "check": "Double the orders in week 60",
     "status": "todo"
    }
   ]
  },
  {
   "id": "E27",
   "phase": "M3",
   "title": "Parts like in a real factory",
   "goal": "Bikes are made of different tubes, wheels, groupsets and saddles; whoever runs the factory has to foresee which ones to buy, and each of them can be seen in 3D.",
   "showcase_value": "Not one pile of wheels, but the right wheels: the AI has to read what customers begin to want.",
   "kb_refs": [
    "kb/04 D-080",
    "kb/04 D-065",
    "kb/04 D-072"
   ],
   "stories": [
    {
     "id": "E27-S01",
     "title": "Kinds of tubes, wheels, groupsets and saddles",
     "type": "feature",
     "user_story": "As the boss of a bike factory, I want each model to need its own parts, so that I have to buy the right ones and not only enough.",
     "description": "D-080 has the table. `only_for` of a material does most of it already, so look first at how little is needed. A new example file like the others (`same_as`), off everywhere else: the published networks learned without it. Look at whoever thinks about 'the material of a step' and would now see 13 instead of 5.",
     "acceptance_criteria": [
      "Three kinds of tubes, four of wheels, three of groupsets and three of saddles, each with its delivery times, its place in m³ and the models that need it, in an example data file; invented numbers say so",
      "A bike whose kind is missing waits, also when another kind of the same part lies in the warehouse",
      "The simple rule and the expert rule buy each kind; the report says what each earns with and without kinds, with the margin of error",
      "Kinds of one part are known as such (4 kinds of wheels), for the terminal and for the page",
      "Without the new file every run is the same as before, to the cent"
     ],
     "subtasks": [],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E21-S04"
     ],
     "priority": "must",
     "size": "M",
     "estimate": {
      "tokens": 150000,
      "model": "sonnet",
      "why": "touches the simulator: mistakes are hard to notice",
      "effort": "high"
     },
     "tags": [],
     "check": "`bikefactory show factory` with the new file, and a run in which one kind of wheels runs out",
     "status": "done",
     "result": {
      "prs": [
       187
      ],
      "model": "sonnet",
      "tokens": 260000
     }
    },
    {
     "id": "E27-S02",
     "title": "What customers want changes slowly",
     "type": "feature",
     "user_story": "As Leo, I want fashions and seasons for each model, so that a good buyer can see them coming.",
     "description": "D-080. Today each week draws anew how often each model is asked for, so nothing in the past helps to foresee it: only the pile of known orders does. The luck of a run must stay its own, and a week must be the same whatever the length of the run (E23-S01).",
     "acceptance_criteria": [
      "What is asked for of each model moves slowly from week to week and through the year (kids' bikes before Christmas), drawn before the run by its number; how much and how slowly stand in the data file",
      "Whoever buys can see what was ordered lately of the models that need a kind, compared with usual, and never what will come",
      "Shown with numbers: somebody who looks at the last weeks foresees the next month better than somebody who takes the average, by more than the margin of error",
      "Off in all present factory files, and then every run is the same as before"
     ],
     "subtasks": [],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E27-S01",
      "E23-S01"
     ],
     "priority": "must",
     "size": "M",
     "estimate": {
      "tokens": 160000,
      "model": "sonnet",
      "why": "touches the simulator: mistakes are hard to notice",
      "effort": "high"
     },
     "tags": [],
     "check": "The table: error of the forecast with and without a look at the last weeks",
     "status": "done",
     "result": {
      "prs": [
       191
      ],
      "model": "sonnet",
      "tokens": 354000
     }
    },
    {
     "id": "E27-S03",
     "title": "The kinds in the warehouse, on the page",
     "type": "feature",
     "user_story": "As a visitor, I want to see which wheels run out, so that I understand what the AI buys.",
     "description": "Shelves, panel and what-if already work with any number of materials; 19 lines would be too many, so group them as the colours of the paint are. No list may get longer than today unless something is short.",
     "acceptance_criteria": [
      "The warehouse panel shows one line for each part with its kinds behind it, and a kind that is short comes to the top by its name",
      "The panel says what was bought this morning, by kind, and how many bikes are ordered that need it",
      "The shelves of the hall show the kinds as different things"
     ],
     "subtasks": [],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E27-S01",
      "E27-S04"
     ],
     "priority": "must",
     "size": "M",
     "estimate": {
      "tokens": 140000,
      "model": "sonnet",
      "why": "a page that has to stay simple",
      "effort": "high"
     },
     "tags": [],
     "check": "Open the example factory on the page and let one kind run out",
     "status": "done",
     "result": {
      "prs": [
       192
      ],
      "model": "sonnet",
      "tokens": 357000
     }
    },
    {
     "id": "E27-S04",
     "title": "Each model has its own bike in 3D",
     "type": "feature",
     "user_story": "As a visitor, I want to recognise a cargo bike, a kids' bike and a racing bike, so that the factory looks real.",
     "description": "Today all 12 models have one and the same shape (web/src/hall/bikes.ts). Built from the shapes in shapes.ts, no files to load. How a model looks is only drawing: a table by name, and a usual bike for a model that somebody made up. Does not wait for the rules.",
     "acceptance_criteria": [
      "Each of the 12 models is recognised by its shape: frame, size and width of the wheels, groupset, saddle and handlebar, motor and battery",
      "The bikes still grow step by step, fit in the machines, in the hands, on the carts and in the yard, in the small factory and in the mega factory",
      "A model with an unknown name gets the usual bike",
      "The page is as fast as before (measured), and works on a phone"
     ],
     "subtasks": [],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E16-S01"
     ],
     "priority": "must",
     "size": "L",
     "estimate": {
      "tokens": 200000,
      "model": "sonnet",
      "why": "3D has to be looked at again and again",
      "effort": "high"
     },
     "tags": [],
     "check": "The website: a picture of the 12 bikes beside each other",
     "status": "done",
     "result": {
      "prs": [
       190
      ],
      "model": "sonnet",
      "tokens": 355000
     }
    }
   ]
  },
  {
   "id": "E08",
   "phase": "M3",
   "title": "Tell the story",
   "goal": "The README, the explanation page and the release let a stranger understand, check and reproduce the project.",
   "showcase_value": "Recruiters read for one minute; engineers check the claims. Both must leave convinced.",
   "kb_refs": [
    "kb/01"
   ],
   "stories": [
    {
     "id": "E08-S01",
     "title": "Write the README and record the GIF",
     "type": "docs",
     "user_story": "As a recruiter, I want the point in one screen, so that I open the demo.",
     "description": "No extra notes.",
     "acceptance_criteria": [
      "One sentence, one GIF, one results table, one link, then details",
      "Every result comes from a file in results/ written by code",
      "It says what is not proven: simulated data, one factory, our own days"
     ],
     "subtasks": [],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E12-S08",
      "E06-S08",
      "E11-S05"
     ],
     "priority": "must",
     "size": "M",
     "estimate": {
      "tokens": 110000,
      "model": "opus",
      "why": "well-defined feature",
      "effort": "high"
     },
     "tags": [],
     "check": "A friend explains the project back after one minute",
     "status": "todo"
    },
    {
     "id": "E08-S02",
     "title": "Explain how the AI works",
     "type": "docs",
     "user_story": "As an engineer, I want the method in plain words and pictures, so that I can judge it.",
     "description": "No extra notes.",
     "acceptance_criteria": [
      "Covers the choice, learning from nothing, the goals that pull against each other, and what went wrong on the way",
      "Includes that the genetic algorithm beat the first network"
     ],
     "subtasks": [],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E12-S08",
      "E11-S05"
     ],
     "priority": "must",
     "size": "M",
     "estimate": {
      "tokens": 110000,
      "model": "opus",
      "why": "well-defined feature",
      "effort": "high"
     },
     "tags": [],
     "check": "Read it in 5 minutes",
     "status": "todo"
    },
    {
     "id": "E08-S03",
     "title": "Reproduce everything with one command",
     "type": "chore",
     "user_story": "As an engineer, I want to get the published table on my machine, so that I believe it.",
     "description": "No extra notes.",
     "acceptance_criteria": [
      "From a fresh clone, one command trains a short run and prints the comparison",
      "Another one checks the published network on the test days"
     ],
     "subtasks": [],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E12-S07",
      "E11-S05"
     ],
     "priority": "must",
     "size": "S",
     "estimate": {
      "tokens": 60000,
      "model": "sonnet",
      "why": "well-defined feature",
      "effort": "medium"
     },
     "tags": [],
     "check": "Try it in a fresh clone",
     "status": "todo"
    },
    {
     "id": "E08-S04",
     "title": "Release v1.0",
     "type": "chore",
     "user_story": "As Leo, I want a finished version, so that I can put it on my CV.",
     "description": "No extra notes. Measure a training on the page in Safari and Firefox too (E18-S05): Safari needs its setting for remote automation, which is Leo's to switch on, and Firefox is not installed. Also how much slower than the terminal it is on a quiet computer: 13% and 2% beside other programs, but one core alone was about 30% slower.",
     "acceptance_criteria": [
      "A reviewer goes through the site, README and claims from a fresh clone; its findings are fixed",
      "v1.0 is tagged with release notes"
     ],
     "subtasks": [],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E08-S01",
      "E08-S02",
      "E08-S03",
      "E06-S09",
      "E18-S06",
      "E18-S07",
      "E15-S05",
      "E25-S03",
      "E26-S03"
     ],
     "priority": "must",
     "size": "S",
     "estimate": {
      "tokens": 60000,
      "model": "opus",
      "why": "well-defined feature",
      "effort": "high"
     },
     "tags": [],
     "check": "The release page",
     "status": "todo"
    }
   ]
  },
  {
   "id": "E09",
   "phase": "M4",
   "title": "Live twin (only if v1.0 is out)",
   "goal": "A separate program plays the real factory and drifts from the plan; the twin follows it, notices, and answers with new choices.",
   "showcase_value": "Makes the word 'twin' fully earned: data flows both ways.",
   "kb_refs": [
    "kb/01"
   ],
   "stories": [
    {
     "id": "E09-S01",
     "title": "Decide if the live twin is worth building",
     "type": "decision",
     "user_story": "As Leo, I want to choose this with its consequences in front of me: After v1.0, is this the best next thing?",
     "description": "No extra notes.",
     "acceptance_criteria": [
      "Leo sees each option with a concrete consequence, and chooses",
      "kb/04 records the choice and its Why; answered questions leave kb/03"
     ],
     "subtasks": [],
     "decision": {
      "question": "After v1.0, is this the best next thing?",
      "options": [
       {
        "label": "A) Build it",
        "pros": "Earns 'digital twin' in the strict sense",
        "cons": "The 'real' factory is still a program"
       },
       {
        "label": "B) Stop at v1.0",
        "pros": "A finished project",
        "cons": "It must be called a simulation-based twin"
       }
      ],
      "recommendation": "Decide after feedback on v1.0.",
      "blocks": [
       "E09-S02"
      ]
     },
     "resolves": [],
     "depends_on": [
      "E08-S04"
     ],
     "priority": "must",
     "size": "S",
     "estimate": {
      "tokens": 60000,
      "model": "opus",
      "why": "needs judgement with Leo",
      "effort": "high"
     },
     "tags": [
      "decision"
     ],
     "check": "kb/04 has the entry",
     "status": "todo"
    },
    {
     "id": "E09-S02",
     "title": "Follow a factory that drifts from the plan",
     "type": "feature",
     "user_story": "As Leo, I want the twin to follow a factory it doesn't control, so that it reacts to reality.",
     "description": "No extra notes.",
     "acceptance_criteria": [
      "The twin's state matches the emulated factory after every event",
      "It warns when steps take longer than the model expects"
     ],
     "subtasks": [],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E09-S01"
     ],
     "priority": "could",
     "size": "L",
     "estimate": {
      "tokens": 200000,
      "model": "opus",
      "why": "well-defined feature",
      "effort": "high"
     },
     "tags": [],
     "check": "Run both and slow one machine down",
     "status": "todo"
    },
    {
     "id": "E09-S03",
     "title": "Send choices back",
     "type": "feature",
     "user_story": "As Leo, I want the twin's choices to run the emulated factory, so that the loop is closed.",
     "description": "No extra notes.",
     "acceptance_criteria": [
      "The emulated factory does what the twin chooses",
      "The result is compared with a factory run by the expert rule"
     ],
     "subtasks": [],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E09-S02"
     ],
     "priority": "could",
     "size": "M",
     "estimate": {
      "tokens": 110000,
      "model": "opus",
      "why": "well-defined feature",
      "effort": "high"
     },
     "tags": [],
     "check": "Run a day in the loop",
     "status": "todo"
    }
   ]
  },
  {
   "id": "E10",
   "phase": "M5",
   "title": "The people: stats, places, shifts and breaks",
   "goal": "Each worker is a person with their own stats, and Leo, a visitor or the AI can decide who works where and when, with shifts and breaks that are respected.",
   "showcase_value": "Turns 40 anonymous workers into a team to manage: the most human and most game-like part of the page.",
   "kb_refs": [
    "kb/01"
   ],
   "stories": [
    {
     "id": "E10-S01",
     "title": "Decide which stats a worker has",
     "type": "decision",
     "user_story": "As Leo, I want to choose this with its consequences in front of me: What describes a worker, and does it change over time?",
     "description": "No extra notes.",
     "acceptance_criteria": [
      "Leo sees each option with a concrete consequence, and chooses",
      "kb/04 records the choice and its Why; answered questions leave kb/03"
     ],
     "subtasks": [],
     "decision": {
      "question": "What describes a worker, and does it change over time?",
      "options": [
       {
        "label": "A) Fixed stats: skills and speed at each step, plus results measured in the simulator (bikes done, busy time, late bikes)",
        "pros": "Clear, easy to check, nothing new for the AI to learn",
        "cons": "People never improve or tire"
       },
       {
        "label": "B) A, plus tiredness during the shift that a break removes",
        "pros": "Makes breaks a real choice: too few and work slows down",
        "cons": "One more rule; the network must see it and be trained again"
       },
       {
        "label": "C) B, plus learning by doing over several days",
        "pros": "People grow, as in a management game",
        "cons": "Needs a simulation over several days; much more to explain"
       }
      ],
      "recommendation": "B: without tiredness a break only costs time, so there would be nothing interesting to decide.",
      "blocks": [
       "E10-S03"
      ]
     },
     "resolves": [],
     "depends_on": [
      "E08-S04"
     ],
     "priority": "should",
     "size": "S",
     "estimate": {
      "tokens": 60000,
      "model": "opus",
      "why": "needs judgement with Leo",
      "effort": "high"
     },
     "tags": [
      "decision"
     ],
     "check": "kb/04 has the entry",
     "status": "todo"
    },
    {
     "id": "E10-S02",
     "title": "Decide who assigns the workers",
     "type": "decision",
     "user_story": "As Leo, I want to choose this with its consequences in front of me: Who chooses each worker's place and hours?",
     "description": "No extra notes.",
     "acceptance_criteria": [
      "Leo sees each option with a concrete consequence, and chooses",
      "kb/04 records the choice and its Why; answered questions leave kb/03"
     ],
     "subtasks": [],
     "decision": {
      "question": "Who chooses each worker's place and hours?",
      "options": [
       {
        "label": "A) Leo or the visitor sets it; the brain gives out work inside it",
        "pros": "Simple and hands-on: move people, see the effect",
        "cons": "The best assignment has to be found by hand"
       },
       {
        "label": "B) A, and the AI can propose an assignment for the day",
        "pros": "Strong demo: beat the AI's team plan",
        "cons": "A second thing to train or search, with its own fair comparison"
       }
      ],
      "recommendation": "A first, then B as its own story (E10-S07), because B needs A to work.",
      "blocks": [
       "E10-S04"
      ]
     },
     "resolves": [],
     "depends_on": [
      "E08-S04"
     ],
     "priority": "should",
     "size": "S",
     "estimate": {
      "tokens": 60000,
      "model": "opus",
      "why": "needs judgement with Leo",
      "effort": "high"
     },
     "tags": [
      "decision"
     ],
     "check": "kb/04 has the entry",
     "status": "todo"
    },
    {
     "id": "E10-S03",
     "title": "Give every worker stats, a shift and breaks",
     "type": "feature",
     "user_story": "As Leo, I want each worker to have stats, working hours and breaks, so that the factory behaves like a real team.",
     "description": "No extra notes.",
     "acceptance_criteria": [
      "Each worker's stats, shift and breaks are in the factory file and can be changed there",
      "Nobody starts a job outside their shift or during a break; a job already started is finished first",
      "Different workers can have different shifts and break times",
      "A day reports each worker's results: jobs done, busy, waiting and break time"
     ],
     "subtasks": [],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E10-S01"
     ],
     "priority": "should",
     "size": "L",
     "estimate": {
      "tokens": 200000,
      "model": "opus",
      "why": "touches the simulator, the AI or the main page",
      "effort": "high"
     },
     "tags": [],
     "check": "Give one worker a late shift and a long break, and read their day",
     "status": "todo"
    },
    {
     "id": "E10-S04",
     "title": "Assign workers to a place and a time",
     "type": "feature",
     "user_story": "As Leo, I want to say who works at which step and when, so that I can organise the team.",
     "description": "No extra notes.",
     "acceptance_criteria": [
      "A worker can be given one or more steps for part of the day, for example welding until noon, then painting",
      "An impossible assignment is refused with the reason: a missing skill, outside the shift, or two places at once",
      "The brain only gives a worker jobs that fit their assignment",
      "A worker without an assignment works as today",
      "The effect is measured over many days with its margin of error"
     ],
     "subtasks": [],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E10-S02",
      "E10-S03"
     ],
     "priority": "should",
     "size": "L",
     "estimate": {
      "tokens": 200000,
      "model": "opus",
      "why": "touches the simulator, the AI or the main page",
      "effort": "high"
     },
     "tags": [],
     "check": "Move two workers to welding for the morning and compare",
     "status": "todo"
    },
    {
     "id": "E10-S05",
     "title": "Judge the AI again with the new rules",
     "type": "test",
     "user_story": "As Leo, I want the network trained and compared again, so that the published numbers stay true.",
     "description": "No extra notes.",
     "acceptance_criteria": [
      "The network knows about breaks and assignments and is trained again",
      "The comparison table is redone with the same rules for every method"
     ],
     "subtasks": [],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E10-S04"
     ],
     "priority": "should",
     "size": "M",
     "estimate": {
      "tokens": 110000,
      "model": "opus",
      "why": "touches the simulator, the AI or the main page",
      "effort": "high"
     },
     "tags": [],
     "check": "Read the new report",
     "status": "todo"
    },
    {
     "id": "E10-S06",
     "title": "Manage the team on the website",
     "type": "feature",
     "user_story": "As a visitor, I want to open a worker, see their stats and move them, so that I can try to organise the day better.",
     "description": "No extra notes.",
     "acceptance_criteria": [
      "Clicking a worker shows their stats, shift, breaks and what they are doing",
      "A worker can be moved to another step or time, also with a keyboard",
      "The day is replayed with the change, before and after"
     ],
     "subtasks": [],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E10-S04",
      "E10-S05"
     ],
     "priority": "should",
     "size": "L",
     "estimate": {
      "tokens": 200000,
      "model": "opus",
      "why": "touches the simulator, the AI or the main page",
      "effort": "high"
     },
     "tags": [],
     "check": "Move a worker and read the difference",
     "status": "todo"
    },
    {
     "id": "E10-S07",
     "title": "Let the AI propose a team plan",
     "type": "feature",
     "user_story": "As a visitor, I want the AI to propose who works where, so that I can compare it with my own plan.",
     "description": "No extra notes.",
     "acceptance_criteria": [
      "The proposal respects skills, shifts and breaks",
      "It is compared with the usual plan on days it never saw, and a tie is called a tie"
     ],
     "subtasks": [],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E10-S05"
     ],
     "priority": "could",
     "size": "L",
     "estimate": {
      "tokens": 200000,
      "model": "opus",
      "why": "touches the simulator, the AI or the main page",
      "effort": "high"
     },
     "tags": [],
     "check": "Ask for a plan and compare it with the usual one",
     "status": "todo"
    }
   ]
  },
  {
   "id": "E13",
   "phase": "M3",
   "title": "The machine market: a brain that builds its factory",
   "goal": "With a budget, the brain buys, sells and moves machines, finds the best place for each, and shows on weeks it never saw that its factory is better.",
   "showcase_value": "The AI does not only run the factory, it redesigns it, and can prove that the new machine was worth its price.",
   "kb_refs": [
    "kb/04 D-030"
   ],
   "stories": [
    {
     "id": "E13-S01",
     "title": "Decide how the machine to buy is found",
     "type": "decision",
     "user_story": "As Leo, I want to choose this with its consequences in front of me: How does the brain decide to buy, sell or move a machine?",
     "description": "Decided: D-059, try each purchase on the same weeks and keep the best. The options below are the old ones.",
     "acceptance_criteria": [
      "Leo sees each option with a concrete consequence, and chooses",
      "kb/04 records the choice and its Why; answered questions leave kb/03"
     ],
     "subtasks": [],
     "decision": {
      "question": "How does the brain decide to buy, sell or move a machine?",
      "options": [
       {
        "label": "A) A second, slow brain: the architect",
        "pros": "Between two weeks it tries many changes in the simulator and keeps the best one; the fast brain then runs the new factory. Easy to explain and to prove",
        "cons": "It thinks for minutes, not at once"
       },
       {
        "label": "B) One network does it all",
        "pros": "A single brain, the purest picture",
        "cons": "A purchase pays off weeks later, after about 40,000 other choices: very hard to learn, probably unstable"
       },
       {
        "label": "C) Only people buy, the brain advises",
        "pros": "Simple, and visitors play",
        "cons": "The AI no longer builds its own factory, which was the idea"
       }
      ],
      "recommendation": "A. The fast brain judges each option by facts such as room and queues, so it should be able to run a factory with one machine more without starting again; E13-S05 checks that.",
      "blocks": [
       "E13-S04",
       "E13-S05"
      ]
     },
     "resolves": [],
     "depends_on": [
      "E12-S01"
     ],
     "priority": "must",
     "size": "S",
     "estimate": {
      "tokens": 60000,
      "model": "opus",
      "why": "needs judgement with Leo",
      "effort": "high"
     },
     "tags": [
      "decision"
     ],
     "check": "kb/04 has the entry",
     "status": "done"
    },
    {
     "id": "E13-S02",
     "title": "Decide what a machine costs",
     "type": "decision",
     "user_story": "As Leo, I want to choose this with its consequences in front of me: What stops the brain from buying everything?",
     "description": "D-045 gives real money before this story, so coins are no longer needed (option B). No extra notes.",
     "acceptance_criteria": [
      "Leo sees each option with a concrete consequence, and chooses",
      "kb/04 records the choice and its Why; answered questions leave kb/03"
     ],
     "subtasks": [],
     "decision": {
      "question": "What stops the brain from buying everything?",
      "options": [
       {
        "label": "A) A fixed budget in coins",
        "pros": "Works without the money stage (E11); everybody gets the same budget, so it is a fair contest",
        "cons": "Coins don't say if the factory makes a profit"
       },
       {
        "label": "B) Real money, after E11",
        "pros": "A machine must pay itself back: the question of a real factory",
        "cons": "Waits until all of E11 is built"
       },
       {
        "label": "C) Only the room limits it",
        "pros": "The simplest",
        "cons": "Buying is always good until the floor is full, which is not a real choice"
       }
      ],
      "recommendation": "B: the money exists since E11, so a machine must pay itself back.",
      "blocks": [
       "E13-S03"
      ]
     },
     "resolves": [],
     "depends_on": [
      "E12-S01"
     ],
     "priority": "must",
     "size": "S",
     "estimate": {
      "tokens": 60000,
      "model": "opus",
      "why": "needs judgement with Leo",
      "effort": "high"
     },
     "tags": [
      "decision"
     ],
     "check": "kb/04 has the entry",
     "status": "done"
    },
    {
     "id": "E13-S03",
     "title": "List the machines that can be bought and sold",
     "type": "feature",
     "user_story": "As the boss of a bike factory, I want to compare machines with my own prices, so that the advice is about real offers.",
     "description": "D-058, D-059. One machine for each of the 10 steps, no more. Prices are examples and the page says so; everybody can type in their own.",
     "acceptance_criteria": [
      "Each machine has a price, a price when it is sold, and the days until delivery",
      "Every price can be changed",
      "What is impossible is refused with the reason"
     ],
     "subtasks": [],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E13-S02",
      "E12-S04",
      "E18-S01"
     ],
     "priority": "must",
     "size": "M",
     "estimate": {
      "tokens": 110000,
      "model": "opus",
      "why": "well-defined feature",
      "effort": "high"
     },
     "tags": [],
     "check": "`bikefactory show machines`",
     "status": "done",
     "result": {
      "prs": [
       108
      ],
      "model": "opus",
      "tokens": 181519
     }
    },
    {
     "id": "E13-S04",
     "title": "Buy, move and sell machines",
     "type": "feature",
     "user_story": "As Leo, I want the factory to change from week to week, so that a run is a story of growth.",
     "description": "Moving is not free: the machine stands still while it is moved and set up again. A run of 3 weeks sees only one season (D-072): a machine sold in a quiet one must not look free because the run ends before the busy one. Count at the end what it is worth to still have it. Leo, 2026-12-28: no machine is sold for a quiet season and bought back for a busy one, so a method never sells one during a run (D-072). From E18-S12: on the page \"My factory\", the money to invest and the prices of the machines can be set, once they do something.",
     "acceptance_criteria": [
      "A machine is bought, delivered some days later, put on the map and used, and the log says so",
      "A move takes time and stops the machine; a sale frees its room",
      "What doesn't fit, can't be reached or can't be paid is refused with the reason, and nothing changes",
      "Several weeks run in a row, with the factory each week left behind",
      "Money to invest and the prices of the machines can be set on the page of the own factory"
     ],
     "subtasks": [],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E13-S01",
      "E13-S03",
      "E12-S05"
     ],
     "priority": "must",
     "size": "L",
     "estimate": {
      "tokens": 200000,
      "model": "opus",
      "why": "engine: mistakes are hard to notice",
      "effort": "xhigh"
     },
     "tags": [],
     "check": "Run a month with a purchase in week 2",
     "status": "done",
     "result": {
      "prs": [
       124
      ],
      "model": "opus",
      "tokens": 780000
     }
    },
    {
     "id": "E13-S05",
     "title": "Say which machine to buy",
     "type": "feature",
     "user_story": "As the boss of a bike factory, I want to know which machine to buy first, so that my money goes where it earns the most.",
     "description": "D-059: play the same tuning weeks once with each purchase or sale, keep the best, and try again with it. Weeks that chose nothing then judge the result. Judge over all seasons (D-072), not only quiet or busy ones. A purchase or a sale has to pay over a whole year of seasons, with what is lost by selling and the days until delivery. Simplest way: compare weeks with the machine there from the first day with the same weeks without it, take off its wear, and add the days until delivery to the time until it is paid back. So no long runs are needed for a paint booth that takes 40 days to come.",
     "acceptance_criteria": [
      "Each purchase and sale has its extra profit a week, the margin of error and the weeks until it is paid back",
      "The gain that is shown comes from weeks that did not choose the machine; a tie is a tie",
      "If buying nothing is best, it says so",
      "It is measured what training again for the new factory would add"
     ],
     "subtasks": [],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E13-S04",
      "E12-S06"
     ],
     "priority": "must",
     "size": "L",
     "estimate": {
      "tokens": 200000,
      "model": "opus",
      "why": "a new kind of search, judged honestly",
      "effort": "xhigh"
     },
     "tags": [],
     "check": "`bikefactory advice` shows the table",
     "status": "done",
     "result": {
      "prs": [
       127
      ],
      "model": "opus",
      "tokens": 356000
     }
    }
   ]
  },
  {
   "id": "E14",
   "phase": "M7",
   "title": "The market on screen",
   "goal": "The visitor gets the same budget as the brain, and can try to beat it.",
   "showcase_value": "The moment people share: 'I tried to build a better factory than the AI'.",
   "kb_refs": [
    "kb/04 D-030",
    "docs/preview.html"
   ],
   "stories": [
    {
     "id": "E14-S02",
     "title": "Beat the architect",
     "type": "feature",
     "user_story": "As a visitor, I want the same budget as the brain and to drag machines around, so that I can try to build a better factory.",
     "description": "The simulator already runs in the browser (D-020), so nothing needs a server.",
     "acceptance_criteria": [
      "Buy from the same market, and drag a machine to a place; what doesn't fit is shown before it is dropped",
      "The same weeks are played in both factories, side by side, and the result says who won and by how much",
      "It also works with the keyboard and on a phone",
      "A factory can be shared as a link, without an account"
     ],
     "subtasks": [],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E26-S02"
     ],
     "priority": "should",
     "size": "L",
     "estimate": {
      "tokens": 200000,
      "model": "opus",
      "why": "the most game-like part",
      "effort": "high"
     },
     "tags": [],
     "check": "Beat the brain, or lose to it, in under 3 minutes",
     "status": "todo"
    }
   ]
  },
  {
   "id": "E22",
   "phase": "M1",
   "title": "AI-native workflow (meta)",
   "goal": "The backlog, dashboard and /work loop let Leo choose the work, delegate it and trust the result.",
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
      "blocks": []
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
     "status": "done",
     "result": {
      "prs": [
       27
      ],
      "model": "haiku",
      "tokens": 46456
     }
    },
    {
     "id": "E22-S09",
     "title": "Rebuild the plan around the neural network",
     "type": "chore",
     "user_story": "As Leo, I want every document to describe the new idea, so that the next sessions build the right thing.",
     "description": "No extra notes.",
     "acceptance_criteria": [
      "kb/01, the decisions, open questions, backlog, README and CLAUDE.md agree",
      "The old scope is gone; finished work is kept"
     ],
     "subtasks": [],
     "decision": null,
     "resolves": [],
     "depends_on": [],
     "priority": "must",
     "size": "L",
     "estimate": {
      "tokens": 200000,
      "model": "opus",
      "why": "well-defined feature",
      "effort": "high"
     },
     "tags": [],
     "check": "`python3 plan/story.py ready` offers the new decisions",
     "status": "done",
     "result": {
      "prs": [
       21
      ],
      "model": "opus"
     }
    },
    {
     "id": "E22-S07",
     "title": "Plan the living floor",
     "type": "chore",
     "user_story": "As Leo, I want my idea of a floor and a machine market in the plan, so that it is built in the right order.",
     "description": "Asked by Leo on 2026-12-23 (D-030).",
     "acceptance_criteria": [
      "Stage M7 is in the backlog, with its open choices as decision stories",
      "kb/04 records the choice and its Why"
     ],
     "subtasks": [],
     "decision": null,
     "resolves": [],
     "depends_on": [],
     "priority": "must",
     "size": "S",
     "estimate": {
      "tokens": 60000,
      "model": "opus",
      "why": "done by the lead",
      "effort": "high"
     },
     "tags": [],
     "check": "`python3 plan/story.py show E13-S05`",
     "status": "done",
     "result": {
      "prs": [
       38
      ],
      "model": "opus"
     }
    },
    {
     "id": "E22-S10",
     "title": "Wait less for tests and trainings",
     "type": "chore",
     "user_story": "As Leo, I want tests and trainings to take less time on my Mac, so that work goes on faster.",
     "description": "Measured first: a week was made up on one core while the others waited, and the tests ran one after the other.",
     "acceptance_criteria": [
      "The same seed gives the same training as before, number for number",
      "`make test` runs the same tests in less than half the time",
      "The stop hook says so when the tests didn't finish"
     ],
     "subtasks": [],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E22-S06"
     ],
     "priority": "should",
     "size": "S",
     "estimate": {
      "tokens": 60000,
      "model": "opus",
      "why": "touches the training",
      "effort": "high"
     },
     "tags": [
      "infra"
     ],
     "check": "`make test` ends in about 2 minutes",
     "status": "done",
     "result": {
      "prs": [
       88
      ],
      "model": "opus"
     }
    },
    {
     "id": "E22-S11",
     "title": "Make the tests quick again",
     "type": "chore",
     "user_story": "As Leo, I want the tests to end in a few minutes, so that nobody waits for them.",
     "description": "D-016, Leo's choice of 27 December: a PR doesn't wait for tests of the training. A run is three weeks since E18-S09: the tests took about 5 minutes on the Mac and 14 in CI.",
     "acceptance_criteria": [
      "`make test` takes at most 2 minutes on the Mac, and CI at most 7, with the tests of the rules of the factory",
      "The long tests (training, and the website against Python) run with `make test-all`, and in CI only for a tag `v*`"
     ],
     "subtasks": [],
     "decision": null,
     "resolves": [],
     "depends_on": [
      "E18-S01"
     ],
     "priority": "must",
     "size": "M",
     "estimate": {
      "tokens": 150000,
      "model": "opus",
      "why": "touches the simulator, the AI or the published numbers",
      "effort": "xhigh"
     },
     "tags": [],
     "check": "`time make test`",
     "status": "done",
     "result": {
      "prs": [
       101
      ],
      "model": "opus",
      "tokens": 90000
     }
    }
   ]
  }
 ]
};
