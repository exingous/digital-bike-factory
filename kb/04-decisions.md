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
Decision: A. CLAUDE.md (~60 lines) points to the kb/ files; hooks check tests and kb updates.
Why: 2026 studies and Anthropic/OpenAI guidance: short hand-written context files help;
long or generated ones add cost without better results (reports/AI native docs for small projects.md).
Rejected: B because it loads every decision on every task and drifts; C because it is
built for teams and produces far more files than 10 small steps need.
Consequences: + cheap sessions, decisions visible as portfolio / − relies on the
update discipline (enforced by the Stop hook and /work) · Revisit if: Claude often
misses kb content it should have read, or sessions keep re-asking settled questions.

## D-002 · Decision lifecycle
Status: accepted · Step 0 · 2026-12-20 · Decided by: Leo
Decision: every decision has a Why. Why no longer holds → Claude asks Leo. Outdated →
Claude deletes the entry and makes the change it flagged (code, kb, CLAUDE.md rule lines).
Why: the log stays short and true, so Claude never follows a stale rule; git keeps history.
Rejected: immutable entries marked "superseded", because dead entries pile up and cost
tokens on every read.
Revisit if: a deleted decision is needed again and git history is too hard to find it in.

## D-004 · Name and public repo · accepted · Step 0 · 2026-12-21 — Renamed to digital-bike-factory (folder, CLAUDE.md, README) and published as a public GitHub repo from Step 0; commits use the GitHub noreply email. Why: Leo wants the repo to be a showcase, and building in public shows the process (kb, decisions, plan) as part of it. Revisit if: something private needs to live in the repo (then it goes in CLAUDE.local.md or stays untracked).

## D-007 · License · accepted · Step 0 · 2026-12-21 · Decided by: Claude (coordinator) — MIT. Why: a portfolio repo wants maximum reuse and the shortest, best-known terms; no planned dependency needs copyleft or a patent grant yet. Rejected: Apache-2.0 (longer, NOTICE handling, patent grant not needed); GPL-3.0 (deters reuse). Revisit if: a GPL-only library becomes essential (e.g. a chart library).

## D-008 · Factory representation and canonical data file
Status: accepted · Step 1 · 2026-12-21 · Decided by: Claude (coordinator)
Context: Every module reads the factory. Bad data must fail early, and the later website
and a factory editor need a schema.
Options: A) JSON + frozen dataclasses, hand-written validator (+ no dependency / − schema
by hand)  B) JSON + pydantic v2 (+ validation and JSON Schema built in / − a dependency,
slower objects)  C) TOML/YAML + dicts (+ readable / − no types)
Decision: B. data/factory.json is canonical. Models are frozen.
Why: validation errors and the E01-S08 schema come for free from one definition. The
engine can copy validated data into a compact form, so hot loops never pay for pydantic.
This still holds with the Rust core (D-020): Python checks a file once, Rust receives it checked.
Rejected: A because the schema would be a second source of truth; C because typos would
surface deep in the engine.
Consequences: + one definition for data, checks and schema / − first runtime dependency
· Revisit if: loading shows up in a profile, or the browser must accept factory files that Python never checked.

## D-009 · Worker speed and rounding
Status: accepted · Step 1 · 2026-12-21 · Decided by: Claude (coordinator) · Resolves: Q1
Context: A worker of speed 1.2 is 20% faster. Dividing gives fractions (35 / 0.8 = 43.75 min).
Options: A) base / speed as float (+ exact / − fractional logs, float equality)
B) ceil(base / speed) in whole minutes (+ exact tests / − small rounding bias)
C) base × (2 − speed) (+ symmetric / − non-standard, breaks at speed ≥ 2)
Decision: B, computed without float error (e.g. 30 / 1.2 is exactly 25).
Why: whole minutes keep logs and golden tests exact under either time model (Q14 stays
open), with the standard meaning of speed as throughput.
Rejected: A because float times make every later equality test fragile; C because it
surprises readers.
Worked table, minutes per bike (City / Kids): Ana Cut 17 / 9, Assemble 44 / 25 · Ben Weld
25 / 13, Paint 25 / 20 · Chloé Paint 25 / 20, Assemble 30 / 17. Step 3 "one bike alone",
fastest workers: City 97, Kids 59 (Ana assembling instead of Chloé: 111 / 67).
Consequences: + integer times everywhere; the Step 3 "one bike alone" test uses these
adjusted times / − up to 1 min pessimistic per bike and step (Ana Cut City 16.67 → 17)
· Revisit if: the rounding changes which method wins.
Checked 2026-12-23: the large factory has steps of 4 to 24 minutes; rounding adds 2.2% on average, the
same for every method, because they all play by the same minutes.

## D-010 · Quantity 2 moves as one batch
Status: accepted · Step 1 · 2026-12-21 · Decided by: Claude (coordinator) · Resolves: Q4
Context: Two bikes of one order could overlap between steps, which changes finish times.
Options: A) batch, step time = quantity × duration (+ one job per order and step /
− pessimistic)  B) each bike is a job (+ realistic flow / − twice the jobs, sibling
handling)  C) lot streaming (+ early transfer / − most complex rules)
Decision: A. Step time = quantity × the rounded per-bike duration of D-009.
A lone City × 2 from 08:00, best workers: A 194 min (11:14), B 127 (10:07), C 152 (10:32).
Why: one job per order and step keeps the simulator small and easy to
explain; every policy is compared under the same rule, so the comparison stays fair.
Rejected: B and C because their extra rules do not help answer whether the GA beats
simple rules.
Consequences: + simple engine and per-order features / − quantity-2 orders finish later
than on a real floor · The large factory has one bike per order
(D-022), so this only matters for the tiny one · Revisit if: the large factory gets orders of several bikes.

## D-011 · Task runner · accepted · Step 0 · 2026-12-21 · Decided by: Claude (coordinator) — Makefile. Why: make is already on macOS and on the Linux CI runners, so a clone needs nothing beyond uv. Rejected: just (nicer syntax, one more install). Revisit if: recipes need arguments or Windows support.

## D-012 · CLI library · accepted · Step 1 · 2026-12-21 · Decided by: Claude (coordinator) — argparse. Why: `show factory` and `show day` need two subcommands and plain text; the standard library does that with no dependency and output that is easy to check in tests. Rejected: typer (less code per command, but pulls in click and rich). Revisit if: the CLI grows past ~6 commands.

## D-013 · The work loop: talk, delegate, critique
Status: accepted · Step 1 · 2026-12-21 · Decided by: Leo (loop), Claude (details)
Context: Leo wants to ask an AI what could be worked on, talk if needed, and have it start
the right agent and judge the result. Pasting prompts by hand and /end-step were too slow.
Options: A) one session per story, prompts copied from the dashboard  B) a lead session
that delegates to a worker agent and critiques its PR  C) B plus a second critic always
Decision: B, with the independent `reviewer` only for risky or large stories and at the end
of an epic. Decision stories are a conversation with Leo, never an agent. One PR per story,
`[DBF-<epic×100+story>] <type>: <title>`, types chore|feat|fix|style, merge commits.
Why: whoever wrote the code is the worst judge of it. In the E01 run the lead missed 6
problems that a fresh reviewer found, but paying for that on every small story is waste.
Rejected: A because Leo becomes the messenger; C because of its cost on simple stories.
Consequences: + Leo talks to one session / − the lead's judgement is the main gate
· Revisit if: bugs reach main that a second critic would have caught.

## D-014 · Tests check promises, and few of them
Status: accepted · Step 1 · 2026-12-21 · Decided by: Leo
Context: E01 ended with 174 tests, many of them spellings of a bad input or library behaviour.
Options: A) broad coverage of the code  B) a few tests, each on a behaviour someone wants
Decision: B. Rules in kb/06-quality.md: named by promise, through public entry points,
expected values worked out outside the code, each proven by breaking the behaviour.
Why: Leo wants tests that document the objective. A long list hides what matters, and tests
tied to the code break on every rewrite while missing real mistakes.
Rejected: A because the number of tests says nothing about what is protected.
Consequences: + the test list reads like the product's promises / − odd inputs may slip
through · Revisit if: a real bug reaches Leo that a cheap test would have caught.

## D-015 · Backlog is the work list, kb/01 the objective · accepted · Step 1 · 2026-12-21 · Decided by: Claude, on Leo's request to rework the method · Resolves: Q16 — plan/backlog.json says what to build and what is done, by story id; kb/01 says why, for whom and what counts as success, and changes only when Leo asks (it did on 2026-12-22). kb/05 keeps only the Now line and what we learned. Why: status lived in three places (backlog, kb/05 board, browser) and drifted. Rejected: keeping kb/01 as a second list of steps. Revisit if: a story contradicts kb/01's objective.

## D-016 · What protects main · accepted · Step 1 · 2026-12-21 · Decided by: Leo — main only changes through a PR with all CI checks green, also for Leo and the agents; only collaborators (Leo) can open PRs; Dependabot stays. CI runs on Linux only. **Since 2026-12-27 (Leo):** a PR and main only play the tests of the rules of the factory; the long ones (training, and the website against Python, about 2 × 15 minutes) only run for the tag of a release, `v*`. **Since 2027-01-02** (Leo: the tests take too long; Claude: how) each Python version plays half of those rule tests, and a release all of them on both: the rules are in Rust, so both versions tested the same thing. Why: Leo wants full control of the code, and macOS runners were the slowest part of every merge while Leo's own Mac already runs the tests. And nobody should wait 15 minutes for tests of a training that a change doesn't touch. Rejected: a required approval (GitHub doesn't let you approve your own PR); macOS in CI (slow, and costly if the repo ever goes private). Consequence: the rule lists checks by name, so renaming a CI job means updating it in Settings → Rules → Rulesets, or PRs wait forever; a mistake in the training or on the page can stay unseen until the next release, so whoever changes those plays `make test-all` once on the Mac. Revisit if: that happens twice, something works on Linux and breaks on a Mac, or someone else joins.

## D-017 · A large factory
Status: accepted · 2026-12-22 · Decided by: Leo
Context: On the tiny factory (8 orders) a planner can simply try the options, so an AI has
nothing to prove. Leo wants a problem where testing every solution is impossible.
Options: A) 12 machines, 10 workers, 40 orders  B) 30 machines, 40 workers, 12 models, 200
orders  C) 100+ machines, 1,000+ orders
Decision: B. The 40 workers form two shifts of 20 (D-022: with 40 present for 30
machines, workers would no longer be scarce). The tiny
factory stays as a test case checked by hand.
Why: about 1,100 real choices a day, 200! ≈ 10³⁷⁵ orders of work on one machine, and it
still trains in minutes on a laptop.
Rejected: A because simple rules may already be good enough; C because it is slow to train
and hard to show on one screen.
Revisit if: training takes hours, or visitors can't follow the screen.

## D-018 · A neural network that learns from nothing, by reinforcement, with several goals
Status: accepted · 2026-12-23 · Decided by: Leo (from nothing, reinforcement learning, several goals), Claude (the method) · Resolves: Q19
Context: Until 2026-12-23 the plan was to copy a teacher (expert rule or genetic algorithm), then practise.
Options: A) copy a teacher, then improve  B) learn from nothing  C) predict delays and let a rule decide
Decision: B. The network starts with random weights and learns only from the results of its own play.
- Method: evolution strategies. Each generation, pairs of slightly changed copies play the same weeks,
  and the weights move towards the changes that scored better. It is reinforcement learning without
  judging single choices: only the result of whole weeks counts.
- One goal, the profit of a week (D-046). The score of D-027 is shown beside it.
Why: Leo wants real machine learning that visibly improves. Measured in throwaway code on 300 unseen
weeks: from nothing 96.00, from a copy of the expert rule 96.13, the trial's expert rule 94.17; about 10
minutes on the laptop. So a teacher adds almost nothing, and without one all the skill is its own.
Rejected: A for that reason; C because the AI would only advise; trying single choices and playing each to
the end, the first plan, because it did not beat the expert rule in 2 rounds (93.73 and 93.63, on 100
weeks); PPO, the best-known method, not tried: one choice among 8,400 barely moves the score of a week.
Consequences: + learning is visible from the very first bad day / − it needs very many weeks of play
(about 100,000), so the simulator must stay fast · Revisit if: E12-S07 shows a loss against the expert rule
or the genetic algorithm, or the floor map (E12) makes weeks too slow to play.

## D-019 · Small project, one great page
Status: accepted · 2026-12-22 · Decided by: Leo (direction), Claude (which epics) · Replaces D-003 · Changed by D-042
Context: The old roadmap had 195 stories in 23 epics. Leo wants a small project that is easy
to understand, deep underneath and interesting for recruiters.
Decision: 3 stages to v1.0, more after it, one public page: watch the factory, question the
AI, see it learn, break things. Dropped: API server and database, exact solver, forecasting,
predictive maintenance, evolved formulas, bigger-factory studies. The live twin is optional
after v1.0, and so are workers with stats, shifts and breaks (E10). 3D and money, first left out or late, are in v1.0 (D-042).
Why: a visitor gives the project a minute, and one finished page beats ten half-built parts.
Rejected: keeping the old epics as "later", because a long list hides what matters; git has them.
Consequences: + every story serves the page or the proof / − fewer technologies to list
· Revisit if: v1.0 is out, or feedback shows something essential is missing.

## D-020 · Rust simulator, Python for the rest
Status: accepted · 2026-12-22 · Decided by: Leo · Resolves: Q14, Q17 · Replaces D-005 · Changed by: D-068 (every business rule in Rust)
Context: Training plays thousands of days, and the website must run real what-ifs without a
server. Two simulators in two languages would have to agree for ever.
Options: A) Rust core, used from Python and in the browser (WebAssembly)  B) Python with
Numba plus a TypeScript copy  C) Python with Numba, website plays recorded days only
Decision: A. Rust holds the simulator, the simple rules and running the trained network.
Python 3.12+ (uv, ruff, mypy, pytest) keeps the files, commands, training and reports. Time
moves from event to event.
Why: one simulator can't disagree with itself, and a visitor can break the real factory live.
Rejected: B because of the double work; C because what-ifs would be limited to a few recordings.
Rules that keep it simple: one call plays a whole day, or runs to a chosen moment and can be
copied there (for the what-ifs of the website, E07; the network learns without it, D-018); no randomness inside, the seed is used
before; no file reading inside. Leo is new to Rust: plain Rust, short functions, a
comment where the language is surprising, and every PR explains its Rust in plain words.
Consequences: + fast, live website / − a second language to read, install and test in CI
· Revisit if: Rust slows the stories down more than it helps, or the browser version can't be built.

