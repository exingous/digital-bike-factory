# The final comparison

**The neural network wins against the genetic algorithm: +0.70 ± 0.35 points.
The neural network wins against the expert rule: +2.40 ± 0.39 points.**

5 neural networks and 5 genetic algorithms learned from nothing, each with random numbers of its
own. Then all of them played the same test weeks, 301 to 600: 300 normal, 300 calm and 300 hard
ones. The score is the share of the points that could be won, out of 100. Normal weeks are the
headline. How this is judged was fixed before the training, in D-037 of kb/04-decisions.md.

## Who wins

| Weeks  | The 5 neural networks against   | Points       | Weeks won | Verdict |
|--------|---------------------------------|--------------|-----------|---------|
| normal | average of 5 genetic algorithms | +0.70 ± 0.35 | 85.0%     | **win** |
| normal | expert rule                     | +2.40 ± 0.39 | 97.3%     | **win** |
| calm   | average of 5 genetic algorithms | +0.16 ± 0.28 | 42.3%     | **tie** |
| calm   | expert rule                     | +1.37 ± 0.31 | 91.3%     | **win** |
| hard   | average of 5 genetic algorithms | +1.17 ± 0.50 | 94.0%     | **win** |
| hard   | expert rule                     | +3.53 ± 0.51 | 99.0%     | **win** |

Points: how much higher the average score of the 5 networks is, ± the margin of error (95%). It
covers the luck of the weeks and that of the 5 trainings. A win or a loss needs a difference larger
than the margin; anything else is a tie.

## All the scores

|                                 | normal | on time | calm  | on time | hard  | on time |
|---------------------------------|--------|---------|-------|---------|-------|---------|
| neural network 1                | 93.22  | 91.3%   | 95.49 | 95.5%   | 89.40 | 83.9%   |
| neural network 2                | 92.61  | 90.7%   | 95.12 | 95.0%   | 88.57 | 83.4%   |
| neural network 3 (published)    | 92.91  | 91.1%   | 95.31 | 95.2%   | 89.24 | 84.3%   |
| neural network 4                | 93.13  | 91.5%   | 95.54 | 95.5%   | 89.47 | 84.7%   |
| neural network 5                | 93.04  | 91.1%   | 95.46 | 95.3%   | 89.20 | 83.8%   |
| **average of the 5**            | 92.98  | 91.1%   | 95.39 | 95.3%   | 89.17 | 84.0%   |
| middle one of these scores      | 93.04  |         | 95.46 |         | 89.24 |         |
| spread                          | 0.24   |         | 0.17  |         | 0.36  |         |
| genetic algorithm 1             | 92.11  | 89.1%   | 95.09 | 94.5%   | 87.89 | 81.5%   |
| genetic algorithm 2             | 92.29  | 89.7%   | 95.37 | 95.0%   | 88.19 | 82.4%   |
| genetic algorithm 3             | 92.35  | 89.5%   | 95.18 | 94.6%   | 87.86 | 81.3%   |
| genetic algorithm 4             | 92.37  | 89.6%   | 95.31 | 94.7%   | 88.03 | 81.8%   |
| genetic algorithm 5 (published) | 92.29  | 89.3%   | 95.19 | 94.5%   | 88.06 | 81.3%   |
| **average of the 5**            | 92.28  | 89.4%   | 95.23 | 94.7%   | 88.01 | 81.7%   |
| middle one of these scores      | 92.29  |         | 95.19 |         | 88.03 |         |
| spread                          | 0.10   |         | 0.11  |         | 0.14  |         |
| expert rule                     | 90.58  | 87.3%   | 94.02 | 93.4%   | 85.64 | 78.7%   |
| oldest first                    | 22.88  | 10.9%   | 33.44 | 23.8%   | 18.64 | 6.0%    |
| closest deadline first          | 25.10  | 9.8%    | 38.67 | 24.1%   | 20.35 | 5.7%    |
| quickest first                  | 55.24  | 45.4%   | 64.17 | 61.8%   | 49.85 | 35.3%   |

Spread: how far one training typically is from the average of the 5 (standard deviation). Published,
in data/: neural network 3 and genetic algorithm 5, the middle ones on 300 tuning weeks, chosen
before any of these played a test week.

## The 5 neural networks before they learned

|                                  | normal | on time | calm  | on time | hard  | on time |
|----------------------------------|--------|---------|-------|---------|-------|---------|
| neural network 1 before learning | 41.64  | 43.6%   | 49.07 | 56.7%   | 36.90 | 33.2%   |
| neural network 2 before learning | 32.88  | 8.2%    | 38.55 | 16.6%   | 30.06 | 4.8%    |
| neural network 3 before learning | 50.03  | 51.4%   | 55.94 | 62.7%   | 45.21 | 42.2%   |
| neural network 4 before learning | 38.45  | 24.8%   | 57.97 | 54.9%   | 30.68 | 14.7%   |
| neural network 5 before learning | 48.95  | 40.9%   | 57.66 | 53.6%   | 43.46 | 30.7%   |
| **average of the 5**             | 42.39  | 33.8%   | 51.84 | 48.9%   | 37.26 | 25.1%   |
| middle one of these scores       | 41.64  |         | 55.94 |         | 36.90 |         |
| spread                           | 7.21   |         | 8.25  |         | 7.02  |         |

## What the slider for saving paint brings and costs

|                      | Colour changes a week at 0 | at 0.5 | at 1 | saved at 0.5 | saved at 1   | points lost at 0.5 | points lost at 1 |
|----------------------|----------------------------|--------|------|--------------|--------------|--------------------|------------------|
| neural network 1     | 392                        | 350    | 322  | 42.02 ± 1.71 | 69.57 ± 1.84 | 0.47 ± 0.10        | 1.25 ± 0.12      |
| neural network 2     | 388                        | 351    | 327  | 37.11 ± 1.78 | 60.73 ± 1.87 | 0.31 ± 0.12        | 0.96 ± 0.13      |
| neural network 3     | 377                        | 337    | 313  | 40.22 ± 1.66 | 63.76 ± 1.89 | 0.35 ± 0.12        | 1.10 ± 0.12      |
| neural network 4     | 393                        | 344    | 314  | 49.05 ± 1.87 | 78.47 ± 2.02 | 0.43 ± 0.12        | 1.35 ± 0.12      |
| neural network 5     | 391                        | 346    | 316  | 45.45 ± 1.85 | 75.67 ± 1.88 | 0.51 ± 0.13        | 1.31 ± 0.14      |
| **average of the 5** | 388                        | 345    | 319  | 42.77        | 69.64        | 0.41               | 1.19             |

Averages of the normal weeks. At 0 only the points count, as in all the tables above. Here ± covers
only the luck of the weeks. That of the training shows from row to row.

Played with commit 32e07202641b95734ef41caa68d8be2a26a3ae97.
