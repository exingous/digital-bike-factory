# Industry standards for agent-readable project docs, outside Anthropic (2025-2026)

Scope: AGENTS.md, llms.txt, Cursor rules, Copilot instructions, GEMINI.md, Kiro steering, spec-driven development (Spec Kit, Kiro, Tessl, OpenSpec), what OpenAI, Stripe, Vercel, Shopify, Amp and Factory say publicly, and empirical studies. End use: a tiny solo Python student project built with Claude Code. Research date: 2026-12-20.

Hype vs evidence labels used below: **[EVIDENCE]** means a controlled or measured study. **[VENDOR-EVAL]** means a vendor's own benchmark. **[PRACTICE]** means a description of how one team works. **[OPINION]** means a guide or commentary.

---

## Q1. What is the consensus format and content for AGENTS.md, how do the tool files differ (CLAUDE.md, AGENTS.md, GEMINI.md, copilot-instructions, Cursor rules, Kiro steering, llms.txt), and how do teams keep one source of truth?

### Takeaway
AGENTS.md has become the cross-vendor default. It is plain Markdown with no required schema and is now governed by the Linux Foundation's Agentic AI Foundation. Each tool still has its own native file, and the tools differ mainly in how they scope and load instructions. The common single-source-of-truth pattern is to make AGENTS.md the real file and point the other tools at it, by symlink or import (for Claude Code: `@AGENTS.md` inside CLAUDE.md, or simply no CLAUDE.md). llms.txt is a different thing: a website or docs-site index for LLMs, not a repo instruction file. Evidence that crawlers actually use it is weak.

### Cited Findings