## D-021 · One central brain gives out all the work
Status: accepted · 2026-12-22 · Decided by: Leo · Resolves: Q2, Q3
Context: When people and machines are free, someone decides who does what, and where.
Options: A) a free worker picks a job  B) a free machine picks a job, then a rule picks the
worker  C) one brain picks worker, bike and machine together
Decision: C. Whenever something changes (a job ends, an order arrives, a machine is repaired, a
shift starts), the brain looks at every possible trio (worker, bike, machine), gives each a
score, starts the best one, and repeats until nothing more can start, or until it says "nothing more now"
where people may wait on purpose (D-052). It also sends the mechanic
(D-023). In the finished project the brain is the neural network; the expert rule and the
genetic algorithm answer the same question, only to compare.
Why: Leo's picture of the factory is one main system that runs everything. It sees the whole
floor, so it can keep a rare skill for where it is needed, and it makes worker planning (E10)
natural.
Rejected: A because each worker would choose alone, in a fixed order; B because a second,
unlearned rule would affect the result.
Details chosen by Claude: identical free machines count once, so only paint colour makes a
difference between them.
Consequences: + one clear question, better use of skills / − more options per choice. The
prototype used A, so its numbers must be measured again · Revisit if: training gets too slow,
or it does not beat A in a comparison.

## D-022 · Rules of the floor
Status: accepted · 2026-12-22 · Decided by: Leo (a breakdown pauses the job), Claude (details, on Leo's go) · Resolves: Q11, Q18
Context: These rules decide how hard the factory is and what a visitor sees when breaking it.
Options: A) the prototype's rules, a broken machine finishes its job  B) A, but the job pauses
and resumes after the repair  C) A, with orders of several bikes
Decision: B.
- A breakdown stops the job at once. The worker is free for other work, and the bike waits with
  its minutes left. Any able worker can finish it, on any working machine of that step: with
  repairs that can take days (D-023), a bike must not be stuck on its machine.
- Example: a 20-minute weld starts at 09:50 and the machine breaks at 10:00. The other welding
  machines are busy and the repair ends at 11:00. If a worker of the same speed starts then,
  the weld ends at 11:10.
- Changing paint colour costs 8 minutes. Step times vary by about 20% around their average;
  the brain only knows the average.
- 40 workers in two shifts of 20. Nobody starts a job outside their shift; a started job is finished.
- One bike per order. Times are whole minutes (D-009).
Why: a machine that stops in the middle of a job is what people expect when they break it, and
a freed worker gives the brain something to solve.
Rejected: A because it looks wrong on screen; C because it adds nothing to the story.
Consequences: + realistic / − a paused job is one more state to test · Revisit if: E10 adds breaks.

## D-023 · Broken machines need a mechanic, and the factory runs for days
Status: accepted · 2026-12-22 · Decided by: Leo (a mechanic the brain must call; repairs from 30 minutes to days), Claude (details)
Context: Until now a broken machine repaired itself after 40 to 120 minutes. Leo wants a mechanic
the brain has to call, and breakdowns that last from 30 minutes to several days.
Decision:
- A broken machine stays broken until the brain sends a mechanic and the repair is finished.
- 2 mechanics, one per shift, on top of the 40 workers. When several machines are broken, the
  brain chooses which one first: that is the real choice.
- Three sizes, known as soon as the machine breaks: small (30 to 60 min), medium (2 to 6 h),
  large (1 to 3 days, mostly waiting for a part, during which the mechanic can do other
  repairs). A repair not finished at shift end is continued by the next mechanic.
- The simulator can run several days in a row. The factory is closed from midnight to 08:00
  (a job already started is still finished).
  Unfinished bikes, broken machines and repairs carry over to the next day.
- How often each size happens, the durations and the number of mechanics are in the factory file.
- How often, chosen by Leo from calm / busy / rough: busy, on average 5 small and 1 medium a day,
  and 1 large every 5 days. Why: the mechanic is busy about half the time (estimate), so
  repairs sometimes queue and their order matters, without drowning the other choices.
  Rejected: calm (3, 0.5, 0.1 a day; almost never a queue); rough (8, 2, 0.33; always one).
Why: repairs become something the brain manages instead of bad luck it waits out, and a machine
lost for days is the most interesting surprise to recover from.
Rejected: a repair that starts by itself (nothing to decide); ending every day at zero (a
repair of 2 days would mean nothing).
Consequences: + a second kind of choice, more realistic / − a run is longer, so training is
slower; how many days a run lasts is open (Q20) · Revisit if: with one mechanic per shift
the order of repairs hardly changes the result.

## D-024 · Where the Rust code lives, and how the browser reaches it
Status: accepted · 2026-12-22 · Decided by: Leo
Context: D-020 puts the simulator in Rust, used from Python and in the browser. Both need build tools.
Options for Python: A) a small package of its own in `rust/`, built with maturin and PyO3
B) inside `bikefactory`, with maturin replacing hatchling
Options for the browser: A) `wasm-bindgen`  B) `wasm-pack`, a wrapper around it  C) no tool
Decision: A and A. `bikefactory` stays plain Python and imports the Rust package.
Why: work that needs no Rust, like the CI lint of Python, can skip compiling it; and
`wasm-bindgen` writes the JavaScript that will carry a whole factory in and a day's events out.
Rejected: Python B because every CI job that installs the project would compile Rust; `wasm-pack`
because it is one more tool to install and understand; no tool because we would write the
memory handling by hand.
Rules: the Rust version is fixed in a file, the same on the Mac and in CI. The `wasm-bindgen`
command must match the library's version exactly, so `make setup` installs that version. Rust
checks run inside the existing CI jobs, so the rule of D-016 does not change.
The page hands its files to Rust through 180 plain lines (`from_js.rs`) instead of the package `serde`: one dependency less, and a
forgotten field does not compile (E06-S11). Take `serde` if they grow much.
Node is needed to run the tests: it runs the browser version, and without it no automatic test
would notice the browser and Python disagreeing (Leo accepted it on 2026-12-22).
Consequences: + Python stays simple / − two packages to configure · Revisit if: keeping the
two versions of `wasm-bindgen` equal causes trouble, or Rust makes pull requests much slower.

## D-025 · First paint, unfinished bikes, and how step times vary
Status: accepted · 2026-12-22 · Decided by: Leo (on Claude's proposal)
Context: D-022 left three details open that change when a bike is finished.
Decision:
- Colour: an order may have a colour in the day file. The first bike on a paint machine costs
  nothing extra; each change of colour after that costs the 8 minutes of D-022.
- Closing: a bike not finished at midnight stays unfinished and is listed as such. Only a job
  already started is finished. E02-S08 carries the bikes over to the next day (D-023).
- Varying times: take the planned minutes (D-009), apply the variation, round to the nearest
  minute. Example: 17 planned, +10% is 18.7, so 19. The variation is drawn from the seed before
  the day starts, and whoever chooses never sees it.
Why: a machine with no colour yet has nothing to change; unfinished bikes follow from the shift
rule; rounding to the nearest adds no bias.
Rejected: charging the first bike too, as the prototype did (up to 24 minutes a day on 3
machines); always rounding up (about half a minute more on every job).
Consequences: + a day can be worked out by hand / − the day file gets one more field
· Revisit if: paint machines must be prepared every morning.

## D-026 · How repairs, pauses and nights work in detail
Status: accepted · 2026-12-22 · Decided by: Claude (Leo handed over the choices of M1 and M2)
Context: D-022 and D-023 left open what the simulator must know minute by minute.
Decision:
- The part is ordered the moment the machine breaks. The mechanic is only needed once it is there.
  Example: broken Monday 09:00, 30 h of waiting, so Victor can start on Tuesday at 15:00.
- Sending the mechanic is a choice of its own, made before the jobs of the same minute.
- Repair work stops when the mechanic's shift ends. The machine is then offered again with its
  minutes left, so the brain may send the next mechanic elsewhere.
- Machines break while working or idle, only when the factory is open; a broken one can't break again.
- A paused job shows how much of it is left. If only the colour was being changed, it starts again.
Why: ordering a part needs no thinking, so making it a choice would add a step without a real
decision; offering a stopped repair again turns the shift change into a real one.
Rejected: a first visit by the mechanic to order the part (one more state, nothing to decide);
the next mechanic always continuing the same repair (a long one would block the short ones).
Consequences: + two clear kinds of choice / − the size of a breakdown is known at once, which is
kinder than reality · Revisit if: repairs hardly change the results (see D-023).
Which repair first, for the rules (2026-12-23, E03-S07): the shortest. Why: on 400 new tuning weeks the
expert rule scores 94.98 with it, 94.79 with "most work waiting" (+0.19 ± 0.13), and it is simpler to
explain. The order still matters: longest first costs 1.6 points (200 weeks), so D-023 holds.
With limited space (D-030) that is no longer the best: "most machines blocked before its step, then the shortest"
gives the expert rule +0.33 ± 0.16 and +0.23 ± 0.14 (two sets of 400 tuning weeks, not tuned again). With carts, and tuned again
with two seeds: +0.32 ± 0.17. So the expert rule does this since E12-S06; the three simple rules still take the shortest.

## D-027 · The score
Status: accepted · 2026-12-22 · Decided by: Claude (Leo handed over the choices of M1 and M2) · Resolves: Q10
Context: One number must say how well a day or a week went, and teach the AI what to aim for.
Options: A) +1 on time, falling to −1 at 2 h late, rush orders count 3 times  B) share of orders
on time  C) A without negative numbers: the share of the points that could be won
Decision: C.
- An order on time wins 1 point. A late one wins half a point, which melts away evenly over the
  8 hours of one shift: 0.375 at 2 h late, 0 from 8 h on, and 0 if it is never finished.
- A rush order counts 3 times. Lateness counts opening hours only: the night doesn't count.
- Score = points won / points possible × 100. The plain share of orders on time is always
  shown next to it.
Example: 180 normal and 20 rush orders can win 240 points. If 10 normal ones are 2 h late, they
lose 10 × 0.625 = 6.25, so the score is 97.4 and 95% are on time.
Why: "93 of the 100 points that could be won" needs no explaining. How fast a late order loses its
points hardly matters: the genetic algorithm trained with 2, 4, 8 or 16 h scored 92.5 to 94.1
on the same 60 weeks, in no order. So one shift, which is easy to say and still rewards finishing late bikes.
Rejected: A because a score below zero puzzles visitors, for the same ranking; B because an order
1 minute late would count like one never finished, so late orders would be abandoned.
Consequences: + bounded, one disaster can't hide a good week / − two numbers to choose (3 times, 8 h)
· Its "Revisit if" (late orders cost money) fired on 2026-12-24: D-046 makes profit the goal. The points stay the goal of
everything trained before E15-S04, and leave the code when nothing uses them any more.

## D-028 · What a normal week looks like
Status: accepted · 2026-12-22 · Decided by: Claude (Leo handed over the choices of M1 and M2) · Resolves: Q5, Q8, Q20
Context: Loose days make every good method look the same; tight ones may look picked to win.
Large breakdowns last days, so one day alone does not show how the factory recovers.
Measured on 60 unseen weeks (40 for closest deadline first), 200 orders a day, with breakdowns;
throwaway code, same choice of repairs for all; first number: % on time, then the score (2 h version):

| Deadline = arrival + … the work | Closest deadline first | Expert rule | Genetic algorithm |
|---|---|---|---|
| 2 to 6 times (calm) | 19%, 23.5 | 96.0%, 96.1 | 95.8%, 96.3 |
| 1.5 to 4 times (normal) | 8%, 11.4 | 92.2%, 92.8 | 92.1%, 93.8 |
| 1.5 to 3 times (hard) | 5%, 7.7 | 85.1%, 87.4 | 85.5%, 88.7 |

Decision:
- Normal days for training and the headline; calm and hard ones always reported beside them.
- 200 orders a day: 15 wait at opening, the others arrive at any minute until 22:00. Every model and
  colour is as likely. 10% are rush orders, due after 1.2 to 1.8 times the work.
- Deadlines count opening hours: 60 min of work, twice, asked at 23:00 is due at 09:00 the next day.
- Results are measured on weeks of 5 days in a row, followed by one day without new orders
  to finish what is left. Training may use shorter runs: a genetic algorithm trained on single days
  scored 91.9 to 93.6 on weeks, against 93.2 to 93.7 when trained on weeks.
Why: 200 orders use about 96% of the workers' time, so bad choices pile up: a simple rule goes
from 42% on time on one day to 8% over a week. A week is also what a planner lives with, and
the only length where a repair of 3 days means something.
Checked again with the real generator and limited space (D-030, test weeks): the expert rule has 93% on time on calm
weeks, 86% on normal, 77% on hard ones, and the genetic algorithm is ahead on all three. Normal weeks
stay the headline: neither too easy nor picked to win.
Rejected: calm days as the headline (the good methods are the closest there); an average of all
kinds (hard to read); single days only (large breakdowns would be pointless).
Consequences: + a clear difference between bad and good, honestly surrounded / − a week takes 5 times
longer to play than a day; the good methods are only 1 to 2 points apart · Revisit if: the
floor map (E12) makes normal weeks clearly harder or easier.

## D-029 · What the AI sees
Status: accepted · 2026-12-23 · Decided by: Claude (Leo handed over the choices of M1 and M2) · Resolves: Q7, Q9
Context: The genetic algorithm and the network choose from the same facts about each option. Measured
in throwaway code on 200 unseen weeks, two genetic algorithms for each list (the trial's expert rule: 94.0):

| The AI does not see | Score |
|---|---|
| nothing left out: 28 facts per job, 8 per repair | 95.6, 95.6 |
| 9 facts that looked weak | 95.5, 95.3 |
| 17 facts that looked weak | 94.8, 95.1 |
| queues, free and broken machines | 95.2, 95.0 |
| the repairs | 94.7, 94.7 |
| the worker | 94.2, 94.2 |
| the deadline | 88.3, 88.2 |
| the colours | 87.9, 87.9 |

Options: A) named facts, the full list  B) named facts, a short list  C) the raw state, the network finds its own facts
Decision: A, the same list for both. In a few groups, so that a choice can be explained in five words:
- Bike: time to spare, too late already, hours past the deadline, rush, work and steps left, length of
  this job, paused, and one "points per minute, more if pressing" like the expert rule.
- Worker: speed here, slower than the best free one, number of skills, work waiting at the other steps
  they know, time left in the shift.
