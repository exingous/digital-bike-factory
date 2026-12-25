# What else would a real factory do? (E15-S07)
25 December 2026. Throwaway code. It answers which choices to build before the final training.

## The answer
A real factory has about 15 ways out when machines, people or time run short. We have two: refuse an order, and convert a
machine. I tried nine more. **Two are real choices, two always pay, and most of the famous ones lose money here.** A real
choice is one where yes is sometimes right and sometimes wrong, and the brain can see something that tells which.

Extra profit a week, on top of refusing and converting, on 600 weeks that chose nothing. A week earns $21,838 with the
expert rule and $24,454 with the published network.

| Build | What it is | Expert rule | Network | Verdict |
|---|---|---|---|---|
| 1. **Express part** | $1,500 more, and the part for a big repair comes today | +284 ± 175 | +264 ± 150 | **Real choice**: right for a paint booth, wrong elsewhere |
| 2. **The mechanic finishes** | he stays until the repair he began is done | +532 ± 234 | +262 ± 209 | **Always pays**: a rule of the factory, no question |
| 3. **Call in the other mechanic** | he comes on his free hours when repairs queue | +304 ± 185 | +283 ± 125 | **Real choice**, small: right half of the time |
| **All three** | | **+1,074 ± 287** | **+754 ± 246** | |

- **They are small on average and large when it matters.** An express part is ordered once in 11 weeks, and then it brings
  about $3,400.
- **No for overtime, Saturdays, temporary workers, another firm and a repair firm.** In none of the
  situations I could tell apart do they clearly pay. A later delivery for less money pays only if customers accept 5% off.
- **Servicing a machine that gives a warning always pays** (+$3,460 ± 455, if half of the bad breakdowns warn). So it is no
  choice, only fewer breakdowns, and I would leave it out.

## The three to build, explained
### 1. Express part
When a machine breaks badly, about once a week, the mechanic must wait for a part: 22 to 70 hours. The machine stands
still until then. For $1,500 on top of the $2,500 for the part, a van leaves now and is here after 6 hours.

- **The question:** "paint-1 is broken and its part comes in 63 hours. Pay $1,500 to have it in 6?" Yes or no, asked
  once, when it breaks. Asking again each morning changes nothing.
- **When it is asked:** only if the van saves at least one opening hour, and the other machines of the step can't do the
  usual work alone. That is 0.55 times a week. The right answer is yes once in 11 weeks.
- **By hand:** yes if no other machine can be converted to this step. That means paint booths. At Weld, the other step
  without conversions, the welding places that are left can keep up.
- **What the brain should see:** hours saved, price, work ahead at this step against the machines that are left (3 and
  12 hours), whether a machine can be converted, machines blocked in front of it.

What one yes brings, all else equal (weeks 8001 to 8600), and one breakdown of 46 hours on a Tuesday (200 weeks):

| Broken machine | One yes brings | Waiting costs | Converting saves | Express saves | Express on top of converting |
|---|---|---|---|---|---|
| **Paint** | **+4,248 ± 1,346**, right in 76% | 12,676 | not possible | **5,827 ± 491** | **+5,827 ± 491** |
| Test | −2,034 ± 1,422 | 24,543 | 19,702 ± 925 | 17,713 ± 707 | −1,988 ± 699 |
| Bend | −658 ± 822 | 10,082 | 4,580 ± 496 | 4,359 ± 447 | −221 ± 329 |
| Drivetrain | −355 ± 1,084 | 7,439 | 2,522 ± 670 | 2,453 ± 447 | −69 ± 612 |
| Weld | −1,587 ± 314 | 2,723 | not possible | −1,339 ± 223 | −1,339 ± 223 |
| Sand | −1,505 ± 479 | 3,098 | 10 ± 53 | −1,152 ± 278 | −1,162 ± 278 |
| Cut, Decals, Wheels, Assemble | −787 to −203, only Cut clearly | 3,922 to 4,220 | may be zero | may be zero | may be zero |

- **For paint it pays at almost any price.** In the 112 weeks (of 1,200) with a broken paint booth the network gains
  $3,564 ± 944. There after 4 hours: 3,970. After 10: 3,012. For $750: 4,300. For $2,500: 2,582. For $4,000: 1,108 ± 929.
  "Tomorrow at 10:00 for $1,000" is the worse offer: 1,282 ± 608.
