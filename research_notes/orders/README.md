# Orders like in a real factory, and a second size (26 December 2026)

Leo asked: what happens when an order is refused, is saying no realistic, and could orders come as several bikes of one colour?

## What refusing does today
Nothing but losing the sale: no penalty, and the customer never minds. So the methods use it all the time. The published network refuses 152 of 1,100
bikes a week, about 1 in 7 (100 tuning weeks, 14001 to 14100). If it has to say yes, the week goes from +$25,342 to -$37,135.

The reason is the deadlines: 1.5 to 4 times the work means that a normal bike is due 2 to 7 opening hours after it was ordered. With 220 bikes a day that can't work.

## What real factories do
- In the usual models of factories that build to order, every order is taken and the customer gets a later date when it is busy; refusing starts only
  above a limit ([a study with both](https://research.sabanciuniv.edu/42747/1/Pricing_LT_BV_EJOR.pdf)).
- Bikes are ordered in numbers: 100 of one model for a rental fleet with its own design ([Sun Bicycles](https://help.jbi.bike/en-US/sun-bicycles-fleet-program-955298)).
  Nothing was found about how many of one colour a shop orders. **So the sizes below are invented.**
- 400 bikes a day, built to order, is a real size ([Belgian Cycling Factory](https://www.bikeradar.com/features/opinion/cycling-industry-booms-and-busts), number from a search result, the page was not read).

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

`packs.py` makes the weeks, `big.py` the large factory; `rules.py`, `worst_weeks.py` and `sizes.py` measure (`uv run python research_notes/orders/sizes.py`). Throwaway code.