- Colour: change needed, bikes waiting in the new and in the old colour, machines already in it.
- Floor: work waiting, pressing work, free workers and free machines at this step; work waiting, free and
  broken machines at the next one; all the work and all the late bikes.
- Repair: minutes of work, how long it has been broken, and the work waiting, pressing or still to come,
  free and broken machines at its step.
- Room (added with E04-S04, not in the table): places left before the next step, no place left, how full
  this step's area is, machines blocked until this bike or this repair makes room. Trained again without
  them, over 3 seeds, the genetic algorithm loses 0.4 to 0.7 points, and the expert rule, which got two
  marks for the same things, 0.7 to 0.9. In the code they stand with the floor and the repairs.
- Ways (E12-S06): time to spare is what is left after the work and the usual minutes of all the rides still to go, for the
  expert rule too. That is worth 0.24 ± 0.08 to the genetic algorithm (3 seeds) and 0.23 ± 0.11 to the expert rule (2 seeds).
  13 more facts about distance, room further on and carts were tried and not kept: all together, trained again, -0.02 ± 0.10; the
  best two alone, on fresh weeks, +0.06 ± 0.05 and +0.02 ± 0.05. Whether the network could use them is not known: finding out takes
  several trainings (D-032). When machines can be moved (E13), try the distance to the next step again.
- Each fact is divided by a fixed, round number (hours, tens of minutes, shares) and limited, so that most
  lie between -3 and 3. Time counts opening hours. The numbers stand beside the names, in one place.
- While training, all candidates of a generation play the same weeks, and the next one gets new weeks.
Why: every group is worth 0.5 to 8 points, and the 17 weakest facts together still 0.6. Names let the
website say why a choice was made. The same weeks for all: otherwise luck picks the winner; new weeks:
otherwise the AI learns those weeks by heart. Fixed scales: a trained network stays valid.
Rejected: B because it costs 0.2 to 0.6 points, and groups already make the list readable; C because it
needs far more training, cannot be explained and leaves no genetic algorithm to compare with.
Consequences: + one list, one code for both / − someone had to think of the facts; those that are equal
for all options (all the work, late bikes, time left in the shift) can only help the network · Revisit if: the network no longer
gains anything over the genetic algorithm, or a what-if (E07) needs something that is not in the list.

## D-030 · A factory with a map, limited room and a machine market
Status: accepted · 2026-12-23 · Decided by: Leo (the idea), Claude (how it is cut into stories)
Context: The expert rule already wins 95.1 of 100 points, so little is left for the network to win. Leo wants
a factory so complex that the network beats every simple rule, and wants to see the floor being managed.
Decision:
- A map where bikes travel and get stuck (E12), a market where the brain buys, moves and sells machines
  (E13), and a contest against the brain on screen (E14).
- Order, chosen by Leo: the floor is built in M3, before the website; the market too, before v1.0 (D-056).
- First step, measured and adopted (E04-S03, E04-S04): 2 bikes can wait per machine of a step, and a full area
  blocks the machine before it. The rule fixed beforehand: only if the network's lead clearly grows.
  Throwaway code, 300 unseen weeks, everybody tuned or trained again, one training each; scores:

  | Places per machine | Expert rule, sees full areas | Genetic algorithm | Network from nothing | Network's lead over the expert |
  |---|---|---|---|---|
  | no limit | 94.8 | 95.7 | 96.2 | +1.42 ± 0.11 |
  | 3 | 91.5 | 92.6 | 93.8 | +2.35 ± 0.24 |
  | **2** | 89.9 | 91.3 | 92.6 | **+2.68 ± 0.25** |

  Its lead over the genetic algorithm grows too, from 0.48 ± 0.10 to 1.36 ± 0.25. 2 and 3 are about equal for
  the network; 2 is easy to say and its jams are easy to see.
- In the real factory, on the official test weeks: expert rule 90.3, genetic algorithm 91.9 (+1.57 ± 0.28).
  Before the limit the expert rule had 95.1. The network's comes with E12-S07, in the final factory.
- How bikes travel, how exact the map is, who buys and with what money are decision stories, still open.
Why: rules look at one job at a time; with little room, a choice causes a jam three machines further, which is
where looking at the whole floor should pay. And a factory that rebuilds itself is worth watching.
Consequences: + a harder, more real problem and a stronger page / − v1.0 waits for about 6 more stories than D-019 planned; every new
rule of the floor means tuning, training and publishing again · Revisit if: the floor map is
built and is not worth looking at.
That trigger was first "E12-S01 shows that room and distance do not change who wins". It fired on 2026-12-24: limited
places made the lead grow, but travel does not (research_notes/floor). The map stays: Leo wants to see the floor being managed,
and with carts a good floor is worth 2.2 to 2.4 points more than the worst one, which the market (E13) needs.

## D-031 · The shape of the network: small and simple
Status: accepted · 2026-12-23 · Decided by: Claude (Leo handed over the choices of M1 and M2)
Context: At each choice the network gets a list of options of any length and must score each one.
Options: A) each option is read alone, then together with the average of the list  B) attention: every option
looks at every other one
Decision: A, with two layers of 16 units: about 1,200 numbers to learn.
Why: measured in throwaway code with limited space, learned from nothing, on 200 unseen weeks: A scored 92.2
in both of its trainings, B 92.5 in its only full one (+0.24 ± 0.18), at about twice the computing. One
training can't prove such a small lead, and less training matters more (D-032).
Rejected: B, also because it is more code to explain; 32 units, which did no better than 16 without the space limit.
Consequences: + quick to train, to run in a browser and to explain / − no picture of options that look at each
other · Revisit if: the network does not beat the genetic algorithm in E12-S07.

## D-032 · Train once, when the factory is final
Status: accepted · 2026-12-23 · Decided by: Leo
Context: Trial trainings kept Leo's computer at full load for hours, and each new rule of the floor (E12) makes
every trained AI worthless.
Options: A) train and judge in M2, then again after the floor  B) build everything first, train for real once
Decision: B. M2 ends with one short training that proves that the network learns from nothing. The floor comes
next (E12). Then one big training: 10 networks and 10 genetic algorithms (D-037), started once, then the test weeks,
then the website shows the result.
- No trainings to choose between options that are nearly equal: the simpler one wins.
- Said again by Leo on 2026-12-26, more strictly: the whole product first, website included, with no training at all on the way, not even a short
  one. Then Claude says that it is ready, and Leo starts the one training (E11-S05). Until then the network of E15-S04 stays published.
- Said again on 2026-12-27, after the one training of the night: all the rules of the factory first (stock, reputation, large machines, people, buying machines), then train.
- A training runs at low priority, and on as many cores as asked.
Why: the result that counts is the one on the final factory; all earlier ones are thrown away. Still 5 and not 1:
one network alone could be lucky.
Rejected: A, twice the work for numbers nobody will read.
Consequences: + hours saved, a usable computer / − whether the network beats the genetic algorithm is only known
in M3 · Revisit if: the short training does not beat the expert rule.

## D-034 · The same digits on every computer
Status: accepted · 2026-12-24 · Decided by: Claude (Leo handed over the choices of M2)
Context: `exp` and the logarithm came from each computer's own library; in the browser about 1 answer in 10 of
`exp` had another last digit. A last digit can change a choice, and a choice changes the rest of the week.
Decision: the Rust code takes them from the `libm` package everywhere, and the linter refuses the standard ones. The
network itself only adds and multiplies, and reads its options in a fixed order.
Why: the website must show the AI that was measured, not one that is almost the same. Checked by hand on 32 whole
weeks: 253,712 choices, the same in Python and in the browser version (on one Mac; not on Linux).
Consequences: + one result everywhere / − one more package; on 3 of 80 weeks the expert rule plays slightly
differently than before, with the same scores · Revisit if: a test finds a difference between two computers.

## D-035 · A few carts carry the bikes
Status: accepted · 2026-12-24 · Decided by: Claude (Leo handed over the choices of M3)
Context: On the map (E12) a bike must get from one machine to the next. Measured in throwaway code with the expert rule
on 400 tuning weeks (research_notes/floor); today, without travel, it scores 90.3.
Options: A) the way just takes time: 87.6  B) a few carts carry the bikes: 85.6 with 4  C) the worker pushes: 78.4
Decision: B, 4 carts.
- A cart carries one bike, or all those that leave a large machine together for the same step (Claude, E19-S01: 12 rides for one tunnel would only block the floor), and then waits where it unloaded. The nearest idle cart fetches the bike. A fixed rule does this: the
  brain does not choose for the carts (from E15-S12 on it sets their rules, D-052).
- A bike keeps a place in the next area before it leaves, and its machine is free at once. Without a free place it
  stays and blocks its machine, as today. Starting an order needs no ride: it is on paper.
- Whole minutes, rounded up. Carts drive on after closing until no bike with a kept place waits.
- The deadline counts the way: 1 minute per ride is part of the work that a customer is promised.
Why: carts can run out, which a visitor sees at once, and they give a place a value: a good floor is worth 2.2 to 2.4
points more than the worst one, against 0.7 when travel only takes time. A week takes only 4 to 9% longer to play. Without the way in
the deadlines everybody loses about 5 points for a promise nobody would make; with it 4 carts give 89.8.
Rejected: A, nothing to see or to run out of; C, workers are already the limit, so it drowns every other choice; the brain choosing for the
carts, because with enough of them the order is worth 0.2 to 0.3 points.
Consequences: + jams for real reasons, a reason to place machines well / − it does not make the clever methods win
by more; with 3 carts the factory suffers, with 2 it collapses · Revisit if: the market (E13) sells carts.
The number, checked in the real simulator (E12-S05, expert rule, 400 tuning weeks, 90.3 without carts):

| Carts | Score | Driving | At 40 m a minute instead of 60 |
|---|---|---|---|
| 3 | 89.4 | 75% | 82.7 |
| **4** | **90.3** | **53%** | **88.1** |
| 5 | 90.6 | 40% | 89.0 |
| 6 | 90.8 | 32% | 89.3 |

4 stays: busy enough to be seen, and no cliff beside it. Settled while building: beside a machine one finished bike can wait for its
cart. If the one before is still there, the bike stays on the machine and blocks it, although it has a place.

## D-036 · The map is a grid of squares of 6 metres
Status: accepted · 2026-12-24 · Decided by: Claude (Leo handed over the choices of M3)
Options: A) only distances between machines  B) a grid of squares  C) free positions in metres
Decision: B. A square is 6 x 6 m: a machine with its worker and a bike, or a waiting area, or an aisle, a door or a wall.
Distances follow the aisles, at 60 m a minute, the pace of somebody walking.
Why: the simulator, the brain and the visitor understand the same squares, and a machine can be moved with a
mouse. Finer squares would change nothing: distances wrong by up to 6 m at random moved the score by at most 0.16.
Rejected: A, nothing to draw and no reason why a machine doesn't fit; C, overlaps and turning machines become a project of their own.
Consequences: + easy to draw, check and rearrange / − all machines look equally large · Revisit if: the market (E13)
sells machines of different sizes.

## D-037 · How the final comparison is judged, fixed before the training
Status: accepted · 2026-12-24 · Decided by: Claude (Leo handed over the choices of M3), Leo (10 trainings of each, 2026-12-28)
Context: D-032 asks for one big training and one look at the test weeks. Whoever sees results first can always find a rule
that flatters them, so this entry is older than the results.
From the next big training on (E11-S05): 10 networks and 10 genetic algorithms, seeds 1 to 10, and 2.26 instead of 2.78 in the margin below (Student's t for 10). Why: with 5 the luck of a
training makes the margin wide, and a real difference can end as a tie. One training of the small factory took about 1.8 hours on 2026-12-27, so all 20 take about 36: several nights, and it can be stopped.
In the mega factory 3 of each, seeds 1 to 3, and 4.30 in the margin (Student's t for 3) (Leo, 2026-12-29, Q30). Why: a first idea of the luck of a training there too. One of each says nothing
about that luck. The margin will be wide, so the small factory carries the claim. Measured on 2026-12-29, these six take about 5 days with 8 cores, not the 35 hours that were
expected. So the small factory is trained first, and meanwhile the facts are worked out faster, with every choice the same; then the mega factory is measured again and trained, still
3 of each (Leo, 2026-12-29). Why: the small one keeps the Mac busy for a day anyway, and the methods learn the same in less time.
Also from the next one on (Claude, 2026-12-29, before any result): the claims are in profit a week, as D-046 made that the goal, with bikes on time beside it. There are three: network against
genetic algorithm, and each of them against the expert rule. The test weeks are 601 to 900, since 301 to 600 were played by the first one. Of 10, the lower of the two in the middle is published.
Decision (the numbers of the first one, E12-S07):
- Who: 5 networks and 5 genetic algorithms, seeds 1 to 5, and the expert rule as tuned. Every one of them counts, also a bad one.
- Same practice: both play 54,000 training weeks. For the genetic algorithm that is 150 generations instead of 60; no other
  setting changes. The network: 150 generations.
- The one that is published (website, data/): the middle of its 5 on normal tuning weeks 4701 to 5000, chosen before any test week.
- Then all of them play test weeks 301 to 600, normal, calm and hard, once. The headline is on normal weeks (D-028). Weeks 1 to 300
  have been played three times by older versions of the expert rule and the genetic algorithm, so fresh ones are cleaner.
- The claim compares the average of the 5 networks with the average of the 5 genetic algorithms, and with the expert rule. Its margin
  covers the luck of the weeks and of the training: √((1.96 × error of the weeks)² + (2.78 × error of the trainings)²), where
  the error of the trainings is √(spread² / 5) for each method that was trained 5 times, added as squares. 2.78 is Student's t
  for 5 trainings. A win or a loss needs a difference larger than that margin; anything else is a tie.
- Shown with it: all 10 scores and the 5 networks before they learned.
- No second training if the result disappoints. A bug that changes play is the only reason to start again, and is then told.
Why: the published network is a normal one, not a lucky one, and the test weeks choose nothing. The same practice removes the
easiest objection: until now the network had 2.5 times more.
Rejected: publishing the best (that is luck); choosing the middle on the test weeks (harmless, but then they choose something); the
margin of the weeks alone, as until now (it says nothing about the next training).
Consequences: + a result that can be defended / − about 3 hours of training, and a wide margin with only 5 trainings each ·
Revisit if: the factory changes again before the website is out.

## D-040 · The website: TypeScript, React and a canvas, on GitHub Pages
Status: accepted · 2026-12-24 · Decided by: Claude (Leo handed over the choices of M3)
Options: A) TypeScript + Svelte + canvas, on GitHub Pages  B) the same with React  C) a Python app (Streamlit) on a free server
Decision: B. React for the menus, buttons and panels; the factories are drawn on a canvas by plain TypeScript, without React.
- The Rust simulator runs in the visitor's browser (D-020). No server, no account, no cookies, no visitor counter.
- Few libraries: React, a build tool, and nothing for charts or state unless a story shows the need.
- It lives in `web/`. CI builds it on every PR and publishes it from main.
Why: this is a portfolio, and React is what recruiters ask for most. It costs little here, because the hard part, the
canvas, is the same with both. Pages is free and has nothing that can fall asleep.
Rejected: A, a little less code but fewer readers know it; C, it sleeps when nobody visits, can't draw 60 machines smoothly and would hide the Rust.
Consequences: + always on, free, fast / − a third language to check in CI · Revisit if: the page needs more than 3 seconds to start on a phone.

