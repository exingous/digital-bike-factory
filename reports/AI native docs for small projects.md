# Shrink the always-on file, log every decision

In late 2026, the teams furthest along with coding agents (Anthropic's Claude Code team, OpenAI, Stripe, Vercel) keep their documentation in the same layered shape. There is **one short, hand-written instruction file that is always loaded** (CLAUDE.md or AGENTS.md, under 200 lines and often under 100). It works as a map, not a manual. **Everything else loads only when needed**: specs, plans, decision records and reference docs sit as plain Markdown in the repo, procedures become skills, and rules that must never break become hooks, linters and tests rather than prose. The other key practice is a **work loop that writes state to disk**: a spec, a progress log, a decision log and git commits, so that every fresh session can pick up where the last one stopped. This matters because the best 2026 studies find that context files **do not reliably raise task success**. They change behaviour and cost, and they help only when they carry facts the agent cannot infer, such as exact commands, unusual conventions and decisions made outside the code. For twin-bike-factory the answer follows directly. Keep `kb/01` as the spec. Add a CLAUDE.md of about 50 lines, a decision log fed by `kb/03-open-questions.md`, a progress file with a 10-step status board, and (from Step 5) a results table written by code. Hooks, a skill and CI wait until a specific trigger shows up. One part of your current plan needs changing: decisions should go in a decision log, not in CLAUDE.md. The final section gives the full system, ready to apply.

## Big teams converged on a small map plus on-demand detail

Anthropic's current Claude Code documentation is now strongly minimalist. The rule for CLAUDE.md is: "Only write down what Claude can't find by reading the repo, or what it would otherwise spend time rediscovering every session." It comes with a two-question filter: could Claude find it by reading the code, and would it actually look? If both answers are yes, leave it out ([Best practices](https://code.claude.com/docs/en/best-practices)). The recommended content is short and operational. It covers the exact test, typecheck and lint commands, places where the code is misleading, "decisions that aren't in the repo", and "anything you've had to correct twice already". The official example is about a dozen lines under three headings: Commands, Conventions, Gotchas ([Best practices](https://code.claude.com/docs/en/best-practices)). The size ceiling is explicit: "**target under 200 lines per CLAUDE.md file**. Longer files consume more context and reduce adherence" ([Memory docs](https://code.claude.com/docs/en/memory)). The June 2026 steering post adds "give it an owner, and review changes to it like code" ([Steering Claude Code](https://claude.com/blog/steering-claude-code-skills-hooks-rules-subagents-and-more)). Two pieces of 2025 advice are now **officially retired**: describing your architecture and file layout in CLAUDE.md ("Claude reads the repo itself"), and adding IMPORTANT or ALL CAPS to lines Claude ignores. On the second, the docs now say emphasis "mostly makes Claude over-apply the rule". A rule that cannot bend belongs in a hook, and a line that gets lost means "the file needs to be shorter" ([Best practices](https://code.claude.com/docs/en/best-practices)). Two mechanical details matter for a small repo. **`@imports` do not save context**, because imported files load together with the file that imports them. **HTML comments are stripped before injection**, so you can leave notes to yourself that cost no tokens ([Memory docs](https://code.claude.com/docs/en/memory)).

The Claude Code team's own habits follow from this. Boris Cherny's January 2026 thread is known only through secondary coverage, because the original X post could not be fetched. It describes a shared team CLAUDE.md of about **2.5k tokens**, every team keeping a CLAUDE.md in git "to document mistakes", tagging `@.claude` on pull requests so a lesson lands in CLAUDE.md, plan mode before any PR, a PostToolUse hook that runs the formatter, and verification (tests, browser) that improves results "2–3x" ([InfoQ, Jan 2026](https://www.infoq.com/news/2026/01/claude-code-creator-workflow)). The July 2025 internal report adds two habits that transfer directly to a solo project. One is the end-of-session loop, where Claude summarizes the session and suggests improvements to CLAUDE.md. The other is the "checkpoint-heavy workflow", where you commit often so that bad experiments can be rolled back ([How Anthropic teams use Claude Code](https://www-cdn.anthropic.com/58284b19e702b49db9302d5b6f135ad8871e7658.pdf)). Anthropic's Legal team gives advice that reads like a description of your plan: "Ask Claude Code to slow down and implement one step at a time" ([same](https://www-cdn.anthropic.com/58284b19e702b49db9302d5b6f135ad8871e7658.pdf)).

Other companies reached the same shape on their own. OpenAI's harness-engineering team built about 1M lines of code with "0 lines of manually-written code". It keeps AGENTS.md at **about 100 lines, explicitly "the table of contents"**: "give Codex a map, not a 1,000-page instruction manual". It names four failure modes of one big file: context is scarce, "when everything is 'important,' nothing is", the file "rots instantly", and it is hard to verify. The fix is a `docs/` "system of record" with design docs, `exec-plans/active/` and `completed/` folders, and a recurring "doc-gardening" agent that opens PRs to fix stale docs ([OpenAI, Feb 2026](https://openai.com/index/harness-engineering/)). Stripe's Minions produce **over 1,300 merged PRs a week**. Stripe gives them context "almost exclusively" from files scoped to specific subdirectories, and uses global rules "very judiciously". It keeps one rule format that is synced so Claude Code reads it too, and it caps agent work at two CI rounds before a human steps in ([Stripe, Feb 2026](https://stripe.dev/blog/minions-stripes-one-shot-end-to-end-coding-agents-part-2)). Vercel produced the strongest pro-context number on record. On Next.js 16 APIs absent from training data, the pass rate went from **53% with no docs to 100% with an 8 KB AGENTS.md index** that points to version-matched local docs. A skill the agent had to decide to load scored the same 53% as the baseline ([Vercel, Jan 2026](https://vercel.com/blog/agents-md-outperforms-skills-in-our-agent-evals)). Shopify's public contribution is a culture mandate, not a docs format: "Reflexive AI usage is now a baseline expectation" ([Shopify memo](https://www.shopify.com/careers/candidate-guide/ai-usage)). No first-party Google or Shopify post on internal agent-docs practice turned up in this research.

The file format itself has standardized. OpenAI released AGENTS.md in August 2025. On **9 December 2025** the Linux Foundation formed the Agentic AI Foundation, with AGENTS.md, Anthropic's MCP and Block's goose as founding projects ([Linux Foundation](https://www.linuxfoundation.org/press/linux-foundation-announces-the-formation-of-the-agentic-ai-foundation)). The foundation's own writing guide says to include only what the agent "cannot safely infer", to drop directory listings and anything a linter can enforce, and that "**outdated warnings are worse than none**" ([AAIF](https://aaif.io/blog/writing-an-effective-agents-md)). GitHub analysed more than 2,500 files and found that "most agent files fail because they're too vague" and that the best "grow through iteration, not upfront planning" ([GitHub Blog](https://blog.github.com/ai-and-ml/github-copilot/how-to-write-a-great-agents-md-lessons-from-over-2500-repositories/)). Since v2.1.277, Claude Code reads AGENTS.md directly when no CLAUDE.md exists. The official single-source pattern is a CLAUDE.md that begins with `@AGENTS.md` ([Memory docs](https://code.claude.com/docs/en/memory)).

None of this is new in spirit. Google moved docs out of GooWiki and into source control (g3doc) after **about 90% of wiki docs had no views or updates** in the months before the wiki was deprecated. Docs got owners, code review and "freshness" metadata, so engineers could update code and docs "in one change" ([Software Engineering at Google, ch. 10](https://abseil.io/resources/swe-book/html/ch10.html)). GitLab's handbook-first culture proposes every process change as a merge request ([GitLab Handbook](https://handbook.gitlab.com/handbook/about/handbook-usage/)). The AI-native change is that **the same Markdown in the repo now has a second reader**, and that reader pays an attention cost for every line it loads.

### Where each kind of knowledge lives, by context cost

Anthropic now documents a layered system, and choosing the right layer is the main skill ([Extend Claude Code](https://code.claude.com/docs/en/features-overview); [Skills docs](https://code.claude.com/docs/en/skills)):

| Layer | Loaded when | Context cost | Holds | Add it when |
|---|---|---|---|---|
| `CLAUDE.md` | Every session, re-read after `/compact` | Every request | Commands, how-we-work rules, gotchas, pointers | A convention is wrong twice |
| `.claude/rules/*.md` (with `paths:`) | At start, or when matching files are touched | Low to medium | Rules for one part of the codebase | One directory gets its own conventions |
| Skills (`.claude/skills/<name>/SKILL.md`) | Name and description always; body on use | Low; zero for user-only skills | Procedures, checklists, long reference | You paste the same playbook a third time |
| Subagents (`.claude/agents/`) | When delegated | Isolated | Side tasks, fresh-eyes review | A side task floods the context |
| Hooks (`settings.json`) | On events | Zero unless output | Must-happen rules (format, tests) | You want it "every time without asking" |
| Auto memory (`~/.claude/projects/.../MEMORY.md`) | First 200 lines or 25 KB at start | Low | Claude's own notes, preferences | On by default; not in the repo |
| Repo docs (`kb/`, `docs/`) | When Claude opens them | Only when read | Spec, decisions, progress, results | Always; this is the system of record |

The Claude Code team is moving more knowledge into skills, which load on demand. Skills became an open standard in December 2025 ([Agent Skills](https://www.anthropic.com/engineering/equipping-agents-for-the-real-world-with-agent-skills)). Vercel's result is the counterweight. Knowledge the agent needs on every task, but would not think to fetch, belongs in the always-on file or a pointer from it. Vercel itself says skills stay useful for workflows the user triggers ([Vercel](https://vercel.com/blog/agents-md-outperforms-skills-in-our-agent-evals)). The two positions fit together. Put facts in CLAUDE.md, and put user-triggered procedures in skills that you invoke yourself.

## The evidence says context files change behaviour, not pass rates

The most rigorous 2026 study, by Gloaguen and colleagues at ETH Zurich, tested Claude Code (Sonnet 4.5), Codex and Qwen Code on SWE-bench Lite and on 138 tasks from 12 repos that already had developer-written context files. **LLM-generated files changed success by about −0.5% and −2%, and developer-written files by about +2.4%. None of these changes is statistically significant.** Cost rose by **about 20%**. Developer-written files did beat LLM-generated ones significantly (p=0.038), and repository overviews did not help agents find the relevant files any faster. The context files did change behaviour, though. When a file mentioned `uv`, agents used it about 1.6 times per task, against under 0.01 when it did not. The authors advise "omitting LLM-generated context files for the time being" and including only non-standard requirements ([arXiv 2602.11988](https://arxiv.org/html/2602.11988v3)). Khatri's July 2026 ablation, with Claude Code on Sonnet 4.6 and Codex on GPT-5.5, likewise found no gain in correctness (Claude 53.3% with no file, 55.6% with one, p=1.00). Failures came from "implementation skill", not from missing repo facts. Still, a single "full test suite is slow" note **cut blind full-suite runs from 3.67 to 1.67** per task ([arXiv 2607.27250](https://arxiv.org/html/2607.27250v1)). Lulla et al. measured the opposite cost effect: **runtime fell 28.6%** and output tokens fell 16.6% with AGENTS.md present, with comparable completion. That study looked at associations across 124 PRs in only 10 repos ([arXiv 2601.20404](https://arxiv.org/abs/2601.20404)). McMillan ran 1,650 Claude Code sessions and found **no detectable effect of file size, position, splitting or contradictions** on adherence to a rule. The biggest effect came from inside the session: each additional generated function lowered the odds of compliance by about 5.6% ([arXiv 2605.10039](https://arxiv.org/abs/2605.10039)).

These results look like they undercut the whole practice, but they don't, for three reasons. First, every study measures one-shot bug fixes on existing repos. **None tests what twin-bike-factory actually does**: greenfield work across many sessions, where a human makes the design decisions and the docs exist to carry those decisions forward. Khatri also estimates that detecting a 10-point effect needs 120 to 200 tasks, so most of these studies are underpowered ([arXiv 2607.27250](https://arxiv.org/html/2607.27250v1)). Second, the results agree on mechanism. Agents follow explicit, non-obvious operational lines (which tool, which command, which trap), and they gain nothing from overviews that repeat the code. That is exactly Anthropic's "can't find it by reading the repo" test and the AAIF "cannot safely infer" test. Third, Vercel's 53%→100% shows when docs do change correctness: the needed facts are missing from the model's training and from the code. For you, those facts are your own decisions. No model can infer that you chose event-to-event time, or what "1.2" means for a worker's speed.

Two more conflicts need a stated position. On length, McMillan's null result for size conflicts with Anthropic's "longer files reduce adherence". McMillan measured compliance with a single easy rule. Separate work cited by HumanLayer finds that frontier models follow about 150-200 instructions with degrading consistency ([HumanLayer](https://www.humanlayer.dev/blog/writing-a-good-claude-md)). Chroma found reliability falling as input grows across 18 models, with a focused 300-token prompt beating a full 113k-token one ([Chroma](https://www.trychroma.com/research/context-rot)). Cost and dilution are enough reason to stay short, even if the adherence penalty for a single rule is unproven. On "detailed" versus "short", Anthropic's July 2025 report told teams to "write detailed Claude.md files" ([Teams PDF](https://www-cdn.anthropic.com/58284b19e702b49db9302d5b6f135ad8871e7658.pdf)), while the 2026 docs retire architecture descriptions and say to delete lines. The most coherent reading is that the advice changed as models got better at reading code. Detail is still welcome about workflows and expectations Claude cannot infer, but not about code it can read. Anthropic's March 2026 harness post shows the same trend: scaffolding built for one model generation was removed for the next, because assumptions "can quickly go stale as models improve" ([Harness design](https://www.anthropic.com/engineering/harness-design-long-running-apps)). This report follows the 2026 docs and puts the "detail" in on-demand files.

The practical consequences are clear. **Write the file by hand and keep it short.** Every line should carry a fact that changes what the agent does. Rely on **tests for correctness**, since "a good, cleanly passing test suite" is what amplifies an agent ([Simon Willison](https://simonwillison.net/2025/Sep/30/designing-agentic-loops/)). Fight the in-session drift McMillan found with **fresh sessions per step**, not louder wording. Anthropic says the same: `/clear` between tasks, and after two failed corrections start over rather than try a third ([Best practices](https://code.claude.com/docs/en/best-practices)).

## Multi-session work runs on four artifacts: spec, progress, decisions, git

Anthropic's November 2025 harness research gives the clearest blueprint for work spread over many sessions. Agents failed in two ways: they tried to one-shot the whole app, or a later session saw progress and declared the job done. The fix was a set of external artifacts. An initializer session writes `claude-progress.txt`, an `init.sh` smoke test and a first commit, plus a **JSON feature list where agents may only flip `passes: false` to `true`**. JSON was chosen because "the model is less likely to inappropriately change or overwrite JSON files compared to Markdown files". Every later session follows a fixed routine. It reads the git log and the progress file, picks the highest-priority unfinished feature, runs a smoke test, works on **"only one feature at a time"** (called "critical"), and commits with a descriptive message ([Effective harnesses](https://www.anthropic.com/engineering/effective-harnesses-for-long-running-agents)). The docs now include the spec step too: "Interview me until you could write the spec, then write it to SPEC.md". Then you start a fresh session to build from it, and later review the diff against SPEC.md with a subagent told to "skip style" ([Best practices](https://code.claude.com/docs/en/best-practices)). The context-engineering post gives the reason: find "the smallest possible set of high-signal tokens", and persist notes outside the context window, for example in a NOTES.md ([Effective context engineering](https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents)).

Experienced solo developers arrived at the same set of files independently. Harper Reed's flow is spec.md, then prompt_plan.md, then a todo.md the agent ticks off ([harper.blog](https://harper.blog/2025/02/16/my-llm-codegen-workflow-atm/)). Geoffrey Huntley's "Ralph" loop keeps specs as the source of truth, a fix_plan.md that he regenerates when it goes stale, and an AGENT.md that "should not contain status reports" ([ghuntley.com](https://ghuntley.com/ralph/)). HumanLayer's research-plan-implement method spends human review on the plan, because "a bad line of a plan could lead to hundreds of bad lines of code" ([ACE](https://github.com/humanlayer/advanced-context-engineering-for-coding-agents/blob/main/ace-fca.md)). Cline's Memory Bank is the heavy version: six files the agent "MUST read" at every task. Even Cline suggests updating them only at milestones ([Cline docs](https://docs.cline.bot/prompting/cline-memory-bank)). Across all of these, the shared core is **stable intent (spec) + volatile state (progress) + durable rationale (decisions) + git history**, with files sorted by how often they change.

Spec-driven development toolchains package this idea, and they are oversized for a project like yours. GitHub Spec Kit (constitution, specify, plan, tasks, implement) and AWS Kiro (requirements.md, design.md, tasks.md) are both rated "Assess" by Thoughtworks ([Thoughtworks Radar](https://www.thoughtworks.com/radar/techniques/spec-driven-development)). Birgitta Böckeler tested them by hand. Kiro turned a small bug into **4 user stories with 16 acceptance criteria**, "like using a sledgehammer to crack a nut". Spec Kit produced "a LOT of markdown files" she would rather not review, and agents still ignored parts of the spec ([Böckeler](https://www.martinfowler.com/articles/exploring-gen-ai/sdd-3-tools.html)). Kiro's Quick Spec mode and OpenAI's "ephemeral lightweight plans" for small changes show that even the proponents take a lighter path for well-understood work ([Kiro](https://kiro.dev/docs/specs/); [OpenAI](https://openai.com/index/harness-engineering/)). Your `kb/01-objective-and-plan.md` already works as a spec at the right size. Each step has a goal, a decision to make and a "done when" line.

### Decision records have become agent infrastructure

Architecture decision records (ADRs) are the classic practice that gained the most from agents. Nygard's 2011 format is a title, context, decision, status and consequences, "one or two pages" at most, numbered and kept in the repo ([Nygard](https://www.cognitect.com/blog/2011/11/15/documenting-architecture-decisions)). MADR 4 requires only three parts: context and problem statement, considered options, decision outcome ([MADR](https://adr.github.io/madr/)). Google calls "alternatives considered" one of the most important sections of a design doc ([Ubl](https://www.industrialempathy.com/posts/design-docs-at-google/)). Fowler's 2026 update adds a confidence level and the triggers that should prompt re-evaluation, and holds that accepted ADRs are superseded, never edited ([Fowler](https://martinfowler.com/bliki/ArchitectureDecisionRecord.html)). Agents add a new reason to keep them. In Andrew Connell's words, the "Rejected Alternatives" row is what "stops an agent from suggesting the thing I already turned down". He also writes an explicit rule that "an ADR proposal I haven't answered is still open, not declined" ([Connell](https://www.andrewconnell.com/articles/architecture-decision-records-ai-agents/)). Duncan Davidson makes accepted ADRs binding. If a task conflicts with one, the agent must stop and discuss rather than build around it. He also warns that agents allowed to edit ADRs "tend to bloat them with deliberation" ([O'Reilly Radar](https://oreilly.com/radar/coding-agents-love-decision-records/)). The common wiring is a one-line rule in CLAUDE.md and the reasoning in the record ([Nimbalyst](https://nimbalyst.com/blog/architecture-decision-records-written-by-your-coding-agent/)).

The case against ADRs for solo work deserves a fair hearing. One critic argues they "optimize for auditability at the expense of usability", and that `git log -p` with good commit messages tells you more ([dev.to](https://dev.to/gregsmethells/your-decision-log-is-an-archaeological-site-41bk)). Michel Faure wrote **74 ADRs in 70 days** as a solo developer. He estimates they saved about 5 hours of lookups, but he treats more than 2 ADRs per session as a sign of "documenting instead of shipping" ([Faure](https://dev.to/michelfaure/what-74-adrs-in-70-days-actually-buy-a-solo-dev-no-hire-no-clients-just-the-file-13nn)). For twin-bike-factory the critique does not apply, because **the decision is the point of each step**. Your method is that Claude proposes 2-3 options and you choose, and the decision log is the only artifact that preserves that reasoning. It serves both your readers. Claude reads it to respect what you chose, and a recruiter reads it to see how you think. Your 15 open questions plus about 10 step decisions give roughly one decision per session, well under Faure's warning ratio.

### Experiments, anti-rot and the rest of the toolbox

For the genetic-algorithm part, the converging practice is a **results table appended by code, one row per run**, holding the commit, config, seed and metrics, with numbers never typed in by hand ([Martin Thoma](https://martin-thoma.com/ml-reproducibility/)). Each iteration changes exactly one thing and ends in a keep, revert or dead-end decision ([repro-logbook-kit](https://github.com/Mandark-droid/repro-logbook-kit)). Karpathy's autoresearch reportedly pairs a human-edited `program.md` with an agent-appended `results.tsv` (status keep/discard/crash), though those details come from secondary summaries ([DeepWiki](https://deepwiki.com/karpathy/autoresearch/6.1-results.tsv-structure)). At the end, a model-card-style section on "intended uses and limitations" fits the README's honest-limitations section ([Hugging Face](https://huggingface.co/docs/hub/model-cards)).

Doc rot is fought with location and habit more than tooling. Keep docs in the repo, change them in the same commit as the code, keep one canonical home per fact, and supersede old decisions rather than rewriting them ([SWE at Google](https://abseil.io/resources/swe-book/html/ch10.html)). OpenAI's linters and doc-gardening agents are the industrial version ([OpenAI](https://openai.com/index/harness-engineering/)). The solo version is an end-of-step check plus Claude Code's `/doctor prompt-audit`, which flags instructions written for older models, references to missing files, and contradictions ([Memory docs](https://code.claude.com/docs/en/memory)). Diátaxis (tutorials, how-to guides, reference, explanation) is a good lens for the human-facing README and docs at Step 9. Its own guidance says it "certainly does not mean that you should create empty structures" ([Diátaxis](https://diataxis.fr/how-to-use-diataxis/)). llms.txt is a website index for LLMs, not a repo convention. **Only 0.1% of AI-crawler requests touched it** in one 90-day study ([OtterlyAI](https://otterly.ai/blog/the-llms-txt-experiment/)). Its one useful in-repo form is OpenAI's: vendoring a library's `*-llms.txt` into `docs/references/` when the agent keeps getting that library's API wrong ([OpenAI](https://openai.com/index/harness-engineering/)).

## How the research maps onto twin-bike-factory

Your existing `kb/` is already a good start. `01-objective-and-plan.md` is the spec. It is stable, readable by a human, and has "done when" criteria for each step. `02-factory-data.json` is structured data in the format agents are least likely to corrupt ([Effective harnesses](https://www.anthropic.com/engineering/effective-harnesses-for-long-running-agents)). `03-open-questions.md` is a ready-made queue of decisions: each question tagged by step is the "Context" section of a future decision record. What is missing is the always-on map (CLAUDE.md), the volatile state (progress), the durable rationale (decisions) and, from Step 5, the results table.

Two parts of your plan should change. The plan says "Keep decisions in CLAUDE.md: one line per choice, what and why", and the Step 0 prompt asks Claude to put "the objective" into CLAUDE.md. Both work against the evidence. The objective is already in `kb/01`, and copying it creates a second source of truth that will drift. About 25 decision lines in CLAUDE.md would cost attention on every task, and they would lose the rejected alternatives, which are what stop Claude from re-proposing options you turned down. The recommended version keeps decisions in `kb/04-decisions.md` and has CLAUDE.md point to it. Only a decision that changes how code must be written, such as the duration formula once you confirm it, earns a one-line rule in CLAUDE.md, with its D-number. You should also **not let Claude generate CLAUDE.md with `/init`** at Step 0. Developer-written files beat generated ones in the only significant comparison ([arXiv 2602.11988](https://arxiv.org/html/2602.11988v3)). The draft below is meant to be edited by you, not regenerated.

Wherever sources conflict, this report takes a side, as the table shows:

| Conflict | Positions | Choice for this project and why |
|---|---|---|
| Do context files help? | ETH and Khatri: no significant gain, about +20% cost. Lulla: −28.6% runtime. Vercel: 53→100% | Keep one short, hand-written file of non-inferable facts. Your decisions are exactly the kind of fact no model can infer, which is the case where Vercel saw docs matter |
| Detailed (Anthropic 2025) vs short (Anthropic 2026) | Teams PDF "write detailed"; 2026 docs "mostly removing lines" | Short. Detail lives in `kb/` files that load on demand |
| Does file length hurt adherence? | McMillan: no detectable effect; Anthropic: it reduces adherence | Under 60 lines anyway. The cost and dilution arguments hold whichever side is right |
| Decisions in CLAUDE.md vs a log | Your plan: CLAUDE.md. Connell, Davidson, Nimbalyst: rule in CLAUDE.md, reasoning in the record | A decision log. CLAUDE.md gets at most one rule line per binding decision |
| ADRs for solo work | Critic: git log is enough. Faure and Connell: worth it if kept small | Worth it here, because the decision is the deliverable of each step. Aim for about 1 per step |
| Supersede vs keep only current text | Nygard, Fowler, AWS: immutable, supersede. Davidson, Connell: keep only current text, git holds history | Supersede with a one-line status change. At about 25 entries the history stays tiny and is part of the portfolio story |
| Markdown vs JSON for the step board | Anthropic: JSON resists rewrites. Practitioners: Markdown todo lists | Markdown table to start. Switch to `kb/steps.json` only if Claude marks steps done early or rewrites the board |
| AGENTS.md vs CLAUDE.md | Cross-vendor standard vs Claude-native | CLAUDE.md, since you use only Claude Code. Rename to AGENTS.md plus `@AGENTS.md` the day you add a second tool |
| Always-loaded skills vs index (Vercel) | Vercel: skills the agent must choose to load scored no better than no docs. Anthropic: put procedures in skills | Facts and pointers go in CLAUDE.md. The end-of-step ritual becomes a skill only you invoke, so the agent never has to decide to load it |
| Auto memory vs committed KB | Auto memory is on by default but lives in `~/.claude`, outside git | Leave it on for personal preferences. Every project decision goes in `kb/` so it is versioned and visible |

## A ready-to-apply system for twin-bike-factory

### File tree (target state; files marked `later` appear when their step or trigger arrives)

```text
twin-bike-factory/
├── CLAUDE.md                     # always loaded, ~50 lines: how we work, map, commands, gotchas
├── CLAUDE.local.md               # optional, gitignored: personal prefs (explanation language, verbosity)
├── README.md                     # human/recruiter landing page: title at Step 0, full at Step 9
├── kb/
│   ├── 01-objective-and-plan.md  # SPEC (exists). Stable; edit only by your own decision
│   ├── 02-factory-data.json      # factory numbers (exists). Becomes or feeds the code config at Step 1
│   ├── 03-open-questions.md      # queue of undecided questions (exists). Decided ones point to D-numbers
│   ├── 04-decisions.md           # NEW: decision log, D-001… (binding once accepted)
│   └── 05-progress.md            # NEW: "Now" line + 10-step status board + newest-first step log
├── src/…, tests/…                # code (shape decided at Steps 0-1)
├── results/
│   └── runs.tsv                  # later (Step 5): one row per run, appended by code, committed
└── .claude/                      # later, only on triggers
    ├── settings.json             # later: Stop hook (pytest), PostToolUse formatter
    ├── skills/end-step/SKILL.md  # later: end-of-step ritual as a user-invoked skill
    └── agents/reviewer.md        # later: read-only reviewer against kb/01 ("skip style")
```

### What each file holds and when it changes

| File | Holds | Written by | Updated when |
|---|---|---|---|
| `CLAUDE.md` | How we work, where things are, commands, code rules, gotchas | You (Claude may propose edits) | Step 0. Then only when a command changes, a binding decision lands, or Claude repeats a mistake twice |
| `kb/01-objective-and-plan.md` | Objective, factory, 10 steps, "done when" | You | Rarely. Only when you change scope, never silently by Claude |
| `kb/02-factory-data.json` | Canonical factory numbers until Step 1 picks a storage format | You or Claude on your instruction | At Step 1 (the storage decision says where the canonical copy lives) |
| `kb/03-open-questions.md` | Undecided questions, tagged by step | Both | When a question is decided (append `→ Decided: D-00N`) or a new one appears |
| `kb/04-decisions.md` | Numbered decision entries: options, choice, rejected options, consequences | Claude drafts, you confirm | Every time you choose between options, usually once per step |
| `kb/05-progress.md` | "Now" line, status board, log entry per step | Claude drafts at end of step, you review | End of every step (and when a step is split over sessions) |
| `results/runs.tsv` | One row per GA or baseline run | Code only, never typed by hand | Each experiment run from Step 5 |
| `README.md` | Pitch, demo GIF and link, results table, how it works, key decisions, limitations | Claude drafts, you edit | Title at Step 0; full rewrite at Step 9 |

### Draft CLAUDE.md (49 lines, written as you would write it)

```markdown
# twin-bike-factory

Digital twin of a tiny bike factory (4 machines, 3 workers, 8 orders/day). A genetic
algorithm learns 3 dispatch weights; we compare it honestly with simple rules and show
it in a demo. Portfolio project built in 10 steps. The spec is kb/01-objective-and-plan.md.

## How we work
- I make every architecture decision. For each step's decision, propose 2-3 options
  with pros/cons and your recommendation, then stop and wait for my choice.
- One step per session. The current step is the "Now" line in kb/05-progress.md.
  Don't start the next step or add features from later steps.
- Plan first. Write code only after I say "go".
- When I choose, draft the entry in kb/04-decisions.md (template at the top of that
  file) and mark the question in kb/03-open-questions.md as `→ Decided: D-00N`.
- A proposal I haven't answered is still open, not declined.
- Accepted decisions are binding. If a task conflicts with one, stop and tell me
  instead of working around it. Never edit an accepted entry; propose a new one.
- Don't edit kb/01 unless I ask.
- Keep each change small enough for me to read line by line.

## Where things are
- kb/01-objective-and-plan.md: objective, factory, the 10 steps and "done when".
  Read the current step's section before proposing anything.
- kb/02-factory-data.json: factory numbers (machines, durations, worker speeds).
- kb/03-open-questions.md: open questions tagged by step. Check those for this step.
- kb/04-decisions.md: decisions so far. Read before changing structure.
- kb/05-progress.md: status board and step log. Read at the start of a session.
- results/runs.tsv: experiment results, appended by code only (from Step 5).

## Commands
<!-- Filled in after Step 0/1. Only list commands that actually work. Example:
- Setup: `uv sync`
- Tests: `uv run pytest -q`   one file: `uv run pytest tests/test_sim.py -q`
- Lint/format: `uv run ruff check . && uv run ruff format .`
- Demo: `uv run streamlit run app.py`
-->
Run the tests before saying a step is done, and show me the result line.

## Code rules
- Same input and same seed give the same result. No unseeded randomness.
- Factory numbers come from the data file, never hard-coded in logic.
<!-- Add one line per binding decision once accepted, e.g.
- Durations = base_minutes / worker_speed (D-00N). -->

## Gotchas
<!-- Add a line only when Claude makes the same mistake twice. -->

## Git
Don't commit unless I ask. At the end of a step I commit as `Step N: <what>`.
```

The HTML comments are deliberate. Claude Code strips them before loading the file, so the placeholders cost no tokens until you uncomment them ([Memory docs](https://code.claude.com/docs/en/memory)). Commands stay commented out because Python versus TypeScript and the tooling are Step 0 decisions (your open question 15). The instructions use plain wording on purpose, with no caps or "IMPORTANT", following the current guidance ([Best practices](https://code.claude.com/docs/en/best-practices)). Personal preferences, such as which language Claude explains in, go in a gitignored `CLAUDE.local.md`.

### Template: `kb/04-decisions.md`

```markdown
# Decisions

Accepted entries are binding. Never rewrite one: add a new entry and set the old one's
status to "superseded by D-00N". Small decisions may use the one-line form.

<!-- Template (copy below this line)
## D-00N · <short title>
Status: proposed | accepted | superseded by D-00M · Step N · YYYY-MM-DD · Decided by: Leo · Resolves: Q#
Context: 1-3 sentences: the problem and the forces in tension.
Options: A) … (+ / −)  B) … (+ / −)  C) … (+ / −)
Decision: <option>, because <main reason>.
Rejected: <option> because …; <option> because …
Consequences: + … / − … · Confidence: high|medium|low · Revisit if: <trigger>
One-line form: In the context of <X>, facing <Y>, we chose <A> over <B>, to get <benefit>, accepting <cost>.
-->
```

This combines the MADR core (context, options, outcome) with Connell's rejected alternatives, Fowler's confidence and re-evaluation trigger, and Zimmermann's Y-statement for small choices ([MADR](https://adr.github.io/madr/); [Connell](https://www.andrewconnell.com/articles/architecture-decision-records-ai-agents/); [Fowler](https://martinfowler.com/bliki/ArchitectureDecisionRecord.html); [Y-statements](https://medium.com/olzzio/y-statements-10eb07b5a177)). Keep each entry under about 12 lines. If the file grows past about 300 lines or 25 entries, split it into `kb/decisions/NNNN-title.md` files with a one-line-per-entry index.

### Template: `kb/05-progress.md`

```markdown
# Progress

Now: Step 1 · Describe the factory as data · waiting for Leo's choice on storage

| Step | Title | Status | Decisions | Tag |
|---|---|---|---|---|
| 0 | Set up the project | done | D-001 | step-0 |
| 1 | Factory as data | in progress | – | – |
| 2 | Simulate one day | todo | | |
| … | … | … | | |
| 9 | README and publish | todo | | |

## Log (newest first)

### Step 0 · YYYY-MM-DD
Done: <what now exists, 1-3 lines>
Check: `<command>` → <real result line, e.g. "5 passed">
Decisions: D-001 (Q15 language)
Open / next: <what the next session starts with; new questions added to kb/03>
Learned: <one thing that surprised me>
```

Status is `todo`, `in progress` or `done`, and a step is `done` only when its "done when" line in `kb/01` is met and the check output is pasted in. This is the harness rule (never declare victory without verification) at your scale ([Effective harnesses](https://www.anthropic.com/engineering/effective-harnesses-for-long-running-agents)). The "Learned" lines double as raw material for the README and portfolio narrative.

### Template: `results/runs.tsv` (from Step 5; header plus one row per run, appended by code)

```text
date	commit	run_id	policy	seed	train_days	test_days	population	elite	generations	mutation	scenario	train_score	test_score_mean	test_score_std	on_time_rate	wall_s	status	note
2026-12-28	a1b2c3d	r001	oldest_first	42	10	10	-	-	-	-	base	…	…	…	…	…	baseline	first row = baseline
```

Use `policy` values such as `ga`, `oldest_first` and `closest_deadline_first`, `scenario` values `base`, `machine_breaks`, `worker_sick` and `rush_order`, and `status` values `baseline`, `keep`, `discard` and `crash`. Change one thing per run, and record why in `note`. The Step 6 results table and the Step 8 Streamlit charts can read this file directly, so it becomes living documentation at no extra cost. Reporting the mean and spread over several seeds, rather than one lucky run, is standard practice for evolutionary methods. That point is my own judgment; none of the research notes source it.

### The per-step session ritual

| Moment | What happens | Why |
|---|---|---|
| Start | New session (`/clear` or a fresh `claude`; `/rename step-3` if it may span days). Prompt: "We're on Step N. Read kb/05-progress.md, the Step N section of kb/01, the kb/03 questions tagged Step N, and kb/04. Then propose 2-3 options for this step's decision. No code." Use plan mode. | Fresh context per step fights in-session drift. This mirrors the harness startup routine ([Best practices](https://code.claude.com/docs/en/best-practices); [Effective harnesses](https://www.anthropic.com/engineering/effective-harnesses-for-long-running-agents)) |
| Decide | You choose. Claude drafts the D-entry and marks the question decided in `kb/03`. You read and correct the entry. | The decision is the deliverable, and its rejected options protect it later |
| Build | Claude implements only that piece. You say "go" after the plan. Ask "explain this file line by line" as needed. Two failed corrections means start over with a better prompt. | One feature at a time ([Effective harnesses](https://www.anthropic.com/engineering/effective-harnesses-for-long-running-agents)) |
| Verify | Claude runs the check and pastes the result. You confirm the step's "done when". | Verification is the highest-value practice ([InfoQ](https://www.infoq.com/news/2026/01/claude-code-creator-workflow)) |
| Close | Prompt (later, the `/end-step` skill): "Update kb/05-progress.md (board, Now line, log entry). List any decision I made that has no D-entry. Propose CLAUDE.md edits only for mistakes that happened twice. Show me the diff." You review, then `git commit -m "Step N: …"` and `git tag step-N`. | Anthropic's end-of-session loop plus a checkpoint commit ([Teams PDF](https://www-cdn.anthropic.com/58284b19e702b49db9302d5b6f135ad8871e7658.pdf)) |
| Every ~3 steps | Run `/doctor prompt-audit` and `/context all`. Delete stale CLAUDE.md lines. Check that `/memory` holds nothing that belongs in `kb/`. | Docs rot, and "outdated warnings are worse than none" ([AAIF](https://aaif.io/blog/writing-an-effective-agents-md)) |

### Optional extras, added only when their trigger appears

Anthropic's guidance is to build the setup over time, from things that actually go wrong, not ahead of time ([Extend Claude Code](https://code.claude.com/docs/en/features-overview)). Each extra below has a concrete trigger.

| Extra | Trigger | Shape |
|---|---|---|
| `/end-step` skill | You paste the Close prompt a third time (around Step 2) | `.claude/skills/end-step/SKILL.md` with `disable-model-invocation: true` (only you can run it, and it costs no context until invoked). The body is the Close prompt, plus dynamic context such as `` !`git status --short` `` and `` !`git log --oneline -5` `` ([Skills docs](https://code.claude.com/docs/en/skills)) |
| Stop hook running tests | Tests exist (Step 3) and Claude ends a turn with failing tests, or claims "done" without running them | In `.claude/settings.json`: `{"hooks":{"Stop":[{"hooks":[{"type":"command","command":"uv run pytest -q 1>&2 \|\| exit 2"}]}]}}`. Exit code 2 sends Claude back to work. Check the setup with `/hooks` ([Best practices](https://code.claude.com/docs/en/best-practices)) |
| PostToolUse formatter | You've chosen a formatter and formatting drift shows up in diffs | Matcher `Edit\|Write`, command `uv run ruff format .`. Keep the set of enforced hooks small: if a hook only encodes a preference, delete it ([Best practices](https://code.claude.com/docs/en/best-practices)) |
| Reviewer subagent | Steps 5-6, where a subtle bug (train/test leakage, unseeded randomness, fitness noise) would make the results dishonest | `.claude/agents/reviewer.md` with `tools: Read, Grep, Glob`: "review the diff against kb/01 and kb/04; report correctness gaps; skip style" ([Best practices](https://code.claude.com/docs/en/best-practices)) |
| GitHub Actions running pytest | First push to GitHub, or Step 9 at the latest | A single workflow running the test command. It is a visible professional signal for recruiters ([Underdog.io](https://underdog.io/blog/what-hiring-managers-look-for-on-github)) |
| `kb/steps.json` with `passes` | Claude marks a step done early or rewrites the board | Swap the Markdown board for JSON and allow only the `passes` field to change ([Effective harnesses](https://www.anthropic.com/engineering/effective-harnesses-for-long-running-agents)) |
| `.claude/rules/demo.md` with `paths:` | The Streamlit app gets conventions that don't apply to the simulation (Step 8) | A rule that loads only when matching files are touched ([Memory docs](https://code.claude.com/docs/en/memory)) |
| `kb/references/<lib>-llms.txt` | Claude keeps getting a fast-moving library API wrong (for example a new Streamlit feature) | A vendored doc file plus one pointer line in CLAUDE.md ([OpenAI](https://openai.com/index/harness-engineering/); [Vercel](https://vercel.com/blog/agents-md-outperforms-skills-in-our-agent-evals)) |
| AGENTS.md | You start using a second agent tool | Rename CLAUDE.md to AGENTS.md, and make CLAUDE.md the single line `@AGENTS.md` ([Memory docs](https://code.claude.com/docs/en/memory)) |
| `docs/how-it-works.md` and a short "optimizer card" | Step 9 | Explanation for humans (Diátaxis "explanation"), plus purpose, twin assumptions, parameters, evaluation, limitations ([Hugging Face](https://huggingface.co/docs/hub/model-cards)) |

**Skip entirely**, because their own authors scope them to larger teams: Spec Kit or Kiro flows, a Cline-style memory bank that is always fully read, a planner/generator/evaluator harness, Vale, docs-site generators, ADR tooling such as log4brains, MLflow or W&B, doc-gardening bots, and nested AGENTS.md files.

## Conclusion

The main shift in 2025-2026 is that a knowledge base is no longer judged by how much it holds. What matters is which facts it puts in front of the agent at the moment of decision, and at what attention cost. That changes where the effort should go. A documentation-heavy project earns little from description, because the code describes itself and the studies show overviews add cost without gains. It earns a lot from three things no model can reconstruct: what you decided, what you rejected, and where the work stands. For twin-bike-factory that combination is also the portfolio. Ten tagged commits, ten progress entries, about two dozen short decision records and a results table written by code together give a reviewer a verifiable story of a person directing an AI rather than being directed by it.

Treat the system itself as provisional. Anthropic has already retired its own 2025 advice once, and removed harness scaffolding as each model generation made it unnecessary. The studies are small and test a different kind of work than yours. The most durable habit is the end-of-step review. When a line in CLAUDE.md or a ritual step stops changing what Claude does, delete it, and when a mistake happens twice, write it down.
