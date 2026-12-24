# Which changes earn money? (E15-S01)
24 December 2026. Throwaway code. It answers what E15-S02 and E15-S03 should build.

> **All dollars below are from before E11-S08,** when a late bike paid by the minute. Now each hour begun counts whole
> (D-049), so late bikes cost more. Played again on the same 300 weeks, with the same rules by hand: the published
> network earns $8,540 a week instead of $9,884. Refusing brings +$5,283 ± 1,110, converting +$3,105 ± 1,159, both
> +$6,538 ± 1,434, and converting on top of refusing +$1,255 ± 463. The story below: −$40,985 by waiting, +$13,609 with
> the conversion. None of this changes a conclusion; moving was not played again.

## The answer
A normal week leaves the published network **$9,884** of profit. Two simple rules written by hand, on top of it:

| Change | More profit a week | How often | Build it? |
|---|---|---|---|
| **Refuse an order** when it arrives | **+$4,839 ± 1,078** | 35 of 1,000 orders | Yes, and first |
| **Convert** a machine to another step | **+$2,965 ± 1,111** | once in 3 to 4 weeks | Yes, but small |
| Both | **+$6,031 ± 1,384** | 28 orders, and once in 6 to 7 weeks | |
| **Move** a machine, for free and for the whole week | +$86 ± 213, the best of 746 swaps | | **No** |

- **They are answers to trouble.** Without a large breakdown, converting earns nothing and refusing $916. The 28 weeks
  of 300 in which the floor jams lose $31,264 each on average, and there both together win back $36,377.
- **The two overlap.** Once orders are refused, converting still adds $1,192 ± 442.
- **Converting is worth it at two steps: Test and Bend.** They have only 2 machines each, and little time to spare.
- **A network learns to refuse by itself, in 15 minutes. It does not learn to convert**: see "Is there more to
  learn?".

## The story to show
Tuning week 5457, Tuesday, 21:23. One of the two test benches breaks, and it takes until Friday evening to repair.
Every bike but the BMX must be tested, so bikes pile up behind the other bench. The jam creeps backwards: Assemble is
blocked after half an hour, and on Wednesday evening every step before it, back to Cut.

- **Only waiting:** machines get blocked 2,392 times, 358 bikes are late, and the week **loses $37,282**.
- **Converting:** in the same minute the mechanic starts to turn a decals table into a test bench. At 22:23 there are
  two benches again. 46 bikes are late, and the week **earns $14,452**. One hour of work and $200, for $51,734.

This is a very good case, picked to be shown, and one of the 200 weeks on which the rule was searched. A usual week
needs no conversion at all.

Week 5064, which the lead asked about: on Tuesday a test bench, a decals table and a cutting machine break for days,
and the bench breaks once more on Wednesday. Waiting loses $124,312, converting alone $33,953, refusing alone $33,284
(223 orders), both $5,821 (83 orders). It was not used to tune anything.

## What one large breakdown costs
On Tuesday at 10:00 one machine breaks and its part takes 46 hours; 100 weeks without any other large breakdown.
Dollars; margins in brackets. The $2,500 for the part is included.

| Broken machine | Costs if waited out | Converting saves | Refusing saves | Both save |
|---|---|---|---|---|
| **Test** | 53,042 (2,316) | **44,657** (3,830) | 34,689 (1,487) | 49,245 (2,574) |
| **Paint** | 37,795 (1,989) | not allowed | **26,502** (1,465) | 26,502 (1,465) |
| **Bend** | 20,882 (1,994) | **13,903** (2,735) | 8,932 (1,274) | 17,176 (1,800) |
| Drivetrain | 7,861 (1,433) | 728 (2,264) | 3,760 (1,056) | 3,877 (1,081) |
| Assemble | 6,546 (990) | 0 | 3,151 (895) | 3,151 (895) |
| Wheels | 5,777 (1,230) | 136 (237) | 2,800 (1,031) | 2,800 (1,031) |
| Cut, Decals, Sand, Weld | 2,722 to 4,544 | 0 | 797 to 1,539 | the same |