- **It earns less than E15-S06 hopes.** Its note says that a broken paint booth costs $37,800. That was with 200 orders and without refusing.
  Refusing already saves most of it: waiting now costs $12,676.
- **It can replace converting.** Without conversions, express parts bring the network +$1,342 ± 447, and converting itself
  brings +$1,647 ± 502. So if E15-S04 finds that the network does not learn to convert, there is a second way out.

### 2. The mechanic finishes his repair
Two mechanics, one per shift: Victor until 16:00, Wanda until midnight. Today Wanda puts down her tools at 24:00, also
when 20 minutes are missing. The machine is still broken at 08:00, and Victor starts his day with it.

- **The rule:** who has a repair in hand when the shift ends stays until it is done, if that takes 4 hours at most. At
  midnight always; at 16:00 only if another repair waits, so that the evening starts with that one. Paid $54 an hour.
- **How often:** 3 times a week, about $190.
- **Why no question:** a yes usually loses less than $50, and now and then it wins a lot. The two things I looked at, the step and
  the minutes left, don't tell when: no group clearly loses by a yes.

### 3. Call in the other mechanic
Around noon Victor repairs one machine and two more break. Wanda is at home until 16:00. We phone her: she is there in an
hour, repairs one of them and gets at least 4 hours of pay, $216. In the evening it is Victor who is phoned.

- **The question:** "test-1 is broken, 45 minutes of work. Our mechanic gets to it in 3 hours. Pay $216 for Wanda?"
- **Why it is a choice:** if our own mechanic is free, one yes loses $169 ± 50. If he comes in 2 to 4 hours it brings $438
  ± 144, and later than that $756 ± 344 (weeks 8001 to 8600).
- **When it is asked:** when a machine breaks, no part is missing, and our own mechanic would come in 2 opening hours or
  later. Only between 11:00 and 21:00, so that nobody sleeps less than 11 hours; in the morning only if she is done
  when her own shift begins; never while she is still busy. That is 1.7 times a week.
- **By hand:** always yes, because the question is narrow. One yes brings +$332 ± 155 and is right in 51% of the cases:
  most at Test (+$574 ± 311) and Paint (+$797 ± 597), nothing at Weld (+$11 ± 216). A brain that sees this
  might earn more than the rule.
- **What the brain should see:** as for the express part, with the hours until our own mechanic comes. It is the same
  question, "pay X to have this machine back Y hours sooner", so one answer of the network can serve both. Then it
  practises on 2.2 questions a week instead of 0.55. That is an idea; no training has tried it.

### What random answers cost
A network that begins to learn answers by dice. If that costs a lot, it learns "never" and stops there. That happened in E15-S01,
where any machine could be converted at any time. Profit a week against never asking, 600 fresh weeks:

| Question | Asked a week | Dice, expert rule | Dice, network | By hand, network |
|---|---|---|---|---|
| Express, at any large breakdown | 1.0 | −220 ± 249 | −283 ± 201 | +264 ± 150 |
| **Express, only if the others can't keep up** | 0.55 | +35 ± 223 | −42 ± 165 | +264 ± 150 |
| Express, only Weld and Paint | 0.28 | +37 ± 122 | +40 ± 124 | +264 ± 150 |
| **Called in, only if ours comes in 2 hours or later** | 1.7 | +210 ± 179 | +145 ± 114 | +283 ± 125 |
| Both narrow questions, and the mechanic finishes | 1.9 | +87 ± 209 | +76 ± 177 | +492 ± 172 |

(The last line is compared with a factory where the mechanic finishes.) So neither question clearly punishes a beginner. But
the express part is rare: a yes is needed once in 11 weeks. As with conversions, keep the rule by hand as a fallback.

## The story to show
Tuning week 8543, the network plays. Wednesday, 21:38: one of the paint booths breaks, and the part would come on
Saturday.

- **Waiting:** bikes pile up in front of Paint. On Friday 77 orders are refused, 83 bikes are late that week, and it
  earns **$10,630**.
- **Express part:** the van arrives in the night, the booth paints again on Thursday at 11:29. On Friday 33 orders are
  refused, 30 bikes are late, and the week earns **$22,167**. That is $11,537 more, and the $1,500
  are already paid.
- **All three:** 17 bikes are late, **$23,326**.

This is a good case, picked to be shown: the ninth best of 112. In a usual week with a broken paint booth the express part
brings about $3,000, and in 34 of the 112 weeks it costs something.

