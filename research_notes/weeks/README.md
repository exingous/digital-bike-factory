# Does the quick factory rank plans like the real one? (E24-S03)

`rust/src/weeks.rs` plays a factory week by week, so that a director can practise in it (D-078). What
counts is that it says which of two plans earns more, as the real simulator does (expert rule on the
floor, 52 weeks). `weeks.py` has the test, written down before anything was fitted, and six fitted numbers.

**Yes: 35 of the 35 pairs that differ clearly, and the bar was 9 of 10. But that test was easy:** a
one-sentence guess does as well. So a harder one was added after it: the same change at two steps.

| Who says which plan earns more | Test: 100 factories, 35 clear pairs | Harder: 40 factories, 5 clear pairs | Harder, 12 pairs over 1 margin |
|---|---|---|---|
| The quick factory | 35 of 35 | 5 of 5 | 9 of 12 |
| "Nearer to what `reckon` says" | 35 of 35 | 1 of 5 | 2 of 12 |
| "Less is better" | 30 of 35 | | |
| "More is better" | 5 of 35 | | |
| "The fuller step" | | 5 of 5 | 11 of 12 |

Clear: more than 2 margins of error (95%, 4 order books) from 0. At 1 margin in the test: 59 pairs, quick
54, "nearer to reckon" 55. **No case shows the quick factory better than the best simple guess**, and on the
harder one "the fuller step" may well be better. 5 and 12 pairs are few.

## How far off its profit is

Middle of the sizes of the misses, in dollars a week, on the 100 test factories.

| Factories | How many | Real profit a week | Miss | Quick less real |
|---|---|---|---|---|
| All | 100 | -28,008 | 3,839 | -1,102 |
| Under 22 machines | 62 | -27,402 | 1,733 | -377 |
| 22 to 35 machines | 27 | -26,284 | 8,477 | -6,522 |
| **Over 35 machines** | 11 | -47,744 | 17,494 | **-16,148** |
| Quiet: busiest step under 70% | 20 | -35,235 | 2,677 | -2,353 |
| Busy: 70 to 90% | 59 | -26,284 | 3,743 | -1,018 |
| Overloaded: over 90% | 21 | -29,795 | 6,442 | +345 |

Large factories come out far too poor: don't trust its profit there, only its ranking, and that was
tested on few of them.

## The world a director would practise in

**These factories lose $28,000 a week in the middle in the real simulator, and only 8 of 800 runs earn.**
Only about 3 of 4 of the bikes they were opened for ever arrive, and what the sold ones leave after their
material ($63,000 a week) doesn't pay the wages ($46,000), rent and office ($35,000), and the rest.

## Speed

One play of 156 weeks, release build, Leo's Mac, fastest of 30, with the reading of the plan:

| Bikes a day | 100 | 250 | 500 |
|---|---|---|---|
| Milliseconds | 0.7 to 0.8 | 1.0 to 1.3 | 1.4 to 1.6 |

So **under 1 ms only for small factories**. Nearly all the time is the week loop itself.

## Left out

Who knows how fast anybody is, lessons (new people are as fast as the others), kinds of parts, wishes and
surprises (later price and wage rises too). Large machines count as ordinary ones. The six numbers hold for
the expert rule with the settings of `data/expert-rule-with-everything.json`; another floor needs a new fit.

## Run it

    python research_notes/weeks/weeks.py play fit     # also: play test, play places (1,360 runs in all)
    python research_notes/weeks/weeks.py fit
    python research_notes/weeks/weeks.py test         # the test and the table of misses
    python research_notes/weeks/weeks.py places       # the harder one

Start each with `PYTHONPATH=research_notes/weeks .venv/bin/`. The real runs are kept in `real.jsonl`, which
is not in git: playing them takes about a quarter of an hour on 3 cores.