Test and Bend have 2 machines each and are busy 74% and 61% of the time: one machine alone can't do the work. Most
other steps have more machines or less to do. At Paint nothing can be converted (D-042), so there refusing is all that
helps.

## Is it a matter of who plays?
Same weeks, everybody with the same two rules by hand on top.

| Who chooses the jobs | Profit | Converting | Refusing | Both | Converting on top of refusing |
|---|---|---|---|---|---|
| Published network | 9,884 | +2,965 ± 1,111 | +4,839 ± 1,078 | +6,031 ± 1,384 | +1,192 ± 442 |
| Genetic algorithm | 9,869 | +3,198 ± 1,292 | +4,910 ± 1,129 | +6,158 ± 1,456 | +1,247 ± 437 |
| Expert rule | 3,822 | +2,705 ± 1,192 | +6,972 ± 1,227 | +8,150 ± 1,505 | +1,178 ± 417 |
| Expert rule, tuned for profit | 9,211 | not measured | +4,458 ± 996 | +5,372 ± 1,222 | +914 ± 363 |
| Network, calm weeks | 15,310 | +2,195 ± 911 | +2,054 ± 870 | +2,813 ± 1,090 | +759 ± 324 |
| Network, hard weeks | 2,598 | +2,796 ± 1,143 | +6,562 ± 1,122 | +7,880 ± 1,459 | +1,318 ± 483 |

Converting helps everybody about equally, and refusing helps the weaker player more. So the changes do not make the
clever methods win by more: with both rules the network's lead over the expert rule shrinks from $6,063 to $3,944.
Most weeks need no conversion: 227 of 300 stay exactly the same, 54 get better, 19 worse. Refusing helps in 192 weeks
and costs a little in 108.

## The details of a conversion
Profit a week more than today: converting alone, and on top of refusing. The rule was tuned for 60 minutes.

| | Alone | On top of refusing |
|---|---|---|
| 30 minutes | +2,838 ± 1,099 | +1,365 ± 462 |
| **60 minutes, $200, both families, asked at breakdowns and every 4 hours** | +2,965 ± 1,111 | +1,192 ± 442 |
| 120 minutes | +1,364 ± 1,360 | +509 ± 315 |
| 240 minutes, with a more patient rule | +1,832 ± 937 | +587 ± 330 |
| $1,000 instead of $200 | +2,739 ± 1,085 | +1,069 ± 416 |
| Only light tables (Cut, Bend, Sand) | +989 ± 541 | +526 ± 296 |
| Only stations (Decals to Test) | +1,963 ± 999 | +669 ± 340 |
| The 2 waiting places stay with the old step | +2,992 ± 1,118 | +1,217 ± 446 |
| Asked every 15 minutes (218 questions a week) | +3,048 ± 1,111 | +1,240 ± 445 |
| **Asked each morning and at breakdowns (19)** | +2,967 ± 1,111 | +1,186 ± 440 |
| Asked each morning only (6) | +1,436 ± 1,361 | +809 ± 472 |

- **Never for good.** One machine converted for the whole week, for free, loses money for every pair inside the two
  families: from $1,352 (Sand to Bend) to $174,109 (Test to Drivetrain). Today's floor is well balanced, and a step
  with only one machine left stands still when that one breaks.

## Is there more to learn?
Two short trainings for profit, 16 minutes each on 4 cores, 31 in all. They start from the published network, not from
nothing, and also learn from random numbers when to refuse and when to convert. Judged with their last network, so
nothing was picked.

| On the same 300 weeks | Profit | Against the published network |
|---|---|---|
| Published network, plays for points | 9,884 | |
| Both rules by hand on top of it | 15,915 | +6,031 ± 1,384 |
| Training 1: for profit, refuses 26 orders a week | 18,915 | +9,030 ± 1,141 |
| the same network, not allowed to refuse | 16,055 | +6,170 ± 559 |
| the same network, with the conversion rule by hand | 19,918 | +10,033 ± 1,411 |
| Training 2, 16 minutes more: refuses 35 | 19,162 | +9,277 ± 1,188 |

- **Aiming for profit is the largest gain, refusing the second** (+$2,860 ± 858 for a network that learned with it).
  The conversion rule by hand adds $1,003 ± 390.
