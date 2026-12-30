# The final comparison

**The neural network and the genetic algorithm tie: +$1,015 ± $1,128 a week.
The neural network wins against the expert rule: +$4,333 ± $735 a week.
The genetic algorithm wins against the expert rule: +$3,318 ± $992 a week.**

10 neural networks and 10 genetic algorithms learned from nothing, each with random numbers of its
own. Then all of them played the same test runs, 601 to 900: 300 normal, 300 calm and 300 hard ones.
Each is 3 weeks of orders. What counts is the profit of a week (D-046); the bikes on time are shown
beside it. Normal runs are the headline. How this is judged was fixed before the training, in D-037
of kb/04-decisions.md.

## Who wins

| Weeks  | Who                   | Against               | Profit a week      | On time         | Runs won | Verdict |
|--------|-----------------------|-----------------------|--------------------|-----------------|----------|---------|
| normal | 10 neural networks    | 10 genetic algorithms | +$1,015 ± $1,128   | 100.0% : 99.9%  | 58.0%    | **tie** |
| normal | 10 neural networks    | expert rule           | +$4,333 ± $735     | 100.0% : 100.0% | 99.0%    | **win** |
| normal | 10 genetic algorithms | expert rule           | +$3,318 ± $992     | 99.9% : 100.0%  | 92.0%    | **win** |
| calm   | 10 neural networks    | 10 genetic algorithms | +$1,202 ± $1,754   | 100.0% : 100.0% | 69.3%    | **tie** |
| calm   | 10 neural networks    | expert rule           | +$3,876 ± $799     | 100.0% : 100.0% | 97.3%    | **win** |
| calm   | 10 genetic algorithms | expert rule           | +$2,674 ± $1,634   | 100.0% : 100.0% | 86.0%    | **win** |
| hard   | 10 neural networks    | 10 genetic algorithms | +$12,202 ± $10,378 | 98.2% : 96.4%   | 64.3%    | **win** |
| hard   | 10 neural networks    | expert rule           | +$2,248 ± $2,585   | 98.2% : 98.8%   | 84.0%    | **tie** |
| hard   | 10 genetic algorithms | expert rule           | -$9,953 ± $10,349  | 96.4% : 98.8%   | 58.3%    | **tie** |

Profit a week: how much more the first one makes on average, ± the margin of error (95%). It covers
the luck of the runs and that of the 10 trainings. A win or a loss needs a difference larger than
the margin; anything else is a tie. On time: the share of the bikes, of the first one and of the
other. Runs won: in how many of them the first one earns more.

## All the profits

|                                 | normal   | on time | calm     | on time | hard     | on time |
|---------------------------------|----------|---------|----------|---------|----------|---------|
| neural network 1 (published)    | $37,132  | 100.0%  | $36,238  | 100.0%  | $29,494  | 98.3%   |
| neural network 2                | $37,560  | 100.0%  | $37,261  | 100.0%  | $29,905  | 98.2%   |
| neural network 3                | $34,984  | 100.0%  | $34,330  | 100.0%  | $23,618  | 97.4%   |
| neural network 4                | $37,731  | 100.0%  | $37,438  | 100.0%  | $32,766  | 98.7%   |
| neural network 5                | $37,342  | 100.0%  | $36,832  | 100.0%  | $28,633  | 98.2%   |
| neural network 6                | $36,962  | 100.0%  | $36,259  | 100.0%  | $31,165  | 98.6%   |
| neural network 7                | $36,683  | 100.0%  | $36,192  | 100.0%  | $26,283  | 97.8%   |
| neural network 8                | $38,089  | 100.0%  | $37,580  | 100.0%  | $30,892  | 98.7%   |
| neural network 9                | $37,535  | 100.0%  | $37,129  | 100.0%  | $28,019  | 97.6%   |
| neural network 10               | $36,190  | 100.0%  | $35,457  | 100.0%  | $31,787  | 98.8%   |
| **average of the 10**           | $37,021  | 100.0%  | $36,472  | 100.0%  | $29,256  | 98.2%   |
| middle one of these profits     | $37,237  |         | $36,546  |         | $29,700  |         |
| spread                          | $899     |         | $1,008   |         | $2,750   |         |
| genetic algorithm 1 (published) | $36,146  | 99.9%   | $36,102  | 100.0%  | $20,655  | 97.0%   |
| genetic algorithm 2             | $33,846  | 99.8%   | $34,289  | 100.0%  | $16,839  | 96.6%   |
| genetic algorithm 3             | $36,827  | 100.0%  | $36,252  | 100.0%  | $22,386  | 96.5%   |
| genetic algorithm 4             | $35,547  | 100.0%  | $35,540  | 100.0%  | $25,451  | 97.7%   |
| genetic algorithm 5             | $34,220  | 99.6%   | $35,465  | 99.8%   | $26,697  | 97.8%   |
| genetic algorithm 6             | $37,402  | 100.0%  | $29,452  | 100.0%  | $6,704   | 95.2%   |
| genetic algorithm 7             | $36,090  | 99.8%   | $35,198  | 100.0%  | -$17,502 | 91.3%   |
| genetic algorithm 8             | $35,930  | 99.9%   | $36,549  | 100.0%  | $20,284  | 97.5%   |
| genetic algorithm 9             | $37,253  | 100.0%  | $37,205  | 100.0%  | $18,414  | 96.4%   |
| genetic algorithm 10            | $36,798  | 100.0%  | $36,647  | 100.0%  | $30,618  | 98.6%   |
| **average of the 10**           | $36,006  | 99.9%   | $35,270  | 100.0%  | $17,055  | 96.4%   |
| middle one of these profits     | $36,118  |         | $35,821  |         | $20,469  |         |
| spread                          | $1,197   |         | $2,208   |         | $13,753  |         |
| expert rule                     | $32,688  | 100.0%  | $32,596  | 100.0%  | $27,008  | 98.8%   |
| oldest first                    | -$1,618  | 98.1%   | $880     | 98.7%   | -$61,470 | 87.8%   |
| closest deadline first          | $2,988   | 99.8%   | $3,590   | 99.9%   | -$50,953 | 91.0%   |
| quickest first                  | -$50,803 | 92.1%   | -$30,098 | 95.6%   | -$85,573 | 86.8%   |