## D-041 · A what-if is a surprise for the same AI
Status: accepted · 2026-12-24 · Decided by: Claude (Leo handed over the choices of M3) · Resolves: Q12, Q13
Options: A) the same AI, which learns of the event when it happens  B) the AI trains again for each what-if
Decision: A, for every method alike. Nobody knows in the morning that a machine will break at 10:00 or that a worker goes home at noon.
Example: two of five welding machines break at 10:00. Until 09:59 both runs are the same, event for event; the difference is the cost of the event.
Why: it is the honest question, how today's brain copes with a surprise, and it answers at once on the website. Breakdowns are part of the
weeks the AI learned from (D-023), so it has met surprises.
Rejected: B, minutes of waiting, and it would answer another question, what the best possible brain could do.
Consequences: + instant, fair to all methods / − the AI may do badly on events it never met, like a missing worker; then the page says so ·
Revisit if: a factory with more or fewer machines for good is wanted (E13): that is a new factory, not a surprise.
Built (E07-S02): `bikefactory whatif --change "3 of 5 welding machines down for 4 hours"` costs $227 ± 100 a week with the expert rule and $198 ± 67 with the network; Wanda, the only mechanic in
the evening, ill for 5 days about $4,400 (20 runs). Choices of Claude, 2026-12-28:
- "Down for 4 hours" is exactly 4 hours, without our mechanic, and the bill of the repair is not counted: the boss asks what the lost hours cost.
- Whoever is ill is paid, whoever leaves is not. Extra rush orders come whatever the reputation is.
- If all mechanics leave, nothing is ever repaired. A real factory would call another firm.

## D-042 · v1.0 is the factory Leo has in mind
Status: accepted · 2026-12-24 · Decided by: Leo
Context: The page showed two small flat factories, always the same week, playing for points. Leo: too many icons, hard to see, feels
recorded, and the goal of a factory is money.
Options: A) finish v1.0 as planned, then change  B) turn now: 3D, money, changes of the layout and a training page belong to v1.0,
buying machines comes right after  C) everything before v1.0, the machine market too
Decision: B.
- The factory can change itself: convert a machine to another step, move one, refuse an order. Converting is one example; what
  is built is what a measurement shows to be worth it (E15-S01).
- More training must be worth it. In the big training the second half of the generations added 0.1 to 0.8 points: the network had
  little left to learn. More kinds of choices give it more.
Why: the next stories would have been built on a page and a goal that Leo does not want, then built again.
Rejected: A for that reason; C because nothing would be finished for a long time.
Consequences: + the project looks like its idea / − v1.0 comes later, and the final training is made once more (about 3 hours)
· Revisit if: E15-S01 finds no change that earns money.

## D-043 · One large factory in real 3D
Status: accepted · 2026-12-24 · Decided by: Leo (3D, one large factory), Claude (details) · Replaces D-038 (flat blueprint) and D-039 (two factories side by side)
Options: A) drawn at an angle, from a fixed place  B) real 3D that can be turned and zoomed
Decision: B, with one factory that fills the screen, and a shape of its own for each kind of machine.
- A switch changes who runs it, at the same minute of the same day: the simple rules, the expert rule, the genetic algorithm, the
  network, or the network after any round of its learning. The difference between two brains is told in numbers.
- What stays from before: a bike is bare metal until Paint, then it has its colour. Orange is only for trouble with room. No meaning by
  colour alone. "Closest deadline first" is a weak opponent, so whoever sees it also sees the expert rule's result.
- It must not feel recorded: a new made-up week with one click, played live in the browser.
- A phone or a computer without 3D gets the flat view that exists.
- Twelve made-up weeks from a pool of their own, `website`, drawn by Python as files; the first of a visit is chosen at random, good or bad for the
  network. Rejected: drawing the luck in Rust, which needs a second copy of Python's random numbers.
Why: beside each other, a machine was about 50 pixels wide, so it could only be an icon. A factory is a place, and one sees a place in 3D.
Rejected: A, lighter, but one can't look behind a machine, and drawing 30 machines by hand is no less work.
Consequences: + the first impression is a real factory / − one more library (Three.js), more to download, two views to keep right ·
Revisit if: it is not smooth on an ordinary laptop, or visitors can't tell what blocks what (E06-S09).

## D-045 · Which money is counted
Status: accepted, and what is paid whatever happens goes on until the last bike (D-067) · 2026-12-24 · Decided by: Leo (all the money, a late bike costs), Claude (the list and the numbers, Leo asked not to be waited for)
Options: A) only money that changes with the day  B) everything a factory pays, day by day  C) B, plus invoices paid late and loans
Decision: B, in two groups, because only the first one judges the brain.
- Changed by choices: the price of a finished bike, and more for a rush order; materials; a late penalty; paint thrown away at each colour
  change; energy of machines at work; repair parts; work after the end of a shift; later, conversions.
- Paid whatever happens: wages, rent, wear of the machines, insurance and office.
- Late penalty: 5% of the price for each working day late, at most half of the price (D-071). An order that is not finished when the run ends brings
  nothing, costs the highest penalty, and its materials are lost if work on it had begun.
- Size of the numbers: the factory sells to shops, so a bike leaves about a quarter of its price after materials. With good choices a week
  earns money, with bad ones it loses. All invented, in dollars, and the file says so.
- While a week plays on the page (E11-S06, Claude): wages and rent grow with every minute, a late penalty with each working day of lateness that begins, everything else counts when it happens, and
  the materials of a bike count when it is sold. Why: otherwise a week that ends at +$20,357 says -$14,068 on Wednesday, because the money stands in
  half-made bikes. The panel says how much is not counted yet. `bikefactory money` books materials when a bike is begun; the totals are the same.
Example: a bike sells for $600, its materials cost $450. On time it leaves $150. 2 working days late: 2 x $30 less, so $90. 5 days late: $0. 10 days
late or more: $300 less, a loss of $150.
Why: a thin margin and a real penalty make a late bike, wasted paint and a refused order real choices.
Rejected: A, can look profitable when it isn't; C, a project of its own. No tax and no loan interest: profit before tax is what is compared.
Consequences: + every choice has a price / − about 40 invented numbers · Revisit if: one cost decides everything, or changes nobody's choices.

## D-046 · The brain plays for profit
Status: accepted · 2026-12-24 · Decided by: Leo
Options: A) points for bikes on time, profit only reported  B) profit; a late bike costs money  C) train both and compare
Decision: B, for every method alike: the network, the genetic algorithm, and the expert rule is tuned for it. Bikes on time are always shown
beside it. The networks of E12-S07, which play for points, are measured in money once, so we see what the new goal changes.
Why: it is the real goal of a factory in one number, and it already contains the others: late bikes, wasted paint, too many orders.
Rejected: A, the brain would choose something expensive without knowing; C, twice the training for a question the old networks answer.
Consequences: + one goal that anybody understands / − all is trained again · Revisit if: the brain earns more in a way that nobody would accept, like letting cheap orders wait forever.
How it went (E15-S04, one short training each, 300 fresh tuning weeks):

| | Profit a week |
|---|---|
| Network of E12-S07, plays for points, accepts everything | -$4,500 |
| the same, the expert rule refuses and converts for it | $24,128 |
| Expert rule, tuned for profit | $21,541 |
| Network, learned for profit | $26,478 |
| Genetic algorithm, learned for profit | $26,968 (network -489 ± 304; on 300 other weeks -214 ± 409) |

So being allowed to refuse and convert brings about $28,600, and learning for profit $2,350 ± 345 more. No cheap bike waits 10 hours. The slider for
saving paint is gone (it was D-033): wasted paint is in the profit.

## D-047 · The headline: the network wins, by a little · accepted · 2026-12-24 · Decided by: Claude (rule fixed before in D-037) · Resolves: Q6 — "It beats the genetic algorithm by 0.70 ± 0.35 points and the expert rule by 2.40 ± 0.39; in calm weeks it only ties with the genetic algorithm." Why: that is what the test weeks say, and the tie belongs in the same sentence. Rejected: only the win. Revisit if: E11-S05 judges the brain that plays for profit; its result then becomes the headline.

## D-048 · The brain may refuse an order and convert a machine, but not move one
Status: accepted, but refusing ends with E18-S09 (D-061), and which machines with E15-S10 (D-074) · 2026-12-24 · Decided by: Claude (Leo asked for changes of the factory that earn money, and not to be waited for)
Context: D-042 asks to build only changes that a measurement shows to be worth it. Measured in throwaway code (research_notes/layout), 300
normal tuning weeks, simple rules by hand on top of the published network, which earns $8,540 a week (with 5% for each hour late; moving was measured before it):

| Change | More profit a week | Decision |
|---|---|---|
| Refuse an order when it arrives | +$5,283 ± 1,110 | built first (E15-S03) |
| Convert a machine to another step | +$3,105 ± 1,159 alone, +$1,255 ± 463 on top of refusing | built small (E15-S02) |
| Move a machine, even for free | +$86 ± 213, the best of 746 swaps | not built |

Decision:
- Refusing: yes or no when the order arrives. A no costs only the sale and wins 0 points, so nobody gets a better score by refusing the hard ones. On
  time counts accepted orders, and the refused ones always stand beside it.
- A network that never learned to refuse can't go on learning in this factory: a new one starts from nothing, as the project promises.
- Converting: 60 minutes of the mechanic and $400, inside two families: tables (Cut, Bend, Sand) and stations (Decals, Wheels, Drivetrain,
  Assemble, Test). It is only offered for a step that has fewer machines than usual, because one is broken for 12 opening hours or more or is
  lent away, and only one machine: from the step of its family that will be the least busy
  without it, among those with a machine free at that moment: waiting for one would cost the time to win. A step keeps at least one machine.
  (D-052 ends this narrowing with E15-S11.)
Example: week 5457, one of two test benches breaks on Tuesday at 21:23, until Friday. Waiting: the week loses $40,985. A decals table becomes a
test bench within the hour: it earns $13,609.
Why: large breakdowns ruin about 1 week in 11, and this is the cure. Any free choice of a conversion teaches "never": one picked by a throw of
dice costs $4,400 to $15,300, and neither of two short trainings came back from there.
Rejected: moving, because a ride takes 1 or 2 minutes wherever a machine stands; converting for good, every pair loses; Weld and Paint, a booth
can't become a bench. Which machine to buy (E13) is the change of the layout with the most to win.
Consequences: + the brain runs a business, not only a queue / − converting is rare, once in 3 to 7 weeks, so the page must show a week where it
happens · Revisit if: converting earns nothing any more once an express part can be bought (D-051).
How it went (E15-S04): the network learned by itself when to convert, +$1,665 ± 670 a week, and does it as well as the simple rule (-110 ± 127 on 600
weeks). So every method decides by itself.

## D-050 · The factory can do what a real one can, express parts first
Status: accepted · 2026-12-24 · Decided by: Leo (express parts yes, "be realistic for everything a factory could be able to do"), Claude (how) · Resolves: Q20
Context: Converting can't help when a paint booth breaks for days: with 200 orders and nothing refused that costs about $37,800, or $6,200 if the
part comes after 4 hours. (With 220 orders and refusing: about $12,700.)
Options: A) express parts after v1.0  B) express parts before v1.0, and nothing else  C) B, and measure what else a real factory does, then build
what is a real choice, before the final training
Decision: C.
- Express parts are built before v1.0 (E15-S06).
- E15-S07 measures the rest: overtime, temporary workers, another firm that does a step, servicing before a breakdown, a later delivery date. Built is
  what is right in some weeks and wrong in others. What always pays or never pays is no choice: it becomes part of the factory or stays out.
- Buying machines stays right after v1.0 (D-042, E13).
Why: Leo wants advice that would be useful in a real factory, and it is only that if the brain has the means of a real factory. More real choices also
make a longer training worth it (D-042).
Rejected: A, the network would have to be trained from nothing again; everything without measuring, moving a machine sounded good too and earned nothing.
Consequences: + more realistic, more to learn / − v1.0 comes later, and the final training waits for the last choice (D-032) · Revisit if: a new choice
earns less than its margin of error on top of the others.

## D-051 · Three more things the factory can do: an express part, a mechanic who stays, a mechanic called in
Status: accepted · 2026-12-25 · Decided by: Claude (Leo asked for the means of a real factory, D-050, and not to be waited for)
Context: E15-S07 measured nine things that real factories do, on top of refusing and converting (research_notes/choices, 600 tuning weeks that chose
nothing; a week earns $21,838 with the expert rule, $24,454 with the published network):

| | Expert rule | Network | |
|---|---|---|---|
| Express part, $1,500, there after 6 hours | +$284 ± 175 | +$264 ± 150 | a choice (E15-S06) |
| The mechanic finishes the repair he began | +$532 ± 234 | +$262 ± 209 | built as a rule (E15-S08), becomes a choice (D-052) |
| The other mechanic is called in, $216 | +$304 ± 185 | +$283 ± 125 | a choice (E15-S09) |
| All three | +$1,074 ± 287 | +$754 ± 246 | |

