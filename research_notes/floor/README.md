# What makes a floor interesting? (E12-S01)
24 December 2026. Throwaway code, no AI trained (D-032). It answers two questions: how bikes travel
(E12-S02) and how exact the map is (E12-S03).

## The answer
- **No rule of the floor changes who wins.** The genetic algorithm stays 1.5 to 2 points ahead of the
  expert rule, and quickest first stays more than 30 behind, with or without travel or carts, up to
  doubled distances and as long as there are enough carts. Do not build travel hoping that the network wins by more.
- **What travel does bring: a place gets a value.** With 4 carts a good floor is worth 2.2 to 2.4 points more
  than the worst one. If travel only takes time, 0.7: hardly anything.
- **Carts have a cliff.** 4 are enough, 3 cost 2.7 points more, with 2 the factory collapses (90 → 28).
- **One more machine matters at two steps only:** Paint (+3.0) and Test (+2.5). Both are worth
  more because room is limited: +1.6 and +0.8 without that limit. That is a good base for the market (E13).

## Results
Points out of 100, averages over the same 400 tuning weeks (1001 to 1400) for all; ± is the 95% margin
of the difference. "Tuned again": the expert rule tuned for that floor, on tuning weeks 1 to 640; a dash
means not done. A second tuning of today's factory gave +0.04 ± 0.11, so that is the luck of tuning.

| Rule of the floor | Quickest first | Expert, today's settings | Compared with today | Expert, tuned again |
|---|---|---|---|---|
| **Today**: bikes jump to the next step | 54.5 | 90.3 | | 90.3 |
| **Travel only takes time**, good floor | 53.2 | 87.6 | −2.73 ± 0.12 | 87.6 |
| worst floor | 52.8 | 86.9 | −3.43 ± 0.12 | 86.9 |
| good floor, all distances doubled | 52.3 | 86.2 | −4.07 ± 0.14 | – |
| worst floor, doubled | 51.3 | 84.0 | −6.29 ± 0.15 | – |
| good floor, 4 times | 50.8 | 83.0 | −7.34 ± 0.14 | – |
| worst floor, 4 times | 48.5 | 77.2 | −13.14 ± 0.19 | 78.0 |
| **Carts**, good floor: 2 | 27.1 | 27.9 | −62.35 ± 0.83 | – |
| 3 | 51.1 | 83.0 | −7.32 ± 0.15 | 83.3 |
| 4 | 52.0 | 85.6 | −4.65 ± 0.13 | 85.6 |
| 4, the nearest bike first | 52.1 | 85.9 | −4.43 ± 0.13 | – |
| 5 | 52.3 | 86.1 | −4.17 ± 0.13 | – |
| 8 | 52.6 | 86.8 | −3.52 ± 0.13 | – |
| 30 | 52.6 | 86.7 | −3.64 ± 0.13 | – |
| Carts, worst floor: 3 | 47.3 | 43.0 | −47.27 ± 0.78 | – |
| 4 | 51.1 | 83.2 | −7.09 ± 0.14 | 83.4 |
| 8 | 51.7 | 84.9 | −5.40 ± 0.14 | – |
| 4 carts, but the bike waits *on* its machine | 47.1 | 69.1 | −21.18 ± 0.45 | 72.4 |
| **The worker pushes** and stays there, good floor | 47.7 | 75.8 | −14.46 ± 0.35 | 78.4 |
| and walks back, good floor | 46.2 | 73.5 | −16.78 ± 0.34 | – |

