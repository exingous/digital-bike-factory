# plan/

The delivery plan for digital-bike-factory: every epic, story and subtask needed to
finish the project, plus a local dashboard to choose what to build next.

| File | What it is |
|---|---|
| `backlog.json` | The source of truth: `meta` (project, models, phases M1-M5) and `epics` → `stories` → `subtasks`. Edit this. |
| `build.py` | Validates `backlog.json` and generates the two files below. Python 3.12, standard library only. |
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
  story, totals per model, and a ready-to-paste prompt for each.

Progress (status, subtasks, queue, optional prices) is kept in the browser's
localStorage. Use **Settings → Export JSON** to back it up or move it to another browser.
A story's `status` in `backlog.json` is the committed baseline that everyone sees; the
browser's own status overrides it. Set `"status": "done"` in the file when a story lands.

## Workflow

1. **Pick.** Filter the backlog with **Ready** (all dependencies done) and add stories
   to the queue, or use **Add ready stories** in the planner.
2. **Tune.** Choose the model and token budget for each queued story. Reorder so a
   story comes after what it depends on; the planner warns otherwise.
3. **Copy.** Copy the story's prompt. The first line is the `claude --model …` command
   to start the session; paste the rest as the first message.
4. **Run.** Claude reads `CLAUDE.md` and `kb/05-progress.md`, plans, and waits for "go".
   Decision stories stop after presenting the options.
5. **Mark done.** Tick subtasks as they land and set the story to Done. The next stories
   become ready.
