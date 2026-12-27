# What the factory can learn about its people (26 December 2026)

Leo: each person can do some steps, some are faster than others, the numbers come from past work and change with time; use them to place people, and to see whom to train or let go.

Steps and speeds exist since the beginning (data/factory.json), but every method knows them from the start. Tried here, small factory, 1,250 bikes a week, expert rule, 12 runs of 3 weeks:

- **Speeds can be learned from finished jobs, quickly.** After 1 day 79 of 116 skills have at least 5 jobs. After 5 days it is 111, and the error of the speed is 3.9% in the
  middle, below 7.7% for 9 of 10. Without any history, a week is enough for a first picture.
- **Speed does not tell who matters.** The factory was played 40 times, each time without one person (their wage is saved):

| Without | Average speed | Profit a week | Why |
|---|---|---|---|
| Noah | 1.03 | -$105,212 ± 7,042 | one of only two who can sand in the evening |
| Daniel | 1.00 | -$17,625 ± 13,016 | one of only two who can sand in the morning |
| Nora | 1.00 | +$1,766 ± 167 | paints well, but so do many others |
| Zoe | 1.10 | +$1,635 ± 182 | the same |

  The link between average speed and worth is weak (correlation 0.16). A list of the slowest people would point at the wrong ones.
- **The same trick as for machines (D-059) works for people:** try each change on the same weeks. Teaching one more person sanding brings nothing while everybody is there
  (+$111 ± 298): it is an insurance for the day when Noah is ill.
- **The law:** in the European Union an AI that judges workers or decides about letting them go counts as high-risk: people have to be told, a human decides, and the reasons can be asked for
  ([summary for employers](https://www.eversheds-sutherland.com/en/global/insights/eu-ai-act-high-risk-ai-systems-in-employment), read as a search result, no legal advice).

`people.py` measures: `uv run python research_notes/people/people.py 12`, about 100 seconds. Throwaway code.
