# Who should buy the machines and hire the people? (30 December 2026)

Leo wants to write only the size of a factory, its budget and its orders. Then the AI buys the machines, says how many people it needs, and changes both week after week. Which way of choosing is best?

## The answer
1. **A director decides about machines and people every Monday. The network keeps the floor** (who does which job). Two jobs, two learners, trained one after the other.
2. **The genetic algorithm teaches the director.** In the trial it found a good way in 10 of 12 trainings, the network in 4 of 10. So several are trained, and a stuck one must be noticed.
3. **Before it acts, the director tries its best ideas in made-up futures.** That helped in all 17 trainings where it was measured, also the good ones.
4. **It learns once, in thousands of different factories**, on runs of a year that begin at any moment, and it never sees an end.

## The trial
The real simulator is too slow to try this 20 times, so `main.rs` is a small factory that thinks in weeks: ten steps, machines with the prices and delivery times of
`data/factory-with-machines-to-buy.json`, people as one group, queues, late orders, reputation, seasons, growth, and demand that sometimes jumps without a word. Every factory is another one.
All played 160 factories that nobody had seen, for 3 years, from an empty hall. The number is the profit of a week for each bike a week that was ordered at the start, in dollars. The same practice for all.

| Who decides | Average | Its trainings, one by one | Stuck |
|---|---|---|---|
| Genetic algorithm, learned on 3 years | 13.1 | 13.3, 13.0, 13.2, 13.2, 12.6 | 0 of 5 |
| Genetic algorithm, 1 year, and tries ahead | **12.3** | 13.8, 13.8, 13.6, 7.0, 13.4 | 1 of 5 |
| Genetic algorithm, 1 year | 10.8 | 13.1, 13.3, 13.2, 1.5, 12.7 | 1 of 5 |
| Both (genetic algorithm, then network), 1 year | 8.4 | 1.5, 13.2, 1.3, 12.7, 13.4 | 2 of 5 |
| Rule by hand, tuned, and tries ahead | 8.2 | 8.2, 8.2 | |
| Network, 1 year | 5.6 | 0.6, 1.3, 0.7, 12.5, 12.9 | 3 of 5 |
| Rule by hand, tuned | 5.2 | 5.4, 5.1 | |

- **Averages of 5 trainings differ less than their margin** (genetic algorithm against network, 3 years: +7.0 ± 7.7). What is clear is how often each gets stuck, and that a good training is worth more than twice the rule.
- **Why the network gets stuck:** two stuck ones were followed week by week, and neither ever let anybody go. That costs today and pays later. Trying larger changes (0.2 and not 0.05) made it worse.
- **Trying ahead:** each idea is played for a year in 8 made-up futures. +0.5 to +0.8 for a good training, +5.5 to +7.4 for a stuck one, about +3 for the rule; each beyond its margin.
- **Two more trainings** of the genetic algorithm (150 generations, `extra`) gave 12.8 and a stuck -2.1. That makes 2 stuck ones of 12.
- **Deciding every Monday matters,** for the good one: only every 4 weeks costs 5.6 ± 1.0, never again after the opening 21.1 ± 1.7. It had learned to be asked every Monday, so part of this is habit.
  For the stuck one it hardly mattered (+1.4 ± 0.8 with every 4 weeks, -6.1 ± 1.8 with never again).
- **One director for all factories:** one that learned in a single factory, with less practice (80 generations of 60 against 150 of 120), was 5.3 ± 3.9 worse there than the good general one, over 12 factories.
  It was 7.6 ± 4.2 better than the stuck one. So one for all is as good or better, but only if it is not stuck.
- **A year of practice is enough for 3 years of work, but only without a known end.** While it could see how much time was left, one of two trainings of a year fell to -1.2 over 3 years. Without it, the same one reached 13.3. (Its best generation was then also chosen on runs of 3 years, so part of the cure may be that.)
- **Cash first:** the first rule spent the whole budget on machines, could not pay the wages, and the factory died within weeks. The size of a budget has to include them.

## Both together, looked at again
- The genetic algorithm to the end, then the network from there: -0.12 ± 0.27, +0.02 ± 0.51, -0.35 ± 0.28, +0.06 ± 0.42, -0.40 ± 0.27 against a genetic algorithm that simply went on. It adds nothing, as in D-057.
- So the good combination is another one: each does the job that it does best.

## In the real simulator
- **130 days of orders in the small factory:** 13 s with the network on the floor, 2.6 s with the expert rule. So the director can't learn there: it needs the factory in weeks.
- **They fill 729 MB,** because every event is kept. Three years would need more than 4 GB, too much for a browser and for this Mac. The trial of 3 years was stopped.
- **The published network** loses against the expert rule in 6 of 8 runs of 130 days (tuning runs 5002 to 5009). It learned on 3 weeks. In busy seasons nobody keeps up without more machines and people.

## What others found
- One network trained on many kinds of stock problems beat the usual rules on 803 test cases it was not made for, by up to 8.8%, without learning again ([Temizöz and others](https://arxiv.org/html/2411.00515v3)).
- Trying each answer in simulated futures, with the same luck for all, and learning from the best one came within 0.2% of the optimum on small stock problems, where a usual deep learner was 3 to 7% off
  ([Deep Controlled Learning](https://arxiv.org/html/2011.15122v7)).
- Learning from the result of a whole run does not mind if a reward comes late ([Salimans and others](https://arxiv.org/abs/1703.03864)). That is how both of ours learn.
- Learning first in a cheap model and then in the exact one speeds it up in a service system ([2026 preprint](https://arxiv.org/pdf/2605.27556), read in a search summary).
- A survey of ways to combine evolution and reinforcement learning ([Li and others](https://arxiv.org/html/2401.11963v4), search summary) names many, but we found no study that says when a combination beats evolution alone.
- We found no study of exactly our question: machines and people of a factory, week by week.

## What this does not show
- It is a rough factory with invented numbers, not our simulator. The order of the ways may change there. So the plan asks again in the real one before anything is published (E25).
- All directors here choose people as one group; the real ones know only some steps.
- The rule by hand is mine and simple. A better one is possible.

`rustc --edition 2021 -O main.rs`, then `./main 5 120 160` (9 minutes), `./main extra 1`, `./main combo`, `./main stuck`. Throwaway code. `results.tsv` has every factory of the table.