## What a real factory of 40 people does
A number in brackets leads to the source of the price; the other prices are invented and say so. Extra profit a week: expert rule, then
network, weeks 8001 to 8600, always yes unless it says otherwise.

| Short of … | What it does | Realistic price | Ours? | Extra profit a week | Verdict |
|---|---|---|---|---|---|
| Machines | Converts one | $400, 60 minutes (invented) | yes | +1,374 ± 576, +1,647 ± 502 (fresh weeks) | built |
| | Pays for an express part | $1,500: 30% for the hurry [1], and a van for 300 miles [2] | no | see above | **build** |
| | Lets the mechanic finish | $54 an hour, 1.5 times the wage [3] | no | see above | **build** |
| | Calls in the other mechanic | $54 an hour, 4 hours at least [4] | no | see above | **build** |
| | Calls a repair firm | $250 an hour, 4 hours at least [5], there in 3 hours (invented) | no | −4,280 ± 387, −4,886 ± 340 | no |
| | Sends the bikes to another firm | painting $100 a frame [6]; other steps $28 to $51 (invented); back after a day | no | −3,327 ± 591, −2,777 ± 491 | no |
| | Services a machine that gives a warning | $200 and 60 minutes (invented) | no | +3,460 ± 455, +3,247 ± 396 | always pays |
| | Services all machines on fixed days | the same | no | about +250 to +1,460, arithmetic | a routine, no choice |
| | Rents or buys a machine, keeps spare parts | | no | | E13, buying |
| People | Works 1 or 2 hours longer | $45 an hour each, 1.5 times the wage [3] | no | 2 h: −6,657 ± 330, −6,922 ± 284; 1 h: −2,710 ± 326 | no |
| | Works on Saturday, 8 hours | the same | no | −7,619 ± 83 | no |
| | Hires temporary workers for a day | $36 an hour, 20% on top of ours; agencies take 25 to 60% of the pay [7] | no | 2: −794 ± 221, −1,141 ± 207; 4: −2,852 ± 222 | no |
| | Replaces who is ill | a temporary worker, or a colleague for 4 hours | nobody is ever ill | see "For Leo to choose" | |
| Time | Refuses an order | the sale | yes | | built |
| | Offers a later day for less money | 5, 10 or 20% off (invented, no public number found) | no | by the best rule: 5%: +534 ± 214, +523 ± 177; 10%: +60 ± 114, +88 ± 72 | not now |
| | Sends a late bike by courier | $60 to $190 more [8] | no | | doesn't fit |

Dropped in one sentence each. **Courier:** our bikes are late when they are finished, not when they arrive, so there is no way to win
back. **Bikes made in advance:** each order has its own model and colour. **Two people on one bike:** the work minutes
are those of one person, and nobody knows how much faster two would be. **Skipping the test:** nobody would accept it.
**Training or hiring somebody:** a change for good, so it belongs to E15-S05 ("what can I do next?"). One example for it:
a third mechanic from 12:00 to 20:00 brings $1,904 ± 319 a week and costs $1,440.

## Why the famous ones lose
- **Overtime and Saturdays.** I gave the factory two free people who can do everything: an hour of theirs brings
  **$46.90**. An hour of overtime costs $45, and with everybody staying the last ones bring far less than the first.
  The reason is what we refuse: the cheapest orders, first of all 74% of the Kids bikes, which leave $35 for 45 minutes.
  - One yes to 2 hours costs $940 to $1,930 whatever I looked at: work ahead, penalties to come, blocked machines, day.
    It is right in 0 to 19% of the evenings. A search for the best rule ended with "never".
  - Paid only while they work: −$1,982 ± 336. Only 3 people for the busiest step, 1 hour: −$313 ± 323, 600 weeks can't
    decide.
  - **I expected it to pay when days differ, and it does not.** With 140 to 300 orders, another number each day, 2 hours
    more cost $7,797 ± 498 a week, and one yes on a day with 300 orders costs $1,491 ± 213. With 240 or 260 orders every
    day it loses too (−$5,831 ± 482, −$5,470 ± 598; all on 300 weeks).
- **Temporary workers.** Even free ones bring only $26 an hour (two of them) or $18 (four). They work
  more slowly (invented: 0.6 to 0.7 times) and only at simple steps, not at Test, Bend or Paint.
