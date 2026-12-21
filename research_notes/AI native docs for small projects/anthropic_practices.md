# Anthropic's practices for agent-readable project docs and knowledge (Claude Code, 2025-2026)

Research date: 2026-12-20. The primary sources are the current Claude Code docs at code.claude.com (they cite Claude Code versions up to about v2.1.347 and Opus 5.5 as the default model), Anthropic engineering posts from Sep 2025 to Mar 2026, and the July 2025 "How Anthropic teams use Claude Code" report. Several 2025 tips are now officially retired. They are flagged **[OUTDATED]**.

Note on source URLs: `anthropic.com/engineering/claude-code-best-practices` (Apr 18, 2025) now permanently redirects (308) to the docs page `code.claude.com/docs/en/best-practices`. `anthropic.com/news/how-anthropic-teams-use-claude-code` redirects to `claude.com/blog/how-anthropic-teams-use-claude-code`. Both redirects were observed directly while fetching.

---

## Q1. What exactly does Anthropic recommend putting in CLAUDE.md, what should be left out, and what are the size limits?

### Takeaway
Current official guidance is minimalist. CLAUDE.md should hold only what Claude can't learn by reading the repo, or what it would otherwise have to rediscover every session: exact build, test and lint commands, misleading spots in the code, decisions that were never written into the code, and anything you've corrected twice. Keep it under 200 lines. Don't describe the architecture or file layout, because Claude reads the repo itself. Move procedures to skills, part-of-the-codebase rules to path-scoped `.claude/rules/`, and must-never-break rules to hooks or deny rules.

### Cited Findings

