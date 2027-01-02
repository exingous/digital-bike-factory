# Progress

Now: new direction since 2026-12-22 (D-017 to D-019): a large factory and a neural network.
E00 and E01 are done and still useful: files load, are checked and print; CI guards main.
The rules are decided: Rust simulator (D-020), one brain that gives out all the work (D-021),
a breakdown pauses the job (D-022) and needs a mechanic, for 30 minutes to days (D-023). The large factory is described in data/factory.json.
One or several days of it play to the end in Rust, driven from Python (D-025): machines break,
jobs pause, mechanics are sent (D-026). It stops at every choice, can be copied, and logs
everything; a 200-order day takes about 3 ms (`make bench`).
`uv run bikefactory run data/days/sample-day.json` says what happened, and `--order O1` follows one order.
`uv run bikefactory run --week 3` plays a made-up normal week (D-028); trainers can only get training weeks.
The report starts with the score (D-027): the share of the points that could be won.
Four rules can play it (`--rule expert`); the expert rule, tuned on tuning weeks, is the one to beat.
`uv run bikefactory compare` plays 300 tuning weeks with all of them and says who is better, with margins
of error; test weeks only with `--pool test`, and results/runs.tsv keeps those.
Only 2 bikes can wait per machine of a step (D-030): a full area blocks the machine before it, and
`run` names the worst jams. The expert rule and the genetic algorithm (`train genetic`, `show genetic`) see that.
Official results in this factory: expert rule 90.3 (86.3% on time), genetic algorithm 91.9 (88.5%), +1.57 ± 0.28.
Those are the bars for the network. The neural network (D-031: small and simple) learned from nothing in one short training of 23 minutes
(`train network`, D-032): from 58 to 92.7 on the weeks that follow its progress. Its start was lucky: the middle one of 20 random
networks scores 28. On 300 other tuning weeks: network 93.2, genetic algorithm 92.1, expert rule 90.2. One training, not on test
weeks. Its two priorities did nothing. The training room shows it learning. M2 is complete (`v0.2`). Next: the floor (E12), and only
then the one big training and the official comparison (D-032).
The factory has a map (D-036, `show floor`), and 4 carts carry the bikes from step to step (D-035): `run` says how far, how busy the
carts were and what blocked machines waited for. All results above are from before the carts.
Every method is made again for this floor (E12-S06), one short training each. On tuning weeks 2601 to 2900: network 93.3,
genetic 91.8 (network +1.49 ± 0.26), expert 90.6 (+2.69 ± 0.31), 5 untrained networks 33 to 50. The rides still to go count in the
time to spare (D-029), the expert rule repairs first where most machines are blocked (D-026), quick orders is gone.
These weeks are used up now.
The big training is done and judged (E12-S07, results/final-comparison.md), on 300 normal test weeks: 5 networks 93.0,
5 genetic algorithms 92.3 (network +0.70 ± 0.35, a win), expert 90.6 (+2.40 ± 0.39). In calm weeks network and genetic tie.
Network 3 and genetic algorithm 5, the middle ones, are published.
The website is online, https://exingous.github.io/digital-bike-factory/, published by CI from main; `make demo` opens it here. One large factory in
3D (D-043, Three.js), daylight that turns into evening; phones get the flat view. The title says who runs it and changes it at the same minute;
the numbers, first of all what the week has earned until this minute, stand next to the expert rule's, and a click shows what the money is made of. A click on a machine, an area or a bike says why it waits and where the jam begins (E06-S12). A click on "It learned from nothing" shows the curve, and each kept generation plays the same week at the same minute (E06-S06). "New week" plays another of 12 weeks made for the website, live in the browser, event for event as in Python.
New direction since 2026-12-24 (D-042): one large factory in 3D (D-043), money (D-045) and profit as the only goal (D-046), machines that
can be converted, a training room on the own computer, until the website trains by itself (D-055). `make studio` opens the training room: start or continue
a training by generations or hours, and watch each new
network run the 3D factory in a new week while it learns; an earlier generation plays the same week, and one click puts a network in the local website's menu.
Then everybody is trained and judged once more (E11-S05).
Every price and cost is in data/factory.json (`show money`), and `money` says what a week earned and why.
Everybody plays for profit since E15-S04, with 220 orders a day, and may refuse an order or convert a machine. One short training each, tuning weeks 6101
to 6400: genetic algorithm $26,968 a week, network $26,478 (-489 ± 304), expert rule $21,541. Most of the gain over the old network (-$4,500) is
the permission to refuse; learning for profit brings $2,350 of it (D-046). These are the published ones. `train all` and its report still judge in points: E11-S05.
Leo handed Claude the choices of M1 to M3; each one is in kb/04 with its Why.
Measured (E15-S01): refusing orders earns most, converting a machine helps in weeks with a large breakdown, moving one brings nothing (D-048).
The factory will be able to do what a real one can (D-050). Measured (E15-S07): an express part, a mechanic who finishes his repair and one who is called
in are worth building (E15-S06, S08, S09); overtime, Saturdays, temporary workers and other firms lose money here (D-051).
The express part is built and switched off (E15-S06): a van brings it, in 3D too. So is the mechanic who stays
to finish a repair (S08). So is the second mechanic, called in from home (S09).
No rule decides for the network any more (S11, D-052): it takes every choice, and what it never learned is a no. `run --rule network` lists who took
which choice. The published network still sees only the few conversions it learned from, until E11-S05.
New direction since 2026-12-26 (D-055, D-056): the website lets anybody describe a bike factory, train for it in the browser (as fast as on the Mac), get
advice and run it live. Stories E18; the machine market (E13) comes before v1.0.
Still to come for the network: people may wait on purpose (S13, S14), it sets the rules of the carts (S12), and all is made ready for the training, with a
check that there is enough to win over the expert rule (S10, D-053). Then the website is finished. No training until then: the one big training comes last,
and Leo starts it (D-032). Leo allowed one complete training on the night of 2026-12-26, with the new orders.
Orders in batches with dates in weeks are in (E18-S09, D-061, D-067), nobody refuses an order, and equal bikes are one option (E18-S08).
Runs are made up in Rust, for Python and the browser alike (E18-S01); 0.13 ms a week.
The complete training of that night: one network and one genetic algorithm, 150 generations each, 76 and 71 minutes on 6 cores. On 300 unseen tuning
runs: network $48,487 a week, genetic algorithm $47,604, expert rule $29,759. Network against genetic algorithm: +$883 ± 149, one training each, so not
the last word. Nearly nobody is late: the difficulty is in the colours. A simple rule by hand, one colour at a time, earned only $5,700 in 10 runs
(research_notes/orders/one_colour.py).
Material is bought, delivered and used up, in a warehouse of 240 m³ (E21-S01), but only in data/factory-with-stock.json: the network of that night does
not see the stock and fails with it. Every method can now buy it (E21-S03): each morning it is asked how much, and
the expert rule wins $13,374 ± 843 a week by it over a simple rule. The network and the genetic algorithm learn it in the big training.
Late bikes cost customers (E21-S02), but only in data/factory-with-reputation.json.
A machine can do several steps, take several bikes and need several people (E19-S01, D-063), in data/tiny-large-machines.json. Whoever runs the factory
may also start nothing more now, so that people are kept for a tunnel (E15-S13, D-052), in data/factory-with-waiting.json. The network and the genetic algorithm have not learned it yet.
The expert rule waits there for a machine in the right colour (E15-S14): $4,088 ± 162 a week more in the small factory, $3,527 ± 459 in the mega factory, with few orders and with many.
The mega factory exists (E19-S02, D-062), `show factory --factory data/mega-factory.json`: 1,250 bikes a day with 32 machines, and it says where each number is from. The
published methods can play it, and the week earns money only when it is run well. A week takes the network 3.2 s there, 0.3 s in the small one.
The small factory gets 250 bikes a day and builds about 210 (measured in E19-S02): 500 to 750 bikes are left after 3 weeks. "100% on time" hides that, because orders are due in
14 to 21 days and none come after the third week. So orders go up and down now (E21-S06, D-072), in data/factory-with-seasons.json: 200 bikes a day on average, 510 to 1,590 a week, and
the report says for each week what was ordered, built and left. A quiet season loses about $20,000 a week, whoever runs it. The genetic algorithm of that night fails with few orders.
A late bike loses 5% of its price for each working day, on the website too (E21-S05, D-071): the published methods earn the same.
Leo, 2026-12-27: all the rules first, then one training. So stock, reputation, large machines, learned speeds, illness, lessons, waiting and buying machines are
built one by one, each switched off in data/factory.json, and all go on together for the big training (E15-S10, E11-S05). The rules of the business are in Rust now (D-068, E18-S11), in five PRs: orders and dates, money and
stock, what is counted of a run, who can do what, the margin of error and what "Create my factory" decides. Only the search for the expert rule's settings stays in Python: moved, it would
draw other random numbers. No test says who is hired or taught when a visitor changes the numbers: old and new code were compared once, 22,921 changes without a difference.
What a factory file may say is checked in Rust now (E18-S10): the terminal and a web page refuse the same factories with the same words, which "create my factory" (E18-S04) needs.
A visitor can make a factory of their own on the website (E18-S04): "Create my factory", from today's one or an empty hall, and watch it play with the expert rule. The network and the genetic
algorithm don't run it, because every factory needs its own training (D-056). The hall can get its real size, and a table (`.csv`) with the orders
that a company really had plays with its dates, on the page and in the terminal with the same cents (E18-S12): at most the last 8 weeks, and a file that makes no sense is refused with the line.
The mega factory plays faster (E19-S04): a training game takes 4.8 s instead of 9.6 s, a week with the published network 75% of the time. A training there would take about 7 hours for the
network and 4.5 for the genetic algorithm, on 6 cores (worked out, not trained): each fits in a night, both together don't. Learned: a stored answer has to be stored with everything it
depends on. The days until material is there were kept by bike, but they depend on the machine too. An independent reviewer found it; it would have disturbed the big training.
Both methods learn in Rust now (E18-S02), number for number the same in the terminal and in the browser, and each goes on from the file of the other. So the website can train without a second
copy of the learning (E18-S05). The random numbers are other ones than before: a training from before can't go on. The published methods are the same.
One trains for the own factory on the page now (E18-S05): start, pause, stop, choose the cores, and the file goes on in the terminal and back with the same
numbers. With 4 cores Chrome was 13% and 2% slower than the terminal. After it, 300 weeks that it has never seen say what it is worth against the expert
rule, and one reads whether going on is worth it, or a new training after a change (D-060). The website needs a browser of March 2023 or later (SIMD).
A quiet season earns money (Leo, D-073, E20-S05 part 1): some people are seasonal and only come in the weeks when they are asked for. With the expert rule the small factory earns
$11,731 ± 2,282 a week in one, where it lost about $20,000. The network and the genetic algorithm learn by themselves how many come (part 2), and whoever was
promised a week is paid all of it. On in the example files with seasons until the big training.
Machines are bought, moved and sold while the factory works (E13-S04), as the boss planned it: "My factory" has the money, the prices and the plan, and one watches the machine arrive on its day.
How fast people are is found out from the jobs that they finish (E20-S01), in data/factory-with-learned-speeds.json: everybody starts as average, and after two weeks half of the speeds are less than
4% off. No method can see a true one. Not knowing them costs the expert rule $632 ± 274 a week, the network $642 ± 136, and in the mega factory the expert rule $6,191 ± 1,744. A boss can give a table
of finished jobs (`--past-jobs`), but it earns nothing that one can measure.
`bikefactory advice` tries every purchase and every sale and says what to buy first (E13-S05), in the terminal; the page gets it with E15-S05. Today: a paint booth with the expert rule, nothing with the network.
People are ill by chance (E20-S04), in data/factory-with-ill-people.json: about one of 40 each day, and nobody knows it before the morning. With the expert rule it costs the small factory $5,191 ± 416 a week,
the mega factory $4,112 ± 908. No bike is late, but the last one is finished 9 open hours later, and Sand has only 2 people in each shift. So lessons (E20-S03) have something to win.
One person teaches another (E20-S03), in data/factory-with-lessons.json: 20 lessons, then alone and slow at first. The network and the genetic
algorithm choose whom, what and when; the report and the 3D show it (the learner holds a notebook). The numbers of a lesson are invented (D-069).
`bikefactory whatif` breaks machines, lets people be ill or leave and adds rush orders, and says what that costs a week with the expert rule and the network (E07-S02).
On the page a visitor breaks a machine, sends somebody home for the day or adds rush orders at any minute, and takes each change back (E06-S07). It shows the money
of all these weeks with and without, for who runs the factory and for the expert rule. It is one run, so luck plays a part: `whatif` without `--week` compares many.
The first page plays by itself and says in one sentence what the network brings: $4,156 ± 633 a week more than the expert rule, over 100 made-up order books that
nobody learned from (E06-S08).
A boss sees a training on the page as it goes, round by round, and watches the own factory run as after any round of it (E18-S06).
While the week runs, a boss types or loads new orders and is told when they are ready and what they bring, looks through all orders, and reads what each person
does now and next; the list says so when the next job is not decided yet (E18-S07). In the own factory whoever learned there runs it beside the expert rule.
Where late bikes cost reputation, the learners see how this week stands and what a late bike really costs until day 10 (PR 171). The commands of the big training
are in docs/big-training.md, tried in both factories. E15-S10 is done: Leo can start the small factory (E11-S05), about 26 hours on 8 cores.
There is money to win above the tuned expert rule in the small factory: a player that looks ahead earns $596 ± 387 a week more (40 runs), mostly by asking for fewer
seasonal people; for no other choice was a gain shown, and the mega factory was not measured (research_notes/look-ahead). In tiny trainings the network's steps by rank
beat plain dollars by $7,953 ± 7,449 a week, so rank stays. After 6 generations the networks still order material by express on most days, $1,000 to 4,800 a week: look at
that first in the trained ones (done: they stopped, below). A run of the mega factory takes 36 to 52% less time for the learners, with the same choices (PR 177); its 5 days are to be measured again.
**The small factory is trained and judged (E11-S05, 2026-12-30, results/final-comparison-factory-with-everything.md)**, 10 of each, on 300 normal test weeks that nobody had played:
the network earns $37,021 a week and the expert rule $32,688: +$4,333 ± 735, a win, and all 10 networks are above it. The genetic algorithm wins against it too (+$3,318 ± 992). Network and
genetic algorithm tie (+$1,015 ± 1,128). In hard weeks the network ties with the expert rule and wins against the genetic algorithm (+$12,202 ± 10,378), whose trainings end very
differently there. Test weeks 601 to 900 are used up. Where it comes from (network 1 on 32 tuning runs): $3,025 ± 1,038 a week less for seasonal people, $2,312 ± 440 less paint thrown away, no
express parts; hardly any express material. The gain is far above the $596 that the look-ahead player found, so that one was only a lower limit. Trained on two Macs, which work out exactly the same.
The website and the terminal use these networks since then: the page shows data/factory-with-everything.json, `--rule` takes the methods made for the factory asked, and a panel shows the final
test, 10 against 10. The README begins with what this is and whether it works; older results are in docs/earlier-results.md, all commands in docs/commands.md. "Create my factory" still begins with data/factory.json.
Still open in E11-S05: the methods against the choices by hand, a website week in which an express part comes, and the fit of the training room.
A click on a person says what they can do and who can take over, and plays the same weeks without them (E20-S02). With the network in charge Noah
leaving costs $31,818 ± 884 a week, and Nora learning Sand saves $24,159 ± 735 of it. The wage goes on, so nobody looks like money to save (D-064).
Finished bikes may wait beside their machine when somebody says so in the morning (E15-S12, D-075), in data/factory-with-bikes-beside.json: with the
expert rule +$1,018 ± 233 a week in the small factory. The page says today's rule under the title, and one sees the bikes that wait.
The website has two factories (E19-S03): a menu in the title goes from the small one to the mega factory, a large hall in 3D with robots, a paint tunnel and assembly stations. The expert rule runs it, because
no network has learned there yet: 3 do in the big training (D-037). It loads only for whoever opens it, and stays smooth.
One sees the warehouse (E21-S04): shelves behind the hall that are as full as it is, a truck when something is delivered, a sign when a material is missing. The reputation stands beside the
profit, and a click says which late orders changed it. Only in a factory with these rules, as the small one of the website.
Measured (E15-S12, research_notes/carts): of all rules for the carts only one is worth building, a finished bike that may wait beside its machine (D-075).
One can ask the network why (E06-S05): a click on a machine or a bike, "Why this one?", and one measured sentence, the points of the best five jobs, what the expert rule would have picked, and one click further
the network drawn with the signals of that choice. Not yet for repairs and purchases.

