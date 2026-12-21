# UI and showcase research

Scope: what a professional UI for a scheduling digital twin looks like, and what makes a GitHub repo read as a serious project. Everything here is a recommendation. Leo decides. Hosting and licence facts come from web sources of mixed quality (blogs, vendor pages); re-check on the provider page before relying on them.

## 1. Screen-by-screen UI proposal

Reference products: Siemens Opcenter APS/Scheduling (Gantt with working/non-working time, plan vs actual comparison, drag-and-drop, capacity monitoring), Frepple (open-source planning with Gantt-style resource and demand views), Asprova (dense APS Gantt; no public detail found), Andon boards (big, glanceable status colours) and OEE dashboards (availability x performance x quality). The lesson from all of them: one dense, interactive Gantt as the centre, KPI cards on top, status colour used consistently everywhere.

Information architecture (left sidebar, six items, top bar with day picker, seed, theme toggle):

1. **Overview.** Today's factory at a glance. Four KPI cards (on-time rate, total tardiness, makespan, utilisation), each with delta vs best baseline and a sparkline over the last runs. Below: four machine tiles (Cut, Weld, Paint, Assemble) Andon-style, big status colour + current job + queue length; three worker chips (Ana, Ben, Chloé) with current task. A "last optimizer run" card and "what-if in one click" shortcuts. Empty state: "No runs yet, run the demo day" with one primary button.
2. **Factory.** Read-only view of the data file (machines, durations per model, worker skills and speeds), with a validated editor (stretch). Inline validation errors tied to the schema; a diff against the saved file; "reset to default".
3. **Schedule.** The hero screen. Interactive Gantt: rows = machines (grouped, with worker lane toggle), bars = jobs coloured by order or by status, order deadline markers, a "now" line while replaying, conflict/late highlighting (bars past deadline get a red outline plus a pattern, not colour alone). Interactions: zoom (time scale presets 1h/30m/5m plus wheel), pan, hover tooltip (order, model, worker, start/end, slack, why the policy picked it), click to open a side drawer with the job's decision explanation, playback controls (play/pause/speed/scrub) synced with the event log, policy selector to swap the schedule. Drag-to-reschedule is a stretch: show it as a "manual override, re-evaluate" action that re-runs the simulator and shows the KPI delta.
4. **Optimizer.** Live GA view: fitness-per-generation line chart (best, mean, band), a three-axis weight panel (urgency, quick jobs, waiting time) updating live, a population scatter/parallel-coordinates plot, progress bar with ETA, stop/resume/checkpoint buttons, run config form (population, generations, seed, train days). Final card: "evolved weights vs baselines on held-out days" with confidence intervals.
5. **Scenarios.** Builder with cards for machine breaks (which machine, when, how long), worker sick, rush order (model, quantity, arrival time, deadline). Scenario = patch, shown as a readable chip list. Run button runs the same days under each policy; result is a before/after panel. Saved scenarios list.
6. **Compare.** Pick 2-4 runs/policies/scenarios. Side-by-side KPI table with best-in-row highlighting and CIs, paired Gantt diff (ghost bars for baseline, solid for candidate; moved jobs flagged), a delta waterfall of on-time rate, and a "export as markdown/PNG" button for the README.

Cross-cutting states: every data view has a skeleton loader (not a spinner for > 300 ms), an empty state with a next action, and an error state with the API message and a retry. Long jobs show progress, never a frozen button. Keyboard shortcuts (g then s for Schedule, space to play, ? for help), a command palette (Cmd-K) for jumping between runs.

## 2. Stack options

| Option | Pros | Cons | Licence notes |
|---|---|---|---|
| A. Streamlit | Fastest, pure Python, free Community Cloud hosting | Page reruns, weak custom Gantt/interaction, looks "dashboard-default", hard to reach WCAG AA | Apache-2.0 |
| B. Dash (Plotly) | Python, good charts, callbacks, Plotly timeline for Gantt | Callback spaghetti at scale, styling friction, live streaming awkward | MIT |
| C. NiceGUI | Python, Vue/Quasar widgets, real websocket updates, ECharts built in | Smaller ecosystem, fewer Gantt options, less recruiter signal than React | MIT |
| D. FastAPI + React (Vite, TypeScript, Tailwind, shadcn/ui, TanStack Query + Table, ECharts) | Best UX control, strong portfolio signal, typed API client from OpenAPI, clean separation, tests with Playwright | Most work, two toolchains, needs a deploy story | All MIT/Apache-2.0 |
| E. D + react-three-fiber for 3D | Compelling floor view, real WebGL | Extra weight, a11y needs a 2D fallback | MIT |