- **Another firm.** An average bike leaves $150. Painting outside costs $100, and a day away
  makes bikes late: penalties rise from $3,872 to $6,365 a week.
  One yes for Paint costs $11,879 ± 1,199. Even back after 4 hours, which no coater offers, $2,478 ± 483.
- **Repair firm.** $1,000 at least. One yes costs $842 ± 130 if our mechanic is free, and brings $144 ± 261 if he comes
  later than in an hour: can't be decided. The other mechanic does the same for $216.
- **A later day.** Tomorrow is as full as today. At 5% off it may pay, but tuning the rule for refusing once more, with
  no new choice, already brings +$329 ± 190. One more yes brings $25 ± 73. Dice lose $3,365 ± 244, because it is
  asked more than 160 times a week.

## Servicing before a breakdown, and wear
Today breakdowns come by chance and are drawn before the week begins. A breakdown costs a week about $200 if it is small, $1,200
if medium, and $4,400 if large; a service costs about $300. Two ways to make servicing possible:

- **A warning** (a noise, heat, a slow machine). I let half of the medium and large breakdowns warn 2 to 16 opening
  hours before, and 1 warning in 3 be false. A service pays on average at every step, from +$333 ± 348 (Weld) to
  +$2,265 ± 789 (Paint), and dice bring +$1,933 ± 370. With 2 false warnings for each real one still +$1,721 ± 458; with 5 false ones it
  loses $2,137 ± 652. All of this is invented, and it answers itself: whoever hears a bad noise looks.
- **Wear.** In aircraft only 8 to 23% of failures come with age, the rest by chance [9]. With 10 or 23% here, a service
  every 40 to 80 days brings $250 to $1,460 a week, and every 5 or 10 days it loses. That is a calendar, not a question for a brain that plays one
  week.

**What a wear model would change for everything else:** breakdowns would depend on the choices. Then two methods no
longer meet the same bad luck in the same week, so margins get wider and every comparison needs more weeks. Each machine
needs an age at the start of the week, the brain needs facts about it, and all results so far would have to be made again. I
would not build it.

## What I would build, in which order
All before the final training, because each changes the factory that the network learns.

| | Story | Size | What it takes |
|---|---|---|---|
| 1 | **E15-S06, express part** | M, as planned | A question at the breakdown, 2 numbers in the factory file, facts for the network, a line in the money and in the log, a van on the page |
| 2 | **The mechanic finishes** (new) | S | A rule where a repair is handed over, 2 numbers in the file (4 hours, $54), one more night line in the log. No question, no facts |
| 3 | **Call in the other mechanic** (new) | S to M after 1 | The question of story 1 with other numbers, and where he is: at home, called, resting |

For comparison, with tests: converting was 800 lines of Rust, refusing 530. In my code the three take about 40, 20 and 60 lines,
without facts, page or tests.

If only one is built, take 1. If two, 1 and 2. **3 earns its place, but barely:** on top of the other two it brings
+$262 ± 172 (expert rule) and +$197 ± 115 (network), 1% of the profit. D-050 asks for more than the margin of error, and it
is just that. I would still build it: it is the only other real choice, and it may let the network practise the question of story 1.

## For Leo to choose
1. **Build number 3, or stop after 2?** My advice: build it, right after the express part.
2. **People who are ill.** Our 40 people never are. In US factories 1.8% of the working time is lost [10], here about 4 people a
   week. That costs $3,012 ± 377 a week, more than all three changes bring. A temporary worker for each wins back
   $752 ± 247 (network $655 ± 219), a colleague of the other shift for 4 hours $329 ± 214 (network $265 ± 177). Calling somebody
   each time pays, so this is mostly trouble and hardly a choice.
   - A) in the factory before the final training: more real, every number changes
   - B) after v1.0, as a "what if" on the page. **My advice:** it makes weeks harder, but gives the brain little to decide.
   - C) not at all
3. **A later day for 5% off,** if you think that shops would accept that. My advice: no.

## How it was measured
- **The factory:** that of E15-S04, set in my own copy: 220 orders a day, refusing and converting allowed. Players: the
  expert rule, tuned for profit here (work, refusing, converting), and the published network, which gives out the jobs while the same
  rules by hand refuse and convert.
