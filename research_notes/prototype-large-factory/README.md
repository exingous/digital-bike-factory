# Prototype: can a neural network run a large factory?
22 December 2026. Throwaway code: it was written to answer questions, not to be kept or read
line by line. The product takes ideas and numbers from it, not code.

## Setup
10 steps, 30 machines, 40 workers in 2 shifts of 20, 12 models, 200 orders arriving over 14
hours, 10% rush orders, 5 breakdowns a day, step times varying by about 20%. The factory
and the days were invented here, and tuned to be busy enough that good and bad choices
differ. Score: +1 for on time, down to -1 for 2 h late; rush orders count 3 times; out of 100.

## Results on 300 days nobody trained on
| Who chooses | Score | Orders on time |
|---|---|---|
| Oldest first | -12.2 | 39% |
| Closest deadline first | 0.5 | 39% |
| Expert rule (ATCS), tuned on other days | 82.8 | 88.2% |
| Network, untrained (2 seeds) | 2.5 and 23.1 | 56% and 68% |
| Network, taught by the expert rule, then practice (2 seeds) | 91.7 and 91.6 | 95.1% and 94.3% |
| Genetic algorithm, 18 weights (3 seeds) | 91.6, 92.0 and 92.2 | 94.6 to 95.2% |
| Network, taught by the genetic algorithm, then one large practice round (2 seeds) | 92.2 and 92.5 | 95.2% and 95.4% |

- The network beats the expert rule on 97% of the days (+8.9 and +8.7, margin 0.5).
- **It does not clearly beat the genetic algorithm:** +0.3 ±0.35 and +0.6 ±0.35 when taught by it.
- With less practice the result depended on luck: +7.2, +5.6 and +2.4 for three seeds.
- Practice helps for about 2 rounds, then the score goes up and down. The round kept is the
  one with the best score on tuning days.
- Playing one choice to the end of the day has luck of about 3.1 points; the real difference
  between the two best choices is about 0.4. Many replays are needed: this is the main
  difficulty of the learning. A planner that trusts 2 replays per option does much worse
  than the genetic algorithm (77% on time against 96%, 12 days).
- What-ifs, 150 days, an earlier network (score 90.1): 3 of 5 welding machines down for 4 h, 89.4%
  on time against 83.3% for the expert rule; 30% rush orders, 83.6% against 75.5%; loose
  deadlines, no difference (98%).
- 80 simulated days passed an independent check of every floor rule.
- One day takes about 4 ms with the network. Training takes 2 to 5 minutes on a laptop (M3, 8 GB).

## Different from the real project
Here a free worker picked a job, and a broken machine finished its job first. The project lets one
brain choose worker, bike and machine together (D-021), pauses the job (D-022) and needs a mechanic
for repairs of 30 minutes to days (D-023), so these
numbers must be measured again.

## Not known
How much better than the genetic algorithm anything could be; whether attention helps;
whether this holds for another factory.

## Run it
From the repository root, `D` being this folder:

    D=research_notes/prototype-large-factory
    uv run --isolated --locked --with numba --with torch python $D/show.py $D 8000 5000 6 0   # train, 5 min
    uv run --isolated --locked --with numba --with torch python $D/rl.py $D 1 560             # genetic algorithm as teacher, 10 min
    uv run --isolated --locked --with numba --with torch python $D/export.py $D docs/preview.html

`check.py` needs a trained network saved as `best.pkl`; `room.py`, `big.py` and `fitbig.py` need `rl1.pkl`.
Trained networks (`*.pkl`) are not kept in git.
