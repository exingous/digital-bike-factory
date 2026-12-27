# Orders like in a real factory, and a second size (26 December 2026)

Leo asked: what happens when an order is refused, is saying no realistic, and could orders come as several bikes of one colour?

## What refusing does today
Nothing but losing the sale: no penalty, and the customer never minds. So the methods use it all the time. The published network refuses 152 of 1,100
bikes a week, about 1 in 7 (100 tuning weeks, 14001 to 14100). If it has to say yes, the week goes from +$25,342 to -$37,135.

The reason is the deadlines: 1.5 to 4 times the work means that an average bike is due 2.5 to 6.6 opening hours after it was ordered. With 220 bikes a day that can't work.

## What real factories do
Only the summaries of the search results were read, not the pages themselves.

- In the usual models of factories that build to order, every order is taken and the customer gets a later date when it is busy; refusing starts only
  above a limit ([a study with both](https://research.sabanciuniv.edu/42747/1/Pricing_LT_BV_EJOR.pdf)).
- Bikes are ordered in numbers: at least 100 of one model if a fleet wants its own design ([Sun Bicycles](https://help.jbi.bike/en-US/sun-bicycles-fleet-program-955298)).
  Nothing was found about how many of one colour a shop orders. **So the sizes below are invented.**
- A Belgian factory (Bike Central, BCF) is said to build up to 400 custom bikes a day, so 440 is a size that exists.

## The rules that were tried
- An order is 1 to 12 bikes of one model and one colour, 4 on average. Each bike moves through the factory by itself, so the simulator does not change.
- It is due after half a day to 2 days of opening hours; a rush order after a quarter to three quarters of a day.
- Nobody says no.

## Results
Small factory, 220 bikes a day, the published network, 200 weeks (7001 to 7200):

| | Profit a week | Weeks with a loss | Worst week |
|---|---|---|---|
| Every order is taken | $39,381 | 1 of 200 | -$16,400 |
| Orders may be refused, without a cost | $32,539 | 0 of 200 | about $2,000 |

- **Taking every order earns $6,842 ± 519 more.** The network refuses too much here, because it learned with the old deadlines.
- **A rare week goes very wrong:** 5 of 600 other weeks end below -$20,000, the worst at -$139,370. Two paint booths or a test bench are broken for days. In one
  week of the prototype (-$161,621) the network turned one of the two decals tables into an assembly bench, then the other one broke. It never learned to live without
  saying no. The genetic algorithm earns $31,100 in that week.
- **It does not get too easy:** closest deadline first loses $18,450 a week, with 83% on time (60 weeks). The network is $3,787 ± 1,684 ahead of the expert rule there,
  and ties with the genetic algorithm (-$1,267 ± 1,576). With 240 bikes a day it is behind the genetic algorithm by $13,376 ± 5,641.
- **The advice changes:** a paint booth stays the best purchase (+$1,672 ± 564, and +$2,867 ± 1,645 on 200 other weeks). A test bench no longer pays off:
  on top of the paint booth it adds $109 ± 99 a week.

## A large factory
Twice the machines (60), people (80), mechanics, carts, daily costs, breakdowns and bikes (440 a day), on a map of its own. 40 weeks (8001 to 8040), same rules:

| | Network | Genetic algorithm | Expert rule | One week, 8 cores |
|---|---|---|---|---|
| Small | $38,997 | $39,221 | $32,262 | 16.5 ms |
| Large | $86,016 | $86,568 | $71,508 | 71.1 ms |

- More than twice the profit: with 6 paint booths, some can stay on one colour (about 320 colour changes a week instead of 2 x 250).
- The network from the small factory is $14,508 ± 494 ahead of the expert rule there, and slightly behind the genetic algorithm (-$553 ± 393).
- A training takes about 4 times longer: about an hour instead of about a quarter.

## Limits
Nobody was trained for these rules. The sizes of the orders, the deadlines and the large factory are invented. The late penalty is still 5% for each hour, which may be hard when
orders are due in days.

# Orders in big batches, due in 7 to 14 days (Leo, later the same day)

Leo: orders come in big batches, mostly at the start of the week, each with a date 7 to 14 days later; some are express; the factory decides when to build what.

- **How realistic?** It is quick, but possible for a factory that has its parts in stock. Found on the web: 7 days if the frame is in stock, 2 to 3 weeks for bikes that a
  shop builds to order, 4 to 12 weeks for made-to-measure frames. No page gave the date that a large factory promises to its shops. Read in summaries of search results.
- **Tried:** 70% of the week's bikes arrive on Monday morning, the others at any moment. Due in 5 to 10 working days, 1 in 10 orders is express: 1 to 3 days. 12 runs of
  three weeks of orders, then 6 days to finish. Profit of the whole run:

| Bikes a week | Network | Genetic algorithm | Expert rule |
|---|---|---|---|
| 1,100 | $101,000, 99.0% on time | $99,000, 99.6% | $94,000, 100% |
| 1,250 | $122,000, 91.8% | $160,000, 98.1% | $160,000, 100% |
| 1,400 | -$119,000, 62.1% | $100,000, 75.2% | $118,000, 89.5% |

- **250 bikes a day** fill the factory without drowning it. "Closest deadline first" loses $82,000 with them.
- **The published network is no good here:** it learned with dates of a few hours. That is the proof that a network has to be trained for its own factory and orders.
- **There is much to win:** if changing colour were free, a week would earn $13,282 ± 330 more with 1,250 bikes, and $51,982 ± 12,011 with 1,400. Nobody can win all of that, but
  building bikes of one colour together, on the right day, is a real decision now.
- **It is slower:** a run takes 357 ms instead of 26 ms, because so many bikes wait. In a choice between 157 options only 46 are different: bikes of the same order in the same state
  are the same choice. Counting them once should make it about 3 times faster (not built yet).

**Then Leo chose 14 to 21 days, and 7 to 14 for express** (`later_dates.py`, 6 runs only). With 1,250 bikes a week every method has at least 99.9% on time, also "closest deadline first".
The published network earns $164,000 in a run, the genetic algorithm $161,000, the expert rule $154,000. So being late is no danger any more, unless something is missing: the stock of D-065.

**Is the trained network only "one colour at a time"?** (`one_colour.py`, 10 tuning runs, 27 December.) No. A rule by hand that starts all bikes of one colour, then the next, has 27 colour changes a
week, the network 45, but the rule earns $5,700 a week and the network $48,468: with the rule, people and machines wait. Three colours at a time was worse. Other simple rules were not tried.

`weeks.py` makes these orders; `load.py`, `ceiling.py` and `slow.py` measure.

`packs.py` makes the weeks, `big.py` the large factory; `rules.py`, `worst_weeks.py` and `sizes.py` measure (`uv run python research_notes/orders/sizes.py`). Throwaway code.