Decision: build these three before the final training, in this order. Not built: overtime (-$6,657 for 2 hours), Saturdays (-$7,619), temporary workers,
another firm, a repair firm (all lose); a later delivery date for less money (pays only if customers accept 5% off, and is asked 160 times a week);
servicing at a warning (always pays, so nothing to decide). The adviser (E15-S05) may name what does not pay.
Example: week 8543, a paint booth breaks on Wednesday until Saturday. Waiting: $10,630. With the express part it paints again on Thursday: $22,167.
Why: these are the ones that earn something. Overtime loses because an hour more brings $47 and costs $45: what is refused are the cheapest orders.
Rejected: a wear model, where servicing would matter: breakdowns would depend on the choices, so two methods would no longer meet the same bad luck.
Consequences: + answers to the breakdowns that converting can't cure / − small on average ($1 in 30), large in the weeks that matter; the express part
is asked so rarely that the network may not learn it (D-052: no rule steps in for it) · Revisit if: the prices of the bikes change (D-045), or on
top of the network of E15-S04 the three together bring nothing.
How it went: the express part (E15-S06, switched off until E11-S05 teaches it) brings the expert rule +$325 ± 158 a week and the network of E15-S04, with
the rule by hand, +$329 ± 164. It is asked 0.5 times a week. Hours won count only until the last day that brings orders closes: after that yes was never
right (28 of 346 questions). For Paint one yes brings about $4,900, for Test it costs $3,500.
The mechanic who stays (E15-S08, switched off until E11-S05) brings the expert rule +$729 ± 205 a week and the network +$318 ± 176. 4 hours at most: 6 earned
a little more, inside the margins, but would leave 10 hours of rest where the European Union asks for 11.
The mechanic called in (E15-S09, switched off too) brings the expert rule +$516 ± 180 a week and the network, with the rule by hand, +$222 ± 139; all three
together +$1,234 ± 272 and +$893 ± 240. A yes is right only a little more than half of the time.

## D-052 · The network takes every choice, no rule decides for it
Status: accepted · 2026-12-25 · Decided by: Leo (the principle), Claude (what follows from it) · Changes: D-021, D-035, D-048, D-051 · Resolves: Q22
Context: To make learning easier, rules had grown around the network: a mechanic always stays for the end of a repair, nobody asks about a van or a
second mechanic where a rule finds it useless, only one machine is offered for a conversion, and a rule by hand answers what a network never learned.
Options: A) rules narrow the choices and step in where the network is weak  B) the network gets the goal and the rules of the game, and takes every
choice itself
Decision: B.
- A rule of the game says what is possible and what it costs: shifts, 11 hours of rest, how long a repair takes, prices. It stays.
- A rule that says what is wise goes. The question is asked whenever the answer yes is possible, and "no" is always an answer.
- What a network never learned, it doesn't do. If it learns a choice badly, the page and the report say so. The cure is a better or longer training.
- Leo, on the two last things: the network also chooses whether a free worker starts a job at once or waits (D-021 let nobody wait). The carts
  drive by themselves, but the network sets their rules, for example "bikes from here are put there, not here, because it is faster" (E15-S12).
- Waiting on purpose (E15-S13, Claude, 2026-12-27) is one more answer beside the jobs and the repairs: start nothing more now. It counts until something
  changes, so a run always ends. That is enough to keep 4 people for a paint tunnel. A network needs more than 0.3 for this yes, not 0.1: with 0.1, 14 of 24
  new networks built nothing, with 0.3 it was 5 of 84. Whether they learn it, only the training can tell.
- The genetic algorithm gets the same questions. The expert rule stays a rule: it is the opponent.
- A step may lose its last machine to a conversion (Claude, 2026-12-26): it is possible, so it is the network's choice. The published methods only
  learned the narrow question of D-048, so until E11-S05 they answer only that one.
- A new network starts at 0 for conversions and paid help (Claude, 2026-12-26): that is a no, and a small change can already make it a yes. Random numbers
  there cost $128,934 a week, 0 costs the same as never converting ($2,286). A lean to no was tried first: it could hardly be unlearned.
Example: 16:00, 20 minutes of a repair are left. Until now the mechanic stayed, always. Now the network is asked: pay $18, or leave it to the next one?
Why: Leo wants a brain that gets only an objective and how to play the game, and finds its own ways to earn money. With rules on top nobody can say
what the network found by itself.
Rejected: A, it earns more after a short training, but part of the skill is ours and not the network's; the network choosing each single ride of a
cart: many more questions in each week for little.
Consequences: + everything the network does is its own / − harder to learn: a conversion by dice costs $4,400 to $15,300, and two short trainings
learned "never" from that (D-048); the profit may be lower at first · Revisit if: Leo wants it.

## D-053 · The factory is too complex for an expert rule to get everything right
Status: accepted · 2026-12-26 · Decided by: Leo (the goal), Claude (how it is checked)
Context: The network should be better than the expert rule. That is only possible if the factory asks for decisions that a rule can't always get right.
Options: A) take the factory as it is and see in the final training who wins  B) make sure before the training that there is enough to win
Decision: B.
- Before the big training, a slow player that looks ahead in made-up futures must earn more than the expert rule, by more than the margin of error
  (E15-S10). It shows for which choices the rule is wrong. If it finds too little, the factory gets more real choices first.
- Complexity comes from what real factories do (D-050), never from something built to trip the rule.
- The expert rule stays as good as we can make it, and is tuned for every new choice. All this is measured on tuning weeks, never on test weeks.
Why: Leo wants the network to win because it decides better, where an expert rule can't take all the right decisions.
Rejected: A, after hours of training we could learn that there was nothing to win.
Consequences: + a win means something / − no guarantee: that there is something to win does not say that the network finds it. The report says what
happened, also a tie or a loss. The genetic algorithm meets the same factory, and was ahead of the network in the last short training (D-046)
· Revisit if: the slow player finds nothing to win over the expert rule.
First measured in E15-S11, tuning weeks, most to win over the expert rule's own answers: mechanic stays +$66 ± 68 a week, van -$15 ± 120, call
+$99 ± 127, conversion +$379 ± 291. So these leave little room. Letting workers wait is worth much more, but also to the rule: with a simple rule for
waiting it earns +$5,659 ± 294 (600 fresh weeks) and ties with the published network (network -$571 ± 353), which can't wait.
(Built in E15-S14, with the orders of D-061: +$4,088 ± 162.) So the expert rule may
wait too (E15-S14), and the check in E15-S10 is made against that stronger rule.

## D-055 · Trainings run in the browser, on the website
Status: accepted · 2026-12-26 · Decided by: Leo (in the website if it is as fast as on the Mac), Claude (how) · Replaces D-044 (on the own computer)
Context: Whoever describes a factory must be able to train for it at once, without installing anything.
Options: A) on the own computer, the website shows trainings made before  B) in the visitor's browser
Decision: B, because the measurement says so. The same 12 weeks, the same network, on an M3 with 8 cores, two runs each (ms a week):

| Cores | Chrome, as built today | Chrome, with SIMD | The Mac directly |
|---|---|---|---|
| 1 | 64 to 65 | 54 to 55 | 45 to 51 |
| 4 | 16.4 to 17.3 | 14.3 to 14.4 | 13.7 to 15.5 |
| 8 | 12.4 to 13.0 | 9.9 to 11.5 | 9.9 to 10.7 |

- The profit of all 12 weeks is the same to the dollar. SIMD are instructions that do several sums at once.
- A dashboard shows all of the training: the curve, what it has learned to do, and what it tries now. A training can be saved as a file, and a
  trained file can be opened on the site (Leo).
- Making up weeks and learning move from Python to Rust, so that the website and the terminal use the same code. A second copy in TypeScript
  was the other way; two copies drift apart. The weeks get other luck than today's, so this comes before the final training.
- `make studio` stays until the website can do what it does.
Why: nothing to install and no server, at the same speed.
Rejected: A, a visitor could only watch.
Consequences: + anybody can train / − a slow computer or a phone trains slowly, and there a trained file is opened instead · Revisit if: Safari or
Firefox is more than twice as slow as Chrome (not tried yet).

## D-056 · My factory: describe it, train, get advice, run it live
Status: accepted · 2026-12-26 · Decided by: Leo
Context: The page shows one factory that is always the same. Leo wants something that the boss of a bike factory would want to use at once.
Decision: the website becomes four steps, each with the real 3D factory beside it (Leo liked the prototype on 2026-12-26).
1. Factory: machines and their places, workers, orders a day, room, money to invest. A typical one is filled in; past orders are optional.
2. Train: every factory learns from nothing, never from the network of another one.
3. Advice: what to buy, sell, store, move or convert, with the extra profit, the margin of error and the weeks until it is paid back.
4. Run: the orders come in one by one, and the network runs against the other methods. Break something, and see the answer and its price.
- The machine market (E13) is therefore built before v1.0. The contest of a visitor against the brain (E14-S02) stays after it.
Why: buying and selling is the first thing a boss wants to know. A network from one factory would not work in a very different one.
Rejected: the market after v1.0, the advice would miss its best part; starting from a network trained elsewhere, quicker, but it fails where factories differ.
Consequences: + useful with one's own numbers / − v1.0 comes later, and each factory needs its own training, about 12 to 17 minutes on the M3
· Revisit if: visitors don't wait for the training.

## D-057 · No third player made of the network and the genetic algorithm
Status: accepted · 2026-12-26 · Decided by: Leo (the idea, and the check that could reject it), Claude (the rule, fixed before the run)
Context: Leo wanted to keep both and add a combination. 34 papers were read (research_notes/combination). The best candidate: the genetic algorithm
finds a sum of facts, the sum is copied into a network, and the network learns on from there.
Options: A) that one, as a third player, with a control  B) no third player
Decision: B. The network learned on from the published genetic algorithm for 50 generations. On 300 fresh tuning weeks its best generation earns
+$170 ± 299 more than its start: a tie, and the rule asked for a clear gain. The last generation has +$334 ± 210, but it was not the one that
counts, and on 300 other weeks it had only +$56. So the rule is not bent afterwards.
Why: if the network can't improve a finished sum, a half-finished one won't make it a winner. All good players end between $27,400 and $28,100 on these weeks:
what limits them is probably the factory, not the way of learning. New choices bring more: waiting on purpose is worth about $5,700 (D-053).
Rejected: A, 20 to 40 more trainings for a tie; trying other settings until one wins, that is luck.
Consequences: + hours of training saved, and an honest result to show / − one run with one setting: a small gain may have been missed ·
Revisit if: the network clearly loses against the genetic algorithm in the final training.

## D-058 · A machine is paid with the factory's own money
Status: accepted · 2026-12-26 · Decided by: Leo · Resolves: E13-S02
Context: something has to stop the factory from buying everything.
Options: A) a fixed budget in coins  B) the money of the factory  C) only the room limits it
Decision: B. A machine has a price in dollars, and its use is told as a boss would: more profit a week, and after how many weeks it is paid back.
Why: the profit is the one goal already (D-046), so a machine has to pay itself back, which is the question of a real factory.
Rejected: A, coins don't say if the factory makes a profit; C, buying is then always good until the floor is full.
Consequences: + one currency, and advice that a boss can check / − prices are invented examples until somebody types in real offers ·
Revisit if: visitors compete with the brain (E14-S02) and need the same start.

## D-059 · The machine to buy is found by trying each one
Status: accepted · 2026-12-26 · Decided by: Leo · Resolves: Q-E13-S01
Context: the advice has to name the best purchase. Measured in research_notes/machine-choice: there are 10 kinds of machines.
Options: A) try every purchase on the same weeks, keep the best, and try again with it  B) the genetic algorithm looks for whole sets of machines
C) the network buys too
Decision: A. A sale is tried in the same way. The genetic algorithm stays what it is, the opponent of the network.
Example: one more paint booth brings $2,574 ± 446 a week, a test bench $1,298 ± 331, a cutting table $274 ± 332, which is a tie. Both of the
first two together bring $3,915 ± 551, about their sum, so one after the other finds them.
Why: trying all 10 takes about a minute, and one sentence explains it. A cleverer search would find the same.
Rejected: B, more code for the same answer; C, a purchase pays off weeks later, which is very hard to learn.
Consequences: + simple, and each gain has its margin of error / − two machines that only help together could be missed; one pair was tried
· Revisit if: a larger catalogue makes trying everything slow, or a pair is found that is worth much more than its sum.
Built (E13-S04): the boss plans before a run what is bought, moved and sold on which day, in the terminal (`--change`), in the factory file (`planned_changes`) or by clicking on the page. No
method ever does it. Choices of Claude, 2026-12-28:
- The money to invest is a fixed amount, $50,000 in the small factory (invented). What the weeks earn doesn't add to it.
- A run pays the price and gets back what the machine is still worth at its end, by its share of the wear (D-045): a bench of $5,000 costs a month $310 (about $50 since D-076). A sale gives up that worth: a cutter sold
  for $18,000 costs $20,052, so a sale pays only after about 100 days (since D-076 after about 5 years, if nobody misses the machine), however short the run is. A new machine breaks down as often as an old one.
- Moving takes 2 opening hours for a bench and up to 40 for a paint booth (invented), and nobody of the factory is needed.
- The last machine that a sale leaves for a step stays with it: the genetic algorithm converted the last test bench, and every bike was stuck in 145 of 243 short runs.
Built (E13-S05): `bikefactory advice` says what to buy or sell first, in one sentence, with the margin of error and the weeks until it is paid back. Choices of Claude, 2026-12-28:
- 32 runs choose the best one and 64 others judge it, with every season as often. It stops at 4 changes: after more, whoever runs the factory has to learn it again first.
- A machine is there from the first day of a run, so a long delivery needs no long run. Its price counts by what it wears off, so everything hangs on how long a machine lasts: about 8 years (D-076).
- Today, with seasons and machines that last 8 years (D-076): with the expert rule a paint booth brings $1,706 ± 518 more a week and is paid back in 28 weeks, and nothing else pays. With the
  network, buy nothing (measured with the old wear). So who runs the
  factory does matter, other than in the first measurement: one asks with the method that one wants to work with.
- Runs have 3 weeks of orders, which says too little for a machine that bikes wait for: with 6 weeks the same booth brings $2,991 ± 1,206.

## D-060 · Each factory has its own network and its own genetic algorithm
Status: accepted · 2026-12-26 · Decided by: Leo, Claude (when to train again) · Resolves: Q24
Options: A) each factory learns from nothing  B) the network of the small factory runs all of them
Decision: A.
- A what-if (a broken machine, one machine more) is played by the network that the factory already has, even when the factory grows by it.
- A new factory, or one that grew a lot, is trained again. After each change the page compares the network with the expert rule on the same weeks, and says when training again is worth it.
Example: the published network learned with dates of a few hours. With dates of 5 to 10 working days it earns $122,000 in a run, the expert rule $160,000.
Why: the mega factory is so different that what one network learned does not help in the other one.
Rejected: B, see the example.
Consequences: + honest results for each factory / − one training more for each new factory · Revisit if: the network of one factory is as good in others.

