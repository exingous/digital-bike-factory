# Decisions

Only decisions that are true today. Each one needs a Why. When the Why stops holding,
ask Leo. When a decision is outdated (replaced by a newer one, or what it governs is
gone), delete it and apply the change it implies. Git history keeps old versions.
Numbers are never reused. Keep each entry under ~12 lines.

<!-- Format (copy below the last entry)
## D-00N · <short title>
Status: proposed | accepted · Step N · YYYY-MM-DD · Decided by: Leo · Resolves: Q#
Context: 1-3 sentences: the problem and the forces in tension.
Options: A) … (+/−)  B) … (+/−)  C) … (+/−)
Decision: <option>.
Why: <the reason it beats the others; the thing to re-check later>.
Rejected: <option> because …; <option> because …
Consequences: + … / − … · Revisit if: <concrete trigger>
Small decisions may use one line:
## D-00N · <title> · accepted · Step N · YYYY-MM-DD — <choice>. Why: <reason>. Revisit if: <trigger>.
-->

## D-001 · How the project keeps its knowledge
Status: accepted · Step 0 · 2026-12-20 · Decided by: Leo
Context: Many Claude sessions will build this project. Knowledge must survive between
sessions without paying lots of tokens every session.
Options: A) short CLAUDE.md map + small kb/ files read on demand + hooks
B) everything in CLAUDE.md  C) spec-driven kit (Spec Kit / Kiro) or Cline memory bank
Decision: A. CLAUDE.md (~60 lines) points to kb/01-05; hooks check tests and kb updates.
Why: 2026 studies and Anthropic/OpenAI guidance: short hand-written context files help;
long or generated ones add cost without better results (reports/AI native docs for small projects.md).
Rejected: B because it loads every decision on every task and drifts; C because it is
built for teams and produces far more files than 10 small steps need.
Consequences: + cheap sessions, decisions visible as portfolio / − relies on the
update discipline (enforced by the Stop hook and /end-step) · Revisit if: Claude often
misses kb content it should have read, or sessions keep re-asking settled questions.

## D-002 · Decision lifecycle
Status: accepted · Step 0 · 2026-12-20 · Decided by: Leo
Decision: every decision has a Why. Why no longer holds → Claude asks Leo. Outdated →
Claude deletes the entry and makes the change it flagged (code, kb, CLAUDE.md rule lines).
Why: the log stays short and true, so Claude never follows a stale rule; git keeps history.
Rejected: immutable entries marked "superseded", because dead entries pile up and cost
tokens on every read.
Revisit if: a deleted decision is needed again and git history is too hard to find it in.

## D-003 · Scope: a finished showcase, planned as a backlog · accepted · Step 0 · 2026-12-21 — The project grows from kb/01's 10 steps (now phase M1) to a full roadmap M1-M5 (pro API + web UI, ML lab, live twin, showcase) in plan/backlog.json: 23 epics, 194 stories, each one session, chosen from plan/dashboard.html with a model and token budget. Every architecture choice stays a decision story with options; none is pre-decided. Why: Leo wants a 100%-finished, professional GitHub showcase with real ML and UI, built gradually, and to choose per story what to run and at what cost. Revisit if: estimates are far off (E22-S04) or M1 drags past its stories.

## D-004 · Name and public repo · accepted · Step 0 · 2026-12-21 — Renamed to digital-bike-factory (folder, CLAUDE.md, README) and published as a public GitHub repo from Step 0; commits use the GitHub noreply email. Why: Leo wants the repo to be a showcase, and building in public shows the process (kb, decisions, plan) as part of it. Revisit if: something private needs to live in the repo (then it goes in CLAUDE.local.md or stays untracked).

## D-005 · Language and toolchain
Status: accepted · Step 0 · 2026-12-21 · Decided by: Leo · Resolves: Q15
Context: One stack for every session. The GA and later ML/OR epics need good libraries;
the demo should be shareable; Leo also asked whether parts could be in Rust.
Options: A) Python 3.12+ (uv, ruff, mypy, pytest), Rust only later if measured
B) Rust simulator from Step 2 via PyO3, rest in Python  C) TypeScript or all Rust
Decision: A. Python 3.12+ with uv, ruff, mypy, pytest. No Rust now; a Rust core stays
an option in E19-S05, chosen from a profile, with the Python engine as the reference.
Why: the ML/OR libraries later epics need (numpy, OR-Tools, Gymnasium, SB3, LightGBM)
are Python-first, and Leo reads every change line by line. At ~100 events/day plain
Python is fast enough; Rust only pays if a profile or a no-backend browser demo needs it.
Rejected: B because Steps 2-3 get heavier while the design still moves and the speed is
unproven at this size; C because the ML/OR ecosystem is weak and the hooks expect Python.
Consequences: + one toolchain, hooks work as is / − a Rust port later is a rewrite
· Revisit if: a profile shows the simulator dominates run time (E19-S04), or the web demo
must run in the browser without a backend.
