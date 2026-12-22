# plan/

The delivery plan for digital-bike-factory: every epic, story and subtask needed to
finish the project, plus a local dashboard to choose what to build next.

| File | What it is |
|---|---|
| `backlog.json` | The source of truth: `meta` (project, models, phases M1-M5) and `epics` → `stories` → `subtasks`. Edit this. |
| `build.py` | Validates `backlog.json` and generates the two files below. Python 3.12, standard library only. |
| `story.py` | Asks the backlog one question: `ready`, `show <id>`, `done <id> --pr <n>`. |
| `backlog.js` | Generated. The backlog as `window.BACKLOG = …;` so the dashboard works from `file://`. |
| `ROADMAP.md` | Generated. Readable roadmap: phases → epics → stories, with criteria, subtasks and decision options. |
| `dashboard.html` | The control panel. One self-contained file, no network. |

## Rebuild

```sh
python3 plan/build.py          # validate, then write backlog.js and ROADMAP.md
python3 plan/build.py --check  # validate only (non-zero exit on any error)
```

Validation fails on duplicate or malformed ids, unknown or circular dependencies,
decision stories without two options and a recommendation, missing fields and invalid
values. It warns when a question still open in kb/03-open-questions.md is not resolved by any story.

## Open the dashboard

Open `plan/dashboard.html` in a browser (double-click, or `open plan/dashboard.html`).
It reads `./backlog.js`, so rebuild first after editing `backlog.json`.

- **Overview**: phases as lanes with epic cards, progress, token charts.
- **Backlog**: searchable, filterable, sortable table of stories. Press `/` to search,
  click a row for the full story, `Esc` to close it.
- **Session planner**: the queue of stories to run next, a model and token budget per
  story, totals per model, and a short `/work` prompt for each.

Progress (status, subtasks, queue, optional prices) is kept in the browser's
localStorage. Use **Settings → Export JSON** to back it up or move it to another browser.
A story marked done in `backlog.json` is done everywhere; the browser only remembers your
own marks on the others.

## Workflow

In Claude Code, type `/work` and talk. Or name a story: `/work E02-S05`.

1. **Choose.** It suggests 2 or 3 ready stories and why. Decisions are discussed with you.
2. **Build.** It starts a `story-worker` agent in its own worktree, on the story's model
   and effort (`estimate` in `backlog.json`).
3. **Critique.** It runs the PR, checks the promises and tries to break them
   (kb/06-quality.md). Risky or large stories also get the independent `reviewer`.
4. **Check it yourself.** Every PR has "See it work", its tests by promise, and the verdict.
5. **Merge and record.** `story.py done` stores the PR and the tokens really used.

The dashboard is for looking around and planning a batch; it isn't needed for the loop.