## D-061 · Orders come in big batches, with a date in 14 to 21 days, and all are taken
Status: accepted · 2026-12-26 · Decided by: Leo (batches, dates, express, saying no is not realistic), Claude (the numbers) · Resolves: Q23 · Changes: D-010, D-028, D-048
Context: today each order is one bike, due a few hours later, so the network has to refuse 1 bike in 7. Leo: that is not realistic.
Options: A) take all, dates in days  B) a no is possible and costs money  C) as today
Decision: A.
- An order is 1 to 12 bikes of one model and one colour. 70% of the week's bikes arrive on Monday morning, the others at any moment.
- It is due in 14 to 21 days, which is 10 to 15 working days. 1 order in 10 is express, due in 7 to 14 days, and pays more. (Leo first said 7 to 14 and express in 1 to 3.)
- Nobody refuses an order. The network decides when to build what. A late bike costs its penalty, as today, and reputation (D-066).
- 250 bikes a day in the small factory instead of 220, until D-072 is switched on (E15-S10). It builds only about 210 (measured in E19-S02).
- Each bike still moves by itself through the factory.
Example: 8 blue City bikes, ordered on Monday, due on Thursday in two weeks. The network may paint them next Wednesday, together with other blue ones.
Why: that is how a factory works, and it gives the network a real decision: if changing colour cost nothing, a week would earn $13,282 ± 330 more (measured with 7 to 14 days).
Rejected: B, nobody knows what an annoyed customer costs; C, unrealistic.
Consequences: + simple rules, one kind of choice less / − all has to be trained again, and a run is slower until equal bikes count as one choice; sizes and dates are invented, no page gave the real ones
· Revisit if: it gets too easy. With 250 bikes a day even "closest deadline first" has everything on time (6 runs, research_notes/orders/later_dates.py), so the difficulty has to
come from colours, stock (D-065) and breakdowns; otherwise more bikes a day.

## D-062 · Two factories: a small one and a mega factory 5 times its size
Status: accepted · 2026-12-26 · Decided by: Leo (two sizes, 4 to 5 times, other machines), Claude (the numbers) · Changes: D-043 (one factory)
Options: A) twice the small one, with the same machines  B) 5 times, with the machines of really large factories  C) only the small one
Decision: B, and the small one stays. A switch chooses. The mega factory builds 1,250 bikes a day with robots and large machines (D-063), all with 3D models of their own. No assembly lines (Leo).
Why: the difference has to be big: a small company, and one that builds bikes almost on a chain. Gazelle aims at 1,000 a day, so the size exists (research_notes/mega-factory).
Rejected: A, it was tried in the prototype and looks like the same factory again.
Consequences: + shows that it works for very different companies / − new machines in the simulator (Q25) and in 3D, and a training that may take a night · Revisit if: training it takes longer than a night.
Built (E19-S02): 32 machines, 120 workers, data/mega-factory.json. It keeps up with 1,250 bikes a day and not with 1,500. One training of the network would take about 8 hours
(an estimate), so E19-S04 makes it quicker first.

## D-063 · A machine has a list of steps and three numbers
Status: accepted · 2026-12-26 · Decided by: Leo (no lines, large machines, some do two things), Claude (the rest, handed over by Leo) · Resolves: Q25 · Changes: D-062
Options: A) each machine says which steps it does, for how many bikes at once, in how many minutes and with how many people  B) every station of an assembly line is a machine
C) a large machine is only a faster small one
Decision: A.
- Several steps: either it does them in one go, like a tube machine that cuts and then bends, or one of them at a time.
- Several bikes: they start and end together. In a paint tunnel they all have the same colour.
- Several people: they all stay until the job ends, and the slowest sets the speed.
- The method chooses who comes, which bikes go in and when it starts (D-052). Whoever never learned it fills the machine up.
- If it breaks, each bike keeps the share of the job that is left (D-022), also on another machine that does the same steps. A job about more or fewer steps begins again.
- A large machine is never converted, and nothing becomes one. The ordinary machines beside it still can be (D-048).
Example: a paint tunnel takes 12 frames of one colour, 9 minutes, 2 people. A table of the small factory is 1 step, 1 bike, 1 person, and plays as before.
Why: one rule for both factories, and numbers that a boss knows about each machine.
Rejected: B, 81 stations to follow, and very slow to train; C, it never works on several bikes.
Consequences: + any factory can be described / − choosing which bikes go in together is a new kind of choice · Revisit if: the choice of the bikes makes a training too slow.

## D-064 · What if somebody is ill or leaves, and no list of the worst people
Status: accepted · 2026-12-26 · Decided by: Leo · Resolves: Q26 · Replaces: D-054 (illness only after v1.0)
Options: A) what each person can do, how fast, and what happens without them  B) A, and a list of the worst people to let go  C) only skills and speeds
Decision: A.
- The page asks "What if Noah is ill this week?" and "What if Noah leaves?", and shows the profit, the late orders, who can take over, and whom to teach.
- How much somebody matters is calculated, but never shown as a score or a ranking of people. The page speaks of steps that only one or two people know.
- Speeds are learned from finished jobs (E20). They are used to give out work, not to judge.
Example: without Noah a week earns $105,212 ± 7,042 less, because only one other person can sand in the evening. The advice: teach a third one.
Why: the best people are not only the fastest, and a ranking would not be ethical (Leo).
Rejected: B, it would point at the wrong people, and in the European Union it is a high-risk AI; C, the boss would not see the danger.
Consequences: + useful before it hurts / − the page must choose its words well · Revisit if: Leo wants people to plan the team themselves (E10).

## D-065 · Material is bought in advance and stands in a warehouse
Status: accepted · 2026-12-26 · Decided by: Leo (stock, delivery times, express, a warehouse with a limit in m³), Claude (the numbers)
Options: A) 10 kinds of material with a place in m³ and a delivery time  B) every screw  C) material is always there, as today
Decision: A.
- Each step uses up what it needs when a job starts. If it isn't there, the job can't start.
- Every morning the network says for each material how much to buy, normal or express: nothing, or enough for some days. What does not fit any more can't be bought.
- Who buys badly pays for it (Leo, 2026-12-27): nobody steps in for a network that learned to buy, or tells it what is wise. If the paint runs out, bikes
  stand still and money is lost. Learning to look ahead is its job.
- The game asks first about the material that covers the smallest share of the days until a normal delivery, so that the last room in the warehouse goes to it
  (Claude, E21-S03). Before, wheels took the room of the paint, which needs almost none.
- It is paid when it is bought. Express costs 30% more. What is left or on its way at the end of a run counts with the normal price: an express purchase that
  nobody needed is lost money.

| Material | For | Normal | Express | Place for one bike |
|---|---|---|---|---|
| Tubes | Cut | 6 working days | 2 | 0.02 m³ |
| Paint, 5 colours | Paint | 2 | 1 | 0.001 m³ |
| Wheel parts with tyres | Wheels | 8 | 2 | 0.07 m³ |
| Drivetrain | Drivetrain | 10 | 3 | 0.01 m³ |
| Saddle, brakes, handlebar and small parts | Assemble | 5 | 2 | 0.03 m³ |
| Motor and battery, only for e-bikes | Assemble | 10 | 3 | 0.02 m³ |

- The warehouse of the small factory holds 240 m³. A week of 1,250 bikes needs about 165 m³, so it is full after a week and a half. (First 300: with good days to buy for, that
  cost nothing any more, E21-S01.)
Example: the drivetrains run out on Friday. Normal ones come in two weeks, too late for an order due next Thursday. Express ones come on Wednesday and cost 30% more.
Why: a real factory lives with this, and buying too early, too late or too much are three different mistakes.
Built: E21-S01, S03, S04. On the page "lasts 4 days" looks at the use of the last 5 working days, and "full" counts what is there, not what is on its way. (Claude, 2026-12-28)
Where from: paint from stock the next day (Thermaset), tubes in 8 days (TW Metals), a drivetrain in about two weeks (a guide about Shimano), 30% for the hurry (D-051); all read in summaries of
search results. The other times and all m³ are invented; a whole boxed bike takes 0.25 m³.
Rejected: B, nobody could follow it; C, not realistic.
Consequences: + buying becomes part of the brain's job / − a new kind of choice whose result shows days later, which is hard to learn · Revisit if: a simple rule buys as well as the network. Then we say so.

## D-066 · Late orders cost reputation, and with it future orders
Status: accepted · 2026-12-26 · Decided by: Leo (late costs money and reputation, less reputation means fewer orders), Claude (the numbers)
Options: A) one number from 0 to 100% that decides how many orders come  B) every shop remembers by itself  C) only money, as today
Decision: A.
- It starts at 100%. Each late bike takes off the same: a quarter of 100 points, divided by the bikes of a usual week (0.02 points in the small factory). After a week without a late one it
  rises by 2 points. Next week's orders follow it. (First: divided by the bikes due in that week. With few bikes due, one late bike cost 12 times more, and in a run with too many orders
  it paid to be late on purpose early, because fewer orders came: +$126,322 ± 100,070 a run, stock on, 8 of 8 runs.)
- Each order has a number between 0 and 100 drawn before the run. It only comes if the reputation is at least that high. So every method meets the same orders with the same luck, and loses
  only those that it deserves to lose.
- A bike counts in the week in which it was due: late if it was not out by then. The days after the last order count too. (Claude, 2026-12-27, tell Leo)
- Orders are due in 2 to 3 weeks, so in a run of 3 weeks most of the harm comes after the end. The run therefore also pays for the customers that will still be missing from the first week without orders until the
  reputation is back at 100%, at what an average bike leaves after its material. Without this, being late would cost no customers in a run, and nobody would learn to avoid it. (Claude, same day)
Example: 250 bikes, 20% of a usual week, were late, so the reputation falls from 100 to 95%. Next week 1,250 bikes become about 1,190. A bike leaves about $150 after its material, so that costs about $9,500 a week
until it is back, on top of the penalties.
Why: a customer who waits too long goes somewhere else. In one study about a quarter of the customers never ordered again after one late delivery ("The Cost of Being Late", read in a search result).
Rejected: B, more to explain for the same effect; C, being late would be too cheap.
Resolves: Q32 · 2027-01-02, Leo: in the long runs with a director it rises by 6 points in a good week, so a bad high season heals in about 4 months and not in a year. With 2, no factory of a fixed size earned money over a year
(12 of 12 runs); opened for 200 bikes a day it lost $13,368 a week, and with 6 it earns $528 (4 runs). The 3-week runs keep 2, so the published networks stay right. Rejected: keep 2, the director would mostly learn to stay small; lower costs, that hides the problem.
Consequences: + late orders hurt for weeks, as in reality / − runs have to last several weeks to feel it, and training gets slower · Revisit if: nobody is ever late.

## D-067 · Wages and rent go on until the last bike, and three more things for learning with dates in weeks
Status: accepted · 2026-12-27 · Decided by: Claude (Leo asleep, asked for one complete training in the night; tell Leo) · Changes: D-045
Context: a run is 3 weeks of orders and then up to 11 working days to finish. A fifth of the bikes is finished in those days, and they cost nothing.
Options: A) those days are free, as before  B) wages, rent and the rest go on until the last bike, by the minute  C) the run stops with the last week and half-made bikes count something
Decision: B. And for the learners:
- They see how many bikes of the same colour are on their way to Paint, for every job before it.
- In a lesson of the network a change counts by its place among the others, not by its dollars: a few disasters made 98% of a lesson.
- "Convert this machine" needs more than 0.1 and not only more than 0. A new network gave 0 to everything, converted without end, and learned nothing.
Example: a method that needs 5 days after the last order pays $22,976 for each of them. Before, being slow was free: the published network earned $56,604 a week, and with these costs $18,310.
Why: a boss pays people until the work is done, and the network would have learned that time costs nothing.
Rejected: A, see the example; C, somebody has to say what half a bike is worth.
Consequences: + being quick pays / − one bike that is late at the very end costs a whole factory's wages · Revisit if: a run can go on from a factory that is full, so that it needs no end.

## D-068 · All the rules of the business are in Rust
Status: accepted · 2026-12-27 · Decided by: Leo · Changes: D-020
Context: the simulator is in Rust, but Python still decides what a valid factory is, what a bike needs and costs, and who can do what. The website can't use Python.
Options: A) move the rest to Rust, step by step  B) leave it, and write the checks again for the website  C) all of it in Java, C# or Kotlin, which are made for objects
Decision: A, and at the end nothing of the business is left in another language (E18-S11).
- Rust: factory, machines, people, orders, stock, money, reputation, the methods and what they learn. New rules are written there from the start.
- Python: files, commands, reports and charts. TypeScript: what one sees and clicks. Both ask Rust.
- One rule has one place, with the words that a boss of a bike factory uses.
Example: "a step without a machine" is found by the same Rust code when Leo loads a file and when a visitor takes a machine away on the page.
Why: a rule that is written twice will differ one day, and the page needs these rules (E18-S04). Good design for a business comes from its words and one place for each rule, not from classes.
Rejected: B, the same rules twice; C, a third language and the simulator again, for nothing that a visitor sees.
Consequences: + one truth for terminal and website / − more Rust for Leo to read · Revisit if: Rust slows the stories down more than it helps.

## D-069 · People teach each other
Status: accepted · 2026-12-27 · Decided by: Leo (the rule, and that the network and the genetic algorithm find out by themselves), Claude (the numbers)
Options: A) a lesson is a real job done by two people, slower  B) a course: somebody is away for a day and then knows it  C) what people know never changes, as today
Decision: A.
- Each person knows some machines. Somebody who knows a machine can show it to somebody of the same shift who doesn't. For 20 jobs of that step they work together, and each of these jobs
  takes half as long again.