Planned on 2026-12-30: orders that never stop and runs of 3 years (D-077), a director that buys the machines and hires the people (D-078), and a floor that adapts (D-079). Four epics, E23 to E26, 13 stories.
Tried in a rough factory that thinks in weeks (research_notes/director): the genetic algorithm teaches a director best, trying its ideas ahead helps always, and combining both in one player adds nothing, again.
Added the same night: parts come in kinds, and what customers want moves slowly, so the right ones have to be foreseen (D-080, epic E27). Each model gets its own bike in 3D.
Built in the night to 2026-12-31: orders that never stop, up to 3 years (E23-S01), hiring and letting go by number (E24-S01), 13 kinds of parts in an example factory (E27-S01), 12 different bikes in 3D, online (E27-S04), and on the page each kind of part on its own shelf, with what was bought
this morning (E27-S03). What customers want moves slowly in an example factory, so it can be foreseen (E27-S02). A factory opens in an empty hall from its size, money and
orders (E24-S02). Three years fit in the memory (E23-S02). The world changes without a word
in an example factory: demand, prices, wages, large orders (E23-S03). A quick factory in weeks plays three years in about 1 ms (E24-S03). A director is asked every Monday, by hand for now: +$11,172 ± 4,556 a week against nobody (E24-S04). Nobody is hired and let go week after week any more (E24-S07). Ideas are tried from the state of this Monday: +$4,393 ± 3,023 a week against nobody (E24-S05), less than the rule by hand. The director can move machines too, which takes up to 40 open hours and earns nothing that can be seen (E24-S08).
**Learned on 2027-01-02:** over a year, no factory of a fixed size earns money with the expert rule (12 of 12 runs lose), and the small one of today about breaks even (+$569, -$23,116, -$12,558 a week). In the
high season about 3,000 bikes are late, the reputation falls from 100 to about 20, and it takes most of a year to heal (kb/03).
Runs of 26 weeks play already, but fill 729 MB, and the published network loses to the expert rule in 6 of 8 of them, because it learned on 3 weeks.