Chart/Gantt libraries (all free):
- Apache ECharts: Apache-2.0. Line, scatter, heatmap, and a custom series can draw a Gantt. Good performance, canvas.
- visx: MIT. Low-level, great for custom SVG Gantt, more code.
- Recharts: MIT. Easy for KPI and convergence charts, not for Gantt.
- Custom SVG/canvas Gantt (recommended for our size: 4 machines, ~50 jobs/day): total control, accessible, no licence risk.
- Gantt libraries: frappe-gantt (MIT, vanilla JS, task-oriented, weak for machine rows), gantt-task-react (MIT, project-style Gantt), SVAR React Gantt (MIT core; auto-scheduling, critical path, baselines are PRO/paid; flag), DHTMLX Gantt (GPL or paid PRO; flag, avoid), Bryntum and Syncfusion (commercial; avoid).
- 3D: react-three-fiber + drei (MIT).

Streaming progress: **SSE** is the default fit for one-way optimizer progress. Browser EventSource reconnects by itself, `Last-Event-ID` allows resume, plain HTTP works with proxies, and FastAPI has SSE support (via `sse-starlette` or a built-in response class in recent versions; verify against the version pinned). Watch out for gzip middleware buffering streams. **WebSocket** only becomes worth it for the live twin (E17) where the client also sends commands (pause, inject failure); one bus can serve both.

Recommendation (not a decision): Option D, with a custom SVG Gantt and ECharts for charts, SSE for progress, OpenAPI-generated TypeScript client, and a minimal Streamlit/NiceGUI demo kept as the E09 first demo if Leo wants speed in M1. This keeps E09 cheap and E11 impressive.

## 3. Design-system basics

- **Tokens first.** Define CSS variables for colour, spacing, radius, type; Tailwind reads them. Light and dark are two token sets, not two stylesheets. Respect `prefers-color-scheme`, store the user's choice.
- **Type scale** (Inter or system UI stack; tabular numerals for KPIs): 12 caption, 14 body/table, 16 default, 20 section title, 24 page title, 32 KPI value. Line height 1.4 body, 1.2 headings. Monospace (JetBrains Mono) for seeds and ids.
- **Spacing:** 4 px base; use 4, 8, 12, 16, 24, 32, 48. Cards 16-24 padding, 8 px radius, 1 px border, shadow only on overlays.
- **Colour roles:** background, surface, surface-raised, border, text, text-muted, primary (one blue), accent, success, warning, danger, info. Charts use a colour-blind-safe categorical palette (max 6) plus one sequential scale.
- **Machine status colours** (always paired with an icon and a label): running = green, idle = grey, setup/waiting = amber, blocked/starved = orange, down/broken = red with hatched pattern, maintenance = blue. Late job = red outline plus diagonal hatch. Never rely on colour alone.
- **Accessibility (WCAG 2.2 AA):** text contrast 4.5:1, UI components and chart marks 3:1; visible focus ring (2.2 focus appearance); targets at least 24x24 px; keyboard operable Gantt (arrow keys move between bars, Enter opens drawer); ARIA labels on bars ("Order 12, Weld, 09:10 to 09:40, late by 5 min"); a data-table view for every chart; `prefers-reduced-motion` disables playback animations; no drag-only actions (2.5.7 dragging alternatives). Automated: axe-core in Playwright, Lighthouse CI.
- **Copy:** plain labels ("On-time rate", not "OTD%"), units always shown, one-sentence help under each optimizer parameter.

## 4. Repo showcase checklist

README (top to bottom): title + one-line pitch, badges (CI, coverage, licence, Python/Node version, release, docs), hero GIF or short MP4 of the Gantt and optimizer, "why this exists" in 3 lines, headline results table (GA vs oldest-first vs closest-deadline on held-out days, with CIs), one-command quick start (`make demo` or `docker compose up`), architecture diagram (Mermaid, C4 level 2), feature list, project layout, how it works links, honest limitations section, roadmap, contributing, citation/licence.