- Then the learner may do it alone: at first at 0.7 of the usual speed, and at the usual speed after 100 more jobs.
- Who teaches whom, what and when is a choice of the network and of the genetic algorithm (D-052). Nobody tells them when it is wise.
Example: only two people of each shift can sand. Noah shows it to Nora on a quiet day: 20 frames take longer, and both can't do anything else. A week later Noah is ill, and Nora sands.
Why: that is how it goes in a real factory: a lesson costs time today and helps later.
Rejected: B, nothing gets done in it, and small factories learn at the machine; C, the danger of D-064 could be seen but never solved.
Where from: the numbers are invented, no page gave real ones; that work gets slower for a while is known.
Consequences: + the brain can make the team stronger / − a cost now for a gain much later is hard to learn, and in a run without ill people a lesson brings nothing (+$111 ± 298 a week,
research_notes/people) · Revisit if: after the training nobody ever teaches, although people are ill by chance (D-070).
Built, part 1 (E20-S03): the rule, on only in data/factory-with-lessons.json. A lesson is a whole job that somebody learns along with: 20 of them, each job 50% longer, then alone at 0.7 of the usual speed, up to
1.0 after 100 jobs. All four numbers are invented. Only within a shift, not at large machines, and nobody learns to be a mechanic. A player made by hand who teaches one more person to sand in each shift earns
$1,650 ± 287 a week more.
Built, part 2: the network and the genetic algorithm find out by themselves whom to teach, from ten facts. In the tiny factory 5 of 5 genetic algorithms and 6 of 12 networks did. In the full one, with the expert
rule for everything else, 2 of 4 trainings did and earned $2,242 ± 498 and $2,146 ± 470 a week more, with one more person to sand in each shift and one to bend. The others teach nobody.
Learned: the question comes about 21,000 times in a run, so it needs a clear yes. When any sum above 0 was one, all 48 random starts taught too much and lost $24,125 ± 4,057 a week.

## D-070 · People are ill by chance during a run
Status: accepted · 2026-12-27 · Decided by: Leo (yes), Claude (the numbers) · Resolves: Q27 · Changes: D-064 (illness was only a what-if)
Options: A) yes, like breakdowns  B) no, only as a what-if of the visitor
Decision: A.
- Everybody is ill about 7 days a year, for 1 to 5 working days each time. With 40 people about one is missing each day. It is drawn before the run, so every method meets the same.
- One hears it in the morning of the first day, and not how long it will last. The wage is paid.
- The what-if of D-064 stays: there the visitor says who is ill.
Example: Noah is ill on Tuesday. Only Martin can sand in the evening, unless somebody was taught before (D-069).
Why: it happens in every factory, and without it a lesson only costs, so the brain would learn never to teach.
Rejected: B, see the Why.
Where from: manual workers in British industry had 6.8 days in 2018 (Make UK, read in a search result). The 1 to 5 days are invented.
Consequences: + the brain has to keep the factory strong / − runs differ more, so a comparison needs more of them · Revisit if: the margins of error get too wide to say who is better.
Built (E20-S04), choices of Claude, 2026-12-28: mechanics are never ill, because each shift of the small factory has only one and a real factory makes sure that somebody takes over; both shifts are
known at 08:00; the report says who was missing on which days, without any total for a person (D-064). An ill seasonal person who was asked for is paid too.

## D-071 · A late bike costs 5% of its price for each working day
Status: accepted · 2026-12-27 · Decided by: Leo (5% a working day, at most 50%), Claude (a day begun counts whole) · Changes: D-045 · Replaces: D-049 (5% an hour; its 220 orders a day were replaced by D-061)
Options: A) 5% for each opening hour, at most half, as before  B) 5% for each working day, at most half
Decision: B. A working day of lateness is one day of opening hours after the deadline, and one that has begun counts whole.
Example: a City bike costs the shop $320 and leaves $80. A day late it leaves $64, five days late nothing, and from ten days on the factory loses $80.
Why: orders are due in weeks (D-061). By the hour, the most was reached in less than a day, and after that nobody had a reason to finish the bike soon.
Rejected: A, see the Why.
Consequences: + a late bike is worth finishing for two weeks / − a short delay hurts less; the reputation (D-066) punishes it · Revisit if: a trained method is late on purpose because it is cheap.

## D-072 · Orders go up and down, like in real life
Status: accepted · 2026-12-27 · Decided by: Leo (fewer orders, not constant, realistic), Claude (the numbers) · Changes: D-061 (250 a day, the same every week), D-062 (1,250 ordered a day)
Context: every week brought exactly the same number of bikes, and more than the small factory can build. So buying material was the same every week, and an order never failed to come.
Options: A) fewer bikes, still the same every week  B) seasons and chance around an average that the factory can build  C) the real orders of a company
Decision: B.
- On average 200 bikes a day in the small factory, 1,000 in the mega factory. The season is drawn for each run and makes it 60% to 140% of that. Each week adds up to 15% more or less.
- What is asked for changes too: in a week some models are asked for up to twice as often as usual, others half as often. So no week needs the same material as the last one.
- It is all drawn before the run, so every method meets the same orders. A method knows the season and the orders that have come, never those that will come.
- A quiet season must still earn money when the factory is run well (Leo, 2026-12-28). How: D-073.
- Nobody sells a machine for a quiet season to buy it back for a busy one: too much effort, and no real factory does it (Leo, 2026-12-28). A machine is bought or sold only if that pays
  over all seasons (D-059). Working with fewer people can be right in a quiet one. The advice says how many a step and a shift need, never who has to go (D-064).
- Whatever a method does must be a good choice in a real factory too (Leo, 2026-12-28). An action that only pays in the simulator is a wrong rule or a wrong price, and is corrected before the big training.
Example: spring at 130%: a week brings about 1,300 bikes, and the small factory builds about 1,050. The pile grows, and dates in 2 to 3 weeks give time. In winter at 70% it brings 700, and
people stand around.
Why: Leo wants it as in real life. With the same orders every week a network learns one answer by heart, and neither buying ahead nor selling a machine is a real question.
Rejected: A, buying stays the same every week; C, there are none, but a visitor can type in their own later (E18-S04).
Where from: in the shops of the United States June brings 14% of a year's bikes for adults (PeopleForBikes, 2022 and 2023), where 8% would be a usual month, and January 3 to 5% (a shopping
site, weak). A factory feels it less than a shop: the numbers here are invented.
Consequences: + buying and the size of the factory become real choices / − runs differ more, so comparisons need more of them · Revisit if: the margins of error get too wide to say who is better.
Built (E21-S06): switched off in data/factory.json until the big training (E15-S10), and on in data/factory-with-seasons.json and data/mega-factory-with-seasons.json. A method also knows how many
days can bring orders, never that the last of them happen to bring none. On tuning runs a quiet season costs money in both factories, about $20,000 a week in the small one, whoever runs it.
The mega factory loses about $16,000 a week on average with 1,000 a day (12 runs, wide margins): it was built for 1,250, and making it smaller is for the method to learn.
The simple rule and the expert rule never buy for less than a usual day: what is left over costs nothing (D-065), and buying for exactly a quiet season lost $6,000 a week.

## D-073 · Some people are seasonal, so a quiet season earns money too
Status: accepted · 2026-12-28 · Decided by: Leo (a quiet season earns money, option A), Claude (the numbers and the details) · Resolves: Q28 · Changes: D-072
Context: in a quiet season the small factory lost about $20,000 a week, whoever ran it. All 40 workers are paid, and rent, wear and office ($64,000 a week) were set for 220 orders a day, not 200.
Options: A) some people are seasonal, and the fixed costs fit the size of the factory  B) only lower fixed costs  C) shallower seasons, 80% to 120%
Decision: A.
- About 8 of the 40 workers are seasonal, and the same share in the mega factory. They cost a little more an hour, and only in the weeks they come.
- Before each week the method says how many come, for each shift. It is known a week ahead, so nobody is called or sent home on the same day. Who comes follows the order in the factory file: the method never picks a person (D-064).
- The fixed costs go down to about $45,000 a week in the small factory, and in the same way in the mega factory. The exact amounts come from the measurement of the story.
Example: at 72% of the usual orders the 40 people lose $17,800 a week and 32 lose $6,900 (8 tuning runs, about ± 5,000). With $19,000 less of fixed costs that is about $12,000 earned.
Why: a real factory survives its quiet months, or it closes. Seasonal people are how such factories do it, not selling machines. And how many people to ask for is a real choice to learn.
Rejected: B, it only just breaks even and people stand around; C, buying and planning would be nearly the same every week.
Consequences: + a quiet season is worth playing, and the advice on people has a base / − one more choice to learn, and published numbers change with the big training · Revisit if: a trained method always asks for everybody or nobody.
Built, part 1 (E20-S05): on only in the two example files with seasons, 8 of 40 and 24 of 120 people, $33 an hour. On Monday the method answers for the week after, so nobody is called from one
day to the next. The fixed costs of a day are $9,000 (was $12,800) and $40,800 in the mega factory (was $73,200): seasonal people alone save at most $10,560 a week in the small one, not enough.
With the expert rule on tuning runs a quiet week (under 87% of the usual orders) earns $11,731 ± 2,282, in the mega factory $29,431 ± 14,984, and a usual one 5.8% and 7.2% of its sales. Seasons
under 70% only break even. Checked on 24 fresh quiet runs: $13,976 ± 4,990 a week.
The simple rules reckon that people work 90% of the time.
Built, part 2: the network and the genetic algorithm learn how many come, from nine facts, and begin with everybody. Those of today never learned it, so for them everybody comes until the big
training. Whoever was promised a week is paid all of it, also if the last bike is finished on its Tuesday (changes D-067 for them): without it, asking everybody for the weeks after the last
orders was nearly free. With whole weeks paid, asking everybody always costs $13,329 ± 1,169 a week more in a quiet season (24 fresh runs) and $3,884 ± 424 in a busy one.
Learned: the network sent everybody home for good in 5 of 6 tiny trainings, because fewer than nobody can't come and all its copies then answered the same. 5% of what it knows about them melts
away in each generation now, and all 12 seeds tried find the way back. Only the big training shows whether that works in the real factories.

## D-074 · Only simple benches can become another one
Status: accepted · 2026-12-28 · Decided by: Leo (realistic, a table can be used again), Claude (which ones) · Resolves: Q29 · Changes: D-048
Context: a mechanic turned any machine of a family into another one in 1 hour for $400. So a decals table ($3,000) became a wheel machine ($25,000), and a tube cutter a bender.
Options: A) only simple benches  B) all as before, but the difference in price is paid too  C) as before
Decision: A. The decals table, the gear bench and the assembly bench can become each other: a table, with other tools and jigs on it. Everything else stays what it is, also the test bench,
because it has rollers that measure brakes and motor. Whoever needs one more of those buys it (D-058). It is turned on with the big training (E15-S10), because the published methods learned with
the old rule.
Example: two assembly benches are broken until Friday. A gear bench gets their tools within the hour. A broken test bench needs an express part or a mechanic who is called in (D-051).
Why: whatever a method does must be a good choice in a real factory (D-072), and nobody turns a cutter into a bender.
Rejected: B, one could still make a bender out of a cutter; C, see the Why.
Consequences: + every conversion is one that a boss would do / − it cures fewer breakdowns, so a broken test bench hurts more · Revisit if: a trained method never converts anything.

## D-075 · One rule for the carts: may a finished bike wait beside its machine?
Status: accepted · 2026-12-29 · Decided by: Leo (the network sets the rules of the carts, D-052), Claude (which rule, and how often) · Changes: D-035
Context: E15-S12 was to give the network several rules for the carts. Each one was measured first in throwaway code (research_notes/carts), in both factories.
Options: A) all rules: which bike is fetched first, putting bikes into another area, waiting beside the machine  B) only the last one, asked on Mondays  C) only the last one, asked every morning
Decision: C.
- When the area before the next step is full, a finished bike stays on its machine today and blocks it. With a yes it waits beside the machine, which goes on. There is room for as many bikes as the
  machine works on at once.
- It is asked every morning for the whole factory, like buying. The genetic algorithm gets the same question; the expert rule gets it as a setting. What nobody learned is a no.
- Switched off in data/factory.json, on in an example file.
Example, a week with seasons: in the small factory yes brings the expert rule $1,028 ± 230 and the network $534 ± 119. In the mega factory it costs the expert rule $8,118 ± 2,651.
Why: it is a real choice, good in one factory and bad in the other, so there is something to learn. Leo wants the rules to change during the week, so every morning, although changing it from day to day
brought nothing in the measurement.
Rejected: A, the order of fetching brings nothing even with 5 times the carts, and bikes in another area lose money (up to a standstill); B, it saves four questions a week and gives up what Leo asked for.
Consequences: + one sentence says which rule holds today / − not the many rules that Leo had in mind · Revisit if: after the big training it brings the network less than about $200 a week.

## D-076 · A machine lasts about 8 years
Status: accepted · 2026-12-29 · Decided by: Leo · Resolves: Q31
Context: the wear was an invented amount a day. It meant that a machine is worth nothing after 64 weeks in the small factory with seasons, so the advice hardly ever said "buy" and a sale looked too good.
Options: A) 8 years, and what is taken off goes to insurance and office  B) 8 years, and the factory simply earns more  C) as it was
Decision: A. All machines together lose their price as new in 2,000 working days: $320 a day in the small factory (was $2,000), $3,400 in the mega factory (was $16,000). Insurance and office get the rest.
Example: a bench of $5,000 loses $2.50 a day, about $13 a week, and no longer $79.
Why: real machines last many years, and advice is only worth something if a boss finds it right. The profit of a week stays the same, so nothing that was measured in profit changes.
Rejected: B, every published number would change for no better choice; C, careful advice, but not what a real boss knows.
Consequences: + buying a good machine pays / − insurance and office are now an invented rest. In the two files with seasons, which the big training builds on. data/factory.json and data/mega-factory.json
follow when the new methods are published (E11-S05): a price is part of the factory that the published ones learned in · Revisit if: Leo types in real offers with how long a machine lasts.