What is done or ready: `python3 plan/story.py ready`. What each story changed: its PR.

## Learned (newest first; keep only what changes how we work)
- 2026-12-31 · A line that was fair for runs of 3 weeks decided everything in long ones: customers lost after the end, 10 times too dear. When a run gets longer, look again at every rule about its end.
- 2026-12-29 · A rule broken on purpose can loop for ever: a worker lost 1 h 50 on one. Give every
  such run a time limit, and look at a quiet worker after half an hour.
- 2026-12-28 · A PR on top of another one goes into the branch of that one, not into main, until its base is changed: PR 133 did. Look at the base before every merge.
- 2026-12-28 · Before calling something a tie, look whether the margin is small enough to see what matters. 24 runs said -$64 ± 190 (and that was a third of the real amount); 96 said -$632 ± 274.
- 2026-12-28 · An answer that can't go below nobody or above everybody is a trap for learning: past the edge all copies answer the same. Test a new choice with several seeds, and count how
  many copies answer differently at the end. One seed looked fine; five of six were stuck.
- 2026-12-28 · "Nobody knows the future" needs a test that takes the future away, not only one that changes it: with no orders at all in the last week the learners bought
  differently in the first one, because they could see when the last order comes.
- 2026-12-27 · For each new rule, let a reviewer play against it on purpose. Reputation as a share of the bikes due in a week looked right and every test agreed, but being late on
  purpose earned $126,322 a run; with the same cost for each late bike it is a tie.
