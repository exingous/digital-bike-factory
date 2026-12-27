# Which machine to buy: is a clever search needed? (26 December 2026)

No. There are only 10 kinds of machines, so each purchase can simply be tried. That is about a minute on the Mac for all purchases and sales.

One machine more or less, the same 200 tuning weeks (13301 to 13500), run by the published network. Profit of a week against today ($26,662), in dollars:

| Step | One more | One less |
|---|---|---|
| Cut | +274 ± 332 | -2,883 ± 611 |
| Bend | +889 ± 392 | -26,540 ± 963 |
| Weld | +69 ± 259 | -309 ± 336 |
| Sand | +179 ± 329 | -837 ± 501 |
| Paint | +2,574 ± 446 | -38,161 ± 1078 |
| Decals | +570 ± 354 | -2,575 ± 788 |
| Wheels | +119 ± 359 | -3,554 ± 474 |
| Drivetrain | +542 ± 349 | -14,583 ± 840 |
| Assemble | +615 ± 270 | -6,133 ± 492 |
| Test | +1,298 ± 331 | -63,238 ± 1583 |

- **Paint and Test together:** +3,915 ± 551 with the network and +3,927 ± 577 with the genetic algorithm (200 other weeks, 13101 to 13300). About the sum of the two, so purchases can be found one after the other.
- **Who runs the factory hardly matters for the choice:** Paint and Test come first and second with both. Smaller gains change places, so only large ones are to be trusted.
- **The place hardly matters:** six free places for each step, 40 weeks: the differences are smaller than the margin of error.
- **Limits:** the new machine never breaks, nobody is hired, the network was not trained again, and only one pair was tried.

`market.py` tries all places with 40 weeks, `judge.py` and `all.py` play the 200 weeks: `uv run python research_notes/machine-choice/all.py research_notes/machine-choice`. Throwaway code.