Spread: how far one training typically is from the average of the 10 (standard deviation).
Published: neural network 1 and genetic algorithm 1, the middle ones on 300 tuning runs, chosen
before any of these played a test run.

## The 10 neural networks before they learned

|                                   | normal    | on time | calm      | on time | hard      | on time |
|-----------------------------------|-----------|---------|-----------|---------|-----------|---------|
| neural network 1 before learning  | -$155,643 | 84.9%   | -$107,459 | 91.5%   | -$225,400 | 75.1%   |
| neural network 2 before learning  | -$159,305 | 81.5%   | -$92,660  | 91.1%   | -$268,522 | 65.8%   |
| neural network 3 before learning  | -$21,941  | 97.2%   | -$9,700   | 99.0%   | -$47,533  | 92.2%   |
| neural network 4 before learning  | -$104,668 | 87.0%   | -$64,050  | 93.7%   | -$184,415 | 74.6%   |
| neural network 5 before learning  | -$259,344 | 67.2%   | -$180,919 | 79.6%   | -$412,653 | 50.2%   |
| neural network 6 before learning  | -$105,496 | 89.1%   | -$68,025  | 96.4%   | -$206,920 | 76.4%   |
| neural network 7 before learning  | -$122,152 | 83.2%   | -$86,219  | 88.6%   | -$186,882 | 74.1%   |
| neural network 8 before learning  | -$66,041  | 87.2%   | -$37,797  | 93.9%   | -$100,464 | 83.3%   |
| neural network 9 before learning  | -$280,306 | 72.2%   | -$176,801 | 85.2%   | -$405,625 | 56.4%   |
| neural network 10 before learning | -$187,704 | 81.4%   | -$159,242 | 87.3%   | -$230,632 | 73.7%   |
| **average of the 10**             | -$146,260 | 83.1%   | -$98,287  | 90.6%   | -$226,905 | 72.2%   |
| middle one of these profits       | -$138,897 |         | -$89,440  |         | -$216,160 |         |
| spread                            | $80,688   |         | $58,275   |         | $115,547  |         |

## What each choice brings

| The choice to                       | neural network 1 | genetic algorithm 1 | expert rule    |
|-------------------------------------|------------------|---------------------|----------------|
| convert a machine                   | -$64 ± $148      | +$0 ± $1            | +$111 ± $108   |
| pay for an express part             | +$0 ± $0         | +$0 ± $0            | +$64 ± $220    |
| pay a mechanic to stay              | +$53 ± $202      | +$0 ± $1            | -$12 ± $116    |
| call in the other mechanic          | -$18 ± $134      | +$0 ± $25           | -$85 ± $127    |
| let people wait on purpose          | +$0 ± $0         | +$8 ± $13           | +$4,927 ± $291 |
| let bikes wait beside their machine | +$659 ± $292     | -$3 ± $30           | +$948 ± $200   |
| let somebody learn a second step    | +$0 ± $0         | +$0 ± $0            | +$0 ± $0       |
| ask for seasonal people             | +$3,204 ± $1,137 | +$3,889 ± $1,016    | +$1,261 ± $856 |

Profit a week that the choice brings, ± the margin of error (95%): the same one plays 100 tuning
runs (5001 to 5100) with the choice, and in the same factory without it. Below 0: it would be better
off without.

Played with commit 1dbb903c91b8d7640c5b8b3fc8d52757d36a0c8b.