- 2026-12-27 · A fallback that never tries again looks like a second, worse product: Leo saw the page flat for good after one failure of the 3D. Say why, and offer a way back.
- 2026-12-26 · Look up which weeks are unused before a run, not during it. And when three good ways to learn end at the same profit, look for new choices in
  the factory, not for a fourth way to learn (D-057).
- 2026-12-26 · Time the whole loop, not only the Rust part: up to 80% of a generation was Python making up weeks on one core. And a check with a time limit
  must say when it hits it: the stop hook gave up after 4 minutes without a word, and the tests took longer than that.
- 2026-12-26 · Count who really answered. A table credited the network with 8,442 answers about conversions, but for 83% a filter had left it nothing to
  choose. Correct play, green tests, and still an untrue sentence.
- 2026-12-25 · A checker that works something out in the same way as the simulator agrees with its mistakes. Check a forecast against what really
  happens in the log afterwards.
- 2026-12-25 · For each new choice, take it away from the learners once (facts, numbers, start) and see a test fail: else a long training could run
  without it. And look for moments when yes is never right: they are noise in a choice that is already rare.
- 2026-12-25 · When the rules change together with the player, give the old player the new rules too, by the simplest hand: +$31,000 was $28,600 of new rules
  and $2,350 of learning.
- 2026-12-25 · When a goal changes, let each learner aim for the old goal once and see a test fail. And ask what doing nothing earns: a network that refuses
  every order beat the simple rules, and a test.
