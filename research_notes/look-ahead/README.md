# Is there money to win above the expert rule? (E15-S10)
29 December 2026. Throwaway code, measured on main at `0667544`, small factory with everything, tuning runs only.

## The answer
**Yes, but little, and it is shown for one player only.** Looking ahead at two kinds of choice together (seasonal
people, and whether the mechanic stays to finish), it earns **$596 ± 387 a week more** than the expert rule, on 40 runs
that were fixed before they were played. That is 1.7% of the $35,273 that the expert rule earns there.

- **Seasonal people is where the expert rule is wrong:** in 43 of 44 changes the player asked for fewer. Half of these
  are on the first Monday of the run, when the factory is still empty, so part of the gain comes from how a run begins.
- **The mechanic staying** was also changed (always: send him home), but alone it is not shown to earn anything.
- **No other choice shows a gain** beyond its margin, the choice of jobs included. Most margins are wide: that means
  "not seen", not "nothing there".
- **The mega factory was not measured.**

## The player
At a choice it copies the run, gives each answer the same few made-up futures, plays each copy on with the expert rule
tuned for this factory, and takes the answer with the best average profit. It leaves the expert's answer only if the
other one is better by 2 standard errors over those futures.

A made-up future is new orders, step times, breakdowns, illnesses (also how long today's ill stay away), needed
reputation and time left of running jobs, all drawn from the rules of the factory. True speeds are dropped: it plans
with the learned ones. What is broken now, its part's arrival and its repair time stay, because they are seen.

**It does not see the real future.** 38 choices were asked twice, the second time after everything that really comes
later had been changed (other orders, step times, breakdowns, illnesses, job ends): all 38 gave exactly the same
numbers. The same player with the real future instead of made-up ones gave other numbers in all 38.

## The table
"More" is profit a week above the expert rule, the same weeks for both, with the 95% margin. A run is 3 weeks of orders.
Only the combined player is beyond its margin:

| Player | Runs | More a week |
|---|---|---|
| Seasonal people and the mechanic staying together | 40 runs | **+596 ± 387** (up in 21 runs, down in 9, the same in 10) |

Each kind of choice alone, one row each. A run has thousands of job and lesson choices, so the player looked at a few of
them only.

| Choice | A run has / looked at | Runs | More a week | For example, it |
|---|---|---|---|---|
| Seasonal people | 10 / all | 16 | +220 ± 239 (6 earlier runs: +621 ± 1,671) | asks for none on the first Monday, where the expert rule asks for 4 |
| Mechanic stays to finish | 12 / all | 8 | +168 ± 321 | sends him home where the expert rule lets him stay |
| Lessons, one job | 20,000 / 10 | 6 | +378 ± 627 | lets somebody learn along. The expert rule never does |
| Lessons, a step for the day | each morning | 6 | +679 ± 1,611 | "today whoever can learns along at Test" |
| Buying, one order | 260 / 13 | 6 | +4 ± 10 | orders all motors and batteries by the usual van, none by express |
| Buying, how much to spare | each morning | 8 | +589 ± 1,048 | keeps more days of material in a busy week |
| Which job, one at a time | 33,000 / 15 | 6 | +12 ± 446 | paints a bike with a colour change before an assembly job |
| Which job, other weights for the day | each morning | 4, then 8 new | +648 ± 607, then **+187 ± 535** | "today a long job counts twice as much against a bike" |
| Waiting | where it waits or changes colour / 16 | 6 | +116 ± 344 | lets a painter wait where the expert rule paints, and the other way round |
| Carts beside machines | 26 / all | 8 | +25 ± 142 | says no on some mornings |
| Converting, one at a time | 200 / 16 | 8 | +65 ± 153 | turns a Decals machine into an Assemble machine |
| Converting, how easily for the day | each morning | 8 | +0 ± 0 | nothing: never left the expert rule |
| Repairs | 92 / 21 | 8 | +13 ± 322 | lets a mechanic wait instead of starting a 42-minute repair |
| Express part | 86 / 22 | 8 | +0 ± 0 (without the 2 standard errors: −6 ± 14) | nothing |
| Calling in the other mechanic | 77 / 17 | 8 | −19 ± 48 | calls where the expert rule does not |
| Large machines: helper, next bike | none in this factory | | not measured | |

**The expert rule's own settings.** Without looking ahead, each of 14 settings was halved or doubled (and more for
waiting and converting) for the whole run, on 40 other tuning runs: none earned more than the margin (the best
+88 ± 155). Never waiting costs $4,622 ± 493 a week, so waiting matters, and the rule already does it well.

## What this does not show
- **Most choices were not looked at**, above all jobs, lessons, conversions, buying and repairs. A small number for
  them says little about all of them.
- **Few runs** (4 to 16 a row). One week earns $14,000 to $60,000, and one choice moves the whole rest of the run, so
  in most rows an effect below about $300 to $1,600 a week cannot be seen.
- **The player is weak.** It looks one choice (or one day) ahead and then goes on as the expert rule, over 2 to 8 futures
  of mostly 2 or 3 days. A trained method changes thousands of choices together.
- **The mega factory was not measured.** One run takes about 15 s of processor time there, without looking ahead.
- **Many rows were looked at.** The combined player was chosen because its two kinds looked good alone; its 40 runs are
  new ones, used once.

## How to repeat
On branch `dbf-1510-look-ahead-code`, after `uv sync`. This is the combined player, about 20 minutes on 2 cores
(`report.py` prints the rows, `fixed.py` tries the settings):
```
.venv/bin/python research_notes/look-ahead/look.py data/factory-with-everything.json out.json \
    --kinds "seasonal people,stay" --runs 40 --futures 8 --first 8401
```
`--proof` is the check above. `--mornings job` (or `converting`, `buying`, `lessons`) is the second player: each morning
it picks, for that day, one of a few other ways to run it. `--kinds name:N:M` looks at every Nth choice, M at most.