**AGENTS.md: origin, stewardship, adoption**
- OpenAI released AGENTS.md in August 2025 as a universal standard for giving coding agents project-specific guidance — [Linux Foundation press release](https://www.linuxfoundation.org/press/linux-foundation-announces-the-formation-of-the-agentic-ai-foundation)
- The format came from a joint effort by OpenAI, Google, Cursor, Factory, Amp and Sourcegraph, and is now stewarded by the Agentic AI Foundation under the Linux Foundation — [Factory docs](https://docs.factory.ai/cli/configuration/agents-md); [agents.md](https://agents.md/)
- The Linux Foundation announced the Agentic AI Foundation (AAIF) on 9 Dec 2025. Founding contributions were Anthropic's MCP, Block's goose and OpenAI's AGENTS.md. Google, Microsoft, AWS, Bloomberg and Cloudflare are supporters. AAIF is a directed fund under the Linux Foundation — [Linux Foundation](https://www.linuxfoundation.org/press/linux-foundation-announces-the-formation-of-the-agentic-ai-foundation); [OpenAI blog](https://openai.com/index/agentic-ai-foundation/)
- agents.md calls the format "a README for agents" and claims use by "over 60k open-source projects", for example openai/codex, apache/airflow and temporalio/sdk-java. This count is self-reported and was not independently verified — [agents.md](https://agents.md/)
- Tools listed as supporting it: OpenAI Codex, Google Jules, Gemini CLI, Aider, goose, opencode, Zed, Warp, VS Code, Devin, JetBrains Junie, Amp, Cursor, RooCode, GitHub Copilot coding agent, Windsurf and Augment Code — [agents.md](https://agents.md/)

**AGENTS.md: recommended content**
- There are no required fields. Suggested sections: project overview, build and test commands, code style, testing instructions, security considerations. Optional extras: commit/PR guidelines, large datasets, deployment — [agents.md](https://agents.md/)
- If test commands are listed, agents "will try to run relevant checks and fix failures before finishing" — [agents.md](https://agents.md/)
- GitHub's analysis of more than 2,500 agents.md files (Matt Nigh, 19 Nov 2025) [OPINION/pattern analysis, not a controlled study]:
  - Cover six areas: commands, testing, project structure, code style, git workflow, boundaries.
  - "Put relevant executable commands in an early section", with flags included.
  - "One real code snippet showing your style beats three paragraphs describing it."
  - Use three-tier boundaries: "always do, ask first, never do". "Never commit secrets" was the most common helpful constraint.
  - "Most agent files fail because they're too vague", and "The best agent files grow through iteration, not upfront planning."
  - [GitHub Blog](https://blog.github.com/ai-and-ml/github-copilot/how-to-write-a-great-agents-md-lessons-from-over-2500-repositories/)
- AAIF's own guidance ("Writing an effective AGENTS.md", Steve Kearns, 13 Aug 2026):
  - Include only what the agent cannot safely infer. The test is whether knowing it would change the agent's actions.
  - Good candidates: exact commands (especially where a plausible alternative is wrong), generated files and their real sources, architectural boundaries, actions needing human approval, and which checks to run while iterating versus before finishing.
  - Exclude: facts obvious from the repo, generic advice, directory listings and repo overviews, copies of existing docs (point to them instead), rules a linter or formatter can enforce, and secrets.
  - No numeric length target ("a small project may need much less"). Don't fill every template heading. "Outdated warnings are worse than none." Use repeated agent mistakes as the signal to add a line, and remove lines that no longer affect decisions.
  - [AAIF blog](https://aaif.io/blog/writing-an-effective-agents-md)
- Factory: keep files small. Its size limits are "caps, not targets. Smaller files are usually better" — [Factory docs](https://docs.factory.ai/cli/configuration/agents-md)

**AGENTS.md: nesting in monorepos**
- Agents read the nearest AGENTS.md in the directory tree, so the closest file wins, and "explicit user chat prompts override everything." At the time of writing, OpenAI's main repo had 88 AGENTS.md files — [agents.md](https://agents.md/)
- Codex implementation:
  - Global file: `~/.codex/AGENTS.md`, or `AGENTS.override.md` if present.
  - Codex then walks from the git root down to the current directory and takes at most one file per directory (override, then AGENTS.md, then fallback names).
  - Files are concatenated root-first, so closer files come later and override broader ones.
  - Combined size is capped by `project_doc_max_bytes`, default 32 KiB. Fallback filenames are configurable.
  - Code-review rules can go in a `## Code Review Rules` section.
  - [OpenAI Codex docs](https://learn.chatgpt.com/docs/agent-configuration/agents-md)
- Amp loads AGENTS.md from the current directory and its parents up to $HOME, plus global files under ~/.config, and offers to generate one — [Amp docs](https://ampcode.com/docs/customize/agents-md)
- Factory loads ./AGENTS.md, the nearest parent up to the repo root, subfolder files where it works, and a personal ~/.factory/AGENTS.md — [Factory docs](https://docs.factory.ai/cli/configuration/agents-md)
- AAIF: nest only where there are real boundaries, such as different languages, build systems or ownership. Discovery behavior "may differ between agent implementations", so test with the agents you actually use — [AAIF blog](https://aaif.io/blog/writing-an-effective-agents-md)

**How the tool-specific files differ**
- **GitHub Copilot** has three layers:
  - `.github/copilot-instructions.md` (repo-wide).
  - `.github/instructions/**/*.instructions.md`, path-specific via an `applyTo` glob in frontmatter, with an `excludeAgent` option.
  - Agent instructions in `AGENTS.md`, with `CLAUDE.md` and `GEMINI.md` accepted in some products. The nearest AGENTS.md takes precedence.
  - Priority: path-specific, then repo-wide, then agent files. Custom instructions are not used for inline as-you-type suggestions.
  - [GitHub Docs: custom instructions support](https://docs.github.com/en/copilot/reference/custom-instructions-support); [GitHub Docs: add repository instructions](https://docs.github.com/en/copilot/how-tos/copilot-on-github/customize-copilot/add-custom-instructions/add-repository-instructions); [VS Code docs](https://code.visualstudio.com/docs/agent-customization/custom-instructions)
- **Cursor**:
  - Project rules live in `.cursor/rules` and "must use the `.mdc` extension" (YAML frontmatter: `description`, `globs`, `alwaysApply`). Four types: Always Apply, Apply Intelligently (judged from the description), Apply to Specific Files (globs), Apply Manually (@-mention).
  - AGENTS.md is supported at the root and in subdirectories ("more specific instructions taking precedence").
  - Precedence: Team Rules, then Project Rules, then User Rules.
  - Best practice: "Keep rules under 500 lines", split them into composable rules, and reference files rather than copying them. Add a rule only when the agent repeats a mistake.
  - Note: cursor.com/docs/rules now 308-redirects to docs.grok.com ("Grok Build"), a page that keeps Cursor's paths. I did not investigate the ownership change.
  - [Cursor/Grok Build rules docs](https://docs.grok.com/build/agents-window/rules)
- **Gemini CLI GEMINI.md**: hierarchical. Global `~/.gemini/GEMINI.md`, then project files found by searching up from the current directory. All found files are concatenated and sent with every prompt. Files can be split with `@file.md` imports. The filename is configurable (e.g. `["AGENTS.md","CONTEXT.md","GEMINI.md"]`), though the exact settings key varies by version (`context.fileName` vs `contextFileName`) — [Gemini CLI docs](https://geminicli.com/docs/cli/gemini-md/); [agents.md FAQ](https://agents.md/)
- **AWS Kiro steering** (`.kiro/steering/`):
  - Default files: `product.md`, `tech.md`, `structure.md`.
  - Inclusion modes via frontmatter: `always` (default, "keep these files short"), `fileMatch`, `manual`, `auto` (description-matched, like skills).
  - Global steering in `~/.kiro/steering`. Workspace steering wins conflicts.
  - AGENTS.md is supported at the root and in subfolders but is always included, with no inclusion modes.
  - Best practice: one domain per file, explain the reasoning, and never include secrets.
  - [Kiro steering docs](https://kiro.dev/docs/steering/)
- **Claude Code vs AGENTS.md**:
  - Anthropic's docs (Oct 2025) said to import AGENTS.md into CLAUDE.md with `@AGENTS.md` "to maintain a single source of truth" — [Simon Willison, 25 Oct 2025](https://simonwillison.net/2025/Oct/25/claude-docs/)
  - Sept 2026: "Starting today in version 2.1.277, if there is no CLAUDE.md in a folder, Claude will check for and use AGENTS.md" (Thariq Shihipar, quoted). This implies CLAUDE.md wins when both exist — [Simon Willison, 18 Sep 2026](https://simonwillison.net/2026/Sep/18/thariq-shihipar/)
- **Structural difference across tools** [inference from the docs above]:
  - Cursor `.mdc`, Copilot `*.instructions.md` and Kiro `fileMatch` all offer glob or path scoping.
  - Plain AGENTS.md offers only directory scoping, through nesting.
  - CLAUDE.md and GEMINI.md add `@` imports.

**Keeping one source of truth**
- Migration pattern from agents.md: rename the old file to AGENTS.md and symlink the old name to it (`mv AGENT.md AGENTS.md && ln -s AGENTS.md AGENT.md`) — [agents.md](https://agents.md/)
- Symlink caveat: on Windows a symlink needs admin rights or Developer Mode, so prefer the `@AGENTS.md` import there [OPINION] — [SSW rule](https://ssw.com.au/rules/symlink-agents-to-claude); [DEV post](https://dev.to/snapsynapse/one-agentsmd-every-tool-how-i-stopped-copy-pasting-claudemd-everywhere-8d3)
- At enterprise scale, Stripe picked one rule format (Cursor `.mdc`, chosen for directory and file-pattern scoping), auto-syncs it into a format Claude Code reads, and avoids "duplication of rule files". Its in-house agent reads the same rules as human-directed agents [PRACTICE] — [Stripe Minions Part 2](https://stripe.dev/blog/minions-stripes-one-shot-end-to-end-coding-agents-part-2)

**llms.txt / llms-full.txt**
- Proposed by Jeremy Howard (Answer.AI) in Sept 2024: a Markdown index at `/llms.txt` to help LLMs use a website. The spec page is now "v2" (v2.1). It "does not include any particular recommendation for how to process the llms.txt file" — [Answer.AI post](https://www.answer.ai/posts/2024-09-03-llmstxt); [llmstxt.org](https://llmstxt.org/)
- Publishers include Anthropic, Cloudflare and Mintlify. Doc platforms such as Mintlify auto-generate the file — [Search Engine Land](https://searchengineland.com/llms-txt-proposed-standard-453676); [llmstxt.org](https://llmstxt.org/)
- llms-full.txt (the whole docs in one file) reportedly came from Mintlify with Anthropic. This rests on a Mintlify-authored claim, with no primary Answer.AI confirmation found — [Mintlify DEV post](https://dev.to/tiffany-mintlify/what-is-llmstxt-how-it-works-and-examples-p0p)
- Adoption: 11.23% of the Tranco top 10k sites published llms.txt in Nov 2026, roughly double June 2026 — [AnswerIndex](https://answerindex.org/reports/2026-11-ai-crawler-index/)
- Evidence on usefulness is weak:
  - OtterlyAI: only 0.1% of AI-crawler requests hit /llms.txt over 90 days, with no correlation between having the file and crawler activity — [OtterlyAI](https://otterly.ai/blog/the-llms-txt-experiment/)
  - Ahrefs, as reported: 97% of llms.txt files got zero AI-crawler requests in the study month — [llms.blog](https://www.llms.blog/posts/fourteen-million-llms-txt-files-four-hundred-readers)
  - An mid-2025 article: "no major LLM provider currently supports llms.txt" — [ppc.land](https://ppc.land/llms-txt-adoption-stalls-as-major-ai-platforms-ignore-proposed-standard/)
  - Several of these sources are SEO/GEO vendors with commercial interests [OPINION/VENDOR].
- Where llms.txt does help is when an agent is explicitly pointed at it, or when the file is vendored into the repo:
  - OpenAI's harness-engineering repo keeps third-party `*-llms.txt` files (`uv-llms.txt`, `nixpacks-llms.txt`, `design-system-reference-llms.txt`) under `docs/references/` [PRACTICE] — [OpenAI harness engineering](https://openai.com/index/harness-engineering/)
  - Vercel's AGENTS.md docs index works on the same "pointer to local docs" principle (see Q3) — [Vercel blog](https://vercel.com/blog/agents-md-outperforms-skills-in-our-agent-evals)

### Inferences
- For a solo Python project used only with Claude Code, a single CLAUDE.md is enough. Making it portable costs little: either write AGENTS.md and have CLAUDE.md contain `@AGENTS.md` (or omit CLAUDE.md on Claude Code 2.1.277+), or symlink. Both keep one file to maintain.
- The cross-vendor consensus on content is short, specific and non-inferable: exact commands (e.g. `uv run pytest -q`), never/ask-first boundaries, gotchas, and pointers to deeper docs. Overviews, directory trees and generic advice don't earn their place.
- Glob-scoped rules (Cursor `.mdc`, Copilot `applyTo`, Kiro `fileMatch`) matter for large codebases. A small project usually does not need them. Directory nesting is needed only if the project has a real boundary, such as a separate frontend.
- llms.txt matters only if the project publishes a docs site. Inside a repo, the useful version of the idea is a local `docs/references/<lib>-llms.txt` for niche or fast-moving libraries the agent doesn't know well.

### Gaps
- No independent verification of the "60k projects" figure. GitHub code-search counts were not checked.
- Stripe's public docs never confirmed using llms.txt. No first-party Shopify or Google engineering post on internal AGENTS.md practice was found. Shopify's storefront `/agents.md` is a different, commerce-facing file — [learnshopify.dev](https://learnshopify.dev/blog/shopify-llms-txt-agents-md)
- AAIF governance details for AGENTS.md (spec versioning, maintainers) were not found.
- I could not verify why cursor.com docs redirect to docs.grok.com.

---

## Q2. What is spec-driven development (SDD), what file artifacts does it prescribe, and is it worth it for small projects?

### Takeaway
SDD means writing a structured spec (requirements, then design or plan, then tasks) before the agent codes, and keeping it as a source of truth. GitHub Spec Kit, AWS Kiro, Tessl and OpenSpec all package this. Thoughtworks rates the technique "Assess", and its most careful reviewer (Birgitta Böckeler) found it heavy for small problems: lots of Markdown to review, and agents that still ignore the spec. For a solo student project, a lightweight spec-first habit (a short plan file per feature, then a task checklist) captures most of the value without the toolchains.

### Cited Findings

**Definitions and levels**
- Böckeler (martinfowler.com, 15 Oct 2025) defines SDD as writing a spec before coding with AI, with the spec as the source of truth for human and AI. She describes three levels:
  - **Spec-first**: the spec is written for the current task. All the tools she found work this way.
  - **Spec-anchored**: the spec is kept and evolved with the feature.
  - **Spec-as-source**: humans edit only the spec, never the code.
  - [Böckeler, martinfowler.com](https://www.martinfowler.com/articles/exploring-gen-ai/sdd-3-tools.html)
- Tessl: specs, "not code", are "the primary artifact". GitHub: "maintaining software means evolving specifications" — [Böckeler](https://www.martinfowler.com/articles/exploring-gen-ai/sdd-3-tools.html)
- Böckeler, on a Thoughtworks podcast: the word "spec" is "still super fuzzy" — [Thoughtworks podcast](https://www.thoughtworks.com/en-gb/insights/podcasts/technology-podcasts/what-is-spec-driven-development)

**Artifacts by tool**
- **GitHub Spec Kit**:
  - An open-source toolkit and CLI that installs templates and slash commands into many agents.
  - SDD flow: `/speckit-constitution` (once per project), then per feature `/speckit-specify`, `/speckit-plan`, `/speckit-tasks`, `/speckit-implement` and `/speckit-converge`. Implement and converge repeat until converge reports "Converged".
  - Newer optional extensions cover bug fixing (`/speckit-bug-assess|fix|test`) and idea assessment.
  - Memory lives in `.specify/memory`. Roughly 156k stars.
  - [GitHub spec-kit README](https://github.com/github/spec-kit)
  - Böckeler: the constitution is a "memory bank" of immutable principles. One spec spanned about 8 files, and each spec gets its own branch — [Böckeler](https://www.martinfowler.com/articles/exploring-gen-ai/sdd-3-tools.html)
  - Thoughtworks Radar (Apr 2026): Spec Kit is under "Assess". Teams use it "mostly in brownfield environments". A useful constitution "typically captures project scope, domain context, technology versions, coding standards and repository structure" — [Thoughtworks Radar: GitHub Spec Kit](https://www.thoughtworks.com/radar/languages-and-frameworks/github-spec-kit)
- **AWS Kiro**:
  - Per spec: `requirements.md` (user stories and acceptance criteria; GIVEN/WHEN/THEN per Böckeler), or `bugfix.md` for bugs; `design.md` (architecture, sequence diagrams, data flow, error handling, testing strategy); `tasks.md` (trackable tasks).
  - Feature Specs can be Requirements-First or Design-First. "Run all tasks" groups tasks into dependency waves.
  - A **Quick Spec** mode generates all three files "without approval gates" for well-understood features.
  - [Kiro specs docs](https://kiro.dev/docs/specs/); [Böckeler](https://www.martinfowler.com/articles/exploring-gen-ai/sdd-3-tools.html)
  - The project memory is the separate steering files (see Q1) — [Kiro steering](https://kiro.dev/docs/steering/)
- **Tessl** (private beta at review time): explores spec-as-source. Generated code carries a "GENERATED FROM SPEC - DO NOT EDIT" header, and one spec maps to one code file. Böckeler saw non-determinism when regenerating code from the same spec — [Böckeler](https://www.martinfowler.com/articles/exploring-gen-ai/sdd-3-tools.html)
- **OpenSpec**: moved from Assess to Trial on the Thoughtworks Radar after "several of our teams have reported success". The entry still cautions that agents generate spec Markdown "prolifically" — [Thoughtworks Radar: OpenSpec](https://www.thoughtworks.com/radar/tools/openspec)
- **OpenAI's harness-engineering team** (not branded SDD, functionally similar) [PRACTICE]:
  - `docs/product-specs/` and `docs/design-docs/` (with `core-beliefs.md`), plus `docs/exec-plans/active/`, `completed/` and `tech-debt-tracker.md`.
  - Small changes use "ephemeral lightweight plans". Complex work gets checked-in execution plans with "progress and decision logs".
  - [OpenAI harness engineering](https://openai.com/index/harness-engineering/)

**Critiques and fit for small projects**
- Böckeler [OPINION, hands-on]:
  - Kiro turned a small bug into 4 user stories with 16 acceptance criteria, "like using a sledgehammer to crack a nut". Spec Kit felt like overkill for a 3–5 point feature.
  - Spec Kit produced "a LOT of markdown files", repetitive and tedious to review. She "would rather review code".
  - It gave a false sense of control: agents ignored instructions (Spec Kit regenerated existing classes as duplicates) and over-applied constitution articles.
  - She worries spec-anchored and spec-as-source could get "the downsides of both MDD and LLMs": inflexibility plus non-determinism.
  - [Böckeler](https://www.martinfowler.com/articles/exploring-gen-ai/sdd-3-tools.html)
- Thoughtworks Radar on SDD as a technique: first published Nov 2025, rated "Assess" — [Thoughtworks Radar: SDD](https://www.thoughtworks.com/radar/techniques/spec-driven-development)
- Radar Vol. 34 (Apr 2026):
  - SDD "featured prominently" that cycle.
  - It describes "instruction bloat" leading to context rot. One team kept agent instructions lean by moving reusable guidance into skills.
  - Terms like SDD and "harness engineering" are used inconsistently.
  - [Thoughtworks Radar Vol. 34 PDF](https://www.thoughtworks.com/content/dam/thoughtworks/documents/radar/2026/04/tr_technology_radar_vol_34_en.pdf)

### Inferences
- What scales down to a tiny solo project is the spec-first habit, not the toolchains:
  - one short `docs/plans/<feature>.md` holding the goal, acceptance criteria and a task checklist;
  - a `docs/decisions` or "core beliefs" note for durable choices (a mini constitution);
  - a completed/active split so the agent knows what is current.
- Kiro's Quick Spec mode and OpenAI's "ephemeral lightweight plans" both show that even SDD proponents use lighter paths for small, well-understood work.
- The full Spec Kit flow (constitution plus ~8 files per feature plus a branch per spec) is likely over-engineered for a student project. The value is clearest on fuzzy or larger features and on brownfield teams.
- The key risk for a solo dev is review fatigue: unread generated specs turn into stale, conflicting context. That is exactly the "rot" failure mode OpenAI and AAIF warn about (Q1, Q3).

### Gaps
- No controlled empirical study comparing SDD with plain prompting on outcomes was found. An arXiv preprint on SDD exists ([arXiv 2602.00180](https://arxiv.org/html/2602.00180)) but was not reviewed.
- The current Spec Kit README no longer lists the per-feature file names. Earlier versions produced `spec.md`, `plan.md` and `tasks.md`, but that is not verified against the current README.
- Kiro's EARS notation was not covered on the fetched specs page.

---

## Q3. What do big companies publicly say about their internal docs-for-agents practices?

### Takeaway
The public accounts converge on a few principles:
- keep the always-loaded file small, as a map or index;
- push detail into scoped or on-demand files (nested AGENTS.md, scoped rules, a `docs/` system of record);
- keep docs mechanically verified (linters, CI, doc-gardening agents);
- reuse one set of rules across every agent.

OpenAI, Stripe and Vercel give the most concrete accounts. Shopify's public statement is a culture mandate, not a docs format.

### Cited Findings

**OpenAI: "Harness engineering" (Ryan Lopopolo, 11 Feb 2026)** [PRACTICE]
- Project scale:
  - First commit late Aug 2025, run over about five months.
  - About 1M lines of code with "0 lines of manually-written code".
  - Started with 3 engineers and grew to 7. About 1,500 merged PRs, averaging 3.5 PRs per engineer per day.
  - The team estimates about 1/10 of the time of hand-writing the code.
  - [OpenAI](https://openai.com/index/harness-engineering/)
- AGENTS.md is about 100 lines, treated as "the table of contents": "give Codex a map, not a 1,000-page instruction manual". The initial AGENTS.md was written by Codex itself — [OpenAI](https://openai.com/index/harness-engineering/)
- Four failure modes they saw with one big file:
  - "Context is a scarce resource"
  - "When everything is 'important,' nothing is"
  - "It rots instantly"
  - "It's hard to verify"
  - Their remedy is "progressive disclosure": a small, stable entry point that points to deeper sources.
  - [OpenAI](https://openai.com/index/harness-engineering/)
- `docs/` is the "system of record":
  - Top level: `ARCHITECTURE.md`, plus `DESIGN.md`, `FRONTEND.md`, `PLANS.md`, `PRODUCT_SENSE.md`, `QUALITY_SCORE.md`, `RELIABILITY.md`, `SECURITY.md`.
  - Subfolders: `design-docs/` (`index.md`, `core-beliefs.md`), `exec-plans/` (`active/`, `completed/`, `tech-debt-tracker.md`), `generated/db-schema.md`, `product-specs/`, `references/*-llms.txt`.
  - [OpenAI](https://openai.com/index/harness-engineering/)
- Freshness:
  - Dedicated linters and CI check that the knowledge base is current, cross-linked and well structured.
  - A recurring "doc-gardening" agent opens fix-up PRs for stale docs.
  - A quality document grades each domain and layer. Design docs carry a verification status.
  - Custom lint errors include remediation instructions written for agents.
  - Background "golden principles" cleanup tasks open small refactor PRs, most reviewable in under a minute and automerged.
  - [OpenAI](https://openai.com/index/harness-engineering/)
- The OpenAI main repo had 88 nested AGENTS.md files at the time agents.md was written — [agents.md](https://agents.md/)

**Stripe: "Minions" (Alistair Gray, Part 2, 19 Feb 2026)** [PRACTICE]
- Over 1,300 merged PRs per week are "completely minion-produced", up from 1,000. Humans review them — [Stripe](https://stripe.dev/blog/minions-stripes-one-shot-end-to-end-coding-agents-part-2)
- "we almost exclusively give minions context from files that are scoped to specific subdirectories or file patterns", and "we use unconditional global rules very judiciously" — [Stripe](https://stripe.dev/blog/minions-stripes-one-shot-end-to-end-coding-agents-part-2)
- Stripe standardized on Cursor's rule format, which is synced so Claude Code reads it too. Minions, Cursor and Claude Code share one rule set — [Stripe](https://stripe.dev/blog/minions-stripes-one-shot-end-to-end-coding-agents-part-2)
- Dynamic context comes from Toolshed, a central MCP server with about 500 tools. Each minion gets a deliberately small default subset — [Stripe](https://stripe.dev/blog/minions-stripes-one-shot-end-to-end-coding-agents-part-2)
- Feedback over docs:
  - Local linters run deterministically before the agent pushes.
  - A maximum of 2 CI rounds, then the work goes back to a human.
  - More than 3M tests provide the feedback.
  - [Stripe](https://stripe.dev/blog/minions-stripes-one-shot-end-to-end-coding-agents-part-2)

**Vercel: "AGENTS.md outperforms skills in our agent evals" (Jude Gao, 27 Jan 2026)** [VENDOR-EVAL]
- Tasks used Next.js 16 APIs not in model training data. Pass rates (build, lint and test assertions; the model was not named):

| Configuration | Pass rate |
|---|---|
| Baseline, no docs | 53% |
| Skill, default behavior | 53% |
| Skill with explicit instructions | 79% |
| AGENTS.md docs index | 100% |

  [Vercel](https://vercel.com/blog/agents-md-outperforms-skills-in-our-agent-evals)
- The index is a compressed pointer list of about 8 KB (down from about 40 KB, with no loss) to version-matched docs downloaded into `.next-docs/`. It is generated by `npx @next/codemod@canary agents-md` and tells the agent to "prefer retrieval-led reasoning over pre-training-led reasoning" — [Vercel](https://vercel.com/blog/agents-md-outperforms-skills-in-our-agent-evals)
- Why it won: there is no decision point about whether to look things up, the context is present every turn, and there are no ordering issues. Skills remain useful for user-triggered workflows such as upgrades — [Vercel](https://vercel.com/blog/agents-md-outperforms-skills-in-our-agent-evals)
- Next.js now enables managed documentation instructions by default from 16.3 — [Next.js AI agents guide](https://nextjs.org/docs/app/guides/ai-agents)

**Shopify** [culture, not format]
- Tobi Lütke's March 2025 memo: "Reflexive AI usage is now a baseline expectation at Shopify". AI use goes into performance and peer reviews, and teams must show AI can't do a job before asking for headcount — [Shopify careers (memo reproduced)](https://www.shopify.com/careers/candidate-guide/ai-usage); [Tom's Hardware](https://www.tomshardware.com/tech-industry/artificial-intelligence/shopify-ceo-teams-must-prove-ai-cant-do-a-task-before-asking-for-new-hires-resources)
- Critical take: be "judicious, not reflexive" — [Forrester](https://www.forrester.com/blogs/what-you-can-learn-from-shopifys-ceos-memo-on-workforce-ai/)
- Shopify's storefront `/agents.md` is a commerce file for shopping agents, unrelated to the repo convention — [learnshopify.dev](https://learnshopify.dev/blog/shopify-llms-txt-agents-md)

**Amp (Sourcegraph) and Factory**
- Both read AGENTS.md hierarchically (see Q1). Amp offers to generate one. Factory says smaller is better — [Amp](https://ampcode.com/docs/customize/agents-md); [Factory](https://docs.factory.ai/cli/configuration/agents-md)

**GitHub**
- Beyond the 2,500-repo analysis, GitHub promotes specialist agent files (e.g. `.github/agents/docs-agent.md`). Suggested starting agents: docs, test, lint ("a fairly safe agent to create early on"), API and dev-deploy — [GitHub Blog](https://blog.github.com/ai-and-ml/github-copilot/how-to-write-a-great-agents-md-lessons-from-over-2500-repositories/)

### Inferences
- Shared pattern: a small always-on index, detail in on-demand files, verification by tooling, and one rule source for all agents. It is the same "progressive disclosure" idea in OpenAI, Stripe, Vercel, Kiro and Cursor.
- What scales down to a tiny Python repo:
  1. A root instruction file under about 100 lines with commands, boundaries, gotchas, and a "where to find X" index.
  2. A small `docs/` system of record: `ARCHITECTURE.md`, a decisions or core-beliefs file, `plans/active` and `plans/completed`, and optionally `references/` holding llms.txt for niche libraries.
  3. Enforce rules with ruff, mypy and pytest in pre-commit or CI rather than prose. OpenAI and Stripe both lean on linters and tests more than docs.
  4. An occasional "doc-gardening" pass (ask Claude Code to check the docs against the code) instead of a recurring agent.
- What does not scale down: 88 nested files, a 500-tool MCP server, quality-score dashboards, or multi-agent rule syncing.

### Gaps
- No first-party Google, Cloudflare or Shopify engineering write-up on internal repo docs-for-agents was found.
- Vercel's evals name no model and are not independently replicated.
- OpenAI's productivity numbers are self-reported.

---

## Q4. What do empirical studies (2025-2026) say about AGENTS.md and CLAUDE.md context files?

### Takeaway
The best evidence so far is that context files do not reliably raise task success. They mostly change behavior and cost:
- agents follow the instructions, run more tests and explore more;
- cost goes up about 20% in one study, while runtime goes down about 29% in another.

Developer-written files beat LLM-generated ones. Repository overviews don't help. The useful content is non-obvious, repo-specific instructions, such as the exact tool (`uv`) or "the full test suite is slow". All the studies are small preprints and they conflict on efficiency.

### Cited Findings

**Gloaguen et al., "Evaluating AGENTS.md" (ETH Zurich group; arXiv 2602.11988; v1 12 Feb 2026, v3 29 Sep 2026)** [EVIDENCE]
- Setup:
  - SWE-bench Lite (300 tasks) with LLM-generated context files.
  - A new CTXbench: 138 Python tasks from 12 repos that already have developer-written context files.
  - Agents: Claude Code with Sonnet-4.5; Codex with GPT-5.2 and GPT-5.1 mini; Qwen Code with Qwen3-30B-coder.
  - [arXiv HTML v3](https://arxiv.org/html/2602.11988v3)
- Success rates:
  - LLM-generated files: about −0.5% on SWE-bench (p=0.87) and about −2% on CTXbench (p=0.37).
  - Developer-written files: about +2.4% (p=0.21).
  - None of these is significant. Developer-written files significantly beat LLM-generated ones (p=0.038).
  - [arXiv HTML v3](https://arxiv.org/html/2602.11988v3)
- Cost: context files add about 2.5–3.9 steps and raise cost about 20–23% for generated files and up to 19% for developer-written ones. Abstract: "over 20% on average" — [arXiv abs](https://arxiv.org/abs/2602.11988)
- Behavior:
  - Agents follow the instructions, run more tests and explore more.
  - They use the tooling the file mentions: `uv` appeared about 1.6 times per instance when mentioned versus under 0.01 when not.
  - Repository overviews did not reduce the steps needed to find relevant files.
  - [arXiv HTML v3](https://arxiv.org/html/2602.11988v3)
- Recommendations:
  - Files "should only include instructions required for coding agents that are not already present in the README".
  - "We therefore suggest omitting LLM-generated context files for the time being."
  - Files are useful for non-standard practices.
  - [arXiv HTML v3](https://arxiv.org/html/2602.11988v3)
- Nuance: when other docs were removed, LLM-generated files improved performance by about 2.7% (as summarized by AAIF) — [AAIF blog](https://aaif.io/blog/writing-an-effective-agents-md)

**Lulla et al., "On the Impact of AGENTS.md Files on the Efficiency of AI Coding Agents" (arXiv 2601.20404, Jan 2026, revised Mar 2026)** [EVIDENCE, small]
- 124 PRs across 10 repos, with and without AGENTS.md: median runtime −28.64%, output tokens −16.58%, "comparable task completion". It measures association and efficiency, not correctness — [arXiv](https://arxiv.org/abs/2601.20404)
- This conflicts with Gloaguen on cost: Gloaguen saw more steps and cost, Lulla less runtime and fewer output tokens. The setups differ.

**Khatri, "Do Context Files Help Coding Agents? A Two-Agent Ablation Study" (arXiv 2607.27250, 28 Jul 2026)** [EVIDENCE, small, single author]
- Setup: Claude Code (claude-sonnet-4-6) and Codex CLI (gpt-5.5) on 3 Python repos (pdm, firebase-admin-python, opshin). 291 runs comparing none, always-on AGENTS.md, and a selective on-demand wiki — [arXiv](https://arxiv.org/html/2607.27250v1)
- Correctness:
  - Claude: 53.3% (none), 55.6% (always-on), 55.6% (selective), p=1.00.
  - Codex: 58.8%, 56.9% and 52.9%, p=0.66.
  - Failures came from "implementation skill", not missing repo facts.
  - [arXiv](https://arxiv.org/html/2607.27250v1)
- Efficiency: in the one repo whose file warned that the full test suite is slow, Claude wall-clock fell about 24% and full-suite runs fell from 3.67 to 1.67. This was exploratory (n=4–5) — [arXiv](https://arxiv.org/html/2607.27250v1)
- Detecting a 10 pp effect needs about 120–200 tasks, which suggests most studies are underpowered. Task difficulty is agent-specific (ρ=0.75), a possible reason the studies disagree — [arXiv](https://arxiv.org/html/2607.27250v1)

**Chatlatanagulchai et al., "Agent READMEs: An Empirical Study of Context Files for Agentic Coding" (arXiv 2511.12884, Nov 2025, revised Aug 2026)** [EVIDENCE, descriptive]
- 2,303 context files from 1,925 repos. Topics covered: test procedures 75.9%, implementation details 70.8%, architecture 68.1%; security only 14.8%, performance 14.5% — [arXiv](https://arxiv.org/abs/2511.12884)
- The files are "complex, difficult-to-read artifacts" that evolve "like configuration code through frequent, small additions" — [arXiv](https://arxiv.org/abs/2511.12884)

**Others**
- AAIF ran a five-run experiment on one repo with one agent. On a complex task, 2 of 5 runs without the file got lost or ran an unrequested production build, and none with the file did. This is anecdotal [VENDOR-EVAL] — [AAIF blog](https://aaif.io/blog/writing-an-effective-agents-md)
- Vercel's 53% → 100% result (Q3) is the strongest pro-context number. It covers a special case: APIs absent from training data, where docs are needed [VENDOR-EVAL] — [Vercel](https://vercel.com/blog/agents-md-outperforms-skills-in-our-agent-evals)
- A related study on context engineering in open-source repos exists ([arXiv 2510.21413](https://arxiv.org/html/2510.21413v2)) but was not reviewed in detail.

### Inferences
- Reconciling the evidence: context files help when they carry information the model cannot get otherwise. Examples are unseen APIs (Vercel), repo-specific tooling (`uv`), slow-test warnings and non-standard conventions. They don't help when they restate what's in the README or the code (overviews, directory trees). This fits OpenAI's "map not manual" and AAIF's "can't safely infer" test.
- For the student project:
  - Hand-write the file rather than accepting a `/init`-generated dump wholesale, or at least prune a generated draft hard.
  - Keep it short, since every line costs tokens on every turn.
  - Spend the effort on tests and linters, which give the agent feedback it can act on.
- Expect efficiency gains (fewer wrong commands and re-explorations), not big correctness gains. Measure informally by watching for repeated mistakes and adding one line per recurring mistake.

### Gaps
- Most of the studies are non-peer-reviewed preprints with small samples (3–12 repos, 15–300 tasks). Several are Python-only.
- No study isolates the effect of nested files, scoped rules, or `docs/` knowledge bases versus a single file on small projects.
- No empirical study of llms.txt's effect on coding-agent task success was found. Crawler-log studies measure a different use case.