- 2026-12-25 · Judge a rule on weeks that chose nothing: calling in a mechanic brought +$712 on the weeks that chose it and +$304 on fresh ones. And follow
  each person through the whole log: a mechanic was in two places at once, and that looked like profit.
- 2026-12-24 · Random test factories must be able to draw what a rule forbids: with one family of machines in each, no test could see a machine leave
  its family. And look at the last minutes after closing: a report crashed there, once in thousands of days.
- 2026-12-24 · Before a training: check each new fact at a machine that is broken, in repair and nearly done. A fact that is wrong only there changed
  no profit and no test, but the network would have learned it. And whatever a method decides by belongs in the factory fingerprint.
- 2026-12-24 · A rare choice can't be learned by throwing dice: a random conversion costs thousands, so the first lesson is "never". Ask the network
  only when the answer could be yes, and measure what a throw of dice costs before any training.
- 2026-12-24 · Let a slow player try everything in made-up futures before building a new choice: it says how much there is to win at most.
- 2026-12-24 · One network beats one genetic algorithm in about 6 weeks of 10, not in 85%: that number was 5 against 5, on averages. A visitor sees
  one week, so the page must not promise that the network wins it.
- 2026-12-24 · Follow the advice a report gives. "240 bikes a day stop the losses" was right arithmetic, and playing it lost five times more.
- 2026-12-24 · The training used at first (seed 1) was one of the best of the 5: +1.49 over the genetic algorithm, against +0.70
  on average. One training flatters or insults; only several tell. And the second half of a training adds under 1 point.
