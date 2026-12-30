# Earlier results

The factory grew step by step: first points, then money, then stock, reputation and seasons. Each step was measured. These
are the results from before the final test of today's factory, which is in the [README](../README.md).

## Orders in batches, due in weeks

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
  ([D-071](../kb/04-decisions.md)). Nobody was trained or tuned again, so the program warns that they were made for another factory.
  These numbers were measured again with today's rule. The averages moved by $1 at most, because so few bikes are late.

**The rest is about an older factory.** Until December 26 an order was one or two bikes, due within hours, more was ordered than
the factory could build, and an order could be turned down ([D-061](../kb/04-decisions.md)).

## A first look at playing for money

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

## The judged comparison, before money

5 neural networks and 5 genetic algorithms learned from nothing, each with its own random numbers and as much
practice: 54,000 weeks. Then all of them played the same 300 test weeks of 1000 orders, once. How to judge was
written down before the training ([D-037](../kb/04-decisions.md)).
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
table now. The factory and its weeks are invented. Every score is in [results/final-comparison.md](../results/final-comparison.md).

**The three best know the floor.** They see which waiting areas are full and which machines are blocked, and they
count the usual time of the ways that a bike still has to go. Counting the ways is worth 0.2 points to the
expert rule and to the genetic algorithm. Also telling these two how far each single job leads gave nothing.
(Measured once with throwaway code, so no command repeats it. Not tried with the network.)

In `results/runs.tsv`, all lines are from before money, with 200 orders a day. Only those of the final comparison were
played with carts, and the first 60 even before the room between the steps was limited.

## What the prototype showed

Before this code, a throwaway prototype asked whether a network can learn such a job at all. It can:
with training, its share of orders on time went from 56% and 68% (2 runs) to 94% and 95%. A genetic
algorithm did as well, 95%, without any network.

Don't compare these numbers with the table above: the prototype played single days, in a simpler
factory where any number of bikes could wait. Its expert rule had 88% of the orders on time; today's,
with little room, has 94% on single days (300 made-up ones that it was not tuned on). So the network now
has much harder opponents. Details: [the prototype's notes](../research_notes/prototype-large-factory/README.md).
Clickable sketch of the future page: download and open [docs/preview.html](preview.html).