- **It is learned fast, then it levels off.** The second half of training 1 still brought $1,806 ± 344, the second
  half of training 2 only $315 ± 88. So hours of training would hardly pay in this factory, also with the new choices.
  (Starting from nothing takes longer.)
- **Neither training learned to convert.** Both stopped converting within 10 generations and never began again,
  although training 2 met three times as many large breakdowns. The reason: a conversion picked by a throw of dice
  costs $4,400 to $15,300, so the first lesson is "never", and after that nothing shows what a good one is worth.
- **A narrower question may mend that.** Offer a conversion only to a step that has fewer machines than usual (broken
  for 12 opening hours or more, or lent away), and only one machine: from the step of its family that will be the
  least busy without it. The rule by hand loses nothing by it, and the brain is asked 6 times a week instead of 29. A
  throw of dice then no longer loses money, but the gain is small. It is the best of nine ways to narrow the question
  that I tried on weeks 5501 to 5800, so the fair numbers are those of 5801 to 6000. No training has tried it yet.

  | Conversions by dice, profit a week | 5501 to 5800, which chose it | 5801 to 6000, fresh |
  |---|---|---|
  | Any conversion, nothing refused | −19,496 ± 4,984 | −26,105 ± 7,264 |
  | Narrower question, nothing refused | +2,073 ± 1,133 | +1,877 ± 1,913, may be zero |
  | Any conversion, on top of refusing | −7,682 ± 1,954 | −8,167 ± 2,484 |
  | Narrower question, on top of refusing | +523 ± 492 | +808 ± 697 |

**There is no hidden treasure in converting.** I let a slow player try every conversion in 16 made-up futures before
choosing, which no brain could do while playing. On top of refusing it gets +$1,174 ± 501, the simple rule +$1,207 ±
445 on the same weeks. It converts three times as often, for nothing.

## What I would build
**First E15-S03, refuse an order.** It earns the most, in every kind of week, changes nothing on the floor, and a
network learns it by itself.
- Yes or no when the order arrives, also for the 15 that wait at opening. A no costs only the sale.
- The brain should see: what is left after materials, in total and per minute of work; rush; time to spare, in hours
  and against the work; how full the busiest step of this model is in the next 3 and 12 hours; all the work in the
  factory for each worker.
- By hand: guess how late it will be (0.9 times its work, plus 0.9 of the queue at its busiest step, plus 0.3 of the
  work in the factory for each worker). Refuse if what is left after materials and penalty is less than its minutes
  are worth, $0.35 a minute for each hour of work that waits per worker, less $0.40.
- Show who is refused: 19% of the Kids bikes, 5% of BMX, 4% of City, almost none of the dear ones. Kids leave $35 for
  45 minutes of work, Race $280 for 105. So the price list decides this, not the brain.

**Then E15-S02, convert a machine, with the narrower question above.**
- Families: light tables (Cut, Bend, Sand) and stations (Decals, Wheels, Drivetrain, Assemble, Test). Nothing to or
  from Weld and Paint.
- 60 minutes by the mechanic, started only if it ends within the shift. $200 to $1,000 changes little, so take $400,
  like the parts of a medium repair.
- Asked when a machine breaks, each morning, and every 4 hours; repairs come first. A step keeps at least one machine,
  the 2 waiting places go with the machine, a breakdown during the conversion ends it. The old and the new step need
  no other rule. Going back is a conversion like any other.
- The brain should see, for both steps, before and after: work to come against machine time in the next 3 and 12
  hours, machines that work, share broken, places taken, machines blocked in front of it.
- Do not promise that the network will learn it. Keep the rule by hand as a fallback for E15-S04, and say on the page
  who decided.

**Do not build moving a machine.** A ride takes 1 or 2 minutes, wherever a machine stands. Only whole blocks in the
wrong order cost something (E12-S01).

**Playing time** of a week with the network: 38.8 ms. Asked about the layout 27 times: +5%. A yes or no for each of
1,000 orders: +26%, because my code counts the whole floor twice for each order, which can surely be done better.
Training slows down by as much.