- 2026-12-24 · When a training misses its bar, ask first if the design can reach it at all, without training: a few minutes with a
  fixed cost per colour change showed that there was room and where, and the next training passed at once.
- 2026-12-24 · Two texts printed by the same function agree also when both are wrong. Compare a command with numbers made another way.
- 2026-12-24 · An example with one of something can't show that all of them count: with one ride left, "the next ride" and
  "all rides" are the same, and 126 tests passed with the wrong one. Put at least two in the example.
- 2026-12-24 · The best of 13 ideas looks good by luck: two facts gave about 0.1 with every seed, and almost nothing on fresh
  weeks. Judge the winner of a search once more, on weeks that did not choose it.
- 2026-12-24 · Look at several random starts before telling a story about one: ours was the best of 20, and "it knows
  nothing" with 58 points was luck. The big training shows the start of all five.
- 2026-12-24 · Fix the rule for "it works" before the training. The priorities failed theirs, nobody could argue it
  away, and looking for the reason gave a better plan than another training would have.
- 2026-12-24 · Measure a new rule of the factory in throwaway code before building it: of the ways to move a bike,
  one was dropped (pushing by hand: 12 points lost, slow) and one turned out to change nobody's place in the ranking.
- 2026-12-24 · A new rule of the factory can make an old choice wrong: "shortest repair first" was the best
  until space was limited. After such a change, measure the simple rules again, not only the AI.
