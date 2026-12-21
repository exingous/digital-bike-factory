# Classic (human-oriented) documentation and KB practices of big engineering teams, and their 2025-2026 adaptation for AI agents

Scope: Google design docs and docs-as-code, ADRs (Nygard, MADR 4, AWS, UK GDS, Fowler), RFC/RFD processes (Rust, Oxide, HashiCorp), GitLab handbook-first, Stripe writing culture, Diátaxis, docs linting (Vale), ADR tooling, agent-era ADR use, and experiment logs and model cards for ML/optimization projects. End use: a tiny solo student Python project (digital-twin bike factory, genetic algorithm, Streamlit demo) built with Claude Code.
Research date: 2026-12-20. Dates are given for each source where the page shows one.

---

## Q1. What are the minimal useful templates (design doc, ADR, RFC), and which sections matter most?

### Takeaway
All the major templates share a core of **context/problem, the decision or design, alternatives considered or rejected (with why), and consequences or trade-offs**. Practitioners repeatedly name the "alternatives / rejected options" section as the most valuable one. ADRs should be 1-2 pages (Nygard 2011, Fowler 2026), and a "mini design doc" of 1-3 pages is acceptable for small work (Ubl 2020). Heavier RFC templates (Rust, with 9 sections) are built for large multi-stakeholder communities.

### Cited Findings