**What to include**
- Core test from the docs: "Only write down what Claude can't find by reading the repo, or what it would otherwise spend time rediscovering every session." Before writing anything down, ask: "1. Could it find this by reading the code? 2. Would it actually go and look? If both are yes, leave it out." — [Best practices](https://code.claude.com/docs/en/best-practices)
- Recommended contents: "How to confirm work in this repo: the exact test, typecheck, and lint commands, and how to run a single test file"; "Places where the code is misleading: an old pattern that's everywhere but that new code must not copy, or a directory that looks unused but isn't"; "Decisions that aren't in the repo: which error helper the team settled on, how deploys work…"; "Anything you've had to correct twice already" — [Best practices](https://code.claude.com/docs/en/best-practices)
- "If your repo already has one of these [a test, build or lint check], the single most useful line in your `CLAUDE.md` is the command that runs it." — [Best practices](https://code.claude.com/docs/en/best-practices)
- Official example of a good, short CLAUDE.md, with three headers: `# Commands` (install, run one test file, typecheck), `# Conventions` ("Use the error helpers in src/lib/errors.ts, never throw raw strings"; "src/legacy/ is still live but don't copy its patterns into new code") and `# Gotchas` ("Integration tests need DATABASE_URL set, see .env.example") — [Best practices](https://code.claude.com/docs/en/best-practices)
- When to add a line: "Claude makes the same mistake a second time"; "A code review catches something Claude should have known"; "You type the same correction … that you typed last session"; "A new teammate would need the same context". "Keep it to facts Claude should hold in every session: build commands, conventions, project layout, 'always do X' rules. If an entry is a multi-step procedure or only matters for one part of the codebase, move it to a skill or a path-scoped rule instead." — [Memory docs](https://code.claude.com/docs/en/memory)
- Write instructions that can be verified: "'Use 2-space indentation' instead of 'Format code properly'", "'Run `npm test` before committing' instead of 'Test your changes'", and "'API handlers live in `src/api/handlers/`' instead of 'Keep files organized'". Group related instructions under markdown headers and bullets. — [Memory docs](https://code.claude.com/docs/en/memory)
- `/doctor` checks CLAUDE.md by cutting "content Claude can derive from the codebase, such as directory layouts, dependency lists, and architecture overviews" and keeping "pitfalls, rationale, and conventions that differ from tool defaults." — [Memory docs](https://code.claude.com/docs/en/memory)

**What to leave out, and why**
- "every line in it takes a little of Claude's attention on *every* task, whether it's relevant or not." — [Best practices](https://code.claude.com/docs/en/best-practices)
- **[OUTDATED advice, retired]** "Describe your architecture and file layout in `CLAUDE.md`" is listed under "What you can stop doing". The reason given: "Claude reads the repo itself. Only write down what isn't in there." — [Best practices](https://code.claude.com/docs/en/best-practices)
- **[OUTDATED advice, retired]** "Add IMPORTANT or ALL CAPS to instructions Claude keeps missing." The docs now say: "Current ones follow a plainly worded line, and piling on emphasis mostly makes Claude over-apply the rule. If it's a rule that can't bend, turn it into a hook or a deny rule. If the line is getting lost in a long file, the file needs to be shorter." — [Best practices](https://code.claude.com/docs/en/best-practices). The original Apr 2025 blog post recommended emphasis ("IMPORTANT" / "YOU MUST") to improve adherence. That was confirmed only from a fragment in a search snippet of a PDF copy — [search result for original post](https://www.anthropic.com/engineering/claude-code-best-practices) (now redirects)
- "If you keep adding emphasis to a `CLAUDE.md` line and Claude still misses it, that's a sign the line belongs in a hook. The reverse holds too: if you have hooks for things that are only preferences, delete them." — [Best practices](https://code.claude.com/docs/en/best-practices)
- Contradictions: "if two instructions contradict each other, Claude may pick one arbitrarily." Review the files periodically to remove outdated or conflicting instructions. — [Memory docs](https://code.claude.com/docs/en/memory)
- CLAUDE.md is context, not enforcement: "CLAUDE.md content is delivered as a user message after the system prompt, not as part of the system prompt itself… there's no guarantee of strict compliance." — [Memory docs](https://code.claude.com/docs/en/memory)
- Personal preferences go in `CLAUDE.local.md`, which should be gitignored, not in the shared CLAUDE.md — [Best practices](https://code.claude.com/docs/en/best-practices)

**Size limits and guidance**
- "target under 200 lines per CLAUDE.md file. Longer files consume more context and reduce adherence." — [Memory docs](https://code.claude.com/docs/en/memory). The same "Keep CLAUDE.md under 200 lines" rule of thumb appears in [Extend Claude Code](https://code.claude.com/docs/en/features-overview) and in [Steering Claude Code blog, Jun 18 2026](https://claude.com/blog/steering-claude-code-skills-hooks-rules-subagents-and-more): "Keep CLAUDE.md under 200 lines, give it an owner, and review changes to it like code."
- Imports don't save context: "Imports help you organize a long file but don't reduce its context cost, because imported files load together with the CLAUDE.md that imports them." — [Memory docs](https://code.claude.com/docs/en/memory)
- Hard limits: `/status` warns when a file loaded at start is too large. "With a 200K context window, the warning starts at 40,000 characters per file." Claude Code skips a CLAUDE.md over 4 MiB. Files that load on demand (subdirectory CLAUDE.md files, path-scoped rules) are truncated above 40,000 characters on 200K windows. — [Memory docs](https://code.claude.com/docs/en/memory)
- Anthropic's own size data point: the Claude Code team's shared CLAUDE.md was "2.5k tokens" as of Jan 2026, per Boris Cherny as reported by InfoQ (secondary source) — [InfoQ, Jan 10 2026](https://www.infoq.com/news/2026/01/claude-code-creator-workflow)
- HTML block comments (`<!-- maintainer notes -->`) are stripped before injection, so humans can leave notes that cost no tokens — [Memory docs](https://code.claude.com/docs/en/memory)

**Tools to create and maintain the file**
- `/init` generates a starting CLAUDE.md from the codebase. If one already exists, it suggests improvements instead of overwriting. "From there the work is mostly removing lines." With `CLAUDE_CODE_NEW_INIT=1`, `/init` runs an interactive multi-phase flow that can also propose skills and hooks. — [Memory docs](https://code.claude.com/docs/en/memory); [Best practices](https://code.claude.com/docs/en/best-practices)
- `/doctor prompt-audit` (v2.1.283+) audits CLAUDE.md, CLAUDE.local.md, AGENTS.md, rules, skills, commands, subagents and output styles. It looks for "instructions written for older models, references to files or commands that don't exist, and files that contradict each other." — [Memory docs](https://code.claude.com/docs/en/memory)
- `/context all` lists which memory files actually loaded — [Memory docs](https://code.claude.com/docs/en/memory)

**Hierarchy and loading (the mechanics)**
- Load order, broadest first: Managed policy (`/Library/Application Support/ClaudeCode/CLAUDE.md` on macOS), then User (`~/.claude/CLAUDE.md`), then Project (`./CLAUDE.md` or `./.claude/CLAUDE.md`), then Local (`./CLAUDE.local.md`, gitignored). "All discovered files are concatenated into context rather than overriding each other… instructions closer to where you launched Claude are read last." — [Memory docs](https://code.claude.com/docs/en/memory)
- Subdirectory CLAUDE.md files load on demand, "once Claude reads, writes, or edits another file in that subdirectory." — [Memory docs](https://code.claude.com/docs/en/memory)
- Imports use `@path/to/file`. Paths are relative to the importing file, with a "maximum depth of four hops". Paths inside backticks or code blocks are not imported. Paths with spaces need backslash escapes, e.g. `@Design\ Docs/x.md`. Imports from outside the project trigger a one-time approval dialog. — [Memory docs](https://code.claude.com/docs/en/memory)
- `.claude/rules/*.md`: rules without frontmatter load at launch like CLAUDE.md. Rules with `paths:` glob frontmatter load only when Claude reads or edits a matching file. User-level rules go in `~/.claude/rules/`. — [Memory docs](https://code.claude.com/docs/en/memory)
- After `/compact`, the project-root CLAUDE.md is re-read from disk and re-injected. Nested files and path rules reload on demand. "If an instruction disappeared after compaction, it was given only in conversation." — [Memory docs](https://code.claude.com/docs/en/memory)

### Inferences
- For a tiny solo Python project, the ideal CLAUDE.md is probably 15-40 lines. Include the exact `uv`/`pip` install command, how to run all tests and a single test (`pytest path::test`), lint/format/typecheck commands (e.g. `ruff`, `mypy`), the "one step at a time" working rule, and a short Gotchas list that grows only when Claude makes a mistake twice. Drop the architecture and directory descriptions; Claude will read the code.
- The 200-line ceiling is a ceiling, not a target. Anthropic's own team file is about 2.5k tokens, roughly 150-250 lines depending on density, for a large product codebase. A student project should be far below that.
- "Grow it from observed mistakes" scales down very well. It costs nothing up front, and every line it adds has a proven purpose.

### Gaps
- I couldn't fetch the full original Apr 2025 best-practices blog text (it redirects, and the Wayback Machine was blocked). Its exact advice on the `#` shortcut and emphasis is known only from search snippets. A search snippet says the original described using `#` to add memories while coding and committing CLAUDE.md changes. The current memory docs don't mention `#`. They say "ask Claude directly, like 'add this to CLAUDE.md'" or use `/memory`. Treat `#` as possibly outdated.
- Anthropic's actual Claude Code team CLAUDE.md is not public. Only the secondhand size figure exists.

---

## Q2. How do Anthropic teams document projects and keep knowledge across sessions?

### Takeaway
Internal teams treat CLAUDE.md as a living, version-controlled file. They update it after each mistake, at the end of each session, and during code review, often by asking Claude itself to propose the edit. They also put durable knowledge (specs, runbooks, troubleshooting guides) in markdown files inside the repo, commit checkpoints often so git serves as both undo and memory, and package repeated workflows as slash commands or skills.

### Cited Findings
- Data Infrastructure top tip: "Write detailed Claude.md files. The better you document your workflows, tools, and expectations in Claude.md files, the better Claude Code performs." — [How Anthropic teams use Claude Code (PDF, Jul 2025)](https://www-cdn.anthropic.com/58284b19e702b49db9302d5b6f135ad8871e7658.pdf). Note that this July 2025 "detailed" framing is in tension with the current "keep it short" docs; see the Inferences.
- Data Infrastructure, "End-of-session documentation updates": "The team asks Claude Code to summarize completed work sessions and suggest improvements at the end of each task. This creates a continuous improvement loop where Claude Code helps refine the Claude.md documentation and workflow instructions based on actual usage." — [Teams PDF](https://www-cdn.anthropic.com/58284b19e702b49db9302d5b6f135ad8871e7658.pdf)
- Data Infrastructure onboarding: new data scientists use Claude Code, which "reads their Claude.md files (documentation), identifies relevant files for specific tasks, explains data pipeline dependencies… This replaces traditional data catalogs and discoverability tools." — [Teams PDF](https://www-cdn.anthropic.com/58284b19e702b49db9302d5b6f135ad8871e7658.pdf); also [claude.com blog version](https://claude.com/blog/how-anthropic-teams-use-claude-code)
- RL Engineering: "Add instructions to your Claude.md file to prevent Claude from making repeated tool-calling mistakes, such as telling it to 'run pytest not run and don't cd unnecessarily - just use the right path.' This significantly improved consistency." — [Teams PDF](https://www-cdn.anthropic.com/58284b19e702b49db9302d5b6f135ad8871e7658.pdf)
- RL Engineering: "Use a checkpoint-heavy workflow. Regularly commit your work as Claude makes changes so you can easily roll back when experiments don't work out." — [Teams PDF](https://www-cdn.anthropic.com/58284b19e702b49db9302d5b6f135ad8871e7658.pdf)
- Claude Code (product development) team: "Teams emphasize starting from a clean git state and committing checkpoints regularly so they can easily revert any incorrect changes if Claude goes off track." — [Teams PDF](https://www-cdn.anthropic.com/58284b19e702b49db9302d5b6f135ad8871e7658.pdf)
- Data Science/ML "slot machine": "Save your state before letting Claude work, let it run for 30 minutes, then either accept the result or start fresh rather than trying to wrestle with corrections. Starting over often has a higher success rate than trying to fix Claude's mistakes." — [Teams PDF](https://www-cdn.anthropic.com/58284b19e702b49db9302d5b6f135ad8871e7658.pdf)
- Security Engineering keeps specs in the repo: "they use Claude Code to write, review, and execute specifications written in markdown and stored in the codebase, enabling meaningful contributions within days instead of weeks." They also "have Claude Code ingest multiple documentation sources and create markdown runbooks, troubleshooting guides, and overviews… as context for debugging real production issues." — [Teams PDF](https://www-cdn.anthropic.com/58284b19e702b49db9302d5b6f135ad8871e7658.pdf)
- Security Engineering "uses 50% of all custom slash command implementations in the entire monorepo", and tells Claude to "commit your work as you go." — [Teams PDF](https://www-cdn.anthropic.com/58284b19e702b49db9302d5b6f135ad8871e7658.pdf)
- Legal: "Plan extensively in Claude.ai first… Then ask Claude to summarize everything into a step-by-step prompt for implementation." Also "Work incrementally and visually. Ask Claude Code to slow down and implement one step at a time." — [Teams PDF](https://www-cdn.anthropic.com/58284b19e702b49db9302d5b6f135ad8871e7658.pdf)
- API Knowledge: "Start with minimal information. Begin with just the bare minimum… and let Claude guide you… rather than front-loading extensive explanations." — [Teams PDF](https://www-cdn.anthropic.com/58284b19e702b49db9302d5b6f135ad8871e7658.pdf)
- Claude Code team (Boris Cherny, via secondary reports): "Each team at Anthropic maintains a `CLAUDE.md` in git to document mistakes, so Claude can improve over time." He tags `@.claude` on coworkers' PRs to add learnings to CLAUDE.md (Claude Code GitHub Action). He uses plan mode for PRs ("A good plan is really important!") and a `/commit-push-pr` slash command "dozens of times every day". A PostToolUse hook runs the formatter. Verification (tests, browser) can improve results "2–3x". — [InfoQ, Jan 10 2026](https://www.infoq.com/news/2026/01/claude-code-creator-workflow), citing [original X thread](https://x.com/bcherny/status/2007179832300581177)
- The official docs build the same loop into product guidance: "A repeated mistake or a recurring review comment is a CLAUDE.md edit, not a one-off correction in chat. A workflow you keep tweaking by hand is a skill that needs another revision." — [Extend Claude Code](https://code.claude.com/docs/en/features-overview)
- **Auto memory** (newer, on by default): Claude writes its own notes to `~/.claude/projects/<project>/memory/`. That directory holds a `MEMORY.md` index ("one line per memory, loaded at session start") plus topic files that are read on demand. "the first 200 lines or 25KB of `MEMORY.md`, whichever comes first, load at session start." The four memory types are `user`, `feedback`, `project` ("ongoing work, deadlines, and decisions that Claude can't derive from the code or git history") and `reference`. "Claude skips anything it can derive from the codebase… It also skips anything your CLAUDE.md files already say." It is toggled with `/memory`. Memory files are kept out of the transcript cleanup sweep. — [Memory docs](https://code.claude.com/docs/en/memory)
- Division of labor: CLAUDE.md is "Who writes it: You… Instructions and rules"; auto memory is "Claude… Learnings and patterns". Saying "remember X" saves to auto memory. "add this to CLAUDE.md" edits CLAUDE.md. — [Memory docs](https://code.claude.com/docs/en/memory)
- Subagent memory: a `memory: project` frontmatter field gives a custom subagent a persistent `.claude/agent-memory/<name>/` directory, which can be committed. Its `MEMORY.md` (first 200 lines or 25KB) is injected. Suggested prompt line: "Update your agent memory as you learn the team's preferences, project constraints, and the reasons behind key decisions… Write concise notes about what you learned and why it matters." — [Subagents docs](https://code.claude.com/docs/en/sub-agents)
- Sessions: `claude --continue` and `claude --resume` resume saved conversations. `/rename oauth-migration` names a multi-day session so it can be resumed by name. — [Common workflows](https://code.claude.com/docs/en/common-workflows); [Best practices](https://code.claude.com/docs/en/best-practices)

### Inferences
- "Detailed CLAUDE.md" (July 2025, teams report) and "keep it short, don't document architecture" (2026 docs) look contradictory. The way to reconcile them: Anthropic's guidance shifted as models got better at reading code. Detail is still welcome for workflows, tools and expectations Claude can't infer, but not for describing code it can read. Treat the 2026 docs as authoritative.
- The most transferable habit for a solo student is the end-of-session ritual. Ask Claude to summarize what was done, then propose CLAUDE.md edits. Review them and commit. This is essentially Data Infra's loop plus Boris's "add the lesson to CLAUDE.md in the PR".
- Auto memory overlaps with the hand-written KB. For a solo project, let auto memory hold personal and preference notes, and keep project decisions in committed repo files (CLAUDE.md, a decisions log, specs), since auto memory lives outside the repo in `~/.claude/` and isn't versioned with the code.

### Gaps
- The internal teams report is from mid-2025. I found no 2026 Anthropic-published update on internal documentation practices beyond Boris Cherny's Jan 2026 thread. That thread is known only through secondary coverage, since I couldn't fetch the X links.
- One LinkedIn claim says Cherny advises deleting CLAUDE.md and starting fresh when it gets too long. It is unverified, and it conflicts with the accumulate-and-prune accounts.

---

## Q3. What patterns does Anthropic describe for long-running or multi-session work (progress notes, JSON feature lists, git as memory, plan and spec files)?

### Takeaway
Anthropic's harness research found that fresh-context sessions need external, structured artifacts to pick up work reliably. The core set: a spec, a machine-readable feature list where each item has a `passes: false/true` flag, a free-text progress log, an `init.sh` that boots and smoke-tests the app, and git commits with descriptive messages. Each session follows a fixed startup routine and works on one feature at a time. The 2026 follow-up adds that harness pieces should be removed as models improve. Start simple.

### Cited Findings
- Source: "Effective harnesses for long-running agents", Justin Young, Nov 26, 2025 — [Anthropic Engineering](https://www.anthropic.com/engineering/effective-harnesses-for-long-running-agents)
  - Two failure modes: the agent tried to one-shot the app and left features half-built, and later agents saw progress and declared the job done. — [same](https://www.anthropic.com/engineering/effective-harnesses-for-long-running-agents)
  - Initializer agent: "The very first agent session uses a specialized prompt that asks the model to set up the initial environment". It writes an `init.sh` script "that can run the development server", "a claude-progress.txt file that keeps a log of what agents have done", and an initial git commit. Coding agent: "Every subsequent session asks the model to make incremental progress, then leave structured updates." Both share the same system prompt and tools; only the initial user prompt differs. — [same](https://www.anthropic.com/engineering/effective-harnesses-for-long-running-agents)
  - Feature list: more than 200 features, all initially failing, each in this format: `{"category": "functional", "description": "New chat button creates a fresh conversation", "steps": [...], "passes": false}`. Agents may edit only the `passes` field. "It is unacceptable to remove or edit tests because this could lead to missing or buggy functionality." — [same](https://www.anthropic.com/engineering/effective-harnesses-for-long-running-agents)
  - Why JSON: "the model is less likely to inappropriately change or overwrite JSON files compared to Markdown files." — [same](https://www.anthropic.com/engineering/effective-harnesses-for-long-running-agents)
  - Git as memory: agents "commit its progress to git with descriptive commit messages" and write progress summaries, so later agents can revert bad changes and recover working code. — [same](https://www.anthropic.com/engineering/effective-harnesses-for-long-running-agents)
  - Work on "only one feature at a time", which the author calls "critical". — [same](https://www.anthropic.com/engineering/effective-harnesses-for-long-running-agents)
  - Startup routine: (1) `pwd`; (2) "Read the git logs and progress files to get up to speed on what was recently worked on"; (3) "Read the features list file and choose the highest-priority feature that's not yet done"; then start the dev server via `init.sh` and run a basic end-to-end test before any new work. — [same](https://www.anthropic.com/engineering/effective-harnesses-for-long-running-agents)
  - Verification: Claude marked features done after only unit tests or curl. Prompting it to "do all testing as a human user would" with browser automation (Puppeteer MCP) improved results. — [same](https://www.anthropic.com/engineering/effective-harnesses-for-long-running-agents)
- Follow-up: "Harness design for long-running application development", Prithvi Rajasekaran, Mar 24, 2026 — [Anthropic Engineering](https://www.anthropic.com/engineering/harness-design-long-running-apps)
  - Planner, generator and evaluator agents communicate through files. A "sprint contract" agrees "on what 'done' looked like for that chunk of work before any code was written". Context resets used a "structured handoff that carries the previous agent's state and the next steps." — [same](https://www.anthropic.com/engineering/harness-design-long-running-apps)
  - The planner wrote specs focused on "high level technical design rather than detailed technical implementation", because errors in granular details cascade downstream. — [same](https://www.anthropic.com/engineering/harness-design-long-running-apps)
  - "Out of the box, Claude is a poor QA agent". Agents overrate their own work, so a separate evaluator was used. — [same](https://www.anthropic.com/engineering/harness-design-long-running-apps)
  - **[Model-dependent / partly outdated]** "Context anxiety" in Sonnet 4.5 made resets essential. Opus 4.5 "largely removed that behavior on its own", so resets were dropped. With Opus 4.6 the sprint construct was removed entirely. Assumptions "can quickly go stale as models improve". Find "the simplest solution possible, and only increase complexity when needed." — [same](https://www.anthropic.com/engineering/harness-design-long-running-apps)
- Context engineering: "structured note-taking": "the agent regularly writes notes persisted to memory outside of the context window", e.g. to-do lists or a NOTES.md. Compaction summarizes near the limit. Sub-agents return "a condensed, distilled summary". — [Effective context engineering for AI agents, Sep 29 2025 (Rajasekaran, Dixon, Ryan, Hadfield)](https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents)
- Spec files in the official docs: "Interview me until you could write the spec, then write it to SPEC.md." "Once `SPEC.md` exists, start a fresh session to build from it, so the build begins with a clean context and a written definition of done." Later: "use a subagent to review the rate limiter diff against SPEC.md… report gaps that affect correctness and skip style." Don't drop "skip style": "A reviewer that's asked to find problems will always find *something*." — [Best practices](https://code.claude.com/docs/en/best-practices)
- Plan mode: `claude --permission-mode plan` (or Shift+Tab). "Claude reads files and proposes a plan before starting the work." — [Common workflows](https://code.claude.com/docs/en/common-workflows). Boris Cherny: "If my goal is to write a Pull Request, I will use Plan mode, and go back and forth with Claude until I like its plan." — [InfoQ](https://www.infoq.com/news/2026/01/claude-code-creator-workflow)
- Unattended or long runs checklist: "Does it know what done looks like? A goal condition, a spec file, or a failing test it has to turn green", plus "Can it check its own work?" and similar questions. `/goal` and Stop hooks can send Claude back to work until a condition is met. — [Best practices](https://code.claude.com/docs/en/best-practices)
- Hooks to re-feed state: "Use a `SessionStart` hook with a `compact` matcher to re-inject critical context after every compaction… You can replace the `echo` with any command that produces dynamic output, like `git log --oneline -5`." For every session start, "consider using CLAUDE.md instead." — [Hooks guide](https://code.claude.com/docs/en/hooks-guide)
- **[OUTDATED advice, retired]** "The context window is your main constraint, manage it aggressively" and "Use subagents to protect your context window". Most current models have 1M windows plus auto-compaction. "`/clear` between tasks is still worth doing." — [Best practices](https://code.claude.com/docs/en/best-practices)
- `/clear` after two failed corrections: "a third correction mostly adds to a conversation that already contains two failed attempts". — [Best practices](https://code.claude.com/docs/en/best-practices)

### Inferences
- A student project built "step by step" maps directly onto the harness pattern, scaled down:
  - `SPEC.md`, written by having Claude interview you.
  - `features.json` (or a short checklist): one entry per step, with `passes: false/true`. Use JSON if you want Claude not to rewrite it freely.
  - `PROGRESS.md` / `claude-progress.txt`: an append-only log with a few lines per session.
  - Git commits after each feature.
  - Optionally `scripts/check.sh` (tests plus lint) instead of `init.sh`, because a Python CLI has no dev server.
  - A one-line CLAUDE.md instruction tells each new session to read the progress log, `git log`, and the feature list, then pick the next failing item.
- Don't adopt the three-agent planner/generator/evaluator harness. Anthropic itself kept simplifying it as models improved, and it is built for multi-hour autonomous runs. For a solo student, the useful parts are "spec first", "one feature at a time", "a check that returns pass/fail", and "a fresh reviewer subagent against the spec".
- Plans produced in plan mode are ephemeral unless saved. Ask Claude to write the approved plan into the repo (e.g. `docs/plans/NN-feature.md`) to keep it as history.

### Gaps
- I didn't verify where plan mode stores plans on disk, or whether a `plansDirectory` setting exists; the common-workflows page didn't cover it. Check the [permission-modes docs](https://code.claude.com/docs/en/permission-modes) if needed.
- Anthropic has published no guidance specific to non-web (e.g. Python CLI or library) long-running harnesses. The harness posts are about full-stack web apps.

---

## Q4. How do Skills and progressive disclosure change where knowledge should live (always loaded vs on demand)?

### Takeaway
Anthropic now describes a tiered knowledge layout. CLAUDE.md is always loaded, so it must be tiny. `.claude/rules/` loads at start or when matching paths are touched. Skills cost only their name and description until used, then load their SKILL.md body, then their linked files and scripts only as needed. Subagents run in isolated context and return summaries. Hooks cost zero context. Procedures, reference docs and how-tos belong in skills. Facts needed on every task belong in CLAUDE.md.

### Cited Findings
- Three levels of progressive disclosure: Level 1 metadata "provides just enough information for Claude to know when each skill should be used". Level 2 loads "its full `SKILL.md` into context". Level 3 holds linked files Claude can "navigate and discover only as needed". "A skill is a directory containing a SKILL.md file." Scripts can run "without loading either the script or the PDF into context." — [Equipping agents for the real world with Agent Skills, Oct 16 2025 (Zhang, Lazuka, Murag)](https://www.anthropic.com/engineering/equipping-agents-for-the-real-world-with-agent-skills)
- Agent Skills became an open standard on Dec 18, 2025 ("published Agent Skills as an open standard for cross-platform portability", agentskills.io) — [same](https://www.anthropic.com/engineering/equipping-agents-for-the-real-world-with-agent-skills)
- When to create a skill: "when you keep pasting the same instructions, checklist, or multi-step procedure into chat, or when a section of CLAUDE.md has grown into a procedure rather than a fact. Unlike CLAUDE.md content, a skill's body loads only when it's used, so long reference material costs almost nothing until you need it." — [Skills docs](https://code.claude.com/docs/en/skills)
- "Skills are also lighter on context than `CLAUDE.md` for this kind of thing… A long release procedure sitting in a skill doesn't weigh on your unrelated bug fix." "The `CLAUDE.md` rule applies to skills too: only write down what Claude can't find on its own." — [Best practices](https://code.claude.com/docs/en/best-practices)
- Context cost by feature: CLAUDE.md costs context on "Every request". Skills are "Low (descriptions every request)". User-only skills (`disable-model-invocation: true`) have "zero cost until invoked". Subagents are "Isolated from main session". Hooks are "Zero, unless hook returns additional context". — [Extend Claude Code](https://code.claude.com/docs/en/features-overview)
- "Build your setup over time" trigger table: convention wrong twice, add to CLAUDE.md. Same prompt typed repeatedly, user-invocable skill. Playbook pasted a third time, skill. Side task floods context, subagent. "You want something to happen every time without asking", hook. — [Extend Claude Code](https://code.claude.com/docs/en/features-overview)
- CLAUDE.md vs Rules vs Skills: CLAUDE.md "Every session… Core conventions and build commands". Rules "Every session, or when matching files are opened… Language-specific or directory-specific guidelines". Skills "On demand… Reference material, repeatable workflows". — [Extend Claude Code](https://code.claude.com/docs/en/features-overview)
- **[OUTDATED structure]** "Custom commands have been merged into skills. Your existing `.claude/commands/` files keep working." To migrate, move `.claude/commands/deploy.md` to `.claude/skills/deploy/SKILL.md`. — [Skills docs](https://code.claude.com/docs/en/skills)
- SKILL.md frontmatter: only `description` is recommended. The listing truncates description plus `when_to_use` at 1,536 characters. `disable-model-invocation: true` means only you can trigger it, for side-effect workflows. `user-invocable: false` makes it background knowledge only. Other fields: `allowed-tools`, `context: fork`, `paths`. Dynamic context such as `` !`git diff HEAD` `` is run and inlined. "Keep `SKILL.md` under 500 lines. Move detailed reference material to separate files." — [Skills docs](https://code.claude.com/docs/en/skills)
- Locations: `~/.claude/skills/<name>/SKILL.md` (personal), `.claude/skills/<name>/SKILL.md` (project, committed), and plugin skills. — [Skills docs](https://code.claude.com/docs/en/skills)
- Official release skill example (`.claude/skills/release/SKILL.md`, with `disable-model-invocation: true` and 4 numbered steps) — [Best practices](https://code.claude.com/docs/en/best-practices)
- Skill authoring rules: "The context window is a public good." "Default assumption: Claude is already very smart." Write descriptions in third person, saying both what the skill does and when to use it. Prefer gerund names (`processing-pdfs`). "Keep references one level deep from `SKILL.md`." Add a table of contents to reference files longer than 100 lines. "Avoid time-sensitive information" and use an "Old patterns" `<details>` section instead. Use consistent terminology. "Create evaluations BEFORE writing extensive documentation." Iterate by having "Claude A" write the skill while a fresh "Claude B" tests it. — [Skill authoring best practices](https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices)
- Context-engineering rationale: "context rot". Context "must be treated as a finite resource with diminishing marginal returns". Find "the smallest possible set of high-signal tokens that maximize the likelihood of some desired outcome". Claude Code's hybrid model: "CLAUDE.md files are naively dropped into context up front", while glob/grep fetch files "just-in-time". — [Effective context engineering](https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents)
- Subagents: "Use one when a side task would flood your main conversation with search results, logs, or file contents you won't reference again". Custom agents live in `.claude/agents/*.md`. Explore and Plan agents start without CLAUDE.md. — [Subagents docs](https://code.claude.com/docs/en/sub-agents). Official read-only reviewer example: `.claude/agents/reviewer.md` with `tools: Read, Grep, Glob`. — [Best practices](https://code.claude.com/docs/en/best-practices)
- **[OUTDATED advice, retired]** "Delegate to a subagent for a better answer": "Handing the same task to a subagent doesn't make the answer any better. A fresh reviewer does help." — [Best practices](https://code.claude.com/docs/en/best-practices)
- Hooks for things that must happen: "Put guardrails in hooks." Example Stop hook: `"command": "pnpm tsc --noEmit 1>&2 || exit 2"` blocks Claude from finishing until typecheck passes. PostToolUse formatter on `Edit|Write`. "keep the enforced set small… If you ever find yourself at forty of them, most are probably preferences." — [Best practices](https://code.claude.com/docs/en/best-practices); [Extend Claude Code](https://code.claude.com/docs/en/features-overview)
- `InstructionsLoaded` hook logs which CLAUDE.md and rules files load and why (for debugging) — [Memory docs](https://code.claude.com/docs/en/memory)
- Steering blog: CLAUDE.md "is for facts Claude should hold all the time". Treat it as an overview or index pointing to other files. "Use hooks for anything that should happen deterministically." — [Steering Claude Code, Jun 18 2026](https://claude.com/blog/steering-claude-code-skills-hooks-rules-subagents-and-more)

### Inferences
**Recommended layout for a tiny solo Python project, scaled down from the official mechanisms:**
```text
twin-bike-factory/
├── CLAUDE.md               # ≤ ~40 lines: commands, conventions, gotchas, "how we work" (read PROGRESS + next feature)
├── CLAUDE.local.md         # optional, gitignored: personal prefs (language of explanations, verbosity)
├── docs/
│   ├── SPEC.md             # what we're building + definition of done (from interview)
│   ├── PROGRESS.md         # append-only session log (harness "claude-progress.txt" idea)
│   ├── features.json       # step list with "passes": false/true (harness feature-list idea)
│   └── decisions.md        # short ADR-style log of choices not visible in code
├── .claude/
│   ├── settings.json       # 1–2 hooks max: ruff format on Edit|Write; Stop hook running pytest
│   ├── skills/
│   │   └── end-session/SKILL.md   # disable-model-invocation: summarize → update PROGRESS/features → propose CLAUDE.md edits → commit
│   └── agents/
│       └── reviewer.md     # read-only reviewer vs SPEC.md, "skip style"
└── tests/                  # the pass/fail check Claude runs
```
- Rules (`.claude/rules/` with `paths:`) and plugins are probably unnecessary for a single small package. Skip them until a part-of-codebase rule actually shows up.
- Every item above is optional and should be added only when its trigger from the "build your setup over time" table actually occurs. Anthropic's guidance consistently warns against setting it all up in advance.
- The biggest win at small scale is a deterministic check (pytest, ruff) that Claude can run, named in CLAUDE.md and possibly enforced by a Stop hook. Anthropic calls this the single most useful line, and Boris says verification gives 2-3x better results.

### Gaps
- I found no Anthropic guidance aimed at solo or student projects. The scaling-down above is my inference.
- I didn't read the last ~10K characters of the skills docs page (truncated). Minor fields may be missing.

---

## Q5. Is CLAUDE.md interoperable with AGENTS.md?

### Takeaway
Yes, natively, as of late 2026. Claude Code v2.1.277+ reads `AGENTS.md` directly when there is no `CLAUDE.md` or `CLAUDE.local.md`. If both exist, only CLAUDE.md is read by default. The official ways to keep one shared file are a `CLAUDE.md` that starts with `@AGENTS.md` followed by Claude-specific lines (recommended, and works on Windows), or `ln -s AGENTS.md CLAUDE.md` (no Claude-specific content; Windows caveats).

### Cited Findings
- "Claude Code can read `AGENTS.md` as your project instructions, so a repository already set up for other coding agents works without adding a `CLAUDE.md`, an import, or a setting." This requires v2.1.277 or later. — [Memory docs](https://code.claude.com/docs/en/memory)
- Default behavior (`claude-md-or-agents-md`): with only AGENTS.md, Claude reads AGENTS.md. With AGENTS.md plus CLAUDE.md or CLAUDE.local.md, it reads "Your `CLAUDE.md` files only". With a CLAUDE.md that imports AGENTS.md, it reads both through the import. Other values, set via `/config` under **Project instructions**: `claude-md-and-agents-md`, `claude-md`, `managed-only`. — [Memory docs](https://code.claude.com/docs/en/memory)
- Gotcha: "Because `CLAUDE.local.md` counts, adding one… in a project that relies on `AGENTS.md` stops Claude from reading `AGENTS.md` for you." `AGENTS.local.md`, `AGENTS.override.md` and `.agents/` are not read. — [Memory docs](https://code.claude.com/docs/en/memory)
- Recommended shared-file pattern:
  ```markdown
  @AGENTS.md

  ## Claude Code

  Use plan mode for changes under `src/billing/`.
  ```
  Symlink alternative: `ln -s AGENTS.md CLAUDE.md`. Edit/Write tools "refuse to write through a symlink" and redirect edits to AGENTS.md. On Windows, use the import instead, since symlinks need admin rights or Developer Mode and may check out as plain text. — [Memory docs](https://code.claude.com/docs/en/memory)
- Old workarounds: a CLAUDE.md that tells Claude "in words" to read AGENTS.md is unreliable ("Claude sees `AGENTS.md` only if it decides to open the file"). A SessionStart hook that prints AGENTS.md should be removed, since it now duplicates content. — [Memory docs](https://code.claude.com/docs/en/memory)
- Migration: `/init` folds in `.cursor/rules`, `.cursorrules` and `.github/copilot-instructions.md`, and with `CLAUDE_CODE_NEW_INIT=1` also AGENTS.md, `.windsurfrules`, `.clinerules` and others. `/import` copies another agent's config. — [Memory docs](https://code.claude.com/docs/en/memory)
- `/doctor prompt-audit` covers AGENTS.md too — [Memory docs](https://code.claude.com/docs/en/memory)
- Skills are portable across tools via the Agent Skills open standard (Dec 2025) — [Agent Skills post](https://www.anthropic.com/engineering/equipping-agents-for-the-real-world-with-agent-skills)

### Inferences
- For a solo project that might also be used with Codex, Cursor or Copilot, the most robust option is `AGENTS.md` as the single source, plus a 2-line `CLAUDE.md` containing `@AGENTS.md` and any Claude-only notes. If only Claude Code will ever be used, a plain CLAUDE.md is simplest.
- **[OUTDATED]** Pre-v2.1.277 (2025) advice to symlink or import AGENTS.md, or to use a SessionStart hook, was a workaround. The import is still valid; the hook approach should be dropped.

### Gaps
- I didn't check whether other tools (Codex, Cursor) honor `@file` imports inside AGENTS.md. If not, keep AGENTS.md self-contained and put any imports only in CLAUDE.md.
- I didn't consult "Building effective agents" (Dec 2024). Its "simplest solution first" principle is echoed and sourced above via the Mar 2026 harness post.