One extra machine beside its sisters, with its 2 waiting places (expert rule, today's settings):

| One more at | No limit of places | Today, 2 places | 4 carts, good floor |
|---|---|---|---|
| **Paint** | +1.59 ± 0.25 | **+2.99 ± 0.47** | **+3.56 ± 0.48** |
| **Test** | +0.77 ± 0.17 | **+2.47 ± 0.59** | **+2.53 ± 0.59** |
| Assemble | +0.03 ± 0.08 | +0.38 ± 0.18 | +0.32 ± 0.19 |
| Drivetrain | +0.17 ± 0.09 | +0.34 ± 0.17 | +0.44 ± 0.20 |
| Wheels | +0.23 ± 0.09 | +0.34 ± 0.16 | +0.37 ± 0.18 |
| Bend | +0.37 ± 0.11 | +0.23 ± 0.16 | +0.15 ± 0.18 |
| Cut | +0.30 ± 0.08 | +0.03 ± 0.12 | −0.00 ± 0.14 |
| Decals | +0.05 ± 0.07 | +0.04 ± 0.11 | +0.02 ± 0.14 |
| Weld | +0.04 ± 0.07 | −0.12 ± 0.12 | −0.24 ± 0.13 |
| Sand | +0.03 ± 0.05 | −0.17 ± 0.11 | −0.14 ± 0.13 |

Tuned again, one more at Paint is worth +3.26 ± 0.46 today and +3.75 ± 0.47 with 4 carts. Three more waiting
places at Paint, without a machine, give +0.81 ± 0.13, so most of it is the machine. For quickest first,
one more machine at Cut, Bend, Weld or Sand even costs about 1 point: more bikes arrive at the jam.

## What the numbers mean
- **Most of the loss comes from the deadlines, not from the way.** Deadlines are a multiple of the work, and
  the way is not in it. With 1 minute per ride counted as work, travel time gives 91.3 (today 90.3) and
  4 carts 89.8. So the level after E12 depends mostly on that one choice.
- **When carts hurt:** 4 are driving 60% of the time, 3 are at 86%. Around 80% it starts to cost, near 100% the
  factory collapses. Small changes move the cliff: 1 minute of loading per ride turns 4 carts from 85.6 to 51.9.
- **Which bike a cart fetches first hardly matters with enough carts.** Nearest or most urgent instead of
  longest wait: +0.2 to +0.3 with 4 carts, +1.5 to +1.7 with 3, and +28 in an overloaded factory (3 carts, worst floor).
  Nearest and most urgent are about equal. So no third kind of choice for the brain.
- **Quickest first beats the expert rule once,** with 3 carts on the worst floor: an overloaded factory, and
  an expert rule that was not tuned for it.
- **The bike must leave the machine at once.** If it waits on the machine for its cart, even 30 carts lose
  19 points. Probable reason: the worker is free one minute before his machine, so he starts elsewhere, often at
  a step he is slower at (3% more work minutes in the week). The same happens when the worker pushes.
- **The map can be rough.** All distances wrong by up to 6 m at random, 3 times: −0.16 to +0.04, margin 0.12.
  Rides are whole minutes, so finer squares would change nothing.
- **Time to simulate a week** (expert rule 13.8 ms, genetic algorithm 26.5 ms): travel time about +0%,
  carts +4 to +9%, workers who push +29 to +38%.

## What I would build
1. **E12-S02: carts, 4 of them, sent by a fixed rule (nearest first).** They give the place of a machine 3 times
   more value than plain travel time at real distances, can be seen, can run out, and cost under 10% in speed. The brain does not
   choose for them. If less code matters more: plain travel time with doubled distances gives the same
   value to a good floor (2.2 points), but there is nothing to run out of.
2. **E12-S03: a grid, one square per machine (about 6 x 6 m).** No finer.
3. Count the way in the deadlines, or accept about 5 points less for everybody.

Dropped: workers who push (they drown everything else, and simulation gets slower), bikes that wait on the machine for a cart, loading
time, the brain choosing for the carts, distances in decimals.

## The rules that were tried (E12-S05 could take them over)
- A bike keeps a place in the next area before it leaves. On the way it already counts there, so an area never
  overflows. If no place is free it stays on its machine and blocks it, as today.
- A place that gets free goes to the bike that has been blocked the longest.
- The way goes from the machine to the area of the next step, in whole minutes, rounded up. The last metres from the
  area to the machine are part of the job.
- Starting an order needs no ride (it is on paper), and a bike is finished when its last job ends.
- With a kept place, the bike stands on the one exit spot of its machine until the cart comes, and the machine is free.
  If the spot is taken, the bike stays on the machine.
- A cart carries one bike and then waits where it unloaded. The nearest idle cart goes. Its empty and its loaded way
  are added before rounding up.
- Closing time: carts drive on until no bike with a kept place waits; no job starts before the morning.
- A machine that breaks does not hold back a finished bike: the cart still takes it.
- When the worker pushes: the one who finished the bike takes it, even after his shift. A bike that was blocked is
  pushed by the free worker with the fewest skills, before any new job.

## How it was measured
- **The floor:** 40 squares of 6 x 6 m along two aisles 4 m wide, with 3 cross aisles: a hall of 69 x 32 m. That is
  room for a machine, its worker and a bike, and about 110 m² for each of the 20 people of a shift.
  Walking pace with a bike: 60 m a minute (3.6 km/h). Distances follow the aisles.
- **Good floor:** the steps in the order of the work, down one aisle and back up the other, each waiting area in the
  middle of its machines. 218 m per bike, rides of 16 to 59 m, so always 1 minute. The best order a search
  found has 189 m, so the hand-made one is close to it.
- **Worst floor:** the same blocks in the worst order that a search found: 432 m per bike. An order drawn at
  random is in between: with 4 carts it costs 1.0 point against the good floor.
- The extra machine never breaks; the other 30 meet the same breakdowns as before, so all weeks stay the same.
- **Checks:** with distance 0 all three ways to travel give exactly today's scores. After every choice of
  264 weeks (11 floors, 4 rules, 6 weeks each): each bike in one place, no area too full, no cart or worker used twice,
  every step done once and in order. With 14 more days every bike gets finished, so nothing locks up. One
  bike alone was followed step by step against the table of distances. Broken on purpose, 3 mistakes were all noticed: a place not
  kept, a cart sent twice, a worker never freed.

## Doubts
- The genetic algorithm was not trained again for these floors, so its lead is only a hint, and nothing is known about the network.
- Whole blocks were moved, never one machine alone: what one badly placed machine costs is not measured.
- Workers walk to their next job in no time, as today.
- The cliff of the carts moves with the pace, the size of the hall and the orders per day. Choose the number again in E12-S05.

## Do it again
The code is [throwaway-code.patch](throwaway-code.patch), made for commit 4a8e2d2. In a copy of that commit, never in the project:
```
git apply throwaway-code.patch && uv sync --no-dev
uv run --no-sync python lab/checks.py      # 1 minute
uv run --no-sync python lab/measure.py     # about 25 minutes, 3 threads, all variants
uv run --no-sync python lab/tuned.py "carts 4 good" "+1 Paint: today"   # 3 minutes each
uv run --no-sync python lab/show.py        # the tables
```