**Google design docs (Malte Ubl, "Design Docs at Google", 6 Jul 2020)**
- Design docs are informal documents written before coding. They record the high-level implementation strategy and key decisions "with emphasis on trade-offs". Their purposes: catch design issues early, reach consensus, cover cross-cutting concerns, scale senior engineers' knowledge, and form organizational memory. — [Ubl, industrialempathy.com](https://www.industrialempathy.com/posts/design-docs-at-google/)
- "Rule #1 is: Write them in whatever form makes the most sense for the particular project." — [Ubl](https://www.industrialempathy.com/posts/design-docs-at-google/)
- Typical sections:
  - **Context and scope**: objective background, not a requirements doc.
  - **Goals and non-goals**: non-goals are things that could reasonably be goals but are explicitly excluded.
  - **The actual design**: overview first, then details. It is "the place to write down the trade-offs". It can include a system-context diagram, API sketches and a data-storage overview, but rarely code.
  - **Alternatives considered**: called "one of the most important" sections.
  - **Cross-cutting concerns**: security, privacy, observability.
  — [Ubl](https://www.industrialempathy.com/posts/design-docs-at-google/)
- Length: about 10-20 pages for large projects. A **1-3 page "mini design doc"** is fine for smaller or incremental work. — [Ubl](https://www.industrialempathy.com/posts/design-docs-at-google/)
- When NOT to write one: when the solution is not ambiguous, when the doc would just be an "implementation manual" with no trade-offs, or during rapid prototyping. Heuristic: write one if you answer yes to 3 or more of these: unsure of the design, would benefit from senior input, ambiguous or contentious, team tends to overlook cross-cutting concerns, need insight into legacy systems. — [Ubl](https://www.industrialempathy.com/posts/design-docs-at-google/)

**ADR: Michael Nygard original (15 Nov 2011)**
- Five sections:
  - **Title**: a short noun phrase.
  - **Context**: the forces at play, "probably in tension".
  - **Decision**: active voice, "We will…".
  - **Status**: proposed, accepted, deprecated or superseded.
  - **Consequences**: positive, negative and neutral.
  — [Nygard, Cognitect](https://www.cognitect.com/blog/2011/11/15/documenting-architecture-decisions)
- "The whole document should be one or two pages long." Records are numbered sequentially ("Numbers will not be reused") and stored in the repo at `doc/arch/adr-NNN.md`. — [Nygard](https://www.cognitect.com/blog/2011/11/15/documenting-architecture-decisions)

**MADR 4.0.0 (released 2024-09-17)**
- Full template headings:
  - Context and Problem Statement
  - Decision Drivers
  - Considered Options
  - Decision Outcome, with the subsections Consequences and Confirmation
  - Pros and Cons of the Options
  - More Information
  — [adr.github.io/madr](https://adr.github.io/madr/)
- Optional: Decision Drivers, Consequences, Confirmation, Pros and Cons, More Information. Not marked optional (effectively required): **Context and Problem Statement, Considered Options, Decision Outcome**. Front matter (`status`, `date`, `decision-makers`, `consulted`, `informed`) is optional. "Bare" and "minimal" variants exist. — [adr.github.io/madr](https://adr.github.io/madr/)
- Convention: the folder is `docs/decisions` and files are named `NNNN-title-with-dashes.md`. markdownlint can be run on ADRs using the provided config. — [adr.github.io/madr](https://adr.github.io/madr/)

**ADR: AWS Prescriptive Guidance**
- "At a minimum, each ADR should define the context of the decision, the decision itself, and the consequences." Its strength is that it "focuses on the reason for the decision rather than how the team implemented it". — [AWS ADR process](https://docs.aws.amazon.com/prescriptive-guidance/latest/architectural-decision-records/adr-process.html)
- Write ADRs for structure, non-functional requirements, dependencies, interfaces and construction techniques (libraries, frameworks, tools). This list cites Richards & Ford 2020. — [AWS](https://docs.aws.amazon.com/prescriptive-guidance/latest/architectural-decision-records/adr-process.html)

**ADR: Martin Fowler bliki (24 Mar 2026)**
- "Documents should be short, just a couple of pages", ideally a single page with links out. Uses an **inverted pyramid**: "put the most important material at the start." Includes the trade-offs, serious alternatives with pros and cons, an explicit consequences section, a **confidence level**, and the product changes that should trigger re-evaluation. — [Fowler](https://martinfowler.com/bliki/ArchitectureDecisionRecord.html)
- Stored in `doc/adr`, one file each, numbered monotonically (e.g. `0001-HTMX-for-active-web-pages`). — [Fowler](https://martinfowler.com/bliki/ArchitectureDecisionRecord.html)

**ADR: UK Government (GDS) ADR framework (published 4 Nov 2025, blog 8 Dec 2025)**
- Has two parts: guidance on when and how to use ADRs, and a standard template ("ADR-000: Subject of Decision", Word format). The header records authors and the dates the decision was proposed, discussed and ratified. Core sections: context, decision, consequences. It is mandated only for cross-government decisions, which go to the Technical Design Council. — [gov.uk ADR framework](https://www.gov.uk/government/publications/architectural-decision-record-framework); [GDS technology blog, 8 Dec 2025](https://technology.blog.gov.uk/2025/12/08/the-architecture-decision-record-adr-framework-making-better-technology-decisions-across-the-public-sector/); [GDS Way: architecture decisions](https://gds-way.digital.cabinet-office.gov.uk/standards/architecture-decisions.html)
- GOV.UK repos follow the convention of starting with `0001-record-architecture-decisions.md`. — [GOV.UK developer docs](https://docs.publishing.service.gov.uk/repos/govuk-infrastructure/architecture/decisions/0001-record-architecture-decisions.html)

**Y-statements (Olaf Zimmermann, SATURN 2012)**
- A single-sentence ADR: "In the context of <use case/component>, facing <concern>, we decided for <option> and neglected <other options>, to achieve <benefits>, accepting that <drawbacks>." It has six parts that "form one (rather long) sentence", and it drew on Fairbanks' Architecture Haikus. — [Zimmermann, Medium "Y-statements"](https://medium.com/olzzio/y-statements-10eb07b5a177); [Design Practice Repository Y-form template](https://socadk.github.io/design-practice-repository/artifact-templates/DPR-ArchitecturalDecisionRecordYForm); [ozimmer.ch, 27 Apr 2020](https://ozimmer.ch/practices/2020/04/27/ArchitectureDecisionMaking.html)

**RFC: Rust RFC template** (current master)
- Nine sections: Summary, Motivation, Guide-level explanation, Reference-level explanation, Drawbacks, Rationale and alternatives, Prior art, Unresolved questions, Future possibilities. — [rust-lang/rfcs 0000-template.md](https://raw.githubusercontent.com/rust-lang/rfcs/master/0000-template.md)

**RFC: HashiCorp RFC template** (example dated Jan 2019)
- Header fields: Created, Status, Owner, Contributors, Approvers. Sections: **Summary** (1-2 paragraphs), **Background**, **Proposal**, and **Abandoned Ideas** (optional), followed by freeform sections such as Implementation and UX. — [HashiCorp RFC template](https://www.hashicorp.com/en/how-hashicorp-works/articles/rfc-template)
- The Background test: "If you can't show a random engineer the background section and have them acquire nearly full context" then the section is not done. Prior RFCs should be linked, not repeated. — [HashiCorp](https://www.hashicorp.com/en/how-hashicorp-works/articles/rfc-template)
- "Abandoned ideas are a way to recognize that path and explain the pitfalls and why they were abandoned." Use an RFC "if a change will affect many stakeholders". The PRD is the separate problem/requirements doc. — [HashiCorp](https://www.hashicorp.com/en/how-hashicorp-works/articles/rfc-template)

**RFD: Oxide (RFD 1)**
- Use an RFD for processes, architectural or design decisions, API/CLI changes, internal tools, and test designs. For technical decisions, document the viable options, the reasoning and data, and the final determination. — [Oxide RFD 1](https://rfd.shared.oxide.computer/rfd/0001)
- Metadata: `authors`, `state`, `discussion` (PR link), `labels`. States: prediscussion, ideation, discussion, published, committed, abandoned. — [Oxide RFD 1](https://rfd.shared.oxide.computer/rfd/0001)
- Encourages notes that are "timely rather than polished". The prediscussion state works like an engineer's notebook. — [Oxide RFD 1](https://rfd.shared.oxide.computer/rfd/0001)

**Agent-era ADR template (Andrew Connell, page "Updated October 30, 2026")**
- Front matter: number, title, status, date. Sections:
  - Context: Problem, Current State, Goals, Constraints, Options Considered.
  - Decision table: Chosen Solution, Rationale, Rejected Alternatives.
  - Consequences.
- The **Rejected Alternatives** row is the one that "stops an agent from suggesting the thing I already turned down." — [Connell](https://www.andrewconnell.com/articles/architecture-decision-records-ai-agents/)
- Nimbalyst (14 Oct 2026) extends Nygard with "decided by", rejected options, affected pages, and a source. — [Nimbalyst](https://nimbalyst.com/blog/architecture-decision-records-written-by-your-coding-agent/)

**Doc-type separation (Google SWE book, ch. 10)**
- Types: reference (including code comments), design docs, tutorials, conceptual docs, landing pages. "Each should serve a single purpose and not mix types." The opening paragraphs should answer WHO, WHAT, WHEN, WHERE and WHY. — [Software Engineering at Google, ch. 10](https://abseil.io/resources/swe-book/html/ch10.html)
- **Diátaxis** splits docs into four modes: tutorials (learning-oriented), how-to guides (goal-oriented), reference (information-oriented) and explanation (understanding-oriented). Two axes: action vs. cognition, and acquisition vs. application of skill. The homepage features testimonials from Vonage, Gatsby and Cloudflare developer docs, and claims "hundreds of documentation projects" use it. — [diataxis.fr](https://diataxis.fr/)

### Inferences
- The minimal cross-template core is: **Context/Problem → Options considered → Decision (+ rationale) → Consequences (+ rejected alternatives)**. Status and date go in front matter. Everything else is optional for a solo project.
- For the twin-bike-factory: a MADR "minimal" or Nygard ADR (under 1 page) for durable choices (e.g. "SimPy vs custom discrete-event sim", "GA encoding of production schedule", "Streamlit for the demo"). A single-sentence Y-statement fits small decisions. A 1-3 page mini design doc fits the digital-twin model and the GA design, since those involve real trade-offs. Full RFC templates (Rust, 9 sections) are overkill.
- Rust's split between "guide-level" and "reference-level" explanation, and Diátaxis's split between explanation and reference, both suggest keeping "how the GA works (concepts)" separate from "parameter reference".

### Gaps
- I did not fetch Uber's or Stripe's RFC/design-doc templates. Uber's RFC process (often cited from Gergely Orosz's blog) was not verified.
- I did not verify Spotify's or GitHub's internal ADR practices. Only the AWS, GDS and Fowler sources were fetched.
- I did not verify the exact sections of the MADR "minimal" template from the template files.
- The fetched diataxis.fr pages do not name its creator (widely known to be Daniele Procida) or list Canonical, Django or Python as adopters. Those adoptions are unverified here.

---

## Q2. How do these teams fight doc rot (owners, review dates, docs in the same PR as code, CI checks)?

### Takeaway
The proven mechanisms are: docs live **in the repo next to the code** and change **in the same commit or PR**; every doc has an **owner**; **freshness metadata** (owner plus last-reviewed date) drives reminders; docs go through **code review**; there is **one canonical doc** per topic, with duplicates deprecated; decision records are **immutable and superseded** rather than edited; and **lint/CI** (markdownlint, Vale) checks the prose. Google's GooWiki failure is the canonical cautionary tale.

### Cited Findings
- **Google: docs treated as code.** Docs should have owners, live in source control, go through code review, and have issues tracked like bugs. **g3doc** keeps Markdown next to the source "so engineers can update both in one change". — [SWE at Google ch. 10](https://abseil.io/resources/swe-book/html/ch10.html)
- **The GooWiki failure.** A flat, ownerless wiki produced obsolete duplicates, such as 8-10 overlapping Borg setup docs. Documentation became the top developer complaint in surveys. At deprecation, about 90% of GooWiki docs had no views or updates in the preceding few months. Moving docs into source control with owners and review improved quality. — [SWE at Google ch. 10](https://abseil.io/resources/swe-book/html/ch10.html)
- **Freshness dates.** Docs embed metadata such as `freshness: { owner: \`username\` reviewed: '2019-02-27' }` in an HTML comment in the Markdown. Reminder emails go out when a doc goes untouched for a set period (e.g. 3 months). A "Last reviewed by…" byline increased adoption. Changing the date requires code review, which makes it a cheap re-review mechanism. — [SWE at Google ch. 10](https://abseil.io/resources/swe-book/html/ch10.html)
- **Canonical docs and go/ links.** Pick one canonical source, consolidate or deprecate the others, and use short go/ links to find it (e.g. go/cpp). Deprecate stale docs by deleting them or marking them obsolete with a pointer to current info. — [SWE at Google ch. 10](https://abseil.io/resources/swe-book/html/ch10.html)
- The SWE book notes that tooling for measuring doc accuracy and freshness still lags behind testing tools. — [SWE at Google ch. 10](https://abseil.io/resources/swe-book/html/ch10.html)
- **Design docs drift.** "In practice we humans are bad at updating documents." Update the doc if the system hasn't shipped yet. Otherwise write linked amendments, which risks something "more akin to the US constitution with a bunch of amendments". Authors should revisit their docs 1-2 years later. — [Ubl](https://www.industrialempathy.com/posts/design-docs-at-google/)
- **ADR immutability.** "Once an ADR is accepted, it should never be reopened or changed - instead it should be superseded", with links between the old and new records, giving "a clear log of decisions and how long they governed the work." — [Fowler, 24 Mar 2026](https://martinfowler.com/bliki/ArchitectureDecisionRecord.html). AWS likewise treats accepted or rejected ADRs as immutable, with a new ADR superseding the old one, and gives each ADR an owner who maintains it. — [AWS](https://docs.aws.amazon.com/prescriptive-guidance/latest/architectural-decision-records/adr-process.html). Nygard: "keep the old one around, but mark it as superseded." — [Nygard](https://www.cognitect.com/blog/2011/11/15/documenting-architecture-decisions)
- **ADRs enforced in code review.** At AWS, reviewers who find a change that violates an ADR ask for a fix and link the ADR. — [AWS](https://docs.aws.amazon.com/prescriptive-guidance/latest/architectural-decision-records/adr-process.html)
- **Small docs stay current.** Nygard argues small documents are more likely to be kept up to date and to be read. — [Nygard](https://www.cognitect.com/blog/2011/11/15/documenting-architecture-decisions)
- **Repo, not wiki.** The Thoughtworks Tech Radar (Trial in Mar 2017, Adopt by 2017/2018) recommends storing lightweight ADRs in source control rather than a wiki so they stay in sync with the code. The blip has not been updated since 2018, so its current ring is unverified. — [Thoughtworks Radar: lightweight ADRs](https://www.thoughtworks.com/radar/techniques/lightweight-architecture-decision-records)
- **GitLab handbook-first.** The handbook is the single source of truth for processes and policies. Changes are proposed as a merge request rather than by email or a shared doc. The flow is: issue or chat surfaces a problem → MR to the handbook → announce by linking the diff. "It is best practice to start a discussion with a merge request instead of an issue where possible." — [GitLab Handbook Usage](https://handbook.gitlab.com/handbook/about/handbook-usage/); [GitLab handbook-first](https://handbook.gitlab.com/handbook/company/culture/all-remote/handbook-first/); [Only Healthy Constraints](https://handbook.gitlab.com/handbook/only-healthy-constraints/). The full text of the handbook-first page could not be fetched; claims come from search-result excerpts.
- **Oxide.** Never push directly to master. RFDs reach master only through a merged PR. Later changes to a published RFD go on separate named branches. — [Oxide RFD 1](https://rfd.shared.oxide.computer/rfd/0001)
- **Prose linting in CI: Vale.** Vale is an MIT-licensed, offline, command-line prose linter that "turn[s] writing guidelines into checks" in the editor, CI and pre-commit. — [Vale README](https://raw.githubusercontent.com/vale-cli/vale/v3/README.md)
  - The `vale-cli/vale-action` GitHub Action comments on changed lines in PRs. Only error-level alerts cause a non-zero exit. — [Fern guide, Oct 2026](https://buildwithfern.com/post/automate-style-checks-vale)
  - Elastic runs Vale on doc PRs with sticky comments. — [Elastic Vale docs](https://www.elastic.co/docs/contribute-docs/vale-linter)
  - Grafana documents `make vale` plus CI. — [Grafana Writers' Toolkit](https://grafana.com/docs/writers-toolkit/review/lint-prose/)
  - Datadog uses Vale in its editing process. — [Datadog engineering blog](https://www.datadoghq.com/blog/engineering/how-we-use-vale-to-improve-our-documentation-editing-process.md)
- **MADR linting.** markdownlint with MADR's `.markdownlint` config, for example in a GitHub workflow. — [adr.github.io/madr](https://adr.github.io/madr/)
- **CI that forces log entries.** One public GitHub proposal adds a CI check that fails when a scored result has no research-log entry (`docs/research/log.md`). It is a proposal, not an established practice. — [repo-market-model issue #638](https://github.com/eleonorabjornberg/repo-market-model/issues/638)
- **Known ADR failure mode.** Backstage's ADR log names it: people stop adding ADRs and context is lost. — [Backstage ADR001](https://backstage.io/docs/architecture-decisions/adrs-adr001)
- **Stripe** put documentation expectations into every level of the engineering career ladder, and engineers began writing more docs "immediately" (per Dave Nunez, via Mintlify's account of his First Round interview). — [Mintlify blog](https://www.mintlify.com/blog/stripe-docs); [Slab: How Stripe built a writing culture](https://slab.com/blog/stripe-writing-culture). Nunez also advises standardizing selectively, not everything. — [Slab](https://slab.com/blog/stripe-writing-culture)

### Inferences
- For a solo repo, the cheapest anti-rot set is:
  1. Docs in `docs/` beside the code, updated in the same commit.
  2. A one-line front-matter `owner`/`last_reviewed` (Google freshness) on the few "living" docs: README, architecture overview, CLAUDE.md.
  3. Immutable, superseded ADRs.
  4. markdownlint in pre-commit or CI.
  5. Optionally, a tiny CI or script check that every `results/` run has a log entry.
  Vale is optional polish for a student project.
- A coding agent can carry the "same PR" rule. An instruction in CLAUDE.md such as "when you change behavior X, update docs Y in the same commit" plays the role code review plays at Google. This is an inference, not a sourced practice.

### Gaps
- I found no hard data on how well freshness tags work beyond Google's qualitative account.
- I did not research MkDocs Material, Docusaurus or Write the Docs "docs as code" guidance in depth. Those sources were not fetched.
- I did not find an authoritative source for Cyrille Martraire's "Living Documentation" principles. They were not fetched.

---

## Q3. How are teams combining ADRs/design docs with agent context files (agents reading docs/adr/, ADRs generated by agents)?

### Takeaway
A consistent 2025-2026 pattern has emerged, mostly from practitioner blogs rather than standards:
- Keep ADRs in `docs/adr(s)/` or `docs/decisions/` with a **lightweight index**.
- Have **CLAUDE.md/AGENTS.md hold one-line rules plus pointers** to the relevant ADRs, not the full rationale.
- Let the **agent propose or draft ADRs at the end of a session**, with a human confirming.
- Keep the **rejected alternatives** so the agent doesn't re-propose them.

Folder names and conventions are not standardized.

### Cited Findings
- **Andrew Connell (page "Updated October 30, 2026")**:
  - "Think of them as a decision log the agent reads, not a memory it has to keep." — [Connell](https://www.andrewconnell.com/articles/architecture-decision-records-ai-agents/)
  - Layout: `docs/adrs/`, a template at `docs/adrs/0000-adr-template.md`, and an index at `docs/adrs/README.md` listing title, status and keywords by area. The index is about 150 KB versus 1.1 MB of full records, so the agent opens only the ADRs a task touches. — [Connell](https://www.andrewconnell.com/articles/architecture-decision-records-ai-agents/)
  - A `.claude/rules/ADR.md` rule tells Claude Code to check for ADR-worthy decisions at the end of each plan or substantial session. Criteria: real alternatives with lasting trade-offs, or costly-to-reverse choices. "Don't over-generate; a handful of substantive records beats noise." — [Connell](https://www.andrewconnell.com/articles/architecture-decision-records-ai-agents/)
  - CLAUDE.md links each ADR next to the part of the system it governs. The same approach works with AGENTS.md. The agent proposes ADRs, the human confirms which to write, and the agent writes them and updates the index. — [Connell](https://www.andrewconnell.com/articles/architecture-decision-records-ai-agents/)
  - Separation of artifacts: rules hold process, CLAUDE.md holds context, specs cover one body of work, and plans are deleted when the PR merges. ADRs link to PRs, not plans. — [Connell](https://www.andrewconnell.com/articles/architecture-decision-records-ai-agents/)
  - Pitfalls:
    - The agent may read silence as "no". The fix is an explicit line: "An ADR proposal I haven't answered is still open, not declined."
    - Superseded records pile up. Connell would now keep only current decisions in the repo and point to old versions by commit SHA.
    - ADRs can be wrong. ADR 0045 explicitly corrected ADR 0026.
    — [Connell](https://www.andrewconnell.com/articles/architecture-decision-records-ai-agents/)
- **Nimbalyst, Karl Wirth (14 Oct 2026; vendor post)**:
  - Hand-written ADRs fall behind agent-made decisions: "the log falls behind within a week."
  - The agent captures decisions at session end, triggered by "a commit, a plan or several file edits". It records who decided, what was rejected and why, and open questions. It skips anything "the code or `git log` already says", flags stale pages, and may report "nothing to record."
  - "Put the one-line rule in AGENTS.md or CLAUDE.md and keep the decision and its rejected options in the wiki". Formal ADRs stay in `docs/adr/`.
  - Its claim that the agent "never invents a decision, a reason or a quote" is the vendor's assertion, not independently verified.
  — [Nimbalyst](https://nimbalyst.com/blog/architecture-decision-records-written-by-your-coding-agent/)
- **Michel Faure, solo developer building an ERP with Claude Code (dev.to, July 2026)**:
  - 74 ADRs and 18 "doctrine rules" in 70 days. About 15 ADR lookups saved 20-40 minutes each, roughly 5 hours in total. He can return to a module untouched for 6 weeks by reading its ADRs.
  - Risk: "documenting instead of shipping". He tracks about 1.7 ADRs per active session and treats more than 2 as a warning sign. Throwaway experiments are tagged `[spike]` and deleted within a week.
  — [Faure, dev.to](https://dev.to/michelfaure/what-74-adrs-in-70-days-actually-buy-a-solo-dev-no-hire-no-clients-just-the-file-13nn)
- **Search synthesis (multiple blogs, 2025-2026)**. Treat this as practitioner consensus, not a standard:
  - Common practices: a CLAUDE.md line telling the agent to read the decisions folder before architectural changes and to write a new record for significant ones; indexing ADR title, path and status in CLAUDE.md/AGENTS.md.
  - Trade-off: importing every ADR into CLAUDE.md costs context in every session.
  - Folder names vary: `docs/adr/`, `docs/adrs/`, `docs/decisions/`, `ai-docs/decisions/`.
  — [BrainGrid](https://www.braingrid.ai/blog/architecture-decision-records-for-ai-coding-agents); [Nevin Morgan](https://www.nevinmorgan.com/posts/architecture-decision-records-for-vibe-engineering); [beyondautocomplete.nl](https://www.beyondautocomplete.nl/how-i-use-claude-code-to-keep-my-architecture-decisions-on-track/); [ADR skill for Claude Code](https://aiagentivo.com/skills/madappgang-claude-code-adr-documentation)
- **Karpathy's autoresearch (Mar 2026)** applies the same pattern to experiments. `program.md` is the human-edited instruction file that steers the agent. `results.tsv` is the agent's experiment log, reportedly with columns commit, val_bpb, memory_gb, status (keep/discard/crash) and description. Git keeps the kept commits, and the TSV keeps the full trajectory. These details come from third-party summaries and were not checked against the repo. — [karpathy/autoresearch](https://github.com/karpathy/autoresearch); [DeepWiki results.tsv](https://deepwiki.com/karpathy/autoresearch/6.1-results.tsv-structure); [DataCamp guide](https://www.datacamp.com/tutorial/guide-to-autoresearch)
- **Classic precedent for agent-readable docs.** Google's docs-next-to-code (g3doc) and the Thoughtworks advice to keep ADRs in the repo rather than a wiki are exactly what makes them agent-readable. — [SWE at Google ch. 10](https://abseil.io/resources/swe-book/html/ch10.html); [Thoughtworks Radar](https://www.thoughtworks.com/radar/techniques/lightweight-architecture-decision-records)

### Inferences
- Recommended wiring for the twin-bike-factory:
  - `docs/decisions/NNNN-*.md` (MADR minimal) plus `docs/decisions/README.md` as an index.
  - In CLAUDE.md, a 3-line rule: "read the index before structural changes; propose an ADR when a choice has real alternatives; unanswered proposals are still open."
  - Keep one-line rules (e.g. "fitness = makespan + penalty; never change without an ADR") in CLAUDE.md, and the rationale in the ADR.
- An agent-drafted, human-confirmed ADR at session end is the most realistic way a solo student will keep a decision log alive.

### Gaps
- I found no official Anthropic documentation prescribing ADR folders for Claude Code. This was not checked in this thread and is likely covered by another researcher.
- There are no controlled studies of agent-readable ADRs improving outcomes, only practitioner anecdotes (Faure, Connell).

---

## Q4. Which practices are recommended (or explicitly not recommended) for small or solo projects?

### Takeaway
What scales down: **short ADRs for durable, non-obvious decisions only**, a mini design doc when there are real trade-offs, docs in the repo, and good commit messages for the rest. Diátaxis should be applied **incrementally, without empty scaffolding**. What does not scale down: formal review meetings, multi-state RFC workflows, separate privacy/security reviews, career-ladder incentives, and full 9-section RFCs.

### Cited Findings
- **Design docs.** Skip them when the solution is unambiguous, when the doc would be an implementation manual, or while rapid prototyping. The "mini design doc" (1-3 pages) suits small or incremental work. Reviews can become "a dangerous trap of overhead". — [Ubl](https://www.industrialempathy.com/posts/design-docs-at-google/)
- **Solo ADRs.**
  - Write them only for what is "_decided_ and _durable_, not for what is _explored_". "The reader is you in three weeks."
  - Watch the documentation-to-work ratio (more than 2 ADRs per session is a warning sign).
  - ADRs don't speed up prototyping. Tag spikes and delete them.
  — [Faure](https://dev.to/michelfaure/what-74-adrs-in-70-days-actually-buy-a-solo-dev-no-hire-no-clients-just-the-file-13nn)
- **Don't over-generate.** "A handful of substantive records beats noise." — [Connell](https://www.andrewconnell.com/articles/architecture-decision-records-ai-agents/)
- **The case against ADRs for small projects.** One critic argues ADRs "optimize for auditability at the expense of usability… the wrong tradeoff for a small team or a solo project", and that `git log -p` with decent commit messages tells you more. — [dev.to "Your decision log is an archaeological site"](https://dev.to/gregsmethells/your-decision-log-is-an-archaeological-site-41bk). Red Hat: ADRs are for larger architectural decisions, not "a glorified change log", and they don't replace good commit messages. — [Red Hat](https://www.redhat.com/architect/architecture-decision-records)
- **Thoughtworks** saw "no reason to avoid" lightweight ADRs for most projects. This is dated 2017-2018. — [Thoughtworks Radar](https://www.thoughtworks.com/radar/techniques/lightweight-architecture-decision-records)
- **Nygard's justification** applies to small teams: small docs get read and maintained, and they prevent "blind acceptance or blind reversal" of past decisions. — [Nygard](https://www.cognitect.com/blog/2011/11/15/documenting-architecture-decisions)
- **Writing clarifies thinking.** Fowler: "the act of writing them helps to clarify thinking". This is useful even for one person, though Fowler doesn't address small teams specifically. — [Fowler](https://martinfowler.com/bliki/ArchitectureDecisionRecord.html)
- **Diátaxis incrementally.** It is "a guide, not a plan". "It certainly does not mean that you should create empty structures" for each mode. Work in small steps (choose, assess, decide, do) and publish each improvement immediately. Structure emerges organically. — [Diátaxis: how to use](https://diataxis.fr/how-to-use-diataxis/)
- **Oxide** lets authors scale rigor against urgency and favors notes that are "timely rather than polished". — [Oxide RFD 1](https://rfd.shared.oxide.computer/rfd/0001)
- **Process built for scale.** Formal processes are explicitly scoped to scale:
  - HashiCorp RFCs are for changes that "affect many stakeholders". — [HashiCorp](https://www.hashicorp.com/en/how-hashicorp-works/articles/rfc-template)
  - UK GDS mandates ADRs only for cross-government decisions. — [gov.uk](https://www.gov.uk/government/publications/architectural-decision-record-framework)
  - The AWS ADR review meeting (10-15 minutes of reading followed by comment discussion) assumes a team. — [AWS](https://docs.aws.amazon.com/prescriptive-guidance/latest/architectural-decision-records/adr-process.html)
- **Stripe:** standardizing everything is "neither scalable nor empowering". Choose where templates help. — [Slab](https://slab.com/blog/stripe-writing-culture)
- **Tooling:**
  - adr-tools is a bash CLI for Nygard-format ADRs.
  - log4brains generates a searchable static site from Markdown ADRs. Its upstream was last pushed around Dec 2024, so maintenance is unclear.
  - adr-viewer (Python) renders ADRs to HTML.
  — [adr.github.io tooling](https://adr.github.io/adr-tooling); [log4brains GitHub](https://github.com/thomvaill/log4brains/). MADR notes that automated tooling for recent versions is limited. — [adr.github.io/madr](https://adr.github.io/madr/)

### Inferences
**Keep (scales down):**
- README as the landing page (Google "landing pages").
- A `docs/` folder with one architecture/explanation page and one how-to page ("run the Streamlit demo", "run a GA experiment").
- Auto-generated reference (docstrings).
- `docs/decisions/` with 3-10 short ADRs over the whole project.
- One mini design doc for the twin model plus the GA.
- An experiment log (see Q5).
- CLAUDE.md pointing to all of the above.

**Drop:**
- RFC state machines.
- Review meetings.
- A docs site generator (MkDocs Material or Docusaurus are optional, and only if a report or website is needed).
- log4brains.
- Vale.
- Freshness bots. A `last_reviewed:` line is enough.

**Agent fit:** the agent can draft ADRs and docs cheaply, so the human bottleneck shifts to *confirming* decisions rather than writing them. That makes ADRs more viable for solo work than they were before agents.

### Gaps
- I found no rigorous study comparing ADR or no-ADR outcomes in solo or student projects. The evidence is anecdotal.
- I did not find Write the Docs guidance specific to solo projects (not fetched).

---

## Q5. Best practices for documenting experiments and results in a small ML or optimization (genetic algorithm) project

### Takeaway
The converging practice:
- An **append-only, dated experiment log generated by code**, not typed by hand.
- **One row per run** in a results table (TSV/CSV), with a commit hash, config, seed and metrics.
- **Change one thing per iteration** and record an explicit keep/revert/dead-end decision.
- All of it **versioned next to the code and config**.
- **Model-card-style** "intended use and limitations" sections for the final model or optimizer.

Agentic research loops (Karpathy's autoresearch) use exactly this structure: an instructions file plus `results.tsv`.

### Cited Findings
- **Martin Thoma's reproducibility notes** (older guidance): the experiment itself should write a timestamped log per run (e.g. `2017-12-31-23-54-experiment-result.log`) rather than copying numbers by hand. Use version control for code and configs, fix seeds, and record the git hash and driver versions. — [Martin Thoma, ML reproducibility](https://martin-thoma.com/ml-reproducibility/)
- **Autoresearch (Mar 2026; details from third-party summaries):**
  - `results.tsv` reportedly has columns commit, val_bpb, memory_gb, status (keep/discard/crash) and description. The first row is the unmodified baseline.
  - The agent reads `program.md` and past results, edits code, runs, logs, and keeps the commit only if the metric improved.
  - Sources say the TSV is kept untracked by git, which differs from the "commit everything" advice.
  — [DeepWiki results.tsv](https://deepwiki.com/karpathy/autoresearch/6.1-results.tsv-structure); [karpathy/autoresearch](https://github.com/karpathy/autoresearch); [freeCodeCamp guide](https://www.freecodecamp.org/news/build-an-ai-agent-that-runs-its-own-llm-experiments-with-autoresearch/)
- **repro-logbook-kit (2026):** stresses captured runs (the exact command, script source and real output) over hand-typed numbers. Every iteration "changes exactly one thing" and ends with a decision: keep, revert or dead end. — [repro-logbook-kit GitHub](https://github.com/Mandark-droid/repro-logbook-kit); [HF page](https://huggingface.co/Neurips-2026-MLIntern-Repro/repro-logbook-kit)
- **Research log plus CI (proposal):** `docs/research/log.md` holds one dated entry per scored experiment, tagged with a hypothesis ID, and CI fails if a result has no log entry. — [repo-market-model issue #638](https://github.com/eleonorabjornberg/repo-market-model/issues/638)
- **MLRepro (PyPI):** generates a Markdown reproducibility report, a manifest and frozen requirements per run, plus a 0-100 reproducibility score and a CI gate. This is a single tool's approach. — [mlrepro on PyPI](https://pypi.org/project/mlrepro/)
- **Verifiability position paper (arXiv 2026):** experiment logs (TensorBoard, MLflow, W&B) should back every empirical claim. — [arXiv 2609.35854](https://arxiv.org/pdf/2609.35854)
- **Model cards (Mitchell et al., 2019):** the original has 9 sections. Hugging Face's guidance: describe the model and "its intended uses & potential limitations, including biases and ethical considerations". The usual layout is overview → description → intended uses and limitations → how to use → limitations and bias. Users rank "uses and limitations" and "risks" as the hardest sections to write. — [Mitchell et al., arXiv 1810.03993](https://arxiv.org/abs/1810.03993v2); [HF Model Cards](https://huggingface.co/docs/hub/model-cards); [HF annotated template](https://huggingface.co/docs/hub/model-card-annotated); [HF course ch. 4](https://huggingface.co/course/chapter4/4); [HF user studies](https://huggingface.co/docs/hub/en/model-cards-user-studies)
- **Model-card adoption is uneven:** about 44% of HF model repos had a README model card as of Oct 2022. — [arXiv 2402.05160](https://arxiv.org/html/2402.05160v1)
- **Oxide's "prediscussion" notebook** and "timely rather than polished" notes justify a lightweight lab notebook or devlog. — [Oxide RFD 1](https://rfd.shared.oxide.computer/rfd/0001)

### Inferences
Proposed layout for twin-bike-factory, adapted from the sources above:
- `experiments/results.tsv`, one row per GA run and appended by the run script. Columns:
  - `date`, `git_commit`, `config_hash` or `config_path`, `seed`
  - `pop_size`, `generations`, `mutation_rate`, `crossover`, `selection`
  - `scenario` (factory layout / demand profile)
  - `best_fitness`, `mean_fitness`, `makespan`/`throughput`/`cost` KPIs, `wall_time_s`
  - `status` (keep/discard/crash), `note`
  - Row 1 is the baseline, e.g. a random or heuristic schedule.
- `experiments/configs/*.yaml` committed, with seeds fixed and logged. Raw per-run artifacts (fitness curves, best chromosome JSON) go in `experiments/runs/<date>_<shortsha>/`. Large files can be gitignored as long as the TSV row and config are committed.
- `docs/experiments/log.md`: a dated, human- or agent-written narrative. One entry per batch has these parts:
  - hypothesis
  - what changed (one thing)
  - result (link to TSV rows)
  - decision (keep/revert/dead end)
  - next step
- `docs/model_card.md`-style "Optimizer card" for the final GA, with these sections:
  - purpose
  - digital-twin assumptions and simplifications
  - encoding and operators
  - parameter defaults and how they were chosen
  - evaluation scenarios
  - known limitations (e.g. twin fidelity, overfitting to one demand scenario, stochastic variance across seeds)
  - how to reproduce
- **Stats hygiene for GA:** report mean ± std over several seeds, not a single best run. This is standard EA practice, but no source for it was fetched in this thread, so treat it as an unsourced recommendation.
- The Streamlit demo can read `results.tsv` directly to show a results table and fitness curves. The log then becomes "living documentation" without extra effort (inference).
- MLflow or W&B are optional. For a solo student project, a TSV plus committed configs gives most of the reproducibility benefit with zero infrastructure (inference, supported by the Thoma and autoresearch patterns).

### Gaps
- I found no authoritative source specific to documenting genetic-algorithm experiments, such as EA benchmarking guidelines (COCO/IOHprofiler style). Not searched.
- I did not verify MLflow's or W&B's own guidance on keeping run notes in the repo.
- The autoresearch `results.tsv` columns and the "untracked" claim come from secondary summaries, not the repo.
- Engineering devlogs and journals (e.g. public "devlog" practices) were not researched with sources.