## For Leo to choose
1. **More orders than the factory can do.** Today refusing is only first aid. With 220 orders a day it becomes a daily
   choice, and the factory earns more. The most promising way to give the network more to do, more than any change of
   the layout:

   | Orders a day | Nothing refused | Both rules by hand | Orders refused |
   |---|---|---|---|
   | 200 (today) | 9,884 | 15,968 | 32 of 1,000 |
   | 220 | −1,602 | 24,783 | 140 of 1,100 |
   | 240 | −29,018 | 30,789 | 266 of 1,200 |

   The rules by hand were tuned again for each line. A favourite model each day (40% of its orders) was tried too:
   converting stays rare (0.23 a week).
2. **A few minutes late cost almost nothing** (D-045: 5% for each hour, by the minute). A network that plays for
   profit uses that: 139 late bikes a week instead of 89, half of them by less than 12 minutes. Penalties fall from
   $10,076 to $2,012, but "on time" falls from 91% to 86% of the accepted orders. D-046 names this danger. A first
   step, say 5% as soon as a bike is late, might stop it. Not measured.
3. **An express part,** for more money, so that a repair begins after 4 hours instead of 46. Not a change of the
   layout, but the only cure for Paint: its breakdown would cost $6,195 instead of $37,795, before the price of the
   express, and that of a test bench $4,465 instead of $53,042. When to pay for it is a choice about money too.

## How it was measured
- **Weeks:** tuning weeks only, never test weeks. Settings were searched on 5301 to 5500 and the tables are on 5501 to
  5800. Those chose one thing, the narrower question, which was then played on 5801 to 6000. Exceptions: "What one
  large breakdown costs" (5101 to 5200), machines converted for good (5101 to 5400), and who is refused and how late
  bikes are (5501 to 5600).
- **Trainings:** they practised on 2,000 training weeks, as every training does, and were watched on 5801 to 6000. The
  first 10 generations of training 1 were run a second time (1 minute more): same numbers.
- **±** is the 95% margin of the difference between the same weeks. It covers the luck of the weeks, not that of a
  search or of a training, and each was done once.
- **Money:** the profit of E11-S03, less the conversions; a refused order counts nowhere.
- **Moving:** each of 746 swaps of two things on the map for 40 weeks (5101 to 5140), the three best and the worst
  again on 5501 to 5800: +86 ± 213, +124 ± 192, −50 ± 191, −136 ± 244.
- **Checks:** a player who is asked all the time and always says no plays exactly as the simulator without these
  changes, 100 weeks with three players, score and profit. A second count of the profit, written before E11-S03
  existed, agrees to $0.20 a week. 1 core gives the same as 4. Week 5064 loses the $124,312 the lead gave. In 100
  weeks with 1,936 conversions by dice and 21,736 refusals, the log was followed job by job: every step done once and
  in order, nobody and no machine in two jobs, none on a machine that is broken or being converted. No rule was
  broken; when I let the code convert machines at work, the check found it at once.

## Doubts
- **A few weeks decide.** 10% of the weeks bring 96% of what converting earns and 62% of both together. The margins
  say so, but another 300 weeks can easily give $2,000 or $4,000.
- The two rules by hand are not the best possible ones, and the two trainings are one seed each.
- The genetic algorithm was not trained for profit. Whether the network keeps its lead is open.
- All prices are invented. With thicker margins refusing would earn less.

## Do it again
The code is [throwaway-code.patch](throwaway-code.patch), made for commit 2bc372d (E11-S03). In a copy of that commit,
never in the project:
```
git apply throwaway-code.patch && uv sync --no-dev
PYTHONPATH=lab uv run --no-sync python lab/checks.py      # 1 minute
PYTHONPATH=lab uv run --no-sync python lab/story.py 5457  # the story, seconds
PYTHONPATH=lab uv run --no-sync python lab/final.py       # the main tables, 5 minutes
bash lab/all.sh                                           # everything, about 2 hours on 4 cores
```
The rules by hand that the search found are in the patch, so each script can also be run alone. The trained networks
are not: `judge_nets.py` and `refused.py` need the two trainings first (`lab/train.py`, 170 and 220 generations, 16
minutes each).
