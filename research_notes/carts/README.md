# What can rules for the carts bring? (E15-S12, part 1)
28 December 2026. Throwaway code, no AI trained. It answers which rules the network should get to choose, before anything is built.

## The answer
**Build one rule, not four, and ask for it once a week.** The rule: when the area before the next step is full, may a finished bike wait *beside* its machine, so that the
machine goes on? Today it stays on the machine and blocks it.

- **It is a real choice.** In the small factory yes earns more, in the mega factory yes costs the expert rule a lot and changes nothing for the network.
- **Which bike is fetched first is worth nothing**, not even with 5 times the carts, where hardly any bike has to wait for one.
- **Putting bikes into another area loses money**, and can bring the mega factory nearly to a standstill.
- **Changing the rule from day to day is worth nothing**, even for somebody who knows afterwards which one was best.

## What each rule brings
Dollars a week against today, in the factories with seasons. ± is the 95% margin of the difference on the same runs. A run is 3 weeks of orders: 200 runs (small, expert rule),
120 (small, network), 40 (mega, expert rule), 24 (mega, network; 40 where marked \*), tuning runs from 41001 on. The last line is from 40001 on, the third from 43001 and 44001 on (300, 30 and 40 runs).

| | Small, expert rule | Small, network | Mega, expert rule | Mega, network |
|---|---|---|---|---|
| A week earns today | 33,327 | 39,144 | 201,281 | 218,813 (194,389\*) |
| **Beside its machine** | **+1,028 ± 230** | **+534 ± 119** | **−8,118 ± 2,651** | −276 ± 695\* |
| the same on runs that chose nothing | +975 ± 165 | +788 ± 315 | −7,364 ± 2,375 | not played |
| Another area, if 3/4 of it stays free | +5 ± 179 | +43 ± 119 | −13,496 ± 4,716 | not played |
| Another area, if 1 place stays free | −4,913 ± 722 | −2,710 ± 614 | standstill\*\* | standstill\*\* |
| Fetched first: the closest deadline | −118 ± 202 | +2 ± 64 | −10 ± 550 | −494 ± 1,549 |
| Fetched first: blocks a machine, then next machine idle | −139 ± 199 | −27 ± 62 | −84 ± 466 | +549 ± 971 |
| A free place goes to the colour that is being painted | +50 ± 194 | −8 ± 100 | −68 ± 468 | +362 ± 1,014 |
| *A rule that means nothing* (other order of equally close bikes) | −67 ± 198 | −8 ± 77 | +484 ± 481 | +1,447 ± 1,597 |
| *Limit: 5 times the carts* | +90 ± 111 | +75 ± 78 | −150 ± 336 | −33 ± 351 |

- \*\* 2 runs, with 2 places for each machine at all steps: more than 14,000 bikes were never finished.
- **Fetching.** 8 orders were tried in the small factory with the expert rule (also rush orders, the longest waiting, the emptiest next area): −158 to +67. 8 rules that mean nothing: −129 to +39.
- **With 1 place for each machine instead of 2,** where the jams are, "beside" is worth more: +2,273 ± 346 (expert rule), +1,773 ± 384 (network). The order of fetching still brings nothing.
- **For which step?** In the small factory mostly before Paint (+605 ± 124 alone; network +122 ± 103); before Sand it costs the expert rule 356 ± 107. In the mega factory the loss comes from Assemble (−9,955 ± 3,089 alone) and
  Drivetrain (−2,888 ± 1,163). No other step stands out there. "All but these two" was not played.
- **When?** In the mega factory with the expert rule it brings +1,096 ± 497 in a quiet season and costs 14,458 ± 2,117 in a busy one. In the small factory it never clearly costs.
- **Why another area fails:** the bikes for one full step fill the places of all others. In a mega run where 4 places had to stay free, 371 bikes for Weld stood elsewhere after 10 days, and most steps had only those 4 left.
- With "beside", giving free places to the colour that is being painted brings the expert rule +419 ± 180 more in the small factory, the network nothing (+19 ± 58). Not worth a second question.

## One rule for the whole run, or a new one each day?
Each day was played with each rule, with the same luck, and went on with the best one. That is more than anybody can reach. But picking the best of several runs always looks like a gain, so the
same was done with as many rules that mean nothing. Only the difference counts:

| | Best rule each day | Rules that mean nothing | Difference |
|---|---|---|---|
| Small, expert rule, 4 rules, 60 runs | +1,233 ± 204 | +1,130 ± 170 | **+103 ± 111** |
| Small, network, 4 rules, 30 runs | +513 ± 135 | +508 ± 111 | **+6 ± 59** |
| Mega, expert rule, 2 rules, 16 runs | +1,383 ± 463 | +1,990 ± 599 | −607 ± 679 |

Nothing known in the morning (season, orders, blocked machines, places taken …) told on which days another rule is better: chosen on half of the runs, it brought nothing clear on the other half.

## What would change my mind
- **Not building it at all:** if the network of the big training avoids jams so well that "beside" brings it less than about $200 a week. It is 1.4% of its profit in the small factory today.
- **Asking each day:** if a trained network, with this choice, earns more by changing it. Here nobody was trained for it.
- **The order of fetching:** a factory with too few carts. With a quarter fewer than today the mega factory loses 1,284 ± 717 a week (expert rule), and no order was tried there.

## Limits
- The published network learned neither seasons nor these rules. The expert rule was set again for "beside" (two settings, 12 pairs): the small one kept its old ones, the mega factory still loses 6,994 ± 2,365 against today.
- In the small factory $300 a week can be told from zero. In the mega factory only about 500 (expert rule) to 1,500 (network).
- Why "beside" costs so much before Assemble in the mega factory was not found out. Checks: with all rules off the 24 runs of the shared check play as before, move for move. With them on, the places of each area were counted after each choice; that found one mistake of mine, corrected before these numbers.
- Code, scripts and all results: branch `dbf-1512-throwaway`, never to be merged, in `rust/src/lab.rs` and `research_notes/carts/lab/`.
