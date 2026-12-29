# digital-bike-factory

[![CI](https://github.com/exingous/digital-bike-factory/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/exingous/digital-bike-factory/actions/workflows/ci.yml)

**Watch a neural network learn to run a busy bike factory, then break the factory and see how it copes.**

30 machines, 40 workers in two shifts, 1,250 bikes a week in orders of 1 to 12, most of them there on Monday
morning. More than a thousand times a day, one
central brain must decide which worker does which bike on which machine. There are far too
many plans to test them all: 250 jobs on one machine can be ordered in about 10⁴⁹² ways. So
a neural network learns to choose, from nothing, only by running the factory again and again.

> **Status: a first network has learned with the new orders.** They come in batches of one model and colour, are due in
> weeks, and must all be taken. One network and one genetic algorithm learned from nothing, in one night (results below). It is
> one training of each, not the final judgement, and stock and reputation are still to come. Full plan:
> [plan/ROADMAP.md](plan/ROADMAP.md).

You need [uv](https://docs.astral.sh/uv/), [Rust](https://rustup.rs) (with rustup) and
[Node](https://nodejs.org) 22.18 or later. `make setup` says so if Rust or Node is missing.

```sh
make setup
uv run bikefactory show factory
uv run bikefactory show floor                                 # the map: where every machine stands
uv run bikefactory show money                                 # what everything brings and costs
uv run bikefactory show machines                              # what more machines would cost: examples, or your own prices
uv run bikefactory advice                                     # which one to buy first, and when it is paid back (2 minutes)
uv run bikefactory whatif --change "3 of 5 welding machines down for 4 hours"   # what a bad day costs
uv run bikefactory without Noah                               # if somebody is gone: what it costs, who takes over, whom to teach
uv run bikefactory show day data/days/sample-day.json --factory data/tiny-factory.json
uv run bikefactory run data/days/sample-day.json --factory data/tiny-factory.json
uv run bikefactory run data/days/sample-day.json --factory data/tiny-factory.json --order O1   # one order
uv run bikefactory run --week 3 --rule expert                 # 3 made-up weeks of orders, and their jams
uv run bikefactory run --week 3 --rule network                # a neural network that learned from nothing
uv run bikefactory money --week 3 --rule network              # what those weeks earned, and what they cost
uv run bikefactory run --week 3 --days 20 --factory data/factory-with-machines-to-buy.json \
  --change "day 6: buy Gear bench for row 4, column 8"        # a month, with a machine more from day 16 on
uv run bikefactory compare --weeks 50                         # six ways to choose, side by side
uv run bikefactory show genetic                               # what the genetic algorithm learned
make bench        # how long a run takes to make up and to play
```

The website is in `web/` and goes online from main by itself: the factory in 3D, a menu for who runs it, what
it has earned next to the expert rule, and other weeks with one click. A click on the money shows
what it is made of. A click on a machine says why it stands still and where the jam begins, and from there you can
follow one bike, or see where bikes wait the most in the whole run. While it works, "Why this one?" says what
made the network choose this job, which other ones were possible, and what the expert rule would have picked. A click on a person says which steps this person
knows, who can take over, what it would cost if this person were ill or left, and which lesson helps most. An order is one line, and opens to its bikes. A click on "It learned from nothing, only by
playing" shows how the network learned: choose a generation, and it runs the factory at the same minute of the
same weeks. The first menu in the title opens the mega factory: robots and large machines, for 1,250 bikes a day. No
network has learned there yet, so the expert rule runs it. Phones, and computers without 3D, get a flat picture. Your browser makes up the week and plays
it with the same Rust code that Python uses. `make demo` opens it on your computer. After a change of the network, the
factory or the rules, `make website-files` writes the files it needs again.

![The factory on the first Wednesday at 15:47, run by the neural network](docs/website.jpg)

![The mega factory at the same moment, run by the expert rule](docs/website-mega.jpg)

"Create my factory" opens the same hall to put another factory in it: from today's one or from an empty hall. Make the
hall longer or wider, place and move machines, say how many people can do each step in each shift and how many bikes are
ordered a day. What can't work is said beside it. Instead of made-up orders it can take your past ones, from a table
(`.csv`): they never leave your device. You can also plan what comes later: buy a machine, move one or sell one, each on
a day that you choose, with your money and your prices. Then a week plays in that factory, run by the expert rule: a network only knows
the factory it learned in. The page keeps the factory on your device, and saves it as a file that `bikefactory` reads
too (`uv run bikefactory run --factory my-factory.json --week 1 --rule expert`, or with `orders.csv` instead of `--week
1`).

![An empty hall with the first machines. The table at the side says what is still missing](docs/create-my-factory.jpg)

"Let a computer learn to run it" trains a neural network or a genetic algorithm for that factory, in your browser: with
as many cores as you like, while you go on with the page. You can pause it, stop it, and save it as a file. It is the same
training as in the terminal, to the last digit, so the file goes on there too (`uv run bikefactory train network --factory
my-factory.json --training my-training.json`), and a file from there goes on here.

"See how it learns" opens the training large: one sentence with what it has learned until now, the curve against the
expert rule with a slider over all rounds, and what it does in a week, beside what the expert rule does on the same weeks.
While a round is played, a dot comes in for each copy or rival, at what it earned. The last training of each kind stays on
this device, so that the neural network and the genetic algorithm can be seen side by side after the same practice.

![A click on the new orders: one line for each order, the one that is due first at the top, and below where the jam begins](docs/website-orders.jpg)

To see the first piece of Rust run in your browser; it goes on until you press Ctrl+C:

```sh
make rust-page
```

## The idea

1. **A simulated factory** plays a whole day in milliseconds, with paint colour changes,
   breakdowns that need a mechanic, rush orders and workers who each know only some steps. Only a few
   bikes can wait before each step: when there is no place, a finished bike blocks its machine. Four
   carts carry the bikes along the aisles of a map. Every order must be taken, and a late bike costs
   money. A machine can be turned into one for another step, for example when a large
   breakdown leaves too few there. What counts is the profit.
2. **A genetic algorithm** learns how much each fact matters when choosing a job. It is the opponent to beat.
3. **A neural network learns from nothing, by reinforcement.** Many slightly changed copies run the same
   weeks, and the network moves towards the changes that did better.
4. **A web page** shows the factory running, why each choice was made, the network going
   from beginner to expert, and what happens when you break a machine.

## Results so far

### Orders in batches, due in weeks

One network and one genetic algorithm learned from nothing, once each and with as much practice: 54,000 weeks of orders. The
expert rule was tuned. Then they played 300 runs of three weeks that nobody had learned from (tuning runs 2601 to 2900):

| Who runs the factory | **Profit a week** | On time | Colour changes a week | Worst run, profit a week |
|---|---|---|---|---|
| Expert rule, tuned | $29,759 | 100.0% | 391 | $9,432 |
| Genetic algorithm | $47,604 | 100.0% | 52 | $26,592 |
| **Neural network** | **$48,488** | 100.0% | 47 | $29,068 |

- The network earns **$18,729 ± 312** more than the expert rule. Most of it comes from painting bikes of one colour together.
- It earns $884 ± 149 more than the genetic algorithm, and wins 83% of the runs. That margin only covers the luck of the weeks, not that
  of the training: another training of either could end differently. Several of each will say who is better.
- Hardly any bike is late, whoever chooses. So the difference is money, not punctuality.
- Before its first lesson, the same network lost $106,520 a week.
- Both learned the night before the program began to make up its runs in another way, by the same rules. Every generation was judged
  again on the new runs, the best one of each was kept, and this table was measured after that.
- They learned when a late bike lost 5% of its price for each opening hour. Now it is 5% for each working day
  ([D-071](kb/04-decisions.md)). Nobody was trained or tuned again, so the program warns that they were made for another factory.
  These numbers were measured again with today's rule. The averages moved by $1 at most, because so few bikes are late.

**The rest is about an older factory.** Until December 26 an order was one or two bikes, due within hours, more was ordered than
the factory could build, and an order could be turned down ([D-061](kb/04-decisions.md)).

### A first look at playing for money

One network and one genetic algorithm learned from nothing, once each, to
earn the most, and the expert rule was tuned for the same. Then they played 300 weeks that nobody had learned from,
was tuned on or was chosen by (tuning weeks 6101 to 6400, picked before any result):

| Who runs the factory | **Profit a week** | On time, of the orders taken | Turned down, of 1100 | Points |
|---|---|---|---|---|
| The old network (below): it learned to win points, and takes everything | -$4,500 ± 2,836 | 79.8% | 0 | 85.1 |
| The same network, but the expert rule says yes or no to orders and conversions | $24,128 ± 821 | 95.7% | 146 | 84.8 |
| Expert rule, tuned for profit | $21,541 ± 863 | 92.9% | 165 | 81.6 |
| **Neural network** | **$26,478 ± 895** | 92.6% | 150 | 81.9 |
| Genetic algorithm | $26,968 ± 861 | 91.9% | 139 | 82.9 |

- The network earns **$30,978 ± 2,304** more than the old one in the same weeks. **Most of that is not learning:** about
  $28,600 comes from being allowed to turn orders down and to convert, and **$2,350 ± 345** from learning for profit. The second row
  shows it: that network never learned anything about money. (Measured once with throwaway code, so no command repeats it.)
- It earns $4,938 ± 376 more than the expert rule, and is **behind the genetic algorithm** by $489 ± 304. Another
  training of either could end differently: only the big one, with 5 of each, can say who is better.
- **Converting a machine** brings the network $1,665 ± 670 a week, the genetic algorithm $1,793 ± 675 and the expert rule
  $1,535 ± 607. The network learned by itself when to do it, and does it as well as the simple rule of the expert.

### The judged comparison, before money

5 neural networks and 5 genetic algorithms learned from nothing, each with its own random numbers and as much
practice: 54,000 weeks. Then all of them played the same 300 test weeks of 1000 orders, once. How to judge was
written down before the training ([D-037](kb/04-decisions.md)).
The score is the share of the points that could be won: an on-time order wins all its points, a late one
half at most, and rush orders count 3 times.

| Who chooses the next job | **Score** | On time |
|---|---|---|
| Oldest order first | 22.9 | 10.9% |
| Closest deadline first | 25.1 | 9.8% |
| Quickest job first | 55.2 | 45.4% |
| Expert rule from the literature, adapted and tuned | 90.6 | 87.3% |
| Genetic algorithm, average of 5 | 92.3 | 89.4% |
| **Neural network, average of 5** | **93.0** | **91.1%** |

- The networks win by **0.70 ± 0.35** points against the genetic algorithms and by **2.40 ± 0.39** against the expert rule.
  The margins cover the luck of the weeks and of the trainings.
- In hard weeks the lead over the genetic algorithms grows to 1.17 ± 0.50. In calm weeks it is a **tie**: 0.16 ± 0.28.
- Before learning, the same 5 networks scored 33 to 50.

That was with 200 orders a day, and everybody played for points. The website has the network of the first
table now. The factory and its weeks are invented. Every score is in [results/final-comparison.md](results/final-comparison.md).

**The three best know the floor.** They see which waiting areas are full and which machines are blocked, and they
count the usual time of the ways that a bike still has to go. Counting the ways is worth 0.2 points to the
expert rule and to the genetic algorithm. Also telling these two how far each single job leads gave nothing.
(Measured once with throwaway code, so no command repeats it. Not tried with the network.)

In `results/runs.tsv`, all lines are from before money, with 200 orders a day. Only those of the final comparison were
played with carts, and the first 60 even before the room between the steps was limited.

To train without the terminal, `make studio` builds a page and opens it, only on your own computer: start a network
from nothing or train a saved one further, for some generations or some hours, and watch the newest one run the
factory, badly at first, then better and better. Without training anything, it shows how the published network learned.
Afterwards `uv run bikefactory studio` is enough.

```sh
uv run bikefactory tune             # tunes the expert rule again, in 10 minutes
uv run bikefactory train all        # the 5 networks and 5 genetic algorithms, in about 3 hours; can be stopped
uv run bikefactory train network    # one network learns, from nothing, in about 25 minutes
uv run bikefactory train genetic    # evolves one genetic algorithm, in about 15 minutes
```

The same code and factory file give the same numbers. `bikefactory compare` compares six ways to choose
on development weeks. Only `--pool test` plays the test weeks, and it adds lines to `results/runs.tsv`.
`git restore results/runs.tsv` removes them.

## What the prototype showed

Before this code, a throwaway prototype asked whether a network can learn such a job at all. It can:
with training, its share of orders on time went from 56% and 68% (2 runs) to 94% and 95%. A genetic
algorithm did as well, 95%, without any network.

Don't compare these numbers with the table above: the prototype played single days, in a simpler
factory where any number of bikes could wait. Its expert rule had 88% of the orders on time; today's,
with little room, has 94% on single days (300 made-up ones that it was not tuned on). So the network now
has much harder opponents. Details: [the prototype's notes](research_notes/prototype-large-factory/README.md).
Clickable sketch of the future page: download and open [docs/preview.html](docs/preview.html).

## Roadmap

| Stage | What exists at the end |
|---|---|
| **M1 The factory** | A fast, checked simulator, random days, a score, and strong opponents |
| **M2 The AI** | The genetic algorithm, and a network that visibly learns from nothing |
| **M3 The real factory and the show** | A map with limited room, money, machines that can be converted, bought and sold; describe your own factory, train for it in the browser, get advice, run it live in 3D; a brain judged by its profit, v1.0 |
| **M4 Live twin** | Optional, after v1.0: follow and steer an emulated real factory |
| **M5 The people** | After v1.0: workers with stats, shifts and breaks, assigned to a place and a time |
| **M7 The contest** | After v1.0: watch the brain rebuild its factory, and try to beat it with the same budget |

## How it is built

This project is also an experiment in building software with an AI pair, Claude Code,
without losing control of the design.

- **One conversation leads.** I ask what could be worked on and we settle open choices. The
  lead session then starts a worker agent with the model and effort the story needs, and
  critiques its pull request before merging. [plan/README.md](plan/README.md) explains it.
- **Decisions are mine and written down.** Every choice has an entry with its options
  and its *why* in [kb/04-decisions.md](kb/04-decisions.md). Open questions live in
  [kb/03-open-questions.md](kb/03-open-questions.md).
- **Checks, not trust.** Every pull request says how to see the feature work and which test
  protects each promise. An independent reviewer agent tries to break risky changes and
  every finished epic. The rules are in [kb/06-quality.md](kb/06-quality.md).

## Research

Written for the first, smaller version of the project; still useful background.

- [How real digital factories work](reports/digital-twin-industry.md): BMW iFACTORY and
  its Virtual Factory, Siemens, standards (ISO 23247, OPC UA, ISA-95), and what separates a
  twin from a simulation.
- [ML and OR for scheduling](reports/ml-for-scheduling.md): dispatch rules, GA, GP, RL,
  CP-SAT, surrogates, predictive maintenance, and an honest evaluation protocol.
- [UI and showcase](reports/ui-and-showcase.md): screen-by-screen UI proposal, stack
  options, design system and repo checklist.

## Repository layout

```
src/       the bikefactory package, in Python
rust/      the part that runs in Python and in the browser, in Rust
web/       the website, in TypeScript and React
data/      the large factory, a tiny one to check by hand, and a sample day
schemas/   what a factory file and a day file may contain; written by code only
results/   every comparison made on test weeks, with its commit; written by code only
tests/     what the product promises, as examples
kb/        objective, open questions, decisions, progress, quality rules
plan/      backlog.json (the work list), story.py, ROADMAP.md, dashboard.html, build.py
reports/   background research
docs/      data format, and a preview of the website
research_notes/  raw notes and the prototype
.claude/   hooks, the /work skill, the worker and reviewer agents
```
