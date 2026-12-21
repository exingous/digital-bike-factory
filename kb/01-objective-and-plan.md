# BikeTwin: Objective and Step-by-Step Plan
Nov 8, 2026 · Leo

## Objective
Build a small virtual factory (a "digital twin") where an AI learns, by trial and error, how to organize the work so that customer orders are finished on time.

Think of it like a video game:
- **The game:** a small bike factory with machines, workers and orders that each have a deadline.
- **The player:** an AI that decides, every time a machine is free, which order goes on it and which worker runs it.
- **The score:** points for every order finished on time, minus points for late orders.
- **The learning:** 100 AIs play the same factory. The best ones are kept and slightly changed to create the next generation. After many generations, the AI plays much better than at the start.

Once the AI is good, a manager can change the factory (a machine breaks, a worker is sick, a big order arrives) and see what happens before it happens in real life.

What the finished project shows a recruiter: you can design a simulation, build a learning algorithm, measure results honestly against simple rules, and present it in a clean, interactive web app.

## The factory (very small on purpose)
One 8-hour day, 4 machines, 3 workers, 2 bike models and 8 orders. Make it bigger later, once everything works.

Every bike goes through 4 steps, in this order: Cut → Weld → Paint → Assemble. Each step has one machine.

| Bike model | Cut | Weld | Paint | Assemble |
|---|---|---|---|---|
| City | 20 min | 30 min | 25 min | 35 min |
| Kids | 10 min | 15 min | 20 min | 20 min |

Workers: a machine only runs if a worker is on it, and there are fewer workers than machines. Each worker can do 2 steps; 1.2 means 20% faster than normal.

| Worker | Can do |
|---|---|
| Ana | Cut (1.2), Assemble (0.8) |
| Ben | Weld (1.2), Paint (1.0) |
| Chloé | Paint (1.0), Assemble (1.2) |

Orders: 8 orders per day, each with a model, a quantity (1 or 2 bikes) and a deadline (e.g. "City × 2, due at 14:00").

**The decision the AI makes:** whenever a machine and a worker are free, which waiting order goes next? That single choice, repeated all day, decides how many orders are on time.

## How the AI learns
Each AI is just 3 numbers that say what it cares about when choosing the next order. Learning = finding the best 3 numbers.
- **Urgency:** prefers orders close to their deadline.
- **Quick jobs:** prefers orders that take little time.
- **Waiting time:** prefers orders that have waited long.

Score per waiting order = urgency × w1 + quick × w2 + waiting × w3; pick the highest.

One generation:
1. Create 100 AIs with random numbers.
2. Each plays the factory day and gets a score.
3. Keep the 10 best.
4. Make 100 new AIs by mixing the best ones and changing their numbers a little.
5. Repeat for 50 generations and watch the best score go up.

**Proving it works:** compare the final AI with simple rules ("oldest order first", "closest deadline first"). If the AI beats them on days it never trained on, the project is a success.

## What-if questions
| What-if | What you change | Question it answers |
|---|---|---|
| Machine breaks | Weld machine stops for 2 hours | Which orders will be late? |
| Worker is sick | Remove Chloé for the day | Can the factory still deliver? |
| Rush order | Add a City × 2 order due in 3 hours | Can we accept it without making others late? |

## Building it with Claude Code, one step at a time
10 small steps. In each, the user makes the architecture decision, Claude Code proposes options and writes only that piece, the user checks it works before moving on.

### Step 0: Set up the project
- Goal: empty repo with a clear objective file.
- Decision: language (Python simpler for AI; TypeScript easier to share as web demo).
- Prompt: "Read this objective [paste]. Create a CLAUDE.md with the objective and this rule: always propose 2 or 3 options and wait for my choice before writing code. Do not write any other code yet."
- Done when: repo exists with CLAUDE.md and a README title.

### Step 1: Describe the factory as data
- Goal: machines, workers, bike models, orders exist in code, no logic yet.
- Decision: storage (classes, dicts, JSON config).
- Prompt: "Propose 2 or 3 ways to represent the factory data... pros and cons. Don't code yet."
- Done when: you can load the factory and print it.

### Step 2: Simulate one day with a simple rule
- Goal: full day using "oldest order first".
- Decision: time model (minute by minute vs event to event).
- Prompt: "Explain the two ways to move time... After I choose, implement only the day simulation."
- Done when: prints when each order finished and whether on time.

### Step 3: Score and tests
- Goal: one number per day, tests proving the sim is right.
- Decision: scoring rule (e.g. +100 per on-time order, −1 per minute late).
- Prompt: "Add a score function with my rule, then write 3 tests: one bike alone takes exactly its step times, a worker is never on two machines, the same input gives the same result."
- Done when: tests pass.

### Step 4: Make the decision rule pluggable
- Goal: the sim asks a "policy" which order goes next.
- Decision: shape of the interface (function, class).
- Prompt: "Propose how a policy plugs into the simulation. Then add 2 simple policies: oldest first and closest deadline first, and compare their scores."
- Done when: both rules run, scores side by side.

### Step 5: The genetic algorithm
- Goal: 100 AIs over 50 generations, each = 3 numbers.
- Decision: population size, how many to keep, mutation amount.
- Prompt: "Explain selection, crossover, mutation in simple terms, then implement using my policy interface. Print best score per generation."
- Done when: best score goes up over generations.

### Step 6: Prove it, honestly
- Goal: test on days the AI never saw.
- Decision: number of training and test days.
- Prompt: "Generate random days from a seed. Train on 10 days, test on 10 different days, print a table: AI vs the 2 simple rules."
- Done when: a results table you trust.

### Step 7: What-if scenarios
- Goal: the 3 what-ifs.
- Decision: how a scenario changes the factory (small patch on config).
- Prompt: "Propose a simple way to describe a scenario as a change to the factory. Implement the 3 scenarios and show results before vs after."
- Done when: each scenario prints its impact.

### Step 8: The visual demo
- Goal: something a recruiter can see in 30 seconds.
- Decision: Streamlit (Python) or React (TypeScript).
- Prompt: "Propose a simple dashboard with: a chart of score per generation, a timeline of the day per machine, and buttons for the what-ifs. Build one screen at a time."
- Done when: you can click through the demo.

### Step 9: README and publish
- Goal: a clean GitHub page.
- Prompt: "Write a README with: the objective, a GIF of the demo, how it works, the results table, and limitations."
- Done when: a friend understands the project from the README alone.

## How to stay in control with Claude Code
- One step per session; paste its goal and decision.
- Plan before code; say "go" only once you agree.
- Keep decisions in kb/04-decisions.md, each with its why; CLAUDE.md only points to them.
- Read every change; ask "explain this file line by line".
- Commit after each step with a clear message.
- Small first, bigger later.