- 2026-12-23 · "The score rises" proves little: it also rose with parents drawn at random. A test of
  learning needs a bar that learning alone can pass, measured with the learning switched off.
- 2026-12-23 · A review of the whole stage found what the reviews of single PRs could not: a README with
  the prototype's numbers, a published share no test protected. Do it before every tag.
- 2026-12-23 · The first result file names a commit, so its branch can't be rebased. Build a story that
  records results on merged work, or merge main into it.
- 2026-12-23 · Hand-worked examples with bikes of one step let the expert rule lose 7 points
  unseen. An example must contain the thing the rule reasons about, here the later steps.
- 2026-12-22 · "Same seed, same result" passed inside one process with a seed that changed at
  every launch. Check it across two launches.
- 2026-12-22 · One seed for two kinds of luck hid that a test never checked the second kind.
  Change one source of luck at a time.
- 2026-12-22 · The first tests of the simulator counted the possible trios but never looked at
  them: a list with the wrong trios passed. Compare the whole answer, not its size.
- 2026-12-22 · Replaying one choice has about 8 times more luck than real difference (3.1
  against 0.4 points). Small training runs look good or bad by chance: use many replays and
  several seeds before believing a gain.
- 2026-12-22 · A genetic algorithm with 18 weights matched the network. Always keep the simple
  method in the table; it was the strongest opponent, not the textbook rules.
- 2026-12-21 · A generated instruction multiplies: "each with a test that fails first" gave
  174 tests. Ask for promises to protect, not for tests.
- 2026-12-21 · The lead read every E01 diff and still missed 6 problems; a reviewer told to
  break it with real inputs found them in a minute.
- 2026-12-21 · Decision entries written fast lacked the worked numbers their stories asked
  for. An example with numbers is what makes a decision checkable.
- 2026-12-21 · Small stories used 47k to 68k tokens against a 40k estimate.
- 2026-12-21 · PyO3 call overhead is tens of ns; what costs is crossing the boundary often,
  so a future Rust core must take a whole day per call.
- 2026-12-20 · Context files only change results when they hold facts the model can't infer,
  like our decisions.

## Add when the trigger appears
- kb/references/<lib>-llms.txt: Claude keeps getting a library API wrong.