- **Weeks:** tuning weeks only, never test weeks. Rules were searched on 7001 to 7400 and compared on 8001 to 8600, which
  also chose the narrow questions and the 2 hours of number 3. **9001 to 9600 chose nothing**; "The answer" and "What
  random answers cost" are from there. The three rules did better on the weeks that chose them: the express part +434
  there, +284 here; called in +712 there, +304 here.
- **One yes:** a week is played with all answers no, then once more with one yes. Same orders, same breakdowns, same luck.
- **±** is the 95% margin of the difference between the same weeks. It does not cover the luck of a search.
- **Checks:** everything off, or asked and always no, plays exactly like the simulator without my code (100 weeks). 1
  core gives the same as 3. The log of 100 weeks with random answers, 857,000 jobs, was followed job by job: nobody
  in two places, no step twice or in the wrong order, nobody at work without having been called, no repair without its part.
- **A mistake I found while writing this:** Wanda could be called to two machines at once, or still repair when her shift
  had begun. Number 3 fell from +722 to +304 (network +429 to +283). A second check now follows both mechanics
  through 600 weeks and finds nothing.

## Doubts
- **Prices decide, and many are invented.** If a bike left more, an hour of work would be worth more, and overtime might
  pay. With the prices of D-045 it doesn't.
- **A few weeks decide.** The express part does something in 51 of 600 weeks. Another 600 could easily say $150 or $450.
- The rules by hand are simple, and the published network was trained for points and 200 orders. A network that plays for
  profit may gain less, because it refuses better, or more, because it chooses better.
- "The other machines can't keep up" is counted with usual work, not with the work that is really there.
- Number 3 assumes that a mechanic at home always says yes and lives an hour away at most.
- The express part always arrives after 6 hours, also at 03:38. Nobody unloads it then; the repair waits until 08:00.

## Sources
Prices in dollars, found on 24 December 2026.
1. 30% more for an emergency order in 4 hours: [Intralox](https://www.intralox.com/media/news/when-every-minute-counts-inside-intraloxs-4-hour-emergency-services). 30% of $2,500 is $750.
2. A van costs $1.50 to $3.50 a mile: [Warp](https://www.wearewarp.com/how-much-does-cargo-van-delivery-cost), [AirFreight](https://www.airfreight.com/hubfs/Cost%20of%20Urgent%20Shipping%20Infographic/2021-06-IG-AirFreight-Comparison.pdf). 300 miles are about $750.
3. One and a half times the wage after 40 hours a week: [US Department of Labor](https://www.dol.gov/agencies/whd/overtime). 11 hours of rest a day and 48 hours a week at most: [European Union](https://europa.eu/youreurope/business/human-resources/working-hours-holiday-leave/working-hours/index_en.htm). I took the stricter rule of each.
4. "A minimum of four hours at one and one-half times pay" is a usual clause: [Law Insider](https://lawinsider.com/clause/standard-call-outs/_1).
5. $165 an hour, $330 in an emergency, 8 hours at least: [MachMotion](https://machmotion.com/?p=18199). $850 for 3 hours: [EEHI](https://form.jotform.com/240564121447047).
6. $70 to $125 for a frame: [HomeGuide](https://homeguide.com/costs/powder-coating-cost). 2 to 5 working days, a hurry costs $50 to $250: [LatestCost](https://latestcost.com/frame-powder-coating-price-typical-costs-labor-options/).
7. [Instawork](https://www.instawork.com/blog/staffing-agencies-fees), [Upwork](https://www.upwork.com/resources/how-much-do-staffing-agencies-charge).
8. Ground against next day by air, for one bike: [Red Stag](https://redstagfulfillment.com/?p=27303).
9. [Six failure patterns](https://reliamag.com/guides/six-failure-patterns-nowlan-heap/).
10. Production workers, 2024: [US Bureau of Labor Statistics](https://www.bls.gov/cps/data/aa2024/cpsaat47.htm).

## Do it again
The code is [throwaway-code.patch](throwaway-code.patch), made for commit b89f714. In a copy of that commit, never in the
project:
```
git apply throwaway-code.patch && uv sync --no-dev
PYTHONPATH=lab uv run --no-sync python lab/checks.py      # 1 minute
PYTHONPATH=lab uv run --no-sync python lab/story.py 8543  # the story, seconds
PYTHONPATH=lab uv run --no-sync python lab/final.py       # "The answer", 2 minutes on 3 cores
bash lab/all.sh                                           # everything, about 2 hours on 3 cores
```