Repo hygiene:
- Docs site: MkDocs Material on GitHub Pages (free), with API reference (mkdocstrings), ADRs exported from kb/04, how-it-works, results page.
- CI: GitHub Actions matrix (Python 3.11/3.12/3.13, Linux + macOS), ruff, mypy/pyright, pytest with coverage upload, frontend lint/test/build, Playwright e2e, Docker build, CodeQL, Dependabot. Coverage badge via Codecov or a self-hosted badge.
- Conventional commits enforced with commitlint or commitizen; release-please or git-cliff for CHANGELOG; semantic version tags; GitHub Releases with notes and artifacts.
- Devcontainer (`.devcontainer/devcontainer.json`), `Makefile` or `justfile` with `setup`, `test`, `lint`, `demo`, `docs`, `bench`.
- `.github/`: issue forms (bug, feature, question), PR template with checklist, CODEOWNERS, SECURITY.md, CODE_OF_CONDUCT, CONTRIBUTING, FUNDING not needed.
- Reproducibility: pinned lockfiles (uv), seeds in every result, `results/runs.tsv` committed, a "reproduce the headline table" command.
- Live demo: GitHub Pages is free but static only (a precomputed-results or WASM/Pyodide demo works). Hugging Face Spaces: static is free; Docker/Gradio tiers reportedly moved to paid, verify. Render free web service sleeps after about 15 minutes idle and needs a card in some cases. Fly.io appears to have no free allowance for new orgs. Safest free path: static front-end on GitHub Pages with precomputed data and an optional "run it locally" Docker image, plus a recorded demo video.
- Exemplars to read and copy structure from (cited from general knowledge, verify current layouts): SimPy (simulation docs and examples), Google OR-Tools (docs, examples gallery, CI), Stable-Baselines3 (README, docs, reproducibility and benchmark tables, contribution guide), Optuna (README with dashboard GIF, strong docs), pymoo (multi-objective, docs with algorithm pages), Mesa (agent-based simulation with a web visualisation), Frepple (planning product with Gantt UI, MIT community edition now).

## 5. Feature ideas

- Interactive Gantt with now-line, zoom, hover explanations, deadline markers [E11, core]
- Late-job highlighting using outline + hatch, not colour alone [E11, core]
- Live GA convergence chart streamed via SSE with stop/resume [E10, E11, core]
- Scenario builder with before/after panel over many held-out days [E08, E11, core]
- Compare view with CIs and ghost-bar schedule diff [E07, E11, core]
- Dark mode and WCAG 2.2 AA audit in CI (axe, Lighthouse) [E11, E20, core]
- Cmd-K command palette and keyboard shortcuts [E11, stretch]
- Exportable "run card" (PNG/Markdown) pasted into README or docs [E07, E21, core]
- Decision explanation drawer: "why this order was picked, score breakdown by weight" [E14, E11, core]
- Optimality-gap gauge from CP-SAT per policy [E12, E11, core]
- RL vs GA vs rules leaderboard page with the same held-out days [E13, E07, core]
- Pareto front plot (on-time vs utilisation) with clickable points opening the schedule [E14, E11, stretch]
- Surrogate "accept this rush order?" instant answer with uncertainty [E15, E11, stretch]
- Machine health panel with anomaly score and remaining useful life [E16, E11, stretch]
- Live mode: emulator streaming events, divergence badge, replay scrubber [E17, E11, core]
- 2D animated floor view synced with the Gantt, optional 3D with react-three-fiber [E18, stretch]
- Benchmark page with performance budget badge from CI [E19, E21, core]
- One-command Docker demo plus static GitHub Pages demo with precomputed data [E20, E21, core]
- MkDocs site with C4 diagrams, ADRs exported from kb/04, model cards [E21, core]
- Backlog dashboard showing stories, token estimates, model choice, synced to GitHub issues [E22, core]
- Typed TypeScript client generated from OpenAPI, contract tests in CI [E10, E11, core]
- Guided onboarding tour and sample day loader [E11, stretch]

## 6. Sources

- frePPLe licence change to MIT: https://frepple.com/?p=25693 and https://raw.githubusercontent.com/frePPLe/frepple/master/README.md
- Siemens Opcenter Scheduling SMT 2410 (Gantt features): https://blogs.sw.siemens.com/opcenter/new-opcenter-scheduling-smt-2410/
- Siemens Opcenter APS overview: https://www.siemens.com/lt-lt/products/opcenter/advanced-planning-scheduling-aps/
- Microsoft Dynamics visual scheduling (Gantt UX reference): https://learn.microsoft.com/en-us/dynamics365/supply-chain/production-control/visual-scheduling-production
- DHTMLX Gantt licensing (GPL / MIT community / PRO): https://dhtmlx.com/blog/?p=15737
- SVAR React Gantt licences: https://svar.dev/react/gantt/pricing and https://github.com/svar-widgets/react-gantt
- frappe-gantt: https://github.com/frappe/gantt
- Gantt library comparison: https://hackernoon.com/i-compared-5-free-javascript-gantt-libraries-by-project-fit
- SSE vs WebSocket: https://websocket.org/comparisons/sse/ and https://render.com/articles/sse-vs-websockets-llm-streaming
- FastAPI SSE docs mirror: https://mintlify.com/fastapi/fastapi/advanced/server-sent-events
- Free hosting state 2026: https://snapdeploy.dev/state-of-free-hosting and https://fly.io/learn/docker-hosting/
- README guidance: https://realpython.com/readme-python-project/ and https://awesome.ecosyste.ms/lists/matiassingers%2Fawesome-readme