## D-077 · Orders never stop, and a run lasts three years
Status: accepted · 2026-12-30 · Decided by: Leo (3 years, changing times, no need to train on 3 years), Claude (the rest) · Changes: D-061 (3 weeks of orders), D-072 (one season for a whole run)
Context: a run has 3 weeks of orders. By week 6 everybody has built the same bikes, so being faster hardly shows.
Options: A) 26 weeks  B) one year  C) three years
Decision: C, on the page and in the judgement.
- Orders come until the last day. The season moves through the year, and the usual amount follows a curve that the visitor may type in, for example 100 bikes a day now and 200 in three years.
- The world changes without a word: demand jumps, prices move. It is drawn before the run, so everybody meets the same, and nobody is told.
- The learners practise on shorter runs that begin at any moment in the life of a factory. They never know when a run ends, because a real factory has no end. What is there on the last day counts: machines, material, orders not done.
- The final comparison of the small factory stays as it is: 3 weeks, published.
Why: only with a steady stream is a faster factory worth more, and a machine that comes after 8 weeks needs time to pay. Practising on a year worked as well as on three in 4 of 5 trials, but only once the end was hidden (research_notes/director).
Rejected: A, most machines would hardly be paid back; B, one busy season says little about growth.
Consequences: + growth, crises and wrong purchases can be seen / − new learners are needed: the published network loses to the expert rule in 6 of 8 runs of 26 weeks; the simulator must stop keeping
every event (729 MB for 26 weeks) · Revisit if: three years take too long to play in a browser.
Built (E23-S01): `bikefactory money --weeks 52 --orders "day 1: 100, day 260: 150"`, up to 156 weeks. An unfinished bike counts the material in it, less what its delay costs so far, so finishing always earns more. Whoever chooses hears what a day
brings now (season and curve together), never what comes; runs of 20 and 30 weeks are the same choice for choice until the shorter one ends.
A long run takes off no customers after its end (changes D-066 there, Claude): that line decided everything, -$1.74M of the -$1.48M of one run of 12 weeks, where playing on showed that the bad reputation really cost about $0.1M. A late bike costs its
share of what a week brings then, so growing does not make each one dearer. The runs of 3 weeks keep all of D-066.
Built (E23-S02): a long run keeps no events, only the money of each week and a copy of the factory on each Monday; a week that somebody wants to see is played again from there, the same event for event. 156 weeks of the small factory take
about 250 MB instead of more than 1 GB for one year. Time: 11 s with the expert rule and 55 s with the network in the terminal, 11 s and 67 s in the browser. So in a browser a visitor should not wait for three years of the network at once.
Built (E23-S03): data/factory-with-surprises.json, only in long runs. On average demand jumps once in 90 weeks (-30% to +40%), one part changes its price once in 40 (-10% to +25%), wages rise once in 52 (2% to 6%), and one customer orders 2 to 5 days of
work once in 26. A jump is not told: the factory expects what the orders of the last 4 weeks show, once they are more than a tenth off. Prices and wages are seen when they change, but nobody who chooses looks at them yet: the director
will (E24-S04). Almost all of these numbers are invented.

## D-078 · A director buys the machines and hires the people, the network runs the floor
Status: accepted · 2026-12-30 · Decided by: Leo (the AI does it, and the best way wins), Claude (which way, after the trial in research_notes/director) · Changes: D-059 (nothing learned buys), D-060 (one learner for each factory)
Context: Leo wants to write only the size, the budget and the orders of a factory. The AI chooses the machines and the number of people, and goes on doing so every week.
Options: A) a director beside the network, trained once for all factories  B) the network of the floor learns this too  C) nothing learned: try each purchase, as `advice` does
Decision: A.
- It is asked before the opening and every Monday, for each step and for the people: one more, one less, or nothing. Moving a machine is a question too. Its facts are shares (orders against what a step can build),
  so it fits a factory that it never saw.
- The genetic algorithm teaches it. A network learns the same questions beside it, and the better one on tuning factories is published, whichever it is.
- Before it acts, its best ideas are played for a year in made-up futures, and the one that earns most is taken. The futures are new luck, never the real one. This is no rule about what is wise (D-052): the ideas are its own.
- It learns in the real simulator and is judged there. (First: in a factory that thinks in weeks. Changed 2027-01-02, Claude: that one misjudges what a change brings, and a year in the real one takes only 3.9 s on one core.)
- It says how many people, never who (D-064). It must keep enough money for wages, and nobody helps it if it doesn't.
Example: orders grow by half in a year. In week 9 it buys a paint booth, which comes in week 17, and asks for 3 people from week 16.
Why: in the trial the genetic algorithm got stuck in 2 of 12 trainings and the network in 6 of 10; trying ahead helped all of them; and a director for all factories answers at once, where one for each factory needs a training first.
Rejected: B, a run of 26 weeks takes 13 s, so each factory would need days of training; C, with a tuned rule it earned 8.2 where the director earned 12.3, and it is not the AI that decides. It stays as an opponent.
Consequences: + a visitor sees a factory grow a moment after typing three numbers; the genetic algorithm and the network work together, each on its own job / − the trial factory was rough, so the real simulator may
say otherwise; one more thing to train · Revisit if: in the real simulator it does not beat trying each purchase with a rule (E25-S03).
Built (E24-S01): "day 6: hire 3 for Weld in the morning" and "day 30: 2 fewer in the evening", on in data/factory-with-hiring.json. A hire costs $4,700 when it is asked (SHRM, all jobs) and starts 6 weeks later (39 calendar days, SHRM, read in a
search result), at 0.7 of the usual speed, knowing the step asked for and two that the fewest know. Leaving costs 4 weeks of wages (invented). The last who came leaves first, never by speed, and whoever a step needs stays (D-064).
Built (E24-S02): `bikefactory open --size 78x36 --money 900000 --orders 100` places everything by itself. Rent follows the size of the hall, wear the price of the machines, insurance and office the orders. New people work at speed 1.0 and know the
step they are taken for and two others, where the fewest know a step for each of its machines: that earns $1,776 ± 617 a week more than the plain "fewest know it" of a hire. The small factory opened again earns $6,150 ± 437 a week less than today's,
because today's people are not all equally fast (at equal speeds it earns more). About 48 x 36 m is the smallest hall.
Built (E24-S03): the quick factory (rust/src/weeks.rs) has six fitted numbers. Of 35 clear pairs of plans it ranks 35 as the real simulator does, but "nearer to what `reckon` says" does so too. Where the same change is made at two steps: 5 of 5.
Its profit is $16,148 a week too low for factories of more than 35 machines, so only its ranking counts there (research_notes/weeks).
Built (E24-S04): `bikefactory run --weeks 52 --director rule`. 20 facts for each question, all shares. In a large factory one answer is about 5% of what is there. On 20 opened factories, 52 weeks, expert rule on the floor, against nobody
(-$31,172 a week): the rule by hand +$11,172 ± 4,556, trying each purchase -$8,447 ± 6,305, because it plays from week 1 with an invented past and not from today (E24-S05). Moving a machine is not offered: the quick factory knows no distances, so nobody could learn it there.
Built (E24-S05): `--director try`, or `--director rule --try`; `--show-week 1` lists the ideas of a Monday. Each idea and "do nothing" are played 52 weeks ahead from this morning in the same 8 made-up futures, and the best is taken if it is better by more than 1 standard
error. On the same 20 factories, against nobody: trying each purchase +$4,393 ± 3,023, the rule by hand +$11,545 ± 4,866, the rule that tries its ideas first only +$5,207 ± 2,601. So trying helps whoever has no idea, and holds back whoever has good ones: the quick
factory still misjudges what a change brings. Therefore the director learns in the real simulator (E24-S06, Claude).
Built (E24-S08): a fifth question for each step, "move one": the machine whose carts drive farthest goes to the free square that saves the most, at most one of a step at a time, and stands still for 2 to 40 open hours. It earns nothing that can be seen: with the rule by hand
on the same 20 factories +$193 ± 311 a week (64 moves) and +$84 ± 170 (20 moves), a tie. So the rule by hand never moves, and the learned director may find its own answer.
Leo, 2027-01-02: moving comes too, and takes time (E24-S08). And Claude may start the training of the director when it is ready (an exception to D-032, for this training only).

## D-079 · The network of the floor learns in many situations
Status: accepted · 2026-12-30 · Decided by: Leo (models that adapt to a changing world), Claude (how) · Changes: D-060 (each factory has its own network)
Context: the published network knows one factory, 3 weeks long. When the director buys machines, the factory becomes another one every few months.
Options: A) train again after each change  B) one network that learned in many factories and moments  C) the expert rule stays on the floor
Decision: B, tried small first. Until it wins, C.
- It learns in factories with more and fewer machines and people, quiet and overloaded, on runs that begin in the middle.
- A small trial decides before the big training: on factories that it never saw, it has to earn more than the expert rule by more than the margin.
- The published networks of the small factory stay for the 3-week comparison.
Why: a real factory changes all the time and can't wait for a training. One network for many cases worked for stock problems (research_notes/director).
Rejected: A, about an hour of training after each purchase; C alone, the network would no longer run anything in the long runs.
Consequences: + one network for every factory that a visitor makes / − it may be a little weaker in each one than a specialist · Revisit if: the small trial fails twice.

## D-080 · Parts come in kinds, as in a real factory
Status: accepted · 2026-12-30 · Decided by: Leo (several tubes, wheels, saddles and groupsets, to be foreseen, each with a 3D model), Claude (which ones, and the numbers) · Changes: D-065 (one kind of each material), D-072 (each week draws anew which models are asked for)
Context: all bikes take the same wheels, so whoever buys only has to know how many bikes come. And as each week is drawn anew, no past week says which models will be asked for.
Options: A) each model has its parts, and what customers want moves slowly  B) the customer also picks the parts of each bike  C) only drawn, the rules stay
Decision: A.
- A bike waits if its kind is missing, also when another kind lies in the warehouse. 13 kinds, 5 paints and the motor: 19 materials instead of 10. All numbers are invented where it doesn't say otherwise.

| Part | Kind | Models | Normal | Express | Place for one bike |
|---|---|---|---|---|---|
| Tubes | Steel | City, Kids, Cargo, Folding, Tandem, BMX | 6 working days | 2 | 0.02 m³ |
| | Aluminium | Gravel, Mountain, E-City, E-Mountain | 8 | 3 | 0.02 |
| | Light aluminium | Road, Race | 12 | 4 | 0.02 |
| Wheels | Small, 20 inches | Kids, Folding, BMX | 8 | 2 | 0.04 |
| | City | City, E-City, Cargo, Tandem | 8 | 2 | 0.07 |
| | Mountain, wide tyres | Mountain, E-Mountain | 10 | 3 | 0.09 |
| | Road, narrow | Road, Gravel, Race | 10 | 3 | 0.06 |
| Groupset | Hub gears | City, E-City, Cargo | 14 | 5 | 0.01 |
| | Mountain | Mountain, E-Mountain | 10 | 3 | 0.01 |
| | Road | Road, Gravel, Race, Tandem | 10 | 3 | 0.01 |
| Saddle and brakes | Comfort | City, E-City, Cargo, Folding, Tandem | 5 | 2 | 0.03 |
| | Sport | Road, Gravel, Race, Mountain, E-Mountain | 5 | 2 | 0.03 |
| | Small | Kids, BMX | 5 | 2 | 0.02 |

- What customers want moves slowly from week to week and through the year. So the last weeks tell something about the next ones, and nobody is told more than that.
- No carbon: it is moulded and not welded, and this factory cuts and welds its tubes.
- Off in the small factory of the website until a learner has practised with it (E25). The 3D bikes come at once, because they are only drawing.
Example: in March mountain bikes go from 17% to 25% of the orders over some weeks. Who buys wide wheels for the average runs out, while small wheels fill the shelves.
Why: this is where a real buyer earns or loses money: enough parts in all, but the wrong ones. And with a slow change foreseeing is a skill that can be learned, where pure chance would only reward full shelves.
Rejected: B, hundreds of combinations that nobody can follow on a page; C, nothing to foresee.
Where from (read in summaries of search results): suppliers in Asia name 15 to 60 days for large orders, hubs 25 to 35 (their own sales pages, weak); 20% of the kids' bikes that shops sell online go in December, and people look
for mountain bikes about three weeks earlier in spring than for road bikes (PeopleForBikes 2024, Pattern). Randall and Ulrich (2001) found in the bicycle industry of the United States that variety costs money through uncertain demand.
Consequences: + the AI has to read the market / − more questions each morning, and more material lies around for the same safety; the published networks don't know it · Revisit if: the simple rule buys as well as whoever learned it.
Built (E27-S01): data/factory-with-kinds-of-parts.json. Its warehouse holds 300 m³ and not 240: 13 kinds need more reserve, and with 260 the expert rule earns $7,100 a week less. With 300 it earns as much as without kinds
(-$89 ± 293 a week over 100 tuning runs, a tie), and the simple rule $3,968 ± 451 less. With all other rules on, the kinds cost the expert rule $2,016 ± 670. Much more room (480) costs money too: its settings then buy more by express.
Built (E27-S02): data/factory-with-slow-wishes.json. A week keeps 95% of how far from usual the last one was. The last 4 weeks foresee the share of each kind in the next 4 better than the average does: 2.97 points off instead of 3.92 over 200
runs of a year (again on 400 others: 2.99 and 4.02). Drawn anew each week it was the other way round. Whoever learns to buy sees what the last week and the last four needed. The simple rule and the expert rule don't look at it, but in the final
comparison (E25) they must get it too, or the comparison is not fair: tried once, it brings the simple rule $5,092 ± 1,413 a week.

## D-081 · Nobody is hired and let go week after week
Status: accepted · 2027-01-02 · Decided by: Leo (rules as in real life, from sources), Claude (which ones, and the numbers) · Changes: D-078 (people every Monday)
Context: the director may ask for more or fewer people every Monday. It could hire for three busy weeks and let the same number go after them, which no real factory can do.
Options: A) a time of patience between hiring and letting go  B) only make both dearer  C) each person has a contract with an end
Decision: A. These are rules of the game, like the delivery weeks of a machine, and hold for everybody who decides (D-052): they say what can't be done, never what is wise.
- Whoever has let somebody go hires nobody for 26 weeks. Whoever has hired lets nobody go for 26 weeks. Both for the whole factory.
- The number of people is looked at every 4 weeks, that of machines every Monday.
- 10 people or more let go within 8 weeks cost 8 weeks of wages each, and not 4.
- For a busy season there are the seasonal people (D-073), week by week as before.
Example: in week 9 the director lets 2 people go. In week 20 it would like 3 more: not before week 35. It has to get through with seasonal people and work after the shift.
Why: Leo finds weekly hiring and firing unrealistic, and sources agree. Quebec asks for 8 weeks of notice when 10 to 99 people lose their job within two months (CNESST). In France whoever lost a job for economic reasons comes first for a year when the factory hires
again (Code du travail, L1233-45). And companies that cut even 0.5% of their people had 13% of them leave by themselves in the year, 2.6 points more than others (SHRM). The 26 weeks are half of the French year and invented, as are the 4 weeks between two looks.
Rejected: B, a rich factory would still do it every week; C, more to explain for the same effect.
Consequences: + the director has to look ahead, as a real boss / − a wrong hire costs half a year · Revisit if: most trained directors hire nobody, or go broke before they may let somebody go.
Built (E24-S07): on in data/factory-with-director.json, for the sentences of a boss too, which are refused with the first day on which they work. The director sees how long it is still bound, as a share (21 facts). On the same 20 opened factories, 52 weeks, with the
reputation at 6: nobody -$27,399 a week, the rule by hand +$11,545 ± 4,866 more, so patience doesn't take its lead away.
