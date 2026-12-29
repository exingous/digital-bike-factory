# Is there money to win above the expert rule? (E15-S10)
29 December 2026. Throwaway code on branch `dbf-1510-look-ahead-code`, measured on main at `0667544`.

## The player
At a choice it copies the run, gives each answer the same few made-up futures, plays each copy on with the expert rule
tuned for this factory, and takes the answer with the best average profit. It leaves the expert's answer only if the
other one is better by 2 standard errors over those futures.

A made-up future is new orders, step times, breakdowns, illnesses (also how long today's ill stay away), needed
reputation and time left of running jobs, all drawn from the rules of the factory. True speeds are dropped: it plans
with the learned ones. What is broken now, its part's arrival and its repair time stay: they are seen.

## How to repeat
On the code branch, after `uv sync`:
```
.venv/bin/python research_notes/look-ahead/look.py data/factory-with-everything.json out.json --kinds stay --runs 8 --futures 8 --days 3
```
`--proof` changes what really comes later and counts the choices whose numbers stay the same. `--mornings job` is the
second player: each morning it picks one of 19 settings of the expert rule for that day.
